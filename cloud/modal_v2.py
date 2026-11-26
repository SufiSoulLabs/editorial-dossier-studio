#!/usr/bin/env python3
"""
cloud/modal_v2.py — Standalone Modal GPU Workers & Day-1 Blind Voice Bakeoff Entrypoint.
App: dollar-mechanics-v2-studio | Volume: dm-v2-model-cache (see SCARS.md for GPU guardrails).
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from cloud.audio_dsp import (
    build_40ms_loop_preview,
    trim_and_stitch_48khz,
    two_pass_ebu_r128_master,
)
from cloud.images import (
    acestep_image,
    app,
    audio_qa_image,
    chatterbox_image,
    model_cache,
    qwen_tts_image,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _safe_volume_reload() -> None:
    """Reload Modal Volume safely; warm containers may hold open HF/xet handles (SCARS.md)."""
    try:
        model_cache.reload()
    except Exception as exc:
        print(f"[modal_v2] Skipping Volume reload on warm container ({exc})", flush=True)


@app.function(
    image=qwen_tts_image, gpu="T4", cpu=4.0, memory=12288,
    volumes={"/cache/ml": model_cache}, timeout=420, retries=0,
)
def synth_qwen3_customvoice_episode(
    beats_payload: list[dict[str, Any]],
    speakers: list[str] | None = None,
    seed: int = 202611,
) -> dict[str, bytes]:
    """Single-engine Qwen3-TTS-12Hz-1.7B-CustomVoice on Modal T4 (fp16/bf16, sdpa)."""
    import os
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    os.environ["HF_HUB_DISABLE_XET"] = "1"
    dev = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
    dtype = torch.bfloat16 if (torch.cuda.is_available() and torch.cuda.is_bf16_supported()) else torch.float16
    print(f"[modal:qwen3] Booted on {dev} ({dtype}); loading Qwen3-TTS-1.7B-CustomVoice...", flush=True)
    _safe_volume_reload()
    model = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
        device_map="cuda", torch_dtype=dtype, attn_implementation="sdpa",
    )
    print("[modal:qwen3] Model loaded cleanly.", flush=True)
    target_speakers = speakers or ["Ryan", "Aiden"]
    out_by_speaker: dict[str, bytes] = {}
    for spk in target_speakers:
        beat_wavs: list[tuple[bytes, int]] = []
        for idx, beat in enumerate(beats_payload):
            torch.manual_seed(seed + idx * 17)
            torch.cuda.manual_seed_all(seed + idx * 17)
            print(f"[modal:qwen3:{spk}] beat {idx + 1}/{len(beats_payload)} ({beat['beat_id']})", flush=True)
            wavs, sr = model.generate_custom_voice(
                text=beat["tts_text"], language="English",
                speaker=spk, instruct=beat["qwen_instruct"],
            )
            buf = io.BytesIO()
            sf.write(buf, wavs[0], int(sr), format="WAV", subtype="FLOAT")
            beat_wavs.append((buf.getvalue(), int(beat.get("pause_after_ms", 120))))
        out_by_speaker[spk] = trim_and_stitch_48khz(beat_wavs)
        print(f"[modal:qwen3:{spk}] Stitched 48kHz WAV ({len(out_by_speaker[spk]) // 1024} KB)", flush=True)

    model_cache.commit()
    return out_by_speaker


@app.function(
    image=chatterbox_image, gpu="T4", cpu=4.0, memory=12288,
    volumes={"/cache/ml": model_cache}, timeout=600,
)
def synth_chatterbox_episode(
    beats_payload: list[dict[str, Any]],
    voice_name: str = "dm_v2_narrator_ref",
    seed: int = 1042,
) -> bytes:
    """Single-engine Chatterbox TTS (MIT) on Modal T4 with locked dry persistent ref WAV."""
    import perth
    import soundfile as sf
    import torch

    if getattr(perth, "PerthImplicitWatermarker", None) is None:
        perth.PerthImplicitWatermarker = perth.DummyWatermarker
    from chatterbox.tts import ChatterboxTTS

    _safe_volume_reload()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = ChatterboxTTS.from_pretrained(device=device)
    sr = int(getattr(model, "sr", getattr(model, "sample_rate", 24000)))

    voice_dir = Path("/cache/ml/voices")
    voice_dir.mkdir(parents=True, exist_ok=True)
    ref_wav = voice_dir / f"{voice_name}.wav"

    beat_wavs: list[tuple[bytes, int]] = []
    for idx, beat in enumerate(beats_payload):
        torch.manual_seed(seed + idx * 31)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed + idx * 31)
        kw: dict[str, Any] = {
            "exaggeration": float(beat.get("chatterbox_exaggeration", 0.46)),
            "cfg_weight": float(beat.get("chatterbox_cfg_weight", 0.40)),
        }
        if ref_wav.exists() and ref_wav.stat().st_size > 20_000:
            kw["audio_prompt_path"] = str(ref_wav)
        arr = model.generate(beat["tts_text"], **kw).detach().cpu().numpy().squeeze()
        if not ref_wav.exists() and len(arr) >= int(sr * 4.0):
            sf.write(str(ref_wav), arr[: int(sr * 8.0)], sr, subtype="PCM_16")
        buf = io.BytesIO()
        sf.write(buf, arr, sr, format="WAV", subtype="FLOAT")
        beat_wavs.append((buf.getvalue(), int(beat.get("pause_after_ms", 120))))

    model_cache.commit()
    return trim_and_stitch_48khz(beat_wavs)


@app.function(
    image=acestep_image, gpu="L4", cpu=4.0, memory=16384,
    volumes={"/cache/ml": model_cache}, timeout=600,
)
def ensure_acestep_vault_bed(
    preset: str, prompt: str, duration_s: float = 44.0, force: bool = False,
) -> str:
    """Generate & cache 48kHz ACE-Step 1.5 XL bed strictly on L4 in torch.bfloat16 (SCARS.md)."""
    import inspect
    import numpy as np
    import soundfile as sf
    import torch
    from diffusers import AceStepPipeline

    def _inspect_wav(path: Path) -> tuple[bool, str]:
        if not path.exists() or path.stat().st_size <= 100_000:
            return False, "missing_or_tiny"
        arr, _ = sf.read(str(path), dtype="float32")
        if arr.size < 48000 or not np.all(np.isfinite(arr)):
            return False, "non_finite_or_short"
        rms, std, peak = float(np.sqrt(np.mean(arr**2))), float(np.std(arr)), float(np.max(np.abs(arr)))
        return (0.005 < rms < 0.85) and (std > 0.01) and (peak > 0.02), f"rms={rms:.4f} std={std:.4f}"

    _safe_volume_reload()
    vault_dir = Path("/cache/ml/score_vault")
    vault_dir.mkdir(parents=True, exist_ok=True)
    out_wav = vault_dir / f"{preset}.wav"
    if not force and out_wav.exists():
        ok, _ = _inspect_wav(out_wav)
        if ok:
            return str(out_wav)
        out_wav.unlink(missing_ok=True)

    assert torch.cuda.is_available() and torch.cuda.is_bf16_supported(), "Requires CUDA bfloat16 (L4)"
    pipe = AceStepPipeline.from_pretrained(
        "ACE-Step/acestep-v15-xl-turbo-diffusers", torch_dtype=torch.bfloat16,
    ).to("cuda")
    if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()

    sig = inspect.signature(pipe.__call__).parameters
    kw: dict[str, Any] = {
        "prompt": prompt, "lyrics": "[Instrumental]", "audio_duration": float(duration_s),
        "generator": torch.Generator(device="cuda").manual_seed(abs(hash(preset)) % 100000 + 42),
    }
    if "num_inference_steps" in sig:
        kw["num_inference_steps"] = 8
    if "guidance_scale" in sig:
        kw["guidance_scale"] = 1.0
    audio = pipe(**kw).audios[0].detach().cpu().float().numpy()
    if audio.ndim == 2 and audio.shape[0] in (1, 2):
        audio = audio.T
    if not np.all(np.isfinite(audio)):
        raise RuntimeError("ACE-Step produced non-finite samples")
    audio = audio - np.mean(audio, axis=0, keepdims=True)
    peak = float(np.max(np.abs(audio)))
    if peak < 1e-4:
        raise RuntimeError("ACE-Step produced silent audio")
    sf.write(str(out_wav), np.clip(audio * (0.89 / peak), -0.98, 0.98), int(getattr(pipe, "sample_rate", 48000)), subtype="PCM_16")
    ok, stats = _inspect_wav(out_wav)
    if not ok:
        out_wav.unlink(missing_ok=True)
        raise RuntimeError(f"ACE-Step failed post-write check: {stats}")
    Path(f"{out_wav}.ok").write_text(json.dumps({"preset": preset, "stats": stats}), encoding="utf-8")
    model_cache.commit()
    return str(out_wav)


@app.function(
    image=audio_qa_image, gpu="T4", cpu=4.0, memory=8192,
    volumes={"/cache/ml": model_cache}, timeout=300, retries=0,
)
def master_and_score_voice_take(raw_wav_bytes: bytes) -> dict[str, Any]:
    """Two-pass EBU R128 mastering, 40ms loop preview, and Faster-Whisper large-v3-turbo ASR."""
    import os
    from faster_whisper import WhisperModel

    os.environ["HF_HUB_DISABLE_XET"] = "1"
    print(f"[modal:qa] Mastering & scoring WAV ({len(raw_wav_bytes) // 1024} KB)...", flush=True)
    _safe_volume_reload()
    with tempfile.TemporaryDirectory() as td:
        in_wav, out_wav = Path(td) / "in.wav", Path(td) / "master.wav"
        in_wav.write_bytes(raw_wav_bytes)
        lufs, tp = two_pass_ebu_r128_master(in_wav, out_wav)
        loop_bytes, duration_s = build_40ms_loop_preview(out_wav)
        asr = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
        segs, _ = asr.transcribe(str(out_wav), language="en", beam_size=5)
        transcript = " ".join(s.text.strip() for s in segs).strip()
        print(f"[modal:qa] Done: {duration_s}s, {lufs:.2f} LUFS, {tp:.2f} dBTP", flush=True)
        return {
            "master_wav": out_wav.read_bytes(), "loop_preview_wav": loop_bytes,
            "duration_s": duration_s, "lufs": lufs, "true_peak_dbtp": tp, "transcript": transcript,
        }


@app.local_entrypoint()
def main(episode: str = "ep_01_mortgage_frontload", bakeoff: bool = True) -> None:
    """Step 2 Standalone GPU Runner: reads ONLY episodes/<episode>/1_story.json (zero Step 1 imports)."""
    sys.path.insert(0, str(REPO_ROOT))
    from studio.audio.bakeoff import (
        BLIND_CONTENDERS, compute_numeric_wer, compute_word_error_rate,
        create_blind_mapping, load_bakeoff_beats_from_story_file, render_blind_listening_card,
    )

    if not bakeoff:
        raise SystemExit("Pass --bakeoff to run the Step 1.1 Day-1 Blind US-Narrator Voice Bakeoff.")

    story_path = REPO_ROOT / "episodes" / episode / "1_story.json"
    if not story_path.exists():
        raise SystemExit(f"Missing Step 1 input file: {story_path}")

    episode_id, beats_payload = load_bakeoff_beats_from_story_file(story_path)
    full_ref = " ".join(b["tts_text"] for b in beats_payload)

    h_qwen = synth_qwen3_customvoice_episode.spawn(beats_payload, speakers=["Ryan", "Aiden"])
    h_chat = synth_chatterbox_episode.spawn(beats_payload, voice_name="dm_v2_narrator_ref")
    qwen_map = h_qwen.get()
    raw_by_id = {
        "qwen3_ryan": qwen_map["Ryan"],
        "qwen3_aiden": qwen_map["Aiden"],
        "chatterbox_us_ref": h_chat.get(),
    }

    qa_handles = {cid: master_and_score_voice_take.spawn(wb) for cid, wb in raw_by_id.items()}
    qa_by_id = {cid: h.get() for cid, h in qa_handles.items()}

    blind_map = create_blind_mapping(BLIND_CONTENDERS)
    target = REPO_ROOT / "episodes" / episode_id / "bakeoff"
    target.mkdir(parents=True, exist_ok=True)
    blind_metrics: dict[str, dict[str, Any]] = {}
    for take_id, meta in blind_map.items():
        res = qa_by_id[meta["contender_id"]]
        (target / f"{take_id}.wav").write_bytes(res["master_wav"])
        (target / f"{take_id}_loop_preview.wav").write_bytes(res["loop_preview_wav"])
        wg, wn = compute_word_error_rate(full_ref, res["transcript"]), compute_numeric_wer(full_ref, res["transcript"])
        blind_metrics[take_id] = {
            "duration_s": res["duration_s"], "lufs": res["lufs"], "true_peak_dbtp": res["true_peak_dbtp"],
            "wer_global": wg, "wer_numeric": wn,
            "gate2_ok": (-14.5 <= res["lufs"] <= -13.5) and (res["true_peak_dbtp"] <= -1.0) and (wg <= 0.015) and (wn == 0.0),
            "transcript": res["transcript"],
        }

    (target / "blind_key.json").write_text(json.dumps(blind_map, indent=2) + "\n", encoding="utf-8")
    (target / "blind_metrics.json").write_text(json.dumps(blind_metrics, indent=2) + "\n", encoding="utf-8")
    (target / "BLIND_LISTENING_CARD.md").write_text(render_blind_listening_card(episode_id, blind_metrics), encoding="utf-8")
    print(f"[modal_v2] Blind Bakeoff complete -> {target}", flush=True)
