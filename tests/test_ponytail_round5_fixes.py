#!/usr/bin/env python3
"""Focused regression tests for Ponytail repo audit round 5 fixes (#1-#12)."""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

import pytest

from scripts.ffmpeg_metrics import collect_stage_shift_beats
from scripts.render_worker import build_grade_filter
from scripts.validate import validate_script
from scripts.vo_assemble import tokenize_spoken_words

ROOT = Path(__file__).resolve().parent.parent
EP6_PATH = ROOT / "episodes/ep006_airline_miles_bank/1_script.json"


def _load_ep6() -> dict:
    return json.loads(EP6_PATH.read_text(encoding="utf-8"))


def _run_node(js_code: str) -> dict:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


def test_grade_filter_uses_exact_integer_frame_bounds(tmp_path: Path) -> None:
    day, noir = tmp_path / "d.cube", tmp_path / "n.cube"
    direction = {
        "fps": 30,
        "total_frames": 180,
        "stages": [
            {"stage_id": "S1", "world": "daylight", "start_frame": 0, "end_frame": 101},
            {"stage_id": "S2", "world": "slate", "start_frame": 101, "end_frame": 149},
            {"stage_id": "S3", "world": "daylight", "start_frame": 149, "end_frame": 180},
        ],
    }
    fc = build_grade_filter(direction, day, noir)
    assert "gte(n,101)*lt(n,149)" in fc and "gte(t," not in fc


def test_validator_catches_cover_props_missing_scene_graph_and_allows_deferred_ribbon(tmp_path: Path) -> None:
    hist = tmp_path / "empty.jsonl"
    sc = _load_ep6()
    sc["episode_id"] = "ep006_round5_val"

    bad_cov = copy.deepcopy(sc)
    bad_cov["cover"]["scene_graph"]["actors"][0]["prop_key"] = "missing_cover_prop"
    with pytest.raises(ValueError, match="cover.cov_pass: gouache_prop key 'missing_cover_prop'"):
        validate_script(bad_cov, history_path=hist)

    missing_sg = copy.deepcopy(sc)
    for st in missing_sg["stages"]:
        st.pop("scene_graph", None)
        st["payload"] = {"id": "p1"}
        for b in st["beats"]:
            b["action"] = {"op": "show", "target": "p1"}
            b.pop("verbs", None)
    with pytest.raises(ValueError, match="missing scene_graph object"):
        validate_script(missing_sg, history_path=hist)

    deferred_rib = copy.deepcopy(sc)
    deferred_rib["stages"][2]["scene_graph"]["actors"].append(
        {
            "id": "s3_mh",
            "type": "stat_plate",
            "slot": "header",
            "display_style": "editorial_masthead",
            "headline_serif": "LOYALTY BANK",
            "ribbon": "PARTNER PAYS BILLION YEARLY",
            "ribbon_enter_beat": "B10",
        }
    )
    assert validate_script(deferred_rib, history_path=hist)["status"] == "PASS"


def test_spoken_word_tokenizer_and_bars_shift_beats() -> None:
    assert tokenize_spoken_words("Airlines fly jets — they are banks… 10–20%...") == [
        "Airlines", "fly", "jets", "they", "are", "banks…", "10", "20%",
    ]
    assert "—" not in tokenize_spoken_words("jets — banks")
    assert "–" not in tokenize_spoken_words("10 – 20")

    shifts = collect_stage_shift_beats(
        [{"id": "c1", "type": "chart_plot", "kind": "bar", "slot": "bottom", "bars": [{"enter_beat": "B02"}]}],
        [{"beat_id": "B01"}, {"beat_id": "B02"}],
        strict_focal=True,
    )
    assert "B02" in shifts


