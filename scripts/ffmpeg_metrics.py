#!/usr/bin/env python3
"""Neutral FFmpeg ITU-R BS.1770-4 loudness & cut-integrity frame auditor (shared without stage cross-imports)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent


def load_thresholds() -> dict[str, Any]:
    """Load Single Source of Truth numeric thresholds from config/thresholds.json (local or Modal /app)."""
    for cand in (_ROOT / "config/thresholds.json", Path("/app/config/thresholds.json")):
        if cand.exists():
            return json.loads(cand.read_text(encoding="utf-8"))
    raise FileNotFoundError("Missing config/thresholds.json SSOT file")


BANNED_GLOSS_PROMPT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("clear glass", re.compile(r"\bclear\s+glass\b", re.IGNORECASE)),
    ("carved wood", re.compile(r"\bcarved\s+(?:[a-z]+\s+)?wood\b", re.IGNORECASE)),
    ("ceramic", re.compile(r"\bceramic\b", re.IGNORECASE)),
    ("metallic", re.compile(r"\bmetallic\b", re.IGNORECASE)),
    ("glossy", re.compile(r"\bglossy\b", re.IGNORECASE)),
    ("3D", re.compile(r"\b3d\b", re.IGNORECASE)),
    ("chrome", re.compile(r"\bchrome\b", re.IGNORECASE)),
    ("shiny", re.compile(r"\bshiny\b", re.IGNORECASE)),
    ("polished", re.compile(r"\bpolished\b", re.IGNORECASE)),
    ("brushed brass", re.compile(r"\bbrushed\s+brass\b", re.IGNORECASE)),
)


def check_matte_prop_subject(subject: str) -> list[str]:
    """Return list of banned gloss/3D trigger terms found in a prop subject prompt."""
    txt = str(subject or "")
    return [label for label, pat in BANNED_GLOSS_PROMPT_PATTERNS if pat.search(txt)]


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


def audit_max_static_hold(
    vid_path: Path,
    tmp_dir: Path,
    *,
    max_hold_s: float | None = None,
    sample_step_s: float = 0.5,
    min_delta: float = 3.0,
) -> dict[str, Any]:
    """Measure longest static visual hold via 16x16 coarse stage layout (zero Pillow, immune to boil/breathe).

    Empirically calibrated on real masters: ep002 Champion = 4.5s (PASS), ep005 frozen closer = 9.0s (FAIL).
    """
    import numpy as np

    _ = tmp_dir  # retained in signature for call-site parity with audit_cut_and_tail_frames
    if max_hold_s is None:
        max_hold_s = float(load_thresholds()["max_static_hold_s"])
    fps = 1.0 / max(0.1, sample_step_s)
    vf = f"fps={fps:.4f},crop=824:680:64:420,scale=16:16:flags=area"
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(vid_path),
            "-vf", vf, "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    frame_bytes = 16 * 16
    n_frames = len(proc.stdout) // frame_bytes
    if n_frames < 2:
        return {"max_static_hold_s": 0.0, "static_hold_ok": True, "worst_window_s": [0.0, 0.0], "samples_checked": n_frames}

    frames = np.frombuffer(proc.stdout[: n_frames * frame_bytes], dtype=np.uint8).reshape(n_frames, 16, 16).astype(np.float32)
    anchor, anchor_idx = frames[0], 0
    max_run_s, worst_win = 0.0, [0.0, 0.0]
    for idx in range(1, n_frames):
        if float(np.mean(np.abs(frames[idx] - anchor))) < min_delta:
            run_s = (idx - anchor_idx) * sample_step_s
            if run_s > max_run_s:
                max_run_s = run_s
                worst_win = [round(anchor_idx * sample_step_s, 2), round(idx * sample_step_s, 2)]
        else:
            anchor, anchor_idx = frames[idx], idx

    return {
        "max_static_hold_s": round(max_run_s, 2),
        "static_hold_ok": bool(max_run_s <= max_hold_s),
        "worst_window_s": worst_win,
        "samples_checked": n_frames,
    }

