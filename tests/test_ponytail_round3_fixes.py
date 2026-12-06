#!/usr/bin/env python3
"""Focused regression tests for Ponytail repo audit round 3 fixes (#1-#16)."""
from __future__ import annotations

import copy
import json
import re
import subprocess
from pathlib import Path

import pytest

from scripts.direct import compile_direction
from scripts.qa_engine import _extract_cover_ocr_tokens, _match_cover_tokens, _run_gate2_hud
from scripts.validate import validate_script
from scripts.vo_assemble import apply_pronounce

ROOT = Path(__file__).resolve().parent.parent
EP6_PATH = ROOT / "episodes/ep006_airline_miles_bank/1_script.json"
SAFE_ZONES = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))


def _load_ep6() -> dict:
    return json.loads(EP6_PATH.read_text(encoding="utf-8"))


def _run_node(js_code: str) -> dict:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


def test_workflow_cache_save_no_always_and_nonblocking_ffmpeg_write() -> None:
    wf = (ROOT / ".github/workflows/render_episode.yml").read_text(encoding="utf-8")
    save_line = next(ln for ln in wf.splitlines() if "steps.props_cache.outputs.cache-hit != 'true'" in ln)
    assert "always()" not in save_line

    rw = (ROOT / "scripts/render_worker.py").read_text(encoding="utf-8")
    assert "await asyncio.to_thread(ff_proc.stdin.write, png_bytes)" in rw


def test_apply_pronounce_handles_financial_symbols_and_no_chaining() -> None:
    overrides = {"401(k)": "four oh one k", "$400k": "four hundred thousand dollars", "7%": "seven percent"}
    assert apply_pronounce("Your 401(k) fees cost $400k at 7%.", overrides) == (
        "Your four oh one k fees cost four hundred thousand dollars at seven percent."
    )
    assert apply_pronounce("Check APR in APRIL.", {"APR": "A P R", "A": "ay"}) == "Check A P R in APRIL."


def test_validator_rejects_dup_actor_ids_bad_props_and_interpolated_cold_open(tmp_path: Path) -> None:
    hist = tmp_path / "empty.jsonl"
    sc = _load_ep6()
    sc["episode_id"] = "ep006_round3_val"

    dup_actor = copy.deepcopy(sc)
    dup_actor["stages"][0]["scene_graph"]["actors"][2]["id"] = dup_actor["stages"][0]["scene_graph"]["actors"][1]["id"]
    with pytest.raises(ValueError, match="duplicate actor id"):
        validate_script(dup_actor, history_path=hist)

    empty_sub = copy.deepcopy(sc)
    empty_sub["props"][0]["subject"] = "   "
    with pytest.raises(ValueError, match="non-empty 'key' and 'subject'"):
        validate_script(empty_sub, history_path=hist)

    dup_prop = copy.deepcopy(sc)
    dup_prop["props"].append({"key": dup_prop["props"][0]["key"], "subject": "flat matte cream stub"})
    with pytest.raises(ValueError, match="duplicate prop key"):
        validate_script(dup_prop, history_path=hist)

    long_cold = copy.deepcopy(sc)
    long_cold["computed_values"]["long_hl"] = "ONE TWO THREE FOUR FIVE"
    long_cold["stages"][0]["scene_graph"]["actors"][0]["headline_serif"] = "{long_hl}"
    with pytest.raises(ValueError, match="cold_open headline exceeds 4-word limit"):
        validate_script(long_cold, history_path=hist)


def test_cover_ocr_single_digit_stats_and_gate2_rejects_empty_hud_audit(tmp_path: Path) -> None:
    hl_toks, stat_toks = _extract_cover_ocr_tokens({}, {"cover": {"headline": "Banks With Wings", "hero_stat": "5% MARGIN"}})
    assert "5" in stat_toks
    assert _match_cover_tokens("banks with wings 5% margin", hl_toks, stat_toks)
    assert not _match_cover_tokens("banks with wings margin", hl_toks, stat_toks)

    g2_empty = _run_gate2_hud(tmp_path / "unused.mp4", tmp_path, SAFE_ZONES, {})
    assert g2_empty["pass"] is False and g2_empty["frames_checked"] == 0
    g2_ok = _run_gate2_hud(tmp_path / "unused.mp4", tmp_path, SAFE_ZONES, {"frames_checked": 4, "max_overflow_px": 0})
    assert g2_ok["pass"] is True


