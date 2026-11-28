#!/usr/bin/env python3
"""Deterministic multi-hit stereo Foley & transition cue scheduler (neutral helper, <= 120 lines).

Derives exact visual-synced audio impact cues directly from 1_script.json + 2_words.json
with zero cross-imports from any fenced stage module.
"""
from __future__ import annotations

from typing import Any


def build_foley_events(
    script: dict[str, Any],
    words_doc: dict[str, Any],
) -> list[dict[str, Any]]:
    """Return sorted list of {trigger_s, foley, gain, pan} events synced to AE motion beats."""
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

    events: list[dict[str, Any]] = []

    def add(ms: float, foley: str, gain: float = 0.24, pan: float = 0.0) -> None:
        if not foley or foley == "none":
            return
        events.append(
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
                # AE wipe / iris transition whoosh leading cleanly into the new stage
                add(first_span[0] - 110.0, "whip_whoosh", gain=0.28, pan=-0.12 if s_idx % 2 else 0.12)

        for beat in beats:
            bid = beat["beat_id"]
            span = beat_span.get(bid)
            if span is None:
                continue
            onset_ms, end_ms = span
            dur_ms = max(250.0, end_ms - onset_ms)
            op = (beat.get("action") or {}).get("op", "")
            base_foley = beat.get("foley", "none")

            # Primary beat-locked Foley (-33.3 ms anticipation)
            add(onset_ms - 33.333, base_foley, gain=0.24, pan=0.0)

            # Sub-beat AE visual-synced stereo multi-hits
            if op == "dim_except_delta":
                # B04 kinetic typography slam hit
                add(onset_ms - 25.0, "sub_boom", gain=0.30, pan=0.0)
            elif op == "draw_series" and beat is beats[0]:
                # B05 staggered falling isometric cardboard staircase (4 columns L -> R)
                pans = (-0.38, -0.13, 0.13, 0.38)
                for ci, p in enumerate(pans):
                    land_ms = onset_ms + ((ci * 6 + 11) / 30.0) * 1000.0
                    add(land_ms, "box_thud", gain=0.22 + 0.02 * ci, pan=p)
            elif op == "reveal_rows_sequential":
                # B10 3 physical invoice slips whipping in alternating L / R / L
                rows = (stage.get("payload") or {}).get("rows", [])
                n_rows = max(1, len(rows))
                for i in range(n_rows):
                    t_ms = onset_ms + (i / n_rows) * dur_ms * 0.62
                    pan = -0.40 if i % 2 == 0 else 0.40
                    add(t_ms, "paper_flip_crisp", gain=0.24, pan=pan)
                    if i > 0:
                        add(t_ms + 35.0, "mechanical_click", gain=0.20, pan=pan)
            elif op == "hero_lock_and_stamp":
                # B11 $1,420/yr sub-bass impact boom + +233ms (7f) rubber stamp double-hit
                add(onset_ms - 20.0, "sub_boom", gain=0.44, pan=0.0)
                add(onset_ms + 233.0, "heavy_ink_stamp", gain=0.34, pan=0.08)
            elif op == "split_compare_lock":
                # B13 brass balance scale left parcel drop (+6f) + right cash bundle drop (+34f)
                add(onset_ms + (14 / 30.0) * 1000.0, "box_thud", gain=0.26, pan=-0.38)
                add(onset_ms + (42 / 30.0) * 1000.0, "paper_flip_crisp", gain=0.25, pan=0.38)

            # v5.1 Grammar-of-Motion verb-driven stereo Foley hits
            for idx_v, bv in enumerate(beat.get("verbs") or []):
                vname = bv.get("verb", "")
                pan = -0.30 if idx_v % 2 == 0 else 0.30
                if vname == "stamp_slam":
                    add(onset_ms - 20.0, "sub_boom", gain=0.40, pan=0.0)
                    add(onset_ms + 200.0, "heavy_ink_stamp", gain=0.32, pan=0.10)
                elif vname == "drop_settle":
                    add(onset_ms + 280.0, "box_thud", gain=0.24, pan=pan)
                elif vname == "xray_laser_scan":
                    add(onset_ms + 40.0, "mechanical_click", gain=0.22, pan=0.0)
                elif vname == "ink_wipe":
                    add(onset_ms + 20.0, "paper_flip_crisp", gain=0.22, pan=pan)
                elif vname == "draw_trace":
                    add(onset_ms + 60.0, "pen_underline", gain=0.20, pan=pan)
                elif vname == "ink_annotate":
                    add(onset_ms + 30.0, "pen_underline", gain=0.26, pan=pan)

    events.sort(key=lambda e: e["trigger_s"])
    return events
