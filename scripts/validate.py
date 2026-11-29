#!/usr/bin/env python3
"""Local schema, typed-DSL, WPM-budget & banned-CTA validator for 1_script.json."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from scripts.scene_grammar import DEFAULT_HISTORY_PATH, validate_scene_graph

ALLOWED_WORLDS = {"daylight", "paper", "slate"}
ALLOWED_ARCHETYPES = {
    "serrated_receipt",
    "hairline_chart",
    "scale_comparison",
    "dossier_stamp",
    "ledger_diff",
    "timeline_notch",
    "grammar_scene",
}
ALLOWED_VOICE_ENGINES = {"qwen3_custom"}
BANNED_CTA_PATTERNS = [
    r"\blike\s+and\s+subscribe\b",
    r"\bsubscribe\b",
    r"\bfollow\s+(me|us|for)\b",
    r"\bsave\s+this\b",
    r"\bcomment\s+below\b",
    r"\bdrop\s+a\s+comment\b",
    r"\bhit\s+the\s+like\b",
    r"\bshare\s+this\s+reel\b",
]


def count_spoken_words(text: str) -> int:
    """Count spoken words, splitting hyphenated compounds ('nineteen-fifty' -> 2)."""
    cleaned = text.replace("—", " ").replace("–", " ").replace("...", " ")
    tokens = re.findall(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?", cleaned)
    return len(tokens)


def collect_payload_ids(obj: Any) -> set[str]:
    """Recursively collect every explicit 'id' string inside a stage payload."""
    found: set[str] = set()
    if isinstance(obj, dict):
        if isinstance(obj.get("id"), str) and obj["id"].strip():
            found.add(obj["id"].strip())
        for val in obj.values():
            found.update(collect_payload_ids(val))
    elif isinstance(obj, list):
        for item in obj:
            found.update(collect_payload_ids(item))
    return found


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_script(script: dict[str, Any], *, history_path: Path = DEFAULT_HISTORY_PATH) -> dict[str, Any]:
    """Validate 1_script.json against all hard invariants. Raises ValueError on violations."""
    errors: list[str] = []
    is_smoke = script.get("profile") == "smoke_10s"

    for key in ("episode_id", "title", "art_seed", "voice", "audio_mood", "cover", "stages"):
        if key not in script:
            errors.append(f"Missing required top-level key: '{key}'")

    voice = script.get("voice", {})
    if voice.get("engine") not in ALLOWED_VOICE_ENGINES:
        errors.append(f"Unsupported voice.engine '{voice.get('engine')}'; allowed={sorted(ALLOWED_VOICE_ENGINES)}")

    stages = script.get("stages", [])
    if not isinstance(stages, list) or not (3 <= len(stages) <= 6):
        errors.append(f"stages count must be 3..6 (got {len(stages) if isinstance(stages, list) else 'invalid'})")

    all_beats: list[dict[str, Any]] = []
    pre_silence_beats: list[tuple[str, int]] = []
    prev_world: str | None = None
    seen_stage_ids: set[str] = set()
    seen_beat_ids: set[str] = set()
    total_words = 0
    total_hold_ms = 0
    total_pre_silence_ms = 0

    for idx, stage in enumerate(stages):
        sid = stage.get("stage_id", f"stage_{idx}")
        if sid in seen_stage_ids:
            errors.append(f"Duplicate stage_id '{sid}'")
        seen_stage_ids.add(sid)

        world = stage.get("world")
        if world not in ALLOWED_WORLDS:
            errors.append(f"{sid}: invalid world '{world}'")
        elif prev_world == world and not stage.get("hold_world", False):
            errors.append(f"{sid}: adjacent stages share world '{world}' without hold_world=true")
        prev_world = world

        archetype = stage.get("archetype")
        if archetype not in ALLOWED_ARCHETYPES:
            errors.append(f"{sid}: invalid archetype '{archetype}'")

        payload_ids = collect_payload_ids(stage.get("payload", {}))
        payload_ids.update(collect_payload_ids(stage.get("scene_graph", {})))
        beats = stage.get("beats", [])
        if not beats:
            errors.append(f"{sid}: must contain at least 1 beat")

        for beat in beats:
            bid = beat.get("beat_id", "UNKNOWN")
            if bid in seen_beat_ids:
                errors.append(f"Duplicate beat_id '{bid}'")
            seen_beat_ids.add(bid)
            all_beats.append(beat)

            text = str(beat.get("text", ""))
            total_words += count_spoken_words(text)
            total_hold_ms += int(beat.get("hold_ms", 0))

            for pat in BANNED_CTA_PATTERNS:
                if re.search(pat, text, flags=re.IGNORECASE):
                    errors.append(f"{bid}: banned engagement-bait CTA matched pattern '{pat}' in '{text}'")

            if "pre_silence_ms" in beat:
                ps = int(beat["pre_silence_ms"])
                pre_silence_beats.append((bid, ps))
                total_pre_silence_ms += ps
                if not (220 <= ps <= 280):
                    errors.append(f"{bid}: pre_silence_ms={ps} outside required 220..280 ms range")

            action = beat.get("action", {})
            if not isinstance(action, dict) or not action.get("op"):
                errors.append(f"{bid}: action must be a typed object with 'op'")
            else:
                refs: list[str] = []
                for single_key in ("target", "from", "to"):
                    if single_key in action:
                        refs.append(str(action[single_key]))
                if "targets" in action:
                    if not isinstance(action["targets"], list) or not action["targets"]:
                        errors.append(f"{bid}: action.targets must be a non-empty list")
                    else:
                        refs.extend(str(t) for t in action["targets"])
                if not refs:
                    errors.append(f"{bid}: action must declare target/targets/from/to referencing payload id")
                for ref in refs:
                    if ref not in payload_ids:
                        errors.append(
                            f"{bid}: action ref '{ref}' not found in {sid}.payload ids {sorted(payload_ids)}"
                        )

    min_beats, max_beats = (4, 22) if is_smoke else (14, 22)
    if not (min_beats <= len(all_beats) <= max_beats):
        errors.append(f"Total beats must be {min_beats}..{max_beats} (got {len(all_beats)})")

    if len(pre_silence_beats) != 1:
        errors.append(
            f"Exactly 1 beat must declare pre_silence_ms (220-280 ms); found {len(pre_silence_beats)}: {pre_silence_beats}"
        )

    target_dur_s = float(script.get("target_duration_s", 40.0))
    if not is_smoke and not (35.0 <= target_dur_s <= 48.0):
        errors.append(f"target_duration_s={target_dur_s} outside 35..48s production window")
    if not is_smoke and not (80 <= total_words <= 115):
        errors.append(f"Spoken word count={total_words} outside 80..115 word budget for 35..48s reel")

    non_speech_s = (total_hold_ms + total_pre_silence_ms) / 1000.0
    active_speech_s = target_dur_s - non_speech_s
    if active_speech_s <= 0:
        errors.append(f"Declared holds+silence ({non_speech_s:.2f}s) exceed target_duration_s ({target_dur_s:.2f}s)")
        active_wpm = 0.0
    else:
        active_wpm = round(total_words / (active_speech_s / 60.0), 2)
        if not (130.0 <= active_wpm <= 170.0):
            errors.append(
                f"Active WPM={active_wpm:.1f} outside 130..170 WPM guard "
                f"(words={total_words}, active_speech_s={active_speech_s:.2f}s)"
            )

    loop_bridge = script.get("loop_bridge", {})
    if loop_bridge.get("enabled"):
        full_sent = str(loop_bridge.get("full_sentence", "")).strip()
        split_word = str(loop_bridge.get("split_after_word", "")).strip()
        if not full_sent or not split_word:
            errors.append("loop_bridge.enabled=true requires non-empty full_sentence and split_after_word")
        elif split_word.lower() not in full_sent.lower():
            errors.append(f"loop_bridge.split_after_word '{split_word}' not found in full_sentence")

    ep_id = str(script.get("episode_id", ""))
    ep_num_m = re.match(r"^ep(\d+)", ep_id, flags=re.IGNORECASE)
    is_ep5_plus = bool(ep_num_m and int(ep_num_m.group(1)) >= 5)
    if is_ep5_plus and all_beats:
        b1_txt = str(all_beats[0].get("text", "")).strip()
        if re.match(r"^(so|and|but|or|well)\b", b1_txt, flags=re.IGNORECASE):
            errors.append(
                f"B01: weak conjunction opener '{b1_txt}' banned for ep005+; lead with a strong concrete hook"
            )

    errors.extend(validate_scene_graph(script, history_path=history_path))

    if errors:
        raise ValueError("1_script.json validation failed:\n  - " + "\n  - ".join(errors))

    return {
        "status": "PASS",
        "episode_id": script["episode_id"],
        "stages": len(stages),
        "beats": len(all_beats),
        "spoken_words": total_words,
        "target_duration_s": target_dur_s,
        "hold_and_silence_s": round(non_speech_s, 3),
        "active_speech_s": round(active_speech_s, 3),
        "overall_wpm": round(total_words / (target_dur_s / 60.0), 2),
        "active_wpm": active_wpm,
        "pre_silence_beat": pre_silence_beats[0],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate reel-maker 1_script.json")
    parser.add_argument("script_path", type=Path)
    args = parser.parse_args()
    data = json.loads(args.script_path.read_text(encoding="utf-8"))
    summary = validate_script(data)
    summary["script_sha256"] = sha256_file(args.script_path)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
