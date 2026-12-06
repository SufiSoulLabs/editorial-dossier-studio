#!/usr/bin/env python3
"""Focused regression tests for Ponytail repo audit round 7 fixes (#1-#12)."""
from __future__ import annotations

import asyncio
import copy
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

import scripts.choreography as chor
import scripts.ffmpeg_metrics as fm
import scripts.render_worker as rw
from scripts.validate import validate_script
from scripts.vo_assemble import build_word_entries

ROOT = Path(__file__).resolve().parent.parent
EP6_PATH = ROOT / "episodes/ep006_airline_miles_bank/1_script.json"


def _load_ep6() -> dict:
    return json.loads(EP6_PATH.read_text(encoding="utf-8"))


def _run_node(js_code: str) -> dict:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


def test_workflow_budget_save_requires_restore_success_and_module_split() -> None:
    """#1 & #9: budget.json cache save gated on budget_restore success; choreography split out of ffmpeg_metrics."""
    wf = (ROOT / ".github/workflows/render_episode.yml").read_text(encoding="utf-8")
    assert "id: budget_restore" in wf
    assert "if: always() && steps.budget_restore.outcome == 'success'" in wf

    for fn in ("check_matte_prop_subject", "hold_policy_for_script", "collect_stage_shift_beats", "validate_static_choreography"):
        assert hasattr(chor, fn) and not hasattr(fm, fn)


def test_validate_loop_bridge_text_parity_and_camera_cue_scale_guard(tmp_path: Path) -> None:
    """#6 & #11: Stage 0 catches drifted loop_bridge text and non-numeric/out-of-range camera_cue.scale."""
    hist = tmp_path / "empty.jsonl"
    sc = _load_ep6()
    sc["episode_id"] = "ep006_round7_val"
    assert validate_script(sc, history_path=hist)["status"] == "PASS"

    drift = copy.deepcopy(sc)
    drift["stages"][0]["beats"][0]["text"] = "They are really secret banks with wings."
    with pytest.raises(ValueError, match="loop_bridge.full_sentence does not match closing_lead \\+ opening_tail"):
        validate_script(drift, history_path=hist)

    for bad_scale in (None, "wide", True, 0.8, 1.25):
        bad_cue = copy.deepcopy(sc)
        bad_cue["stages"][1]["beats"][1]["camera_cue"]["scale"] = bad_scale
        with pytest.raises(ValueError, match="camera_cue scale"):
            validate_script(bad_cue, history_path=hist)


def test_build_word_entries_multiword_and_dotted_pronounce_keys() -> None:
    """#5: Multi-word ('S&P 500') and dotted ('U.S.') pronounce overrides align to spoken TTS words."""
    pron = {"S&P 500": "S and P five hundred", "U.S.": "United States"}
    entries = build_word_entries("The S&P 500 rose in the U.S.", "B01", pron, ["500"])
    assert [e["text"] for e in entries] == ["The", "S&P", "500", "rose", "in", "the", "U.S"]
    sp_spoken = " ".join(e.get("align_text", e["text"]) for e in entries[1:3])
    assert sp_spoken == "S and P five hundred"
    assert entries[2]["emphasis"] is True
    assert entries[-1]["align_text"] == "United States"


