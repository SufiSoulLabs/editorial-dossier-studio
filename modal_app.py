#!/usr/bin/env python3
"""Production Modal app for reel-maker (single locked engine: Qwen3-TTS Ryan, direct Volume load).

3 isolated Modal workers on dedicated app 'reel-maker-studio' & Volume 'reel-maker-model-cache':
- synthesize_qwen3_t4 (instant-boot T4, direct Volume load, MIT wav2vec2 + 1ms onset align)
- render_episode_cpu  (4-CPU / 8 GiB, Playwright 4-tab -> 16-frame queue -> 1 BT.709 FFmpeg pipe)
- qa_episode_cpu      (4-CPU / 8 GiB, pinned static --enable-libvmaf FFmpeg 8.1 + faster-whisper + RapidOCR)
"""
from __future__ import annotations

import asyncio
import io
import time
from pathlib import Path
from typing import Any

import modal

APP_NAME = "reel-maker-studio"
VOLUME_NAME = "reel-maker-model-cache"
CACHE_MOUNT = "/cache/reel-maker"
TORCH_CU124 = "https://download.pytorch.org/whl/cu124"
STATIC_FFMPEG_URL = (
    "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45/"
    "ffmpeg-n8.1.3-1018-g945159fc5b-linux64-gpl-8.1.tar.xz"
)
STATIC_FFMPEG_SHA256 = "3bd3f0fbc19de29dc1ab395ca8539cd4f202d6a95be6a7ff7a8e2ddb966f92da"

app = modal.App(APP_NAME)
model_cache = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

_STATIC_FFMPEG_CMD = (
    f"curl -sSL '{STATIC_FFMPEG_URL}' -o /tmp/ffmpeg.tar.xz && "
    f"echo '{STATIC_FFMPEG_SHA256}  /tmp/ffmpeg.tar.xz' | sha256sum -c - && "
    "tar -xJf /tmp/ffmpeg.tar.xz -C /tmp && "
    "install -m 0755 /tmp/ffmpeg-*/bin/ffmpeg /usr/local/bin/ffmpeg && "
    "install -m 0755 /tmp/ffmpeg-*/bin/ffprobe /usr/local/bin/ffprobe && "
    "rm -rf /tmp/ffmpeg*"
)

audio_gpu_image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.11")
    .env(
        {
            "DEBIAN_FRONTEND": "noninteractive",
            "HF_HOME": f"{CACHE_MOUNT}/hf",
            "HF_HUB_DISABLE_XET": "1",
            "TORCH_HOME": f"{CACHE_MOUNT}/torch",
            "PYTHONUNBUFFERED": "1",
        }
    )
    .apt_install("curl", "xz-utils", "libatomic1", "libsndfile1", "sox", "libsox-dev", "git")
    .run_commands(_STATIC_FFMPEG_CMD)
    .pip_install("torch==2.6.0", "torchaudio==2.6.0", index_url=TORCH_CU124)
    .pip_install("qwen-tts>=0.0.1,<1", "soundfile>=0.12,<1", "numpy>=2.0,<3", "scipy>=1.14,<2")
    .add_local_dir("config", remote_path="/app/config")
    .add_local_python_source("scripts")
)

render_cpu_image = (
    modal.Image.debian_slim(python_version="3.11")
    .env({"DEBIAN_FRONTEND": "noninteractive", "PYTHONUNBUFFERED": "1"})
    .apt_install("curl", "xz-utils", "libatomic1", "libsndfile1")
    .run_commands(_STATIC_FFMPEG_CMD)
    .pip_install("playwright>=1.50,<2")
    .run_commands("playwright install chromium && playwright install-deps chromium")
    .add_local_dir("web", remote_path="/app/web")
    .add_local_dir("assets/fonts", remote_path="/app/assets/fonts")
    .add_local_dir("config", remote_path="/app/config")
    .add_local_python_source("scripts")
)

