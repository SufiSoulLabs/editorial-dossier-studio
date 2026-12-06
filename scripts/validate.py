#!/usr/bin/env python3
"""Local schema, typed-DSL, WPM-budget & banned-CTA validator for 1_script.json."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from scripts.choreography import check_matte_prop_subject, hold_policy_for_script
from scripts.ffmpeg_metrics import load_thresholds, sha256_file
from scripts.num_norm import normalize_tokens
from scripts.scene_grammar import DEFAULT_HISTORY_PATH, interpolate_computed_values, validate_scene_graph

ALLOWED_WORLDS = {"daylight", "paper", "slate"}
ALLOWED_ARCHETYPES = {"serrated_receipt", "hairline_chart", "scale_comparison", "dossier_stamp", "ledger_diff", "grammar_scene"}
ALLOWED_VOICE_ENGINES = {"qwen3_custom"}
BANNED_CTA_PATTERNS = [
    r"\blike\s+and\s+subscribe\b", r"\bsubscribe\b", r"\bfollow\s+(me|us|for)\b", r"\bsave\s+this\b",
    r"\bcomment\s+below\b", r"\bdrop\s+a\s+comment\b", r"\bhit\s+the\s+like\b", r"\bshare\s+this\s+reel\b",
    r"\bthanks\s+for\s+watching\b",
]
_NUM_PUNCH_RE = re.compile(r"\$[0-9][0-9,\.]*[kKmMbBtT]?|[0-9]+(?:\.[0-9]+)?%")
_NUM_TOK_RE = re.compile(r"^\d+(?:\.\d+)?$")
_STOP_WORDS = {
    "that", "this", "with", "from", "into", "your", "have", "been", "they", "them",
    "then", "than", "just", "only", "more", "most", "over", "each", "when", "what",
    "will", "were", "does", "dont", "cant", "youre", "youve", "every", "which",
}


def _spoken_nums(text: str) -> set[str]:
    return {t for t in normalize_tokens(text) if _NUM_TOK_RE.fullmatch(t)}


def _content_words(text: str) -> set[str]:
    toks = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in toks if (len(t) >= 4 or t.isdigit()) and t not in _STOP_WORDS}


def _validate_anti_spoiler(script: dict[str, Any]) -> list[str]:
    """Block Frame-0 numeric punchline spoilers in headers/ribbons and repeated-text pre_silence_ms twists."""
    errors: list[str] = []
    computed = script.get("computed_values") or {}

    for st in script.get("stages") or []:
        sid = str(st.get("stage_id", "?"))
        beats = st.get("beats") or []
        sg = st.get("scene_graph") or {}
        actors = sg.get("actors") or []
        if not beats or not actors:
            continue
        b0_id = str(beats[0].get("beat_id", ""))
        b_idx_map = {str(b.get("beat_id", "")): i for i, b in enumerate(beats)}

        # 1. Frame-0 numeric punchline spoiler check (catches both digit & spoken-word stats leaked at Beat 0)
        b0_nums = _spoken_nums(str(beats[0].get("text", "")))
        later_nums = {n for b in beats[1:] for n in _spoken_nums(str(b.get("text", "")))} - b0_nums
        if later_nums:
            for a in actors:
                aid = str(a.get("id", "?"))
                ent = str(a.get("enter_beat") or b0_id)
                if ent != b0_id:
                    continue
                is_hdr_or_quote = a.get("slot") in ("header", "top") or a.get("type") in ("pull_quote", "stat_plate")
                if not is_hdr_or_quote:
                    continue
                f0_fields = ["quote", "headline_serif", "eyebrow", "citation", "sublabel", "value"]
                if not a.get("ribbon_enter_beat") or str(a.get("ribbon_enter_beat")) == b0_id:
                    f0_fields.append("ribbon")
                for fk in f0_fields:
                    val = a.get(fk)
                    if not isinstance(val, str) or not val.strip():
                        continue
                    resolved = str(interpolate_computed_values(val, computed))
                    for m in _NUM_PUNCH_RE.finditer(resolved):
                        if _spoken_nums(m.group(0)) & later_nums:
                            errors.append(
                                f"{sid}.{aid}.{fk}: Frame-0 spoiler leaks numeric punchline '{m.group(0)}' "
                                "before it is spoken (defer with enter_beat or ribbon_enter_beat)"
                            )

        # 2. Repeated-text pre_silence_ms twist check (don't waste 260ms silence on an already-displayed header)
        for ti, bt in enumerate(beats):
            if int(bt.get("pre_silence_ms", 0)) <= 0:
                continue
            bid = str(bt.get("beat_id", "?"))
            tw_words = _content_words(str(bt.get("text", "")))
            if len(tw_words) < 3:
                continue
            prior_screen_words: set[str] = set()
            for a in actors:
                ent = str(a.get("enter_beat") or b0_id)
                ent_i = b_idx_map.get(ent, 0)
                if ent_i >= ti:
                    continue
                rib_ready = not a.get("ribbon_enter_beat") or b_idx_map.get(str(a["ribbon_enter_beat"]), 0) < ti
                for fk in ("quote", "headline_serif", "eyebrow", "value", "sublabel", *(["ribbon"] if rib_ready else [])):
                    val = a.get(fk)
                    if isinstance(val, str) and val.strip():
                        prior_screen_words.update(_content_words(str(interpolate_computed_values(val, computed))))
            overlap = tw_words & prior_screen_words
            ratio = len(overlap) / float(len(tw_words))
            if ratio >= 0.60:
                errors.append(
                    f"{bid}: pre_silence_ms twist beat repeats text already spoiled on screen in {sid} "
                    f"({ratio * 100:.0f}% overlap: {sorted(overlap)})"
                )
    return errors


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


def validate_script(
    script: dict[str, Any], *, history_path: Path = DEFAULT_HISTORY_PATH, check_choreography: bool = True
) -> dict[str, Any]:
    """Validate 1_script.json against all hard invariants. Raises ValueError on violations."""
    errors: list[str] = []
    is_smoke = script.get("profile") == "smoke_10s"

    for key in ("episode_id", "title", "art_seed", "voice", "audio_mood", "cover", "stages"):
        if key not in script:
            errors.append(f"Missing required top-level key: '{key}'")

    voice = script.get("voice", {})
    if voice.get("engine") not in ALLOWED_VOICE_ENGINES:
        errors.append(f"Unsupported voice.engine '{voice.get('engine')}'; allowed={sorted(ALLOWED_VOICE_ENGINES)}")
    if not str(voice.get("speaker") or "").strip():
        errors.append("voice.speaker must be a non-empty string")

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
        errors.append(f"Exactly 1 beat must declare pre_silence_ms (220-280 ms); found {len(pre_silence_beats)}: {pre_silence_beats}")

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
            errors.append(f"Active WPM={active_wpm:.1f} outside 130..170 WPM guard (words={total_words}, active_speech_s={active_speech_s:.2f}s)")

    ep_id = str(script.get("episode_id", ""))
    ep_num = int(ep_num_m.group(1)) if (ep_num_m := re.match(r"^ep(\d+)", ep_id, flags=re.IGNORECASE)) else 0
    _, strict_v54 = hold_policy_for_script(script)

    def _norm_loop(s: str) -> list[str]:
        cleaned = s.replace("...", " ").replace("\u2014", " ").replace("\u2013", " ")
        return [w for w in (re.sub(r"[^a-z0-9']+", "", t.lower()) for t in cleaned.split()) if w]

    loop_bridge = script.get("loop_bridge", {})
    if loop_bridge.get("enabled"):
        full_sent = str(loop_bridge.get("full_sentence", "")).strip()
        split_word = str(loop_bridge.get("split_after_word", "")).strip()
        if not full_sent or not split_word:
            errors.append("loop_bridge.enabled=true requires non-empty full_sentence and split_after_word")
        else:
            sent_words = _norm_loop(full_sent)
            split_norm = re.sub(r"[^a-z0-9']+", "", split_word.lower())
            if split_norm not in sent_words[:-1]:
                errors.append(f"loop_bridge.split_after_word '{split_word}' not found as whole word before end of full_sentence")
            elif strict_v54 and not is_smoke:
                roles = {b.get("loop_role") for b in all_beats}
                if not {"opening_tail", "closing_lead"}.issubset(roles):
                    errors.append("loop_bridge.enabled=true requires both 'opening_tail' and 'closing_lead' beat loop_roles")
                else:
                    s_idx = sent_words.index(split_norm) + 1
                    got_open = [w for b in all_beats if b.get("loop_role") == "opening_tail" for w in _norm_loop(str(b.get("text", "")))]
                    got_close = [w for b in all_beats if b.get("loop_role") in ("closing_lead", "closing_bridge") for w in _norm_loop(str(b.get("text", "")))]
                    if got_close != sent_words[:s_idx] or got_open != sent_words[s_idx:]:
                        errors.append("loop_bridge.full_sentence does not match closing_lead + opening_tail beat text")

    if (ep_num >= 5 or strict_v54) and all_beats and not is_smoke:
        b1_txt = str(all_beats[0].get("text", "")).strip()
        if re.match(r"^(so|and|but|or|well)\b", b1_txt, flags=re.IGNORECASE):
            errors.append(f"B01: weak conjunction opener '{b1_txt}' banned for ep005+; lead with a strong concrete hook")

    if (p_style := script.get("prop_style")) is not None and p_style not in ("pen_hatch", "flat"):
        errors.append(f"Invalid prop_style '{p_style}'; expected 'pen_hatch' or 'flat'")
    seen_prop_keys: set[str] = set()
    for idx_p, p in enumerate(script.get("props") or []):
        pk, psub = (str(p.get("key") or "").strip(), str(p.get("subject") or "").strip()) if isinstance(p, dict) else ("", "")
        if not pk or not psub:
            errors.append(f"props[{idx_p}]: must be an object with non-empty 'key' and 'subject'")
        elif pk in seen_prop_keys:
            errors.append(f"props[{idx_p}]: duplicate prop key '{pk}'")
        seen_prop_keys.add(pk) if pk else None

    if strict_v54:
        th = load_thresholds()
        errors.extend(_validate_anti_spoiler(script))
        props = [p for p in (script.get("props") or []) if isinstance(p, dict)]
        p_cfg = th.get("props_per_episode") or {"min": 4, "max": 6}
        if not is_smoke and not (int(p_cfg["min"]) <= len(props) <= int(p_cfg["max"])):
            errors.append(f"props count={len(props)} outside {p_cfg['min']}..{p_cfg['max']} bespoke matte prop range (ep006+)")
        for p in props:
            if bad := check_matte_prop_subject(f"{p.get('key', '')} {p.get('subject', '')}"):
                errors.append(f"props.{p.get('key', '?')}: banned gloss/3D trigger word(s) {bad} (flat matte gouache only)")
        for st in stages:
            eb = str(st.get("eyebrow", ""))
            if re.search(r"\bep\.?\s*\d+|\bepisode\s+\d+", eb, flags=re.IGNORECASE):
                errors.append(f"{st.get('stage_id', '?')}: burned-in episode number forbidden in eyebrow '{eb}' (use EXHIBIT B // <PILLAR>)")

    errors.extend(validate_scene_graph(script, history_path=history_path, check_choreography=check_choreography))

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
