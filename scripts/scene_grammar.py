#!/usr/bin/env python3
"""Neutral v5.1 Grammar-of-Motion validator, computed_values binder & anti-repeat gate (<= 215 lines).

Zero cross-imports from any fenced stage module (prop_gen, audio, score_engine, direct, render, qa).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from scripts.choreography import collect_stage_shift_beats, hold_policy_for_script, validate_static_choreography

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HISTORY_PATH = ROOT / "references/history.jsonl"

ALLOWED_LAYOUTS = {"cold_open", "solo_center", "split_lr", "stack_tb", "asymmetric_2_1", "timeline_rail"}
ALLOWED_ACTORS = {
    "gouache_prop", "stat_plate", "receipt_card", "chart_plot", "scale_rig", "pull_quote",
    "hanging_tag", "connector_arrow", "stacked_units", "strip_sequence", "kinetic_intercut",
}
ALLOWED_VERBS = {
    "drop_settle", "ink_wipe", "stamp_slam", "xray_laser_scan", "draw_trace", "dim_spotlight", "ink_annotate",
}
ALLOWED_CAMERA_CUES = {"zoom_in", "pull_back"}
ALLOWED_CAMERA_TRANSITIONS = {"cold_open", "pan", "dolly", "zoom_detail", "crimson_slash", "paper_pull", "hard_ink_cut"}
BOUND_DISPLAY_FIELDS = {"value", "display", "delta", "footer_value", "left_value", "right_value", "badge"}
PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")
RAW_METRIC_RE = re.compile(r"(\$[0-9]|[-+]?[0-9]+(?:\.[0-9]+)?%)")


def _validate_verb_node(node: Any, ctx_label: str, errors: list[str]) -> None:
    if node is None:
        return
    if isinstance(node, list):
        for item in node:
            _validate_verb_node(item, ctx_label, errors)
        return
    if not isinstance(node, dict):
        errors.append(f"{ctx_label}: verb spec must be object/list")
        return
    mode = node.get("mode")
    if mode in ("parallel", "sequence"):
        items = node.get("items")
        if not isinstance(items, list) or not items:
            errors.append(f"{ctx_label}: {mode} verb requires non-empty items[]")
        else:
            for item in items:
                _validate_verb_node(item, ctx_label, errors)
        return
    verb = node.get("verb")
    if verb not in ALLOWED_VERBS:
        errors.append(f"{ctx_label}: invalid motion verb '{verb}'; allowed={sorted(ALLOWED_VERBS)}")


def _check_computed_bindings(obj: Any, computed: dict[str, Any], path: str, errors: list[str], *, strict_field: bool = False) -> None:
    if isinstance(obj, str):
        keys = PLACEHOLDER_RE.findall(obj)
        for k in keys:
            if k not in computed:
                errors.append(f"{path}: unresolved computed_values key '{{{k}}}'")
        stripped = PLACEHOLDER_RE.sub("", obj)
        if strict_field and RAW_METRIC_RE.search(stripped):
            errors.append(f"{path}: raw metric '{obj}' must be bound via computed_values '{{key}}'")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _check_computed_bindings(v, computed, f"{path}.{k}", errors, strict_field=(k in BOUND_DISPLAY_FIELDS))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            _check_computed_bindings(item, computed, f"{path}[{i}]", errors, strict_field=strict_field)


def interpolate_computed_values(obj: Any, computed: dict[str, Any] | None) -> Any:
    """Deterministically resolve {key} placeholders from verified computed_values."""
    if not computed:
        return obj
    if isinstance(obj, str):
        return PLACEHOLDER_RE.sub(lambda m: str(computed.get(m.group(1), m.group(0))), obj)
    if isinstance(obj, dict):
        return {k: interpolate_computed_values(v, computed) for k, v in obj.items()}
    if isinstance(obj, list):
        return [interpolate_computed_values(v, computed) for v in obj]
    return obj


_PROP_MODIFIERS = {
    "brass", "sand", "ceramic", "vintage", "antique", "wooden", "ochre", "slate",
    "old", "miniature", "gold", "silver", "red", "dark", "cream", "paper", "index",
}
_PROP_ROOTS = ("hourglass", "house", "brain", "tape_reel", "car_key", "ledger", "stopwatch", "clock")


def extract_prop_archetypes(script: dict[str, Any]) -> list[str]:
    """Normalize episode props into canonical archetype slugs so renames cannot bypass anti-repeat."""
    found: list[str] = []
    for p in script.get("props") or []:
        if not isinstance(p, dict):
            continue
        key = str(p.get("key", "")).strip().lower()
        subj = str(p.get("subject", "")).strip().lower()
        root = next((r for r in _PROP_ROOTS if r in key or r.replace("_", " ") in subj), None)
        if not root and key:
            parts = [tok for tok in key.split("_") if tok and tok not in _PROP_MODIFIERS]
            root = "_".join(parts) if parts else key
        if root and root not in found:
            found.append(root)
    return found


def extract_scale_icons(script: dict[str, Any]) -> list[str]:
    """Collect all scale_rig left_icon/right_icon tokens declared across stages."""
    found: list[str] = []
    for st in script.get("stages") or []:
        for a in (st.get("scene_graph") or {}).get("actors") or []:
            if a.get("type") != "scale_rig":
                continue
            for k in ("left_icon", "right_icon"):
                val = str(a.get(k) or "").strip().lower()
                if val and val not in found:
                    found.append(val)
    return found


def extract_episode_fingerprint(script: dict[str, Any]) -> dict[str, Any]:
    """Build compact structural & visual-metaphor fingerprint for references/history.jsonl anti-repeat checks."""
    stages = script.get("stages", [])
    seq: list[list[str]] = []
    opener_cam = "cold_open"
    for idx, st in enumerate(stages):
        sg = st.get("scene_graph") or {}
        layout = sg.get("layout", "legacy")
        actors = [a for a in sg.get("actors", []) if a.get("type") != "connector_arrow"]
        primary = actors[0]["type"] if actors else st.get("archetype", "unknown")
        seq.append([layout, primary])
        if idx == 0:
            opener_cam = st.get("camera_transition") or sg.get("camera_transition") or "cold_open"
    return {
        "episode_id": script.get("episode_id", "unknown"),
        "opening_world": stages[0].get("world", "daylight") if stages else "daylight",
        "score_arc": str((script.get("audio_mood") or {}).get("arc") or ""),
        "opener_layout": seq[0][0] if seq else "unknown",
        "opener_camera_path": opener_cam,
        "closer_layout": seq[-1][0] if seq else "unknown",
        "stage_sequence": seq,
        "prop_archetypes": extract_prop_archetypes(script),
        "scale_icons": extract_scale_icons(script),
    }


def load_history(history_path: Path = DEFAULT_HISTORY_PATH) -> list[dict[str, Any]]:
    if not history_path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in history_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s:
            rows.append(json.loads(s))
    return rows


def prior_history_rows(episode_id: str, history_path: Path = DEFAULT_HISTORY_PATH) -> list[dict[str, Any]]:
    """Return history.jsonl rows strictly prior to episode_id (ignoring _hook_ variant suffix)."""
    rows, ep_s = load_history(history_path), str(episode_id)
    base_id = ep_s.split("_hook_", 1)[0]
    ep_idx = next((i for i, r in enumerate(rows) if r.get("episode_id") in (ep_s, base_id)), None)
    if ep_idx is not None:
        return rows[:ep_idx]
    if ep_m := re.match(r"^ep(\d+)", ep_s, flags=re.IGNORECASE):
        cur_n = int(ep_m.group(1))
        return [
            r for r in rows
            if not (rm := re.match(r"^ep(\d+)", str(r.get("episode_id", "")), flags=re.IGNORECASE)) or int(rm.group(1)) < cur_n
        ]
    return rows


def check_anti_repeat(script: dict[str, Any], history_path: Path = DEFAULT_HISTORY_PATH) -> list[str]:
    """Reject opener/closer/>50% layout repeats vs last 2 eps, and prop/scale icon repeats vs last 6 eps (ep006+)."""
    errors: list[str] = []
    fp = extract_episode_fingerprint(script)
    all_prior = prior_history_rows(str(fp["episode_id"]), history_path)
    prior = all_prior[-2:]
    cur_pairs = [tuple(x) for x in fp["stage_sequence"]]

    for prev in prior:
        pid = prev.get("episode_id", "prev")
        if (
            fp["opener_layout"] == prev.get("opener_layout")
            and fp["opener_camera_path"] == prev.get("opener_camera_path")
        ):
            errors.append(
                f"Anti-repeat violation vs {pid}: reused opener layout+camera "
                f"({fp['opener_layout']} + {fp['opener_camera_path']})"
            )
        if fp["closer_layout"] == prev.get("closer_layout"):
            errors.append(f"Anti-repeat violation vs {pid}: reused closer layout '{fp['closer_layout']}'")
        prev_pairs = [tuple(x) for x in prev.get("stage_sequence", [])]
        if cur_pairs and prev_pairs:
            matches = sum(1 for a, b in zip(cur_pairs, prev_pairs) if a == b)
            overlap = matches / max(len(cur_pairs), len(prev_pairs))
            if overlap > 0.50:
                errors.append(
                    f"Anti-repeat violation vs {pid}: {overlap * 100:.0f}% (layout, primary_actor) "
                    f"sequence overlap (> 50% limit)"
                )

    _, enforce_6ep = hold_policy_for_script(script)
    if enforce_6ep:
        cur_props = set(fp.get("prop_archetypes") or [])
        cur_icons = set(fp.get("scale_icons") or [])
        for prev in all_prior[-6:]:
            pid = prev.get("episode_id", "prev")
            dup_props = sorted(cur_props & set(prev.get("prop_archetypes") or []))
            if dup_props:
                errors.append(f"Anti-repeat (6-ep) violation vs {pid}: reused prop_archetypes {dup_props}")
            dup_icons = sorted(cur_icons & set(prev.get("scale_icons") or []))
            if dup_icons:
                errors.append(f"Anti-repeat (6-ep) violation vs {pid}: reused scale_icons {dup_icons}")
    return errors


def _validate_actors(
    actors: list[Any], prop_keys: set[str], computed: dict[str, Any], ctx: str, errors: list[str]
) -> set[str]:
    actor_ids = {str(a.get("id")).strip() for a in actors if isinstance(a, dict) and str(a.get("id") or "").strip()}
    seen: set[str] = set()
    for a in actors:
        aid = str(a.get("id") or "").strip() if isinstance(a, dict) else ""
        if not aid:
            errors.append(f"{ctx}: actor missing non-empty 'id'")
            continue
        if aid in seen:
            errors.append(f"{ctx}: duplicate actor id '{aid}'")
        seen.add(aid)
        atype = a.get("type")
        if atype not in ALLOWED_ACTORS:
            errors.append(f"{ctx}.{aid}: invalid actor type '{atype}'; allowed={sorted(ALLOWED_ACTORS)}")
        if atype == "gouache_prop" and a.get("prop_key") not in prop_keys:
            errors.append(f"{ctx}.{aid}: gouache_prop key '{a.get('prop_key')}' not declared in script.props")
        if atype == "kinetic_intercut" and a.get("watermark_prop") and a["watermark_prop"] not in prop_keys:
            errors.append(f"{ctx}.{aid}: kinetic_intercut watermark_prop '{a['watermark_prop']}' not in script.props")
        if a.get("display_style") == "cold_open" or a.get("slot") == "cold_headline":
            raw_hl = str(a.get("headline_serif") or a.get("quote") or a.get("value") or "")
            hl_words = str(interpolate_computed_values(raw_hl, computed)).split()
            if len(hl_words) > 4:
                errors.append(f"{ctx}.{aid}: cold_open headline exceeds 4-word limit ({len(hl_words)} words)")
        if atype == "connector_arrow" and (a.get("from") not in actor_ids or a.get("to") not in actor_ids):
            errors.append(f"{ctx}.{aid}: connector_arrow from/to must reference actor ids in {ctx}")
        _validate_verb_node(a.get("verbs"), f"{ctx}.{aid}", errors)
    return actor_ids


def validate_scene_graph(
    script: dict[str, Any], *, history_path: Path = DEFAULT_HISTORY_PATH, check_choreography: bool = True
) -> list[str]:
    """Validate v5.1 declarative scene_graph stages, computed_values bindings & anti-repeat rules."""
    errors: list[str] = []
    stages = script.get("stages", [])
    cov_sg = (script.get("cover") or {}).get("scene_graph")
    if not any(st.get("scene_graph") or st.get("archetype") == "grammar_scene" for st in stages) and not isinstance(cov_sg, dict):
        return errors

    computed = script.get("computed_values")
    if not isinstance(computed, dict) or not computed:
        errors.append("v5.1 scene_graph episodes must declare non-empty top-level 'computed_values'")
        computed = {}

    prop_keys = {str(p.get("key")) for p in (script.get("props") or []) if isinstance(p, dict)}
    _check_computed_bindings(script.get("cover", {}), computed, "cover", errors)
    _check_computed_bindings(script.get("carousel", {}), computed, "carousel", errors)
    if isinstance(cov_sg, dict) and isinstance(cov_sg.get("actors"), list):
        _validate_actors(cov_sg["actors"], prop_keys, computed, "cover", errors)

    for st in stages:
        sid = st.get("stage_id", "?")
        sg = st.get("scene_graph")
        if not isinstance(sg, dict):
            errors.append(f"{sid}: missing scene_graph object")
            continue
        layout = sg.get("layout")
        if layout not in ALLOWED_LAYOUTS:
            errors.append(f"{sid}: invalid scene_graph.layout '{layout}'; allowed={sorted(ALLOWED_LAYOUTS)}")
        cam_t = st.get("camera_transition") or sg.get("camera_transition") or "cold_open"
        if cam_t not in ALLOWED_CAMERA_TRANSITIONS:
            errors.append(f"{sid}: invalid camera_transition '{cam_t}'; allowed={sorted(ALLOWED_CAMERA_TRANSITIONS)}")

        actors = sg.get("actors")
        if not isinstance(actors, list) or not actors:
            errors.append(f"{sid}: scene_graph.actors must be a non-empty list")
            continue
        actor_ids = _validate_actors(actors, prop_keys, computed, sid, errors)
        _check_computed_bindings(sg, computed, f"{sid}.scene_graph", errors)

        beats = st.get("beats", [])
        hold_limit_s, strict_focal = hold_policy_for_script(script)
        shift_beats = collect_stage_shift_beats(actors, beats, strict_focal=strict_focal)
        wpm = float((script.get("voice") or {}).get("target_wpm") or 150)
        strict_stage_cap = strict_focal or script.get("pacing_version") == "v5.3" or len(stages) >= 5
        hold_s = 0.0
        stage_s = 0.0
        has_mid_shift = False

        for b_idx, bt in enumerate(beats):
            bid = bt.get("beat_id", "?")
            b_verbs = bt.get("verbs") if "verbs" in bt else (bt.get("action") or {}).get("verbs")
            if b_verbs is not None and not isinstance(b_verbs, list):
                errors.append(f"{bid}: beat verbs must be a list of verb objects")
            elif isinstance(b_verbs, list):
                for bv in b_verbs:
                    if not isinstance(bv, dict) or (bv.get("actor") not in actor_ids and bv.get("actor") != "*"):
                        errors.append(f"{bid}: verb references unknown actor '{bv.get('actor') if isinstance(bv, dict) else bv}' in {sid}")
                    _validate_verb_node(bv, f"{bid}", errors)

            cue = bt.get("camera_cue")
            if cue is not None:
                raw_scale = cue.get("scale", 1.16) if isinstance(cue, dict) else None
                if not isinstance(cue, dict) or cue.get("op") not in ALLOWED_CAMERA_CUES:
                    errors.append(f"{bid}: invalid camera_cue op '{cue}'; allowed={sorted(ALLOWED_CAMERA_CUES)}")
                elif cue.get("target") and cue["target"] not in actor_ids:
                    errors.append(f"{bid}: camera_cue target '{cue['target']}' not in {sid} actors")
                elif isinstance(raw_scale, bool) or not isinstance(raw_scale, (int, float)) or float(raw_scale) < 1.0:
                    errors.append(f"{bid}: camera_cue scale {raw_scale!r} must be a number >= 1.0")
                elif float(raw_scale) > 1.20:
                    errors.append(f"{bid}: camera_cue scale {raw_scale} exceeds 1.20 safe Lane-2 limit")

            pre_s = float(bt.get("pre_silence_ms", 0)) / 1000.0
            hold_s += pre_s
            is_shift = b_idx > 0 and bid in shift_beats
            if is_shift:
                if hold_s > hold_limit_s:
                    errors.append(f"{sid}.{bid}: static visual hold {hold_s:.1f}s exceeds {hold_limit_s}s limit")
                hold_s, has_mid_shift = 0.0, True
            words_n = len(str(bt.get("text", "")).split())
            body_s = (words_n / (wpm / 60.0) if words_n else 0.0) + float(bt.get("hold_ms", 0)) / 1000.0
            hold_s += body_s
            stage_s += pre_s + body_s
            if hold_s > hold_limit_s:
                errors.append(f"{sid}.{bid}: static visual hold {hold_s:.1f}s exceeds {hold_limit_s}s limit")

        if strict_stage_cap and stage_s > hold_limit_s and not has_mid_shift:
            errors.append(f"{sid}: stage duration {stage_s:.1f}s exceeds {hold_limit_s}s without mid-stage camera/actor shift")

    if check_choreography:
        errors.extend(validate_static_choreography(script))
    errors.extend(check_anti_repeat(script, history_path=history_path))
    return errors
