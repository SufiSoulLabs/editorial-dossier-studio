"""Offline unit tests for Slice #1: beat-complete, transform-aware HUD & Lane-2 containment audit."""
from __future__ import annotations

import json
import math
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _run_node_json(js_code: str) -> dict:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


def test_select_hud_audit_frames_covers_every_beat_and_boundaries() -> None:
    from scripts.render_worker import select_hud_audit_frames

    direction = {
        "total_frames": 200,
        "stages": [
            {
                "stage_id": "S1",
                "beats": [
                    {"beat_id": "B01", "start_frame": 0, "end_frame": 60},
                    {"beat_id": "B02", "start_frame": 60, "end_frame": 64},  # short beat (< 6f)
                ],
            },
            {
                "stage_id": "S2",
                "beats": [
                    {"beat_id": "B03", "start_frame": 64, "end_frame": 140},
                    {"beat_id": "B04", "start_frame": 140, "end_frame": 200},
                ],
            },
        ],
    }
    frames = select_hud_audit_frames(direction)

    # Deduplicated and strictly sorted ascending
    assert frames == sorted(set(frames))
    assert frames[0] == 0 and frames[-1] == 199

    # Verify exact mid-beat (s + int(dur * 0.55)) and late-beat (max(s, min(e - 1, e - 6))) per beat
    expected = {0, 199}
    for st in direction["stages"]:
        for bt in st["beats"]:
            s, e = bt["start_frame"], bt["end_frame"]
            dur = e - s
            expected.add(min(e - 1, s + int(dur * 0.55)))
            expected.add(max(s, min(e - 1, e - 6)))
    assert frames == sorted(expected)


def test_select_hud_audit_frames_falls_back_to_12_evenly_spaced_without_beats() -> None:
    from scripts.render_worker import select_hud_audit_frames

    for empty_dir in (
        {"total_frames": 360},
        {"total_frames": 360, "stages": []},
        {"total_frames": 360, "stages": [{"stage_id": "S1", "beats": []}]},
    ):
        frames = select_hud_audit_frames(empty_dir)
        assert len(frames) == 12
        assert frames == sorted(set(frames))
        assert frames == [min(359, int((i + 0.5) * 360 / 12)) for i in range(12)]


def test_evaluate_hud_snapshot_dom_safe_and_overflow() -> None:
    from scripts.render_worker import evaluate_hud_snapshot

    safe_boxes = [
        {"cls": "hud-safe chrome-bar", "left": 64, "top": 270, "right": 888, "bottom": 354},
        {"cls": "hud-safe cap-frameless", "left": 120, "top": 1230, "right": 820, "bottom": 1375},
    ]
    viol, warn, max_ov = evaluate_hud_snapshot(42, safe_boxes)
    assert viol == [] and warn == [] and max_ov == 0

    bad_dom = [
        {"cls": "hud-safe chrome-bar", "left": 58, "top": 265, "right": 895, "bottom": 354},
        {"cls": "hud-safe cap-frameless", "left": 100, "top": 1240, "right": 820, "bottom": 1384},
    ]
    viol2, warn2, max_ov2 = evaluate_hud_snapshot(42, bad_dom)
    assert warn2 == []
    assert len(viol2) == 2
    assert max_ov2 == 9
    assert viol2[0]["frame"] == 42 and viol2[0]["overflow_px"] == 7 and viol2[0]["reason"] == "safe_zone_overflow"
    assert viol2[1]["frame"] == 42 and viol2[1]["overflow_px"] == 9 and viol2[1]["reason"] == "safe_zone_overflow"


