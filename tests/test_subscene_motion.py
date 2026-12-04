#!/usr/bin/env python3
"""Offline verification tests for v5.4 Batch 2 (Sub-Scene Motion, Scale Clamp, Anti-Spoiler & Static-Hold QA)."""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

import pytest

from scripts.ffmpeg_metrics import audit_max_static_hold
from scripts.validate import validate_script

ROOT = Path(__file__).resolve().parent.parent
EP5_PATH = ROOT / "episodes/ep005_mortgage_bank_eats_first/1_script.json"


def test_anti_spoiler_catches_ep005_leaks_and_passes_when_deferred(tmp_path: Path) -> None:
    ep5 = json.loads(EP5_PATH.read_text(encoding="utf-8"))
    hist = tmp_path / "empty_history.jsonl"
    hist.write_text("", encoding="utf-8")

    # Promoting ep005's spoiler-heavy draft to ep006 must fail BOTH Frame-0 spoiler & repeated pre_silence twist
    ep6_bad = copy.deepcopy(ep5)
    ep6_bad["episode_id"] = "ep006_spoiler_check"
    ep6_bad["pacing_version"] = "v5.4"
    with pytest.raises(ValueError) as exc_info:
        validate_script(ep6_bad, history_path=hist)
    msg = str(exc_info.value)
    assert "Frame-0 spoiler leaks numeric punchline '88%'" in msg
    assert "Frame-0 spoiler leaks numeric punchline '9%'" in msg
    assert "pre_silence_ms twist beat repeats text already spoiled on screen" in msg

    # Deferring spoilers via ribbon_enter_beat / enter_beat + novel twist line + 4 matte props passes cleanly
    ep6_ok = copy.deepcopy(ep6_bad)
    ep6_ok["props"] = [
        {"key": "paper_house", "subject": "flat cream paper American gabled house with terracotta roof and ink windows", "seed": 601},
        {"key": "brass_pendulum", "subject": "flat matte ochre and dark slate architectural pendulum with charcoal ink lines", "seed": 602},
        {"key": "folded_deed", "subject": "flat matte ivory paper property deed folded in thirds with crimson seal", "seed": 603},
        {"key": "mail_envelope", "subject": "flat matte cream paper monthly statement envelope with charcoal ink flap", "seed": 604},
    ]
    ep6_ok["cover"]["scene_graph"]["actors"][0]["prop_key"] = "paper_house"
    ep6_ok["stages"][0]["scene_graph"]["actors"][0]["prop_key"] = "paper_house"
    ep6_ok["stages"][2]["scene_graph"]["actors"][0]["prop_key"] = "brass_pendulum"
    ep6_ok["stages"][0]["scene_graph"]["actors"][1]["ribbon_enter_beat"] = "B04"
    ep6_ok["stages"][0]["beats"][2]["verbs"] = [{"actor": "s1_house", "verb": "xray_laser_scan", "dur_f": 18}]
    ep6_ok["stages"][1]["scene_graph"]["actors"][1]["enter_beat"] = "B06"
    ep6_ok["stages"][1]["beats"][2]["verbs"] = [{"actor": "s2_chart", "verb": "draw_trace", "dur_f": 18}]
    ep6_ok["stages"][2]["scene_graph"]["actors"][1]["quote"] = "The hidden clock inside every payment."
    ep6_ok["stages"][2]["beats"][1]["verbs"] = [{"actor": "s3_hourglass", "verb": "xray_laser_scan", "dur_f": 24}]
    ep6_ok["stages"][2]["beats"][2]["verbs"] = [{"actor": "s3_hourglass", "verb": "stamp_slam", "dur_f": 12}]
    ep6_ok["stages"][3]["beats"][-1]["verbs"] = [{"actor": "s4_thesis", "verb": "ink_annotate", "style": "underline", "dur_f": 12}]
    # Also verify kinetic_intercut with valid watermark_prop validates
    ep6_ok["stages"][0]["scene_graph"]["actors"].append(
        {
            "id": "s1_cut",
            "type": "kinetic_intercut",
            "slot": "full",
            "enter_beat": "B04",
            "kicker": "AMORTIZATION",
            "headline": "The Bank\nEats First.",
            "stamp": "FRONT-LOADED",
            "watermark_prop": "paper_house",
        }
    )
    summary = validate_script(ep6_ok, history_path=hist)
    assert summary["status"] == "PASS"

    # Unknown watermark_prop on kinetic_intercut must fail loudly
    ep6_bad_wm = copy.deepcopy(ep6_ok)
    ep6_bad_wm["stages"][0]["scene_graph"]["actors"][-1]["watermark_prop"] = "missing_prop"
    with pytest.raises(ValueError, match="kinetic_intercut watermark_prop"):
        validate_script(ep6_bad_wm, history_path=hist)

    # Fewer than 4 props or burned-in EP.06 eyebrow must fail loudly on ep006+
    ep6_few = copy.deepcopy(ep6_ok)
    ep6_few["props"] = ep6_few["props"][:2]
    with pytest.raises(ValueError, match="outside 4..6 bespoke matte prop range"):
        validate_script(ep6_few, history_path=hist)

    ep6_epnum = copy.deepcopy(ep6_ok)
    ep6_epnum["stages"][0]["eyebrow"] = "EXHIBIT B // EP.06 MORTGAGE"
    with pytest.raises(ValueError, match="burned-in episode number forbidden"):
        validate_script(ep6_epnum, history_path=hist)


