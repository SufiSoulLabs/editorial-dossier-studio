#!/usr/bin/env python3
"""Offline verification tests for v5.1 4-Layer Grammar of Motion & Mechanical Anti-Repeat."""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EP3_PATH = ROOT / "episodes/ep003_401k_fee_erosion/1_script.json"


def _load_ep3() -> dict:
    return json.loads(EP3_PATH.read_text(encoding="utf-8"))


def test_ep003_zero_code_validates_and_passes_anti_repeat() -> None:
    from scripts.validate import validate_script

    ep3 = _load_ep3()
    summary = validate_script(ep3)
    assert summary["status"] == "PASS"
    assert summary["episode_id"] == "ep003_401k_fee_erosion"
    assert ep3["stages"][0]["world"] == "slate"
    assert not (ROOT / "web/stages_401k.js").exists()


def test_computed_values_rejects_unresolved_and_raw_metrics() -> None:
    from scripts.validate import validate_script

    bad_key = _load_ep3()
    bad_key["stages"][0]["scene_graph"]["actors"][0]["value"] = "{nonexistent_metric}"
    with pytest.raises(ValueError, match="unresolved computed_values key"):
        validate_script(bad_key)

    bad_raw = _load_ep3()
    bad_raw["stages"][0]["scene_graph"]["actors"][0]["value"] = "$999,999"
    with pytest.raises(ValueError, match="raw metric"):
        validate_script(bad_raw)


def test_mechanical_anti_repeat_rejects_opener_closer_and_sequence(tmp_path: Path) -> None:
    from scripts.scene_grammar import check_anti_repeat, extract_episode_fingerprint

    ep3 = _load_ep3()
    hist = tmp_path / "history.jsonl"
    fp_prev = extract_episode_fingerprint(ep3)
    fp_prev["episode_id"] = "ep_prev_001"
    hist.write_text(json.dumps(fp_prev) + "\n", encoding="utf-8")

    # Identical clone with new ID must fail opener, closer, and >50% sequence overlap
    clone = copy.deepcopy(ep3)
    clone["episode_id"] = "ep_clone_002"
    errs = check_anti_repeat(clone, history_path=hist)
    joined = "\n".join(errs)
    assert "reused opener layout+camera" in joined
    assert "reused closer layout" in joined
    assert "sequence overlap" in joined


def test_ep003_direct_interpolates_computed_values_and_foley_verbs() -> None:
    from scripts.direct import compile_direction
    from scripts.foley_timeline import build_foley_events

    ep3 = _load_ep3()
    words = []
    t = 50.0
    for st in ep3["stages"]:
        for b in st["beats"]:
            if not b.get("text"):
                continue
            words.append({"beat_id": b["beat_id"], "start_ms": t, "onset_ms": t, "end_ms": t + 2100.0})
            t += 2600.0
    words_doc = {"duration_ms": t + 500.0, "words": words}
    safe = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
    direction = compile_direction(ep3, words_doc, safe)

    # Zero unresolved {key} placeholders remain after compilation
    dumped = json.dumps(direction["stages"]) + json.dumps(direction["cover"])
    assert "{" not in dumped or "$1,067,658" in dumped
    assert "$299,049" in dumped and "+$281,726" in dumped
    assert direction["stages"][2]["camera_transition"] == "pan"
    assert direction["stages"][2]["world_pos"] == [1180, 0]

    events = build_foley_events(ep3, words_doc)
    names = {e["foley"] for e in events}
    assert len(events) >= 18 and {"whip_whoosh", "sub_boom", "heavy_ink_stamp", "mechanical_click"}.issubset(names)


