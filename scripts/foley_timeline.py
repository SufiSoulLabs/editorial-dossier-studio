#!/usr/bin/env python3
"""Deterministic multi-hit stereo Foley & transition cue scheduler (neutral helper, <= 240 lines).

Derives exact visual-synced audio impact cues directly from 1_script.json + 2_words.json
for both legacy bespoke stages (ep001/ep002) and zero-code v5.1+ grammar_scene stages,
with zero cross-imports from any fenced stage module.
"""
from __future__ import annotations

from typing import Any

SLOT_PANS: dict[str, float] = {
    "left": -0.36,
    "main": -0.24,
    "right": 0.36,
    "aside": 0.34,
    "badge_tr": 0.42,
}


def _iter_verb_specs(node: Any, base_delay_f: float = 0.0) -> list[tuple[dict[str, Any], float]]:
    """Flatten single, list, parallel, or sequence verb nodes into (spec, total_delay_f) pairs."""
    if not node:
        return []
    if isinstance(node, list):
        out: list[tuple[dict[str, Any], float]] = []
        for item in node:
            out.extend(_iter_verb_specs(item, base_delay_f))
        return out
    if not isinstance(node, dict):
        return []
    mode = node.get("mode")
    items = node.get("items")
    if mode == "parallel" and isinstance(items, list):
        d0 = base_delay_f + float(node.get("delay_f", 0.0))
        out = []
        for item in items:
            out.extend(_iter_verb_specs(item, d0))
        return out
    if mode == "sequence" and isinstance(items, list):
        offset = base_delay_f + float(node.get("delay_f", 0.0))
        out = []
        for item in items:
            out.extend(_iter_verb_specs(item, offset))
            if isinstance(item, dict):
                offset += max(4.0, float(item.get("dur_f", 14.0))) + float(item.get("delay_f", 0.0))
        return out
    if node.get("verb"):
        return [(node, base_delay_f + float(node.get("delay_f", 0.0)))]
    return []


def _emit_verb_foley(
    add: Any, onset_ms: float, spec: dict[str, Any], delay_f: float, pan: float, *, is_twist: bool = False
) -> bool:
    """Emit stereo Foley hits for one Grammar-of-Motion verb spec; returns True if climax slam fired."""
    vname = str(spec.get("verb", ""))
    t0 = onset_ms + (delay_f / 30.0) * 1000.0
    if vname == "stamp_slam":
        add(t0 if is_twist else t0 - 20.0, "sub_boom", gain=0.44 if is_twist else 0.40, pan=0.0)
        add(t0 + 233.0, "heavy_ink_stamp", gain=0.34 if is_twist else 0.32, pan=0.08)
        return True
    if vname == "drop_settle":
        add(t0 + 260.0, "box_thud", gain=0.25, pan=pan)
    elif vname == "xray_laser_scan":
        add(t0 + 40.0, "mechanical_click", gain=0.24, pan=0.0)
        add(t0 + 160.0, "dossier_slide", gain=0.18, pan=0.22 if pan >= 0 else -0.22)
    elif vname == "ink_wipe":
        add(t0 + 20.0, "paper_flip_crisp", gain=0.22, pan=pan)
    elif vname == "draw_trace":
        add(t0 + 60.0, "pen_underline", gain=0.20, pan=pan)
    elif vname == "ink_annotate":
        add(t0 + 30.0, "pen_underline", gain=0.26, pan=pan)
    elif vname == "dim_spotlight":
        add(t0 + 15.0, "paper_flip_soft", gain=0.18, pan=pan)
    return False