qa_cpu_image = (
    modal.Image.debian_slim(python_version="3.11")
    .env(
        {
            "DEBIAN_FRONTEND": "noninteractive",
            "HF_HOME": f"{CACHE_MOUNT}/hf",
            "HF_HUB_DISABLE_XET": "1",
            "PYTHONUNBUFFERED": "1",
        }
    )
    .apt_install("curl", "xz-utils", "libatomic1", "libsndfile1", "libgl1", "libglib2.0-0")
    .run_commands(_STATIC_FFMPEG_CMD)
    .pip_install(
        "faster-whisper>=1.1.0,<2",
        "rapidocr-onnxruntime>=1.4.0,<2",
        "Pillow>=10.4,<14",
        "numpy>=2.0,<3",
        "scipy>=1.14,<2",
        "soundfile>=0.12,<1",
    )
    .add_local_dir("config", remote_path="/app/config")
    .add_local_python_source("scripts")
)


from scripts.budget import commit_volume_if_changed, count_cache_files, reload_modal_volume


def _cache_file_count() -> int:
    return count_cache_files(CACHE_MOUNT)


def _commit_if_changed(before: int) -> int:
    return commit_volume_if_changed(model_cache, CACHE_MOUNT, before)


def _safe_volume_reload() -> None:
    reload_modal_volume(model_cache)


def _run_qwen3_core(script: dict[str, Any], speakers: list[str]) -> dict[str, Any]:
    """Synthesize locked Qwen3-TTS narrator + MIT wav2vec2 hybrid align in one GPU call."""
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    from scripts.align_onset import align_wav2vec2_and_snap
    from scripts.vo_assemble import assemble_vo_stem, build_word_entries

    t0 = time.perf_counter()
    _safe_volume_reload()
    cache_before = _cache_file_count()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"
    use_bf16 = device == "cuda" and torch.cuda.get_device_capability(0)[0] >= 8
    dtype = torch.bfloat16 if use_bf16 else torch.float16
    print(f"[reel-maker:qwen3] Booted on {gpu_name} ({dtype}); loading direct from Volume...", flush=True)

    model = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
        device_map=device,
        torch_dtype=dtype,
        attn_implementation="sdpa",
    )
    t_load = round(time.perf_counter() - t0, 3)

    persona = script.get("voice", {}).get("base_persona", "Dry American editorial narrator.")
    pronounce = (script.get("voice") or {}).get("pronounce") or {}
    results: dict[str, Any] = {}
    for spk in speakers:
        ts = time.perf_counter()
        call_idx = [0]

        def synth(text: str, acting: str, attempt: int = 0):
            call_idx[0] += 1
            seed = 202611 + call_idx[0] * 31 + attempt * 97
            torch.manual_seed(seed)
            if torch.cuda.is_available():
                torch.cuda.manual_seed_all(seed)
            instruct = f"{persona} {acting}".strip()
            wavs, sr = model.generate_custom_voice(
                text=text, language="English", speaker=spk, instruct=instruct
            )
            return np.asarray(wavs[0], dtype=np.float32), int(sr)

        def find_split_ms(
            loop_48k: np.ndarray, sr: int, full_sent: str, split_word: str, split_word_count: int | None = None
        ) -> float | None:
            import re

            entries = build_word_entries(full_sent, "LOOP", pronounce)
            aligned, _ = align_wav2vec2_and_snap(loop_48k, sr, entries, device=device, cache_dir=f"{CACHE_MOUNT}/hf")
            target = re.sub(r"[^a-z0-9']+", "", split_word.lower())
            if split_word_count is not None and 1 <= split_word_count < len(aligned):
                cand = aligned[split_word_count - 1]
                if re.sub(r"[^a-z0-9']+", "", cand["display"].lower()) == target:
                    mid = 0.5 * (float(cand["end_ms"]) + float(aligned[split_word_count]["start_ms"]))
                    print(f"[reel-maker:loop_split] CTC-exact split after '{cand['display']}' at {mid:.1f}ms", flush=True)
                    return mid
            for i, w in enumerate(aligned[:-1]):
                if re.sub(r"[^a-z0-9']+", "", w["display"].lower()) == target:
                    mid = 0.5 * (float(w["end_ms"]) + float(aligned[i + 1]["start_ms"]))
                    print(f"[reel-maker:loop_split] CTC-exact split after '{w['display']}' at {mid:.1f}ms", flush=True)
                    return mid
            return None

        vo_bytes, word_entries, twist_win, seam_db = assemble_vo_stem(script, synth, find_split_ms=find_split_ms)
        arr, sr = sf.read(io.BytesIO(vo_bytes), dtype="float32")
        aligned_words, align_meta = align_wav2vec2_and_snap(
            arr, sr, word_entries, device=device, cache_dir=f"{CACHE_MOUNT}/hf"
        )
        results[spk.lower()] = {
            "engine": "qwen3_custom",
            "speaker": spk.lower(),
            "vo_dry_wav_bytes": vo_bytes,
            "duration_ms": round((len(arr) / float(sr)) * 1000.0, 2),
            "words": aligned_words,
            "twist_silence_window_ms": twist_win,
            "loop_seam_delta_db": seam_db,
            "align_meta": align_meta,
            "synth_and_align_s": round(time.perf_counter() - ts, 3),
        }

    _commit_if_changed(cache_before)
    return {
        "model_load_s": t_load,
        "total_s": round(time.perf_counter() - t0, 3),
        "gpu_name": gpu_name,
        "candidates": results,
    }