def test_direct_omits_dead_fields_and_tokens_css_has_no_unused_vars() -> None:
    sc = _load_ep6()
    words, t = [], 60.0
    for st in sc["stages"]:
        for bt in st["beats"]:
            words.append({"beat_id": bt["beat_id"], "start_ms": t, "onset_ms": t, "end_ms": t + 1400.0})
            t += 1600.0
    direction = compile_direction(sc, {"duration_ms": t + 400.0, "words": words}, SAFE_ZONES)
    assert "foley_cues" not in direction
    assert "transition_in" not in direction["stages"][0]
    assert "frame0_staged_pct" not in direction["stages"][0]
    assert "camera" not in direction["stages"][0]["beats"][0]
    assert "anticipation_frames" not in direction["stages"][0]["beats"][0]

    css = (ROOT / "web/tokens.css").read_text(encoding="utf-8")
    all_refs = "\n".join(p.read_text(encoding="utf-8") for p in list((ROOT / "web").glob("*")) + list((ROOT / "tests").glob("*.py")))
    unused = [m.group(1) for m in re.finditer(r"(--[a-z0-9-]+):", css) if len(re.findall(re.escape(m.group(1)), all_refs)) <= 1]
    assert unused == []


def test_js_layout_camera_opacity_bars_banner_and_caption_ratio_fixes() -> None:
    js = r"""
    global.window = global;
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
    require('./web/camera.js');
    require('./web/kinetic_widgets.js');

    // #2 cold_open + header aligns with cold_headline and does not overlap footer
    const cold = window.GrammarLayouts.solveLayout('cold_open', [
      { id: 'h', slot: 'header' }, { id: 'p', slot: 'hero' }, { id: 'f', slot: 'footer' },
    ]);

    function makeCtx() {
      let mat = { a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 };
      const stack = [], alphas = [], rects = [];
      return {
        alphas, rects, font: '', fillStyle: '', strokeStyle: '', lineWidth: 1, globalAlpha: 1,
        textAlign: 'left', textBaseline: 'alphabetic',
        save() { stack.push({ m: { ...mat }, a: this.globalAlpha }); },
        restore() { const s = stack.pop(); mat = s.m; this.globalAlpha = s.a; },
        translate(x, y) { mat.e += mat.a * x + mat.c * y; mat.f += mat.b * x + mat.d * y; },
        scale(sx, sy) { mat.a *= sx; mat.b *= sx; mat.c *= sy; mat.d *= sy; },
        rotate() {},
        getTransform() { return { ...mat }; },
        beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, arc() {}, arcTo() {}, ellipse() {}, quadraticCurveTo() {},
        rect() {}, clip() {}, fill() {}, stroke() {}, strokeRect() {}, setLineDash() {}, fillRect() {},
        createRadialGradient() { return { addColorStop() {} }; },
        createLinearGradient() { return { addColorStop() {} }; },
        measureText(s) { return { width: String(s).length * 20 }; },
        fillText(s, x, y) { alphas.push({ s: String(s), alpha: Number(this.globalAlpha.toFixed(3)), y }); },
      };
    }

    // #3 kinetic_intercut ignores prior zoom_in camera_cue and stays inside x in [64, 888]
    const stIc = {
      stage_id: 'S3', world: 'slate', start_frame: 0, end_frame: 90,
      scene_graph: {
        layout: 'split_lr',
        actors: [
          { id: 'a1', type: 'stat_plate', slot: 'left', value: '$10', exit_beat: 'B02' },
          { id: 'ic', type: 'kinetic_intercut', slot: 'full', enter_beat: 'B02', kicker: 'K', headline: 'WIDE HEADLINE TEXT HERE', stamp: 'STAMP' },
        ],
      },
      beats: [
        { beat_id: 'B01', start_frame: 0, end_frame: 30, camera_cue: { op: 'zoom_in', target: 'a1', scale: 1.18, dur_f: 10 } },
        { beat_id: 'B02', start_frame: 30, end_frame: 90 },
      ],
    };
    window.__CANVAS_HUD_BOXES__ = [];
    window.GrammarScene.renderStage(makeCtx(), stIc, 50, { stages: [stIc], fps: 30 });
    const icMinX = Math.min(...window.__CANVAS_HUD_BOXES__.map((b) => b.left));
    const icMaxX = Math.max(...window.__CANVAS_HUD_BOXES__.map((b) => b.right));

    // #6 negative bar value scales by abs instead of collapsing to 4px
    const cBar = makeCtx(), barHeights = [];
    const origRR = window.AEProps.roundRect;
    window.AEProps.roundRect = (ctx, x, y, w, h, r) => { barHeights.push(Math.round(h)); origRR(ctx, x, y, w, h, r); };
    const st0 = { stage_id: 'S1', start_frame: 0, beats: [{ beat_id: 'B01', start_frame: 0 }] };
    window.GrammarChartActors.drawChartPlot(
      cBar, { id: 'b1', type: 'chart_plot', kind: 'bar', bars: [{ label: 'A', value: 100 }, { label: 'B', value: -95 }] },
      { x: 72, y: 386, w: 808, h: 400, cx: 476, cy: 586 }, window.GrammarVerbs.defaultState(), false, st0, 30
    );
    window.AEProps.roundRect = origRR;

    // #7 dimmed stat_plate stamp & kinetic_intercut multiply parent alpha
    const dimM = Object.assign(window.GrammarVerbs.defaultState(), { alpha: 0.24 });
    const cSp = makeCtx();
    window.GrammarActors.renderActor(cSp, { id: 's1', type: 'stat_plate', value: '$100', stamp: 'STAMP', accent: 'loss' }, { x: 72, y: 386, w: 808, h: 390, cx: 476, cy: 581 }, {}, dimM, 15, false, st0);
    const cKi = makeCtx();
    window.GrammarActors.renderActor(cKi, { id: 'k1', type: 'kinetic_intercut', kicker: 'K', headline: 'H', stamp: 'S' }, { x: 72, y: 386, w: 808, h: 812, cx: 476, cy: 792 }, {}, dimM, 20, true, st0);

    // #8 receipt_card mutated_banner stays strictly inside Lane 2 (y >= 378) in stack_tb.top
    window.__CANVAS_HUD_BOXES__ = [];
    const stack = window.GrammarLayouts.solveLayout('stack_tb', [{ id: 'r', slot: 'top' }, { id: 'b', slot: 'bottom' }]);
    window.GrammarActors.renderActor(makeCtx(), {
      id: 'rc', type: 'receipt_card', slot: 'top', mutate_beat: 'B01',
      mutated_banner: { old: 'BEFORE', next: 'AFTER' },
      rows: [{ label: 'A', value: '$1' }, { label: 'B', value: '$2' }, { label: 'C', value: '$3' }],
    }, stack.top, {}, window.GrammarVerbs.defaultState(), 30, false, st0);
    const rcMinTop = Math.min(...window.__CANVAS_HUD_BOXES__.map((b) => b.top));

    // #9 hyphenated ratios stay readable instead of 5,050 / 8,020
    const fmt = (s) => window.KineticWidgets.formatDisplayWords(s.split(' ').map((d, i) => ({ display: d, start_ms: i * 100, end_ms: (i + 1) * 100 }))).map((w) => w.display).join(' ');

    console.log(JSON.stringify({
      cold, icMinX, icMaxX, barHeights,
      spStampAlpha: cSp.alphas.find((x) => x.s === 'STAMP').alpha,
      kiMaxAlpha: Math.max(...cKi.alphas.map((x) => x.alpha)),
      rcMinTop,
      ratio50: fmt('fifty-fifty chance'),
      ratio80: fmt('eighty-twenty rule'),
      yr2026: fmt('In twenty-twenty-six'),
    }));
    """
    res = _run_node(js)
    assert res["cold"]["header"]["y"] == 386
    assert res["cold"]["hero"]["y"] + res["cold"]["hero"]["h"] <= res["cold"]["footer"]["y"]
    assert res["icMinX"] >= 64 and res["icMaxX"] <= 888
    assert res["barHeights"][2] > 200  # -95 bar matches ~95% of +100 bar height (not 4px)
    assert res["spStampAlpha"] <= 0.25 and res["kiMaxAlpha"] <= 0.25
    assert res["rcMinTop"] >= 378
    assert res["ratio50"] == "fifty-fifty chance"
    assert res["ratio80"] == "eighty-twenty rule"
    assert res["yr2026"] == "In 2026"