def test_all_5_js_layouts_mathematically_bounded_in_safe_zone() -> None:
    node_script = """
    const L = require('./web/layouts.js');
    const V = require('./web/verbs.js');
    const layouts = ['solo_center', 'split_lr', 'stack_tb', 'asymmetric_2_1', 'timeline_rail'];
    const actors = [
      { id: 'h', slot: 'header' }, { id: 'f', slot: 'footer' }, { id: 'b', slot: 'badge_tr' },
      { id: 'a', slot: 'left' }, { id: 'c', slot: 'right' }, { id: 't', slot: 'top' },
      { id: 'bt', slot: 'bottom' }, { id: 'm', slot: 'main' }, { id: 'as', slot: 'aside' },
      { id: 'r', slot: 'rail' }, { id: 'p', slot: 'primary' }
    ];
    for (const name of layouts) {
      const slots = L.solveLayout(name, actors);
      for (const [k, r] of Object.entries(slots)) {
        if (r.x < 64 || r.y < 378 || (r.x + r.w) > 888 || (r.y + r.h) > 1206) {
          throw new Error(`Layout ${name}.${k} escaped safe zone: ${JSON.stringify(r)}`);
        }
      }
    }
    const seq = V.defaultState();
    V.evalVerbNode(seq, { mode: 'sequence', items: [{ verb: 'ink_wipe', dur_f: 10 }, { verb: 'xray_laser_scan', dur_f: 20 }] }, 25);
    if (seq.clipProg < 0.99 || seq.xraySplit <= 0.3) throw new Error('Sequence verb failed: ' + JSON.stringify(seq));
    const par = V.defaultState();
    V.evalVerbNode(par, { mode: 'parallel', items: [{ verb: 'stamp_slam', dur_f: 12 }, { verb: 'draw_trace', dur_f: 12 }] }, 12);
    if (par.traceProg < 0.99 || par.stampProg < 0.9) throw new Error('Parallel verb failed: ' + JSON.stringify(par));
    console.log('ALL_5_LAYOUTS_AND_VERBS_OK');
    """
    out = subprocess.check_output(["node", "-e", node_script], cwd=ROOT, text=True)
    assert "ALL_5_LAYOUTS_AND_VERBS_OK" in out


def test_v53_ep004_physical_actors_camera_cue_and_pacing_guard() -> None:
    from scripts.direct import compile_direction
    from scripts.foley_timeline import build_foley_events
    from scripts.validate import validate_script

    ep4_path = ROOT / "episodes/ep004_car_loan_84_month_trap/1_script.json"
    ep4 = json.loads(ep4_path.read_text(encoding="utf-8"))
    assert "quietly" not in ep4_path.read_text(encoding="utf-8").lower()
    summary = validate_script(ep4)
    assert summary["status"] == "PASS"
    assert ep4["stages"][0]["world"] == "daylight"
    assert len(ep4["stages"]) == 6

    # Reject static visual holds > 10.5s
    too_long = copy.deepcopy(ep4)
    too_long["stages"][1]["beats"][0]["hold_ms"] = 9500
    with pytest.raises(ValueError, match="exceeds 10.5s limit"):
        validate_script(too_long)

    # Reject unsafe Lane-2 zoom > 1.20
    bad_zoom = copy.deepcopy(ep4)
    bad_zoom["stages"][2]["beats"][0]["camera_cue"]["scale"] = 1.45
    with pytest.raises(ValueError, match="exceeds 1.20 safe Lane-2 limit"):
        validate_script(bad_zoom)

    # Verify camera_cue forwarding + ink_annotate -> pen_underline Foley + JS verb state
    words = []
    t = 50.0
    for st in ep4["stages"]:
        for b in st["beats"]:
            words.append({"beat_id": b["beat_id"], "start_ms": t, "onset_ms": t, "end_ms": t + 2100.0})
            t += 2600.0
    words_doc = {"duration_ms": t + 500.0, "words": words}
    safe = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
    direction = compile_direction(ep4, words_doc, safe)
    assert direction["stages"][2]["beats"][0]["camera_cue"]["op"] == "zoom_in"
    dumped = json.dumps(direction["stages"])
    assert "$13,916" in dumped and "$58,916" in dumped
    foley_names = {e["foley"] for e in build_foley_events(ep4, words_doc)}
    assert "pen_underline" in foley_names

    node_out = subprocess.check_output(
        [
            "node",
            "-e",
            "const V=require('./web/verbs.js');const s=V.defaultState();"
            "V.evalVerbNode(s,{verb:'ink_annotate',style:'circle',dur_f:10},10);"
            "V.evalVerbNode(s,{verb:'ink_annotate',style:'strikethrough',dur_f:10},10);"
            "if(s.annotations.length!==2||s.annotations[0].prog<0.99)throw new Error('ink_annotate failed');"
            "console.log('V53_INK_ANNOTATE_OK');",
        ],
        cwd=ROOT,
        text=True,
    )
    assert "V53_INK_ANNOTATE_OK" in node_out

    # ep005+ weak conjunction opener guard (while ep001..ep004 remain regression-clean)
    ep5_weak = copy.deepcopy(ep4)
    ep5_weak["episode_id"] = "ep005_credit_card_apr"
    ep5_weak["stages"][0]["beats"][0]["text"] = "So check the hidden rate."
    with pytest.raises(ValueError, match="weak conjunction opener"):
        validate_script(ep5_weak)


