#!/usr/bin/env python3
"""Pure deterministic local choreography compiler (1_script.json + 2_words.json -> 3_direction.json).

Zero LLM cost (<50 ms local CPU). Compiles exact 30.000 fps frame plans with:
- -1 frame (-33.3 ms) visual & Foley anticipation
- Per-episode art_seed deterministic camera/layout variance
- Strict 2026 3-lane HUD safe boxes (x in [64, 888], y in [270, 1375], 24px gutters)
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

from scripts.choreography import collect_stage_shift_beats, hold_policy_for_script, validate_static_choreography
from scripts.ffmpeg_metrics import load_thresholds, sha256_file
from scripts.scene_grammar import DEFAULT_HISTORY_PATH, interpolate_computed_values
from scripts.validate import validate_script

ROOT = Path(__file__).resolve().parent.parent
FPS = 30


def _ms_to_frame(ms: float) -> int:
    return max(0, int(round((ms / 1000.0) * FPS)))


def validate_compiled_choreography(
    script: dict[str, Any], directed_stages: list[dict[str, Any]], *, total_frames: int, fps: int = FPS
) -> None:
    """Fail-loud pre-render gate for layout slots, beat-IDs, slot overlaps & real-audio static visual holds."""
    errors = validate_static_choreography(script, directed_stages)
    hold_limit_s, strict_focal = hold_policy_for_script(script)
    for s_idx, st_out in enumerate(directed_stages):
        sg = st_out.get("scene_graph")
        if not isinstance(sg, dict):
            continue
        sid = str(st_out.get("stage_id", f"S{s_idx + 1}"))
        stage_beats = st_out.get("beats") or []
        if not stage_beats:
            continue
        vis_start = 0 if s_idx == 0 else int(st_out["start_frame"])
        vis_end = int(directed_stages[s_idx + 1]["start_frame"]) if s_idx + 1 < len(directed_stages) else int(total_frames)
        shift_beats = collect_stage_shift_beats(sg.get("actors") or [], stage_beats, strict_focal=strict_focal)
        anchors: list[tuple[int, str]] = [(vis_start, str(stage_beats[0]["beat_id"]))]
        for bt in stage_beats[1:]:
            bid = str(bt["beat_id"])
            if bid in shift_beats:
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
    history_path: Path = DEFAULT_HISTORY_PATH,
) -> dict[str, Any]:
    """Deterministically compile 3_direction.json from validated script + Audio-Master 2_words.json."""
    validate_script(script, history_path=history_path, check_choreography=False)
    computed = script.get("computed_values") or {}
    total_ms = float(words_doc["duration_ms"])
    total_frames = max(1, int(round((total_ms / 1000.0) * FPS)))

    # Group aligned words by beat_id
    by_beat: dict[str, list[dict[str, Any]]] = {}
    for w in words_doc.get("words", []):
        by_beat.setdefault(w["beat_id"], []).append(w)

    directed_stages: list[dict[str, Any]] = []
    beat_intervals_s: list[float] = []
    cursor_ms = 0.0

    for stage in script["stages"]:
        stage_beats_out: list[dict[str, Any]] = []
        stage_start_frame: int | None = None
        stage_end_frame = 0

        for beat in stage["beats"]:
            bid = beat["beat_id"]
            b_words = by_beat.get(bid, [])
            pre_sil = float(beat.get("pre_silence_ms", 0))
            hold_ms = float(beat.get("hold_ms", 0))

            if b_words:
                onset_ms = float(b_words[0].get("onset_ms", b_words[0]["start_ms"]))
                end_ms = float(b_words[-1]["end_ms"]) + hold_ms
            elif str(beat.get("text", "")).strip():
                raise ValueError(
                    f"{stage['stage_id']}.{bid}: missing aligned words in 2_words.json for spoken beat "
                    "(re-synthesize audio or fix beat_id mismatch before directing)"
                )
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

            beat_intervals_s.append((end_frame - start_frame) / float(FPS))

            b_out: dict[str, Any] = {
                "beat_id": bid,
                "start_frame": start_frame,
                "end_frame": end_frame,
                "onset_ms": round(onset_ms, 2),
                "pre_silence_ms": int(pre_sil),
                "hold_ms": int(hold_ms),
                "text": beat.get("text", ""),
                "emphasis_words": beat.get("emphasis_words", []),
                "action": beat["action"],
                "words": b_words,
            }
            if "verbs" in beat:
                b_out["verbs"] = beat["verbs"]
            if "camera_cue" in beat:
                b_out["camera_cue"] = beat["camera_cue"]
            if "light_shift" in beat:
                b_out["light_shift"] = bool(beat["light_shift"])
            stage_beats_out.append(b_out)

        st_out: dict[str, Any] = {
            "stage_id": stage["stage_id"],
            "world": stage["world"],
            "archetype": stage["archetype"],
            "eyebrow": interpolate_computed_values(stage.get("eyebrow", "EXHIBIT B"), computed),
            "wit_label": interpolate_computed_values(stage.get("wit_label", ""), computed),
            "start_frame": stage_start_frame or 0,
            "end_frame": stage_end_frame,
            "payload": interpolate_computed_values(stage.get("payload", {}), computed),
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
    out_doc: dict[str, Any] = {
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
    }
    if "preset" in script:
        out_doc["preset"] = str(script["preset"])
    if "carousel" in script:
        out_doc["carousel"] = interpolate_computed_values(script["carousel"], computed)
    return out_doc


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
        script_sha256=sha256_file(args.script_path),
        words_sha256=sha256_file(words_path),
    )
    min_stdev = float(load_thresholds()["beat_interval_stdev_min_s"])
    stdev_s = float(direction["pacing_stats"]["beat_interval_stdev_s"])
    if script.get("profile") != "smoke_10s" and stdev_s < min_stdev:
        raise ValueError(
            f"3_direction.json pacing preflight failed: beat_interval_stdev_s={stdev_s:.3f}s < {min_stdev:.2f}s Gate 3 minimum"
        )
    out = ep_dir / "3_direction.json"
    out.write_text(json.dumps(direction, indent=2) + "\n", encoding="utf-8")
    print(f"Compiled {out} ({direction['total_frames']}f @ {FPS}fps, stdev={stdev_s}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