def test_render_worker_legacy_slate_lut_and_fail_fast_js_errors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """#7 & #8: build_grade_filter grades legacy slate-override beats with noir LUT; JS errors abort before frame loop."""
    day, noir = tmp_path / "d.cube", tmp_path / "n.cube"
    direction = {
        "fps": 30,
        "total_frames": 240,
        "stages": [
            {"stage_id": "S1", "world": "daylight", "start_frame": 0, "end_frame": 100, "beats": [
                {"beat_id": "B01", "start_frame": 0, "action": {"op": "open"}},
                {"beat_id": "B04", "start_frame": 70, "action": {"op": "dim_except_delta"}},
            ]},
            {"stage_id": "S2", "world": "paper", "start_frame": 100, "end_frame": 240, "beats": [
                {"beat_id": "B05", "start_frame": 100, "action": {"op": "draw_series"}},
                {"beat_id": "B09", "start_frame": 190, "action": {"op": "collapse_to_rules"}},
            ]},
        ],
    }
    fc = rw.build_grade_filter(direction, day, noir)
    assert "gte(n,70)*lt(n,100)" in fc and "gte(n,190)*lt(n,240)" in fc

    rendered_frames: list[int] = []

    class _FakePage:
        def __init__(self) -> None:
            self._handlers: dict[str, list] = {}

        def on(self, evt: str, fn) -> None:
            self._handlers.setdefault(evt, []).append(fn)

        async def goto(self, *_a, **_kw) -> None:
            for h in self._handlers.get("pageerror", []):
                h("ReferenceError: boom on boot")

        async def evaluate(self, script: str, arg=None):
            if "renderFrame" in script:
                rendered_frames.append(arg)
            return []

        async def screenshot(self, **_kw) -> bytes:
            return b"J"

        async def close(self) -> None:
            pass

    class _FakeBrowser:
        async def new_context(self, **_kw):
            return types.SimpleNamespace(new_page=self._new_page)

        async def _new_page(self):
            return _FakePage()

        async def close(self) -> None:
            pass

    class _FakePW:
        async def __aenter__(self):
            return types.SimpleNamespace(chromium=types.SimpleNamespace(launch=self._launch))

        async def __aexit__(self, *_a):
            return False

        async def _launch(self, **_kw):
            return _FakeBrowser()

    pw_mod, pw_async = types.ModuleType("playwright"), types.ModuleType("playwright.async_api")
    pw_async.async_playwright = lambda: _FakePW()
    monkeypatch.setitem(sys.modules, "playwright", pw_mod)
    monkeypatch.setitem(sys.modules, "playwright.async_api", pw_async)
    real_popen = subprocess.Popen
    monkeypatch.setattr(
        rw.subprocess, "Popen",
        lambda _cmd, stdin=None, stderr=None, **_kw: real_popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=stdin, stderr=stderr),
    )

    with pytest.raises(RuntimeError, match="boom on boot"):
        asyncio.run(rw.render_all_assets_async({"fps": 30, "total_frames": 30, "stages": []}, {}, b"RIFF", tmp_path, num_tabs=1))
    assert rendered_frames == []