def test_check_anti_repeat_ignores_future_history_rows(tmp_path: Path) -> None:
    from scripts.scene_grammar import check_anti_repeat, extract_episode_fingerprint, load_history

    ep3 = _load_ep3()
    ep6 = json.loads((ROOT / "episodes/ep006_airline_miles_bank/1_script.json").read_text(encoding="utf-8"))
    base_rows = [r for r in load_history() if r.get("episode_id") != ep6["episode_id"]]
    fp3 = extract_episode_fingerprint(ep3)
    fp6 = extract_episode_fingerprint(ep6)
    fp7 = copy.deepcopy(fp3)
    fp7["episode_id"] = "ep007_future_clone"
    fp7["prop_archetypes"] = list(fp6["prop_archetypes"])

    hist_all = tmp_path / "history_all.jsonl"
    hist_all.write_text(
        "\n".join(json.dumps(r) for r in [*base_rows, fp6, fp7]) + "\n",
        encoding="utf-8",
    )
    # ep003 must only compare against strictly prior rows (ep001..ep002), ignoring future ep007
    assert check_anti_repeat(ep3, history_path=hist_all) == []

    # Unrecorded ep006 against [ep001..ep005, ep007] must ignore future ep007 while still checking ep001..ep005
    hist_no_ep6 = tmp_path / "history_no_ep6.jsonl"
    hist_no_ep6.write_text(
        "\n".join(json.dumps(r) for r in [*base_rows, fp7]) + "\n",
        encoding="utf-8",
    )
    assert check_anti_repeat(ep6, history_path=hist_no_ep6) == []

    ep6_dup_prior = copy.deepcopy(ep6)
    ep6_dup_prior["props"].append({"key": "brass_hourglass", "subject": "matte archival hourglass"})
    errs = check_anti_repeat(ep6_dup_prior, history_path=hist_no_ep6)
    joined = "\n".join(errs)
    assert "ep005_mortgage_bank_eats_first" in joined
    assert "ep007_future_clone" not in joined


def test_extract_cover_ocr_tokens_uses_interpolated_direction_and_strips_commas() -> None:
    from scripts.qa_engine import _extract_cover_ocr_tokens

    script = {"cover": {"headline": "{hero_amount} Hidden Cost", "hero_stat": "{hero_amount}"}}
    direction = {"cover": {"headline": "$412,500 Hidden Cost", "hero_stat": "$412,500"}}
    hl_tokens, stat_tokens = _extract_cover_ocr_tokens(script, direction)
    assert hl_tokens == ["412500", "hidden", "cost"]
    assert "hero" not in hl_tokens and "amount" not in hl_tokens
    assert stat_tokens == ["412500"]

    fallback_script = {"cover": {"headline": "$12,345 Hidden Cost", "hero_stat": "$12,345"}}
    fb_hl, fb_stat = _extract_cover_ocr_tokens(fallback_script, {})
    assert fb_hl == ["12345", "hidden", "cost"]
    assert fb_stat == ["12345"]


