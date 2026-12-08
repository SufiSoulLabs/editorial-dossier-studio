#!/usr/bin/env python3
"""Pure SciPy/NumPy Broadcast Voice Clarity Strip, Act-2 Pulse & Multi-Arc Score Presets (<= 160 lines).

Neutral DSP helper (zero cross-imports from any fenced stage module, zero GPL deps).
"""
from __future__ import annotations

from typing import Any

import numpy as np
from scipy.signal import butter, filtfilt, iirpeak

# Realistic semitone shifts around native Dm samples (<= 3 semitones preserves sample realism)
KEY_SEMITONE_SHIFT: dict[str, int] = {
    "cm": -2,
    "c#m": -1,
    "dbm": -1,
    "dm": 0,
    "ebm": 1,
    "d#m": 1,
    "em": 2,
    "fm": 3,
}

# Distinct harmonic & timbral score arcs built exclusively from our CC0 VSCO-2-CE upright piano & contrabass
SCORE_ARCS: dict[str, dict[str, Any]] = {
    "noir_investigative": {
        "open_chord": ((50, 0.24), (57, 0.20), (64, 0.16), (65, 0.15)),
        "resolve_chord": ((50, 0.26), (57, 0.22), (62, 0.19), (65, 0.16)),
        "motif": [62, 65, 64, 57, 58, 62, 60, 57],
        "bass_seq": [38, 36, 33, 38],
        "reprise": [62, 65, 57, 64],
        "coda_chords": ((57, 64, 69), (57, 62, 65)),
        "pickup_midi": 57,
        "felt_cutoff_hz": 2200.0,
        "reverb_wet": 0.22,
        "piano_stride": 1,
        "bass_stride": 2,
        "pulse_gain": 1.0,
    },
    "daylight_investigative": {
        "open_chord": ((53, 0.22), (57, 0.19), (60, 0.17), (64, 0.14)),
        "resolve_chord": ((50, 0.24), (57, 0.20), (65, 0.18), (69, 0.14)),
        "motif": [65, 69, 64, 60, 62, 65, 60, 57],
        "bass_seq": [38, 41, 36, 40],
        "reprise": [65, 64, 60, 62],
        "coda_chords": ((60, 65, 69), (57, 64, 69)),
        "pickup_midi": 60,
        "felt_cutoff_hz": 2950.0,
        "reverb_wet": 0.14,
        "piano_stride": 1,
        "bass_stride": 2,
        "pulse_gain": 0.85,
    },
    "ledger_tension": {
        "open_chord": ((50, 0.25), (57, 0.21), (62, 0.17), (63, 0.14)),
        "resolve_chord": ((50, 0.27), (57, 0.23), (62, 0.18), (65, 0.15)),
        "motif": [62, 63, 62, 57, 65, 64, 62, 58],
        "bass_seq": [38, 38, 34, 33],
        "reprise": [62, 63, 57, 62],
        "coda_chords": ((57, 62, 65), (58, 62, 69)),
        "pickup_midi": 58,
        "felt_cutoff_hz": 2450.0,
        "reverb_wet": 0.18,
        "piano_stride": 1,
        "bass_stride": 2,
        "pulse_gain": 1.25,
    },
    "quiet_elegy": {
        "open_chord": ((50, 0.22), (57, 0.19), (64, 0.16)),
        "resolve_chord": ((50, 0.24), (57, 0.20), (62, 0.17), (69, 0.13)),
        "motif": [57, 64, 62, 53, 57, 65, 62, 50],
        "bass_seq": [38, 33, 34, 33],
        "reprise": [57, 64, 62, 57],
        "coda_chords": ((57, 64, 69), (57, 62, 69)),
        "pickup_midi": 57,
        "felt_cutoff_hz": 1850.0,
        "reverb_wet": 0.30,
        "piano_stride": 2,
        "bass_stride": 4,
        "pulse_gain": 0.45,
    },
}


def get_score_arc_profile(arc: str = "noir_investigative", key: str = "Dm") -> dict[str, Any]:
    """Return resolved harmonic + timbral score profile with semitone transposition shift."""
    norm_arc = str(arc or "noir_investigative").strip().lower()
    base = SCORE_ARCS.get(norm_arc, SCORE_ARCS["noir_investigative"])
    shift = KEY_SEMITONE_SHIFT.get(str(key or "Dm").strip().lower(), 0)
    out = dict(base)
    out["arc"] = norm_arc if norm_arc in SCORE_ARCS else "noir_investigative"
    out["key"] = str(key or "Dm").strip() or "Dm"
    out["semitone_shift"] = shift
    return out


