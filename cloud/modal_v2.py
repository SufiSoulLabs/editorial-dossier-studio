#!/usr/bin/env python3
"""
cloud/modal_v2.py — Step 2 Standalone Audio Engine (1_story.json -> 2_audio.wav + 2_words.json).
Locked Voice: Chatterbox TTS (MIT, dm_v2_narrator_ref, T4) + GPU MMS_FA Forced Alignment
+ ACE-Step 1.5 XL (MIT, L4 bfloat16) + CC0 Foley + EBU R128 (-14.0 LUFS Stereo) + Faster-Whisper QA.
"""
from __future__ import annotations

import io
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from cloud.audio_dsp import (
    build_40ms_loop_preview,
    polish_dry_voice_ffmpeg,
    trim_and_stitch_48khz_with_spans,
    two_pass_ebu_r128_stereo,
)
from cloud.foley_dsp import mix_3act_stereo_master
from cloud.images import acestep_image, app, audio_qa_image, chatterbox_image, model_cache

REPO_ROOT = Path(__file__).resolve().parent.parent
SCORE_PRESET = "acestep_noir_pulse_108bpm_A"
SCORE_PROMPT = (
    "minimalist investigative finance documentary underscore, warm felt piano ostinato, "
    "muted upright bass pizzicato, subtle brushed percussion tick, 108 bpm, instrumental only, no vocals"
)


def _safe_volume_reload() -> None:
    try:
        model_cache.reload()
    except Exception as exc:
        print(f"[modal_v2] Skipping Volume reload on warm container ({exc})", flush=True)


