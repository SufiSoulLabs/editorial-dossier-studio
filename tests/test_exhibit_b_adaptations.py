#!/usr/bin/env python3
"""Focused offline tests for adaptations from exhibit-b & social-media-video-agent."""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from scripts.build_cc0_assets import RECORDED_CC0_FOLEY
from scripts.ffmpeg_metrics import audit_motion_energy
from scripts.render_worker import build_grade_filter, write_series_lut
from scripts.validate import validate_script
from scripts.vo_assemble import apply_pronounce, assemble_vo_stem

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_SCRIPT = ROOT / "tests/fixture_script.json"


def test_series_luts_and_ffmpeg_grade_filter_execute_cleanly(tmp_path: Path) -> None:
    day = write_series_lut(tmp_path / "day.cube", noir=False, size=17)
    noir = write_series_lut(tmp_path / "noir.cube", noir=True, size=17)
    assert len(day.read_text(encoding="utf-8").splitlines()) == 2 + 17**3
    assert len(noir.read_text(encoding="utf-8").splitlines()) == 2 + 17**3
    assert day.read_text(encoding="utf-8") != noir.read_text(encoding="utf-8")

    direction = {
        "fps": 30,
        "stages": [
            {"stage_id": "S1", "world": "daylight", "start_frame": 0, "end_frame": 30},
            {"stage_id": "S2", "world": "slate", "start_frame": 30, "end_frame": 60},
        ],
    }
    fc = build_grade_filter(direction, day, noir)
    assert "lut3d=" in fc and "overlay=enable='gte(n,30)*lt(n,60)'" in fc
    out_mp4 = tmp_path / "graded.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=128x128:rate=30:duration=2",
            "-filter_complex", fc, "-map", "[v]",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(out_mp4),
        ],
        check=True,
    )
    assert out_mp4.exists() and out_mp4.stat().st_size > 1000


def test_audit_motion_energy_distinguishes_static_and_cut_clips(tmp_path: Path) -> None:
    still_p, cut_p = tmp_path / "still.mp4", tmp_path / "cut.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=108x192:r=30:d=1",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(still_p)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", "color=c=black:s=108x192:r=30:d=0.5",
         "-f", "lavfi", "-i", "color=c=white:s=108x192:r=30:d=0.5",
         "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(cut_p)],
        check=True,
    )
    m_still = audit_motion_energy(still_p)
    m_cut = audit_motion_energy(cut_p)
    assert m_still["hard_cuts"] == 0 and m_still["still_pct"] == 100.0
    assert m_cut["hard_cuts"] >= 1 and m_cut["mean_energy"] > 1.0


