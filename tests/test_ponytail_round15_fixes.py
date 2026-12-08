#!/usr/bin/env python3
"""Regression proofs for Ponytail Prime Goldfish + Breaker Round 15 fixes."""
from __future__ import annotations

import asyncio
import copy
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

from scripts.budget import check_budget_before_dispatch, save_budget
from scripts.direct import compile_direction
from scripts.ffmpeg_metrics import audit_cut_and_tail_frames
import scripts.render_worker as rw

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_SCRIPT = ROOT / "tests/fixture_script.json"
SAFE_ZONES = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))


def test_ci_budget_run_attempt_and_props_cache_key_and_budget_atomic_clamp(tmp_path: Path) -> None:
    yml = (ROOT / ".github/workflows/render_episode.yml").read_text(encoding="utf-8")
    assert yml.count("reel-maker-budget-${{ github.run_id }}-${{ github.run_attempt }}") == 2
    assert yml.count("hashFiles(format('episodes/{0}/1_script.json', inputs.episode_id), 'scripts/prop_gen.py')") == 2

    bp = tmp_path / "budget.json"
    save_budget({"schema": "reel-maker/budget-v1", "soft_halt_usd": 20.0, "monthly_free_ceiling_usd": 30.0,
                 "rates_per_sec_usd": {"cpu_4c_8g": 0.0001}, "months": {}}, bp)
    chk = check_budget_before_dispatch("cpu_4c_8g", -500.0, path=bp, month="2026-12")
    assert chk["estimated_usd"] == 0.0 and chk["projected_usd"] == 0.0


def test_direct_forwards_beat_light_shift() -> None:
    sc = json.loads(FIXTURE_SCRIPT.read_text(encoding="utf-8"))
    sc["stages"][0]["beats"][0]["light_shift"] = True
    words = []
    t = 0.0
    for st in sc["stages"]:
        for bt in st["beats"]:
            for i, tok in enumerate(bt.get("text", "").split()):
                words.append({"beat_id": bt["beat_id"], "display": tok, "start_ms": t, "onset_ms": t, "end_ms": t + 120.0})
                t += 130.0
            t += float(bt.get("hold_ms", 0)) + 100.0
    direction = compile_direction(sc, {"duration_ms": t + 200.0, "words": words}, SAFE_ZONES)
    assert direction["stages"][0]["beats"][0].get("light_shift") is True


def test_gate5_tail_frame_catches_3_black_eof_frames(tmp_path: Path) -> None:
    vid = tmp_path / "black_tail.mp4"
    # 27 bright frames (0.9s @ 30fps) + 3 solid black tail frames (0.1s @ 30fps): true final frame is blank!
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=0.9",
            "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30:d=0.1",
            "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(vid),
        ],
        check=True,
    )
    res = audit_cut_and_tail_frames(vid, {"total_frames": 30, "stages": [{"stage_id": "S1", "start_frame": 0}]}, tmp_path)
    assert res["final_frame_stage_std"] < 1.0 and res["final_frame_non_blank"] is False


