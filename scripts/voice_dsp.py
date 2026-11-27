#!/usr/bin/env python3
"""Pure SciPy/NumPy Broadcast Voice Clarity Strip & Act-2 Clockwork Escalation Pulse (<= 85 lines).

Neutral DSP helper (zero cross-imports from any fenced stage module, zero GPL deps).
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, filtfilt, iirpeak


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
    speech_mask = rms > 0.015
    target = float(np.percentile(rms[speech_mask], 65)) if np.any(speech_mask) else 0.08
    desired_gain = np.where(speech_mask, np.clip((target / (rms + 1e-6)) ** 0.14, 0.92, 1.16), 1.0)
    smooth_w = max(64, int(sr * 0.06))
    gain_env = np.convolve(desired_gain, np.ones(smooth_w) / smooth_w, mode="same").astype(np.float32)
    return (out * gain_env[:, None]).astype(np.float32)


def synthesize_act2_pulse(
    total_samples: int,
    act2_start_s: float,
    twist_start_s: float,
    bpm: float = 68.0,
    sr: int = 48000,
) -> np.ndarray:
    """Subtle muted woodblock/clockwork 8th-note momentum pulse strictly across Act 2."""
    bus = np.zeros((total_samples, 2), dtype=np.float32)
    stop_s = max(act2_start_s, twist_start_s - 0.14)
    if stop_s <= act2_start_s + 0.5:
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
        amp = (0.045 + 0.055 * (prog ** 1.3)) * (1.0 if idx % 2 == 0 else 0.55)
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