def test_js_round7_verbs_stat_plate_strip_waterfall_and_caption_onset() -> None:
    """#2, #3, #4, #10, #12: Zero beat blank flashes, stat_plate & strip_sequence fit, neg waterfall, onset_ms captions."""
    js = r"""
    global.window = global;
    const fs = require('fs');
    require('./web/ae_core.js');
    require('./web/theme.js');
    require('./web/ae_props_desk.js');
    require('./web/ae_props_mech.js');
    require('./web/layouts.js');
    require('./web/verbs.js');
    require('./web/actors_cinema.js');
    require('./web/actors_charts.js');
    require('./web/actors_physical.js');
    require('./web/actors.js');
    require('./web/kinetic_widgets.js');

    function mkCtx() {
      let tx = 0, ty = 0; const st = [], lines = [];
      return {
        lines, font: '', fillStyle: '', strokeStyle: '', lineWidth: 1, globalAlpha: 1, textAlign: 'left', textBaseline: 'alphabetic',
        save() { st.push([tx, ty]); }, restore() { [tx, ty] = st.pop(); },
        translate(x, y) { tx += x; ty += y; }, scale() {}, rotate() {},
        getTransform() { return { a: 1, b: 0, c: 0, d: 1, e: tx, f: ty }; },
        beginPath() {}, closePath() {}, moveTo(x, y) { this._mx = x; this._my = y; },
        lineTo(x, y) { lines.push([this._mx, this._my, x, y]); this._mx = x; this._my = y; },
        arc() {}, arcTo() {}, ellipse() {}, quadraticCurveTo() {},
        rect() {}, clip() {}, fill() {}, stroke() {}, fillRect() {}, strokeRect() {}, setLineDash() {},
        measureText(s) { const m = String(this.font).match(/(\d+(?:\.\d+)?)px/); return { width: String(s).length * (m ? parseFloat(m[1]) : 20) * 0.55 }; },
        fillText() {},
      };
    }

    // #2 ep006 S3 B11 and B12 have zero blank frames; B12 stamp_slam preserves alpha=1
    const ep6 = JSON.parse(fs.readFileSync('episodes/ep006_airline_miles_bank/1_script.json', 'utf8'));
    const s3 = ep6.stages[2];
    s3.start_frame = 500;
    [500, 570, 650, 700].forEach((f, i) => { s3.beats[i].start_frame = f; });
    const b11ReceiptAlpha = window.GrammarVerbs.evalActorVerbs(s3.scene_graph.actors[2], s3, 650).alpha;
    const b12ReceiptAlpha = window.GrammarVerbs.evalActorVerbs(s3.scene_graph.actors[2], s3, 700).alpha;

    // #3 stat_plate in stack_tb+footer (h=320) keeps sublabel above stamp with zero overlap
    const rTop = window.GrammarLayouts.solveLayout('stack_tb', [{ slot: 'top' }, { slot: 'bottom' }, { slot: 'footer' }]).top;
    window.__CANVAS_HUD_BOXES__ = [];
    window.GrammarActors.drawStatPlate(mkCtx(), { id: 's', type: 'stat_plate', slot: 'top', eyebrow: 'FEES', value: '$10K', sublabel: 'LOST', stamp: 'VERIFIED' }, rTop, { stampProg: 1 }, false, { beats: [] }, 20);
    const spBoxes = window.__CANVAS_HUD_BOXES__;
    const spGap = spBoxes[3].top - spBoxes[2].bottom;
    const spInside = spBoxes.every((b) => b.top >= rTop.y && b.bottom <= rTop.y + rTop.h);

    // #4 strip_sequence in stack_tb+header bottom (h=312) and timeline_rail (h=260) stays strictly inside rect
    const rBot = window.GrammarLayouts.solveLayout('stack_tb', [{ slot: 'header' }, { slot: 'top' }, { slot: 'bottom' }]).bottom;
    window.__CANVAS_HUD_BOXES__ = [];
    window.GrammarPhysicalActors.drawStripSequence(mkCtx(), { id: 'st', cards: [{ top_tag: 'A', value: '$95', sublabel: 'COST', footer: 'LEFT' }] }, rBot, { traceProg: 1 }, false, { beats: [] }, 20);
    const botInside = window.__CANVAS_HUD_BOXES__.every((b) => b.top >= rBot.y && b.bottom <= rBot.y + rBot.h && b.bottom <= 1206);

    const rRail = window.GrammarLayouts.solveLayout('timeline_rail', [{ slot: 'rail' }]).rail;
    window.__CANVAS_HUD_BOXES__ = [];
    window.GrammarPhysicalActors.drawStripSequence(mkCtx(), { id: 'st2', title: 'TIMELINE', cards: [{ top_tag: 'A', value: '$5', sublabel: 'NET', stamp: 'OK', footer: 'YR1' }] }, rRail, { traceProg: 1 }, false, { beats: [] }, 20);
    const railInside = window.__CANVAS_HUD_BOXES__.every((b) => b.top >= rRail.y && b.bottom <= rRail.y + rRail.h);

    // #10 negative start waterfall connects from bottom (-50), not top (0)
    const cWf = mkCtx();
    const rWf = { x: 72, y: 386, w: 808, h: 400, cx: 476, cy: 586 };
    window.GrammarChartActors.drawChartPlot(cWf, {
      id: 'wf', kind: 'waterfall',
      steps: [{ type: 'start', label: 'A', value: -50, display: '-$50' }, { type: 'delta', label: 'B', value: 20, display: '+$20' }],
    }, rWf, { traceProg: 1 }, false, { beats: [] }, 30);
    // Connector is after 4 grid lines; y of -50 sits at bottom of plot (y0 + plotH = 724)
    const connY = cWf.lines[4][1];

    // #12 renderCenteredCaptions prefers onset_ms over start_ms (including merged spoken numbers)
    const bt = { words: [{ display: 'five', start_ms: 400, onset_ms: 200, end_ms: 450 }, { display: 'dollars', start_ms: 460, onset_ms: 460, end_ms: 600 }] };
    const htmlAt210 = window.KineticWidgets.renderCenteredCaptions(bt, 7, 30, false); // 233ms > 200-33, < 400-33

    console.log(JSON.stringify({ b11ReceiptAlpha, b12ReceiptAlpha, spGap, spInside, botInside, railInside, connY, htmlAt210 }));
    """
    res = _run_node(js)
    assert res["b11ReceiptAlpha"] == 1 and res["b12ReceiptAlpha"] == 1
    assert res["spGap"] >= 4 and res["spInside"] is True
    assert res["botInside"] is True and res["railInside"] is True
    assert res["connY"] > 700
    assert 'class="cap-w active num"' in res["htmlAt210"] and "$5" in res["htmlAt210"]