def test_evaluate_hud_snapshot_canvas_text_gutters_and_lane_collisions() -> None:
    from scripts.render_worker import evaluate_hud_snapshot

    lanes = {
        "lane_1_headline": {"x_min": 64, "x_max": 888, "y_min": 270, "y_max": 354},
        "lane_2_proof": {"x_min": 64, "x_max": 888, "y_min": 378, "y_max": 1206},
        "lane_3_captions": {"x_min": 64, "x_max": 888, "y_min": 1230, "y_max": 1375},
    }

    # Gutter dips (top in 354..378, bottom in 1206..1230) are non-fatal warnings, 0 overflow
    gutter_boxes = [
        {"cls": "canvas-text", "left": 120, "top": 366, "right": 700, "bottom": 420},
        {"cls": "canvas-text", "left": 120, "top": 1160, "right": 700, "bottom": 1218},
    ]
    viol, warn, max_ov = evaluate_hud_snapshot(77, gutter_boxes, safe_lanes=lanes)
    assert max_ov == 0 and viol == []
    assert len(warn) == 2
    assert warn[0]["frame"] == 77 and warn[0]["gutter_dip_px"] == 12
    assert warn[1]["frame"] == 77 and warn[1]["gutter_dip_px"] == 12

    # Lane 1 & Lane 3 collisions hard-fail with reason == "lane2_collision"
    collide_boxes = [
        {"cls": "canvas-text", "left": 120, "top": 350, "right": 700, "bottom": 420},
        {"cls": "canvas-text", "left": 120, "top": 1180, "right": 700, "bottom": 1234},
    ]
    viol_c, warn_c, max_ov_c = evaluate_hud_snapshot(88, collide_boxes, safe_lanes=lanes)
    assert warn_c == [] and max_ov_c == 4 and len(viol_c) == 2
    assert viol_c[0]["overflow_px"] == 4 and viol_c[0]["reason"] == "lane2_collision"
    assert viol_c[1]["overflow_px"] == 4 and viol_c[1]["reason"] == "lane2_collision"

    # Horizontal safe-zone overflows on canvas-text hard-fail with exact overflow_px
    horiz_boxes = [
        {"cls": "canvas-text", "left": 55, "top": 500, "right": 400, "bottom": 540},
        {"cls": "canvas-text", "left": 500, "top": 500, "right": 901, "bottom": 540},
    ]
    viol_h, warn_h, max_ov_h = evaluate_hud_snapshot(99, horiz_boxes, safe_lanes=lanes)
    assert warn_h == [] and max_ov_h == 13 and len(viol_h) == 2
    assert viol_h[0]["overflow_px"] == 9 and viol_h[0]["reason"] == "safe_zone_overflow"
    assert viol_h[1]["overflow_px"] == 13 and viol_h[1]["reason"] == "safe_zone_overflow"


def test_js_project_transformed_box_affine_accuracy() -> None:
    ang = math.pi / 4.0
    cos_a, sin_a = math.cos(ang), math.sin(ang)
    js = f"""
    const L = require('./web/layouts.js');
    const box = {{ left: -50.4, top: -20.2, right: 50.4, bottom: 20.2 }};
    console.log(JSON.stringify({{
      nullMat: L.projectTransformedBox(box, null),
      undefMat: L.projectTransformedBox(box, undefined),
      ident: L.projectTransformedBox(box, {{ a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }}),
      trans: L.projectTransformedBox(box, {{ a: 1, b: 0, c: 0, d: 1, e: 476, f: 780 }}),
      scale: L.projectTransformedBox({{ left: -40, top: -10, right: 40, bottom: 10 }}, {{ a: 1.5, b: 0, c: 0, d: 2, e: 300, f: 600 }}),
      rot90: L.projectTransformedBox({{ left: -40, top: -10, right: 40, bottom: 10 }}, {{ a: 0, b: 1, c: -1, d: 0, e: 500, f: 700 }}),
      rot45: L.projectTransformedBox({{ left: -100, top: -20, right: 100, bottom: 20 }}, {{ a: {cos_a}, b: {sin_a}, c: {-sin_a}, d: {cos_a}, e: 400, f: 600 }}),
    }}));
    """
    res = _run_node_json(js)
    assert res["nullMat"] == {"left": -50, "top": -20, "right": 50, "bottom": 20}
    assert res["undefMat"] == res["nullMat"]
    assert res["ident"] == res["nullMat"]
    assert res["trans"] == {"left": 426, "top": 760, "right": 526, "bottom": 800}
    assert res["scale"] == {"left": 240, "top": 580, "right": 360, "bottom": 620}
    assert res["rot90"] == {"left": 490, "top": 660, "right": 510, "bottom": 740}
    half_span = round((100 + 20) * math.sqrt(2) / 2)
    assert res["rot45"] == {
        "left": 400 - half_span,
        "top": 600 - half_span,
        "right": 400 + half_span,
        "bottom": 600 + half_span,
    }