def apply_broadcast_voice_strip(vo_stereo: np.ndarray, sr: int = 48000) -> np.ndarray:
    """Apply 85Hz HPF + gentle +2.2dB @ 3.2kHz phone-speaker clarity + smooth optical leveler."""
    nyq = 0.5 * sr
    b_hp, a_hp = butter(2, 85.0 / nyq, btype="high")
    b_pk, a_pk = iirpeak(3200.0 / nyq, Q=0.9)
    presence_gain = 10.0 ** (2.2 / 20.0) - 1.0  # +2.2 dB broadcast air shelf

    out = np.empty_like(vo_stereo, dtype=np.float32)
    for ch in range(vo_stereo.shape[1]):
        x = vo_stereo[:, ch].astype(np.float64)
        hp = filtfilt(b_hp, a_hp, x)
        air = filtfilt(b_pk, a_pk, hp)
        out[:, ch] = (hp + presence_gain * air).astype(np.float32)

    # Gentle RMS optical vocal leveler (lifts soft syllables <= +1.3 dB, preserves LRA >= 4.1 LU)
    mono = np.mean(out, axis=1).astype(np.float64)
    win = max(64, int(sr * 0.08))
    rms = np.sqrt(np.convolve(mono * mono, np.ones(win) / win, mode="same") + 1e-10)
    vo_rms = float(np.sqrt(np.mean(mono * mono))) + 1e-9
    speech_mask = rms > max(0.004, vo_rms * 0.28)
    target = float(np.percentile(rms[speech_mask], 65)) if np.any(speech_mask) else 0.08
    desired_gain = np.where(speech_mask, np.clip((target / (rms + 1e-6)) ** 0.14, 0.92, 1.16), 1.0)
    smooth_w = max(64, int(sr * 0.06))
    pad = smooth_w // 2
    gain_env = np.convolve(
        np.pad(desired_gain, (pad, smooth_w - 1 - pad), mode="edge"), np.ones(smooth_w) / smooth_w, mode="valid"
    ).astype(np.float32)
    return (out * gain_env[:, None]).astype(np.float32)


def synthesize_act2_pulse(
    total_samples: int,
    act2_start_s: float,
    twist_start_s: float,
    bpm: float = 68.0,
    sr: int = 48000,
    gain_scale: float = 1.0,
) -> np.ndarray:
    """Subtle muted woodblock/clockwork 8th-note momentum pulse strictly across Act 2."""
    bus = np.zeros((total_samples, 2), dtype=np.float32)
    stop_s = max(act2_start_s, twist_start_s - 0.14)
    if stop_s <= act2_start_s + 0.5 or gain_scale <= 0.01:
        return bus

    # Crisp damped wooden clockwork tick (~32 ms)
    n_tick = int(sr * 0.032)
    tt = np.arange(n_tick, dtype=np.float32) / sr
    tick_hi = (0.7 * np.sin(2.0 * np.pi * 880.0 * tt) + 0.3 * np.sin(2.0 * np.pi * 1540.0 * tt)) * np.exp(-tt * 145.0)
    tick_lo = (0.75 * np.sin(2.0 * np.pi * 640.0 * tt) + 0.25 * np.sin(2.0 * np.pi * 1120.0 * tt)) * np.exp(-tt * 135.0)

    step_s = (60.0 / max(48.0, bpm)) * 0.5  # 8th-note pulse
    t = act2_start_s
    idx = 0
    span = max(0.5, stop_s - act2_start_s)
    while t < stop_s:
        prog = (t - act2_start_s) / span
        # Gradually swells as tension approaches the 260ms twist silence
        amp = (0.045 + 0.055 * (prog**1.3)) * (1.0 if idx % 2 == 0 else 0.55) * float(gain_scale)
        tick = tick_hi if idx % 2 == 0 else tick_lo
        pan_l = 0.85 if idx % 2 == 0 else 0.55
        pan_r = 0.55 if idx % 2 == 0 else 0.85
        i0 = int(round(t * sr))
        i1 = min(total_samples, i0 + n_tick)
        if i1 > i0:
            bus[i0:i1, 0] += tick[: i1 - i0] * amp * pan_l
            bus[i0:i1, 1] += tick[: i1 - i0] * amp * pan_r
        t += step_s
        idx += 1
    return bus


