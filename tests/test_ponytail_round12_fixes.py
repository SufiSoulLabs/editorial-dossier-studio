#!/usr/bin/env python3
"""Focused regression tests for Ponytail repo audit round 12 fixes (#1-#9)."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from scripts.ffmpeg_metrics import audit_cut_and_tail_frames
from scripts.growth_ops import cmd_init, cmd_log
from scripts.post_pack import build_hook_variant_script, build_srt
from scripts.scene_grammar import prior_history_rows
from scripts.script_lint import _split_sentences, compute_fk_grade, lint_script

ROOT = Path(__file__).resolve().parent.parent


def _node_json(js_code: str) -> object:
    proc = subprocess.run(["node", "-e", js_code], cwd=ROOT, capture_output=True, text=True, check=True)
    return json.loads(proc.stdout.strip())


def test_round12_gitignore_ci_and_precommit_support_hook_variants() -> None:
    """#1: hook_variants/*/1_script.json is trackable in git and validated by CI + pre-commit."""
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "episodes/*/hook_variants/" not in gi
    assert "episodes/*/hook_variants/*/*" in gi
    assert "!episodes/*/hook_variants/*/1_script.json" in gi

    # git check-ignore confirms 1_script.json is NOT ignored while generated video/audio ARE ignored
    p_script = subprocess.run(
        ["git", "check-ignore", "episodes/ep006_airline_miles_bank/hook_variants/v1/1_script.json"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert p_script.returncode == 1, "hook_variants/*/1_script.json must NOT be gitignored"
    p_media = subprocess.run(
        ["git", "check-ignore", "episodes/ep006_airline_miles_bank/hook_variants/v1/4_video.mp4"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert p_media.returncode == 0, "Generated hook_variants media MUST remain gitignored"

    for path in (ROOT / ".github/workflows/ci.yml", ROOT / ".githooks/pre-commit"):
        txt = path.read_text(encoding="utf-8")
        assert "episodes/*/hook_variants/*/1_script.json" in txt and "shopt -s nullglob" in txt


def test_round12_caption_numbers_and_sentence_end_preposition_chunking() -> None:
    """#2, #3, #4: 'A $100 ticket', 'in one month', 'nineteen-fifty' not '1950', and sentence-end prepositions."""
    js = r"""
    global.window = {};
    require('./web/kinetic_widgets.js');
    const KW = window.KineticWidgets;
    const fmt = (s) => KW.formatDisplayWords(
      s.split(' ').map((d, i) => ({ display: d, start_ms: i * 100, end_ms: (i + 1) * 100 }))
    ).map((w) => w.display).join(' ');
    const words = ['What', 'you', 'pay', 'for', 'Every', 'single', 'year'].map((d, i) => ({
      display: d, start_ms: i * 100, end_ms: (i + 1) * 100, ...(i === 3 ? { pause_after: true } : {})
    }));
    const chunks = KW.chunkCaptionWords(words, 4).map(([a, b]) => words.slice(a, b).map((w) => w.display).join(' '));
    const words5 = ['What', 'you', 'pay', 'for', 'Stop'].map((d, i) => ({
      display: d, start_ms: i * 100, end_ms: (i + 1) * 100, ...(i === 3 ? { pause_after: true } : {})
    }));
    const chunks5 = KW.chunkCaptionWords(words5, 4).map(([a, b]) => words5.slice(a, b).map((w) => w.display).join(' '));
    console.log(JSON.stringify({
      ep6_b04: fmt('A hundred dollar ticket leaves just five dollars.'),
      plural_a: fmt('a hundred dollars'),
      one_mo_noun: fmt('in one month you pay'),
      one_mo_hyph: fmt('one-month trial'),
      ep1_b03: fmt('Meanwhile a fourteen-dollar mug became nineteen-fifty.'),
      ep1_b11: fmt('and free costs a home fourteen-twenty a year'),
      yr_in: fmt('In nineteen-ninety-eight, prices rose'),
      yr_since: fmt('Since twenty-nineteen, drift'),
      chunks,
      chunks5,
    }));
    """
    res = _node_json(js)
    assert isinstance(res, dict)
    assert res["ep6_b04"] == "A $100 ticket leaves just $5."
    assert res["plural_a"] == "$100"
    assert res["one_mo_noun"] == "in one month you pay"
    assert res["one_mo_hyph"] == "1-mo trial"
    assert res["ep1_b03"] == "Meanwhile a $14 mug became nineteen-fifty."
    assert res["ep1_b11"] == "and free costs a home 1,420 a year"
    assert res["yr_in"] == "In 1998, prices rose"
    assert res["yr_since"] == "Since 2019, drift"
    assert res["chunks"] == ["What you pay for", "Every single year"]
    assert res["chunks5"] == ["What you pay for", "Stop"]

    # Same sentence-end preposition fix in Python SRT builder
    srt_words = [
        {"beat_id": "B01", "display": w, "start_ms": i * 200.0, "onset_ms": i * 200.0, "end_ms": (i + 1) * 200.0}
        for i, w in enumerate(["What", "you", "pay", "for", "Every", "single", "year"])
    ]
    srt = build_srt({"words": srt_words}, {"stages": [{"beats": [{"beat_id": "B01", "text": "What you pay for. Every single year."}]}]})
    srt_lines = [blk.splitlines()[2] for blk in srt.strip().split("\n\n")]
    assert srt_lines == ["What you pay for", "Every single year"]


def test_round12_script_lint_prior_history_and_decimal_sentence_split(tmp_path: Path) -> None:
    """#5 & #6: prior-only history (incl. _hook_ + score_arc) and decimal/U.S.-safe sentence splitting."""
    for ep_rel in ("episodes/ep001_free_shipping_tax/1_script.json", "episodes/ep002_memory_rewrite/1_script.json"):
        ep = json.loads((ROOT / ep_rel).read_text(encoding="utf-8"))
        assert not any("last 3 episodes" in w for w in lint_script(ep)["warnings"]), ep_rel

    ep6 = json.loads((ROOT / "episodes/ep006_airline_miles_bank/1_script.json").read_text(encoding="utf-8"))
    vp = build_hook_variant_script(ep6, {"label": "v1_bank", "b01_text": "They are banks with wings."})
    assert not any("last 3 episodes" in w for w in lint_script(vp)["warnings"])

    # ep007 with fresh score_arc is not falsely flagged against history.jsonl (all 6 rows now have score_arc)
    ep7 = {**ep6, "episode_id": "ep007_fresh_arc", "audio_mood": {"key": "Dm", "bpm": 68, "arc": "quiet_elegy"}}
    assert len(prior_history_rows("ep007_fresh_arc")) == 6
    assert not any("last 3 episodes" in w for w in lint_script(ep7)["warnings"])

    # Decimal figures & U.S. abbreviations do not split into fake sentences
    sample = "A ceramic mug jumps from $14.00 to $19.50 in the U.S. economy."
    assert len(_split_sentences(sample)) == 1
    fk_dec = compute_fk_grade(sample)
    fk_plain = compute_fk_grade("A ceramic mug jumps from $14 to $19 in the US economy.")
    assert abs(fk_dec - fk_plain) <= 0.2 and fk_dec >= 5.5, f"Decimals/U.S. skewed FK: {fk_dec} vs {fk_plain}"
    long_dec = {
        "episode_id": "ep099_runon",
        "stages": [{"stage_id": "S1", "world": "slate", "beats": [{
            "beat_id": "B01",
            "text": "Your $5.75 coffee costs $0.38 in U.S. beans every morning while banks charge 6.42% interest on $1.07 million every single year.",
        }]}],
    }
    assert any("average sentence length" in w for w in lint_script(long_dec)["warnings"])


def test_round12_growth_calendar_multi_platform_and_single_pass_cut_audit(tmp_path: Path, monkeypatch) -> None:
    """#7 & #9: Calendar preserves per-platform metrics; cut-frame audit uses 1 FFmpeg pass instead of 15."""
    ws = tmp_path / "growth"
    cmd_init(ws)
    cmd_log(ws, argparse.Namespace(
        episode="ep001_free_shipping_tax", platform="ig", pillar="Hidden Mechanism",
        hook_type="Hidden Cost Receipt", hook="Hook", views=250_000, hold3s=84.0, avg_watch=102.0,
        sends=7_000, saves=3_000, follows=2_500, viewed_pct=None, drop_second=None,
    ))
    cmd_log(ws, argparse.Namespace(
        episode="ep001_free_shipping_tax", platform="tt", pillar="Hidden Mechanism",
        hook_type="Hidden Cost Receipt", hook="Hook", views=1_500, hold3s=55.0, avg_watch=60.0,
        sends=10, saves=5, follows=3, viewed_pct=None, drop_second=None,
    ))
    cal = json.loads((ws / "series_calendar.json").read_text(encoding="utf-8"))
    metrics = cal["sprint"][0]["metrics"]
    assert metrics["ig"]["views"] == 250_000 and metrics["ig"]["tier"] == "BREAKOUT_WINNER"
    assert metrics["tt"]["views"] == 1_500 and metrics["tt"]["tier"] == "HOOK_LEAK"

    # Single-pass cut-frame audit: 3 cuts (15 frames) -> only 2 ffmpeg calls total (1 tail PNG + 1 batched cut pass)
    vid = tmp_path / "clip.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
         "testsrc2=size=1080x1920:rate=30:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(vid)],
        check=True,
    )
    import scripts.ffmpeg_metrics as fm

    real_run, calls = subprocess.run, []
    monkeypatch.setattr(fm.subprocess, "run", lambda cmd, *a, **kw: (calls.append(cmd) or real_run(cmd, *a, **kw)))
    # Minimal PIL stub using ffmpeg rawvideo so Pillow is not required locally
    import sys, types, numpy as np

    class _Img:
        def __init__(self, arr: np.ndarray) -> None: self._a = arr
        def convert(self, _m: str): return self
        def __array__(self, dtype=None): return self._a.astype(dtype) if dtype is not None else self._a

    def _open(p: Path):
        raw = real_run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], capture_output=True, check=True).stdout
        return _Img(np.frombuffer(raw, dtype=np.uint8).reshape(1920, 1080, 3))

    pil_m, img_m = types.ModuleType("PIL"), types.ModuleType("PIL.Image")
    img_m.open = _open  # type: ignore[attr-defined]
    pil_m.Image = img_m  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "PIL", pil_m)
    monkeypatch.setitem(sys.modules, "PIL.Image", img_m)

    direction = {
        "fps": 30, "total_frames": 60,
        "stages": [{"stage_id": "S1", "start_frame": 0}, {"stage_id": "S2", "start_frame": 15},
                   {"stage_id": "S3", "start_frame": 30}, {"stage_id": "S4", "start_frame": 45}],
    }
    res = audit_cut_and_tail_frames(vid, direction, tmp_path, ocr_fn=lambda _p: ([[None, "OK", 0.99]], None))
    assert res["cuts_zero_blank"] is True and res["cut_frames_checked"] == 15
    assert len(calls) == 2, f"Expected 2 ffmpeg calls (tail + 1 batched cut pass), got {len(calls)}"
