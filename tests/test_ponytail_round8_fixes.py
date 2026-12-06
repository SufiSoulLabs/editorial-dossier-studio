#!/usr/bin/env python3
"""Focused regression tests for Ponytail repo audit round 8 fixes (#1-#16)."""
from __future__ import annotations

import asyncio
from contextlib import nullcontext
import json
import subprocess
import sys
import types
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from scipy.ndimage import binary_dilation, binary_erosion

import modal_app
import scripts.budget as budget_mod
import scripts.prop_gen as prop_gen
import scripts.qa_engine as qa_engine
import scripts.render as render_mod
import scripts.render_worker as rw
import scripts.score_engine as score_mod
from scripts.align_onset import align_wav2vec2_and_snap, refine_words_with_1ms_onsets
from scripts.num_norm import normalize_tokens
from scripts.validate import validate_script
from scripts.vo_assemble import build_word_entries
from scripts.voice_dsp import apply_broadcast_voice_strip

ROOT = Path(__file__).resolve().parent.parent
EP6_PATH = ROOT / "episodes/ep006_airline_miles_bank/1_script.json"


def _run_node(js_code: str) -> dict:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


def test_voice_strip_no_loop_dip_and_monotonic_onset_snapping() -> None:
    """#2 & #5: No -6 dB edge dip across seamless loop; 1ms onset snapping stays monotonic."""
    sr = 48000
    t = np.arange(sr * 2, dtype=np.float32) / sr
    sig = (0.25 * np.sin(2.0 * np.pi * 220.0 * t)).astype(np.float32)
    out = apply_broadcast_voice_strip(np.stack([sig, sig], axis=1), sr=sr)
    mid_rms = float(np.sqrt(np.mean(out[sr // 2 : sr // 2 + 4800, 0] ** 2)))
    assert float(np.sqrt(np.mean(out[480:1440, 0] ** 2))) / mid_rms > 0.88
    assert float(np.sqrt(np.mean(out[-1440:-480, 0] ** 2))) / mid_rms > 0.88

    mono = np.zeros(sr * 2, dtype=np.float32)
    mono[int(1.012 * sr) : int(1.028 * sr)] = 0.6 * np.sin(2.0 * np.pi * 600.0 * np.arange(int(0.016 * sr)) / sr)
    coarse = [
        {"id": "w_001", "beat_id": "B01", "display": "a", "start_ms": 1000.0, "end_ms": 1030.0},
        {"id": "w_002", "beat_id": "B02", "display": "card", "start_ms": 1030.0, "end_ms": 1250.0},
    ]
    refined = refine_words_with_1ms_onsets(mono, sr, coarse)
    assert refined[1]["onset_ms"] >= refined[0]["onset_ms"]


def test_leading_decimal_trillion_anti_spoiler_and_collapsed_pronounce(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """#3, #6, #7: Leading-decimal & trillion tokens, trillion anti-spoiler, collapsed pronounce alignment."""
    assert normalize_tokens("point five percent") == ["0.5"] == normalize_tokens("0.5%")
    assert normalize_tokens("point zero five percent") == ["0.05"] == normalize_tokens("0.05%")
    assert normalize_tokens("$1.7T") == ["1700000000000"] == normalize_tokens("one point seven trillion dollars")
    assert normalize_tokens("At one point in time") == ["at", "1", "point", "in", "time"]

    sc = json.loads(EP6_PATH.read_text(encoding="utf-8"))
    sc["episode_id"] = "ep007_trillion_test"
    sc["computed_values"]["debt_t"] = "$1.7T"
    sc["stages"][2]["beats"][1]["text"] = "Student debt hit one point seven trillion dollars."
    sc["stages"][2]["scene_graph"]["actors"].append({"id": "s3_t_leak", "type": "stat_plate", "slot": "header", "eyebrow": "DEBT {debt_t}"})
    with pytest.raises(ValueError, match="Frame-0 spoiler leaks numeric punchline '\\$1\\.7T'"):
        validate_script(sc, history_path=tmp_path / "empty.jsonl")

    entries = build_word_entries("In New York today", "B01", {"New York": "NYC"})
    assert [e["text"] for e in entries] == ["In", "New", "York", "today"]
    assert entries[1]["align_text"] == "NYC" and entries[2]["align_text"] == ""

    vocab = {ch: i + 2 for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ'")}
    vocab["|"] = 1
    seen_targets: list[list[int]] = []

    class _FT:
        def __init__(self, arr: np.ndarray) -> None: self.arr = arr
        def unsqueeze(self, _d: int): return self
        def to(self, _d: str): return self
        def cpu(self): return self
        def exp(self): return self
        def size(self, dim: int) -> int: return int(self.arr.shape[dim])
        def __getitem__(self, idx): return self.arr[idx]

    torch_mod = types.ModuleType("torch")
    torch_mod.float32, torch_mod.int32, torch_mod.inference_mode = "f32", "i32", nullcontext
    torch_mod.from_numpy = lambda a: _FT(np.asarray(a))
    torch_mod.log_softmax = lambda x, dim=-1: x
    torch_mod.tensor = lambda v, dtype=None: (seen_targets.append(list(v[0])) or _FT(np.asarray(v)))
    ta_mod, ta_fn = types.ModuleType("torchaudio"), types.ModuleType("torchaudio.functional")
    ta_fn.resample = lambda w, _a, _b: w
    ta_fn.forced_align = lambda em, tgt, blank=0: (tgt.arr, [_FT(np.ones(len(tgt.arr[0]), dtype=np.float32))])
    ta_fn.merge_tokens = lambda toks, scs, blank=0: [types.SimpleNamespace(token=int(tk), start=i * 2, end=i * 2 + 2, score=0.95) for i, tk in enumerate(toks)]
    ta_mod.functional = ta_fn
    for nm, mod in (("torch", torch_mod), ("torchaudio", ta_mod), ("torchaudio.functional", ta_fn)):
        monkeypatch.setitem(sys.modules, nm, mod)
    monkeypatch.setattr("scripts.align_onset._load_wav2vec2", lambda _d, _c: (
        types.SimpleNamespace(tokenizer=types.SimpleNamespace(get_vocab=lambda: vocab, pad_token_id=0)),
        lambda _x: types.SimpleNamespace(logits=_FT(np.zeros((1, 100, 30), dtype=np.float32))),
    ))
    aligned, _ = align_wav2vec2_and_snap(np.zeros(16000, dtype=np.float32), 16000, entries)
    inv = {v: k for k, v in vocab.items()}
    assert "".join(inv[i] for i in seen_targets[0]) == "IN|NYC|TODAY"
    assert aligned[2]["start_ms"] == aligned[1]["start_ms"] and aligned[3]["start_ms"] > aligned[2]["start_ms"]


def test_gate1_pronounce_gate3_legacy_hold_stale_render_budget_ir_commit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """#4, #9, #13, #14, #15, #16: Pronounce WER, legacy Gate 3 hold, stale direction guard, budget/IR/commit."""
    vo_p, aud_p, sr = tmp_path / "vo.wav", tmp_path / "aud.wav", 48000
    t = np.arange(sr * 2, dtype=np.float32) / sr
    sf.write(vo_p, (0.25 * np.sin(2.0 * np.pi * 140.0 * t)).astype(np.float32), sr, subtype="PCM_24")
    sf.write(aud_p, np.zeros((sr * 2, 2), dtype=np.float32), sr, subtype="PCM_24")
    fw_mod = types.ModuleType("faster_whisper")
    fw_mod.WhisperModel = lambda *a, **k: types.SimpleNamespace(transcribe=lambda *x, **y: ([types.SimpleNamespace(text="Check your A P R in the United States.")], None))
    monkeypatch.setitem(sys.modules, "faster_whisper", fw_mod)
    monkeypatch.setattr(qa_engine, "measure_ebur128_ffmpeg", lambda _p: {"integrated_lufs": -14.0, "lra_lu": 4.0, "true_peak_dbtp": -1.5})
    sc_pron = {"voice": {"pronounce": {"APR": "A P R", "U.S.": "United States"}}, "stages": [{"beats": [{"text": "Check your APR in the U.S."}]}]}
    g1 = qa_engine._run_gate1_audio(sc_pron, {"twist_silence_window_ms": {"start_ms": 200.0, "end_ms": 460.0}}, vo_p, aud_p, tmp_path, {"silence_qa_floor_dbfs": -48.0}, str(tmp_path))
    assert g1["wer_pct"] == 0.0 and g1["pass"] is True

    fake_probe = json.dumps({"streams": [{"codec_type": "video", "r_frame_rate": "30/1", "avg_frame_rate": "30/1", "color_space": "bt709", "color_primaries": "bt709", "color_transfer": "bt709", "pix_fmt": "yuv420p", "width": 1080, "height": 1920}]})
    real_sub_run = subprocess.run
    monkeypatch.setattr(qa_engine.subprocess, "run", lambda cmd, *a, **k: types.SimpleNamespace(stdout=fake_probe) if cmd and cmd[0] == "ffprobe" else real_sub_run(cmd, *a, **k))
    monkeypatch.setattr(qa_engine, "audit_max_static_hold", lambda _p, max_hold_s=None: {"max_static_hold_s": 25.0, "static_hold_ok": False, "worst_window_s": [0, 25], "samples_checked": 50})
    monkeypatch.setattr(qa_engine, "audit_motion_energy", lambda _p: {"frames": 60, "hard_cuts": 0, "still_pct": 100.0, "median_diff": 0.0, "mean_energy": 0.0})
    g3 = qa_engine._run_gate3_container({"episode_id": "ep002_memory_rewrite"}, {"pacing_stats": {"beat_interval_stdev_s": 0.6}}, tmp_path / "v.mp4", {"beat_interval_stdev_min_s": 0.45})
    assert g3["pass"] is False

    ep_dir = tmp_path / "ep_stale"
    ep_dir.mkdir()
    sp = ep_dir / "1_script.json"
    sp.write_text(json.dumps({"episode_id": "ep_s"}), encoding="utf-8")
    (ep_dir / "2_audio.wav").write_bytes(b"AUD")
    (ep_dir / "3_direction.json").write_text(json.dumps({"input_hashes": {"script_sha256": "0" * 64}}), encoding="utf-8")
    monkeypatch.setattr(render_mod, "validate_script", lambda *_a, **_kw: {"status": "PASS"})
    with pytest.raises(ValueError, match="Stale 3_direction.json"):
        render_mod.run_render(sp)

    bp = tmp_path / "budget.json"
    bp.write_text(json.dumps({"monthly_free_ceiling_usd": 30.0, "soft_halt_usd": 20.0, "rates_per_sec_usd": {"audio_t4": 0.001}, "months": {"2026-12": {"total_usd": 1.5}}}), encoding="utf-8")
    loads, real_load = [0], budget_mod.load_budget
    monkeypatch.setattr(budget_mod, "load_budget", lambda p=bp: (loads.__setitem__(0, loads[0] + 1) or real_load(p)))
    assert budget_mod.check_budget_before_dispatch("audio_t4", 10.0, path=bp, month="2026-12")["spent_usd"] == 1.5 and loads[0] == 1

    cache_dir, commits = tmp_path / "cache", [0]
    cache_dir.mkdir()
    monkeypatch.setattr(modal_app, "CACHE_MOUNT", str(cache_dir))
    monkeypatch.setattr(modal_app, "model_cache", types.SimpleNamespace(commit=lambda: commits.__setitem__(0, commits[0] + 1)))
    c0 = modal_app._cache_file_count()
    modal_app._commit_if_changed(c0)
    assert commits[0] == 0
    (cache_dir / "weights.bin").write_bytes(b"1")
    modal_app._commit_if_changed(c0)
    assert commits[0] == 1

    ir_loads, real_load_wav = [0], score_mod._load_48k_stereo
    monkeypatch.setattr(score_mod, "_load_48k_stereo", lambda p: (ir_loads.__setitem__(0, ir_loads[0] + (1 if p.name == "dark_room_ir.wav" else 0)) or real_load_wav(p)))
    sc_fix = json.loads((ROOT / "tests/fixture_script.json").read_text(encoding="utf-8"))
    words_doc = {"duration_ms": 2000.0, "twist_silence_window_ms": {"start_ms": 800.0, "end_ms": 1060.0}, "words": [{"beat_id": "B01", "start_ms": 100, "end_ms": 400, "onset_ms": 100}]}
    score_mod.mix_and_master_episode(vo_p, words_doc, sc_fix, tmp_path / "mix.wav")
    assert ir_loads[0] == 1


def test_blueprint_xray_and_render_worker_happy_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """#12: Offline coverage for _build_blueprint_xray and happy-path render_all_assets_async."""
    cv2_mod = types.ModuleType("cv2")
    cv2_mod.COLOR_RGB2BGR, cv2_mod.COLOR_BGR2GRAY = 1, 2
    cv2_mod.cvtColor = lambda arr, code: arr[:, :, ::-1] if code == 1 else arr.mean(axis=2).astype(np.uint8)
    cv2_mod.bilateralFilter = lambda img, **_kw: img
    cv2_mod.erode = lambda m, k, iterations=1: (binary_erosion(m > 0, structure=k, iterations=iterations).astype(np.uint8) * 255)
    cv2_mod.dilate = lambda m, k, iterations=1: (binary_dilation(m > 0, structure=k, iterations=iterations).astype(np.uint8) * 255)
    cv2_mod.subtract = lambda a, b: np.clip(a.astype(np.int16) - b.astype(np.int16), 0, 255).astype(np.uint8)
    cv2_mod.Canny = lambda g, _lo, _hi: np.zeros_like(g, dtype=np.uint8)
    pil_mod, img_mod = types.ModuleType("PIL"), types.ModuleType("PIL.Image")
    img_mod.fromarray = lambda arr, mode="RGBA": types.SimpleNamespace(arr=arr, mode=mode, size=(arr.shape[1], arr.shape[0]))
    pil_mod.Image = img_mod
    for nm, mod in (("cv2", cv2_mod), ("PIL", pil_mod), ("PIL.Image", img_mod)):
        monkeypatch.setitem(sys.modules, nm, mod)

    hero = np.zeros((40, 40, 4), dtype=np.uint8)
    hero[10:30, 10:30] = [200, 150, 90, 255]
    xray = prop_gen._build_blueprint_xray(hero)
    assert xray.mode == "RGBA" and xray.size == (40, 40)
    assert tuple(xray.arr[10, 15]) == (242, 197, 107, 255) and tuple(xray.arr[20, 20, :3]) == (24, 38, 66)

    written_order: list[int] = []

    class _FakePage:
        def __init__(self) -> None: self._cur_f = -1
        def on(self, _e, _fn) -> None: pass
        async def goto(self, *_a, **_kw) -> None: pass
        async def evaluate(self, expr: str, arg=None):
            if "renderFrame" in expr:
                self._cur_f = int(arg)
                await asyncio.sleep(0.002 * ((5 - self._cur_f) % 3))
            elif "measureHudBoxes" in expr:
                return [{"cls": "hud-safe", "left": 64, "top": 270, "right": 888, "bottom": 354}]
            return True
        async def screenshot(self, **kw) -> bytes:
            return f"F{self._cur_f:02d}|".encode("ascii") if kw.get("type") == "jpeg" else b"PNG_BYTES"
        async def close(self) -> None: pass

    class _FakeBrowser:
        async def new_context(self, **_kw): return types.SimpleNamespace(new_page=self._np)
        async def new_page(self, **_kw): return _FakePage()
        async def _np(self): return _FakePage()
        async def close(self) -> None: pass

    class _FakePW:
        async def __aenter__(self): return types.SimpleNamespace(chromium=types.SimpleNamespace(launch=lambda **_kw: asyncio.sleep(0, result=_FakeBrowser())))
        async def __aexit__(self, *_a): return False

    pw_mod, pw_async = types.ModuleType("playwright"), types.ModuleType("playwright.async_api")
    pw_async.async_playwright = lambda: _FakePW()
    monkeypatch.setitem(sys.modules, "playwright", pw_mod)
    monkeypatch.setitem(sys.modules, "playwright.async_api", pw_async)

    class _SinkStdin:
        closed = False
        def write(self, data: bytes) -> int:
            written_order.append(int(data.decode("ascii").strip("F|")))
            return len(data)
        def close(self) -> None: self.closed = True

    def _fake_popen(cmd, stdin=None, stderr=None, **_kw):
        Path(cmd[-1]).write_bytes(b"MP4_OK")
        return types.SimpleNamespace(stdin=_SinkStdin(), poll=lambda: 0, wait=lambda timeout=None: 0, terminate=lambda: None)

    monkeypatch.setattr(rw.subprocess, "Popen", _fake_popen)
    direction = {
        "fps": 30, "total_frames": 6,
        "stages": [{"stage_id": "S1", "world": "daylight", "start_frame": 0, "end_frame": 6, "beats": [{"beat_id": "B01", "start_frame": 0, "end_frame": 6}]}],
        "carousel": {"slides": [{"kind": "cover", "num": "01 / 02"}, {"kind": "dossier_stamp", "num": "02 / 02"}]},
    }
    res = asyncio.run(rw.render_all_assets_async(direction, {}, b"WAV", tmp_path, render_carousel=True, num_tabs=2))
    assert written_order == [0, 1, 2, 3, 4, 5] and res["video_bytes"] == b"MP4_OK" and res["cover_bytes"] == b"PNG_BYTES"
    assert res["hud_audit"]["max_overflow_px"] == 0 and sorted(res["carousel_slides"]) == ["4_carousel_01.png", "4_carousel_02.png"]


def test_js_round8_vacuum_decimals_clauses_chart_frame0_and_short_slots() -> None:
    """#1, #3, #8, #10, #11: JS vacuum stage lookup, leading decimals, clause breaks, Frame-0 chart, short slots."""
    js = r"""
    global.window = global;
    ['ae_core','theme','ae_props_desk','layouts','verbs','actors_cinema','actors_charts','actors_physical','actors','camera','kinetic_widgets'].forEach((m) => require(`./web/${m}.js`));
    function mkCtx() {
      let tx = 0, ty = 0; const st = [];
      return {
        font: '', fillStyle: '', strokeStyle: '', lineWidth: 1, globalAlpha: 1, textAlign: 'left', textBaseline: 'alphabetic',
        save() { st.push([tx, ty]); }, restore() { [tx, ty] = st.pop(); }, translate(x, y) { tx += x; ty += y; }, scale() {}, rotate() {},
        getTransform() { return { a: 1, b: 0, c: 0, d: 1, e: tx, f: ty }; },
        beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, arc() {}, arcTo() {}, ellipse() {}, quadraticCurveTo() {},
        rect() {}, clip() {}, fill() {}, stroke() {}, fillRect() {}, strokeRect() {}, setLineDash() {},
        createLinearGradient() { return { addColorStop() {} }; }, createRadialGradient() { return { addColorStop() {} }; },
        measureText(s) { const m = String(this.font).match(/(\d+(?:\.\d+)?)px/); return { width: String(s).length * (m ? parseFloat(m[1]) : 20) * 0.55 }; },
        fillText() {},
      };
    }

    const s2 = { stage_id: 'S2', world: 'paper', start_frame: 0, end_frame: 60, beats: [{ beat_id: 'B06', start_frame: 0, end_frame: 50 }], scene_graph: { layout: 'solo_center', actors: [{ id: 'a', type: 'stat_plate', slot: 'primary', value: '$5' }] } };
    const s3 = { stage_id: 'S3', world: 'slate', start_frame: 60, end_frame: 120, beats: [{ beat_id: 'B07', start_frame: 60, end_frame: 120 }], scene_graph: { layout: 'solo_center', vacuum_label: 'CUSTOM TWIST LABEL', actors: [{ id: 'b', type: 'stat_plate', slot: 'primary', value: '$14K' }] } };
    const vacOut = window.GrammarScene.renderStage(mkCtx(), s2, 54, { fps: 30, stages: [s2, s3], twist_silence_window_ms: { beat_id: 'B07', start_ms: 1700, end_ms: 1960 } });

    const fmt = (s) => window.KineticWidgets.formatDisplayWords(s.split(' ').map((d, i) => ({ display: d, start_ms: i * 100, end_ms: (i + 1) * 100 }))).map((w) => w.display).join(' ');
    const p5 = fmt('Point five percent fee'), p05 = fmt('Point zero five percent');

    const capHtml = window.KineticWidgets.renderCenteredCaptions({
      text: 'Pay fifty-nine thousand dollars. Over eighty-four months.',
      words: ['Pay','fifty-nine','thousand','dollars','Over','eighty-four','months'].map((d, i) => ({ display: d, start_ms: i * 100, end_ms: (i + 1) * 100 })),
    }, 1, 30, false);

    window.__CANVAS_HUD_BOXES__ = [];
    window.GrammarChartActors.drawChartPlot(mkCtx(), { id: 'c1', kind: 'bar', bars: [{ label: 'YR1', value: 100, display: '$100', enter_beat: 'B01' }] }, { x: 72, y: 386, w: 808, h: 400, cx: 476, cy: 586 }, { traceProg: 1 }, false, { beats: [{ beat_id: 'B01', start_frame: 2 }] }, 0);
    const chartHasFrame0Val = window.__CANVAS_HUD_BOXES__.length >= 2;

    const rTop = window.GrammarLayouts.solveLayout('stack_tb', [{ slot: 'top' }, { slot: 'bottom' }]).top;
    const rcLay = window.GrammarActors.receiptCardLayout({ id: 'r', type: 'receipt_card', mutated_banner: { tag: 'UPD' }, rows: [{ label: 'A', value: '$1' }, { label: 'B', value: '$2' }, { label: 'C', value: '$3' }, { label: 'D', value: '$4' }], footer_label: 'TOT', footer_value: '$10' }, rTop);
    const rcGap = (rcLay.cy0 + rcLay.cardH - 66) - (rcLay.cy0 + 126 + 3 * rcLay.rowStep);

    const rBotHdr = window.GrammarLayouts.solveLayout('stack_tb', [{ slot: 'header' }, { slot: 'top' }, { slot: 'bottom' }]).bottom;
    window.__CANVAS_HUD_BOXES__ = [];
    window.GrammarChartActors.drawScaleRig(mkCtx(), { id: 'sc', left_weight: 1, right_weight: 2, left_icon: 'coin_stack', right_icon: 'cash_bundle', left_label: 'L', left_value: '$1', right_label: 'R', right_value: '$2' }, rBotHdr, { traceProg: 1 }, false, { beats: [{ beat_id: 'B1', start_frame: 0 }] }, 90);
    const scaleInside = window.__CANVAS_HUD_BOXES__.every((b) => b.bottom <= 1206);

    window.__CANVAS_HUD_BOXES__ = [];
    const rTopHdr = window.GrammarLayouts.solveLayout('stack_tb', [{ slot: 'header' }, { slot: 'top' }, { slot: 'bottom' }]).top;
    window.GrammarCinemaActors.drawThesisPlaque(mkCtx(), { id: 'tp', display_style: 'thesis_plaque', eyebrow: 'EX B', quote: 'NOT A > B BANK', citation: '50% MARGIN', toggle_left: 'SEATS', toggle_right: 'MILES' }, rTopHdr, { beats: [{ beat_id: 'B1', start_frame: 0 }, { beat_id: 'B2', start_frame: 20 }, { beat_id: 'B3', start_frame: 40 }] }, 60, false);
    const tpBoxes = window.__CANVAS_HUD_BOXES__;
    const tpToggleBelowCit = tpBoxes[4].top > tpBoxes[3].bottom && tpBoxes.every((b) => b.bottom <= rTopHdr.y + rTopHdr.h);

    console.log(JSON.stringify({ vacHtml: vacOut.overlayHtml, p5, p05, capHtml, chartHasFrame0Val, rcGap, scaleInside, tpToggleBelowCit }));
    """
    res = _run_node(js)
    assert "CUSTOM TWIST LABEL" in res["vacHtml"] and "color:#161F30" in res["vacHtml"]
    assert res["p5"] == "0.5% fee" and res["p05"] == "0.05%"
    assert "$59K" in res["capHtml"] and "Over" not in res["capHtml"]
    assert res["chartHasFrame0Val"] is True and res["rcGap"] >= 20 and res["scaleInside"] is True and res["tpToggleBelowCit"] is True
