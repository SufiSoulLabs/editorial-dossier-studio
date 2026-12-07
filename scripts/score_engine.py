#!/usr/bin/env python3
"""Pure Python NumPy/SciPy 3-Act CC0 Felt-Voiced Piano + Contrabass + Foley + Broadcast Master.

Zero GPL/LGPL Python DSP libraries (no pedalboard, no FluidSynth).
Uses real CC0 VSCO-2-CE Upright Piano + Solo Contrabass Pizzicato WAVs,
2.2 kHz felt voicing LPF, -4 dB vocal-pocket sidechain EQ, CC0 dark-room IR,
sample-exact 220-280 ms pre-twist hard silence drop (<= -48 dBFS),
and authoritative FFmpeg ebur128=peak=true verification (-14.0 +/- 0.5 LUFS, <= -1.0 dBTP, LRA 4.0-7.5 LU).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, filtfilt, resample_poly

from scripts.ffmpeg_metrics import measure_ebur128_ffmpeg, measure_loop_seam_db
from scripts.foley_timeline import build_foley_events
from scripts.voice_dsp import (
    apply_broadcast_voice_strip,
    apply_felt_voicing,
    apply_vocal_pocket_eq,
    get_score_arc_profile,
    pitch_shift_resample,
    resolve_coda_start_s,
    synthesize_act2_pulse,
)

ROOT = Path(__file__).resolve().parent.parent
SR = 48000

# VSCO-2-CE Upright Piano dyn1 sample MIDI map (real CC0 recordings)
PIANO_SAMPLES = {
    45: "upright_piano_dyn1_012.wav",  # A2
    53: "upright_piano_dyn1_016.wav",  # F3
    57: "upright_piano_dyn1_018.wav",  # A3
    61: "upright_piano_dyn1_020.wav",  # C#4
    65: "upright_piano_dyn1_022.wav",  # F4
    69: "upright_piano_dyn1_024.wav",  # A4
}
BASS_SAMPLES = {
    33: "contrabass_pizz_A1.wav",  # A1
    36: "contrabass_pizz_C1.wav",  # C2
    38: "contrabass_pizz_D1.wav",  # D2
}


def _load_48k_stereo(path: Path) -> np.ndarray:
    data, sr = sf.read(path, dtype="float32")
    if data.ndim == 1:
        data = np.stack([data, data], axis=1)
    if sr != SR:
        g = math.gcd(sr, SR)
        data = resample_poly(data, SR // g, sr // g, axis=0).astype(np.float32)
    return data


def _place(buf: np.ndarray, clip: np.ndarray, start_s: float, gain: float = 1.0, max_dur_s: float | None = None) -> None:
    idx = int(round(start_s * SR))
    if idx < 0 or idx >= len(buf):
        return
    if max_dur_s is not None:
        clip = clip[: int(round(max_dur_s * SR))].copy()
        fade = min(len(clip), int(SR * 0.06))
        clip[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    end = min(len(buf), idx + len(clip))
    buf[idx:end] += clip[: end - idx] * gain


def synthesize_3act_score(
    total_samples: int,
    silence_window_ms: tuple[float, float] | None,
    bpm: float = 68.0,
    *,
    arc: str = "noir_investigative",
    key: str = "Dm",
    coda_start_s: float | None = None,
    ir: np.ndarray | None = None,
) -> np.ndarray:
    """Render 3-Act CC0 Felt-Voiced Piano + Contrabass Pizzicato bed with real arc variation & coda drop-out."""
    profile = get_score_arc_profile(arc, key)
    shift = int(profile["semitone_shift"])
    inst_dir = ROOT / "assets/instruments"
    piano_bank = {m: _load_48k_stereo(inst_dir / fn) for m, fn in PIANO_SAMPLES.items()}
    bass_bank = {m: _load_48k_stereo(inst_dir / fn) for m, fn in BASS_SAMPLES.items()}
    ir = _load_48k_stereo(inst_dir / "dark_room_ir.wav") if ir is None else ir
    ir = (ir / (np.linalg.norm(ir, axis=0, keepdims=True) + 1e-9)).astype(np.float32)  # unit-L2 IR avoids +25-36 dB reverb wash

    p_cache: dict[int, np.ndarray] = {}
    b_cache: dict[int, np.ndarray] = {}

    def _note(bank: dict[int, np.ndarray], cache: dict[int, np.ndarray], midi: int) -> np.ndarray:
        if midi not in cache:
            target = midi + shift
            nearest = min(bank, key=lambda k: abs(k - target))
            cache[midi] = pitch_shift_resample(bank[nearest], target - nearest)
        return cache[midi]

    piano_note = lambda midi: _note(piano_bank, p_cache, midi)
    bass_note = lambda midi: _note(bass_bank, b_cache, midi)

    dur_s = total_samples / float(SR)
    beat_s = 60.0 / max(48.0, bpm)
    piano_bus = np.zeros((total_samples, 2), dtype=np.float32)
    bass_bus = np.zeros((total_samples, 2), dtype=np.float32)

    twist_s = (silence_window_ms[0] / 1000.0) if silence_window_ms else dur_s * 0.62
    twist_end_s = (silence_window_ms[1] / 1000.0) if silence_window_ms else twist_s + 0.26
    coda_s = coda_start_s if coda_start_s is not None else max(twist_end_s + 1.8, dur_s * 0.78)

    for midi, vel in profile["open_chord"]:
        _place(piano_bus, piano_note(midi), 0.01, gain=vel, max_dur_s=3.4)

    motif, bass_seq, reprise = profile["motif"], profile["bass_seq"], profile["reprise"]
    p_stride, b_stride = int(profile["piano_stride"]), int(profile["bass_stride"])
    coda_chords = profile["coda_chords"]
    t, step, resolved = beat_s * 2.0, 0, False
    while t < dur_s - 0.65:
        if silence_window_ms and (twist_s - 0.15) <= t <= (twist_end_s + 0.02):
            t += beat_s
            continue
        if t < twist_s:
            act2 = t >= dur_s * 0.24
            if step % p_stride == 0:
                _place(piano_bus, piano_note(motif[step % len(motif)]), t, gain=0.18 if act2 else 0.14, max_dur_s=beat_s * 2.4)
            if step % b_stride == 0:
                b_midi = bass_seq[(step // b_stride) % len(bass_seq)]
                _place(bass_bus, bass_note(b_midi), t, gain=0.34 if act2 else 0.26, max_dur_s=beat_s * 1.9)
        elif not resolved and abs(t - (twist_end_s + 0.05)) < beat_s:
            resolved = True
            for midi, vel in profile["resolve_chord"]:
                _place(piano_bus, piano_note(midi), twist_end_s + 0.03, gain=vel, max_dur_s=3.8)
            _place(bass_bus, bass_note(bass_seq[0]), twist_end_s + 0.03, gain=0.40, max_dur_s=2.0)
        elif t >= coda_s:
            # Act-3 Coda Drop-Out: silence contrabass & thin to solo felt-piano chords for intimate sting
            if step % 2 == 0:
                chord = coda_chords[(step // 2) % len(coda_chords)]
                for ci, midi in enumerate(chord):
                    _place(piano_bus, piano_note(midi), t, gain=0.14 - 0.015 * ci, max_dur_s=beat_s * 2.8)
        else:
            if step % p_stride == 0:
                _place(piano_bus, piano_note(reprise[step % len(reprise)]), t, gain=0.15, max_dur_s=beat_s * 2.2)
            if step % b_stride == 0 and (t + beat_s * 1.6) < coda_s:
                b_midi = bass_seq[0] if (step // b_stride) % 2 == 0 else bass_seq[-1]
                _place(bass_bus, bass_note(b_midi), t, gain=0.25, max_dur_s=beat_s * 1.6)
        t += beat_s
        step += 1

    if dur_s > 4.0:
        _place(piano_bus, piano_note(int(profile["pickup_midi"])), max(0.0, dur_s - 0.55), gain=0.14, max_dur_s=0.52)

    coda_idx = int(round(coda_s * SR))
    if 0 < coda_idx < total_samples:
        fade_n = min(coda_idx, int(SR * 0.18))
        bass_bus[coda_idx - fade_n : coda_idx] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)[:, None]
        bass_bus[coda_idx:] = 0.0

    piano_felt = apply_felt_voicing(piano_bus, cutoff_hz=float(profile["felt_cutoff_hz"]), sr=SR) * 6.0  # dyn1 piano makeup vs bass
    wet = np.empty_like(piano_felt)
    for ch in range(2):
        wet[:, ch] = fftconvolve(piano_felt[:, ch], ir[:, ch], mode="full")[:total_samples]
    w_mix = float(profile["reverb_wet"])
    return ((1.0 - w_mix) * piano_felt + w_mix * wet + bass_bus).astype(np.float32)


def apply_hard_silence_gate(
    stereo: np.ndarray, start_ms: float, end_ms: float, ramp_ms: float = 8.0
) -> np.ndarray:
    """Sample-exact hard silence drop (<= -48 dBFS) across the pre-twist window."""
    out = stereo.copy()
    i0 = max(0, int(round(start_ms * SR / 1000.0)))
    i1 = min(len(out), int(round(end_ms * SR / 1000.0)))
    ramp = max(1, int(round(ramp_ms * SR / 1000.0)))
    if i1 <= i0:
        return out
    pre0 = max(0, i0 - ramp)
    if i0 > pre0:
        out[pre0:i0] *= np.linspace(1.0, 0.0, i0 - pre0, dtype=np.float32)[:, None]
    out[i0:i1] = 0.0
    post1 = min(len(out), i1 + ramp)
    if post1 > i1:
        out[i1:post1] *= np.linspace(0.0, 1.0, post1 - i1, dtype=np.float32)[:, None]
    return out


def mix_and_master_episode(
    vo_dry_path: Path,
    words_doc: dict[str, Any],
    script: dict[str, Any],
    out_audio_path: Path,
    ffmpeg_bin: str = "ffmpeg",
) -> dict[str, Any]:
    """Mix dry 48kHz VO + 3-Act CC0 Felt Score + Foley + Pre-Twist Silence -> Broadcast Master."""
    vo_stereo = apply_broadcast_voice_strip(_load_48k_stereo(vo_dry_path), sr=SR)
    vo_mono = np.mean(vo_stereo, axis=1)
    n_samples = len(vo_stereo)
    dur_s = n_samples / float(SR)

    tw = words_doc.get("twist_silence_window_ms")
    silence_win = (float(tw["start_ms"]), float(tw["end_ms"])) if tw else None
    mood = script.get("audio_mood") or {}
    bpm = float(mood.get("bpm", 68.0))
    arc = str(mood.get("arc", "noir_investigative"))
    key = str(mood.get("key", "Dm"))
    profile = get_score_arc_profile(arc, key)
    twist_s = (silence_win[0] / 1000.0) if silence_win else dur_s * 0.62
    twist_end_s = (silence_win[1] / 1000.0) if silence_win else twist_s + 0.26
    coda_s = resolve_coda_start_s(script, words_doc, twist_end_s, dur_s)

    ir = _load_48k_stereo(ROOT / "assets/instruments/dark_room_ir.wav")
    ir = (ir / (np.linalg.norm(ir, axis=0, keepdims=True) + 1e-9)).astype(np.float32)
    score = synthesize_3act_score(n_samples, silence_win, bpm=bpm, arc=arc, key=key, coda_start_s=coda_s, ir=ir)
    score += synthesize_act2_pulse(
        n_samples, dur_s * 0.24, twist_s, bpm=bpm, sr=SR, gain_scale=float(profile["pulse_gain"])
    )
    score = apply_vocal_pocket_eq(score, vo_mono, sr=SR, words_doc=words_doc)

    # Layer stereo CC0 Foley: dry sub_boom + desktop Foley with subtle take variation, 150Hz HPF & shared room glue
    foley_bus = np.zeros((n_samples, 2), dtype=np.float32)
    dry_foley = np.zeros((n_samples, 2), dtype=np.float32)
    foley_dir, foley_cache, foley_seen = ROOT / "assets/foley", {}, {}
    pitch_cycle = (0.0, 0.55, -0.45, 0.25)
    for ev in build_foley_events(script, words_doc):
        fname = ev["foley"]
        fpath = foley_dir / f"{fname}.wav"
        if not fpath.exists():
            continue
        if fname not in foley_cache:
            foley_cache[fname] = _load_48k_stereo(fpath)
        take_n = foley_seen.get(fname, 0)
        foley_seen[fname] = take_n + 1
        clip = foley_cache[fname]
        if fname != "sub_boom" and take_n > 0:
            clip = pitch_shift_resample(clip, pitch_cycle[take_n % len(pitch_cycle)])
        theta = (ev["pan"] + 1.0) * (math.pi * 0.25)
        panned = clip.copy()
        panned[:, 0] *= float(math.cos(theta)) * 1.414
        panned[:, 1] *= float(math.sin(theta)) * 1.414
        _place(dry_foley if fname == "sub_boom" else foley_bus, panned, ev["trigger_s"], gain=ev["gain"])

    if float(np.max(np.abs(foley_bus))) > 1e-5:
        b_hp, a_hp = butter(2, 150.0 / (0.5 * SR), btype="high")
        for ch in range(2):
            hp = filtfilt(b_hp, a_hp, foley_bus[:, ch].astype(np.float64)).astype(np.float32)
            wet = fftconvolve(hp, ir[:, ch], mode="full")[:n_samples].astype(np.float32)
            foley_bus[:, ch] = 0.86 * hp + 0.14 * wet
    foley_bus += dry_foley

    # Subtle 550ms rising low-end tension swell right before the 260ms twist silence
    if silence_win and silence_win[0] > 600.0:
        sw_end = int(round(silence_win[0] * SR / 1000.0))
        sw_len = int(SR * 0.55)
        sw_start = max(0, sw_end - sw_len)
        t_sw = np.linspace(0.0, 1.0, sw_end - sw_start, dtype=np.float32)
        swell = (t_sw**2.6) * np.sin(2.0 * np.pi * (73.4 * t_sw * 0.55)) * 0.045
        foley_bus[sw_start:sw_end] += swell[:, None]

    # Combine VO (close-mic centered) + subtle score bed (-12.4 dB below VO) + Stereo Foley
    score_norm = score / (float(np.sqrt(np.mean(score**2))) + 1e-9)
    vo_rms = float(np.sqrt(np.mean(vo_mono**2))) + 1e-9
    bed_scaled = score_norm * (vo_rms * 0.24)  # ~-12.4 dB below dry VO, preserves LRA 4.0-7.5 LU
    mix = vo_stereo + bed_scaled + foley_bus * (vo_rms / 0.18)  # track VO level so Foley/sub_boom never blast quiet TTS

    # Enforce sample-exact pre-twist hard silence window across ALL stems
    if silence_win:
        mix = apply_hard_silence_gate(mix, silence_win[0], silence_win[1])

    # Seamless loop seam micro-taper (5 ms at start & end -> zero click at wrap)
    edge = min(len(mix) // 4, int(SR * 0.005))
    mix[:edge] *= np.linspace(0.0, 1.0, edge, dtype=np.float32)[:, None]
    mix[-edge:] *= np.linspace(1.0, 0.0, edge, dtype=np.float32)[:, None]

    # Measure raw loudness without pre-clipping skew and enforce -14.0 LUFS + <= -1.05 dBTP True Peak
    with tempfile.TemporaryDirectory() as td:
        raw_wav, mid_wav = Path(td) / "pre_master.wav", Path(td) / "mid_master.wav"
        pre_scale = min(1.0, 0.99 / (float(np.max(np.abs(mix))) + 1e-9))
        sf.write(raw_wav, (mix * pre_scale).astype(np.float32), SR, subtype="PCM_24")
        pre = measure_ebur128_ffmpeg(raw_wav, ffmpeg_bin=ffmpeg_bin)
        mastered = (mix * pre_scale) * (10.0 ** ((-14.0 - pre["integrated_lufs"]) / 20.0))

        def _transparent_ceiling(sig: np.ndarray, ceil_lin: float = 0.86) -> np.ndarray:
            knee, mag = 0.78 * ceil_lin, np.abs(sig)
            over = mag > knee
            if not np.any(over):
                return sig
            out = sig.copy()
            out[over] = np.sign(sig[over]) * (knee + (ceil_lin - knee) * np.tanh((mag[over] - knee) / (ceil_lin - knee)))
            return out

        ceil = 10.0 ** (-1.2 / 20.0)
        mastered = _transparent_ceiling(mastered, ceil)
        sf.write(mid_wav, mastered.astype(np.float32), SR, subtype="PCM_24")
        mid = measure_ebur128_ffmpeg(mid_wav, ffmpeg_bin=ffmpeg_bin)
        delta_db = -14.0 - mid["integrated_lufs"]
        if mid["true_peak_dbtp"] > -1.05:
            ceil *= 10.0 ** ((-1.15 - mid["true_peak_dbtp"]) / 20.0)
        if abs(delta_db) > 0.05 or mid["true_peak_dbtp"] > -1.05:
            mastered = _transparent_ceiling(mastered * (10.0 ** (delta_db / 20.0)), ceil)
        if silence_win:
            mastered = apply_hard_silence_gate(mastered, silence_win[0], silence_win[1], ramp_ms=4.0)
        out_audio_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(out_audio_path, mastered.astype(np.float32), SR, subtype="PCM_24")

    metrics = measure_ebur128_ffmpeg(out_audio_path, ffmpeg_bin=ffmpeg_bin)
    if metrics["true_peak_dbtp"] > -1.05:
        mastered = mastered * (10.0 ** ((-1.10 - metrics["true_peak_dbtp"]) / 20.0))
        sf.write(out_audio_path, mastered.astype(np.float32), SR, subtype="PCM_24")
        metrics = measure_ebur128_ffmpeg(out_audio_path, ffmpeg_bin=ffmpeg_bin)
    if silence_win:
        i0 = max(0, int(round(silence_win[0] * SR / 1000.0)))
        i1 = min(len(mastered), int(round(silence_win[1] * SR / 1000.0)))
        seg = mastered[i0:i1]
        rms_sil = float(np.sqrt(np.mean(seg**2))) if seg.size else 0.0
        metrics["twist_silence_dbfs"] = round(20.0 * math.log10(max(rms_sil, 1e-6)), 2)
        metrics["twist_silence_ms"] = round(silence_win[1] - silence_win[0], 1)

    # Wrapped loop-boundary continuity check (peak sample-to-sample step across seam)
    metrics["loop_seam_delta_db"] = measure_loop_seam_db(mastered)
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Mix dry 2_vo_dry.wav + CC0 score + Foley -> 2_audio.wav ($0).")
    parser.add_argument("script_path", type=Path)
    args = parser.parse_args()
    sp = args.script_path.resolve()
    ep_dir = sp.parent
    vo_path, words_path = ep_dir / "2_vo_dry.wav", ep_dir / "2_words.json"
    if not vo_path.exists() or not words_path.exists():
        raise FileNotFoundError(f"Missing {vo_path} or {words_path}; run audio.py first.")
    script = json.loads(sp.read_text(encoding="utf-8"))
    words_doc = json.loads(words_path.read_text(encoding="utf-8"))
    metrics = mix_and_master_episode(vo_path, words_doc, script, ep_dir / "2_audio.wav")
    print(json.dumps({"mode": "score_engine_local", "cost_usd": 0.0, "master_metrics": metrics}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