def test_carousel_noir_slides_use_noir_lut_not_day_lut(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    luts_used: list[str] = []

    class _FakePage:
        def __init__(self) -> None:
            self._world_slate = False
        def on(self, *_a, **_kw) -> None: pass
        async def goto(self, *_a, **_kw) -> None: pass
        async def close(self) -> None: pass
        async def evaluate(self, expr: str, arg=None):
            if "renderCarouselSlide" in expr and isinstance(arg, dict):
                self._world_slate = arg.get("kind") == "dossier_stamp" or arg.get("ref") == "S2"
            if "world-slate" in expr:
                return self._world_slate
            return []
        async def screenshot(self, **_kw) -> bytes:
            return b"\x89PNGFAKE"

    class _FakeCtx:
        async def new_page(self): return _FakePage()

    class _FakeBrowser:
        async def new_context(self, **_kw): return _FakeCtx()
        async def new_page(self, **_kw): return _FakePage()
        async def close(self) -> None: pass

    class _FakePW:
        async def __aenter__(self): return types.SimpleNamespace(chromium=types.SimpleNamespace(launch=self._launch))
        async def __aexit__(self, *_a): return False
        async def _launch(self, **_kw): return _FakeBrowser()

    pw_mod, pw_async = types.ModuleType("playwright"), types.ModuleType("playwright.async_api")
    pw_async.async_playwright = lambda: _FakePW()
    monkeypatch.setitem(sys.modules, "playwright", pw_mod)
    monkeypatch.setitem(sys.modules, "playwright.async_api", pw_async)

    class _Sink:
        closed = False
        def write(self, data: bytes) -> int: return len(data)
        def close(self) -> None: self.closed = True

    def _fake_popen(cmd, **_kw):
        Path(cmd[-1]).write_bytes(b"MP4")
        return types.SimpleNamespace(stdin=_Sink(), poll=lambda: 0, wait=lambda timeout=None: 0, terminate=lambda: None)

    monkeypatch.setattr(rw.subprocess, "Popen", _fake_popen)
    monkeypatch.setattr(rw, "apply_lut_png_bytes", lambda b, p, **_kw: (luts_used.append(p.name) or b))

    direction = {
        "fps": 30, "total_frames": 2, "cover": {"world": "daylight"},
        "stages": [
            {"stage_id": "S1", "world": "daylight", "start_frame": 0, "end_frame": 1, "beats": [{"beat_id": "B01", "start_frame": 0, "end_frame": 1}]},
            {"stage_id": "S2", "world": "slate", "start_frame": 1, "end_frame": 2, "beats": [{"beat_id": "B02", "start_frame": 1, "end_frame": 2}]},
        ],
        "carousel": {"slides": [{"kind": "cover"}, {"kind": "stage", "ref": "S2"}, {"kind": "dossier_stamp"}]},
    }
    asyncio.run(rw.render_all_assets_async(direction, {}, b"WAV", tmp_path, render_carousel=True, num_tabs=1))
    # [cover, slide1(cover/day), slide2(S2/noir), slide3(dossier_stamp/noir)]
    assert luts_used == ["day.cube", "day.cube", "noir.cube", "noir.cube"]


def test_js_round15_intercut_rel0_no_double_zoom_compact_break_and_caption_numbers() -> None:
    js = r"""
    global.window = global;
    ['ae_core','theme','ae_props_desk','ae_props_hybrid','layouts','verbs','actors_cinema','actors_charts','actors_physical','actors','camera','kinetic_widgets'].forEach((m) => require(`./web/${m}.js`));
    const KW = window.KineticWidgets, GA = window.GrammarActors, CA = window.GrammarCinemaActors, GS = require('./web/camera.js');

    // 1. Caption count+denomination safety & unhyphenated 2000s years
    const fmt = (s) => KW.formatDisplayWords(s.split(' ').map((d, i) => ({ display: d, start_ms: i * 100, end_ms: (i + 1) * 100 }))).map((w) => w.display).join(' ');
    const caps = {
      bills: fmt('two fifty dollar bills'),
      bill: fmt('one twenty dollar bill'),
      fees: fmt('three twenty dollar fees'),
      loan: fmt('one forty-eight month loan'),
      y2000: fmt('In two thousand, research proved'),
      y2026: fmt('In two thousand twenty-six, sales grew'),
      c180: fmt('One eighty listed online.'),
      c225: fmt('Two twenty-five at checkout.'),
    };

    // 2. kinetic_intercut & thesis_plaque non-blank at rel == 0
    function mkSpyCtx() {
      let visibleOps = 0, curScale = 1, maxImgScale = 1;
      const stack = [], texts = [];
      return {
        globalAlpha: 1, fillStyle: '', strokeStyle: '', lineWidth: 1, font: '', textAlign: 'left', textBaseline: 'alphabetic',
        save() { stack.push([this.globalAlpha, curScale]); },
        restore() { [this.globalAlpha, curScale] = stack.pop(); },
        translate() {}, rotate() {}, scale(sx) { curScale *= sx; },
        beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, rect() {}, arc() {}, arcTo() {}, ellipse() {}, quadraticCurveTo() {}, clip() {},
        setLineDash() {}, createRadialGradient() { return { addColorStop() {} }; }, createLinearGradient() { return { addColorStop() {} }; },
        measureText: (s) => ({ width: String(s).length * 10 }),
        fill() { if (this.globalAlpha > 0.05) visibleOps++; },
        stroke() { if (this.globalAlpha > 0.05) visibleOps++; },
        fillRect() { if (this.globalAlpha > 0.05) visibleOps++; },
        fillText(t, x, y) { if (this.globalAlpha > 0.05) visibleOps++; texts.push({ t, y }); },
        drawImage() { if (curScale > maxImgScale) maxImgScale = curScale; },
        stats: () => ({ visibleOps, maxImgScale, texts }),
      };
    }
    const cInt = mkSpyCtx(), cPlq = mkSpyCtx();
    const st0 = { stage_id: 'S2', start_frame: 90, end_frame: 150, beats: [{ beat_id: 'B1', start_frame: 90, end_frame: 150 }] };
    CA.drawKineticIntercut(cInt, { id: 'ki', enter_beat: 'B1', kicker: 'ALERT', headline: 'THE TRAP' }, { x: 64, y: 378, w: 824, h: 828, cx: 476, cy: 792 }, st0, 90);
    CA.drawThesisPlaque(cPlq, { id: 'tp', enter_beat: 'B1', quote: 'Read the bill.' }, { x: 64, y: 378, w: 824, h: 828, cx: 476, cy: 792 }, st0, 90, false);

    // 3. No scale^2 double-zoom on gouache_prop targeted by camera_cue
    global.Image = class { set src(_) { this.naturalWidth = 200; this.naturalHeight = 200; this.onload && this.onload(); } };
    window.AEHybridProps.preloadProps({ box: 'data:image/png;base64,AA==' });
    const cZoom = mkSpyCtx();
    const stZoom = {
      stage_id: 'S1', world: 'daylight', start_frame: 0, end_frame: 60, camera_transition: 'cold_open',
      scene_graph: {
        layout: 'split_lr',
        actors: [
          { id: 'p1', type: 'gouache_prop', slot: 'left', prop_key: 'box' },
          { id: 'p2', type: 'stat_plate', slot: 'right', enter_beat: 'B2', value: '$50' },
        ],
      },
      beats: [
        { beat_id: 'B1', start_frame: 0, end_frame: 30, camera_cue: { op: 'zoom_in', target: 'p1', scale: 1.16, dur_f: 10 } },
        { beat_id: 'B2', start_frame: 30, end_frame: 60 },
      ],
    };
    GS.renderStage(cZoom, stZoom, 15, { stages: [stZoom], fps: 30 });

    // 4. stat_plate compactBreak (h=312) keeps stamp & sublabel strictly above breakdown labels
    const cPlate = mkSpyCtx();
    GA.drawStatPlate(cPlate, {
      eyebrow: 'TOTAL', value: '$45', sublabel: 'PER YEAR', stamp: 'EXPOSED',
      breakdown: [{ label: 'FEE', value: '$30' }, { label: 'TAX', value: '$15' }],
    }, { x: 64, y: 720, w: 824, h: 312, cx: 476, cy: 876 }, { stampProg: 1, shakeRel: 99 }, false, st0, 100);

    console.log(JSON.stringify({
      caps,
      intercutOps: cInt.stats().visibleOps,
      plaqueOps: cPlq.stats().visibleOps,
      maxImgScale: cZoom.stats().maxImgScale,
      plateTexts: cPlate.stats().texts,
    }));
    """
    res = json.loads(subprocess.check_output(["node", "-e", js], cwd=ROOT, text=True))
    assert res["caps"] == {
        "bills": "two $50 bills",
        "bill": "one $20 bill",
        "fees": "three $20 fees",
        "loan": "one 48-mo loan",
        "y2000": "In 2000, research proved",
        "y2026": "In 2026, sales grew",
        "c180": "180 listed online.",
        "c225": "225 at checkout.",
    }
    assert res["intercutOps"] >= 3 and res["plaqueOps"] >= 2
    assert res["maxImgScale"] <= 1.20
    by_txt = {t["t"]: t["y"] for t in res["plateTexts"]}
    # sublabel ('PER YEAR') must sit strictly above breakdown label ('FEE') with clear vertical margin
    assert by_txt["PER YEAR"] + 25 <= by_txt["FEE"]
