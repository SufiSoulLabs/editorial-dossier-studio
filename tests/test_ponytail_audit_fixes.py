#!/usr/bin/env python3
"""Focused regression tests for Ponytail repo audit fixes (#1-#19)."""
from __future__ import annotations

import ast
import copy
import json
import subprocess
import sys
import types
from pathlib import Path

import numpy as np
import pytest

from scripts.budget import load_budget, run_billed_modal
from scripts.direct import compile_direction
from scripts.foley_timeline import build_foley_events
from scripts.qa_engine import _match_cover_tokens
from scripts.render import _load_declared_props_b64
from scripts.render_worker import build_grade_filter
from scripts.validate import validate_script

ROOT = Path(__file__).resolve().parent.parent
EP6_PATH = ROOT / "episodes/ep006_airline_miles_bank/1_script.json"
SAFE_ZONES = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))


def _load_ep6() -> dict:
    return json.loads(EP6_PATH.read_text(encoding="utf-8"))


def _fake_words(script: dict) -> dict:
    words, t = [], 60.0
    for st in script["stages"]:
        for bt in st["beats"]:
            if not bt.get("text"):
                continue
            words.append({"beat_id": bt["beat_id"], "start_ms": t, "onset_ms": t, "end_ms": t + 1400.0})
            t += 1600.0
    return {"duration_ms": t + 400.0, "words": words}


def _run_node(js_code: str) -> dict:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


def test_run_billed_modal_records_usage_on_failure_and_success(tmp_path: Path) -> None:
    bpath = tmp_path / "budget.json"
    with pytest.raises(RuntimeError, match="boom"):
        run_billed_modal("prop_gen", "l40s", 30.0, "ep_fail", lambda: (_ for _ in ()).throw(RuntimeError("boom")), path=bpath, month="2026-12")
    after_fail = load_budget(bpath)["months"]["2026-12"]
    assert len(after_fail["runs"]) == 1 and after_fail["total_usd"] > 0.0

    res, usage = run_billed_modal(
        "render", "cpu_4c_8g", 60.0, "ep_ok", lambda: {"elapsed_s": 20.0},
        extract_billed_s=lambda r: float(r["elapsed_s"]) + 2.0, path=bpath, month="2026-12",
    )
    assert res["elapsed_s"] == 20.0 and usage["billed_seconds"] == 22.0
    assert len(load_budget(bpath)["months"]["2026-12"]["runs"]) == 2


def test_workflow_props_cache_hashes_prop_gen_and_modal_deps_bounded() -> None:
    wf = (ROOT / ".github/workflows/render_episode.yml").read_text(encoding="utf-8")
    assert wf.count("'scripts/prop_gen.py'") >= 2
    assert "--gpu T4" not in wf

    tree = ast.parse((ROOT / "modal_app.py").read_text(encoding="utf-8"))
    specs = [
        arg.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "pip_install"
        for arg in node.args
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
    ]
    assert specs and not [s for s in specs if "==" not in s and "<" not in s]


