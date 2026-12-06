#!/usr/bin/env python3
"""Neutral pure-JSON choreography, slot-overlap, hold-policy & matte-prop rules.

Zero FFmpeg subprocesses and zero cross-imports from fenced stage modules.
"""
from __future__ import annotations

import re
from typing import Any

from scripts.ffmpeg_metrics import load_thresholds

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