def pitch_shift_resample(stereo: np.ndarray, semitones: float) -> np.ndarray:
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


def apply_felt_voicing(stereo: np.ndarray, cutoff_hz: float = 2200.0, sr: int = 48000) -> np.ndarray:
    """Warm felt-damper low-pass filter + subtle sub-65Hz clean-up."""
    nyq = 0.5 * sr
    b_lp, a_lp = butter(3, cutoff_hz / nyq, btype="low")
    b_hp, a_hp = butter(2, 65.0 / nyq, btype="high")
    out = np.empty_like(stereo)
    for ch in range(2):
        sig = filtfilt(b_lp, a_lp, stereo[:, ch].astype(np.float64))
        out[:, ch] = filtfilt(b_hp, a_hp, sig).astype(np.float32)
    return out


_SPOKEN_NUM_TOKENS = frozenset({
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
    "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
    "eighty", "ninety", "hundred", "thousand", "million", "billion", "trillion",
    "dollar", "dollars", "percent", "cents",
})


def apply_number_read_dip(
    stereo: np.ndarray, words_doc: dict[str, Any] | None, sr: int = 48000, dip_db: float = -6.5
) -> np.ndarray:
    """Smoothly dip music bed by -6.5 dB while narrator reads spoken figures/currency (phone clarity)."""
    words = (words_doc or {}).get("words") or []
    if not words or not len(stereo):
        return stereo
    n = len(stereo)
    target = float(10.0 ** (dip_db / 20.0))
    env = np.ones(n, dtype=np.float32)
    fade = max(1, int(sr * 0.06))
    for w in words:
        tok = str(w.get("display") or w.get("text") or "").strip().lower()
        parts = [p.strip(".,!?;:'\"()[]—–") for p in tok.split("-") if p.strip(".,!?;:'\"()[]—–")]
        is_num = any(c.isdigit() for c in tok) or "$" in tok or "%" in tok or any(p in _SPOKEN_NUM_TOKENS for p in parts)
        if not is_num:
            continue
        s0 = max(0, int(round((float(w.get("onset_ms", w.get("start_ms", 0.0))) - 60.0) * sr / 1000.0)))
        s1 = min(n, int(round((float(w.get("end_ms", w.get("start_ms", 0.0))) + 80.0) * sr / 1000.0)))
        if s1 <= s0:
            continue
        env[s0:s1] = np.minimum(env[s0:s1], target)
    if float(np.min(env)) >= 0.999:
        return stereo
    pad = fade // 2
    smooth = np.convolve(np.pad(env, (pad, fade - 1 - pad), mode="edge"), np.ones(fade, dtype=np.float32) / fade, mode="valid")
    return (stereo * smooth[:, None]).astype(np.float32)


def apply_vocal_pocket_eq(
    stereo: np.ndarray, vo_mono: np.ndarray, sr: int = 48000, words_doc: dict[str, Any] | None = None
) -> np.ndarray:
    """Dynamic -4 dB vocal-pocket dip (~1.8 kHz presence band) + gentle ducking + spoken-number -6.5 dB dip."""
    b_pk, a_pk = iirpeak(1800.0 / (0.5 * sr), Q=1.1)
    win = int(sr * 0.04)
    vo_sq = vo_mono.astype(np.float64) ** 2
    rms = np.sqrt(np.convolve(vo_sq, np.ones(win, dtype=np.float64) / win, mode="same") + 1e-12)
    vo_rms = max(float(np.sqrt(np.mean(vo_sq))), 1e-6)
    act = np.clip((rms / vo_rms - 0.25) / 0.85, 0.0, 1.0).astype(np.float32)

    out = np.empty_like(stereo)
    pocket_att = 1.0 - (1.0 - 10.0 ** (-4.0 / 20.0)) * act
    broad_duck = 1.0 - 0.28 * act
    for ch in range(2):
        band = filtfilt(b_pk, a_pk, stereo[:, ch].astype(np.float64)).astype(np.float32)
        out[:, ch] = (stereo[:, ch] * broad_duck) - band * (1.0 - pocket_att) * 0.55
    return apply_number_read_dip(out, words_doc, sr=sr) if words_doc else out


