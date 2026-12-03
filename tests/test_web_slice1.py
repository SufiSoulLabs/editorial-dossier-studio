#!/usr/bin/env python3
"""Slice 1 TDD tests: theme.js WCAG contrast, cover centering (1B), closer staging (2A),
light-surface stat_plate contrast (3A), and split_lr/asymmetric_2_1 separation, glide & clipping.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EP6_PATH = ROOT / "episodes/ep006_airline_miles_bank/1_script.json"

MOCK_CTX_JS = r"""
function makeCtx(rec) {
  return {
    fillStyle: '', strokeStyle: '', lineWidth: 1, globalAlpha: 1, font: '',
    textAlign: 'left', textBaseline: 'alphabetic',
    save() {}, restore() {}, translate() {}, scale() {}, rotate() {},
    beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, arcTo() {},
    rect(x, y, w, h) { if (rec.clips) rec.clips.push({ op: 'rect', x, y, w, h }); },
    clip() { if (rec.clips) rec.clips.push({ op: 'clip' }); },
    fill() {}, stroke() {}, strokeRect() {},
    fillRect(x, y, w, h) { if (rec.fills) rec.fills.push({ x, y, w, h, color: this.fillStyle }); },
    measureText(s) { return { width: String(s).length * 8 }; },
    fillText(s) { if (rec.texts) rec.texts.push({ text: String(s), color: this.fillStyle }); },
  };
}
"""


def _hex_to_rel_lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _wcag_ratio(c1: str, c2: str) -> float:
    l1, l2 = _hex_to_rel_lum(c1), _hex_to_rel_lum(c2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def _run_node_json(js_code: str) -> dict:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


def test_theme_surfaces_meet_wcag_aa_and_aaa_contrast() -> None:
    data = _run_node_json(
        "const T = require('./web/theme.js');"
        "console.log(JSON.stringify({ surfaces: T.SURFACES, "
        "lightLoss: T.statPlateValueColor(true, 'loss', false), "
        "slateClimax: T.statPlateValueColor(true, 'loss', true) }));"
    )
    light, slate = data["surfaces"]["light"], data["surfaces"]["slate"]

    for bg in (light["card"], light["bg"]):
        assert _wcag_ratio(light["ink"], bg) >= 7.0
        for tok in ("ink", "muted", "sublabel", "loss", "gain", "brass"):
            assert _wcag_ratio(light[tok], bg) >= 4.5, f"light.{tok}={light[tok]} failed AA on {bg}"

    for bg in (slate["card"], slate["bg"]):
        assert _wcag_ratio(slate["ink"], bg) >= 7.0
        assert _wcag_ratio(slate["climaxInk"], bg) >= 7.0
        for tok in ("ink", "climaxInk", "muted", "loss", "gain", "brass"):
            assert _wcag_ratio(slate[tok], bg) >= 4.5, f"slate.{tok}={slate[tok]} failed AA on {bg}"

    for lock_bg in (light["loss"], light["gain"], light["brass"]):
        assert _wcag_ratio("#FFFFFF", lock_bg) >= 5.0, f"#FFFFFF failed 5.0:1 on {lock_bg}"

    assert data["lightLoss"] == "#C62828"
    assert data["slateClimax"] == "#FFFFFF"


def test_draw_stat_plate_light_surface_climax_and_breakdown_contrast() -> None:
    js = MOCK_CTX_JS + r"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/theme.js');
    require('./web/ae_props_desk.js');
    require('./web/verbs.js');
    require('./web/actors_cinema.js');
    const GA = require('./web/actors.js');

    function runPlate(actor, isSlate) {
      const rec = { texts: [] };
      const rect = { x: 72, y: 386, w: 808, h: 395, cx: 476, cy: 583 };
      const stage = { stage_id: 'S2', start_frame: 0, beats: [{ beat_id: 'B08', start_frame: 0 }] };
      const motion = window.GrammarVerbs.defaultState();
      GA.drawStatPlate(makeCtx(rec), Object.assign({ id: 'p', type: 'stat_plate' }, actor), rect, motion, isSlate, stage, 12);
      return rec.texts;
    }

    console.log(JSON.stringify({
      lightLoss: runPlate({ value: '50%', accent: 'loss' }, false),
      lightGain: runPlate({ value: '50%', accent: 'gain' }, false),
      lightBrass: runPlate({ value: '50%', accent: 'brass' }, false),
      lightNone: runPlate({ value: '50%' }, false),
      lightBreakdown: runPlate({
        value: '50%', accent: 'loss',
        breakdown: [{ label: 'G', value: '+$50', accent: 'gain' }, { label: 'B', value: '10X', accent: 'brass' }],
      }, false),
      slateClimax: runPlate({ value: '50%', accent: 'loss' }, true),
    }));
    """
    res = _run_node_json(js)

    def _col(rows: list[dict], txt: str) -> str:
        return next(r["color"] for r in rows if r["text"] == txt)

    assert _col(res["lightLoss"], "50%") == "#C62828"
    assert _col(res["lightGain"], "50%") == "#0B7A6E"
    assert _col(res["lightBrass"], "50%") == "#8C5E08"
    assert _col(res["lightNone"], "50%") == "#161F30"
    assert _col(res["lightBreakdown"], "+$50") == "#0B7A6E"
    assert _col(res["lightBreakdown"], "10X") == "#8C5E08"
    assert _col(res["slateClimax"], "50%") == "#FFFFFF"