def test_js_round5_glide_breakdown_scale_charts_primary_plaque_and_receipt_layout() -> None:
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

    function makeCtx() {
      const stack = [], texts = [], clips = [];
      return {
        texts, clips, font: '', fillStyle: '', strokeStyle: '', lineWidth: 1, globalAlpha: 1,
        textAlign: 'left', textBaseline: 'alphabetic', _lastRect: null,
        save() { stack.push(this.globalAlpha); },
        restore() { this.globalAlpha = stack.pop(); },
        translate() {}, scale() {}, rotate() {},
        getTransform() { return { a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }; },
        beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, arc() {}, arcTo() {}, ellipse() {}, quadraticCurveTo() {},
        rect(x, y, w, h) { this._lastRect = { x, y, w, h }; },
        clip() { if (this._lastRect) clips.push(this._lastRect); },
        fill() {}, stroke() {}, strokeRect() {}, setLineDash() {}, fillRect() {},
        measureText(s) {
          const m = String(this.font || '').match(/(\d+(?:\.\d+)?)px/);
          return { width: String(s).length * (m ? parseFloat(m[1]) : 20) * 0.6 };
        },
        fillText(s, x, y) { texts.push({ s: String(s), alpha: Number(this.globalAlpha.toFixed(3)), x, y }); },
      };
    }

    // #2 split_lr does not glide left over an already-present right actor, and picks earliest delayed right actor
    const stOccupied = {
      stage_id: 'S4', start_frame: 0, end_frame: 90,
      beats: [{ beat_id: 'B01', start_frame: 0 }, { beat_id: 'B02', start_frame: 45 }],
      scene_graph: {
        layout: 'split_lr',
        actors: [
          { id: 'l1', type: 'stat_plate', slot: 'left', value: '$1' },
          { id: 'r1', type: 'stat_plate', slot: 'right', value: '$2', exit_beat: 'B02' },
          { id: 'r2', type: 'stat_plate', slot: 'right', value: '$3', enter_beat: 'B02' },
        ],
      },
    };
    const glideOccupied = window.GrammarScene.computeSplitGlideProgress('split_lr', stOccupied.scene_graph.actors, stOccupied, 10);

    const stUnordered = {
      stage_id: 'S4', start_frame: 0, end_frame: 90,
      beats: [{ beat_id: 'B01', start_frame: 0 }, { beat_id: 'B02', start_frame: 30 }, { beat_id: 'B03', start_frame: 60 }],
      scene_graph: {
        layout: 'split_lr',
        actors: [
          { id: 'l1', type: 'stat_plate', slot: 'primary', value: '$1' },
          { id: 'r_late', type: 'stat_plate', slot: 'right', value: '$3', enter_beat: 'B03' },
          { id: 'r_early', type: 'stat_plate', slot: 'right', value: '$2', enter_beat: 'B02', exit_beat: 'B03' },
        ],
      },
    };
    const glideAtB02 = window.GrammarScene.computeSplitGlideProgress('split_lr', stUnordered.scene_graph.actors, stUnordered, 30);

    // #3 stat_plate breakdown does not flash at alpha=1 on stamp_slam frames 1..6
    const st0 = { stage_id: 'S1', start_frame: 0, beats: [{ beat_id: 'B01', start_frame: 0 }] };
    const spA = { id: 'sp', type: 'stat_plate', slot: 'primary', value: '$10K', breakdown: [{ label: 'A', value: '$5', accent: 'gain' }], verbs: { verb: 'stamp_slam', dur_f: 18 } };
    const cF3 = makeCtx(), mF3 = window.GrammarVerbs.defaultState();
    window.GrammarVerbs.evalVerbNode(mF3, spA.verbs, 3);
    window.GrammarActors.drawStatPlate(cF3, spA, { x: 72, y: 386, w: 808, h: 560, cx: 476, cy: 666 }, mF3, true, st0, 3);
    const breakAtF3 = cF3.texts.some((t) => t.s === '$5');
    const cF12 = makeCtx(), mF12 = window.GrammarVerbs.defaultState();
    window.GrammarVerbs.evalVerbNode(mF12, spA.verbs, 12);
    window.GrammarActors.drawStatPlate(cF12, spA, { x: 72, y: 386, w: 808, h: 560, cx: 476, cy: 666 }, mF12, true, st0, 12);
    const breakAtF12 = cF12.texts.some((t) => t.s === '$5');

    // #5 scale_rig stays strictly inside rect and IG safe zone [64, 888] even in split_lr.left and asymmetric_2_1.aside
    const scaleOverflows = [];
    for (const [lay, sl] of [['split_lr', 'left'], ['asymmetric_2_1', 'aside']]) {
      const r = window.GrammarLayouts.solveLayout(lay, [{ slot: sl }])[sl];
      for (const ic of [false, true]) {
        window.__CANVAS_HUD_BOXES__ = [];
        window.GrammarChartActors.drawScaleRig(
          makeCtx(),
          { id: 'sc', type: 'scale_rig', slot: sl, left_label: 'PLATFORM SHIPPING', left_value: '$19.50', right_label: 'DIRECT CHECKOUT', right_value: '$17.90', ...(ic ? { left_icon: 'cash_bundle', right_icon: 'coin_stack' } : {}) },
          r, { traceProg: 1 }, false, st0, 80
        );
        for (const b of window.__CANVAS_HUD_BOXES__) {
          if (b.left < r.x || b.right > r.x + r.w || b.left < 64 || b.right > 888) scaleOverflows.push({ lay, sl, ic, b });
        }
      }
    }

    // #6 waterfall opening step draws on exact cut frame; bar respects enter_beat
    const wfSt = { stage_id: 'S2', start_frame: 100, beats: [{ beat_id: 'B05', start_frame: 100 }, { beat_id: 'B06', start_frame: 140 }] };
    const cWf = makeCtx();
    window.GrammarChartActors.drawChartPlot(
      cWf, { id: 'wf', type: 'chart_plot', kind: 'waterfall', steps: [{ type: 'start', label: 'TICKET', value: 100, display: '$100', enter_beat: 'B05' }] },
      { x: 72, y: 790, w: 808, h: 400, cx: 476, cy: 990 }, { traceProg: 1 }, false, wfSt, 100
    );
    const wfCutHasVal = cWf.texts.some((t) => t.s === '$100');

    const barActor = { id: 'b', type: 'chart_plot', kind: 'bar', steps: [{ label: 'A', value: 100, display: '$100', enter_beat: 'B05' }, { label: 'B', value: 50, display: '$50', enter_beat: 'B06' }] };
    const cBarEarly = makeCtx(), cBarLate = makeCtx();
    window.GrammarChartActors.drawChartPlot(cBarEarly, barActor, { x: 72, y: 790, w: 808, h: 400, cx: 476, cy: 990 }, { traceProg: 1 }, false, wfSt, 110);
    window.GrammarChartActors.drawChartPlot(cBarLate, barActor, { x: 72, y: 790, w: 808, h: 400, cx: 476, cy: 990 }, { traceProg: 1 }, false, wfSt, 155);
    const barB2HiddenEarly = !cBarEarly.texts.some((t) => t.s === '$50');
    const barB2ShownLate = cBarLate.texts.some((t) => t.s === '$50');

    // #7 primary slot alias gets column clipped in split_lr
    const cPrim = makeCtx();
    const splitRect = window.GrammarLayouts.solveLayout('split_lr', [{ slot: 'primary' }]).primary;
    window.GrammarActors.renderActor(
      cPrim, { id: 'p', type: 'stat_plate', slot: 'primary', value: '$1' }, splitRect, {}, window.GrammarVerbs.defaultState(), 10, false,
      { stage_id: 'S1', start_frame: 0, scene_graph: { layout: 'split_lr', actors: [] }, beats: [{ beat_id: 'B01', start_frame: 0 }] }
    );
    const primClipped = cPrim.clips.some((c) => c.x === splitRect.x && c.w === splitRect.w);

    // #8 thesis_plaque eyebrow stays inside Lane 2 (top >= 378) even in 250px rect at font_size=90
    window.__CANVAS_HUD_BOXES__ = [];
    window.GrammarCinemaActors.drawThesisPlaque(
      makeCtx(), { id: 'q', type: 'pull_quote', display_style: 'thesis_plaque', eyebrow: 'EXHIBIT B', quote: 'A > B', font_size: 90 },
      { x: 72, y: 386, w: 808, h: 250, cx: 476, cy: 511 }, st0, 30, false
    );
    const plaqueEyebrowTop = window.__CANVAS_HUD_BOXES__[0].top;

    // #11 shared receiptCardLayout exported and matches
    const rLay = window.GrammarActors.receiptCardLayout({ rows: [{}, {}], mutated_banner: { tag: 'X' } }, { x: 72, y: 386, w: 808, h: 400, cx: 476, cy: 586 });

    console.log(JSON.stringify({
      glideOccupied, glideAtB02, breakAtF3, breakAtF12, scaleOverflows,
      wfCutHasVal, barB2HiddenEarly, barB2ShownLate, primClipped, plaqueEyebrowTop, rLayH: rLay.cardH,
    }));
    """
    res = _run_node(js)
    assert res["glideOccupied"] == 1 and res["glideAtB02"] == 1
    assert res["breakAtF3"] is False and res["breakAtF12"] is True
    assert res["scaleOverflows"] == []
    assert res["wfCutHasVal"] is True
    assert res["barB2HiddenEarly"] is True and res["barB2ShownLate"] is True
    assert res["primClipped"] is True
    assert res["plaqueEyebrowTop"] >= 378
    assert res["rLayH"] == 334