def test_js_draw_measured_text_records_transformed_unclipped_aabb_and_guards() -> None:
    js = r"""
    global.window = global;
    window.__CANVAS_HUD_BOXES__ = [];
    window.__AUDIT_SKIP_CANVAS_TEXT__ = false;
    require('./web/layouts.js');
    const GA = require('./web/actors.js');

    function makeMockCtx(mat, alpha = 1.0) {
      return {
        font: '', fillStyle: '', textAlign: 'left', textBaseline: 'alphabetic',
        globalAlpha: alpha,
        save() {}, restore() {},
        measureText(s) { return { width: String(s).length * 10 }; },
        fillText() {},
        getTransform() { return mat; },
      };
    }

    // 1. Translated + rotated text drawn at local (0, 8) -> must push screen-space AABB, NOT local (0, 8)
    const mat = { a: 0, b: 1, c: -1, d: 0, e: 480, f: 800 };
    const ret = GA.drawMeasuredText(makeMockCtx(mat, 1.0), 'STAMPED', 0, 8, 200, {
      font: '700 20px "IBM Plex Mono", monospace', align: 'center',
    });

    // 2. Unclipped overflow matrix (x pushed past 888) must still record true unclipped screen coordinates
    const oobMat = { a: 1, b: 0, c: 0, d: 1, e: 920, f: 500 };
    GA.drawMeasuredText(makeMockCtx(oobMat, 1.0), 'WIDE', 0, 0, 200, {
      font: '700 20px "IBM Plex Mono", monospace', align: 'center',
    });

    // 3. Guarded calls that must NOT push: skipAudit, globalAlpha <= 0.01, and global audit skip flag
    GA.drawMeasuredText(makeMockCtx(mat, 1.0), 'ECHO', 0, 0, 200, { skipAudit: true });
    GA.drawMeasuredText(makeMockCtx(mat, 0.01), 'FAINT', 0, 0, 200, {});
    GA.drawMeasuredText(makeMockCtx(mat, 0.0), 'ZERO', 0, 0, 200, {});
    window.__AUDIT_SKIP_CANVAS_TEXT__ = true;
    GA.drawMeasuredText(makeMockCtx(mat, 1.0), 'COVER', 0, 0, 200, {});

    console.log(JSON.stringify({ ret, boxes: window.__CANVAS_HUD_BOXES__ }));
    """
    res = _run_node_json(js)
    boxes = res["boxes"]
    assert len(boxes) == 2, f"Expected exactly 2 recorded boxes, got {boxes}"
    # Local rawBox for 'STAMPED' (len=7 -> w=70, px=20, x=0, y=8, center): left=-35, right=35, top=-10, bottom=13
    # 90 deg rotation (a=0, b=1, c=-1, d=0, e=480, f=800): x' = -y + 480 in [467, 490], y' = x + 800 in [765, 835]
    assert boxes[0] == {"cls": "canvas-text", "left": 467, "top": 765, "right": 490, "bottom": 835}
    assert res["ret"] == boxes[0]
    # Unclipped OOB box: left = 920 - 20 = 900, right = 920 + 20 = 940
    assert boxes[1]["left"] == 900 and boxes[1]["right"] == 940


def test_skip_audit_true_locked_to_two_rgb_echo_calls_only() -> None:
    pattern = re.compile(r"skipAudit\s*:\s*true")
    hits: dict[str, list[tuple[int, str]]] = {}
    for js_file in sorted((ROOT / "web").glob("*.js")):
        for lineno, line in enumerate(js_file.read_text(encoding="utf-8").splitlines(), start=1):
            if pattern.search(line):
                hits.setdefault(js_file.name, []).append((lineno, line.strip()))

    assert set(hits.keys()) == {"actors_cinema.js"}, f"Unexpected skipAudit: true files: {hits}"
    cinema_hits = hits["actors_cinema.js"]
    assert len(cinema_hits) == 2, f"Expected exactly 2 RGB echo skipAudit: true calls, got {cinema_hits}"
    assert "actors.js" not in hits and "actors_physical.js" not in hits
    # Verify both remaining calls are the decorative RGB chromatic-aberration echoes
    for _, line_text in cinema_hits:
        assert "rgba(255,90,90,0.75)" in line_text or "rgba(56,223,201,0.75)" in line_text


_CAM_HARNESS_JS = r"""
global.window = global;
require('./web/ae_core.js'); require('./web/layouts.js'); require('./web/verbs.js');
const GS = require('./web/camera.js'), A = window.AECore, L = window.GrammarLayouts;
function makeMatCtx() {
  let m = { a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }; const stk = [];
  return { globalAlpha: 1, save() { stk.push({ ...m }); }, restore() { m = stk.pop() || m; },
    translate(tx, ty) { m = { ...m, e: m.a * tx + m.c * ty + m.e, f: m.b * tx + m.d * ty + m.f }; },
    scale(sx, sy) { m = { ...m, a: m.a * sx, b: m.b * sx, c: m.c * sy, d: m.d * sy }; },
    rotate(r) { const cs = Math.cos(r), sn = Math.sin(r); m = { a: m.a * cs + m.c * sn, b: m.b * cs + m.d * sn, c: -m.a * sn + m.c * cs, d: -m.b * sn + m.d * cs, e: m.e, f: m.f }; },
    beginPath() {}, rect() {}, clip() {}, getTransform() { return { ...m }; } };
}
function projRect(r, m) {
  const pts = [[r.x, r.y], [r.x + r.w, r.y], [r.x, r.y + r.h], [r.x + r.w, r.y + r.h]];
  const xs = pts.map(([x, y]) => m.a * x + m.c * y + m.e), ys = pts.map(([x, y]) => m.b * x + m.d * y + m.f);
  return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
}
function stubStageEnv(fn) { A.drawDraftingPaper = A.drawSlateStudio = A.drawStudioHorizon = () => {}; window.GrammarActors = { renderActor(ctx, a, rect) { if (rect) fn(a.id, rect, ctx.getTransform()); } }; }
"""