@app.function(
    image=audio_gpu_image,
    gpu="T4",
    cpu=2.0,
    memory=12288,
    volumes={CACHE_MOUNT: model_cache},
    scaledown_window=2,
    timeout=420,
    retries=0,
)
def synthesize_qwen3_t4(script: dict[str, Any], speakers: list[str] | None = None) -> dict[str, Any]:
    """Instant-boot T4 Qwen3-TTS worker (direct Volume load)."""
    return _run_qwen3_core(script, speakers or [script.get("voice", {}).get("speaker", "Ryan")])


@app.function(
    image=render_cpu_image,
    cpu=4.0,
    memory=8192,
    scaledown_window=2,
    timeout=420,
    retries=0,
)
def render_episode_cpu(
    direction: dict[str, Any],
    script: dict[str, Any],
    audio_wav_bytes: bytes,
    render_carousel: bool = False,
) -> dict[str, Any]:
    """Modal 4-CPU streaming Playwright renderer -> 4_video.mp4 + 4_cover.png (+ optional carousel)."""
    from scripts.render_worker import render_all_assets_async

    return asyncio.run(
        render_all_assets_async(
            direction,
            script,
            audio_wav_bytes,
            Path("/app"),
            render_carousel=render_carousel,
            num_tabs=4,
        )
    )


@app.function(
    image=qa_cpu_image,
    cpu=4.0,
    memory=8192,
    volumes={CACHE_MOUNT: model_cache},
    scaledown_window=2,
    timeout=420,
    retries=0,
)
def qa_episode_cpu(
    script: dict[str, Any],
    words_doc: dict[str, Any],
    direction: dict[str, Any],
    safe_zones: dict[str, Any],
    vo_dry_bytes: bytes,
    audio_wav_bytes: bytes,
    video_mp4_bytes: bytes,
    cover_png_bytes: bytes,
    hud_audit: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Modal 4-CPU 5-gate QA worker (faster-whisper + static libvmaf + RapidOCR + ebur128)."""
    from scripts.qa_engine import run_all_5_gates

    _safe_volume_reload()
    cache_before = _cache_file_count()
    report = run_all_5_gates(
        script,
        words_doc,
        direction,
        safe_zones,
        vo_dry_bytes,
        audio_wav_bytes,
        video_mp4_bytes,
        cover_png_bytes,
        cache_dir=f"{CACHE_MOUNT}/hf",
        hud_audit=hud_audit,
    )
    _commit_if_changed(cache_before)
    return report
