#!/usr/bin/env python3
"""Neutral FFmpeg ITU-R BS.1770-4 loudness measurement helper (shared without stage cross-imports)."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path


def measure_ebur128_ffmpeg(wav_path: Path, ffmpeg_bin: str = "ffmpeg") -> dict[str, float]:
    """Authoritative ITU-R BS.1770-4 measurement via FFmpeg ebur128=peak=true."""
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-i",
        str(wav_path),
        "-af",
        "ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    log = proc.stderr
    m_i = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", log)
    m_lra = re.findall(r"LRA:\s*(-?\d+(?:\.\d+)?)\s*LU", log)
    m_tp = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", log)
    return {
        "integrated_lufs": float(m_i[-1]) if m_i else -70.0,
        "lra_lu": float(m_lra[-1]) if m_lra else 0.0,
        "true_peak_dbtp": float(m_tp[-1]) if m_tp else 0.0,
    }
