#!/usr/bin/env python3
"""TDD unit tests for Slice 1: Pre-render choreography, slot/beat-ID, overlap & real-audio 4.5s freeze gate."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from scripts.direct import compile_direction
from scripts.validate import validate_script

ROOT = Path(__file__).resolve().parent.parent
SAFE_ZONES = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
EP3_PATH = ROOT / "episodes/ep003_401k_fee_erosion/1_script.json"
EP4_PATH = ROOT / "episodes/ep004_car_loan_84_month_trap/1_script.json"
EP5_PATH = ROOT / "episodes/ep005_mortgage_bank_eats_first/1_script.json"
EP6_PATH = ROOT / "episodes/ep006_airline_miles_bank/1_script.json"


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _make_words_doc(
    script: dict[str, Any], *, default_dur_ms: float = 1800.0, overrides_ms: dict[str, float] | None = None
) -> dict[str, Any]:
    ov = overrides_ms or {}
    words: list[dict[str, Any]] = []
    t = 0.0
    for st in script["stages"]:
        for bt in st["beats"]:
            bid = bt["beat_id"]
            if not bt.get("text"):
                t += max(300.0, float(bt.get("hold_ms", 0))) + 200.0
                continue
            dur = float(ov.get(bid, default_dur_ms))
            end_t = max(t + 120.0, t + dur - float(bt.get("hold_ms", 0)))
            words.append({"beat_id": bid, "word": "w", "start_ms": t, "onset_ms": t, "end_ms": end_t})
            t += dur
    return {"duration_ms": t, "words": words}


def _clean_ep6(episode_id: str = "ep006_preflight_test") -> dict[str, Any]:
    sc = _load(EP6_PATH)
    sc["episode_id"] = episode_id
    return sc


def _prep_s2_static_pair(sc: dict[str, Any]) -> dict[str, Any]:
    """Keep S2 B05+B06 under WPM estimate (passes validate_script) while removing B06 visual shift."""
    s2 = sc["stages"][1]
    s2["beats"][0]["text"], s2["beats"][0]["hold_ms"] = "Look inside the pitch.", 100
    s2["beats"][1]["text"], s2["beats"][1]["hold_ms"] = "Miles print from air.", 100
    s2["beats"][1].pop("camera_cue", None)
    s2["scene_graph"]["actors"][3]["steps"][1]["enter_beat"] = "B05"
    return s2


def test_valid_scene_graph_episodes_and_legacy_exemption_compile() -> None:
    for path in (EP3_PATH, EP4_PATH, EP5_PATH, EP6_PATH):
        sc = _load(path)
        out = compile_direction(sc, _make_words_doc(sc), SAFE_ZONES)
        assert out["episode_id"] == sc["episode_id"] and len(out["stages"]) == len(sc["stages"])

    # Legacy ep005 (ep001..ep005 & pacing_version < v5.4) allows 6.5s hold under legacy_max_visual_hold_s (10.5s)
    ep5 = _load(EP5_PATH)
    assert compile_direction(ep5, _make_words_doc(ep5, overrides_ms={"B05": 6500.0}), SAFE_ZONES)["stages"]

    # Legacy non-scene_graph script (ep001) skips scene_graph preflight cleanly
    ep1 = _load(ROOT / "episodes/ep001_free_shipping_tax/1_script.json")
    assert compile_direction(ep1, _make_words_doc(ep1, default_dur_ms=5200.0), SAFE_ZONES)["stages"]


@pytest.mark.parametrize("episode_id", ["gift_card_breakage_01", "ep006_real_audio_freeze"])
def test_strict_4_5s_real_audio_hold_enforced_for_custom_and_ep006(episode_id: str, tmp_path: Path) -> None:
    sc = _clean_ep6(episode_id)
    _prep_s2_static_pair(sc)
    hist = tmp_path / "empty_history.jsonl"

    # 4.8s real-audio static span (B05=2.4s + B06=2.4s) MUST fail loudly with stage_id, beat_id, and seconds
    with pytest.raises(ValueError) as exc_info:
        compile_direction(sc, _make_words_doc(sc, overrides_ms={"B05": 2400.0, "B06": 2400.0}), SAFE_ZONES, history_path=hist)
    msg = str(exc_info.value)
    assert "S2" in msg and "B05" in msg and "B07" in msg and "4.80s" in msg and "4.5s" in msg

    # 4.4s real-audio static span (B05=2.2s + B06=2.2s) MUST pass
    assert compile_direction(sc, _make_words_doc(sc, overrides_ms={"B05": 2200.0, "B06": 2200.0}), SAFE_ZONES, history_path=hist)["stages"]


def _apply_s2_shift(sc: dict[str, Any], mode: str, *, shorten: bool) -> None:
    s2 = _prep_s2_static_pair(sc) if shorten else sc["stages"][1]
    if not shorten:
        s2["beats"][1].pop("camera_cue", None)
        s2["scene_graph"]["actors"][3]["steps"][1]["enter_beat"] = "B05"
    actors = s2["scene_graph"]["actors"]
    if mode == "rows":
        actors[3] = {"id": "s2_chart", "type": "receipt_card", "slot": "bottom", "merchant": "LEDGER", "rows": [
            {"label": "A", "value": "{rev_usd}", "enter_beat": "B05"}, {"label": "B", "value": "{flight_profit_usd}", "enter_beat": "B06"},
        ]}
    elif mode == "mutate_beat":
        actors[3] = {"id": "s2_chart", "type": "receipt_card", "slot": "bottom", "merchant": "LEDGER", "mutate_beat": "B06",
                     "rows": [{"label": "A", "value": "{rev_usd}", "mutated_value": "{flight_profit_usd}"}]}
    elif mode == "verb_xray":
        s2["beats"][1]["verbs"] = [{"actor": "s2_tag", "verb": "xray_laser_scan", "dur_f": 24}]
    elif mode == "verb_dim_out":
        s2["beats"][1]["verbs"] = [{"actor": "s2_tag", "verb": "dim_spotlight", "focus": False, "dur_f": 12}]
    elif mode == "camera_cue":
        s2["beats"][1]["camera_cue"] = {"op": "zoom_in", "target": "s2_chart", "scale": 1.08, "dur_f": 12}
    elif mode in ("footer", "header", "badge_tr"):
        actors.extend([
            {"id": "p_a", "type": "stat_plate", "slot": mode, "value": "{rev_usd}", "enter_beat": "B05", "exit_beat": "B06"},
            {"id": "p_b", "type": "stat_plate", "slot": mode, "value": "{flight_profit_usd}", "enter_beat": "B06"},
        ])
    elif mode == "peripheral_verb":
        actors.append({"id": "p_ftr", "type": "stat_plate", "slot": "footer", "value": "{rev_usd}"})
        s2["beats"][1]["verbs"] = [{"actor": "p_ftr", "verb": "stamp_slam", "dur_f": 10}]
    elif mode == "dim_focus_true":
        s2["beats"][1]["verbs"] = [{"actor": "s2_tag", "verb": "dim_spotlight", "focus": True, "dur_f": 10}]


@pytest.mark.parametrize("mode", ["rows", "mutate_beat", "verb_xray", "verb_dim_out"])
def test_focal_body_splits_pass_validate_and_direct(mode: str, tmp_path: Path) -> None:
    sc_wpm, sc_dir = _clean_ep6(f"custom_ok_{mode}"), _clean_ep6(f"ep006_ok_{mode}")
    hist = tmp_path / "empty_history.jsonl"
    _apply_s2_shift(sc_wpm, mode, shorten=False)
    _apply_s2_shift(sc_dir, mode, shorten=True)
    assert validate_script(sc_wpm, history_path=hist)["status"] == "PASS"
    assert compile_direction(sc_dir, _make_words_doc(sc_dir, overrides_ms={"B05": 3000.0, "B06": 3000.0}), SAFE_ZONES, history_path=hist)["stages"][1]["stage_id"] == "S2"


@pytest.mark.parametrize("mode", ["camera_cue", "footer", "header", "badge_tr", "cold_headline", "peripheral_verb", "dim_focus_true"])
def test_non_focal_shifts_fail_both_validate_and_direct(mode: str, tmp_path: Path) -> None:
    sc_wpm, sc_dir = _clean_ep6(f"custom_fail_{mode}"), _clean_ep6(f"ep006_fail_{mode}")
    hist = tmp_path / "empty_history.jsonl"
    if mode == "cold_headline":
        for sc, shorten in ((sc_wpm, False), (sc_dir, True)):
            s1 = sc["stages"][0]
            s1["beats"][1].pop("verbs", None)
            s1["beats"][1].pop("camera_cue", None)
            s1["scene_graph"]["actors"][0]["exit_beat"] = "B02"
            s1["scene_graph"]["actors"].append({"id": "s1_hl2", "type": "stat_plate", "slot": "cold_headline", "display_style": "cold_open", "headline_serif": "BANK RULES", "enter_beat": "B02"})
            if shorten:
                s1["beats"][0]["text"], s1["beats"][0]["hold_ms"] = "Banks with wings.", 100
                sc["loop_bridge"]["full_sentence"] = "Which is why airlines fly jets, banks with wings."
                s1["beats"][1]["text"], s1["beats"][1]["hold_ms"] = "Five percent margin.", 100
        sid, ov = "S1", {"B01": 3000.0, "B02": 3000.0}
    else:
        _apply_s2_shift(sc_wpm, mode, shorten=False)
        _apply_s2_shift(sc_dir, mode, shorten=True)
        sid, ov = "S2", {"B05": 3000.0, "B06": 3000.0}
    with pytest.raises(ValueError, match=f"{sid}.*static visual hold"):
        validate_script(sc_wpm, history_path=hist)
    with pytest.raises(ValueError, match=f"{sid}.*static visual hold"):
        compile_direction(sc_dir, _make_words_doc(sc_dir, overrides_ms=ov), SAFE_ZONES, history_path=hist)


def test_thesis_plaque_three_beat_closer_passes_without_false_positive() -> None:
    sc = _clean_ep6("ep006_thesis_closer_ok")
    s4 = sc["stages"][3]
    s4["beats"][1]["text"], s4["beats"][1]["hold_ms"] = "Profit lives inside.", 80
    s4["beats"][2]["text"], s4["beats"][2]["hold_ms"] = "Passes market cards.", 80
    s4["beats"][2].pop("camera_cue", None)
    s4["beats"][3]["text"] = "Airlines fly jets..."
    sc["loop_bridge"]["full_sentence"] = "Airlines fly jets, they are really banks with wings."
    s4["beats"][3].pop("camera_cue", None)
    # 3 beats x 3.2s = 9.6s total across B14, B15, B16 -> must pass via thesis_plaque phase shifts
    words = _make_words_doc(sc, overrides_ms={"B14": 3200.0, "B15": 3200.0, "B16": 3200.0})
    assert compile_direction(sc, words, SAFE_ZONES)["stages"][3]["stage_id"] == "S4"


def test_invalid_stage_and_cover_slots_fail_loudly() -> None:
    sc_wrong = _clean_ep6("ep006_bad_slot_layout")
    sc_wrong["stages"][3]["scene_graph"]["actors"][0]["slot"] = "top"
    with pytest.raises(ValueError) as exc_wrong:
        compile_direction(sc_wrong, _make_words_doc(sc_wrong), SAFE_ZONES)
    assert all(k in str(exc_wrong.value) for k in ("S4", "s4_passport", "top", "split_lr"))

    sc_typo = _clean_ep6("ep006_bad_slot_typo")
    sc_typo["stages"][2]["scene_graph"]["actors"][0]["slot"] = "primry"
    with pytest.raises(ValueError) as exc_typo:
        compile_direction(sc_typo, _make_words_doc(sc_typo), SAFE_ZONES)
    assert all(k in str(exc_typo.value) for k in ("S3", "s3_tail", "primry"))

    sc_cov = _clean_ep6("ep006_bad_cover_slot")
    sc_cov["cover"]["scene_graph"]["actors"][0]["slot"] = "left"
    with pytest.raises(ValueError) as exc_cov:
        compile_direction(sc_cov, _make_words_doc(sc_cov), SAFE_ZONES)
    msg_c = str(exc_cov.value)
    assert "cover" in msg_c.lower() and "cov_pass" in msg_c and "left" in msg_c


@pytest.mark.parametrize(
    ("field_name", "bad_bid"),
    [
        ("enter_beat", "B99"),
        ("exit_beat", "B05"),  # cross-stage ref S1 -> S2
        ("mutate_beat", "B88"),
        ("ribbon_enter_beat", "B77"),
        ("footer_enter_beat", "B66"),
    ],
)
def test_unknown_and_cross_stage_actor_beat_refs_fail(field_name: str, bad_bid: str) -> None:
    sc = _clean_ep6(f"ep006_bad_ref_{field_name}")
    idx = (2, 2, "S3") if field_name == "footer_enter_beat" else (0, 2, "S1")
    actor = sc["stages"][idx[0]]["scene_graph"]["actors"][idx[1]]
    actor[field_name] = bad_bid
    with pytest.raises(ValueError) as exc_info:
        compile_direction(sc, _make_words_doc(sc), SAFE_ZONES)
    assert all(k in str(exc_info.value) for k in (idx[2], actor["id"], field_name, bad_bid))


@pytest.mark.parametrize("list_field", ["rows", "steps", "columns", "cards"])
def test_unknown_sub_item_beat_refs_fail_with_path(list_field: str) -> None:
    sc = _clean_ep6(f"ep006_bad_sub_{list_field}")
    sc["stages"][1]["beats"][1]["verbs"] = [{"actor": "s2_tag", "verb": "xray_laser_scan", "dur_f": 14}]
    if list_field == "rows":
        sc["stages"][2]["scene_graph"]["actors"][2]["rows"][1]["enter_beat"] = "B01"
        expected = ("S3", "s3_receipt", "rows[1].enter_beat", "B01")
    elif list_field == "steps":
        sc["stages"][1]["scene_graph"]["actors"][3]["steps"][1]["enter_beat"] = "B99"
        expected = ("S2", "s2_chart", "steps[1].enter_beat", "B99")
    elif list_field == "columns":
        sc["stages"][1]["scene_graph"]["actors"][3] = {
            "id": "s2_chart", "type": "stacked_units", "slot": "bottom",
            "columns": [{"label": "A", "units": 2, "display": "{flight_profit_usd}", "enter_beat": "B05"},
                        {"label": "B", "units": 4, "display": "{miles_profit_usd}", "enter_beat": "B404"}],
        }
        expected = ("S2", "s2_chart", "columns[1].enter_beat", "B404")
    else:
        sc["stages"][1]["scene_graph"]["actors"][3] = {
            "id": "s2_chart", "type": "strip_sequence", "slot": "bottom",
            "cards": [{"top_tag": "1", "value": "{flight_profit_usd}", "enter_beat": "B05"},
                      {"top_tag": "2", "value": "{miles_profit_usd}", "enter_beat": "B13"}],
        }
        expected = ("S2", "s2_chart", "cards[1].enter_beat", "B13")
    with pytest.raises(ValueError) as exc_info:
        compile_direction(sc, _make_words_doc(sc), SAFE_ZONES)
    assert all(k in str(exc_info.value) for k in expected)


def test_inverted_and_zero_length_actor_lifetimes_fail() -> None:
    for exit_bid in ("B02", "B03"):
        sc = _clean_ep6(f"ep006_life_{exit_bid}")
        sc["stages"][0]["scene_graph"]["actors"][3]["exit_beat"] = exit_bid
        with pytest.raises(ValueError) as exc_info:
            compile_direction(sc, _make_words_doc(sc), SAFE_ZONES)
        assert all(k in str(exc_info.value) for k in ("S1", "s1_ticket_strip", exit_bid))


def test_same_slot_alias_full_rail_and_double_intercut_overlaps_fail() -> None:
    # 1. Direct same slot (hero + hero overlapping on B03)
    sc_dir = _clean_ep6("ep006_ov_direct")
    sc_dir["stages"][0]["scene_graph"]["actors"][1]["exit_beat"] = "B04"
    with pytest.raises(ValueError) as e1:
        compile_direction(sc_dir, _make_words_doc(sc_dir), SAFE_ZONES)
    assert all(k in str(e1.value) for k in ("S1", "s1_pass", "s1_ticket_strip", "B03"))

    # 2. Alias overlap: split_lr left + primary
    sc_lr = _clean_ep6("ep006_ov_split_alias")
    sc_lr["stages"][3]["scene_graph"]["actors"][1]["slot"] = "primary"
    with pytest.raises(ValueError) as e2:
        compile_direction(sc_lr, _make_words_doc(sc_lr), SAFE_ZONES)
    assert all(k in str(e2.value) for k in ("S4", "s4_passport", "s4_plaque"))

    # 3. Alias overlap: solo_center hero + center
    sc_sc = _clean_ep6("ep006_ov_solo_alias")
    sc_sc["stages"][2]["scene_graph"]["actors"][0]["slot"] = "hero"
    sc_sc["stages"][2]["scene_graph"]["actors"][0].pop("exit_beat", None)
    sc_sc["stages"][2]["scene_graph"]["actors"][2]["slot"] = "center"
    with pytest.raises(ValueError) as e3:
        compile_direction(sc_sc, _make_words_doc(sc_sc), SAFE_ZONES)
    assert all(k in str(e3.value) for k in ("S3", "s3_tail", "s3_receipt"))

    # 4. full + body slot overlap (split_lr full + left, and cold_open full + cold_headline/hero)
    sc_full = _clean_ep6("ep006_ov_full")
    sc_full["stages"][3]["scene_graph"]["actors"][1]["slot"] = "full"
    with pytest.raises(ValueError) as e4:
        compile_direction(sc_full, _make_words_doc(sc_full), SAFE_ZONES)
    assert "S4" in str(e4.value) and "full" in str(e4.value)

    sc_co = _clean_ep6("ep006_ov_cold_open_full")
    sc_co["stages"][0]["scene_graph"]["actors"].append(
        {"id": "s1_full_block", "type": "stat_plate", "slot": "full", "value": "{rev_usd}", "enter_beat": "B02"}
    )
    with pytest.raises(ValueError) as e4b:
        compile_direction(sc_co, _make_words_doc(sc_co), SAFE_ZONES)
    assert "S1" in str(e4b.value) and "s1_full_block" in str(e4b.value)

    # 5. timeline_rail rail + node_0 overlap
    sc_rail = _clean_ep6("ep006_ov_rail")
    s2 = sc_rail["stages"][1]
    s2["scene_graph"]["layout"] = "timeline_rail"
    s2["scene_graph"]["actors"] = [
        {"id": "r_rail", "type": "stat_plate", "slot": "rail", "value": "{rev_usd}"},
        {"id": "r_n0", "type": "hanging_tag", "slot": "node_0", "title": "{flight_profit_usd}", "enter_beat": "B06"},
    ]
    for bt in s2["beats"]:
        bt["action"]["target"] = "r_rail"
        bt.pop("camera_cue", None)
    for idx in (2, 3):
        s2["beats"][idx]["verbs"] = [{"actor": "r_rail", "verb": "stamp_slam", "dur_f": 12}]
    with pytest.raises(ValueError) as e5:
        compile_direction(sc_rail, _make_words_doc(sc_rail), SAFE_ZONES)
    assert all(k in str(e5.value) for k in ("S2", "r_rail", "r_n0"))

    # 6. Two overlapping kinetic_intercuts fail
    sc_ic2 = _clean_ep6("ep006_ov_two_intercuts")
    sc_ic2["stages"][2]["scene_graph"]["actors"].append(
        {"id": "s3_cut_2", "type": "kinetic_intercut", "slot": "full", "enter_beat": "B10", "exit_beat": "B11", "headline": "Second\nCut."}
    )
    with pytest.raises(ValueError) as e6:
        compile_direction(sc_ic2, _make_words_doc(sc_ic2), SAFE_ZONES)
    assert all(k in str(e6.value) for k in ("S3", "s3_cut", "s3_cut_2"))


def test_allowed_non_colliding_patterns_pass() -> None:
    sc = _clean_ep6("ep006_allowed_patterns")
    sc["stages"][2]["scene_graph"]["actors"][0]["exit_beat"] = "B11"  # single kinetic_intercut over normal actor
    sc["stages"][2]["scene_graph"]["actors"].append(
        {"id": "s3_badge", "type": "hanging_tag", "slot": "badge_tr", "title": "{margin_mult}", "enter_beat": "B11"}
    )
    sc["stages"][3]["scene_graph"]["actors"].append(
        {"id": "s4_link", "type": "connector_arrow", "from": "s4_passport", "to": "s4_plaque", "enter_beat": "B14"}
    )
    assert compile_direction(sc, _make_words_doc(sc), SAFE_ZONES)["episode_id"] == "ep006_allowed_patterns"


def test_cli_exits_nonzero_and_does_not_write_direction_on_preflight_failure(tmp_path: Path) -> None:
    sc = _clean_ep6("ep006_cli_fail")
    sc["stages"][3]["scene_graph"]["actors"][0]["slot"] = "bad_slot_xyz"
    _prep_s2_static_pair(sc)
    script_path, words_path, out_path = tmp_path / "1_script.json", tmp_path / "2_words.json", tmp_path / "3_direction.json"
    script_path.write_text(json.dumps(sc, indent=2), encoding="utf-8")
    words_path.write_text(json.dumps(_make_words_doc(sc, overrides_ms={"B05": 2600.0, "B06": 2600.0}), indent=2), encoding="utf-8")

    proc = subprocess.run([sys.executable, "-m", "scripts.direct", str(script_path)], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode != 0
    combined = proc.stdout + proc.stderr
    assert all(k in combined for k in ("S4", "s4_passport", "bad_slot_xyz", "S2", "B05", "5.20s"))
    assert not out_path.exists(), "3_direction.json must NOT be written when preflight fails"
