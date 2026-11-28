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
import statistics
import sys
from pathlib import Path
from typing import Any

from scripts.scene_grammar import interpolate_computed_values
from scripts.validate import validate_script

ROOT = Path(__file__).resolve().parent.parent
FPS = 30


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _ms_to_frame(ms: float) -> int:
    return max(0, int(round((ms / 1000.0) * FPS)))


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