def test_render_prop_loader_requires_declared_props_and_ignores_stale(tmp_path: Path) -> None:
    script = {"props": [{"key": "pass_a", "subject": "matte pass"}]}
    with pytest.raises(FileNotFoundError, match="pass_a"):
        _load_declared_props_b64(script, tmp_path)

    pdir = tmp_path / "props"
    pdir.mkdir()
    (pdir / "pass_a.png").write_bytes(b"PNG_A")
    (pdir / "pass_a_xray.png").write_bytes(b"PNG_X")
    (pdir / "stale_removed.png").write_bytes(b"STALE")
    loaded = _load_declared_props_b64(script, tmp_path)
    assert set(loaded.keys()) == {"pass_a", "pass_a_xray"}

    res = _run_node(r"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/ae_props_hybrid.js');
    global.Image = class { set src(_) { this.onerror && this.onerror(); } };
    window.AEHybridProps.preloadProps({ broken: 'data:image/png;base64,BAD' })
      .then(() => console.log(JSON.stringify({ rejected: false })))
      .catch((err) => console.log(JSON.stringify({ rejected: true, msg: err.message })));
    """)
    assert res["rejected"] is True and "broken" in res["msg"]


def test_build_grade_filter_covers_frame0_slate_and_stage_gaps(tmp_path: Path) -> None:
    day, noir = tmp_path / "d.cube", tmp_path / "n.cube"
    direction = {
        "fps": 30,
        "total_frames": 150,
        "stages": [
            {"stage_id": "S1", "world": "slate", "start_frame": 3, "end_frame": 50},
            {"stage_id": "S2", "world": "daylight", "start_frame": 60, "end_frame": 90},
            {"stage_id": "S3", "world": "slate", "start_frame": 100, "end_frame": 135},
        ],
    }
    fc = build_grade_filter(direction, day, noir)
    assert "gte(t,0.000)*lt(t,2.000)" in fc
    assert "gte(t,3.333)*lt(t,5.000)" in fc


def test_validator_and_direct_hardening_spoiler_loop_speaker_optional_fields_carousel(tmp_path: Path) -> None:
    hist = tmp_path / "empty.jsonl"
    sc = _load_ep6()
    sc["episode_id"] = "ep006_audit_val"

    # Frame-0 stat_plate.value spoiler must fail
    bad_val = copy.deepcopy(sc)
    bad_val["stages"][2]["scene_graph"]["actors"].append(
        {"id": "s3_leak_val", "type": "stat_plate", "slot": "footer", "value": "{bank_payout_usd}"}
    )
    with pytest.raises(ValueError, match="s3_leak_val.value: Frame-0 spoiler"):
        validate_script(bad_val, history_path=hist)

    # Half-configured loop_bridge (missing closing_lead) must fail
    bad_loop = copy.deepcopy(sc)
    bad_loop["stages"][3]["beats"][-1].pop("loop_role", None)
    with pytest.raises(ValueError, match="both 'opening_tail' and 'closing_lead'"):
        validate_script(bad_loop, history_path=hist)

    # Missing voice.speaker must fail
    bad_spk = copy.deepcopy(sc)
    bad_spk["voice"]["speaker"] = ""
    with pytest.raises(ValueError, match="voice.speaker"):
        validate_script(bad_spk, history_path=hist)

    # Optional payload/wit_label/eyebrow and interpolated carousel must compile cleanly
    clean = copy.deepcopy(sc)
    clean["stages"][0].pop("payload", None)
    clean["stages"][0].pop("wit_label", None)
    clean["stages"][0].pop("eyebrow", None)
    clean["carousel"]["slides"][1]["caption"] = "Margin is {miles_margin_pct} and payout is {bank_payout_yr}."
    d = compile_direction(clean, _fake_words(clean), SAFE_ZONES, history_path=hist)
    assert d["stages"][0]["eyebrow"] == "EXHIBIT B" and d["stages"][0]["payload"] == {}
    assert d["carousel"]["slides"][1]["caption"] == "Margin is 50% and payout is $7B/YR."

    # Unresolved placeholder in carousel must fail validation
    bad_car = copy.deepcopy(sc)
    bad_car["carousel"]["slides"][1]["caption"] = "Bad {missing_carousel_metric}"
    with pytest.raises(ValueError, match="unresolved computed_values key"):
        validate_script(bad_car, history_path=hist)


def test_cover_ocr_requires_all_numeric_stats_and_action_verbs_emit_foley() -> None:
    assert _match_cover_tokens("banks with wings 50% margin $7b/yr", ["banks", "with", "wings"], ["50", "margin", "7b", "yr"])
    assert not _match_cover_tokens("banks with wings margin yr", ["banks", "with", "wings"], ["50", "margin", "7b", "yr"])
    assert not _match_cover_tokens("banks with wings 50% margin", ["banks", "with", "wings"], ["50", "margin", "7b", "yr"])

    sc = {
        "stages": [
            {
                "stage_id": "S1",
                "scene_graph": {"actors": [{"id": "a1", "type": "stat_plate", "slot": "primary"}]},
                "beats": [{"beat_id": "B01", "text": "Hit it.", "foley": "none", "action": {"op": "slam", "target": "a1", "verbs": [{"actor": "a1", "verb": "stamp_slam", "dur_f": 12}]}}],
            }
        ]
    }
    evs = build_foley_events(sc, {"words": [{"beat_id": "B01", "start_ms": 200.0, "onset_ms": 200.0, "end_ms": 900.0}]})
    assert {"sub_boom", "heavy_ink_stamp"}.issubset({e["foley"] for e in evs})


def test_js_stat_plate_waterfall_verbs_physical_and_carousel_fixes() -> None:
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

    function makeCtx() {
      const texts = [], rects = [];
      return {
        texts, rects, font: '', fillStyle: '', strokeStyle: '', lineWidth: 1, globalAlpha: 1,
        textAlign: 'left', textBaseline: 'alphabetic',
        save() {}, restore() {}, translate() {}, scale() {}, rotate() {},
        beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, arc() {}, arcTo() {}, ellipse() {}, quadraticCurveTo() {},
        rect() {}, clip() {}, fill() {}, stroke() {}, strokeRect() {}, setLineDash() {},
        fillRect(x, y, w, h) { rects.push({ x, y, w, h }); },
        measureText(s) { return { width: String(s).length * 9 }; },
        fillText(s, x, y) { texts.push({ s: String(s), x, y }); },
      };
    }

    // 1. stat_plate stamp visible with non-slam verb (ink_wipe) + breakdown fits inside h=395
    const c1 = makeCtx();
    window.__CANVAS_HUD_BOXES__ = [];
    const st1 = { stage_id: 'S2', start_frame: 0, beats: [{ beat_id: 'B05', start_frame: 0 }] };
    const actor1 = {
      id: 'p1', type: 'stat_plate', value: '50%', stamp: 'LOCKED IN', accent: 'loss',
      verbs: { verb: 'ink_wipe', dur_f: 10 },
      breakdown: [{ label: 'A', value: '$5', accent: 'gain' }, { label: 'B', value: '$50', accent: 'loss' }],
    };
    const m1 = window.GrammarVerbs.evalActorVerbs(actor1, st1, 15);
    window.GrammarActors.drawStatPlate(c1, actor1, { x: 72, y: 803, w: 808, h: 395, cx: 476, cy: 1000 }, m1, false, st1, 15);
    const stampDrawn = c1.texts.some((t) => t.s === 'LOCKED IN');
    const maxBreakY = Math.max(...window.__CANVAS_HUD_BOXES__.map((b) => b.bottom));

    // 2. Additive waterfall stays inside rect [386..1198]
    const c2 = makeCtx();
    window.__CANVAS_HUD_BOXES__ = [];
    const wfActor = {
      id: 'wf', type: 'chart_plot', kind: 'waterfall', title: 'ADDITIVE',
      steps: [
        { type: 'start', label: 'A', value: 100, display: '$100', accent: 'ink' },
        { type: 'delta', label: 'B', value: 80, display: '+$80', accent: 'loss' },
        { type: 'delta', label: 'C', value: 60, display: '+$60', accent: 'loss' },
      ],
    };
    window.GrammarChartActors.drawChartPlot(c2, wfActor, { x: 72, y: 386, w: 808, h: 395, cx: 476, cy: 583 }, window.GrammarVerbs.defaultState(), false, st1, 30);
    const minWfTop = Math.min(...window.__CANVAS_HUD_BOXES__.map((b) => b.top));

    // 3. Implicit beat-0 verb deduplication
    const dupStage = {
      stage_id: 'S2', start_frame: 30,
      beats: [{ beat_id: 'B05', start_frame: 30, verbs: [{ actor: 'a1', verb: 'drop_settle', distance_px: 100, dur_f: 20 }] }],
    };
    const mDup = window.GrammarVerbs.evalActorVerbs({ id: 'a1', verbs: { verb: 'drop_settle', distance_px: 100, dur_f: 20 } }, dupStage, 31);
    const mSingle = window.GrammarVerbs.evalActorVerbs({ id: 'a1', verbs: { verb: 'drop_settle', distance_px: 100, dur_f: 20 } }, { stage_id: 'S2', start_frame: 30, beats: [{ beat_id: 'B05', start_frame: 30 }] }, 31);

    // 4. actors_physical smoke (stacked_units, strip_sequence, ink_annotate)
    const c3 = makeCtx();
    const r3 = { x: 72, y: 386, w: 808, h: 500, cx: 476, cy: 636 };
    window.GrammarPhysicalActors.drawStackedUnits(c3, { id: 'su', columns: [{ label: '2020', units: 2, display: '$10' }, { label: '2026', units: 4, display: '$20', accent: 'loss' }] }, r3, window.GrammarVerbs.defaultState(), false, st1, 30);
    window.GrammarPhysicalActors.drawStripSequence(c3, { id: 'ss', cards: [{ top_tag: 'A', value: '$5', footer: 'NOW' }, { top_tag: 'B', value: '$50', tone: 'loss', footer: 'LATER' }] }, r3, window.GrammarVerbs.defaultState(), false, st1, 30);
    window.GrammarPhysicalActors.drawInkAnnotation(c3, { id: 'rc', type: 'receipt_card', rows: [{ label: 'X', value: '$5' }] }, r3, { annotations: [{ spec: { style: 'circle', target_row: 0 }, prog: 1 }] }, false);

    console.log(JSON.stringify({ stampDrawn, maxBreakY, minWfTop, dupDy: mDup.dy, singleDy: mSingle.dy, physTexts: c3.texts.length }));
    """
    res = _run_node(js)
    assert res["stampDrawn"] is True
    assert res["maxBreakY"] <= 1198
    assert res["minWfTop"] >= 386
    assert res["dupDy"] == pytest.approx(res["singleDy"], abs=1e-6)
    assert res["physTexts"] >= 6


def test_align_wav2vec2_and_snap_span_slicing_with_stubs(monkeypatch: pytest.MonkeyPatch) -> None:
    from contextlib import nullcontext
    import scripts.align_onset as ao

    vocab = {ch: i + 1 for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ'")} | {"|": 28}
    proc_stub = types.SimpleNamespace(tokenizer=types.SimpleNamespace(get_vocab=lambda: vocab, pad_token_id=0))

    class _FakeTensor:
        def __init__(self, arr: np.ndarray) -> None:
            self._a = arr
        unsqueeze = to = cpu = exp = lambda self, *_a: self
        def size(self, dim: int) -> int:
            return self._a.shape[dim]
        def __getitem__(self, idx: int):
            return _FakeTensor(self._a[idx])

    model_stub = lambda _x: types.SimpleNamespace(logits=_FakeTensor(np.zeros((1, 100, 30), dtype=np.float32)))
    torch_mod = types.ModuleType("torch")
    torch_mod.int32 = "int32"
    torch_mod.from_numpy = _FakeTensor
    torch_mod.inference_mode = nullcontext
    torch_mod.log_softmax = lambda x, dim=-1: x
    torch_mod.tensor = lambda data, dtype=None: _FakeTensor(np.asarray(data))

    def _forced_align(_em, targets, blank=0):
        return targets._a, _FakeTensor(np.ones_like(targets._a, dtype=np.float32))

    def _merge_tokens(tokens, _scores, blank=0):
        return [types.SimpleNamespace(token=int(tok), start=i * 2, end=i * 2 + 2, score=0.95) for i, tok in enumerate(tokens)]

    ta_mod = types.ModuleType("torchaudio")
    ta_mod.functional = types.SimpleNamespace(resample=lambda w, s0, s1: w, forced_align=_forced_align, merge_tokens=_merge_tokens)
    monkeypatch.setitem(sys.modules, "torch", torch_mod)
    monkeypatch.setitem(sys.modules, "torchaudio", ta_mod)
    monkeypatch.setattr(ao, "_load_wav2vec2", lambda _d, _c: (proc_stub, model_stub))

    words, meta = ao.align_wav2vec2_and_snap(
        np.zeros(16000, dtype=np.float32), 16000,
        [{"beat_id": "B01", "text": "free", "emphasis": True}, {"beat_id": "B02", "text": "$7%"}],
    )
    assert [w["display"] for w in words] == ["free", "$7%"]
    assert words[0]["start_ms"] < words[1]["start_ms"] and meta["mean_confidence"] == pytest.approx(0.95)


def test_prop_gen_manifest_cache_hit_and_miss(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.prop_gen as pg

    sc_path = tmp_path / "1_script.json"
    sc_path.write_text(json.dumps({"episode_id": "ep_cache", "props": [{"key": "pass", "subject": "flat matte cream ticket", "seed": 7}]}), encoding="utf-8")
    calls: list[list[dict]] = []

    def _fake_remote(specs: list[dict]) -> dict:
        calls.append(specs)
        return {
            "elapsed_s": 5.0,
            "billed_cost_usd": 0.0027,
            "props": {s["key"]: {"hero_png": b"HERO", "xray_png": b"XRAY", "bbox": {"width": 100, "height": 100}, "sha256_hero": "h1", "sha256_xray": "x1"} for s in specs},
        }

    monkeypatch.setattr(pg, "generate_props_batch_l40s", types.SimpleNamespace(remote=_fake_remote))
    monkeypatch.setattr(pg, "run_billed_modal", lambda st, tier, est, ep, fn, **kw: (fn(), {"cost_usd": 0.003}))

    pg.main(script=str(sc_path))
    assert len(calls) == 1 and (tmp_path / "props/pass.png").read_bytes() == b"HERO"
    # Second run with same prompt+seed must be a $0 cache HIT (zero remote calls)
    pg.main(script=str(sc_path))
    assert len(calls) == 1
