#!/usr/bin/env python3
"""Focused regression tests for Ponytail repo audit round 13 fixes (#1-#12)."""
from __future__ import annotations

import argparse
import copy
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

import scripts.qa_engine as qa_engine
import scripts.render as render_mod
from scripts.foley_timeline import build_foley_events
from scripts.growth_ops import cmd_diagnose, cmd_init, cmd_log, cmd_rebalance
from scripts.post_pack import build_hook_variant_script, build_srt
from scripts.script_lint import verify_computed_formulas
from scripts.validate import validate_script
from scripts.voice_dsp import apply_broadcast_voice_strip, apply_vocal_pocket_eq

ROOT = Path(__file__).resolve().parent.parent


def test_round13_pre_silence_hold_parity_with_direct() -> None:
    """#1: pre_silence_ms counts toward the pre-shift hold before resetting on a shift beat."""
    ep6 = json.loads((ROOT / "episodes/ep006_airline_miles_bank/1_script.json").read_text(encoding="utf-8"))
    bad = copy.deepcopy(ep6)
    # 11 words @ 152 WPM = 4.34s on B09 + 0.26s pre_silence on B10 = 4.60s > 4.5s
    bad["stages"][2]["beats"][0]["text"] = "Ten times the profit margin of flying commercial jets every day."
    bad["stages"][2]["beats"][0]["hold_ms"] = 0
    bad["stages"][0]["beats"][2]["text"] = "Fuel and crew eat ninety-five dollars."
    with pytest.raises(ValueError, match="S3\\.B10: static visual hold 4\\.6s exceeds 4\\.5s"):
        validate_script(bad)

    # A 4.34s twist beat itself (with 0.26s pre_silence) is NOT falsely rejected as 4.60s
    ok = copy.deepcopy(ep6)
    ok["stages"][2]["beats"][1]["text"] = "One card partner pays seven billion dollars to one airline yearly."
    ok["stages"][2]["beats"][1]["hold_ms"] = 0
    ok["stages"][0]["beats"][2]["text"] = "Fuel and crew eat ninety-five dollars."
    assert validate_script(ok)["status"] == "PASS"


def test_round13_growth_calendar_hook_guard_short_id_and_relog_dedup(tmp_path: Path) -> None:
    """#2 & #3: Hook variants skip main calendar; short IDs match slugged slots; re-logs dedup per (ep, plat)."""
    ws = tmp_path / "growth"
    cmd_init(ws)
    cmd_log(ws, argparse.Namespace(
        episode="ep001_free_shipping_tax", platform="ig", pillar="Hidden Mechanism",
        hook_type="Hidden Cost Receipt", hook="Main", views=200_000, hold3s=85.0, avg_watch=95.0,
        sends=6_000, saves=2_000, follows=2_000, viewed_pct=None, drop_second=None,
    ))
    # Trial Reel hook variant must NOT overwrite main ep001 slot
    cmd_log(ws, argparse.Namespace(
        episode="ep001_free_shipping_tax_hook_v1", platform="ig", pillar="Hidden Mechanism",
        hook_type="Hidden Cost Receipt", hook="Trial", views=500, hold3s=50.0, avg_watch=60.0,
        sends=2, saves=1, follows=0, viewed_pct=None, drop_second=None,
    ))
    # Short-ID follow-up attaches YT metrics without shrinking slug
    cmd_log(ws, argparse.Namespace(
        episode="ep001", platform="yt", pillar="Hidden Mechanism",
        hook_type="Hidden Cost Receipt", hook="Main", views=9_000, hold3s=72.0, avg_watch=80.0,
        sends=150, saves=50, follows=30, viewed_pct=None, drop_second=None,
    ))
    cal = json.loads((ws / "series_calendar.json").read_text(encoding="utf-8"))
    slot0 = cal["sprint"][0]
    assert slot0["episode_id"] == "ep001_free_shipping_tax"
    assert slot0["metrics"]["ig"]["views"] == 200_000 and slot0["metrics"]["yt"]["views"] == 9_000

    # Re-logging updated T+7d stats for same (episode, platform) replaces earlier snapshot in diagnose/rebalance
    ws2 = tmp_path / "relog"
    cmd_init(ws2)
    cmd_log(ws2, argparse.Namespace(
        episode="ep001_free_shipping_tax", platform="ig", pillar="Hidden Mechanism",
        hook_type="Hidden Cost Receipt", hook="Main", views=10_000, hold3s=75.0, avg_watch=82.0,
        sends=180, saves=80, follows=120, viewed_pct=None, drop_second=None,
    ))
    cmd_log(ws2, argparse.Namespace(
        episode="ep001_free_shipping_tax", platform="ig", pillar="Receipt / Teardown",
        hook_type="Hidden Cost Receipt", hook="Main", views=25_000, hold3s=76.0, avg_watch=84.0,
        sends=450, saves=200, follows=300, viewed_pct=None, drop_second=None,
    ))
    diag = cmd_diagnose(ws2)
    assert diag["episodes_logged"] == 1
    assert diag["all_time"]["views"] == 25_000 and diag["all_time"]["follows"] == 300
    assert cmd_rebalance(ws2)["allocation"]["70%"] == "Receipt / Teardown"