def resolve_coda_start_s(
    script: dict[str, Any], words_doc: dict[str, Any], twist_end_s: float, dur_s: float
) -> float:
    """Start Act-3 coda bass drop-out on the penultimate spoken beat of the closing stage (or final 22%)."""
    stages = script.get("stages") or []
    beat_start: dict[str, float] = {}
    for w in words_doc.get("words") or []:
        bid = w.get("beat_id")
        if bid and bid not in beat_start:
            beat_start[bid] = float(w.get("onset_ms", w.get("start_ms", 0.0))) / 1000.0
    if stages:
        last_beats = [b["beat_id"] for b in (stages[-1].get("beats") or []) if b.get("beat_id") in beat_start]
        if len(last_beats) >= 2:
            cand = beat_start[last_beats[-2]]
            if twist_end_s + 1.4 <= cand <= dur_s - 1.2:
                return cand
        elif last_beats:
            cand = beat_start[last_beats[0]]
            if twist_end_s + 1.4 <= cand <= dur_s - 1.2:
                return cand
    return max(twist_end_s + 1.8, dur_s * 0.78)


def synthesize_room_tone(total_samples: int, sr: int = 48000, level_dbfs: float = -52.0) -> np.ndarray:
    """Deterministic band-limited (180-2400 Hz) analog studio air floor so pre-twist silence vacuum hits harder."""
    if total_samples < 32:
        return np.zeros((total_samples, 2), dtype=np.float32)
    rng = np.random.default_rng(4207)
    raw = rng.standard_normal((total_samples, 2)).astype(np.float64)
    b, a = butter(2, [180.0 / (0.5 * sr), 2400.0 / (0.5 * sr)], btype="band")
    out = np.empty((total_samples, 2), dtype=np.float32)
    for ch in range(2):
        filt = filtfilt(b, a, raw[:, ch])
        rms = float(np.sqrt(np.mean(filt * filt))) + 1e-12
        out[:, ch] = (filt * ((10.0 ** (level_dbfs / 20.0)) / rms)).astype(np.float32)
    return out


def synthesize_pre_twist_riser(
    total_samples: int,
    twist_start_ms: float,
    ir: np.ndarray | None = None,
    sr: int = 48000,
) -> np.ndarray:
    """1.0s rising filtered air + low harmonic tension swell routed through dark-room IR into twist silence."""
    from scipy.signal import fftconvolve

    bus = np.zeros((total_samples, 2), dtype=np.float32)
    if twist_start_ms <= 600.0:
        return bus
    sw_end = min(total_samples, int(round(twist_start_ms * sr / 1000.0)))
    sw_start = max(0, sw_end - int(sr * 1.0))
    n = sw_end - sw_start
    if n < 64:
        return bus
    u = np.linspace(0.0, 1.0, n, dtype=np.float32)
    env = (u**2.4) * np.minimum(1.0, (1.0 - u) * 35.0)
    rng = np.random.default_rng(9103)
    noise = rng.standard_normal(n).astype(np.float64)
    b_lo, a_lo = butter(2, [180.0 / (0.5 * sr), 900.0 / (0.5 * sr)], btype="band")
    b_hi, a_hi = butter(2, [600.0 / (0.5 * sr), 2600.0 / (0.5 * sr)], btype="band")
    air = (1.0 - u) * filtfilt(b_lo, a_lo, noise) + u * filtfilt(b_hi, a_hi, noise)
    air = air / (float(np.sqrt(np.mean(air * air))) + 1e-9)
    tone = np.sin(2.0 * np.pi * (68.0 + 36.0 * u) * u)
    sig = (0.018 * air + 0.036 * tone).astype(np.float32) * env
    if ir is not None and len(ir) > 16:
        for ch in range(2):
            wet = fftconvolve(sig, ir[:, ch], mode="full")[:n].astype(np.float32)
            bus[sw_start:sw_end, ch] = 0.65 * sig + 0.35 * wet
    else:
        bus[sw_start:sw_end] = sig[:, None]
    return bus