def test_cover_slots_auto_center_single_primary_and_preserve_two_actor_layout() -> None:
    ep6 = json.loads(EP6_PATH.read_text(encoding="utf-8"))
    js = f"""
    const L = require('./web/layouts.js');
    const single = L.solveCoverSlots({json.dumps(ep6['cover']['scene_graph']['actors'])});
    const twoActor = L.solveCoverSlots([{{ id: 'a', slot: 'primary' }}, {{ id: 'b', slot: 'right' }}]);
    const omitted = L.solveCoverSlots();
    console.log(JSON.stringify({{ single, twoActor, omitted }}));
    """
    res = _run_node_json(js)
    assert res["single"]["primary"]["cx"] == 540 and res["single"]["primary"]["w"] == 600
    assert res["twoActor"]["primary"]["cx"] == 314 and res["twoActor"]["right"]["cx"] == 740
    assert res["omitted"]["primary"]["cx"] == 314


def test_thesis_plaque_beat_staging_for_3_2_and_1_beat_closers() -> None:
    ep6 = json.loads(EP6_PATH.read_text(encoding="utf-8"))
    plaque = next(a for a in ep6["stages"][3]["scene_graph"]["actors"] if a["id"] == "s4_plaque")
    js = MOCK_CTX_JS + f"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/theme.js');
    require('./web/ae_props_desk.js');
    require('./web/actors_cinema.js');
    require('./web/actors.js');
    const CA = window.GrammarCinemaActors;
    const actor = {json.dumps(plaque)};
    const rect = {{ x: 494, y: 386, w: 386, h: 812, cx: 687, cy: 792 }};
    const st3 = {{ stage_id: 'S4', start_frame: 900, beats: [
      {{ beat_id: 'B13', start_frame: 900 }}, {{ beat_id: 'B14', start_frame: 960 }},
      {{ beat_id: 'B15', start_frame: 1020 }}, {{ beat_id: 'B16', start_frame: 1080 }},
    ] }};
    const st2 = {{ stage_id: 'S4', start_frame: 900, beats: [{{ beat_id: 'B14', start_frame: 960 }}, {{ beat_id: 'B15', start_frame: 1020 }}] }};
    const st1 = {{ stage_id: 'S4', start_frame: 960, beats: [{{ beat_id: 'B14', start_frame: 960 }}] }};
    function drawAt(st, f) {{ const r = {{ texts: [], fills: [] }}; CA.drawThesisPlaque(makeCtx(r), actor, rect, st, f, false); return r; }}
    console.log(JSON.stringify({{
      p3_b14: CA.computeThesisPlaquePhases(actor, st3, 968),
      p3_b15: CA.computeThesisPlaquePhases(actor, st3, 1034),
      p3_b16: CA.computeThesisPlaquePhases(actor, st3, 1092),
      d3_b14: drawAt(st3, 968), d3_b15: drawAt(st3, 1034), d3_b16: drawAt(st3, 1092),
      p2_end: CA.computeThesisPlaquePhases(actor, st2, 1044),
      p1_end: CA.computeThesisPlaquePhases(actor, st1, 990),
    }}));
    """
    res = _run_node_json(js)
    assert res["p3_b14"]["citationAlpha"] == 0 and res["p3_b14"]["toggleProg"] == 0 and res["p3_b14"]["lockProg"] == 0
    b14_txt = [t["text"] for t in res["d3_b14"]["texts"]]
    assert "NOT AN AIRLINE" in b14_txt and "SEATS" not in b14_txt and "MILES" not in b14_txt

    assert res["p3_b15"]["citationAlpha"] > 0.9 and res["p3_b15"]["toggleProg"] > 0.9 and res["p3_b15"]["lockProg"] == 0
    b15_txt = [t["text"] for t in res["d3_b15"]["texts"]]
    assert "SEATS" in b15_txt and "MILES" in b15_txt

    assert res["p3_b16"]["lockProg"] >= 0.95
    b16_col = {t["text"]: t["color"] for t in res["d3_b16"]["texts"]}
    assert b16_col["MILES"] == "#FFFFFF" and b16_col["SEATS"] == "#B8C4D8"
    assert any(f["color"] == "#C62828" and f["w"] >= 100 for f in res["d3_b16"]["fills"])
    assert res["p2_end"]["toggleProg"] > 0.9 and res["p2_end"]["lockProg"] > 0.9
    assert res["p1_end"]["toggleProg"] > 0.9 and res["p1_end"]["lockProg"] > 0.9


def test_split_separation_pre_glide_and_column_clipping() -> None:
    ep6 = json.loads(EP6_PATH.read_text(encoding="utf-8"))
    s4_actors = ep6["stages"][3]["scene_graph"]["actors"]
    js = MOCK_CTX_JS + f"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/theme.js');
    require('./web/ae_props_desk.js');
    require('./web/ae_props_hybrid.js');
    require('./web/layouts.js');
    require('./web/verbs.js');
    require('./web/actors_cinema.js');
    require('./web/actors.js');
    const GS = require('./web/camera.js');
    const actors = {json.dumps(s4_actors)};
    const split = window.GrammarLayouts.solveLayout('split_lr', actors);
    const asym = window.GrammarLayouts.solveLayout('asymmetric_2_1', [{{ slot: 'main' }}, {{ slot: 'aside' }}]);
    const st4 = {{
      stage_id: 'S4', start_frame: 900, scene_graph: {{ layout: 'split_lr', actors }},
      beats: [{{ beat_id: 'B13', start_frame: 900 }}, {{ beat_id: 'B14', start_frame: 960 }}],
    }};
    let propOpts = null;
    window.AEHybridProps.hasProp = () => true;
    window.AEHybridProps.drawHybridProp = (_c, _k, _cx, _cy, opts) => {{ propOpts = opts; }};
    const leftRec = {{ clips: [] }}, rightRec = {{ clips: [] }};
    const m = window.GrammarVerbs.defaultState();
    window.GrammarActors.renderActor(makeCtx(leftRec), actors[0], split.left, split, m, 960, false, st4);
    window.GrammarActors.renderActor(makeCtx(rightRec), actors[1], split.right, split, m, 968, false, st4);
    console.log(JSON.stringify({{
      split, asym, propOpts, leftClips: leftRec.clips, rightClips: rightRec.clips,
      glideEarly: GS.computeSplitGlideProgress('split_lr', actors, st4, 910),
      glideMid: GS.computeSplitGlideProgress('split_lr', actors, st4, 954),
      glideArrive: GS.computeSplitGlideProgress('split_lr', actors, st4, 960),
    }}));
    """
    res = _run_node_json(js)
    left, right = res["split"]["left"], res["split"]["right"]
    assert right["x"] - (left["x"] + left["w"]) >= 36
    assert (left["x"], left["w"], right["x"], right["w"]) == (72, 386, 494, 386)

    main, aside = res["asym"]["main"], res["asym"]["aside"]
    assert aside["x"] - (main["x"] + main["w"]) >= 36
    assert (main["x"], main["w"], aside["x"], aside["w"]) == (72, 494, 602, 278)

    assert res["glideEarly"] == 0 and 0 < res["glideMid"] < 1 and res["glideArrive"] == 1
    assert {"op": "rect", "x": left["x"], "y": 378, "w": left["w"], "h": 828} in res["leftClips"]
    assert {"op": "clip"} in res["leftClips"]
    assert {"op": "rect", "x": right["x"], "y": 378, "w": right["w"], "h": 828} in res["rightClips"]
    assert {"op": "clip"} in res["rightClips"]
    assert res["propOpts"]["maxWidth"] <= left["w"] - 36
