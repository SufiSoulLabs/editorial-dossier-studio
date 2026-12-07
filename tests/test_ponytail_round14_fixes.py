#!/usr/bin/env python3
"""Focused regression tests for Ponytail round 14 high-ROI bug fixes (#1-#5)."""
from __future__ import annotations

import argparse
import copy
import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from scripts.growth_ops import cmd_diagnose, cmd_init, cmd_log, cmd_rebalance
from scripts.score_engine import SR, mix_and_master_episode
from scripts.validate import validate_script
from scripts.vo_assemble import assemble_vo_stem, split_loop_utterance

ROOT = Path(__file__).resolve().parent.parent


def _node_json(js_code: str) -> object:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=True)
    return json.loads(proc.stdout.strip())


def test_round14_captions_do_not_merge_numbers_across_pause_after() -> None:
    """#1: Punctuation-stripped pause_after boundaries break spoken-number spans."""
    js = r"""
    global.window = {};
    require('./web/kinetic_widgets.js');
    const KW = window.KineticWidgets;
    function fmtBeat(text) {
      const raw = text.replace(/\.\.\./g, ' ').replace(/[\u2014\u2013]/g, ' ').split(/\s+/)
        .map((t, i) => ({ display: t.replace(/^[.,?!'"]+|[.,?!'"]+$/g, ''), start_ms: i * 200, onset_ms: i * 200, end_ms: (i + 1) * 200 }))
        .filter((w) => w.display);
      const toks = text.replace(/\.\.\./g, ' ').replace(/[\u2014\u2013]/g, ' ').split(/\s+/)
        .filter((t) => t.replace(/^[.,?!'"]+|[.,?!'"]+$/g, ''));
      const tagged = toks.length === raw.length
        ? raw.map((w, i) => (/[.!?,;:]["'’”]*$/.test(toks[i]) ? { ...w, pause_after: true } : w))
        : raw;
      return KW.formatDisplayWords(tagged).map((w) => w.display).join(' ');
    }
    console.log(JSON.stringify({
      year_mil: fmtBeat('Since twenty-twenty, five million people paid.'),
      year_pct: fmtBeat('By twenty-thirty, eight percent is gone.'),
      two_nums: fmtBeat('You keep fifty. Four dollars goes to fees.'),
      pay_pct: fmtBeat('Pay twenty. Five percent disappears.'),
      unbroken: fmtBeat('In twenty-nineteen fifty-four dollars vanished.'),
    }));
    """
    res = _node_json(js)
    assert isinstance(res, dict)
    assert res["year_mil"] == "Since 2020 5M people paid"
    assert res["year_pct"] == "By 2030 8% is gone"
    assert res["two_nums"] == "You keep 50 $4 goes to fees"
    assert res["pay_pct"] == "Pay 20 5% disappears"
    assert res["unbroken"] == "In 2019 $54 vanished"


def test_round14_camera_cue_zooms_gouache_prop_target_clipped_in_slot() -> None:
    """#2: camera_cue zoom_in applies real target zoom on gouache_prop clipped inside its slot."""
    js = r"""
    global.window = global;
    require('./web/ae_core.js'); require('./web/layouts.js'); require('./web/verbs.js');
    const GA = require('./web/actors.js'), GS = require('./web/camera.js');
    const A = window.AECore;
    A.drawDraftingPaper = A.drawSlateStudio = A.drawStudioHorizon = () => {};
    let propScale = 1, clipRect = null;
    window.AEHybridProps = {
      hasProp: () => true,
      drawHybridProp(ctx) { propScale = ctx.getTransform().a; },
    };
    function makeCtx() {
      let m = { a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }; const stk = [];
      let lastRect = null;
      return {
        globalAlpha: 1,
        save() { stk.push({ ...m }); }, restore() { m = stk.pop() || m; },
        translate(tx, ty) { m = { ...m, e: m.a * tx + m.c * ty + m.e, f: m.b * tx + m.d * ty + m.f }; },
        scale(sx, sy) { m = { ...m, a: m.a * sx, b: m.b * sx, c: m.c * sy, d: m.d * sy }; },
        rotate(r) { const cs = Math.cos(r), sn = Math.sin(r); m = { a: m.a * cs + m.c * sn, b: m.b * cs + m.d * sn, c: -m.a * sn + m.c * cs, d: -m.b * sn + m.d * cs, e: m.e, f: m.f }; },
        beginPath() {}, rect(x, y, w, h) { lastRect = { x, y, w, h }; },
        clip() { clipRect = lastRect; }, getTransform() { return { ...m }; },
      };
    }
    const st = {
      stage_id: 'S4', start_frame: 0, end_frame: 120, camera_transition: 'paper_pull', world: 'daylight',
      scene_graph: { layout: 'split_lr', actors: [{ id: 's4_passport', type: 'gouache_prop', slot: 'left', prop_key: 'passport_book' }] },
      beats: [
        { beat_id: 'B15', start_frame: 0, end_frame: 60, camera_cue: { op: 'zoom_in', target: 's4_passport', scale: 1.12, dur_f: 16 } },
        { beat_id: 'B16', start_frame: 60, end_frame: 120, camera_cue: { op: 'pull_back', dur_f: 12 } },
      ],
    };
    GS.renderStage(makeCtx(), st, 24, { stages: [st], fps: 30 });
    const zoomed = propScale, clipped = clipRect;
    GS.renderStage(makeCtx(), st, 80, { stages: [st], fps: 30 });
    const pulledBack = propScale;
    console.log(JSON.stringify({ zoomed, pulledBack, clipped }));
    """
    res = _node_json(js)
    assert isinstance(res, dict)
    assert res["zoomed"] >= 1.11 and res["zoomed"] <= 1.13
    assert abs(res["pulledBack"] - 1.0) < 0.01
    assert res["clipped"]["x"] >= 64 and res["clipped"]["x"] + res["clipped"]["w"] <= 888


