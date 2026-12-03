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


BANNED_NEGATION_PROMPT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("zero lettering", re.compile(r"\bzero\s+lettering\b", re.IGNORECASE)),
    ("zero numbers", re.compile(r"\bzero\s+numbers?\b", re.IGNORECASE)),
    ("no text", re.compile(r"\bno\s+text\b", re.IGNORECASE)),
    ("no lettering", re.compile(r"\bno\s+lettering\b", re.IGNORECASE)),
    ("no letters", re.compile(r"\bno\s+letters?\b", re.IGNORECASE)),
    ("no words", re.compile(r"\bno\s+words?\b", re.IGNORECASE)),
    ("no numbers", re.compile(r"\bno\s+numbers?\b", re.IGNORECASE)),
    ("without text", re.compile(r"\bwithout\s+text\b", re.IGNORECASE)),
    ("without lettering", re.compile(r"\bwithout\s+lettering\b", re.IGNORECASE)),
    ("without words", re.compile(r"\bwithout\s+words?\b", re.IGNORECASE)),
    ("without numbers", re.compile(r"\bwithout\s+numbers?\b", re.IGNORECASE)),
    ("no logos", re.compile(r"\bno\s+logos?\b", re.IGNORECASE)),
    ("no watermark", re.compile(r"\bno\s+watermarks?\b", re.IGNORECASE)),
    ("no captions", re.compile(r"\bno\s+captions?\b", re.IGNORECASE)),
    ("no labels", re.compile(r"\bno\s+labels?\b", re.IGNORECASE)),
    ("no typography", re.compile(r"\bno\s+typography\b", re.IGNORECASE)),
    ("no writing", re.compile(r"\bno\s+writing\b", re.IGNORECASE)),
)


def check_prop_negation_prompt(subject: str) -> list[str]:
    """Return list of negative-framing text triggers that cause FLUX to hallucinate gibberish."""
    txt = str(subject or "")
    return [label for label, pat in BANNED_NEGATION_PROMPT_PATTERNS if pat.search(txt)]


def detect_prop_gibberish_text(
    image: Any,
    *,
    ocr_fn: Any,
    min_confidence: float = 0.55,
    min_alnum_chars: int = 2,
) -> list[dict[str, Any]]:
    """Detect leaked text/gibberish on a raw prop image via RapidOCR-compatible callable."""
    import numpy as np

    if isinstance(image, np.ndarray):
        arr = image
    elif hasattr(image, "convert"):
        arr = np.asarray(image.convert("RGB"), dtype=np.uint8)
    else:
        arr = np.asarray(image)

    raw_out = ocr_fn(arr)
    res = raw_out[0] if isinstance(raw_out, tuple) else raw_out
    if not res:
        return []

    hits: list[dict[str, Any]] = []
    for item in res:
        if not isinstance(item, (list, tuple)) or len(item) < 3:
            continue
        text = str(item[1] or "").strip()
        conf = float(item[2])
        alnum = sum(ch.isalnum() for ch in text)
        if conf >= min_confidence and alnum >= min_alnum_chars:
            hits.append({"text": text, "confidence": round(conf, 4), "alnum_chars": alnum})
    return hits


def generate_prop_with_ocr_guard(
    render_seed_fn: Any,
    base_seed: int,
    *,
    prop_key: str,
    ocr_fn: Any,
    seed_offsets: tuple[int, ...] = (0, 1000, 2000),
    min_confidence: float = 0.55,
    min_alnum_chars: int = 2,
) -> tuple[Any, int, int]:
    """Render a prop and retry deterministic seed offsets if RapidOCR detects gibberish text."""
    tried: list[int] = []
    last_hits: list[dict[str, Any]] = []
    for attempt, offset in enumerate(seed_offsets):
        seed = int(base_seed) + int(offset)
        tried.append(seed)
        img = render_seed_fn(seed)
        hits = detect_prop_gibberish_text(
            img, ocr_fn=ocr_fn, min_confidence=min_confidence, min_alnum_chars=min_alnum_chars
        )
        if not hits:
            return img, seed, attempt
        last_hits = hits
        print(
            f"[prop-gen:ocr] Rejected '{prop_key}' attempt {attempt + 1}/{len(seed_offsets)} "
            f"(seed={seed}): {[h['text'] for h in hits]}",
            flush=True,
        )
    raise ValueError(
        f"Prop '{prop_key}' leaked gibberish text across all {len(seed_offsets)} seeds {tried}: {last_hits}"
    )


PERIPHERAL_SLOTS = frozenset({"header", "footer", "badge_tr", "cold_headline"})
_LEGACY_EP_RE = re.compile(r"^ep(\d+)(?:_|$)", re.IGNORECASE)
_ACTOR_BEAT_FIELDS = ("enter_beat", "exit_beat", "mutate_beat", "ribbon_enter_beat", "footer_enter_beat")
_SUBITEM_BEAT_FIELDS = ("rows", "steps", "columns", "cards")


def hold_policy_for_script(script: dict[str, Any]) -> tuple[float, bool]:
    """Return (max_hold_s, strict_focal) SSOT policy; exempts legacy ep001..ep005 (< v5.4)."""
    th = load_thresholds()
    m = _LEGACY_EP_RE.match(str(script.get("episode_id", "")))
    if m and 1 <= int(m.group(1)) <= 5 and str(script.get("pacing_version", "")) < "v5.4":
        return float(th["legacy_max_visual_hold_s"]), False
    return float(th["max_static_hold_s"]), True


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
        shift_beats.update(str(a[bf]) for bf in _ACTOR_BEAT_FIELDS if a.get(bf) and str(a[bf]) in beat_idx)
        shift_beats.update(
            str(it["enter_beat"])
            for lf in _SUBITEM_BEAT_FIELDS if isinstance(a.get(lf), list)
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

