#!/usr/bin/env python3
"""Offline tests for high-ROI social-media-video-agent adaptations (script_lint, post_pack, growth_ops)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

import pytest

from scripts.growth_ops import (
    cmd_add_outlier,
    cmd_diagnose,
    cmd_init,
    cmd_log,
    cmd_log_ab,
    cmd_rebalance,
    cmd_schedule,
    cmd_score_topics,
    score_topic,
)
from scripts.post_pack import build_hook_variant_script, build_srt, crop_cover_4x5, generate_post_pack
from scripts.script_lint import compute_fk_grade, lint_script, verify_computed_formulas

ROOT = Path(__file__).resolve().parent.parent


def test_script_lint_decimal_formulas_slop_fk_and_real_episodes() -> None:
    """AST-safe Decimal math verifier, AI-slop ban, FK readability, weak openers, and all 6 real episodes."""
    assert verify_computed_formulas({
        "net": {"expr": "round(5.75 - 0.38, 2)", "expected": "5.37"},
        "mult": {"expr": "round(5.75 / 0.38, 1)", "expected": "15.1"},
        "pct": {"expr": "round((net / 5.75) * 100, 1)", "expected": "93.4"},
    }) == []
    bad_math = verify_computed_formulas({
        "wrong": {"expr": "10 - 3", "expected": "8"},
        "unsafe": {"expr": "__import__('os').system('echo hi')", "expected": "0"},
        "huge_pow": {"expr": "2 ** 99", "expected": "0"},
    })
    assert len(bad_math) == 3

    assert 4.0 <= compute_fk_grade("Every morning you hand a cafe five dollars for thirty-eight cents of coffee beans. The rest pays for real estate.") <= 8.5
    assert compute_fk_grade("Organizational macroeconomic operationalization necessitates multifaceted institutionalization.") > 12.0

    sloppy = {
        "episode_id": "ep099_slop",
        "title": "A" * 70,
        "stages": [
            {"stage_id": "S1", "world": "paper", "beats": [
                {"beat_id": "B01", "text": "Hey guys, let's delve into the dark truth tapestry of hidden fees today."},
                {"beat_id": "B02", "text": "Most people don't realize this game-changer is quietly reshaping everything."},
            ], "scene_graph": {"actors": [{"id": "a1", "headline_serif": "Hey guys, let's delve into the dark truth tapestry of hidden fees today"}]}},
            {"stage_id": "S2", "world": "paper", "beats": [
                {"beat_id": "B03", "text": "Wait until the end. Like and subscribe. Thanks for watching."},
            ]},
        ],
        "computed_formulas": {"bad": {"expr": "1 + 1", "expected": "3"}},
        "social_metadata": {
            "instagram_caption": "Save this and comment below and follow for more " + "x" * 110,
            "hashtags": ["#fyp", "#viral", "#finance", "#money", "#airlines", "#math", "#credit", "#extra"],
        },
    }
    rep = lint_script(sloppy)
    assert rep["viral_score"] < 50
    assert "delve" in rep["slop_hits"] and "tapestry" in rep["slop_hits"]
    assert len(rep["math_errors"]) == 1
    assert rep["clean_tags"] == ["#finance", "#money", "#airlines", "#math", "#credit"]
    assert rep["ig_fold_preview"].endswith("... more")

    # Every committed episode passes lint without math errors or AI-slop hits
    for ep_script in sorted((ROOT / "episodes").glob("*/1_script.json")):
        ep_rep = lint_script(json.loads(ep_script.read_text(encoding="utf-8")))
        assert ep_rep["math_errors"] == [], f"{ep_script}: {ep_rep['math_errors']}"
        assert ep_rep["slop_hits"] == [], f"{ep_script}: {ep_rep['slop_hits']}"


def test_post_pack_srt_4x5_crop_hook_variants_and_markdown(tmp_path: Path) -> None:
    """SRT clause/orphan/dangle chunking, FFmpeg 4:5 cover crop, validated hook variants, and 4_post_pack.md."""
    ep6 = json.loads((ROOT / "episodes/ep006_airline_miles_bank/1_script.json").read_text(encoding="utf-8"))
    ep6["social_metadata"] = {
        "instagram_caption": "Airlines make 10x more selling miles than flying jets. Look at the 10-K filing.",
        "youtube_title": "Airlines Aren't Airlines: The $7B Miles Bank",
        "youtube_description": "Forensic breakdown of frequent flyer economics.",
        "tiktok_caption": "Why airlines are really banks with wings.",
        "hashtags": ["#fyp", "#airlines", "#consumermath", "#exhibitb", "#finance", "#miles", "#overflow"],
        "send_persona": "Friend who hoards airline points: 'Read why they love selling you miles.'",
        "pinned_comment": "How many unredeemed airline miles are sitting in your account right now?",
    }
    ep6["hook_variants"] = [
        {
            "label": "v1_bank",
            "b01_text": "They are banks with wings.",
            "cover_headline": "BANKS WITH WINGS",
            "cover_hero_stat": "$7B",
        }
    ]
    ep_dir = tmp_path / "ep006"
    ep_dir.mkdir()
    script_p = ep_dir / "1_script.json"
    script_p.write_text(json.dumps(ep6, indent=2), encoding="utf-8")

    # Build deterministic 2_words.json with clause punctuation in script text & a dangling article
    words_doc = {
        "words": [
            {"beat_id": "B01", "text": "They", "start_ms": 100.0, "onset_ms": 95.0, "end_ms": 260.0},
            {"beat_id": "B01", "text": "are", "start_ms": 270.0, "onset_ms": 265.0, "end_ms": 400.0},
            {"beat_id": "B01", "text": "really", "start_ms": 410.0, "onset_ms": 405.0, "end_ms": 620.0},
            {"beat_id": "B01", "text": "banks", "start_ms": 630.0, "onset_ms": 625.0, "end_ms": 880.0},
            {"beat_id": "B01", "text": "with", "start_ms": 890.0, "onset_ms": 885.0, "end_ms": 1050.0},
            {"beat_id": "B01", "text": "wings", "start_ms": 1060.0, "onset_ms": 1055.0, "end_ms": 1350.0},
        ]
    }
    (ep_dir / "2_words.json").write_text(json.dumps(words_doc), encoding="utf-8")
    srt = build_srt(words_doc, ep6)
    assert "00:00:00,095 -->" in srt
    assert "They are really\n" in srt or "They are really banks\n" in srt
    # Must not leave a 1-word orphan ("wings" alone) or dangling "with" at end of chunk 1
    srt_lines = [blk.splitlines()[2] for blk in srt.strip().split("\n\n")]
    assert all(not ln.endswith(" with") for ln in srt_lines[:-1])
    assert len(srt_lines[-1].split()) >= 2

    # Generate a real 1080x1920 PNG via ffmpeg and verify 4:5 crop matches safe_zones_2026.json (1080x1350)
    cov_p = ep_dir / "4_cover.png"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=#F7F3EA:s=1080x1920:d=0.1", "-frames:v", "1", str(cov_p)],
        check=True,
    )
    cov_4x5 = crop_cover_4x5(cov_p, ep_dir / "4_cover_4x5.png")
    probe = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", str(cov_4x5)],
        text=True,
    ))
    assert probe["streams"][0] == {"width": 1080, "height": 1350}

    # Verify hook variant script validates cleanly and syncs loop_bridge.full_sentence
    vp = build_hook_variant_script(ep6, ep6["hook_variants"][0])
    assert vp["episode_id"] == "ep006_airline_miles_bank_hook_v1_bank"
    assert vp["stages"][0]["beats"][0]["text"] == "They are banks with wings."
    assert vp["cover"]["headline"] == "BANKS WITH WINGS"
    assert "banks with wings" in vp["loop_bridge"]["full_sentence"].lower()

    # Full post_pack generation including --emit-variants
    (ep_dir / "5_qa.json").write_text(json.dumps({
        "status": "PASS",
        "gates": {
            "gate_1_audio_voice_silence": {"ebur128": {"integrated_lufs": -14.0}},
            "gate_4_hostile_3p2m_vmaf_ocr": {"vmaf_mean": 96.4, "hostile_ocr_legible_frames_pct": 100.0},
        },
    }), encoding="utf-8")
    out = generate_post_pack(script_p, emit_variants=True)
    assert set(out["written"]) == {"4_captions.srt", "4_cover_4x5.png", "4_post_pack.md"}
    assert out["variant_scripts"] == ["hook_variants/v1_bank/1_script.json"]
    assert (ep_dir / "hook_variants/v1_bank/1_script.json").exists()
    md = (ep_dir / "4_post_pack.md").read_text(encoding="utf-8")
    assert "Trial Reel A/B Hook Matrix" in md and "VMAF `96.4`" in md and "#fyp" not in md


def test_growth_ops_full_closed_loop_lifecycle(tmp_path: Path) -> None:
    """End-to-end closed-loop Growth OS: init -> score-topics -> add-outlier -> log -> log-ab -> rebalance -> diagnose -> schedule."""
    ws = tmp_path / "growth"
    init_res = cmd_init(ws, handle="@EXHIBITB")
    assert init_res["days"] == 60 and (ws / "series_calendar.json").exists()

    cand_p = tmp_path / "candidates.json"
    cand_p.write_text(json.dumps([
        {"topic": "Hospital $40 Tylenol Chargemaster", "everyday_villain": 19, "math_delta": 20, "frame0_visual": 18, "dm_send_reflex": 19, "sequel_depth": 18},
        {"topic": "Obscure Bond Curve Mechanics", "everyday_villain": 5, "math_delta": 10, "frame0_visual": 6, "dm_send_reflex": 4, "sequel_depth": 8},
    ]), encoding="utf-8")
    ranked = cmd_score_topics(ws, cand_p)
    assert ranked[0]["verdict"] == "PRIORITY" and ranked[0]["viral_score"] == 94
    assert ranked[1]["verdict"] == "HOLD" and score_topic({"topic": "x"})["viral_score"] == 50

    out_res = cmd_add_outlier(
        ws, topic="Airport Water 800% Markup", outlier_views=1_800_000, channel_avg_views=120_000,
        hook="Your $6 airport water costs 19 cents to bottle.", pillar="Receipt / Teardown",
    )
    assert out_res["outlier_multiplier"] == 15.0 and out_res["breakout_outlier"] is True

    # Log a HOOK_LEAK episode and a BREAKOUT_WINNER episode
    leak = cmd_log(ws, argparse.Namespace(
        episode="ep001", platform="ig", pillar="Hidden Mechanism", hook_type="Design Conspiracy",
        hook="", views=12_000, hold3s=58.0, avg_watch=70.0, sends=120, saves=80, follows=50,
        viewed_pct=None, drop_second=2.1,
    ))
    assert leak["tier"] == "HOOK_LEAK" and leak["sequels_auto_queued"] == 0

    win = cmd_log(ws, argparse.Namespace(
        episode="ep002", platform="ig", pillar="Receipt / Teardown", hook_type="Hidden Cost Receipt",
        hook="Your $5.75 latte has 38 cents of coffee.", views=250_000, hold3s=84.0, avg_watch=108.0,
        sends=8_500, saves=4_200, follows=3_200, viewed_pct=None, drop_second=None,
    ))
    assert win["tier"] == "BREAKOUT_WINNER" and win["sequels_auto_queued"] == 2
    assert "Your $5.75 latte" in (ws / "hook_swipe_file.md").read_text(encoding="utf-8")

    # Trial Reel A/B statistical winner
    ab = cmd_log_ab(
        ws, "ep003",
        ["control:520:71:1.6:82", "v1:550:84:3.1:102"],
        ["v1:Airlines are banks with wings."],
    )
    assert ab["winner"] == "v1" and ab["statistically_clear"] is True
    assert ab["promote_video"] == "hook_variants/v1/4_video.mp4"

    # 70/20/10 rebalance preserves the 2 HIGH_SEQUEL slots and shifts remaining slots to winning pillar
    reb = cmd_rebalance(ws)
    assert reb["allocation"]["70%"] == "Receipt / Teardown" and reb["rebalanced_slots"] > 50
    cal = json.loads((ws / "series_calendar.json").read_text(encoding="utf-8"))
    high_seq = [e for e in cal["sprint"] if e["priority"] == "HIGH_SEQUEL"]
    assert len(high_seq) == 2

    diag = cmd_diagnose(ws)
    assert diag["episodes_logged"] == 2 and diag["top_pillar"]["name"] == "Receipt / Teardown"
    assert (ws / "weekly_postmortem.md").exists()

    sch = cmd_schedule(ws, days=14)
    assert sch["scheduled_days"] == 14 and (ws / "schedule.csv").exists() and (ws / "next_episode_brief.md").exists()
    assert "HIGH_SEQUEL" in (ws / "next_episode_brief.md").read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid --variant"):
        cmd_log_ab(ws, "ep003", ["bad_spec"])
