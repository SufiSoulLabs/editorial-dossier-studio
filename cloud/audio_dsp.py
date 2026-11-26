"""Pure audio DSP helpers for Modal GPU workers: 48kHz stitch, EBU R128 mastering, 40ms loop preview."""

from __future__ import annotations

import io
import json
import re
import subprocess
from math import gcd
from pathlib import Path
from typing import Any


def trim_and_stitch_48khz(
    beat_wavs: list[tuple[bytes, int]],
    crossfade_ms: int = 12,
) -> bytes:
    """Resample beat WAVs to 48 kHz mono float32, trim edge silence, insert editorial pauses."""
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly

    target_sr = 48000
    segments: list[np.ndarray] = []

    for wav_bytes, pause_after_ms in beat_wavs:
        arr, sr = sf.read(io.BytesIO(wav_bytes), dtype="float32")
        if arr.ndim == 2:
            arr = np.mean(arr, axis=1)
        if sr != target_sr:
            g = gcd(target_sr, sr)
            arr = resample_poly(arr, target_sr // g, sr // g).astype(np.float32)

        active = np.where(np.abs(arr) > 0.008)[0]
        if active.size > 0:
            pad = int(0.025 * target_sr)
            arr = arr[max(0, int(active[0]) - pad) : min(len(arr), int(active[-1]) + pad)]

        fade = min(int((crossfade_ms / 1000.0) * target_sr), len(arr) // 4)
        if fade > 1:
            arr[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
            arr[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)

        segments.append(arr)
        if pause_after_ms > 0:
            segments.append(np.zeros(int((pause_after_ms / 1000.0) * target_sr), dtype=np.float32))

    full = np.concatenate(segments) if segments else np.zeros(target_sr, dtype=np.float32)
    peak = float(np.max(np.abs(full)))
    if peak > 1e-4:
        full = full * (0.85 / peak)
    out = io.BytesIO()
    sf.write(out, full, target_sr, format="WAV", subtype="PCM_24")
    return out.getvalue()


def two_pass_ebu_r128_master(in_wav: Path, out_wav: Path) -> tuple[float, float]:
    """Apply broadcast vocal polish + exact two-pass EBU R128 normalization (-14.0 LUFS / <= -1.0 dBTP)."""
    pre_chain = "highpass=f=85,equalizer=f=3500:t=q:w=1.2:g=2.0"
    p1 = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(in_wav),
            "-af", f"{pre_chain},loudnorm=I=-14.0:TP=-1.0:LRA=6.0:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{[\s\S]*?\}", p1.stderr.split("Parsed_loudnorm")[-1])
    stats: dict[str, Any] = json.loads(m.group(0)) if m else {}

    ln_args = (
        f"loudnorm=I=-14.0:TP=-1.0:LRA=6.0:linear=true:"
        f"measured_I={stats.get('input_i', '-18.0')}:"
        f"measured_TP={stats.get('input_tp', '-2.0')}:"
        f"measured_LRA={stats.get('input_lra', '6.0')}:"
        f"measured_thresh={stats.get('input_thresh', '-28.0')}:"
        f"offset={stats.get('target_offset', '0.0')}:print_format=json"
    )
    p2 = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(in_wav),
            "-af", f"{pre_chain},{ln_args}",
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s24le", str(out_wav),
        ],
        capture_output=True, text=True, check=True,
    )
    m2 = re.search(r"\{[\s\S]*?\}", p2.stderr.split("Parsed_loudnorm")[-1])
    final_stats = json.loads(m2.group(0)) if m2 else {}
    return float(final_stats.get("output_i", -14.0)), float(final_stats.get("output_tp", -1.1))


def build_40ms_loop_preview(master_wav: Path) -> tuple[bytes, float]:
    """Stitch last 4.0s -> 40ms equal-power crossfade -> first 4.0s for blind loop auditioning."""
    import numpy as np
    import soundfile as sf

    arr, sr = sf.read(str(master_wav), dtype="float32")
    duration_s = round(len(arr) / float(sr), 2)
    tail = arr[-min(len(arr), int(4.0 * sr)) :]
    head = arr[: min(len(arr), int(4.0 * sr))]
    xf = min(int(0.040 * sr), len(tail) // 4, len(head) // 4)
    if xf > 1:
        t = np.linspace(0.0, np.pi / 2.0, xf, dtype=np.float32)
        overlap = tail[-xf:] * np.cos(t) + head[:xf] * np.sin(t)
        loop_arr = np.concatenate([tail[:-xf], overlap, head[xf:]])
    else:
        loop_arr = np.concatenate([tail, head])
    buf = io.BytesIO()
    sf.write(buf, loop_arr, sr, format="WAV", subtype="PCM_24")
    return buf.getvalue(), duration_s
