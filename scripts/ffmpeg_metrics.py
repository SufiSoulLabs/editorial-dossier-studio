#!/usr/bin/env python3
"""Neutral FFmpeg ITU-R BS.1770-4 loudness & cut-integrity frame auditor (shared without stage cross-imports)."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_thresholds() -> dict[str, Any]:
    """Load Single Source of Truth numeric thresholds from config/thresholds.json (local or Modal /app)."""
    for cand in (_ROOT / "config/thresholds.json", Path("/app/config/thresholds.json")):
        if cand.exists():
            return json.loads(cand.read_text(encoding="utf-8"))
    raise FileNotFoundError("Missing config/thresholds.json SSOT file")


def measure_loop_seam_db(arr: Any, window: int = 4) -> float:
    """Measure peak sample-to-sample step (dBFS) across the wrapped loop boundary."""
    import math
    import numpy as np

    a = np.asarray(arr, dtype=np.float32)
    if a.shape[0] < 2:
        return -120.0
    w = min(window, a.shape[0] // 2)
    seam = np.concatenate([a[-w:], a[:w]], axis=0)
    step = float(np.max(np.abs(np.diff(seam, axis=0))))
    return round(20.0 * math.log10(max(step, 1e-6)), 2)


def measure_ebur128_ffmpeg(wav_path: Path, ffmpeg_bin: str = "ffmpeg") -> dict[str, float]:
    """Authoritative ITU-R BS.1770-4 measurement via FFmpeg ebur128=peak=true."""
    cmd = [ffmpeg_bin, "-hide_banner", "-nostats", "-i", str(wav_path), "-af", "ebur128=peak=true", "-f", "null", "-"]
    log = subprocess.run(cmd, capture_output=True, text=True, check=True).stderr
    m_i = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", log)
    m_lra = re.findall(r"LRA:\s*(-?\d+(?:\.\d+)?)\s*LU", log)
    m_tp = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", log)
    return {
        "integrated_lufs": float(m_i[-1]) if m_i else -70.0,
        "lra_lu": float(m_lra[-1]) if m_lra else 0.0,
        "true_peak_dbtp": float(m_tp[-1]) if m_tp else 0.0,
    }


def audit_cut_and_tail_frames(
    vid_path: Path,
    direction: dict[str, Any],
    tmp_dir: Path,
    *,
    ocr_fn: Any = None,
    min_std: float = 12.0,
) -> dict[str, Any]:
    """Verify non-blank true final frame AND +-6 frame windows around EVERY stage cut."""
    import numpy as np

    tail_p = tmp_dir / "final_frame.png"
    tail_proc = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-sseof", "-0.25", "-i", str(vid_path),
            "-filter_complex", "[0:v]reverse,split[png][raw];[raw]crop=824:828:64:378[crop]",
            "-map", "[png]", "-frames:v", "1", str(tail_p),
            "-map", "[crop]", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    tail_arr = np.frombuffer(tail_proc.stdout[: 824 * 828 * 3], dtype=np.uint8).astype(np.float32)
    tail_std = round(float(np.std(tail_arr)), 2) if tail_arr.size else 0.0
    tail_ocr_ok = True
    if ocr_fn is not None:
        tail_ocr, _ = ocr_fn(str(tail_p))
        tail_ocr_ok = bool(tail_ocr and len(tail_ocr) > 0)
    final_non_blank = bool(tail_std >= min_std and tail_ocr_ok)

    total_f = int(direction.get("total_frames") or 1)
    stages = direction.get("stages") or []
    failed_cuts: list[dict[str, Any]] = []
    min_cut_std = 999.0
    checked = 0

    cut_reqs = [
        (str(st.get("stage_id", "?")), off, max(0, min(total_f - 1, int(st.get("start_frame") or 0) + off)))
        for st in stages[1:]
        for off in (-6, -3, 0, 3, 6)
    ]
    if cut_reqs:
        import numpy as np

        uniq = sorted({f for _, _, f in cut_reqs})
        sel = "+".join(f"eq(n\\,{f})" for f in uniq)
        proc = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(vid_path),
                "-vf", f"select='{sel}',crop=824:828:64:378", "-vsync", "0",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
            ],
            capture_output=True,
            check=True,
        )
        f_bytes = 824 * 828 * 3
        n_got = len(proc.stdout) // f_bytes
        raw = np.frombuffer(proc.stdout[: n_got * f_bytes], dtype=np.uint8).reshape(n_got, 828, 824, 3).astype(np.float32)
        std_by_f = {f: round(float(np.std(raw[i])), 2) for i, f in enumerate(uniq[:n_got])}
        for sid, off, f_idx in cut_reqs:
            st_std = std_by_f.get(f_idx, 0.0)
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
    *,
    max_hold_s: float | None = None,
    sample_step_s: float = 0.5,
    min_delta: float = 3.0,
) -> dict[str, Any]:
    """Measure longest static visual hold via 16x16 coarse stage layout (zero Pillow, immune to boil/breathe).

    Empirically calibrated on real masters: ep002 Champion = 4.5s (PASS), ep005 frozen closer = 9.0s (FAIL).
    """
    import numpy as np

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


def audit_motion_energy(vid_path: Path, *, fps: int = 30, w: int = 108, h: int = 192) -> dict[str, Any]:
    """Measure hard cuts, still-frame share, and p10/p95 dynamic motion-energy pacing arc."""
    import numpy as np

    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(vid_path),
            "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    f_bytes = w * h
    n_frames = len(proc.stdout) // f_bytes
    if n_frames < 2:
        return {
            "frames": n_frames, "hard_cuts": 0, "still_pct": 100.0, "median_diff": 0.0, "mean_energy": 0.0,
            "p10_floor": 0.0, "p95_peak": 0.0, "peak_to_floor_ratio": 1.0, "rest_ratio_pct": 100.0,
        }
    frames = np.frombuffer(proc.stdout[: n_frames * f_bytes], dtype=np.uint8).reshape(n_frames, h, w).astype(np.float32)
    diff = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    p10 = float(np.percentile(diff, 10))
    p95 = float(np.percentile(diff, 95))
    return {
        "frames": n_frames,
        "hard_cuts": int((diff > 18.0).sum()),
        "still_pct": round(float((diff < 0.25).mean() * 100.0), 1),
        "median_diff": round(float(np.median(diff)), 2),
        "mean_energy": round(float(diff.mean()), 2),
        "p10_floor": round(p10, 3),
        "p95_peak": round(p95, 3),
        "peak_to_floor_ratio": round(p95 / max(p10, 0.05), 2),
        "rest_ratio_pct": round(float((diff < 0.60).mean() * 100.0), 1),
    }


def apply_lut_png_bytes(png_bytes: bytes, lut_path: Path, ffmpeg_bin: str = "ffmpeg") -> bytes:
    """Apply the exact same 33^3 tetrahedral .cube LUT to a PNG cover/slide so packaging matches video 100%."""
    if not png_bytes.startswith(b"\x89PNG") or not lut_path.exists():
        return png_bytes
    l_p = lut_path.as_posix().replace(":", r"\:")
    proc = subprocess.run(
        [
            ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-f", "image2pipe", "-vcodec", "png", "-i", "pipe:0",
            "-vf", f"lut3d=file='{l_p}':interp=tetrahedral", "-f", "image2pipe", "-vcodec", "png", "pipe:1",
        ],
        input=png_bytes,
        capture_output=True,
        check=True,
    )
    return proc.stdout if len(proc.stdout) > 100 else png_bytes


def check_frame_pixel_integrity(img_path: Path, ffmpeg_bin: str = "ffmpeg") -> dict[str, float]:
    """Independent zero-Pillow pixel check: full_std, right-rail clutter std, and 90x160 squint-test hierarchy."""
    import numpy as np

    rgb_raw = subprocess.run(
        [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-i", str(img_path), "-vf", "scale=180:320", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
        capture_output=True, check=True,
    ).stdout
    arr = np.frombuffer(rgb_raw[: 180 * 320 * 3], dtype=np.uint8).reshape(320, 180, 3).astype(np.float32)
    full_std = round(float(arr.std()), 2)
    right_std = round(float(arr[int(320 * 0.14) : int(320 * 0.72), int(180 * 0.87) : int(180 * 0.99)].std()), 2)
    sq_raw = subprocess.run(
        [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-i", str(img_path), "-vf", "scale=90:160,format=gray", "-f", "rawvideo", "pipe:1"],
        capture_output=True, check=True,
    ).stdout
    squint = np.frombuffer(sq_raw[: 90 * 160], dtype=np.uint8).reshape(160, 90).astype(np.float32)
    stage_sq = squint[16:124, 5:82]
    squint_spread = round(float(np.percentile(stage_sq, 95) - np.percentile(stage_sq, 5)), 1)
    return {"full_std": full_std, "right_rail_std": right_std, "squint_contrast_spread": squint_spread}


def build_visual_audit_sheet(
    ep_dir: Path,
    direction: dict[str, Any] | None = None,
    *,
    ffmpeg_bin: str = "ffmpeg",
) -> tuple[Path | None, dict[str, dict[str, float]]]:
    """Build 4-panel (2x2) 4_visual_audit_sheet.png via pure FFmpeg (Frame 0, Cover, Twist, Final Frame)."""
    import tempfile

    vid_p = ep_dir / "4_video.mp4"
    if not vid_p.exists():
        return None, {}
    fps = float((direction or {}).get("fps") or 30.0)
    total_f = int((direction or {}).get("total_frames") or 0)
    dur_s = total_f / fps if total_f > 0 else 10.0
    if total_f <= 0:
        try:
            dur_s = float(
                subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(vid_p)],
                    capture_output=True, text=True, check=True,
                ).stdout.strip()
            )
        except Exception:
            dur_s = 10.0
    twist_t = max(0.2, dur_s * 0.62)
    for st in (direction or {}).get("stages") or []:
        if st.get("world") == "slate":
            s0, s1 = int(st.get("start_frame") or 0), int(st.get("end_frame") or 0)
            twist_t = (s0 + max(1, (s1 - s0)) * 0.55) / fps
            break
    twist_t = min(max(0.1, twist_t), max(0.1, dur_s - 0.15))

    with tempfile.TemporaryDirectory() as td:
        f0_p, ft_p, fe_p = Path(td) / "f0.png", Path(td) / "ft.png", Path(td) / "fe.png"
        for args, dst in (
            (["-ss", "0.000", "-i", str(vid_p)], f0_p),
            (["-ss", f"{twist_t:.3f}", "-i", str(vid_p)], ft_p),
            (["-sseof", "-0.25", "-i", str(vid_p), "-vf", "reverse"], fe_p),
        ):
            subprocess.run([ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error", *args, "-frames:v", "1", str(dst)], check=True)
        checks = {
            "frame0": check_frame_pixel_integrity(f0_p, ffmpeg_bin=ffmpeg_bin),
            "twist": check_frame_pixel_integrity(ft_p, ffmpeg_bin=ffmpeg_bin),
        }
        cov_p = ep_dir / "4_cover_4x5.png" if (ep_dir / "4_cover_4x5.png").exists() else ep_dir / "4_cover.png"
        p1 = cov_p if cov_p.exists() else ft_p
        out_p = ep_dir / "4_visual_audit_sheet.png"
        fit = "scale=360:640:force_original_aspect_ratio=decrease,pad=360:640:(ow-iw)/2:(oh-ih)/2:#131720,pad=380:660:10:10:#0F1117"
        fc = f"[0:v]{fit}[a];[1:v]{fit}[b];[2:v]{fit}[c];[3:v]{fit}[d];[a][b][c][d]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0[out]"
        subprocess.run(
            [
                ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(f0_p), "-i", str(p1), "-i", str(ft_p), "-i", str(fe_p),
                "-filter_complex", fc, "-map", "[out]", "-frames:v", "1", str(out_p),
            ],
            check=True,
        )
        return out_p, checks

