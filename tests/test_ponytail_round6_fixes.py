#!/usr/bin/env python3
"""Focused regression tests for Ponytail repo audit round 6 fixes (#1-#14)."""
from __future__ import annotations

import asyncio
import copy
import json
import subprocess
import sys
import types
from contextlib import nullcontext
from pathlib import Path

import numpy as np
import pytest

import modal_app
import scripts.align_onset as ao
import scripts.audio as audio_mod
import scripts.prop_gen as prop_gen
import scripts.qa as qa_mod
import scripts.render as render_mod
import scripts.render_worker as rw
from scripts.direct import compile_direction
from scripts.validate import validate_script
from scripts.vo_assemble import assemble_vo_stem, split_loop_utterance

ROOT = Path(__file__).resolve().parent.parent
EP6_PATH = ROOT / "episodes/ep006_airline_miles_bank/1_script.json"
SAFE_ZONES = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))


def _load_ep6() -> dict:
    return json.loads(EP6_PATH.read_text(encoding="utf-8"))


def _run_node(js_code: str) -> dict:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


def test_render_worker_broken_pipe_surfaces_ffmpeg_stderr(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """#1 + #11: Early FFmpeg exit must raise RuntimeError with FFmpeg stderr, not BrokenPipeError from finally."""
    real_popen = subprocess.Popen

    def _fake_popen(_cmd, stdin=None, stderr=None, **_kw):
        return real_popen(
            [sys.executable, "-c", "import sys; sys.stderr.write('SYNTH_FFMPEG_ERR\\n'); sys.stderr.flush(); sys.exit(1)"],
            stdin=stdin,
            stderr=stderr,
        )

    class _FakePage:
        def on(self, *_a):
            pass

        async def goto(self, *_a, **_kw):
            pass

        async def evaluate(self, *_a, **_kw):
            return []

        async def screenshot(self, **_kw):
            return b"J" * 262144

        async def close(self):
            pass

    class _FakeCtx:
        async def new_page(self):
            return _FakePage()

    class _FakeBrowser:
        async def new_context(self, **_kw):
            return _FakeCtx()

        async def close(self):
            pass

    class _FakePW:
        async def __aenter__(self):
            return types.SimpleNamespace(chromium=types.SimpleNamespace(launch=self._launch))

        async def __aexit__(self, *_a):
            return False

        async def _launch(self, **_kw):
            return _FakeBrowser()

    pw_mod = types.ModuleType("playwright")
    pw_async = types.ModuleType("playwright.async_api")
    pw_async.async_playwright = lambda: _FakePW()
    monkeypatch.setitem(sys.modules, "playwright", pw_mod)
    monkeypatch.setitem(sys.modules, "playwright.async_api", pw_async)
    monkeypatch.setattr(rw.subprocess, "Popen", _fake_popen)

    direction = {"fps": 30, "total_frames": 25, "stages": [{"stage_id": "S1", "world": "daylight", "start_frame": 0, "end_frame": 25, "beats": []}]}
    with pytest.raises(RuntimeError, match="SYNTH_FFMPEG_ERR"):
        asyncio.run(rw.render_all_assets_async(direction, {}, b"RIFF", tmp_path, num_tabs=1))


def test_stage0_validate_catches_static_choreography_prop_style_and_emdash_loop(tmp_path: Path) -> None:
    """#5, #13, #14: Stage 0 catches bad slots/beat-IDs/overlaps & bad prop_style, and allows em-dash loop splits."""
    hist = tmp_path / "empty.jsonl"
    sc = _load_ep6()
    sc["episode_id"] = "ep006_round6_val"

    # #5 static choreography checks run in Stage 0 validate_script
    bad_slot = copy.deepcopy(sc)
    bad_slot["stages"][1]["scene_graph"]["actors"][0]["slot"] = "left"
    with pytest.raises(ValueError, match="invalid slot 'left'"):
        validate_script(bad_slot, history_path=hist)

    bad_beat = copy.deepcopy(sc)
    bad_beat["stages"][2]["scene_graph"]["actors"][1]["enter_beat"] = "B01"
    with pytest.raises(ValueError, match="unknown or cross-stage beat_id 'B01'"):
        validate_script(bad_beat, history_path=hist)

    bad_ov = copy.deepcopy(sc)
    bad_ov["stages"][3]["scene_graph"]["actors"][1]["slot"] = "left"
    with pytest.raises(ValueError, match="slot overlap"):
        validate_script(bad_ov, history_path=hist)

    # #14 invalid prop_style rejected in Stage 0
    bad_style = copy.deepcopy(sc)
    bad_style["prop_style"] = "pen-hatch"
    with pytest.raises(ValueError, match="Invalid prop_style"):
        validate_script(bad_style, history_path=hist)

    # #13 em-dash after split_after_word passes validate_script and splits proportionally in vo_assemble
    em_sc = copy.deepcopy(sc)
    em_sc["loop_bridge"]["full_sentence"] = "Which is why airlines fly jets\u2014they are really banks with wings."
    assert validate_script(em_sc, history_path=hist)["status"] == "PASS"
    c_wav, o_wav, _ = split_loop_utterance(np.ones(48000, dtype=np.float32) * 0.1, em_sc["loop_bridge"]["full_sentence"], "jets")
    assert len(c_wav) > 0 and len(o_wav) > 0 and abs(len(c_wav) / 48000.0 - 6 / 12) < 0.08


def test_direct_rejects_missing_spoken_beat_and_flat_pacing_cli(tmp_path: Path) -> None:
    """#3 & #9: direct.py rejects spoken beats missing from 2_words.json and fails CLI on flat pacing (< 0.45s)."""
    sc = _load_ep6()
    sc["episode_id"] = "ep006_round6_direct"
    hist = tmp_path / "empty.jsonl"

    words, t = [], 60.0
    for st in sc["stages"]:
        for bt in st["beats"]:
            words.append({"beat_id": bt["beat_id"], "start_ms": t, "onset_ms": t, "end_ms": t + 1400.0})
            t += 1600.0

    # #3: drop spoken beat B06 -> must raise ValueError instead of silent 300ms hold
    missing_b06 = [w for w in words if w["beat_id"] != "B06"]
    with pytest.raises(ValueError, match=r"S2\.B06: missing aligned words"):
        compile_direction(sc, {"duration_ms": t + 400.0, "words": missing_b06}, SAFE_ZONES, history_path=hist)

    # #9: uniform beat lengths (stdev ~ 0.0s < 0.45s) fail CLI without writing 3_direction.json
    ep_dir = tmp_path / "ep_flat"
    ep_dir.mkdir()
    sp, wp, dp = ep_dir / "1_script.json", ep_dir / "2_words.json", ep_dir / "3_direction.json"
    sp.write_text(json.dumps(sc), encoding="utf-8")
    wp.write_text(json.dumps({"duration_ms": t + 400.0, "words": words}), encoding="utf-8")
    proc = subprocess.run([sys.executable, "-m", "scripts.direct", str(sp)], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode != 0 and "beat_interval_stdev_s" in (proc.stdout + proc.stderr)
    assert not dp.exists()


def test_pronounce_align_text_flows_to_forced_aligner(monkeypatch: pytest.MonkeyPatch) -> None:
    """#4: voice.pronounce emits align_text so wav2vec2 aligns spoken multi-word expansions."""
    sc = {
        "voice": {"pronounce": {"$400k": "four hundred thousand dollars"}},
        "stages": [{"beats": [{"beat_id": "B01", "text": "Your $400k vanishes."}]}],
    }
    _, entries, _, _ = assemble_vo_stem(sc, lambda _t, _a, _i=0: (np.zeros(24000, dtype=np.float32), 24000))
    assert entries[1]["text"] == "$400k" and entries[1]["align_text"] == "four hundred thousand dollars"

    vocab = {ch: i + 1 for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ'")} | {"|": 28}
    proc_stub = types.SimpleNamespace(tokenizer=types.SimpleNamespace(get_vocab=lambda: vocab, pad_token_id=0))
    seen_targets: list[list[int]] = []

    class _FT:
        def __init__(self, arr: np.ndarray) -> None:
            self._a = arr
        unsqueeze = to = cpu = exp = lambda self, *_a: self
        def size(self, dim: int) -> int:
            return self._a.shape[dim]
        def __getitem__(self, idx: int):
            return _FT(self._a[idx])

    torch_mod = types.ModuleType("torch")
    torch_mod.int32 = "int32"
    torch_mod.from_numpy = _FT
    torch_mod.inference_mode = nullcontext
    torch_mod.log_softmax = lambda x, dim=-1: x
    torch_mod.tensor = lambda data, dtype=None: _FT(np.asarray(data))

    def _fa(_em, targets, blank=0):
        seen_targets.append(targets._a[0].tolist())
        return targets._a, _FT(np.ones_like(targets._a, dtype=np.float32))

    ta_mod = types.ModuleType("torchaudio")
    ta_mod.functional = types.SimpleNamespace(
        resample=lambda w, s0, s1: w,
        forced_align=_fa,
        merge_tokens=lambda toks, _sc, blank=0: [types.SimpleNamespace(token=int(t), start=i, end=i + 1, score=0.9) for i, t in enumerate(toks)],
    )
    monkeypatch.setitem(sys.modules, "torch", torch_mod)
    monkeypatch.setitem(sys.modules, "torchaudio", ta_mod)
    monkeypatch.setattr(ao, "_load_wav2vec2", lambda _d, _c: (proc_stub, lambda _x: types.SimpleNamespace(logits=_FT(np.zeros((1, 200, 30), dtype=np.float32)))))

    aligned, _ = ao.align_wav2vec2_and_snap(np.zeros(16000, dtype=np.float32), 16000, entries)
    assert [w["display"] for w in aligned] == ["Your", "$400k", "vanishes"]
    rev = {v: k for k, v in vocab.items()}
    decoded = "".join(rev[i] for i in seen_targets[0])
    assert "FOUR|HUNDRED|THOUSAND|DOLLARS" in decoded and "FOURZEROZEROK" not in decoded


def test_pinned_ffmpeg_checksum_and_prop_gen_single_cost_source() -> None:
    """#8 & #10: modal_app pins non-floating FFmpeg URL + SHA-256; prop_gen drops duplicate L40S_RATE_PER_SEC."""
    assert "/latest/" not in modal_app.STATIC_FFMPEG_URL
    assert len(modal_app.STATIC_FFMPEG_SHA256) == 64
    assert f"echo '{modal_app.STATIC_FFMPEG_SHA256}  /tmp/ffmpeg.tar.xz' | sha256sum -c -" in modal_app._STATIC_FFMPEG_CMD
    assert not hasattr(prop_gen, "L40S_RATE_PER_SEC")


def test_dispatchers_audio_render_qa_write_artifacts_and_exit_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """#11: Offline contract tests for run_modal_audio, run_render, and run_qa (exit 1 on FAIL)."""
    ep_dir = tmp_path / "ep_disp"
    ep_dir.mkdir()
    sc = _load_ep6()
    sc["props"] = []
    sc["pacing_version"] = "v5.3"
    sc["episode_id"] = "ep004_disp_test"
    sp = ep_dir / "1_script.json"
    sp.write_text(json.dumps(sc), encoding="utf-8")

    class _AppCtx:
        def __enter__(self):
            return self
        def __exit__(self, *_a):
            return False

    monkeypatch.setattr(modal_app.app, "run", lambda: _AppCtx())
    monkeypatch.setattr(audio_mod, "validate_script", lambda *_a, **_kw: {"status": "PASS"})
    monkeypatch.setattr(render_mod, "validate_script", lambda *_a, **_kw: {"status": "PASS"})
    monkeypatch.setattr(audio_mod, "run_billed_modal", lambda st, tier, est, ep, fn, **kw: (fn(), {"cost_usd": 0.005}))
    monkeypatch.setattr(render_mod, "run_billed_modal", lambda st, tier, est, ep, fn, **kw: (fn(), {"cost_usd": 0.004}))
    monkeypatch.setattr(qa_mod, "run_billed_modal", lambda st, tier, est, ep, fn, **kw: (fn(), {"cost_usd": 0.002}))

    monkeypatch.setattr(modal_app, "synthesize_qwen3_t4", types.SimpleNamespace(remote=lambda s, speakers: {
        "total_s": 12.0,
        "candidates": {"ryan": {
            "engine": "qwen3_custom", "speaker": "ryan", "vo_dry_wav_bytes": b"VO",
            "duration_ms": 1000.0, "loop_seam_delta_db": -60.0, "twist_silence_window_ms": None,
            "align_meta": {}, "words": [],
        }},
    }))
    a_out = audio_mod.run_modal_audio(sp)
    assert a_out["status"] == "OK" and (ep_dir / "2_vo_dry.wav").read_bytes() == b"VO" and (ep_dir / "2_words.json").exists()

    (ep_dir / "2_audio.wav").write_bytes(b"AUD")
    (ep_dir / "3_direction.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(modal_app, "render_episode_cpu", types.SimpleNamespace(remote=lambda d, s, a, render_carousel=False: {
        "video_bytes": b"MP4", "cover_bytes": b"PNG", "hud_audit": {"frames_checked": 2, "max_overflow_px": 0},
        "carousel_slides": {"4_carousel_01.png": b"SL1"} if render_carousel else {}, "total_frames": 30, "elapsed_s": 8.0,
    }))
    r_out = render_mod.run_render(sp, carousel=True)
    assert r_out["carousel_files"] == ["4_carousel_01.png"] and (ep_dir / "4_video.mp4").read_bytes() == b"MP4"

    monkeypatch.setattr(modal_app, "qa_episode_cpu", types.SimpleNamespace(remote=lambda *a, **kw: {"status": "FAIL", "elapsed_s": 5.0, "gates": {}}))
    monkeypatch.setattr(sys, "argv", ["qa.py", str(sp)])
    assert qa_mod.main() == 1 and json.loads((ep_dir / "5_qa.json").read_text())["status"] == "FAIL"


def test_js_kicker_pull_quote_stat_plate_and_shared_aecore_easing() -> None:
    """#2, #6, #7, #12: No kicker/headline, pull_quote, or stat_plate collisions; verbs.js reuses AECore."""
    js = r"""
    global.window = global;
    const ae = require('./web/ae_core.js');
    require('./web/theme.js');
    require('./web/ae_props_desk.js');
    require('./web/layouts.js');
    const verbs = require('./web/verbs.js');
    require('./web/actors.js');
    require('./web/actors_cinema.js');

    function mkCtx() {
      let tx = 0, ty = 0; const st = [];
      return {
        font: '', fillStyle: '', strokeStyle: '', lineWidth: 1, globalAlpha: 1, textAlign: 'left', textBaseline: 'alphabetic',
        save() { st.push([tx, ty]); }, restore() { [tx, ty] = st.pop(); },
        translate(x, y) { tx += x; ty += y; }, scale() {}, rotate() {},
        getTransform() { return { a: 1, b: 0, c: 0, d: 1, e: tx, f: ty }; },
        beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, arc() {}, arcTo() {},
        rect() {}, clip() {}, fill() {}, stroke() {}, fillRect() {}, setLineDash() {},
        measureText(s) { const m = String(this.font).match(/(\d+(?:\.\d+)?)px/); return { width: String(s).length * (m ? parseFloat(m[1]) : 20) * 0.55 }; },
        fillText() {},
      };
    }

    // #2 kinetic_intercut kicker clears line 1 on 2-line and 3-line headlines
    const rFull = window.GrammarLayouts.solveLayout('solo_center', [{ slot: 'full' }]).full;
    const gaps = [];
    for (const hl of ['Banks With\nWings.', 'Recall\nUnlocks\nThe File.']) {
      window.__CANVAS_HUD_BOXES__ = [];
      window.GrammarCinemaActors.drawKineticIntercut(mkCtx(), { id: 'k', type: 'kinetic_intercut', enter_beat: 'B1', kicker: 'KICKER', headline: hl }, rFull, { beats: [{ beat_id: 'B1', start_frame: 0 }] }, 20);
      gaps.push(window.__CANVAS_HUD_BOXES__[1].top - window.__CANVAS_HUD_BOXES__[0].bottom);
    }

    // #6 pull_quote in stack_tb.top clears both eyebrow and citation
    const rTop = window.GrammarLayouts.solveLayout('stack_tb', [{ slot: 'top' }, { slot: 'bottom' }]).top;
    window.__CANVAS_HUD_BOXES__ = [];
    window.GrammarActors.renderActor(mkCtx(), {
      id: 'q', type: 'pull_quote', slot: 'top', framed: false, eyebrow: 'AUDIT',
      quote: 'Every airline loyalty program quietly makes ten times more than flying planes', citation: 'SEC 10-K',
    }, rTop, {}, { dx: 0, dy: 0, scale: 1, alpha: 1, clipProg: 1, traceProg: 1 }, 30, false, { scene_graph: { layout: 'stack_tb' } });
    const qb = window.__CANVAS_HUD_BOXES__;
    const pqEyebrowGap = qb[1].top - qb[0].bottom;
    const pqCitationGap = qb[qb.length - 1].top - qb[qb.length - 2].bottom;

    // #7 compact header stat_plate sublabel clears stamp
    const rHdr = window.GrammarLayouts.solveLayout('solo_center', [{ slot: 'header' }, { slot: 'primary' }]).header;
    window.__CANVAS_HUD_BOXES__ = [];
    window.GrammarActors.drawStatPlate(mkCtx(), { id: 'h', type: 'stat_plate', slot: 'header', eyebrow: 'FEES', value: '5%', sublabel: 'ANNUAL', stamp: 'VERIFIED' }, rHdr, { stampProg: 1 }, false, { beats: [] }, 20);
    const sb = window.__CANVAS_HUD_BOXES__;
    const spGap = sb[3].top - sb[2].bottom;

    // #12 ae_core module.exports works and verbs.js shares it
    const aeExported = typeof ae.dampedSpring === 'function' && typeof verbs.evalVerbNode === 'function';
    console.log(JSON.stringify({ gaps, pqEyebrowGap, pqCitationGap, spGap, aeExported }));
    """
    res = _run_node(js)
    assert all(g >= 8 for g in res["gaps"]), res
    assert res["pqEyebrowGap"] >= 0 and res["pqCitationGap"] >= 0, res
    assert res["spGap"] >= 4, res
    assert res["aeExported"] is True