def _emit_scene_graph_actor_foley(
    add: Any,
    stage: dict[str, Any],
    beats: list[dict[str, Any]],
    beat_span: dict[str, tuple[float, float]],
    beat_verb_keys: set[tuple[str, str, str]],
) -> set[str]:
    """Emit ep002-grade stereo multi-hit Foley automatically from grammar_scene actors & actor.verbs."""
    sg = stage.get("scene_graph")
    if not isinstance(sg, dict) or not beats:
        return set()
    first_bid = beats[0]["beat_id"]
    twist_bids = {b["beat_id"] for b in beats if int(b.get("pre_silence_ms", 0)) > 0}
    slam_beats: set[str] = set()

    for idx_a, actor in enumerate(sg.get("actors") or []):
        aid = str(actor.get("id", f"a{idx_a}"))
        atype = str(actor.get("type", ""))
        ebid = str(actor.get("enter_beat") or first_bid)
        span = beat_span.get(ebid) or beat_span.get(first_bid)
        if span is None:
            continue
        onset_ms, end_ms = span
        dur_ms = max(300.0, end_ms - onset_ms)
        slot_pan = SLOT_PANS.get(str(actor.get("slot", "")), -0.24 if idx_a % 2 == 0 else 0.24)
        is_tw = ebid in twist_bids

        # 1. Actor entrance verbs (skip duplicates already attached to the entering beat's verbs)
        for spec, df in _iter_verb_specs(actor.get("verbs")):
            vname = str(spec.get("verb", ""))
            if (ebid, aid, vname) in beat_verb_keys:
                continue
            if _emit_verb_foley(add, onset_ms, spec, df, slot_pan, is_twist=is_tw):
                slam_beats.add(ebid)

        # 2. Actor-type stereo multi-hit choreography
        if atype == "strip_sequence":
            cards = actor.get("cards") or []
            n = max(1, len(cards))
            for ci, c in enumerate(cards):
                cb = str(c.get("enter_beat") or "")
                c_span = beat_span.get(cb) if cb else None
                t_ms = (
                    c_span[0] + (float(c.get("delay_f", 0.0)) / 30.0) * 1000.0
                    if c_span
                    else onset_ms + (ci / n) * min(dur_ms * 0.65, 900.0)
                )
                pan = -0.42 + (0.84 * ci / max(1, n - 1)) if n > 1 else 0.0
                add(t_ms, "paper_flip_crisp", gain=0.24, pan=pan)
                if ci > 0:
                    add(t_ms + 35.0, "mechanical_click", gain=0.19, pan=pan)
        elif atype == "stacked_units":
            cols = actor.get("columns") or []
            n = max(1, len(cols))
            for ci, c in enumerate(cols):
                cb = str(c.get("enter_beat") or "")
                c_span = beat_span.get(cb) if cb else None
                t_ms = (
                    c_span[0] + (float(c.get("delay_f", 0.0)) / 30.0) * 1000.0
                    if c_span
                    else onset_ms + ((ci * 6 + 11) / 30.0) * 1000.0
                )
                pan = -0.38 + (0.76 * ci / max(1, n - 1)) if n > 1 else 0.0
                add(t_ms, "box_thud", gain=0.22 + 0.02 * min(ci, 3), pan=pan)
        elif atype == "scale_rig":
            add(onset_ms + (8 / 30.0) * 1000.0, "box_thud", gain=0.26, pan=-0.38)
            add(onset_ms + (34 / 30.0) * 1000.0, "paper_flip_crisp", gain=0.25, pan=0.38)
        elif atype == "receipt_card":
            for ri, row in enumerate(actor.get("rows") or []):
                rb = str(row.get("enter_beat") or "")
                r_span = beat_span.get(rb) if rb else None
                t_ms = (
                    r_span[0] + (float(row.get("delay_f", 0.0)) / 30.0) * 1000.0
                    if r_span
                    else onset_ms + 90.0 + ri * 170.0
                )
                add(t_ms, "paper_tick", gain=0.20, pan=-0.28 if ri % 2 == 0 else 0.28)
            fb = str(actor.get("footer_enter_beat") or "")
            if fb and fb in beat_span:
                add(beat_span[fb][0] + 45.0, "mechanical_click", gain=0.22, pan=0.24)
        elif atype == "kinetic_intercut":
            add(onset_ms if is_tw else onset_ms - 20.0, "sub_boom", gain=0.36 if not is_tw else 0.44, pan=0.0)
            add(onset_ms + 210.0, "heavy_ink_stamp", gain=0.30, pan=0.08)
            slam_beats.add(ebid)
        elif atype == "hanging_tag":
            add(onset_ms + 120.0, "cardboard_tap", gain=0.20, pan=slot_pan)

    return slam_beats


