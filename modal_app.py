#!/usr/bin/env python3
"""Standalone Modal app for reel-maker (zero coupling to any legacy app/volume).

Bakes in all verified Modal guardrails from SCARS.md:
- Dedicated app 'reel-maker-studio' & Volume 'reel-maker-model-cache'
- Pinned static --enable-libvmaf FFmpeg 8.1 binary (never distro Ubuntu apt FFmpeg)
- HF_HUB_DISABLE_XET=1 + _safe_volume_reload() to prevent hf_xet warm-container locks
- libatomic1 + libsndfile1 installed in all audio images
- retries=0 and scaledown_window=2 (Modal minimum) to prevent silent credit burn
- Proven CUDA 12.4 + torch 2.6.0 + torch_dtype + attn_implementation='sdpa' on instant-boot T4
"""
from __future__ import annotations

import io
import subprocess
import time
from typing import Any

import modal

APP_NAME = "reel-maker-studio"
VOLUME_NAME = "reel-maker-model-cache"
CACHE_MOUNT = "/cache/reel-maker"
TORCH_CU124 = "https://download.pytorch.org/whl/cu124"
TORCH_CPU = "https://download.pytorch.org/whl/cpu"
STATIC_FFMPEG_URL = (
    "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/latest/"
    "ffmpeg-n8.1-latest-linux64-gpl-8.1.tar.xz"
)

app = modal.App(APP_NAME)
model_cache = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

_STATIC_FFMPEG_CMD = (
    f"curl -sSL '{STATIC_FFMPEG_URL}' -o /tmp/ffmpeg.tar.xz && "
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
    .pip_install("qwen-tts", "soundfile", "numpy", "scipy")
    .add_local_python_source("scripts")
)

kokoro_cpu_image = (
    modal.Image.debian_slim(python_version="3.11")
    .env(
        {
            "DEBIAN_FRONTEND": "noninteractive",
            "HF_HOME": f"{CACHE_MOUNT}/hf",
            "HF_HUB_DISABLE_XET": "1",
            "PYTHONUNBUFFERED": "1",
        }
    )
    .apt_install("curl", "xz-utils", "libatomic1", "libsndfile1", "espeak-ng")
    .run_commands(_STATIC_FFMPEG_CMD)
    .pip_install("torch==2.6.0", "torchaudio==2.6.0", index_url=TORCH_CPU)
    .pip_install("kokoro>=0.9.4", "misaki[en]", "transformers>=4.49,<5.0", "soundfile", "numpy", "scipy")
    .add_local_python_source("scripts")
)

qa_cpu_image = (
    modal.Image.debian_slim(python_version="3.11")
    .env({"DEBIAN_FRONTEND": "noninteractive", "PYTHONUNBUFFERED": "1"})
    .apt_install("curl", "xz-utils", "libatomic1", "libsndfile1")
    .run_commands(_STATIC_FFMPEG_CMD)
    .pip_install("numpy>=2.0", "scipy>=1.14", "soundfile>=0.12")
    .add_local_python_source("scripts")
)


def _safe_volume_reload() -> None:
    try:
        model_cache.reload()
    except Exception as exc:
        print(f"[reel-maker] Skipping Volume reload on warm container ({exc})", flush=True)