def test_round14_score_engine_enforces_true_peak_on_intersample_transients(tmp_path: Path) -> None:
    """#3: True Peak safety trim keeps hot 12 kHz inter-sample transients strictly <= -1.0 dBTP."""
    base = json.loads((ROOT / "tests/fixture_script.json").read_text(encoding="utf-8"))
    dur_s = 10.0
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float32) / SR
    # Mix speech body with 45-degree-offset 12 kHz bursts (classic +3 dB inter-sample peak trigger)
    vo = (0.12 * np.sin(2 * np.pi * 180 * t)).astype(np.float32)
    burst = (0.95 * np.sin(2 * np.pi * 12000 * t + np.pi / 4)).astype(np.float32)
    for sec in (1.0, 3.0, 5.0, 8.2):
        s0, s1 = int(sec * SR), int((sec + 0.08) * SR)
        vo[s0:s1] += burst[s0:s1]
    vo_path = tmp_path / "2_vo_dry.wav"
    sf.write(vo_path, np.clip(vo, -0.98, 0.98), SR, subtype="PCM_24")
    words_doc = {
        "episode_id": base["episode_id"], "duration_ms": dur_s * 1000.0,
        "twist_silence_window_ms": {"beat_id": "B04", "start_ms": 6000.0, "end_ms": 6250.0},
        "words": [{"id": "w_001", "beat_id": "B01", "display": "costs", "start_ms": 200.0, "end_ms": 500.0, "onset_ms": 200.0}],
    }
    out = tmp_path / "2_audio.wav"
    m = mix_and_master_episode(vo_path, words_doc, base, out)
    assert m["true_peak_dbtp"] <= -1.0, f"True peak exceeded -1.0 dBTP: {m['true_peak_dbtp']}"
    assert -14.5 <= m["integrated_lufs"] <= -13.5, f"LUFS drifted: {m['integrated_lufs']}"


def test_round14_loop_bridge_handles_repeated_split_after_word() -> None:
    """#4: Repeated split_after_word validates and splits at the closing_lead end, not first occurrence."""
    ep6 = json.loads((ROOT / "episodes/ep006_airline_miles_bank/1_script.json").read_text(encoding="utf-8"))
    sc = copy.deepcopy(ep6)
    sc["loop_bridge"] = {
        "enabled": True,
        "full_sentence": "Which is why a bank is a bank, they are really banks with wings.",
        "split_after_word": "bank",
    }
    sc["stages"][-1]["beats"][-1]["text"] = "Which is why a bank is a bank..."
    assert validate_script(sc)["status"] == "PASS"

    sig = np.linspace(-0.2, 0.2, SR * 2, dtype=np.float32)
    c_wav, o_wav, _ = split_loop_utterance(sig, sc["loop_bridge"]["full_sentence"], "bank", sr=SR, split_word_count=8)
    # 8 of 14 words -> ~57% closing (vs 5/14 = ~36% if falsely split at first 'bank')
    assert len(c_wav) / len(sig) > 0.50 and len(o_wav) > 0

    seen_counts: list[int | None] = []
    def _fake_synth(_txt: str, _act: str, _att: int = 0):
        return np.zeros(SR, dtype=np.float32), SR

    def _fake_split(_wav: np.ndarray, _sr: int, _sent: str, _word: str, count: int | None = None) -> float:
        seen_counts.append(count)
        return 550.0

    assemble_vo_stem(sc, _fake_synth, find_split_ms=_fake_split)
    assert seen_counts == [8]


def test_round14_growth_diagnose_dedups_short_ids_and_excludes_hooks(tmp_path: Path) -> None:
    """#5: cmd_diagnose and cmd_rebalance collapse epNNN aliases and ignore _hook_ Trial Reels."""
    ws = tmp_path / "growth"
    cmd_init(ws)
    cmd_log(ws, argparse.Namespace(
        episode="ep001_free_shipping_tax", platform="ig", pillar="Hidden Mechanism",
        hook_type="Hidden Cost Receipt", hook="Main", views=200_000, hold3s=85.0, avg_watch=95.0,
        sends=6_000, saves=2_000, follows=2_000, viewed_pct=None, drop_second=None,
    ))
    cmd_log(ws, argparse.Namespace(
        episode="ep001_free_shipping_tax_hook_v1", platform="ig", pillar="Hidden Mechanism",
        hook_type="Hidden Cost Receipt", hook="Trial", views=500, hold3s=50.0, avg_watch=60.0,
        sends=2, saves=1, follows=0, viewed_pct=None, drop_second=None,
    ))
    cmd_log(ws, argparse.Namespace(
        episode="ep001", platform="ig", pillar="Receipt / Teardown",
        hook_type="Hidden Cost Receipt", hook="Main", views=250_000, hold3s=86.0, avg_watch=96.0,
        sends=7_500, saves=2_500, follows=2_500, viewed_pct=None, drop_second=None,
    ))
    diag = cmd_diagnose(ws)
    assert diag["episodes_logged"] == 1
    assert diag["all_time"]["views"] == 250_000 and diag["all_time"]["follows"] == 2_500
    assert diag["primary_bottleneck"] == "NONE"
    assert cmd_rebalance(ws)["allocation"]["70%"] == "Receipt / Teardown"