def build_foley_events(script: dict[str, Any], words_doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Return sorted, deduplicated list of {trigger_s, foley, gain, pan} synced to AE motion beats."""
    beat_span: dict[str, tuple[float, float]] = {}
    for w in words_doc.get("words", []):
        bid = w["beat_id"]
        onset = float(w.get("onset_ms", w["start_ms"]))
        end_ms = float(w.get("end_ms", onset + 150.0))
        if bid not in beat_span:
            beat_span[bid] = (onset, end_ms)
        else:
            s0, e0 = beat_span[bid]
            beat_span[bid] = (min(s0, onset), max(e0, end_ms))

    raw_events: list[dict[str, Any]] = []
    tw = words_doc.get("twist_silence_window_ms") or {}
    tw_s = float(tw["start_ms"]) if "start_ms" in tw and "end_ms" in tw else None
    tw_e = float(tw["end_ms"]) if tw_s is not None else None

    def add(ms: float, foley: str, gain: float = 0.24, pan: float = 0.0) -> None:
        if not foley or foley == "none":
            return
        if foley == "sub_boom" and tw_s is not None and tw_e is not None and tw_s <= ms < tw_e:
            ms = tw_e
        raw_events.append(
            {
                "trigger_s": max(0.0, ms / 1000.0),
                "foley": foley,
                "gain": float(gain),
                "pan": max(-0.85, min(0.85, float(pan))),
            }
        )

    for s_idx, stage in enumerate(script.get("stages", [])):
        beats = stage.get("beats", [])
        if s_idx > 0 and beats:
            first_span = beat_span.get(beats[0]["beat_id"])
            if first_span is not None:
                add(first_span[0] - 110.0, "whip_whoosh", gain=0.28, pan=-0.12 if s_idx % 2 else 0.12)

        beat_verb_keys: set[tuple[str, str, str]] = set()
        slam_beats: set[str] = set()
        for beat in beats:
            bid = beat["beat_id"]
            span = beat_span.get(bid)
            if span is None:
                continue
            onset_ms, end_ms = span
            dur_ms = max(250.0, end_ms - onset_ms)
            op = (beat.get("action") or {}).get("op", "")
            is_tw = int(beat.get("pre_silence_ms", 0)) > 0

            # Primary beat-locked Foley (-33.3 ms anticipation; keep twist sub_boom out of silence)
            bf = beat.get("foley", "none")
            add(onset_ms if (is_tw and bf == "sub_boom") else onset_ms - 33.333, bf, gain=0.24, pan=0.0)

            # Legacy bespoke stage multi-hit cues (ep001 / ep002 parity)
            if op == "dim_except_delta":
                add(onset_ms - 25.0, "sub_boom", gain=0.30, pan=0.0)
            elif op == "draw_series" and beat is beats[0]:
                for ci, p in enumerate((-0.38, -0.13, 0.13, 0.38)):
                    add(onset_ms + ((ci * 6 + 11) / 30.0) * 1000.0, "box_thud", gain=0.22 + 0.02 * ci, pan=p)
            elif op == "reveal_rows_sequential":
                n_rows = max(1, len((stage.get("payload") or {}).get("rows", [])))
                for i in range(n_rows):
                    t_ms = onset_ms + (i / n_rows) * dur_ms * 0.62
                    pan = -0.40 if i % 2 == 0 else 0.40
                    add(t_ms, "paper_flip_crisp", gain=0.24, pan=pan)
                    if i > 0:
                        add(t_ms + 35.0, "mechanical_click", gain=0.20, pan=pan)
            elif op == "hero_lock_and_stamp":
                add(onset_ms if is_tw else onset_ms - 20.0, "sub_boom", gain=0.44, pan=0.0)
                add(onset_ms + 233.0, "heavy_ink_stamp", gain=0.34, pan=0.08)
                slam_beats.add(bid)
            elif op == "split_compare_lock":
                add(onset_ms + (14 / 30.0) * 1000.0, "box_thud", gain=0.26, pan=-0.38)
                add(onset_ms + (42 / 30.0) * 1000.0, "paper_flip_crisp", gain=0.25, pan=0.38)

            # Beat-level Grammar-of-Motion verbs
            b_verbs = beat.get("verbs") or (beat.get("action") or {}).get("verbs") or []
            for idx_v, bv in enumerate(b_verbs if isinstance(b_verbs, list) else [b_verbs]):
                aid = str(bv.get("actor", ""))
                pan = -0.30 if idx_v % 2 == 0 else 0.30
                for spec, df in _iter_verb_specs(bv):
                    beat_verb_keys.add((bid, aid, str(spec.get("verb", ""))))
                    if _emit_verb_foley(add, onset_ms, spec, df, pan, is_twist=is_tw):
                        slam_beats.add(bid)

        slam_beats.update(_emit_scene_graph_actor_foley(add, stage, beats, beat_span, beat_verb_keys))

        # Guarantee ep002-grade 0.44 sub_boom + +233ms heavy_ink_stamp double-hit on grammar_scene twist beats
        if isinstance(stage.get("scene_graph"), dict):
            for beat in beats:
                bid = beat["beat_id"]
                if int(beat.get("pre_silence_ms", 0)) > 0 and bid not in slam_beats and bid in beat_span:
                    onset_ms = beat_span[bid][0]
                    add(onset_ms, "sub_boom", gain=0.44, pan=0.0)
                    add(onset_ms + 233.0, "heavy_ink_stamp", gain=0.34, pan=0.08)

    # Deduplicate overlapping identical sounds within 45ms (keep higher-gain event to avoid flanging)
    raw_events.sort(key=lambda e: (e["trigger_s"], -e["gain"]))
    deduped: list[dict[str, Any]] = []
    for ev in raw_events:
        dup = next(
            (i for i, prev in enumerate(deduped) if prev["foley"] == ev["foley"] and abs(prev["trigger_s"] - ev["trigger_s"]) < 0.045),
            None,
        )
        if dup is None:
            deduped.append(ev)
        elif ev["gain"] > deduped[dup]["gain"]:
            deduped[dup] = ev
    deduped.sort(key=lambda e: e["trigger_s"])
    return deduped