def _run_qwen3_core(script: dict[str, Any], speakers: list[str]) -> dict[str, Any]:
    """Batch one or more Qwen3-TTS speakers + MIT wav2vec2 hybrid align in a single GPU call."""
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    from scripts.align_onset import align_wav2vec2_and_snap
    from scripts.vo_assemble import assemble_vo_stem

    t0 = time.perf_counter()
    _safe_volume_reload()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"
    # T4 (sm_75) prefers native fp16; L4/Ampere+ uses native bfloat16
    use_bf16 = device == "cuda" and torch.cuda.get_device_capability(0)[0] >= 8
    dtype = torch.bfloat16 if use_bf16 else torch.float16
    print(f"[reel-maker:qwen3] Booted on {gpu_name} ({dtype}); loading model...", flush=True)

    model = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
        device_map=device,
        torch_dtype=dtype,
        attn_implementation="sdpa",
    )
    t_load = round(time.perf_counter() - t0, 3)
    print(f"[reel-maker:qwen3] Loaded in {t_load}s. Running speakers={speakers}", flush=True)

    persona = script.get("voice", {}).get("base_persona", "Dry American editorial narrator.")
    results: dict[str, Any] = {}
    for spk in speakers:
        ts = time.perf_counter()
        print(f"[reel-maker:qwen3:{spk}] Synthesizing continuous script + loop split...", flush=True)

        def synth(text: str, acting: str):
            instruct = f"{persona} {acting}".strip()
            wavs, sr = model.generate_custom_voice(
                text=text, language="English", speaker=spk, instruct=instruct
            )
            return np.asarray(wavs[0], dtype=np.float32), int(sr)

        vo_bytes, word_entries, twist_win, seam_db = assemble_vo_stem(script, synth)
        arr, sr = sf.read(io.BytesIO(vo_bytes), dtype="float32")
        print(f"[reel-maker:qwen3:{spk}] Aligning {len(word_entries)} words (wav2vec2 + 1ms onset)...", flush=True)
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

    model_cache.commit()
    return {
        "model_load_s": t_load,
        "total_s": round(time.perf_counter() - t0, 3),
        "gpu_name": gpu_name,
        "dtype": str(dtype),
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
    """Instant-boot T4 Qwen3-TTS worker (SCARS.md fix: avoids 25-min L4 queue starvation)."""
    return _run_qwen3_core(script, speakers or [script.get("voice", {}).get("speaker", "Aiden")])


@app.function(
    image=audio_gpu_image,
    gpu="L4",
    cpu=2.0,
    memory=12288,
    volumes={CACHE_MOUNT: model_cache},
    scaledown_window=2,
    timeout=420,
    retries=0,
)
def synthesize_qwen3_l4_direct(script: dict[str, Any], speakers: list[str] | None = None) -> dict[str, Any]:
    """Phase 0 option: Modal L4 direct Volume load (snap=False)."""
    return _run_qwen3_core(script, speakers or [script.get("voice", {}).get("speaker", "Aiden")])


@app.cls(
    image=audio_gpu_image,
    gpu="T4",
    cpu=2.0,
    memory=12288,
    volumes={CACHE_MOUNT: model_cache},
    scaledown_window=2,
    enable_memory_snapshot=True,
    experimental_options={"enable_gpu_snapshot": True},
    timeout=300,
    retries=0,
)
class Qwen3T4SnapshotBench:
    """Phase 0 benchmark: GPU Memory Snapshot (snap=True) vs direct Volume load on instant-boot T4."""

    @modal.enter(snap=True)
    def load_model(self) -> None:
        import torch
        from qwen_tts import Qwen3TTSModel

        _safe_volume_reload()
        self.model = Qwen3TTSModel.from_pretrained(
            "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
            device_map="cuda",
            torch_dtype=torch.float16,
            attn_implementation="sdpa",
        )

    @modal.method()
    def ping_warmup(self, text: str = "Zero-dollar shipping feels like victory.") -> dict[str, Any]:
        t0 = time.perf_counter()
        wavs, sr = self.model.generate_custom_voice(text=text, language="English", speaker="Aiden")
        return {"gen_s": round(time.perf_counter() - t0, 3), "samples": len(wavs[0]), "sr": int(sr)}


@app.function(
    image=kokoro_cpu_image,
    cpu=4.0,
    memory=8192,
    volumes={CACHE_MOUNT: model_cache},
    scaledown_window=2,
    timeout=300,
    retries=0,
)
def synthesize_kokoro_cpu(script: dict[str, Any], voice: str = "am_adam") -> dict[str, Any]:
    """Strict-provenance Apache-2.0 CPU-only Kokoro-82M worker + MIT wav2vec2 hybrid align."""
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    from scripts.align_onset import align_wav2vec2_and_snap
    from scripts.vo_assemble import assemble_vo_stem

    t0 = time.perf_counter()
    _safe_volume_reload()
    print(f"[reel-maker:kokoro] Loading Kokoro-82M voice={voice} on CPU...", flush=True)
    pipe = KPipeline(lang_code="a")
    t_load = round(time.perf_counter() - t0, 3)

    def synth(text: str, _acting: str):
        parts = [np.asarray(audio, dtype=np.float32) for _, _, audio in pipe(text, voice=voice, speed=1.0)]
        return (np.concatenate(parts) if parts else np.zeros(2400, dtype=np.float32)), 24000

    vo_bytes, word_entries, twist_win, seam_db = assemble_vo_stem(script, synth)
    arr, sr = sf.read(io.BytesIO(vo_bytes), dtype="float32")
    print(f"[reel-maker:kokoro] Aligning {len(word_entries)} words (wav2vec2 + 1ms onset)...", flush=True)
    aligned_words, align_meta = align_wav2vec2_and_snap(
        arr, sr, word_entries, device="cpu", cache_dir=f"{CACHE_MOUNT}/hf"
    )
    model_cache.commit()
    return {
        "model_load_s": t_load,
        "total_s": round(time.perf_counter() - t0, 3),
        "candidates": {
            f"kokoro_{voice}": {
                "engine": "kokoro_82m",
                "speaker": voice,
                "vo_dry_wav_bytes": vo_bytes,
                "duration_ms": round((len(arr) / float(sr)) * 1000.0, 2),
                "words": aligned_words,
                "twist_silence_window_ms": twist_win,
                "loop_seam_delta_db": seam_db,
                "align_meta": align_meta,
            }
        },
    }


@app.function(image=qa_cpu_image, cpu=2.0, memory=4096, scaledown_window=2, timeout=120, retries=0)
def verify_static_ffmpeg() -> dict[str, Any]:
    """Phase 0 check: confirm pinned static FFmpeg supports both libvmaf and ebur128."""
    t0 = time.perf_counter()
    ver = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, check=True).stdout.splitlines()[0]
    flts = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, check=True).stdout
    has_vmaf = "libvmaf" in flts
    has_ebur128 = "ebur128" in flts
    return {
        "version_line": ver,
        "has_libvmaf": has_vmaf,
        "has_ebur128": has_ebur128,
        "passed": bool(has_vmaf and has_ebur128),
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }
