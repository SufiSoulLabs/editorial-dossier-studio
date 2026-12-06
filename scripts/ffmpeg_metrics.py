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


PERIPHERAL_SLOTS = frozenset({"header", "footer", "badge_tr", "cold_headline"})
_LEGACY_EP_RE = re.compile(r"^ep(\d+)(?:_|$)", re.IGNORECASE)
_VER_RE = re.compile(r"v?(\d+)\.(\d+)", re.IGNORECASE)
ACTOR_BEAT_FIELDS = ("enter_beat", "exit_beat", "mutate_beat", "ribbon_enter_beat", "footer_enter_beat")
SUBITEM_BEAT_FIELDS = ("rows", "steps", "bars", "columns", "cards")


def _pacing_tuple(raw: Any) -> tuple[int, int]:
    m = _VER_RE.search(str(raw or ""))
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def hold_policy_for_script(script: dict[str, Any]) -> tuple[float, bool]:
    """Return (max_hold_s, strict_focal) SSOT policy; exempts legacy ep001..ep005 (< v5.4)."""
    th = load_thresholds()
    m = _LEGACY_EP_RE.match(str(script.get("episode_id", "")))
    if m and 1 <= int(m.group(1)) <= 5 and _pacing_tuple(script.get("pacing_version")) < (5, 4):
        return float(th["legacy_max_visual_hold_s"]), False
    return float(th["max_static_hold_s"]), True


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


def collect_stage_shift_beats(actors: list[dict[str, Any]], stage_beats: list[dict[str, Any]], *, strict_focal: bool) -> set[str]:
    """Collect in-stage beat IDs causing a real visual shift (focal body only when strict_focal=True)."""
    beat_idx = {str(b["beat_id"]): i for i, b in enumerate(stage_beats) if isinstance(b, dict) and b.get("beat_id")}
    body_ids, shift_beats = set(), set()
    for a in (x for x in actors if isinstance(x, dict)):
        is_body = a.get("type") != "connector_arrow" and str(a.get("slot") or "primary") not in PERIPHERAL_SLOTS
        if is_body and a.get("id"):
            body_ids.add(str(a["id"]))
        if strict_focal and not is_body:
            continue
        shift_beats.update(str(a[bf]) for bf in ACTOR_BEAT_FIELDS if a.get(bf) and str(a[bf]) in beat_idx)
        shift_beats.update(
            str(it["enter_beat"])
            for lf in SUBITEM_BEAT_FIELDS if isinstance(a.get(lf), list)
            for it in a[lf] if isinstance(it, dict) and it.get("enter_beat") and str(it["enter_beat"]) in beat_idx
        )
        ent_i = beat_idx.get(str(a["enter_beat"])) if a.get("enter_beat") else 0
        if a.get("display_style") == "thesis_plaque" and ent_i is not None:
            rem, has_toggle = stage_beats[ent_i:], bool(a.get("toggle_left") and a.get("toggle_right"))
            if len(rem) >= 2 and (a.get("citation") or has_toggle) and rem[1].get("beat_id"):
                shift_beats.add(str(rem[1]["beat_id"]))
            if len(rem) >= 3 and has_toggle and rem[2].get("beat_id"):
                shift_beats.add(str(rem[2]["beat_id"]))
    for bt in stage_beats[1:]:
        bid, b_verbs = str(bt.get("beat_id", "")), bt.get("verbs") or (bt.get("action") or {}).get("verbs") or []
        if bid not in beat_idx:
            continue
        verbs = b_verbs if isinstance(b_verbs, list) else [b_verbs]
        if (not strict_focal and (bool(bt.get("camera_cue")) or bool(verbs))) or (
            strict_focal and any(
                isinstance(bv, dict) and (bv.get("actor") in body_ids or (bv.get("actor") == "*" and body_ids))
                and not (bv.get("verb") == "dim_spotlight" and bv.get("focus")) for bv in verbs
            )
        ):
            shift_beats.add(bid)
    return shift_beats


_COMMON_SLOTS = frozenset({"header", "footer", "badge_tr", "full"})
_NON_BODY_SLOTS = frozenset({"header", "footer", "badge_tr"})
_COVER_SLOTS = frozenset({"primary", "right", "center", "badge_tr"})
_RAIL_NODES = frozenset({"node_0", "node_1", "node_2", "node_3"})
_LAYOUT_SLOTS: dict[str, frozenset[str]] = {
    "solo_center": frozenset({"primary", "center", "hero"}),
    "cold_open": frozenset({"cold_headline", "hero", "primary"}),
    "split_lr": frozenset({"left", "right", "primary"}),
    "stack_tb": frozenset({"top", "bottom", "primary"}),
    "asymmetric_2_1": frozenset({"main", "aside", "primary"}),
    "timeline_rail": frozenset({"rail", "node_0", "node_1", "node_2", "node_3", "primary"}),
}
_SLOT_ALIASES: dict[str, dict[str, str]] = {
    "solo_center": {"center": "primary", "hero": "primary", "full": "primary"},
    "cold_open": {"header": "cold_headline", "primary": "hero"},
    "split_lr": {"primary": "left"}, "stack_tb": {"primary": "top"},
    "asymmetric_2_1": {"primary": "main"}, "timeline_rail": {"primary": "rail"},
}


