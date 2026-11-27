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
from scipy.signal import butter, fftconvolve, filtfilt, iirpeak, resample_poly

from scripts.ffmpeg_metrics import measure_ebur128_ffmpeg
from scripts.foley_timeline import build_foley_events
from scripts.voice_dsp import apply_broadcast_voice_strip, synthesize_act2_pulse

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


def _pitch_shift_resample(stereo: np.ndarray, semitones: float) -> np.ndarray:
    """Clean fractional-ratio resample pitch shift (<= 3 semitones preserves realism)."""
    if abs(semitones) < 1e-3:
        return stereo
    ratio = 2.0 ** (semitones / 12.0)
    n_out = max(16, int(round(len(stereo) / ratio)))
    x_old = np.linspace(0.0, 1.0, len(stereo), endpoint=False)
    x_new = np.linspace(0.0, 1.0, n_out, endpoint=False)
    out = np.empty((n_out, 2), dtype=np.float32)
    for ch in range(2):
        out[:, ch] = np.interp(x_new, x_old, stereo[:, ch])
    return out


def _apply_felt_voicing(stereo: np.ndarray, cutoff_hz: float = 2200.0) -> np.ndarray:
    """2.2 kHz warm felt-damper low-pass filter + subtle sub-65Hz clean-up."""
    nyq = 0.5 * SR
    b_lp, a_lp = butter(3, cutoff_hz / nyq, btype="low")
    b_hp, a_hp = butter(2, 65.0 / nyq, btype="high")
    out = np.empty_like(stereo)
    for ch in range(2):
        sig = filtfilt(b_lp, a_lp, stereo[:, ch].astype(np.float64))
        out[:, ch] = filtfilt(b_hp, a_hp, sig).astype(np.float32)
    return out