def _align_words_mms_fa(
    voice_wav_bytes: bytes,
    beats_payload: list[dict[str, Any]],
    beat_spans: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], float, str]:
    """GPU torchaudio MMS_FA CTC forced alignment (<1s) with beat-span interpolation fallback."""
    import numpy as np
    import soundfile as sf
    import torch
    import torchaudio

    arr, sr = sf.read(io.BytesIO(voice_wav_bytes), dtype="float32")
    if arr.ndim == 2:
        arr = np.mean(arr, axis=1)
    dur_ms = max(1, round((len(arr) / float(sr)) * 1000.0))

    raw_words: list[tuple[str, str, str, int, int]] = []
    for beat, span in zip(beats_payload, beat_spans):
        for disp in beat["spoken_text"].split():
            clean = re.sub(r"[^a-z]", "", disp.lower())
            raw_words.append((beat["beat_id"], disp, clean or "x", int(span["start_ms"]), int(span["end_ms"])))

    try:
        bundle = torchaudio.pipelines.MMS_FA
        wav_t = torch.from_numpy(arr).unsqueeze(0)
        if sr != bundle.sample_rate:
            wav_t = torchaudio.functional.resample(wav_t, sr, bundle.sample_rate)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model = bundle.get_model().to(device)
        tokenizer, aligner = bundle.get_tokenizer(), bundle.get_aligner()
        with torch.inference_mode():
            emission, _ = model(wav_t.to(device))
        transcript = [re.sub(r"[^a-z]", "", w[2]) or "a" for w in raw_words]
        token_spans = aligner(emission[0].cpu(), tokenizer(transcript))
        ms_per_frame = (wav_t.size(1) / float(emission.size(1))) / float(bundle.sample_rate) * 1000.0

        words_out: list[dict[str, Any]] = []
        confs: list[float] = []
        prev_start = 0
        for idx, ((bid, disp, clean, _, _), spans) in enumerate(zip(raw_words, token_spans), start=1):
            st = max(prev_start, round(spans[0].start * ms_per_frame))
            en = min(dur_ms, max(st + 35, round(spans[-1].end * ms_per_frame)))
            if st >= dur_ms - 10:
                st, en = max(prev_start, dur_ms - 45), dur_ms
            score = float(np.mean([s.score for s in spans])) if spans else 0.90
            confs.append(score)
            is_num = any(ch.isdigit() for ch in disp)
            words_out.append({
                "id": f"w_{idx:03d}", "beat_id": bid, "display": disp, "spoken": clean,
                "start_ms": st, "end_ms": en, "onset_peak_ms": min(en, st + min(30, (en - st) // 3)),
                "emphasis": is_num, "is_numeric": is_num,
            })
            prev_start = st
        min_c = round(max(0.0, min(1.0, float(np.percentile(confs, 10)) if confs else 0.90)), 3)
        return words_out, min_c, "mms_fa_ctc_v1"
    except Exception as exc:
        print(f"[modal:align] MMS_FA fallback to beat-span interpolation ({exc})", flush=True)
        words_out, idx = [], 1
        for beat, span in zip(beats_payload, beat_spans):
            toks = beat["spoken_text"].split()
            b0, b1 = int(span["start_ms"]), int(span["end_ms"])
            step = max(40, (b1 - b0) // max(1, len(toks)))
            for j, disp in enumerate(toks):
                st = min(dur_ms - 40, b0 + j * step)
                en = min(dur_ms, max(st + 35, st + step - 10))
                is_num = any(ch.isdigit() for ch in disp)
                words_out.append({
                    "id": f"w_{idx:03d}", "beat_id": beat["beat_id"], "display": disp,
                    "spoken": re.sub(r"[^a-z0-9]", "", disp.lower()) or "x",
                    "start_ms": st, "end_ms": en, "onset_peak_ms": min(en, st + 20),
                    "emphasis": is_num, "is_numeric": is_num,
                })
                idx += 1
        return words_out, 0.89, "beat_span_fallback_v1"


@app.function(
    image=chatterbox_image, gpu="T4", cpu=4.0, memory=12288,
    volumes={"/cache/ml": model_cache}, timeout=420, retries=0,
)
def synth_and_align_chatterbox(
    beats_payload: list[dict[str, Any]],
    voice_name: str = "dm_v2_narrator_ref",
    seed: int = 1042,
) -> dict[str, Any]:
    """Locked single-engine Chatterbox TTS (calmer cadence) + GPU MMS_FA word alignment."""
    import os
    import perth
    import soundfile as sf
    import torch

    os.environ["HF_HUB_DISABLE_XET"] = "1"
    if getattr(perth, "PerthImplicitWatermarker", None) is None:
        perth.PerthImplicitWatermarker = perth.DummyWatermarker
    from chatterbox.tts import ChatterboxTTS

    _safe_volume_reload()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[modal:chatterbox] Booted on {device}; loading ChatterboxTTS...", flush=True)
    model = ChatterboxTTS.from_pretrained(device=device)
    sr = int(getattr(model, "sr", getattr(model, "sample_rate", 24000)))
    ref_wav = Path("/cache/ml/voices") / f"{voice_name}.wav"
    ref_wav.parent.mkdir(parents=True, exist_ok=True)

    beat_wavs: list[tuple[str, bytes, int]] = []
    for idx, beat in enumerate(beats_payload):
        torch.manual_seed(seed + idx * 31)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed + idx * 31)
        kw: dict[str, Any] = {
            "exaggeration": float(beat["chatterbox_exaggeration"]),
            "cfg_weight": float(beat["chatterbox_cfg_weight"]),
        }
        if ref_wav.exists() and ref_wav.stat().st_size > 20_000:
            kw["audio_prompt_path"] = str(ref_wav)
        print(f"[modal:chatterbox] {beat['beat_id']} (cfg={kw['cfg_weight']}, exag={kw['exaggeration']})", flush=True)
        arr = model.generate(beat["tts_text"], **kw).detach().cpu().numpy().squeeze()
        if not ref_wav.exists() and len(arr) >= int(sr * 4.0):
            sf.write(str(ref_wav), arr[: int(sr * 8.0)], sr, subtype="PCM_16")
        buf = io.BytesIO()
        sf.write(buf, arr, sr, format="WAV", subtype="FLOAT")
        beat_wavs.append((beat["beat_id"], buf.getvalue(), int(beat["pause_after_ms"])))

    voice_wav, beat_spans = trim_and_stitch_48khz_with_spans(beat_wavs)
    words, min_conf, aligner_used = _align_words_mms_fa(voice_wav, beats_payload, beat_spans)
    model_cache.commit()
    return {
        "voice_wav": voice_wav, "beat_spans": beat_spans,
        "words": words, "min_align_conf": min_conf, "aligner_used": aligner_used,
    }


@app.function(
    image=acestep_image, gpu="L4", cpu=4.0, memory=16384,
    volumes={"/cache/ml": model_cache}, timeout=360, retries=0,
)
def ensure_acestep_vault_bed(preset: str, prompt: str, duration_s: float = 65.0) -> bytes:
    """Generate & cache 48kHz ACE-Step 1.5 XL bed strictly on L4 in torch.bfloat16 (SCARS.md)."""
    import inspect
    import os
    import numpy as np
    import soundfile as sf
    import torch
    from diffusers import AceStepPipeline

    os.environ["HF_HUB_DISABLE_XET"] = "1"
    _safe_volume_reload()
    out_wav = Path("/cache/ml/score_vault") / f"{preset}.wav"
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if out_wav.exists() and out_wav.stat().st_size > 100_000:
        arr, _ = sf.read(str(out_wav), dtype="float32")
        rms, std, peak = float(np.sqrt(np.mean(arr**2))), float(np.std(arr)), float(np.max(np.abs(arr)))
        if (0.005 < rms < 0.85) and (std > 0.01) and (peak > 0.02):
            return out_wav.read_bytes()
        out_wav.unlink(missing_ok=True)

    assert torch.cuda.is_available() and torch.cuda.is_bf16_supported(), "ACE-Step 1.5 XL requires L4 bfloat16"
    pipe = AceStepPipeline.from_pretrained("ACE-Step/acestep-v15-xl-turbo-diffusers", torch_dtype=torch.bfloat16).to("cuda")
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
    audio = audio - np.mean(audio, axis=0, keepdims=True)
    peak = float(np.max(np.abs(audio)))
    if not np.all(np.isfinite(audio)) or peak < 1e-4:
        raise RuntimeError("ACE-Step invalid/silent output")
    sf.write(str(out_wav), np.clip(audio * (0.89 / peak), -0.98, 0.98), int(getattr(pipe, "sample_rate", 48000)), subtype="PCM_16")
    Path(f"{out_wav}.ok").write_text(json.dumps({"preset": preset}), encoding="utf-8")
    model_cache.commit()
    return out_wav.read_bytes()


@app.function(
    image=audio_qa_image, gpu="T4", cpu=4.0, memory=8192,
    volumes={"/cache/ml": model_cache}, timeout=300, retries=0,
)
def mix_master_and_score_step2(
    voice_wav_bytes: bytes,
    bed_wav_bytes: bytes | None,
    foley_events: list[dict[str, Any]],
    silence_pockets: list[dict[str, Any]],
) -> dict[str, Any]:
    """Mix voice + sidechain bed + CC0 Foley -> -14.0 LUFS stereo + Faster-Whisper Gate 2 ASR."""
    import os
    import soundfile as sf
    from faster_whisper import WhisperModel

    os.environ["HF_HUB_DISABLE_XET"] = "1"
    _safe_volume_reload()
    with tempfile.TemporaryDirectory() as td:
        raw_v, pol_v = Path(td) / "v_raw.wav", Path(td) / "v_pol.wav"
        mix_w, master_w = Path(td) / "mix.wav", Path(td) / "2_audio.wav"
        raw_v.write_bytes(voice_wav_bytes)
        polish_dry_voice_ffmpeg(raw_v, pol_v)

        v_arr, sr = sf.read(str(pol_v), dtype="float32")
        bed_arr = sf.read(io.BytesIO(bed_wav_bytes), dtype="float32")[0] if bed_wav_bytes else None
        mixed = mix_3act_stereo_master(v_arr, bed_arr, foley_events, silence_pockets)
        sf.write(str(mix_w), mixed, sr, subtype="PCM_24")

        lufs, tp, lra = two_pass_ebu_r128_stereo(mix_w, master_w)
        loop_bytes, duration_ms = build_40ms_loop_preview(master_w)
        asr = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
        segs, _ = asr.transcribe(str(pol_v), language="en", beam_size=5)
        transcript = " ".join(s.text.strip() for s in segs).strip()
        return {
            "master_wav": master_w.read_bytes(), "loop_preview_wav": loop_bytes,
            "duration_ms": duration_ms, "lufs": lufs, "true_peak_dbtp": tp, "lra": lra,
            "transcript": transcript,
        }


@app.local_entrypoint()
def main(episode: str = "ep_01_mortgage_frontload", skip_bed: bool = False) -> None:
    """Step 2 Standalone Runner: episodes/<id>/1_story.json -> 2_audio.wav + 2_words.json."""
    sys.path.insert(0, str(REPO_ROOT))
    from studio.audio.wer import compute_numeric_wer, compute_word_error_rate, load_audio_beats_from_story_file
    from studio.contracts import AudioTimelineV1

    ep_dir = REPO_ROOT / "episodes" / episode
    story_path = ep_dir / "1_story.json"
    if not story_path.exists():
        raise SystemExit(f"Missing Step 1 input: {story_path}")

    ep_id, beats = load_audio_beats_from_story_file(story_path)
    h_voice = synth_and_align_chatterbox.spawn(beats, voice_name="dm_v2_narrator_ref")
    h_bed = None if skip_bed else ensure_acestep_vault_bed.spawn(SCORE_PRESET, SCORE_PROMPT, 65.0)

    v_res = h_voice.get()
    bed_bytes: bytes | None = None
    if h_bed is not None:
        try:
            bed_bytes = h_bed.get()
        except Exception as exc:
            print(f"[modal_v2] WARN: ACE-Step bed skipped ({exc}); continuing with clean voice+Foley.", flush=True)

    words, spans = v_res["words"], v_res["beat_spans"]
    # Derive pre-twist silence pocket & sample-exact CC0 Foley triggers from aligned word onsets
    silence_pockets = []
    for beat, span in zip(beats, spans):
        if beat["pre_twist_silence_ms"] > 0:
            s_end = int(span["start_ms"])
            silence_pockets.append({"start_ms": max(0, s_end - int(beat["pre_twist_silence_ms"])), "end_ms": s_end, "reason": "PRE_TWIST_DROP"})

    foley_cycle = ["cc0_paper_feed_02", "cc0_stamp_heavy_04", "cc0_mech_click_01", "cc0_highlighter_swipe_02", "cc0_sub_impact_01"]
    foley_events = []
    for idx, w in enumerate([w for w in words if w["is_numeric"]][:7]):
        sample = "cc0_sub_impact_01" if "19.3" in w["display"] else foley_cycle[idx % len(foley_cycle)]
        foley_events.append({
            "event_id": f"f_{idx + 1:02d}", "anchor_word_id": w["id"], "sample_id": sample,
            "trigger_ms": max(0, int(w["onset_peak_ms"]) - 15),
            "pan": round((-0.12 if idx % 2 else 0.12) if idx > 0 else 0.0, 2),
            "gain_db": -6.5 if "stamp" in sample or "sub" in sample else -9.0, "pitch_semi": 0.0,
        })

    m_res = mix_master_and_score_step2.remote(v_res["voice_wav"], bed_bytes, foley_events, silence_pockets)
    full_spoken = " ".join(b["spoken_text"] for b in beats)
    wg, wn = compute_word_error_rate(full_spoken, m_res["transcript"]), compute_numeric_wer(full_spoken, m_res["transcript"])
    dur_ms = int(m_res["duration_ms"])
    act_cut1 = int(spans[2]["end_ms"]) if len(spans) > 2 else dur_ms // 3
    act_cut2 = int(spans[5]["end_ms"]) if len(spans) > 5 else (2 * dur_ms) // 3

    timeline = AudioTimelineV1.from_dict({
        "schema_version": "audio_timeline.v1", "episode_id": ep_id,
        "voice_engine": "chatterbox_locked_ref", "voice_speaker_id": "dm_v2_narrator_ref",
        "sample_rate_hz": 48000, "duration_ms": dur_ms, "aligner_used": v_res["aligner_used"],
        "master_wav_uri": f"episodes/{ep_id}/2_audio.wav",
        "broadcast_metrics": {
            "lufs_integrated": round(m_res["lufs"], 2), "true_peak_dbtp": round(m_res["true_peak_dbtp"], 2),
            "lra_lu": round(m_res["lra"], 2), "wer_global": wg, "wer_numeric": wn,
            "min_align_conf": v_res["min_align_conf"],
        },
        "words": words, "silence_pockets": silence_pockets, "foley_events": foley_events,
        "music_envelope": [
            {"act": 1, "start_ms": 0, "end_ms": act_cut1, "stem_id": SCORE_PRESET, "base_db": -17.0, "duck_db": -10.0},
            {"act": 2, "start_ms": act_cut1, "end_ms": act_cut2, "stem_id": SCORE_PRESET, "base_db": -16.0, "duck_db": -10.0},
            {"act": 3, "start_ms": act_cut2, "end_ms": dur_ms, "stem_id": SCORE_PRESET, "base_db": -15.5, "duck_db": -10.0},
        ],
    })
    (ep_dir / "2_audio.wav").write_bytes(m_res["master_wav"])
    (ep_dir / "2_audio_loop_preview.wav").write_bytes(m_res["loop_preview_wav"])
    (ep_dir / "2_words.json").write_text(timeline.to_json() + "\n", encoding="utf-8")
    print(f"[modal_v2] Step 2 COMPLETE -> {ep_dir}/2_audio.wav ({dur_ms/1000:.2f}s, {m_res['lufs']:.2f} LUFS, WER={wg*100:.2f}%, NumWER={wn*100:.2f}%)", flush=True)
