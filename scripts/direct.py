#!/usr/bin/env python3
"""Pure deterministic local choreography compiler (1_script.json + 2_words.json -> 3_direction.json).

Zero LLM cost (<50 ms local CPU). Compiles exact 30.000 fps frame plans with:
- -1 frame (-33.3 ms) visual & Foley anticipation
- Per-episode art_seed deterministic camera/layout variance
- Strict 2026 3-lane HUD safe boxes (x in [64, 888], y in [270, 1375], 24px gutters)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import statistics
import sys
from pathlib import Path
from typing import Any

from scripts.ffmpeg_metrics import load_thresholds
from scripts.scene_grammar import interpolate_computed_values
from scripts.validate import validate_script

ROOT = Path(__file__).resolve().parent.parent
FPS = 30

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
    "split_lr": {"primary": "left"},
    "stack_tb": {"primary": "top"},
    "asymmetric_2_1": {"primary": "main"},
    "timeline_rail": {"primary": "rail"},
}
_ACTOR_BEAT_FIELDS = ("enter_beat", "exit_beat", "mutate_beat", "ribbon_enter_beat", "footer_enter_beat")
_SUBITEM_BEAT_FIELDS = ("rows", "steps", "columns", "cards")
_LEGACY_EP_RE = re.compile(r"^ep(\d+)(?:_|$)", re.IGNORECASE)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _ms_to_frame(ms: float) -> int:
    return max(0, int(round((ms / 1000.0) * FPS)))


def _slots_collide(layout: str, ca: str, cb: str) -> bool:
    if ca == cb or (ca == "full" and cb not in _NON_BODY_SLOTS) or (cb == "full" and ca not in _NON_BODY_SLOTS):
        return True
    return layout == "timeline_rail" and ((ca == "rail" and cb in _RAIL_NODES) or (cb == "rail" and ca in _RAIL_NODES))


def _hold_limit_for_script(script: dict[str, Any]) -> float:
    th = load_thresholds()
    m = _LEGACY_EP_RE.match(str(script.get("episode_id", "")))
    if m and 1 <= int(m.group(1)) <= 5 and str(script.get("pacing_version", "")) < "v5.4":
        return float(th["legacy_max_visual_hold_s"])
    return float(th["max_static_hold_s"])


def validate_compiled_choreography(
    script: dict[str, Any], directed_stages: list[dict[str, Any]], *, total_frames: int, fps: int = FPS
) -> None:
    """Fail-loud pre-render gate for layout slots, beat-IDs, slot overlaps & real-audio static visual holds."""
    errors: list[str] = []
    cov_sg = (script.get("cover") or {}).get("scene_graph")
    if isinstance(cov_sg, dict):
        for a in cov_sg.get("actors") or []:
            if isinstance(a, dict) and a.get("type") != "connector_arrow":
                slot = str(a.get("slot") or "center")
                if slot not in _COVER_SLOTS:
                    errors.append(f"cover.{a.get('id', '?')}: invalid slot '{slot}' for layout 'cover'")

    hold_limit_s = _hold_limit_for_script(script)
    for s_idx, st_out in enumerate(directed_stages):
        sg = st_out.get("scene_graph")
        if not isinstance(sg, dict):
            continue
        sid, layout = str(st_out.get("stage_id", f"S{s_idx + 1}")), str(sg.get("layout") or "solo_center")
        valid_slots = _COMMON_SLOTS | _LAYOUT_SLOTS.get(layout, frozenset())
        aliases = _SLOT_ALIASES.get(layout, {})
        stage_beats = st_out.get("beats") or []
        beat_idx = {str(b["beat_id"]): i for i, b in enumerate(stage_beats)}
        n_beats = len(stage_beats)
        transition_beats: set[str] = set()
        active_actors: list[tuple[str, str, str, str, int, int]] = []

        for a in sg.get("actors") or []:
            if not isinstance(a, dict):
                continue
            aid, atype, raw_slot = str(a.get("id", "?")), str(a.get("type", "")), str(a.get("slot") or "primary")
            if atype != "connector_arrow" and raw_slot not in valid_slots:
                errors.append(f"{sid}.{aid}: invalid slot '{raw_slot}' for layout '{layout}'")
            for bf in _ACTOR_BEAT_FIELDS:
                if a.get(bf):
                    bid_s = str(a[bf])
                    if bid_s not in beat_idx:
                        errors.append(f"{sid}.{aid}.{bf}: unknown or cross-stage beat_id '{bid_s}'")
                    else:
                        transition_beats.add(bid_s)
            for lf in _SUBITEM_BEAT_FIELDS:
                for idx, item in enumerate(a.get(lf) or []) if isinstance(a.get(lf), list) else ():
                    if isinstance(item, dict) and item.get("enter_beat"):
                        bid_s = str(item["enter_beat"])
                        if bid_s not in beat_idx:
                            errors.append(f"{sid}.{aid}.{lf}[{idx}].enter_beat: unknown or cross-stage beat_id '{bid_s}'")
                        else:
                            transition_beats.add(bid_s)

            ent_bid, ex_bid = a.get("enter_beat"), a.get("exit_beat")
            ent_i = beat_idx.get(str(ent_bid)) if ent_bid else 0
            ex_i = beat_idx.get(str(ex_bid)) if ex_bid else n_beats
            if ex_bid and ent_i is not None and ex_i is not None and ex_i <= ent_i:
                errors.append(f"{sid}.{aid}.exit_beat: lifetime invalid ('{ex_bid}' idx {ex_i} <= enter idx {ent_i})")
            elif atype != "connector_arrow" and ent_i is not None and ex_i is not None:
                active_actors.append((aid, atype, raw_slot, aliases.get(raw_slot, raw_slot), ent_i, ex_i))

            if a.get("display_style") == "thesis_plaque" and ent_i is not None:
                rem, has_toggle = stage_beats[ent_i:], bool(a.get("toggle_left") and a.get("toggle_right"))
                if len(rem) >= 2 and (a.get("citation") or has_toggle):
                    transition_beats.add(str(rem[1]["beat_id"]))
                if len(rem) >= 3 and has_toggle:
                    transition_beats.add(str(rem[2]["beat_id"]))

        for i, (aid_a, type_a, slot_a, canon_a, s_a, e_a) in enumerate(active_actors):
            for aid_b, type_b, slot_b, canon_b, s_b, e_b in active_actors[i + 1 :]:
                ov_start = max(s_a, s_b)
                if ov_start >= min(e_a, e_b):
                    continue
                ov_bid = str(stage_beats[ov_start]["beat_id"])
                a_ic, b_ic = type_a == "kinetic_intercut", type_b == "kinetic_intercut"
                if a_ic and b_ic:
                    errors.append(f"{sid}: overlapping kinetic_intercut '{aid_a}' ({slot_a}) & '{aid_b}' ({slot_b}) at {ov_bid}")
                elif not (a_ic or b_ic) and _slots_collide(layout, canon_a, canon_b):
                    errors.append(f"{sid}: slot overlap '{aid_a}' ({slot_a}) & '{aid_b}' ({slot_b}) in '{layout}' at {ov_bid}")

        if not stage_beats:
            continue
        vis_start = 0 if s_idx == 0 else int(st_out["start_frame"])
        vis_end = int(directed_stages[s_idx + 1]["start_frame"]) if s_idx + 1 < len(directed_stages) else int(total_frames)
        anchors: list[tuple[int, str]] = [(vis_start, str(stage_beats[0]["beat_id"]))]
        for bt in stage_beats[1:]:
            bid, b_verbs = str(bt["beat_id"]), bt.get("verbs") or (bt.get("action") or {}).get("verbs")
            if bid in transition_beats or bool(bt.get("camera_cue")) or bool(b_verbs):
                bf = int(bt["start_frame"])
                if bf > anchors[-1][0]:
                    anchors.append((bf, bid))
        anchors.append((vis_end, "stage_end"))
        for (f0, b0), (f1, b1) in zip(anchors, anchors[1:]):
            hold_s = (f1 - f0) / float(fps)
            if hold_s > hold_limit_s:
                errors.append(f"{sid} ({b0}..{b1}): static visual hold {hold_s:.2f}s exceeds {hold_limit_s}s limit")

    if errors:
        raise ValueError("3_direction.json choreography preflight failed:\n  - " + "\n  - ".join(errors))


def compile_direction(
    script: dict[str, Any],
    words_doc: dict[str, Any],
    safe_zones: dict[str, Any],
    *,
    script_sha256: str = "",
    words_sha256: str = "",
) -> dict[str, Any]:
    """Deterministically compile 3_direction.json from validated script + Audio-Master 2_words.json."""
    validate_script(script)
    computed = script.get("computed_values") or {}
    rng = random.Random(int(script.get("art_seed", 1)))
    total_ms = float(words_doc["duration_ms"])
    total_frames = max(1, int(round((total_ms / 1000.0) * FPS)))

    # Group aligned words by beat_id
    by_beat: dict[str, list[dict[str, Any]]] = {}
    for w in words_doc.get("words", []):
        by_beat.setdefault(w["beat_id"], []).append(w)

    directed_stages: list[dict[str, Any]] = []
    beat_intervals_s: list[float] = []
    foley_cues: list[dict[str, Any]] = []
    cursor_ms = 0.0

    for s_idx, stage in enumerate(script["stages"]):
        stage_beats_out: list[dict[str, Any]] = []
        stage_start_frame: int | None = None
        stage_end_frame = 0

        for b_idx, beat in enumerate(stage["beats"]):
            bid = beat["beat_id"]
            b_words = by_beat.get(bid, [])
            pre_sil = float(beat.get("pre_silence_ms", 0))
            hold_ms = float(beat.get("hold_ms", 0))

            if b_words:
                onset_ms = float(b_words[0].get("onset_ms", b_words[0]["start_ms"]))
                end_ms = float(b_words[-1]["end_ms"]) + hold_ms
            else:
                # Intentional 0-word stillness hold (e.g., B07)
                onset_ms = cursor_ms
                end_ms = cursor_ms + max(300.0, hold_ms)

            end_ms = min(total_ms, max(onset_ms + 100.0, end_ms))
            # -1 frame (-33.3 ms) anticipation lock (Frame 0 stays clamped at 0)
            start_frame = max(0, _ms_to_frame(onset_ms) - 1) if onset_ms > 33.0 else 0
            end_frame = min(total_frames, max(start_frame + 1, _ms_to_frame(end_ms)))
            cursor_ms = end_ms

            if stage_start_frame is None:
                stage_start_frame = start_frame
            stage_end_frame = max(stage_end_frame, end_frame)

            dur_s = (end_frame - start_frame) / float(FPS)
            beat_intervals_s.append(dur_s)

            # Subtle art_seed-driven deterministic camera motion (zero motion on stillness/twist silence)
            if not b_words or pre_sil > 0:
                cam = {"zoom_from": 1.0, "zoom_to": 1.0, "pan_y_px": 0}
            else:
                z_delta = round(rng.choice([0.015, 0.02, 0.025, -0.015]), 3)
                cam = {
                    "zoom_from": 1.0,
                    "zoom_to": round(1.0 + z_delta, 3),
                    "pan_y_px": rng.choice([-8, 0, 8]),
                }

            foley_name = beat.get("foley", "none")
            if foley_name and foley_name != "none":
                foley_cues.append(
                    {
                        "beat_id": bid,
                        "foley": foley_name,
                        "trigger_frame": start_frame,
                        "trigger_ms": round(max(0.0, onset_ms - 33.333), 2),
                    }
                )

            b_out: dict[str, Any] = {
                "beat_id": bid,
                "start_frame": start_frame,
                "end_frame": end_frame,
                "onset_ms": round(onset_ms, 2),
                "anticipation_frames": -1 if start_frame > 0 else 0,
                "pre_silence_ms": int(pre_sil),
                "hold_ms": int(hold_ms),
                "text": beat.get("text", ""),
                "emphasis_words": beat.get("emphasis_words", []),
                "action": beat["action"],
                "camera": cam,
                "words": b_words,
            }
            if "verbs" in beat:
                b_out["verbs"] = beat["verbs"]
            if "camera_cue" in beat:
                b_out["camera_cue"] = beat["camera_cue"]
            stage_beats_out.append(b_out)

        st_out: dict[str, Any] = {
            "stage_id": stage["stage_id"],
            "world": stage["world"],
            "archetype": stage["archetype"],
            "eyebrow": interpolate_computed_values(stage["eyebrow"], computed),
            "wit_label": interpolate_computed_values(stage["wit_label"], computed),
            "frame0_staged_pct": 80 if s_idx == 0 else 0,
            "start_frame": stage_start_frame or 0,
            "end_frame": stage_end_frame,
            "transition_in": "cold_frame0" if s_idx == 0 else rng.choice(["folio_wipe", "hard_obsidian_cut", "slide_up"]),
            "payload": interpolate_computed_values(stage["payload"], computed),
            "beats": stage_beats_out,
        }
        if "scene_graph" in stage:
            st_out["scene_graph"] = interpolate_computed_values(stage["scene_graph"], computed)
        if "world_pos" in stage:
            st_out["world_pos"] = stage["world_pos"]
        if "camera_transition" in stage:
            st_out["camera_transition"] = stage["camera_transition"]
        if stage.get("is_twist_stage"):
            st_out["is_twist_stage"] = True
        directed_stages.append(st_out)

    validate_compiled_choreography(script, directed_stages, total_frames=total_frames, fps=FPS)
    stdev_s = round(statistics.pstdev(beat_intervals_s), 3) if len(beat_intervals_s) > 1 else 0.0
    return {
        "$schema": "reel-maker/direction-v1.json",
        "episode_id": script["episode_id"],
        "art_seed": script["art_seed"],
        "fps": FPS,
        "total_frames": total_frames,
        "duration_ms": round(total_ms, 2),
        "input_hashes": {
            "script_sha256": script_sha256,
            "words_sha256": words_sha256,
        },
        "safe_lanes": safe_zones["lanes"],
        "pacing_stats": {
            "beat_count": len(beat_intervals_s),
            "beat_interval_stdev_s": stdev_s,
            "min_beat_s": round(min(beat_intervals_s), 3) if beat_intervals_s else 0.0,
            "max_beat_s": round(max(beat_intervals_s), 3) if beat_intervals_s else 0.0,
        },
        "twist_silence_window_ms": words_doc.get("twist_silence_window_ms"),
        "cover": interpolate_computed_values(script["cover"], computed),
        "stages": directed_stages,
        "foley_cues": foley_cues,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile deterministic 3_direction.json")
    parser.add_argument("script_path", type=Path)
    args = parser.parse_args()
    ep_dir = args.script_path.parent
    words_path = ep_dir / "2_words.json"
    if not words_path.exists():
        raise FileNotFoundError(f"Missing Audio-Master SSOT {words_path}; run audio.py first.")
    script = json.loads(args.script_path.read_text(encoding="utf-8"))
    words_doc = json.loads(words_path.read_text(encoding="utf-8"))
    safe_zones = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
    direction = compile_direction(
        script,
        words_doc,
        safe_zones,
        script_sha256=_sha256(args.script_path),
        words_sha256=_sha256(words_path),
    )
    out = ep_dir / "3_direction.json"
    out.write_text(json.dumps(direction, indent=2) + "\n", encoding="utf-8")
    print(f"Compiled {out} ({direction['total_frames']}f @ {FPS}fps, stdev={direction['pacing_stats']['beat_interval_stdev_s']}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