def test_caption_chunking_and_warm_height_linked_shadows() -> None:
    node_code = r"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/kinetic_widgets.js');
    require('./web/ae_props_hybrid.js');
    const KW = window.KineticWidgets;

    const mk = (s) => s.split(' ').map((d, i) => ({ display: d, start_ms: i * 100, end_ms: (i + 1) * 100 }));
    const c5 = KW.chunkCaptionWords(mk('Roughly thirty-four percent of viewers'), 4);
    const c5Texts = c5.map(([a, b]) => mk('Roughly thirty-four percent of viewers').slice(a, b).map((w) => w.display).join(' '));
    const cDangle = KW.chunkCaptionWords(mk('Banks buy miles from the airline every day'), 4);
    const cDangleTexts = cDangle.map(([a, b]) => mk('Banks buy miles from the airline every day').slice(a, b).map((w) => w.display).join(' '));
    const cPunct = KW.chunkCaptionWords(mk('Pay $59K. Over 84 mos'), 4);
    const cPunctTexts = cPunct.map(([a, b]) => mk('Pay $59K. Over 84 mos').slice(a, b).map((w) => w.display).join(' '));

    const fills = [];
    const ctx = {
      fillStyle: '', save() {}, restore() {}, translate() {}, rotate() {}, scale() {},
      beginPath() {}, ellipse(x, y, rx, ry) { fills.push({ x, y, style: this.fillStyle }); },
      fill() {}, drawImage() {},
    };
    global.Image = class { set src(_) { this.naturalWidth = 200; this.naturalHeight = 200; this.onload && this.onload(); } };
    window.AEHybridProps.preloadProps({ box: 'data:image/png;base64,AA==' });
    window.AEHybridProps.drawHybridProp(ctx, 'box', 400, 600, { height: 200, liftY: 0, isSlate: false });
    window.AEHybridProps.drawHybridProp(ctx, 'box', 400, 600, { height: 200, liftY: 180, isSlate: false });
    window.AEHybridProps.drawHybridProp(ctx, 'box', 400, 600, { height: 200, liftY: 0, isSlate: true });
    console.log(JSON.stringify({ c5Texts, cDangleTexts, cPunctTexts, fills }));
    """
    proc = subprocess.run(["node", "-e", node_code], cwd=ROOT, capture_output=True, text=True, check=True)
    out = json.loads(proc.stdout)
    assert out["c5Texts"] == ["Roughly thirty-four percent", "of viewers"]
    assert not out["cDangleTexts"][0].endswith((" the", " from", " of"))
    assert out["cPunctTexts"] == ["Pay $59K.", "Over 84 mos"]
    assert "72,46,24" in out["fills"][0]["style"]
    assert out["fills"][3]["x"] > out["fills"][1]["x"]  # higher liftY -> larger cast shadow offset
    assert "10,18,32" in out["fills"][4]["style"]


def test_pronounce_override_nan_retry_and_recorded_foley_manifest() -> None:
    assert apply_pronounce("Check your APR and HSA.", {"APR": "A P R", "HSA": "H S A"}) == "Check your A P R and H S A."

    script = json.loads(FIXTURE_SCRIPT.read_text(encoding="utf-8"))
    script["voice"]["pronounce"] = {"costs": "KAWSTS"}
    spoken_seen: list[str] = []
    calls = [0]

    def tts_with_nan_once(text: str, _acting: str, attempt: int = 0):
        spoken_seen.append(text)
        calls[0] += 1
        if calls[0] == 1:
            return np.array([np.nan, 0.1, 0.2], dtype=np.float32), 24000
        return np.zeros(int(24000 * 0.4), dtype=np.float32), 24000

    _, words, _, _ = assemble_vo_stem(script, tts_with_nan_once)
    assert any("KAWSTS" in s for s in spoken_seen)
    assert any(w["text"].lower() == "costs" for w in words)

    bad = copy.deepcopy(script)
    bad["stages"][-1]["beats"][-1]["text"] = "Thanks for watching this breakdown."
    with pytest.raises(ValueError, match="banned engagement-bait CTA"):
        validate_script(bad)

    manifest = json.loads((ROOT / "references/license_manifest.json").read_text(encoding="utf-8"))
    by_path = {a["path"]: a for a in manifest["bundled_assets"]}
    for fname, expected_src in RECORDED_CC0_FOLEY.items():
        entry = by_path[f"assets/foley/{fname}"]
        assert entry["spdx"] == "CC0-1.0" and entry["source"] == expected_src


def test_archival_presets_wcag_and_direct_preset_forwarding(tmp_path: Path) -> None:
    from scripts.direct import compile_direction

    def _lum(hx: str) -> float:
        rgb = [int(hx.lstrip("#")[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    def _ratio(a: str, b: str) -> float:
        l1, l2 = _lum(a), _lum(b)
        return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)

    js = (
        "const T = require('./web/theme.js');"
        "const fb = T.setPreset('unknown_preset');"
        "const cur = T.setPreset('archive_sepia');"
        "const grid = T.getSurfacePalette(false).gridStyle;"
        "T.setPreset('exhibit_b');"
        "console.log(JSON.stringify({ presets: T.PRESETS, fb, cur, grid }));"
    )
    out = json.loads(subprocess.check_output(["node", "-e", js], cwd=ROOT, text=True))
    assert out["fb"] == "exhibit_b" and out["cur"] == "archive_sepia" and out["grid"] == "ruled"
    for name, surfaces in out["presets"].items():
        lt, dk = surfaces["light"], surfaces["slate"]
        for bg in (lt["card"], lt["bg"]):
            assert _ratio(lt["ink"], bg) >= 7.0, f"{name}.light.ink failed AAA on {bg}"
            for tok in ("ink", "muted", "sublabel", "loss", "gain", "brass"):
                assert _ratio(lt[tok], bg) >= 4.5, f"{name}.light.{tok}={lt[tok]} failed AA on {bg}"
        for bg in (dk["card"], dk["bg"]):
            assert _ratio(dk["ink"], bg) >= 7.0 and _ratio(dk["climaxInk"], bg) >= 7.0
            for tok in ("ink", "climaxInk", "muted", "loss", "gain", "brass"):
                assert _ratio(dk[tok], bg) >= 4.5, f"{name}.slate.{tok}={dk[tok]} failed AA on {bg}"

    script = json.loads(FIXTURE_SCRIPT.read_text(encoding="utf-8"))
    script["preset"] = "cartography"
    words, t = [], 50.0
    for st in script["stages"]:
        for b in st["beats"]:
            words.append({"beat_id": b["beat_id"], "start_ms": t, "onset_ms": t, "end_ms": t + 900.0})
            t += 1200.0
    safe = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
    direction = compile_direction(script, {"duration_ms": t + 400.0, "words": words}, safe)
    assert direction["preset"] == "cartography"


def test_tactile_cards_editorial_annotations_calm_wipe_and_drop_physics() -> None:
    js = r"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/theme.js');
    require('./web/ae_props_desk.js');
    require('./web/verbs.js');
    require('./web/actors.js');
    require('./web/actors_physical.js');
    require('./web/kinetic_widgets.js');

    const ops = { shadows: [], rects: [], grads: 0, lines: 0 };
    const ctx = {
      fillStyle: '', strokeStyle: '', lineWidth: 1, lineCap: 'butt', lineJoin: 'miter',
      shadowColor: '', shadowBlur: 0, shadowOffsetX: 0, shadowOffsetY: 0,
      save() {}, restore() {}, translate() {}, rotate() {}, scale() {},
      beginPath() {}, closePath() {}, moveTo() {}, arcTo() {},
      lineTo() { ops.lines++; },
      fill() { if (this.shadowColor) ops.shadows.push(this.shadowColor); },
      stroke() {},
      fillRect(x, y, w, h) { ops.rects.push({ x, y, w, h, c: this.fillStyle }); },
      createRadialGradient() { ops.grads++; return { addColorStop() {} }; },
    };
    window.AEProps.drawPaperCard(ctx, 100, 200, 480, 320, { isSlate: false, serrated: true, topBarColor: '#161F30' });
    const rect = { x: 100, y: 400, w: 500, h: 300, cx: 350, cy: 550 };
    for (const style of ['ruled_box', 'redact', 'burn']) {
      window.GrammarPhysicalActors.drawInkAnnotation(ctx, { type: 'stat_plate' }, rect, { annotations: [{ spec: { style }, prog: 0.6 }] }, false);
    }
    const mid = window.GrammarVerbs.defaultState();
    window.GrammarVerbs.evalVerbNode(mid, { verb: 'drop_settle', distance_px: 120, dur_f: 18 }, 2);
    const done = window.GrammarVerbs.defaultState();
    window.GrammarVerbs.evalVerbNode(done, { verb: 'drop_settle', distance_px: 120, dur_f: 18 }, 40);
    const cap = window.KineticWidgets.renderCenteredCaptions({
      words: [{ display: 'Pay', start_ms: 0, end_ms: 300 }, { display: 'five', start_ms: 300, end_ms: 600 }],
    }, 1, 30, false);
    console.log(JSON.stringify({ ops, midScale: mid.scale, midRot: mid.rot, doneScale: done.scale, doneRot: done.rot, cap }));
    """
    res = json.loads(subprocess.check_output(["node", "-e", js], cwd=ROOT, text=True))
    assert any("72,46,24" in s for s in res["ops"]["shadows"])
    assert res["ops"]["lines"] >= 20  # serrated receipt teeth + ruled_box segments
    assert res["ops"]["grads"] >= 1   # match-burn glowing ember gradient
    assert res["midScale"] > 1.01 and res["midRot"] < 0
    assert res["doneScale"] == 1 and res["doneRot"] == 0
    assert "--wipe:" in res["cap"] and "transform:scale(" not in res["cap"]