def test_js_kinetic_intercut_mutate_beat_scale_clamp_and_pan_midpoint() -> None:
    node_code = r"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/ae_props_desk.js');
    require('./web/layouts.js');
    require('./web/verbs.js');
    require('./web/actors_charts.js');
    require('./web/actors_physical.js');
    require('./web/actors_cinema.js');
    require('./web/actors.js');
    require('./web/camera.js');

    const drawnTexts = [];
    const ctx = {
      save() {}, restore() {}, translate() {}, scale() {}, rotate() {},
      beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, quadraticCurveTo() {},
      arc() {}, arcTo() {}, ellipse() {}, rect() {}, clip() {}, fill() {}, stroke() {},
      fillRect() {}, strokeRect() {}, setLineDash() {}, clearRect() {},
      createLinearGradient() { return { addColorStop() {} }; },
      createRadialGradient() { return { addColorStop() {} }; },
      measureText(s) { return { width: String(s).length * 12 }; },
      fillText(s, x, y) { drawnTexts.push({ s: String(s), x, y }); },
    };

    // 1. Verify full slot & scale_rig safe-margin clamp inside [64..888]
    const slots = window.GrammarLayouts.solveLayout('asymmetric_2_1', [{ id: 'sc', slot: 'full' }]);
    if (!slots.full || slots.full.x < 64 || slots.full.x + slots.full.w > 888) {
      throw new Error('full slot escaped safe bounds: ' + JSON.stringify(slots.full));
    }
    window.__CANVAS_HUD_BOXES__ = [];
    const scStage = { stage_id: 'S4', start_frame: 0, end_frame: 120, beats: [{ beat_id: 'B11', start_frame: 0 }] };
    window.GrammarChartActors.drawScaleRig(ctx, {
      id: 's4_scale', type: 'scale_rig', left_icon: 'coin_stack', right_icon: 'cash_bundle',
      left_value: '1 EXTRA', left_label: 'PER YEAR', right_value: '$136.6K', right_label: '6.2 YRS OFF',
      left_weight: 0.7, right_weight: 1.2,
    }, slots.full, window.GrammarVerbs.defaultState(), false, scStage, 45);
    for (const b of window.__CANVAS_HUD_BOXES__) {
      if (b.left < 64 || b.right > 888) throw new Error('scale_rig label escaped safe box: ' + JSON.stringify(b));
    }

    // 2. Verify mutate_beat flips READ-ONLY -> OVERWRITE & kinetic_intercut forces worldOverride='slate'
    const dir = {
      fps: 30,
      stages: [
        {
          stage_id: 'S1', world: 'daylight', camera_transition: 'cold_open', world_pos: [0, 0],
          start_frame: 0, end_frame: 120,
          beats: [{ beat_id: 'B01', start_frame: 0 }, { beat_id: 'B02', start_frame: 30 }, { beat_id: 'B03', start_frame: 60 }],
          scene_graph: {
            layout: 'split_lr',
            actors: [
              {
                id: 'card', type: 'receipt_card', slot: 'left', merchant: 'FILE #01', mutate_beat: 'B02',
                rows: [{ label: 'MODE', value: 'READ-ONLY', mutated_value: 'OVERWRITE', mutated_accent: 'loss', mutated_circle: true }],
              },
              {
                id: 'cut', type: 'kinetic_intercut', slot: 'full', enter_beat: 'B03',
                kicker: 'THE REVEAL', headline: 'Recall\nUnlocks.', stamp: 'EDIT ON READ',
              },
            ],
          },
        },
        {
          stage_id: 'S2', world: 'paper', camera_transition: 'pan', world_pos: [1180, 0],
          start_frame: 120, end_frame: 210,
          beats: [{ beat_id: 'B04', start_frame: 120 }],
          scene_graph: {
            layout: 'solo_center',
            actors: [{ id: 'plaque', type: 'pull_quote', slot: 'full', display_style: 'thesis_plaque', quote: 'NOT AN ARCHIVE > A LIVING DRAFT', toggle_left: 'STATIC', toggle_right: 'LIVE' }],
          },
        },
      ],
    };

    drawnTexts.length = 0;
    const rPre = window.GrammarScene.renderStage(ctx, dir.stages[0], 10, dir);
    if (rPre.worldOverride !== 'daylight' || !drawnTexts.some((t) => t.s === 'READ-ONLY')) throw new Error('Pre-mutation failed');

    drawnTexts.length = 0;
    window.GrammarScene.renderStage(ctx, dir.stages[0], 40, dir);
    if (!drawnTexts.some((t) => t.s === 'OVERWRITE')) throw new Error('mutate_beat failed to flip READ-ONLY -> OVERWRITE');

    drawnTexts.length = 0;
    const rCut = window.GrammarScene.renderStage(ctx, dir.stages[0], 72, dir);
    if (rCut.worldOverride !== 'slate' || !drawnTexts.some((t) => t.s === 'EDIT ON READ')) throw new Error('kinetic_intercut failed');

    // 3. Verify folio chromeStage holds S1 before pan midpoint (f=122) and swaps to S2 after midpoint (f=134)
    const rPanEarly = window.GrammarScene.renderStage(ctx, dir.stages[1], 122, dir);
    const rPanLate = window.GrammarScene.renderStage(ctx, dir.stages[1], 134, dir);
    if (rPanEarly.chromeStage.stage_id !== 'S1' || rPanLate.chromeStage.stage_id !== 'S2') {
      throw new Error('Pan midpoint chrome sync failed: ' + rPanEarly.chromeStage.stage_id + ' -> ' + rPanLate.chromeStage.stage_id);
    }
    console.log('BATCH2_SUBSCENE_JS_OK');
    """
    out = subprocess.check_output(["node", "-e", node_code], cwd=ROOT, text=True)
    assert "BATCH2_SUBSCENE_JS_OK" in out


def test_audit_max_static_hold_catches_frozen_and_passes_dynamic(tmp_path: Path) -> None:
    frozen = tmp_path / "frozen.mp4"
    dynamic = tmp_path / "dynamic.mp4"
    # 6.5s completely frozen 1080x1920 clip -> must fail <= 4.5s
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0xEFE9DC:s=1080x1920:r=30:d=6.5", "-pix_fmt", "yuv420p", str(frozen)],
        check=True,
    )
    res_frozen = audit_max_static_hold(frozen, tmp_path / "f_out", max_hold_s=4.5)
    assert res_frozen["max_static_hold_s"] >= 5.0 and res_frozen["static_hold_ok"] is False

    # 6.5s animated clip (moving high-contrast crimson card inside Lane 2) -> must pass <= 4.5s
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=0xEFE9DC:s=1080x1920:r=30:d=6.5",
            "-f", "lavfi", "-i", "color=c=0xC62828:s=260x360:r=30:d=6.5",
            "-filter_complex", "[0:v][1:v]overlay=x='100+mod(t*220,520)':y=520:shortest=1",
            "-pix_fmt", "yuv420p", str(dynamic),
        ],
        check=True,
    )
    res_dyn = audit_max_static_hold(dynamic, tmp_path / "d_out", max_hold_s=4.5)
    assert res_dyn["max_static_hold_s"] <= 1.0 and res_dyn["static_hold_ok"] is True


def test_batch3_matte_prop_lock_and_6ep_anti_repeat() -> None:
    from scripts.prop_gen import build_house_prompt, check_matte_prop_subject
    from scripts.scene_grammar import check_anti_repeat, extract_prop_archetypes, extract_scale_icons

    for bad_prompt in (
        "antique carved ochre wood and clear glass hourglass",
        "glossy ceramic mug with metallic handle",
        "3D chrome padlock",
    ):
        assert check_matte_prop_subject(bad_prompt), f"Missed banned material in {bad_prompt!r}"
        with pytest.raises(ValueError, match="banned gloss/3D trigger"):
            build_house_prompt(bad_prompt)

    ok_prompt = build_house_prompt("flat matte cream paper boarding pass stub with charcoal ink perforations")
    assert "Editorial pen-and-ink crosshatched illustration" in ok_prompt

    # Real references/history.jsonl must reject recycled hourglass, coin_stack & cash_bundle on ep006
    ep6_recycled = {
        "episode_id": "ep006_recycled_test",
        "pacing_version": "v5.4",
        "props": [{"key": "vintage_hourglass", "subject": "flat matte paper hourglass with ink lines"}],
        "stages": [
            {
                "stage_id": "S1",
                "world": "paper",
                "camera_transition": "dolly",
                "scene_graph": {
                    "layout": "timeline_rail",
                    "actors": [{"id": "sc", "type": "scale_rig", "left_icon": "coin_stack", "right_icon": "cash_bundle"}],
                },
            }
        ],
    }
    assert extract_prop_archetypes(ep6_recycled) == ["hourglass"]
    assert extract_scale_icons(ep6_recycled) == ["coin_stack", "cash_bundle"]
    errs = "\n".join(check_anti_repeat(ep6_recycled))
    assert "reused prop_archetypes ['hourglass']" in errs
    assert "reused scale_icons" in errs and "coin_stack" in errs and "cash_bundle" in errs

    # Fresh original metaphors pass 6-episode anti-repeat cleanly
    ep6_fresh = copy.deepcopy(ep6_recycled)
    ep6_fresh["props"] = [{"key": "airline_ticket_stub", "subject": "flat matte cream boarding pass stub"}]
    ep6_fresh["stages"][0]["scene_graph"]["actors"][0]["left_icon"] = "boarding_stub"
    ep6_fresh["stages"][0]["scene_graph"]["actors"][0]["right_icon"] = "baggage_tag"
    assert check_anti_repeat(ep6_fresh) == []


def test_pass2_hero_art_cold_open_clean_chrome_and_oled_x264() -> None:
    rw_src = (ROOT / "scripts/render_worker.py").read_text(encoding="utf-8")
    assert "aq-mode=3:aq-strength=0.9" in rw_src
    pg_src = (ROOT / "scripts/prop_gen.py").read_text(encoding="utf-8")
    assert 'get("max_side", 768)' in pg_src

    node_code = r"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/ae_props_desk.js');
    require('./web/ae_props_hybrid.js');
    require('./web/layouts.js');
    require('./web/verbs.js');
    require('./web/actors_cinema.js');
    require('./web/actors.js');
    require('./web/kinetic_widgets.js');

    // 1. Verify cold_open layout + hero prop 60-70% width (648..756px) inside x:[64..888] + zero SPECIMEN by default
    const slots = window.GrammarLayouts.solveLayout('cold_open', [
      { id: 'hl', slot: 'cold_headline' }, { id: 'hero', slot: 'hero' },
    ]);
    for (const r of [slots.cold_headline, slots.hero]) {
      if (r.x < 64 || r.x + r.w > 888 || r.y < 378 || r.y + r.h > 1206) {
        throw new Error('cold_open slot escaped safe zone: ' + JSON.stringify(r));
      }
    }
    let capturedOpts = null;
    window.AEHybridProps.hasProp = () => true;
    window.AEHybridProps.drawHybridProp = (_ctx, _k, _cx, _cy, opts) => { capturedOpts = opts; return { drawW: opts.targetWidth, drawH: 500 }; };
    const ctx = { save(){}, restore(){}, translate(){}, scale(){}, rotate(){}, beginPath(){}, closePath(){}, fillRect(){}, measureText(s){ return { width: s.length * 10 }; }, fillText(){} };
    window.GrammarActors.renderActor(ctx, {
      id: 'hero', type: 'gouache_prop', slot: 'hero', prop_key: 'gift_card', width_pct: 0.65, specimen_label: 'SPECIMEN 06',
    }, slots.hero, slots, window.GrammarVerbs.defaultState(), 0, false, { stage_id: 'S1', beats: [{ beat_id: 'B01', start_frame: 0 }] });
    if (!capturedOpts || capturedOpts.targetWidth < 648 || capturedOpts.targetWidth > 756) {
      throw new Error('Hero prop width outside 60-70% of 1080px: ' + JSON.stringify(capturedOpts));
    }
    if (capturedOpts.showSpecimen !== false) throw new Error('SPECIMEN brackets should be off by default');

    // 2. Verify cold_open headline Frame-0 opacity=1.0 and clean 1-line EXHIBIT B eyebrow (no FOLIO / EP.XX / arc-track)
    let hlAlpha = 0, hlDrawn = '';
    const ctx2 = Object.assign({}, ctx, { fillText(s) { hlDrawn = s; hlAlpha = this.globalAlpha; }, globalAlpha: 0.2 });
    window.GrammarCinemaActors.drawColdOpenHeadline(ctx2, { headline_serif: 'The Forgotten Loan', accent: 'loss' }, slots.cold_headline, false);
    if (hlAlpha !== 1.0 || hlDrawn !== 'The Forgotten Loan') throw new Error('cold_open Frame-0 failed: ' + hlAlpha + ' ' + hlDrawn);

    const html = window.KineticWidgets.renderMinimalChrome(
      { eyebrow: 'EXHIBIT B // EP.06 01 PHANTOM CURRENCY' }, 0, 4, 0, 1200, false, [], true
    );
    if (html.includes('FOLIO') || html.includes('EP.06') || html.includes('arc-track') || !html.includes('EXHIBIT B // PHANTOM CURRENCY')) {
      throw new Error('Clean chrome failed: ' + html);
    }
    console.log('PASS2_HERO_COLDOPEN_CHROME_OK');
    """
    out = subprocess.check_output(["node", "-e", node_code], cwd=ROOT, text=True)
    assert "PASS2_HERO_COLDOPEN_CHROME_OK" in out