def test_round13_render_words_sha_guard_and_hook_variant_empty_props_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """#4 & #12: run_render rejects stale words_sha256; hook_variants loads parent props even with empty local props/."""
    ep_dir = tmp_path / "ep006_airline_miles_bank"
    (ep_dir / "props").mkdir(parents=True)
    for stem in ("boarding_pass", "boarding_pass_xray"):
        (ep_dir / "props" / f"{stem}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    v_dir = ep_dir / "hook_variants" / "v1"
    (v_dir / "props").mkdir(parents=True)  # empty local props dir must not shadow parent props/
    loaded = render_mod._load_declared_props_b64({"props": [{"key": "boarding_pass"}]}, v_dir)
    assert set(loaded) == {"boarding_pass", "boarding_pass_xray"}

    sp = ep_dir / "1_script.json"
    ep6 = json.loads((ROOT / "episodes/ep006_airline_miles_bank/1_script.json").read_text(encoding="utf-8"))
    sp.write_text(json.dumps(ep6), encoding="utf-8")
    (ep_dir / "2_audio.wav").write_bytes(b"AUD")
    (ep_dir / "2_words.json").write_text('{"words": []}', encoding="utf-8")
    (ep_dir / "3_direction.json").write_text(
        json.dumps({"input_hashes": {"script_sha256": render_mod.sha256_file(sp), "words_sha256": "stale_hash"}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(render_mod, "validate_script", lambda *_a, **_kw: {"status": "PASS"})
    with pytest.raises(ValueError, match="words_sha256 mismatch"):
        render_mod.run_render(sp)


def test_round13_twist_sub_boom_clears_silence_window_and_quiet_vo_ducks() -> None:
    """#5 & #6: Twist sub_boom never lands inside pre-twist silence; quiet TTS (~0.045 RMS) gets full ducking."""
    ep6 = json.loads((ROOT / "episodes/ep006_airline_miles_bank/1_script.json").read_text(encoding="utf-8"))
    words, t, tw = [], 100.0, None
    for st in ep6["stages"]:
        for b in st["beats"]:
            if int(b.get("pre_silence_ms", 0)) > 0:
                tw = {"beat_id": b["beat_id"], "start_ms": t, "end_ms": t + float(b["pre_silence_ms"])}
                t += float(b["pre_silence_ms"])
            words.append({"beat_id": b["beat_id"], "start_ms": t, "onset_ms": t, "end_ms": t + 1800.0})
            t += 2100.0
    assert tw is not None
    events = build_foley_events(ep6, {"words": words, "twist_silence_window_ms": tw})
    booms = [e for e in events if e["foley"] == "sub_boom" and e["gain"] >= 0.44]
    assert booms and all(e["trigger_s"] >= tw["end_ms"] / 1000.0 - 1e-6 for e in booms)

    # Level-invariant vocal-pocket ducking on quiet real TTS (~0.045 RMS) vs loud test sine (~0.18 RMS)
    sr = 48000
    tt = np.arange(sr * 2, dtype=np.float32) / sr
    score = np.stack([0.2 * np.sin(2 * np.pi * 1800 * tt), 0.2 * np.sin(2 * np.pi * 1800 * tt)], axis=1)
    vo_base = np.zeros_like(tt)
    vo_base[sr // 2 : (3 * sr) // 2] = np.sin(2 * np.pi * 220 * tt[sr // 2 : (3 * sr) // 2])
    duck_loud = apply_vocal_pocket_eq(score, vo_base * 0.25, sr=sr)
    duck_quiet = apply_vocal_pocket_eq(score, vo_base * 0.06, sr=sr)
    s0, s1 = int(0.7 * sr), int(1.3 * sr)
    ratio_loud = float(np.sqrt(np.mean(duck_loud[s0:s1] ** 2)) / np.sqrt(np.mean(score[s0:s1] ** 2)))
    ratio_quiet = float(np.sqrt(np.mean(duck_quiet[s0:s1] ** 2)) / np.sqrt(np.mean(score[s0:s1] ** 2)))
    assert abs(ratio_quiet - ratio_loud) < 0.03 and ratio_quiet < 0.68
    quiet_strip = apply_broadcast_voice_strip(np.stack([vo_base * 0.045, vo_base * 0.045], axis=1), sr=sr)
    assert np.all(np.isfinite(quiet_strip)) and float(np.sqrt(np.mean(quiet_strip[s0:s1] ** 2))) > 0.02


def test_round13_ci_lint_decimal_guards_post_pack_and_single_pass_keyframes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#7-#11: CI/pre-commit run script_lint; Decimal rejects kwargs/NaN; SRT no overlap; clean bridge; 1-pass keyframes."""
    for rel in (".github/workflows/ci.yml", ".githooks/pre-commit"):
        assert "scripts.script_lint" in (ROOT / rel).read_text(encoding="utf-8")

    errs = verify_computed_formulas({
        "kw": {"expr": "round(1.234, ndigits=2)", "expected": "1.23"},
        "nan_exp": {"expr": "1 + 1", "expected": "NaN"},
        "neg_tol": {"expr": "1 + 1", "expected": "2", "tol": "-0.1"},
    })
    assert len(errs) == 3

    # #9: closing_bridge leading ellipses stripped from hook-variant loop_bridge.full_sentence
    ep1 = json.loads((ROOT / "episodes/ep001_free_shipping_tax/1_script.json").read_text(encoding="utf-8"))
    vp1 = build_hook_variant_script(ep1, {"label": "v1", "b01_text": "is the word free."})
    assert "..." not in vp1["loop_bridge"]["full_sentence"]

    # #10: SRT never emits overlapping end > next_start on tightly spaced chunks
    srt = build_srt({"words": [
        {"beat_id": "B01", "display": "Extraordinary", "start_ms": 500.0, "onset_ms": 500.0, "end_ms": 540.0},
        {"beat_id": "B01", "display": "reconsolidation", "start_ms": 545.0, "onset_ms": 545.0, "end_ms": 900.0},
    ]})
    blocks = [b.splitlines() for b in srt.strip().split("\n\n")]
    end1 = blocks[0][1].split(" --> ")[1]
    start2 = blocks[1][1].split(" --> ")[0]
    assert end1 <= start2, f"Overlapping SRT cues: {end1} > {start2}"

    # #11: _extract_keyframes uses 1 ffprobe + 1 ffmpeg pass (2 subprocesses total, not 9)
    vid = tmp_path / "clip.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
         "testsrc2=size=320x180:rate=30:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(vid)],
        check=True,
    )
    real_run, calls = subprocess.run, []
    monkeypatch.setattr(qa_engine.subprocess, "run", lambda cmd, *a, **kw: (calls.append(cmd) or real_run(cmd, *a, **kw)))
    kfs = qa_engine._extract_keyframes(vid, tmp_path / "kfs", count=8)
    assert len(kfs) == 8 and len(calls) == 2