def test_number_read_music_dip_and_33_cube_lut_default(tmp_path: Path) -> None:
    from scripts.voice_dsp import apply_number_read_dip

    sr = 48000
    bed = np.full((sr * 4, 2), 0.25, dtype=np.float32)
    words_doc = {
        "words": [
            {"display": "Airlines", "start_ms": 200.0, "end_ms": 700.0},
            {"display": "fifty", "start_ms": 1500.0, "end_ms": 2100.0},
            {"display": "percent", "start_ms": 2100.0, "end_ms": 2600.0},
            {"display": "margin", "start_ms": 3000.0, "end_ms": 3600.0},
        ]
    }
    dipped = apply_number_read_dip(bed, words_doc, sr=sr, dip_db=-6.5)
    prose_rms = float(np.sqrt(np.mean(dipped[int(0.3 * sr) : int(0.6 * sr)] ** 2)))
    num_rms = float(np.sqrt(np.mean(dipped[int(1.7 * sr) : int(2.4 * sr)] ** 2)))
    assert abs(prose_rms - 0.25) < 0.005
    assert num_rms < prose_rms * 0.52  # ~-6.5 dB attenuation (0.473x)

    lut33 = write_series_lut(tmp_path / "day33.cube", noir=False)
    assert len(lut33.read_text(encoding="utf-8").splitlines()) == 2 + 33**3