def test_js_lane2_camera_cue_clamps_ep006_visible_union() -> None:
    js = _CAM_HARNESS_JS + r"""
    const mkS4 = (sc) => ({
      stage_id: 'S4', start_frame: 0, end_frame: 120, camera_transition: 'paper_pull', world: 'daylight',
      scene_graph: { layout: 'split_lr', actors: [{ id: 's4_passport', type: 'gouache_prop', slot: 'left' }, { id: 's4_plaque', type: 'pull_quote', slot: 'right' }] },
      beats: [{ beat_id: 'B15', start_frame: 0, end_frame: 60, camera_cue: { op: 'zoom_in', target: 's4_passport', scale: sc, dur_f: 16 } }],
    });
    const cases = [['ep006_s4_b15_116', mkS4(1.16)], ['ep006_s4_b15_104', mkS4(1.04)], ['ep006_s2_b06_stack_tb', {
      stage_id: 'S2', start_frame: 0, end_frame: 120, camera_transition: 'paper_pull', world: 'paper',
      scene_graph: { layout: 'stack_tb', actors: [{ id: 's2_tag', type: 'gouache_prop', slot: 'top' }, { id: 's2_chart', type: 'chart_plot', slot: 'bottom' }] },
      beats: [{ beat_id: 'B06', start_frame: 0, end_frame: 60, camera_cue: { op: 'zoom_in', target: 's2_chart', scale: 1.09, dur_f: 16 } }],
    }]];
    const out = { hasExport: typeof GS.evalLane2CameraCue === 'function', cases: {} };
    for (const [name, st] of cases) {
      const rendered = {}, pre = [], worst = [];
      stubStageEnv((id, rect, mat) => { rendered[id] = projRect(rect, mat); });
      GS.renderStage(makeMatCtx(), st, 24, { stages: [st], fps: 30 });
      if (out.hasExport) {
        const slots = L.solveLayout(st.scene_graph.layout, st.scene_graph.actors);
        const rects = Object.fromEntries(st.scene_graph.actors.map((a) => [a.id, slots[a.slot]])), vis = Object.values(rects);
        for (const f of [8, 24]) {
          const cue = GS.evalLane2CameraCue(st, rects, f, vis);
          const cc = makeMatCtx(); cc.translate(cue.cx, cue.cy); cc.scale(cue.scale, cue.scale); cc.translate(-cue.cx, -cue.cy);
          for (const r of vis) pre.push(projRect(r, cc.getTransform()));
          for (const dx of [-5.0, 5.0]) for (const dy of [-4.3, 4.3]) for (const rot of [-0.0022, 0.0022]) {
            const cw = makeMatCtx(); A.applyCam(cw, { x: dx, y: dy, zoom: 1.0, rot }, 1.0, { cx: 476, cy: 792 });
            cw.translate(cue.cx, cue.cy); cw.scale(cue.scale, cue.scale); cw.translate(-cue.cx, -cue.cy);
            for (const r of vis) worst.push(projRect(r, cw.getTransform()));
          }
        }
      }
      out.cases[name] = { rendered, pre, worst };
    }
    console.log(JSON.stringify(out));
    """
    res = _run_node_json(js)
    breaches = [
        f"{n}/{aid}:{ {k: round(v, 2) for k, v in b.items()} }"
        for n, d in res["cases"].items()
        for aid, b in d["rendered"].items()
        if b["left"] < 64.0 or b["right"] > 888.0 or b["top"] < 378.0 or b["bottom"] > 1206.0
    ]
    assert not breaches, f"Rendered SAFE overflow: {breaches}"
    assert res["hasExport"] is True, "GrammarScene.evalLane2CameraCue must be exported"
    for name, data in res["cases"].items():
        for b in data["pre"]:
            assert b["left"] >= 69.99 and b["right"] <= 882.01 and b["top"] >= 383.99 and b["bottom"] <= 1200.01, f"{name} pre: {b}"
        for b in data["worst"]:
            assert b["left"] >= 64.0 and b["right"] <= 888.0 and b["top"] >= 378.0 and b["bottom"] <= 1206.0, f"{name} worst: {b}"