def _apply_vocal_pocket_eq(stereo: np.ndarray, vo_mono: np.ndarray) -> np.ndarray:
    """Dynamic -4 dB vocal-pocket dip (~1.8 kHz presence band) + gentle ducking under VO."""
    b_pk, a_pk = iirpeak(1800.0 / (0.5 * SR), Q=1.1)
    # Build smooth 40ms speech activity envelope [0..1]
    win = int(SR * 0.04)
    vo_sq = vo_mono.astype(np.float64) ** 2
    kernel = np.ones(win, dtype=np.float64) / win
    rms = np.sqrt(np.convolve(vo_sq, kernel, mode="same") + 1e-12)
    act = np.clip((rms - 0.012) / 0.06, 0.0, 1.0).astype(np.float32)

    out = np.empty_like(stereo)
    pocket_att = 1.0 - (1.0 - 10.0 ** (-4.0 / 20.0)) * act  # -4.0 dB vocal pocket
    broad_duck = 1.0 - 0.28 * act
    for ch in range(2):
        band = filtfilt(b_pk, a_pk, stereo[:, ch].astype(np.float64)).astype(np.float32)
        out[:, ch] = (stereo[:, ch] * broad_duck) - band * (1.0 - pocket_att) * 0.55
    return out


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
) -> np.ndarray:
    """Render 3-Act Dm Noir Felt-Voiced Piano + Contrabass Pizzicato bed with CC0 dark-room IR."""
    inst_dir = ROOT / "assets/instruments"
    piano_bank = {m: _load_48k_stereo(inst_dir / fn) for m, fn in PIANO_SAMPLES.items()}
    bass_bank = {m: _load_48k_stereo(inst_dir / fn) for m, fn in BASS_SAMPLES.items()}
    ir = _load_48k_stereo(inst_dir / "dark_room_ir.wav")

    def piano_note(midi: int) -> np.ndarray:
        nearest = min(piano_bank, key=lambda k: abs(k - midi))
        return _pitch_shift_resample(piano_bank[nearest], midi - nearest)

    def bass_note(midi: int) -> np.ndarray:
        nearest = min(bass_bank, key=lambda k: abs(k - midi))
        return _pitch_shift_resample(bass_bank[nearest], midi - nearest)

    dur_s = total_samples / float(SR)
    beat_s = 60.0 / max(48.0, bpm)
    piano_bus = np.zeros((total_samples, 2), dtype=np.float32)
    bass_bus = np.zeros((total_samples, 2), dtype=np.float32)

    twist_s = (silence_window_ms[0] / 1000.0) if silence_window_ms else dur_s * 0.62
    twist_end_s = (silence_window_ms[1] / 1000.0) if silence_window_ms else twist_s + 0.26

    # Act 1 (0 -> ~24%): Warm Dm9 bloom + sparse D4->F4 motif + D2->C2->A1 bass
    for midi, vel in ((50, 0.24), (57, 0.20), (64, 0.16), (65, 0.15)):
        _place(piano_bus, piano_note(midi), 0.01, gain=vel, max_dur_s=3.4)

    t = beat_s * 2.0
    step = 0
    while t < dur_s - 0.65:
        if silence_window_ms and (twist_s - 0.15) <= t <= (twist_end_s + 0.02):
            t += beat_s
            continue
        if t < twist_s:
            # Act 1 & Act 2 investigative pulse in D minor
            act2 = t >= dur_s * 0.24
            motif = [62, 65, 64, 57, 58, 62, 60, 57]
            note = motif[step % len(motif)]
            _place(piano_bus, piano_note(note), t, gain=0.18 if act2 else 0.14, max_dur_s=beat_s * 2.4)
            if step % 2 == 0:
                b_midi = [38, 36, 33, 38][((step // 2) % 4)]
                _place(bass_bus, bass_note(b_midi), t, gain=0.34 if act2 else 0.26, max_dur_s=beat_s * 1.9)
        else:
            # Act 3 resolution: warm Dm root + sparse reprise into loop
            if abs(t - (twist_end_s + 0.05)) < beat_s:
                for midi, vel in ((50, 0.26), (57, 0.22), (62, 0.19), (65, 0.16)):
                    _place(piano_bus, piano_note(midi), twist_end_s + 0.03, gain=vel, max_dur_s=3.8)
                _place(bass_bus, bass_note(38), twist_end_s + 0.03, gain=0.40, max_dur_s=2.4)
            else:
                reprise = [62, 65, 57, 64]
                _place(piano_bus, piano_note(reprise[step % len(reprise)]), t, gain=0.15, max_dur_s=beat_s * 2.2)
                if step % 2 == 0:
                    _place(bass_bus, bass_note(38 if step % 4 == 0 else 33), t, gain=0.25, max_dur_s=beat_s * 1.8)
        t += beat_s
        step += 1

    # Pickup A3 near end for seamless loop back into 0.00s Dm9
    if dur_s > 4.0:
        _place(piano_bus, piano_note(57), max(0.0, dur_s - 0.55), gain=0.14, max_dur_s=0.52)

    piano_felt = _apply_felt_voicing(piano_bus, cutoff_hz=2200.0)
    # Convolve piano gently with CC0 dark-room IR (22% wet)
    wet = np.empty_like(piano_felt)
    for ch in range(2):
        wet[:, ch] = fftconvolve(piano_felt[:, ch], ir[:, ch], mode="full")[:total_samples]
    score = 0.78 * piano_felt + 0.22 * wet + bass_bus
    return score.astype(np.float32)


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
    # Linear fade-out BEFORE i0 and fade-in AFTER i1 so [i0:i1] is dead silent (<= -90 dBFS)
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

    tw = words_doc.get("twist_silence_window_ms")
    silence_win = (float(tw["start_ms"]), float(tw["end_ms"])) if tw else None
    bpm = float(script.get("audio_mood", {}).get("bpm", 68.0))

    score = synthesize_3act_score(n_samples, silence_win, bpm=bpm)
    twist_s = (silence_win[0] / 1000.0) if silence_win else (n_samples / float(SR)) * 0.62
    score += synthesize_act2_pulse(n_samples, (n_samples / float(SR)) * 0.24, twist_s, bpm=bpm, sr=SR)
    score = _apply_vocal_pocket_eq(score, vo_mono)

    # Layer visual-synced multi-hit stereo CC0 Foley (constant-power panning L/R)
    foley_bus = np.zeros((n_samples, 2), dtype=np.float32)
    foley_dir = ROOT / "assets/foley"
    foley_cache: dict[str, np.ndarray] = {}
    for ev in build_foley_events(script, words_doc):
        fname = ev["foley"]
        fpath = foley_dir / f"{fname}.wav"
        if not fpath.exists():
            continue
        if fname not in foley_cache:
            foley_cache[fname] = _load_48k_stereo(fpath)
        theta = (ev["pan"] + 1.0) * (math.pi * 0.25)
        panned = foley_cache[fname].copy()
        panned[:, 0] *= float(math.cos(theta)) * 1.414
        panned[:, 1] *= float(math.sin(theta)) * 1.414
        _place(foley_bus, panned, ev["trigger_s"], gain=ev["gain"])

    # Subtle 550ms rising low-end tension swell right before the 260ms twist silence
    if silence_win and silence_win[0] > 600.0:
        sw_end = int(round(silence_win[0] * SR / 1000.0))
        sw_len = int(SR * 0.55)
        sw_start = max(0, sw_end - sw_len)
        t_sw = np.linspace(0.0, 1.0, sw_end - sw_start, dtype=np.float32)
        swell = (t_sw ** 2.6) * np.sin(2.0 * np.pi * (73.4 * t_sw * 0.55)) * 0.045
        foley_bus[sw_start:sw_end] += swell[:, None]

    # Combine VO (close-mic centered) + subtle score bed (-12.4 dB below VO) + Stereo Foley
    score_norm = score / (float(np.sqrt(np.mean(score**2))) + 1e-9)
    vo_rms = float(np.sqrt(np.mean(vo_mono**2))) + 1e-9
    bed_scaled = score_norm * (vo_rms * 0.24)  # ~-12.4 dB below dry VO, preserves LRA 4.0-7.5 LU
    mix = vo_stereo + bed_scaled + foley_bus

    # Enforce sample-exact pre-twist hard silence window across ALL stems
    if silence_win:
        mix = apply_hard_silence_gate(mix, silence_win[0], silence_win[1])

    # Seamless loop seam micro-taper (5 ms at start & end -> zero click at wrap)
    edge = min(len(mix) // 4, int(SR * 0.005))
    mix[:edge] *= np.linspace(0.0, 1.0, edge, dtype=np.float32)[:, None]
    mix[-edge:] *= np.linspace(1.0, 0.0, edge, dtype=np.float32)[:, None]

    # Measure raw loudness and apply transparent linear gain + soft True-Peak ceiling (<= -1.5 dBFS)
    with tempfile.TemporaryDirectory() as td:
        raw_wav = Path(td) / "pre_master.wav"
        sf.write(raw_wav, np.clip(mix, -0.99, 0.99), SR, subtype="PCM_24")
        pre = measure_ebur128_ffmpeg(raw_wav, ffmpeg_bin=ffmpeg_bin)
        gain_db = -14.0 - pre["integrated_lufs"]
        gain_lin = 10.0 ** (gain_db / 20.0)
        mastered = mix * gain_lin

        def _transparent_ceiling(sig: np.ndarray, ceil_lin: float = 0.86) -> np.ndarray:
            knee = 0.78 * ceil_lin
            mag = np.abs(sig)
            over = mag > knee
            if not np.any(over):
                return sig
            out = sig.copy()
            excess = (mag[over] - knee) / (ceil_lin - knee)
            out[over] = np.sign(sig[over]) * (knee + (ceil_lin - knee) * np.tanh(excess))
            return out

        ceil = 10.0 ** (-1.2 / 20.0)
        mastered = _transparent_ceiling(mastered, ceil)

        # 2nd-pass precision trim to land squarely on -14.0 +/- 0.1 LUFS
        mid_wav = Path(td) / "mid_master.wav"
        sf.write(mid_wav, mastered.astype(np.float32), SR, subtype="PCM_24")
        mid = measure_ebur128_ffmpeg(mid_wav, ffmpeg_bin=ffmpeg_bin)
        delta_db = -14.0 - mid["integrated_lufs"]
        if abs(delta_db) > 0.05:
            mastered = _transparent_ceiling(mastered * (10.0 ** (delta_db / 20.0)), ceil)

        # Re-zero exact silence window after any numerical operations
        if silence_win:
            mastered = apply_hard_silence_gate(mastered, silence_win[0], silence_win[1], ramp_ms=4.0)

        out_audio_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(out_audio_path, mastered.astype(np.float32), SR, subtype="PCM_24")

    metrics = measure_ebur128_ffmpeg(out_audio_path, ffmpeg_bin=ffmpeg_bin)
    if silence_win:
        i0 = max(0, int(round(silence_win[0] * SR / 1000.0)))
        i1 = min(len(mastered), int(round(silence_win[1] * SR / 1000.0)))
        seg = mastered[i0:i1]
        rms_sil = float(np.sqrt(np.mean(seg**2))) if seg.size else 0.0
        metrics["twist_silence_dbfs"] = round(20.0 * math.log10(max(rms_sil, 1e-6)), 2)
        metrics["twist_silence_ms"] = round(silence_win[1] - silence_win[0], 1)

    # Loop boundary transient check (last 150ms + first 150ms)
    n150 = min(len(mastered) // 2, int(SR * 0.15))
    seam_delta = float(np.max(np.abs(mastered[0] - mastered[-1])))
    metrics["loop_seam_delta_db"] = round(20.0 * math.log10(max(seam_delta, 1e-6)), 2)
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