def test_wave2_filmic_halation_split_wipe_story_light_noir_floor_and_ash_burn(tmp_path: Path) -> None:
    day = write_series_lut(tmp_path / "day.cube", noir=False, size=17)
    noir = write_series_lut(tmp_path / "noir.cube", noir=True, size=17)
    fc_day = build_grade_filter({"stages": [{"stage_id": "S1", "world": "daylight", "start_frame": 0, "end_frame": 30}]}, day, noir)
    assert "gblur=sigma=20" in fc_day and "blend=all_mode=screen:all_opacity=0.16" in fc_day and "curves=master=" in fc_day
    out_mp4 = tmp_path / "film_day.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=128x128:rate=30:duration=1",
         "-filter_complex", fc_day, "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(out_mp4)],
        check=True,
    )
    assert out_mp4.exists() and out_mp4.stat().st_size > 1000

    js = r"""
    global.window = global;
    require('./web/ae_core.js'); require('./web/theme.js'); require('./web/layouts.js');
    require('./web/verbs.js'); require('./web/actors_physical.js');
    const GS = require('./web/camera.js'), A = window.AECore;
    let clips = 0, storyCalls = 0, wipes = 0, bgWorlds = [], noirGrads = 0;
    A.drawDraftingPaper = (_c, _f, _cm, w) => bgWorlds.push(w);
    A.drawSlateStudio = () => bgWorlds.push('slate');
    A.drawStudioHorizon = () => {};
    const origClip = A.clipWipeRegion, origStory = A.drawStoryLight, origWipe = A.drawDiagonalWipe;
    A.clipWipeRegion = (ctx, p, inc) => { clips++; origClip(ctx, p, inc); };
    A.drawStoryLight = (ctx, k) => { storyCalls++; origStory(ctx, k); };
    A.drawDiagonalWipe = (ctx, p, a, b) => { wipes++; origWipe(ctx, p, a, b); };
    window.GrammarActors = { renderActor() {} };

    const ops = { rects: 0, lines: 0, grads: 0 };
    const ctx = {
      globalAlpha: 1, globalCompositeOperation: 'source-over', fillStyle: '', strokeStyle: '', lineWidth: 1, lineCap: 'butt', lineJoin: 'miter',
      save() {}, restore() {}, translate() {}, rotate() {}, scale() {},
      beginPath() {}, closePath() {}, moveTo() {}, lineTo() { ops.lines++; }, rect() {}, clip() {}, fill() {}, stroke() {},
      fillRect() { ops.rects++; },
      createRadialGradient() { ops.grads++; noirGrads++; return { addColorStop() {} }; },
      createPattern() { return {}; },
    };
    const s1 = { stage_id: 'S1', world: 'paper', start_frame: 0, end_frame: 90, camera_transition: 'cold_open',
      scene_graph: { layout: 'solo_center', actors: [{ id: 'a1', type: 'stat_plate', slot: 'primary' }] },
      beats: [{ beat_id: 'B01', start_frame: 0, end_frame: 90 }] };
    const s2 = { stage_id: 'S2', world: 'slate', start_frame: 90, end_frame: 180, camera_transition: 'hard_ink_cut',
      scene_graph: { layout: 'solo_center', actors: [{ id: 'a2', type: 'stat_plate', slot: 'primary' }] },
      beats: [{ beat_id: 'B02', start_frame: 90, end_frame: 180 }] };
    // Mid-wipe frame (cut + 1f): both paper (outgoing) & slate (incoming) render under 2 diagonal clips + storyLight
    GS.renderStage(ctx, s2, 91, { stages: [s1, s2], fps: 30 });
    // Pre-cut storyLight frame (cut - 10f)
    GS.renderStage(ctx, s1, 80, { stages: [s1, s2], fps: 30 });
    // Noir lamp-pool floor inside applyPrintCraftPass
    noirGrads = 0;
    global.document = { createElement: () => ({ width: 0, height: 0, getContext: () => ({ createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }), putImageData() {} }) }) };
    A.applyPrintCraftPass(ctx, 10, { x: 0, y: 0, zoom: 1, rot: 0 }, true);
    const burnStart = { ...ops };
    window.GrammarPhysicalActors.drawInkAnnotation(ctx, { type: 'stat_plate' }, { x: 100, y: 400, w: 500, h: 300, cx: 350, cy: 550 }, { annotations: [{ spec: { style: 'burn' }, prog: 0.65 }] }, false);
    console.log(JSON.stringify({
      clips, storyCalls, wipes, bgWorlds, noirGrads,
      burnLines: ops.lines - burnStart.lines, burnRects: ops.rects - burnStart.rects, burnGrads: ops.grads - burnStart.grads,
    }));
    """
    res = json.loads(subprocess.check_output(["node", "-e", js], cwd=ROOT, text=True))
    assert res["clips"] == 2 and res["wipes"] == 1
    assert "paper" in res["bgWorlds"] and "slate" in res["bgWorlds"]
    assert res["storyCalls"] >= 2 and res["noirGrads"] >= 1
    assert res["burnLines"] >= 6 and res["burnRects"] >= 20 and res["burnGrads"] >= 1