def test_js_lane2_camera_cue_preserves_compact_single_actor_zoom() -> None:
    js = _CAM_HARNESS_JS + r"""
    const r = { x: 276, y: 572, w: 400, h: 440, cx: 476, cy: 792 };
    const st = { beats: [{ beat_id: 'B01', start_frame: 0, end_frame: 40, camera_cue: { op: 'zoom_in', target: 'solo', scale: 1.16, dur_f: 16 } }] };
    const cue = GS.evalLane2CameraCue(st, { solo: r }, 20, [r]);
    const c = makeMatCtx(); c.translate(cue.cx, cue.cy); c.scale(cue.scale, cue.scale); c.translate(-cue.cx, -cue.cy);
    console.log(JSON.stringify({ cue, box: projRect(r, c.getTransform()) }));
    """
    res = _run_node_json(js)
    assert res["cue"]["scale"] == pytest.approx(1.16, abs=1e-9)
    b = res["box"]
    assert 70.0 <= b["left"] and b["right"] <= 882.0 and 384.0 <= b["top"] and b["bottom"] <= 1200.0


def test_js_apply_cam_safe_pivot_and_fg_zoom_cap() -> None:
    js = _CAM_HARNESS_JS + r"""
    const cDef = makeMatCtx(); A.applyCam(cDef, { x: 0, y: 0, zoom: 1.05, rot: 0 }, 1.0); const mDef = cDef.getTransform();
    const defFixed = { x: mDef.a * 540 + mDef.c * 960 + mDef.e, y: mDef.b * 540 + mDef.d * 960 + mDef.f };
    const cPiv = makeMatCtx(); A.applyCam(cPiv, { x: 0, y: 0, zoom: 0.93, rot: 0 }, 1.0, { cx: 476, cy: 792 }); const mPiv = cPiv.getTransform();
    const pivFixed = { x: mPiv.a * 476 + mPiv.c * 792 + mPiv.e, y: mPiv.b * 476 + mPiv.d * 792 + mPiv.f };
    const full = { x: 72, y: 386, w: 808, h: 812 }, lim = { left: 1e9, right: -1e9, top: 1e9, bottom: -1e9 }, stLim = { left: 1e9, right: -1e9, top: 1e9, bottom: -1e9 };
    const acc = (t, b) => { t.left = Math.min(t.left, b.left); t.right = Math.max(t.right, b.right); t.top = Math.min(t.top, b.top); t.bottom = Math.max(t.bottom, b.bottom); };
    for (const bz of [1.05, 1.02, 1.024, 0.93]) for (let f = 0; f <= 300; f += 5) {
      const cam = A.computeCamera(f, { x: 0, y: 0, zoom: bz }), fg = Object.assign({}, cam, { zoom: Math.min(1.0, cam.zoom) });
      const c = makeMatCtx(); A.applyCam(c, fg, 1.0, { cx: 476, cy: 792 }); acc(lim, projRect(full, c.getTransform()));
    }
    stubStageEnv((_id, rect, mat) => acc(stLim, projRect(rect, mat)));
    for (const mode of ['zoom_detail', 'dolly']) {
      const st = { stage_id: 'S1', start_frame: 0, end_frame: 300, camera_transition: mode, world: 'daylight',
        scene_graph: { layout: 'solo_center', actors: [{ id: 'a1', type: 'gouache_prop', slot: 'primary' }] }, beats: [] };
      for (let f = 0; f <= 300; f += 10) GS.renderStage(makeMatCtx(), st, f, { stages: [st], fps: 30 });
    }
    console.log(JSON.stringify({ defFixed, pivFixed, lim, stLim }));
    """
    res = _run_node_json(js)
    assert res["defFixed"]["x"] == pytest.approx(540.0, abs=1e-6) and res["defFixed"]["y"] == pytest.approx(960.0, abs=1e-6)
    for box in (res["stLim"], res["lim"]):
        assert box["left"] >= 64.0 and box["right"] <= 888.0 and box["top"] >= 378.0 and box["bottom"] <= 1206.0, f"Foreground SAFE overflow: {box}"
    assert res["pivFixed"]["x"] == pytest.approx(476.0, abs=1e-6) and res["pivFixed"]["y"] == pytest.approx(792.0, abs=1e-6)