def test_round4_pan_world_sync_beat_verbs_list_last_split_word_and_short_loop(tmp_path: Path) -> None:
    import numpy as np
    from scripts.vo_assemble import split_loop_utterance

    hist = tmp_path / "empty.jsonl"
    sc = _load_ep6()
    sc["episode_id"] = "ep006_round4_val"

    bad_verbs = copy.deepcopy(sc)
    bad_verbs["stages"][0]["beats"][1]["verbs"] = {"actor": "s1_pass", "verb": "xray_laser_scan", "dur_f": 20}
    with pytest.raises(ValueError, match="beat verbs must be a list"):
        validate_script(bad_verbs, history_path=hist)

    last_word = copy.deepcopy(sc)
    last_word["loop_bridge"]["split_after_word"] = "wings"
    with pytest.raises(ValueError, match="not found as whole word before end of full_sentence"):
        validate_script(last_word, history_path=hist)

    short = np.linspace(-0.2, 0.2, 4800, dtype=np.float32)  # 0.1s (< 0.3s)
    closing, opening, _ = split_loop_utterance(short, "one two three", "two", sr=48000, split_ms_override=50.0)
    assert len(closing) > 0 and len(opening) > 0 and len(closing) + len(opening) == len(short)

    pan_res = _run_node(r"""
    global.window = global;
    require('./web/ae_core.js'); require('./web/theme.js'); require('./web/ae_props_desk.js');
    require('./web/ae_props_mech.js'); require('./web/layouts.js'); require('./web/verbs.js');
    require('./web/actors_cinema.js'); require('./web/actors_charts.js'); require('./web/actors_physical.js');
    require('./web/actors.js'); require('./web/camera.js');
    let bg = null;
    window.AECore.drawDraftingPaper = () => { bg = 'daylight'; };
    window.AECore.drawSlateStudio = () => { bg = 'slate'; };
    const ctx = {
      font: '', fillStyle: '', strokeStyle: '', lineWidth: 1, globalAlpha: 1, textAlign: 'left', textBaseline: 'alphabetic',
      save() {}, restore() {}, translate() {}, scale() {}, rotate() {},
      beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, arc() {}, arcTo() {}, ellipse() {}, quadraticCurveTo() {},
      rect() {}, clip() {}, fill() {}, stroke() {}, strokeRect() {}, setLineDash() {}, fillRect() {},
      measureText(s) { return { width: String(s).length * 10 }; }, fillText() {},
    };
    const s1 = { stage_id: 'S1', world: 'daylight', start_frame: 0, end_frame: 60, scene_graph: { layout: 'solo_center', actors: [{ id: 'a1', type: 'stat_plate', slot: 'primary', value: '$1' }] }, beats: [{ beat_id: 'B01', start_frame: 0, end_frame: 60 }] };
    const s2 = { stage_id: 'S2', world: 'slate', camera_transition: 'pan', start_frame: 60, end_frame: 120, scene_graph: { layout: 'solo_center', actors: [{ id: 'a2', type: 'stat_plate', slot: 'primary', value: '$2' }] }, beats: [{ beat_id: 'B02', start_frame: 60, end_frame: 120 }] };
    const early = window.GrammarScene.renderStage(ctx, s2, 62, { stages: [s1, s2], fps: 30 });
    const bgEarly = bg;
    const late = window.GrammarScene.renderStage(ctx, s2, 72, { stages: [s1, s2], fps: 30 });
    const bgLate = bg;
    console.log(JSON.stringify({ bgEarly, ovEarly: early.worldOverride, bgLate, ovLate: late.worldOverride }));
    """)
    assert pan_res == {"bgEarly": "daylight", "ovEarly": "daylight", "bgLate": "slate", "ovLate": "slate"}