def _slots_collide(layout: str, ca: str, cb: str) -> bool:
    if ca == cb or (ca == "full" and cb not in _NON_BODY_SLOTS) or (cb == "full" and ca not in _NON_BODY_SLOTS):
        return True
    return layout == "timeline_rail" and ((ca == "rail" and cb in _RAIL_NODES) or (cb == "rail" and ca in _RAIL_NODES))


def validate_static_choreography(script: dict[str, Any], stages: list[dict[str, Any]] | None = None) -> list[str]:
    """Validate static 1_script.json slots, in-stage beat IDs, lifetimes, and same-slot overlaps."""
    errors: list[str] = []
    cov_sg = (script.get("cover") or {}).get("scene_graph")
    if isinstance(cov_sg, dict):
        for a in cov_sg.get("actors") or []:
            if isinstance(a, dict) and a.get("type") != "connector_arrow" and (sl := str(a.get("slot") or "center")) not in _COVER_SLOTS:
                errors.append(f"cover.{a.get('id', '?')}: invalid slot '{sl}' for layout 'cover'")
    for s_idx, st in enumerate(stages if stages is not None else (script.get("stages") or [])):
        sg = st.get("scene_graph")
        if not isinstance(sg, dict):
            continue
        sid, layout = str(st.get("stage_id", f"S{s_idx + 1}")), str(sg.get("layout") or "solo_center")
        valid_slots, aliases = _COMMON_SLOTS | _LAYOUT_SLOTS.get(layout, frozenset()), _SLOT_ALIASES.get(layout, {})
        stage_beats = st.get("beats") or []
        beat_idx, n_beats = {str(b["beat_id"]): i for i, b in enumerate(stage_beats) if isinstance(b, dict) and b.get("beat_id")}, len(stage_beats)
        active: list[tuple[str, str, str, str, int, int]] = []
        for a in (x for x in (sg.get("actors") or []) if isinstance(x, dict)):
            aid, atype, raw_slot = str(a.get("id", "?")), str(a.get("type", "")), str(a.get("slot") or "primary")
            if atype != "connector_arrow" and raw_slot not in valid_slots:
                errors.append(f"{sid}.{aid}: invalid slot '{raw_slot}' for layout '{layout}'")
            for bf in ACTOR_BEAT_FIELDS:
                if a.get(bf) and str(a[bf]) not in beat_idx:
                    errors.append(f"{sid}.{aid}.{bf}: unknown or cross-stage beat_id '{a[bf]}'")
            for lf in SUBITEM_BEAT_FIELDS:
                for idx, it in enumerate(a.get(lf) or []) if isinstance(a.get(lf), list) else ():
                    if isinstance(it, dict) and it.get("enter_beat") and str(it["enter_beat"]) not in beat_idx:
                        errors.append(f"{sid}.{aid}.{lf}[{idx}].enter_beat: unknown or cross-stage beat_id '{it['enter_beat']}'")
            ent_bid, ex_bid = a.get("enter_beat"), a.get("exit_beat")
            ent_i, ex_i = beat_idx.get(str(ent_bid)) if ent_bid else 0, beat_idx.get(str(ex_bid)) if ex_bid else n_beats
            if ex_bid and ent_i is not None and ex_i is not None and ex_i <= ent_i:
                errors.append(f"{sid}.{aid}.exit_beat: lifetime invalid ('{ex_bid}' idx {ex_i} <= enter idx {ent_i})")
            elif atype != "connector_arrow" and ent_i is not None and ex_i is not None:
                active.append((aid, atype, raw_slot, aliases.get(raw_slot, raw_slot), ent_i, ex_i))
        for i, (aid_a, type_a, slot_a, canon_a, s_a, e_a) in enumerate(active):
            for aid_b, type_b, slot_b, canon_b, s_b, e_b in active[i + 1 :]:
                if (ov_start := max(s_a, s_b)) >= min(e_a, e_b):
                    continue
                ov_bid, a_ic, b_ic = str(stage_beats[ov_start]["beat_id"]), type_a == "kinetic_intercut", type_b == "kinetic_intercut"
                if a_ic and b_ic:
                    errors.append(f"{sid}: overlapping kinetic_intercut '{aid_a}' ({slot_a}) & '{aid_b}' ({slot_b}) at {ov_bid}")
                elif not (a_ic or b_ic) and _slots_collide(layout, canon_a, canon_b):
                    errors.append(f"{sid}: slot overlap '{aid_a}' ({slot_a}) & '{aid_b}' ({slot_b}) in '{layout}' at {ov_bid}")
    return errors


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
    """Measure hard cuts, still-frame share, and mean frame-difference energy (exhibit-b benchmark metric)."""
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
        return {"frames": n_frames, "hard_cuts": 0, "still_pct": 100.0, "median_diff": 0.0, "mean_energy": 0.0}
    frames = np.frombuffer(proc.stdout[: n_frames * f_bytes], dtype=np.uint8).reshape(n_frames, h, w).astype(np.float32)
    diff = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    return {
        "frames": n_frames,
        "hard_cuts": int((diff > 18.0).sum()),
        "still_pct": round(float((diff < 0.25).mean() * 100.0), 1),
        "median_diff": round(float(np.median(diff)), 2),
        "mean_energy": round(float(diff.mean()), 2),
    }

