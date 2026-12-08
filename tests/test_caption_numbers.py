#!/usr/bin/env python3
"""Offline Node verification for general smart caption numbers in web/kinetic_widgets.js."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIDGETS_JS = ROOT / "web/kinetic_widgets.js"


def _node_eval(js_body: str, payload: object | None = None) -> object:
    script = (
        "global.window = {};\n"
        f"require({json.dumps(str(WIDGETS_JS))});\n"
        "const KW = window.KineticWidgets;\n"
        f"const INPUT = {json.dumps(payload)};\n"
        f"{js_body}\n"
    )
    proc = subprocess.run(
        ["node", "-e", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def _format_sentence(sentence: str) -> list[dict[str, object]]:
    words = [
        {"display": tok, "start_ms": idx * 200, "end_ms": (idx + 1) * 200}
        for idx, tok in enumerate(sentence.split())
    ]
    return _node_eval("console.log(JSON.stringify(KW.formatDisplayWords(INPUT)));", words)


def _display_str(sentence: str) -> str:
    return " ".join(str(w["display"]) for w in _format_sentence(sentence))


def test_rule_1a_strict_dollar_vs_non_dollar() -> None:
    cases = [
        ("three hundred thousand dollars", "$300K"),
        ("three hundred thousand miles", "300K miles"),
        ("fifty-nine thousand dollars.", "$59K."),
        ("forty-five thousand", "45K"),
        ("zero-dollar shipping", "$0 shipping"),
        ("a fourteen-dollar mug", "a $14 mug"),
        ("one million people", "1M people"),
        ("one point two million dollars", "$1.2M"),
        ("three point five billion dollars", "$3.5B"),
        ("one point five thousand dollars", "$1.5K"),
    ]
    for spoken, expected in cases:
        assert _display_str(spoken) == expected, f"{spoken!r} -> {_display_str(spoken)!r} != {expected!r}"


def test_rule_2a_magazine_shorthand_units_and_years() -> None:
    cases = [
        ("one point zero seven million dollars", "$1.07M"),
        ("seven sixty-nine thousand dollars", "$769K"),
        ("two eighty-two thousand", "282K"),
        ("eighty-four months", "84 mos"),
        ("eighty-four month", "84-mo"),
        ("forty-eight month", "48-mo"),
        ("forty-eight-month", "48-mo"),
        ("six-hour window", "6-hour window"),
        ("thirty-year mortgage", "30-year mortgage"),
        ("ten-day trial", "10-day trial"),
        ("forty percent", "40%"),
        ("six point four two percent", "6.42%"),
        ("one-percent fee", "1% fee"),
        ("twenty-eight percent", "28%"),
        ("Since twenty-nineteen, drift", "Since 2019, drift"),
        ("In two-thousand, research proved", "In 2000, research proved"),
        ("In twenty-twenty-six, sales grew", "In 2026, sales grew"),
        ("In nineteen-ninety-eight, prices rose", "In 1998, prices rose"),
        ("one thousand four hundred twenty", "1,420"),
        ("one thousand four hundred twenty dollars", "$1,420"),
    ]
    for spoken, expected in cases:
        assert _display_str(spoken) == expected, f"{spoken!r} -> {_display_str(spoken)!r} != {expected!r}"


def test_unseen_future_episode_numbers() -> None:
    cases = [
        ("twenty-three billion dollars", "$23B"),
        ("four hundred twenty thousand dollars", "$420K"),
        ("ninety-six months", "96 mos"),
        ("twelve point five percent", "12.5%"),
        ("seven hundred fifty dollars", "$750"),
        ("two point five trillion dollars", "$2.5T"),
    ]
    for spoken, expected in cases:
        assert _display_str(spoken) == expected, f"{spoken!r} -> {_display_str(spoken)!r} != {expected!r}"


def test_prose_safety_and_false_positive_guards() -> None:
    cases = [
        ("one of the two ways", "one of the two ways"),
        ("At one point in time", "At one point in time"),
        ("zero to ten steps", "zero to ten steps"),
        ("one-sided ten-fold five-star deal", "one-sided ten-fold five-star deal"),
        ("one twenty-year bond", "one 20-year bond"),
        ("two thirty-dollar mugs", "two $30 mugs"),
        ("one hundred and zero", "100 and zero"),
    ]
    for spoken, expected in cases:
        assert _display_str(spoken) == expected, f"{spoken!r} -> {_display_str(spoken)!r} != {expected!r}"


def test_merged_timing_spans_and_quotes_punctuation() -> None:
    raw = [
        {"display": '"fifty-nine', "start_ms": 1200, "end_ms": 1480},
        {"display": "thousand", "start_ms": 1480, "end_ms": 1760},
        {"display": 'dollars."', "start_ms": 1760, "end_ms": 2110},
        {"display": "after", "start_ms": 2150, "end_ms": 2400},
        {"display": "eighty-four", "start_ms": 2400, "end_ms": 2700},
        {"display": "months", "start_ms": 2700, "end_ms": 0},
    ]
    out = _node_eval("console.log(JSON.stringify(KW.formatDisplayWords(INPUT)));", raw)
    assert out == [
        {"display": '"$59K."', "start_ms": 1200, "end_ms": 2110},
        {"display": "after", "start_ms": 2150, "end_ms": 2400},
        {"display": "84 mos", "start_ms": 2400, "end_ms": 2700},
    ]


def test_render_centered_captions_num_class_and_ctc_33ms_sync() -> None:
    bt = {
        "words": [
            {"display": "Pay", "start_ms": 0, "end_ms": 300},
            {"display": "fifty-nine", "start_ms": 300, "end_ms": 500},
            {"display": "thousand", "start_ms": 500, "end_ms": 700},
            {"display": "dollars.", "start_ms": 700, "end_ms": 950},
            {"display": "over", "start_ms": 950, "end_ms": 1100},
            {"display": "eighty-four", "start_ms": 1100, "end_ms": 1400},
            {"display": "months", "start_ms": 1400, "end_ms": 1650},
        ]
    }
    # At frame 8 (266.7ms) vs frame 9 (300ms): -33ms CTC anticipation flips "$59K." active at frame 8 (266.7 >= 267? check frame 9 and frame 8)
    # Use exact -33ms boundary: 300ms - 33ms = 267ms -> frame 8 = 266.67ms (not yet active), frame 9 = 300ms (active).
    # For 333ms start_ms, 333 - 33 = 300ms -> frame 9 (300ms) is active BEFORE 333ms!
    bt_sync = {
        "words": [
            {"display": "Pay", "start_ms": 0, "end_ms": 333},
            {"display": "fifty-nine", "start_ms": 333, "end_ms": 600},
            {"display": "thousand", "start_ms": 600, "end_ms": 900},
            {"display": "dollars.", "start_ms": 900, "end_ms": 1200},
            {"display": "six-hour", "start_ms": 1200, "end_ms": 1500},
            {"display": "forty", "start_ms": 1500, "end_ms": 1700},
            {"display": "percent", "start_ms": 1700, "end_ms": 1950},
        ]
    }
    res = _node_eval(
        """
        const hBefore = KW.renderCenteredCaptions(INPUT.btSync, 8, 30, false);
        const hAt33 = KW.renderCenteredCaptions(INPUT.btSync, 9, 30, false);
        const hChunk2 = KW.renderCenteredCaptions(INPUT.btSync, 46, 30, false);
        const hMos = KW.renderCenteredCaptions(INPUT.bt, 33, 30, false);
        const hMiles = KW.renderCenteredCaptions({
          words: [
            { display: "three", start_ms: 0, end_ms: 200 },
            { display: "hundred", start_ms: 200, end_ms: 400 },
            { display: "thousand", start_ms: 400, end_ms: 600 },
            { display: "miles", start_ms: 600, end_ms: 900 },
          ],
        }, 0, 30, false);
        console.log(JSON.stringify({ hBefore, hAt33, hChunk2, hMos, hMiles }));
        """,
        {"bt": bt, "btSync": bt_sync},
    )
    assert '<span class="cap-w active" ' in res["hBefore"] and ">Pay</span>" in res["hBefore"]
    assert '<span class="cap-w num" >$59K.</span>' in res["hBefore"]
    assert '<span class="cap-w active num" ' in res["hAt33"] and ">$59K.</span>" in res["hAt33"]
    assert '<span class="cap-w num" >6-hour</span>' in res["hChunk2"]
    assert '<span class="cap-w active num" ' in res["hChunk2"] and ">40%</span>" in res["hChunk2"]
    assert '<span class="cap-w active num" ' in res["hMos"] and ">84 mos</span>" in res["hMos"]
    assert '<span class="cap-w active num" ' in res["hMiles"] and ">300K</span>" in res["hMiles"]
    assert '<span class="cap-w" >miles</span>' in res["hMiles"]


def test_hardcoded_episode_maps_deleted_from_kinetic_widgets() -> None:
    src = WIDGETS_JS.read_text(encoding="utf-8")
    for legacy_name in ("SINGLE_MAP", "PHRASE_MAP", "PCT_MAP"):
        assert legacy_name not in src, f"Legacy lookup map {legacy_name} must be deleted from web/kinetic_widgets.js"
    assert "formatDisplayWords" in src


def test_casual_hundreds_and_frame0_track_matte_wipe_no_flash() -> None:
    assert _display_str("One eighty listed online.") == "180 listed online."
    assert _display_str("Two twenty-five at checkout.") == "225 at checkout."
    assert _display_str("two thirty-five dollars") == "$235"
    # Frame 0 with delayed word start (120ms) must still settle at --wipe:100.0% and emit data-w for ::after track-matte
    html = _node_eval(
        "console.log(JSON.stringify(KW.renderCenteredCaptions(INPUT, 0, 30, false)));",
        {"words": [{"display": "Hotel", "start_ms": 120, "end_ms": 420}, {"display": "rate.", "start_ms": 420, "end_ms": 700}]},
    )
    assert 'data-w="Hotel"' in html and "--wipe:100.0%;" in html and "translateY(0.0px)" in html
    css = (ROOT / "web/scene.html").read_text(encoding="utf-8")
    assert ".cap-w.active::after" in css and "clip-path: inset(0 calc(100% - var(--wipe, 100%)) 0 0)" in css

