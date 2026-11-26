"""Procedural CC0 Tactile Foley Generator & 3-Act Sidechain Mixer (48 kHz Stereo float32)."""

from __future__ import annotations

from typing import Any

SR = 48000


def synth_cc0_foley(sample_id: str, seed: int = 42) -> Any:
    """Synthesize crisp <1ms-attack tactile documentary Foley primitives (100% original CC0 DSP)."""
    import numpy as np
    from scipy.signal import butter, sosfilt

    rng = np.random.default_rng(seed)
    if sample_id.startswith("cc0_stamp_heavy"):
        n = int(0.18 * SR)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 105.0 * np.exp(-t * 14.0) + 46.0
        body = np.sin(2.0 * np.pi * np.cumsum(freq) / SR) * np.exp(-t * 22.0)
        click = rng.normal(0.0, 0.35, n).astype(np.float32) * np.exp(-t * 140.0)
        sos = butter(2, [900, 3200], btype="bandpass", fs=SR, output="sos")
        return np.clip(0.85 * body + 0.55 * sosfilt(sos, click), -0.95, 0.95).astype(np.float32)

    if sample_id.startswith("cc0_sub_impact"):
        n = int(0.45 * SR)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 76.0 * np.exp(-t * 6.5) + 34.0
        sub = np.sin(2.0 * np.pi * np.cumsum(freq) / SR) * np.exp(-t * 7.5)
        punch = np.sin(2.0 * np.pi * 130.0 * t) * np.exp(-t * 48.0) * 0.45
        return np.clip(0.9 * sub + punch, -0.95, 0.95).astype(np.float32)

    if sample_id.startswith("cc0_highlighter_swipe"):
        n = int(0.15 * SR)
        t = np.arange(n, dtype=np.float32) / SR
        noise = rng.normal(0.0, 0.6, n).astype(np.float32)
        sos = butter(3, [1400, 3600], btype="bandpass", fs=SR, output="sos")
        env = np.sin(np.pi * np.clip(t / 0.15, 0.0, 1.0)) ** 1.4
        return np.clip(sosfilt(sos, noise) * env * 0.9, -0.95, 0.95).astype(np.float32)

    if sample_id.startswith("cc0_paper_feed"):
        n = int(0.22 * SR)
        t = np.arange(n, dtype=np.float32) / SR
        noise = rng.normal(0.0, 0.5, n).astype(np.float32)
        sos = butter(2, [1800, 6200], btype="bandpass", fs=SR, output="sos")
        env = np.exp(-t * 15.0) * (1.0 - np.exp(-t * 220.0))
        return np.clip(sosfilt(sos, noise) * env * 1.1, -0.95, 0.95).astype(np.float32)

    # Default: crisp mechanical ledger click (cc0_mech_click_*)
    n = int(0.045 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    tone = (np.sin(2.0 * np.pi * 2900.0 * t) + 0.6 * np.sin(2.0 * np.pi * 1450.0 * t)) * np.exp(-t * 110.0)
    return np.clip(tone * 0.55, -0.95, 0.95).astype(np.float32)


def mix_3act_stereo_master(
    voice_mono: Any,
    bed_stereo: Any | None,
    foley_events: list[dict],
    silence_pockets: list[dict],
) -> Any:
    """Mix 48kHz voice + sidechain-ducked ACE-Step stereo bed + pre-twist silence + CC0 Foley."""
    import numpy as np

    n = len(voice_mono)
    out = np.stack([voice_mono, voice_mono], axis=1).astype(np.float32)

    if bed_stereo is not None and len(bed_stereo) > 0:
        if bed_stereo.ndim == 1:
            bed_stereo = np.stack([bed_stereo, bed_stereo], axis=1)
        if len(bed_stereo) < n:
            reps = (n // len(bed_stereo)) + 1
            bed = np.tile(bed_stereo, (reps, 1))[:n]
        else:
            bed = bed_stereo[:n].copy()

        # Compute voice RMS envelope (25ms window) for smooth -11 dB sidechain ducking
        win = int(0.025 * SR)
        sq = voice_mono.astype(np.float32) ** 2
        rms = np.sqrt(np.convolve(sq, np.ones(win, dtype=np.float32) / win, mode="same") + 1e-9)
        speech_active = np.clip((rms - 0.012) / 0.035, 0.0, 1.0)
        # Smooth release (~180ms)
        rel = int(0.180 * SR)
        duck_ctrl = np.convolve(speech_active, np.ones(rel, dtype=np.float32) / rel, mode="same")
        duck_ctrl = np.clip(duck_ctrl * 1.4, 0.0, 1.0)

        # Base bed gain (~-17 dB) ducking down ~-10 dB under active speech
        base_gain = 10.0 ** (-17.0 / 20.0)
        duck_gain = 10.0 ** (-10.0 / 20.0)
        gain_curve = base_gain * (1.0 - duck_ctrl * (1.0 - duck_gain))

        # Apply hard pre-twist silence pockets (180-300ms music drop with 12ms ramps)
        ramp = int(0.012 * SR)
        for p in silence_pockets:
            s0 = max(0, int((p["start_ms"] / 1000.0) * SR))
            s1 = min(n, int((p["end_ms"] / 1000.0) * SR))
            if s1 > s0:
                gain_curve[s0:s1] = 0.0
                if s0 >= ramp:
                    gain_curve[s0 - ramp : s0] *= np.linspace(1.0, 0.0, ramp, dtype=np.float32)
                if s1 + ramp <= n:
                    gain_curve[s1 : s1 + ramp] *= np.linspace(0.0, 1.0, ramp, dtype=np.float32)

        # Gentle 40ms head/tail fades on bed for seamless looping
        edge = min(int(0.040 * SR), n // 8)
        if edge > 1:
            gain_curve[:edge] *= np.linspace(0.3, 1.0, edge, dtype=np.float32)
            gain_curve[-edge:] *= np.linspace(1.0, 0.3, edge, dtype=np.float32)

        out += bed * gain_curve[:, None]

    # Overlay sample-exact CC0 Foley transients
    for idx, ev in enumerate(foley_events):
        sig = synth_cc0_foley(ev["sample_id"], seed=100 + idx)
        amp = 10.0 ** (float(ev.get("gain_db", -7.0)) / 20.0)
        pan = float(ev.get("pan", 0.0))
        l_gain = amp * np.sqrt(0.5 * (1.0 - pan))
        r_gain = amp * np.sqrt(0.5 * (1.0 + pan))
        start = max(0, int((int(ev["trigger_ms"]) / 1000.0) * SR))
        end = min(n, start + len(sig))
        if end > start:
            chunk = sig[: end - start]
            out[start:end, 0] += chunk * l_gain
            out[start:end, 1] += chunk * r_gain

    peak = float(np.max(np.abs(out)))
    if peak > 0.95:
        out *= 0.92 / peak
    return out
