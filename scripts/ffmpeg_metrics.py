#!/usr/bin/env python3
"""Neutral FFmpeg ITU-R BS.1770-4 loudness & cut-integrity frame auditor (shared without stage cross-imports)."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any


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


def _lane2_stage_std(img_path: Path) -> float:
    import numpy as np
    from PIL import Image

    arr = np.asarray(Image.open(img_path).convert("RGB"), dtype=np.float32)
    return round(float(np.std(arr[378:1206, 64:888])), 2)


def audit_cut_and_tail_frames(
    vid_path: Path,
    direction: dict[str, Any],
    tmp_dir: Path,
    *,
    ocr_fn: Any = None,
    min_std: float = 12.0,
) -> dict[str, Any]:
    """Verify non-blank final frame AND +-6 frame windows around EVERY stage cut."""
    tail_p = tmp_dir / "final_frame.png"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-sseof", "-0.15", "-i", str(vid_path), "-frames:v", "1", str(tail_p)],
        check=True,
    )
    tail_std = _lane2_stage_std(tail_p)
    tail_ocr_ok = True
    if ocr_fn is not None:
        tail_ocr, _ = ocr_fn(str(tail_p))
        tail_ocr_ok = bool(tail_ocr and len(tail_ocr) > 0)
    final_non_blank = bool(tail_std >= min_std and tail_ocr_ok)

    fps = float(direction.get("fps") or 30.0)
    total_f = int(direction.get("total_frames") or 1)
    stages = direction.get("stages") or []
    failed_cuts: list[dict[str, Any]] = []
    min_cut_std = 999.0
    checked = 0

    for st in stages[1:]:
        cut_f = int(st.get("start_frame") or 0)
        sid = str(st.get("stage_id", "?"))
        for off in (-6, -3, 0, 3, 6):
            f_idx = max(0, min(total_f - 1, cut_f + off))
            t_s = f_idx / fps
            fp = tmp_dir / f"cut_{sid}_{f_idx}.png"
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t_s:.4f}", "-i", str(vid_path), "-frames:v", "1", str(fp)],
                check=True,
            )
            st_std = _lane2_stage_std(fp)
            checked += 1
            min_cut_std = min(min_cut_std, st_std)
            if st_std < min_std:
                failed_cuts.append({"stage_id": sid, "frame": f_idx, "offset_f": off, "stage_std": st_std})

    return {
        "final_frame_stage_std": tail_std,
        "final_frame_non_blank": final_non_blank,
        "cut_frames_checked": checked,
        "min_cut_stage_std": round(min_cut_std, 2) if checked else tail_std,
        "cuts_zero_blank": len(failed_cuts) == 0,
        "failed_cuts": failed_cuts[:5],
    }
