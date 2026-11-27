"""Offline contract tests for reel-maker (zero Modal credits burned)."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from scripts.align_onset import refine_words_with_1ms_onsets
from scripts.budget import (
    BudgetExceededError,
    check_budget_before_dispatch,
    record_modal_usage,
)
from scripts.direct import compile_direction
from scripts.score_engine import SR, mix_and_master_episode
from scripts.validate import validate_script

ROOT = Path(__file__).resolve().parent.parent
EP1_SCRIPT = ROOT / "episodes/ep001_free_shipping_tax/1_script.json"
FIXTURE_SCRIPT = ROOT / "tests/fixture_script.json"


def _hex_to_rel_lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _wcag_ratio(c1: str, c2: str) -> float:
    l1, l2 = _hex_to_rel_lum(c1), _hex_to_rel_lum(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def test_episode1_and_fixture_schema_pass() -> None:
    ep1 = json.loads(EP1_SCRIPT.read_text(encoding="utf-8"))
    res = validate_script(ep1)
    assert res["status"] == "PASS"
    assert res["stages"] == 4
    assert res["beats"] == 16
    assert res["spoken_words"] == 97
    assert 130.0 <= res["active_wpm"] <= 170.0
    assert res["pre_silence_beat"] == ("B11", 260)

    fix = json.loads(FIXTURE_SCRIPT.read_text(encoding="utf-8"))
    res_fix = validate_script(fix)
    assert res_fix["status"] == "PASS"


def test_validator_rejects_bad_dsl_wpm_cta_and_silence() -> None:
    base = json.loads(EP1_SCRIPT.read_text(encoding="utf-8"))

    # 1. Invalid action.target not in payload
    bad_dsl = copy.deepcopy(base)
    bad_dsl["stages"][0]["beats"][0]["action"]["target"] = "nonexistent_id"
    with pytest.raises(ValueError, match="not found in S1.payload"):
        validate_script(bad_dsl)

    # 2. Banned CTA string
    bad_cta = copy.deepcopy(base)
    bad_cta["stages"][0]["beats"][1]["text"] = "Save this reel and follow us now."
    with pytest.raises(ValueError, match="banned engagement-bait CTA"):
        validate_script(bad_cta)

    # 3. WPM outside 130-170
    bad_wpm = copy.deepcopy(base)
    bad_wpm["target_duration_s"] = 35.0  # pushes active WPM > 190
    with pytest.raises(ValueError, match="outside 130..170 WPM"):
        validate_script(bad_wpm)

    # 4. Two pre_silence_ms beats (must be strictly 1)
    bad_sil = copy.deepcopy(base)
    bad_sil["stages"][0]["beats"][2]["pre_silence_ms"] = 250
    with pytest.raises(ValueError, match="Exactly 1 beat must declare pre_silence_ms"):
        validate_script(bad_sil)


def test_safe_zones_3_lanes_no_overlap_and_gutters() -> None:
    sz = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
    box = sz["safe_box"]
    assert box["x_min"] == 64 and box["x_max"] == 888
    assert box["y_min"] == 270 and box["y_max"] == 1375
    gutter = sz["gutter_px"]
    assert gutter >= 24

    l1 = sz["lanes"]["lane_1_headline"]
    l2 = sz["lanes"]["lane_2_proof"]
    l3 = sz["lanes"]["lane_3_captions"]
    for lane in (l1, l2, l3):
        assert lane["x_min"] >= box["x_min"] and lane["x_max"] <= box["x_max"]
        assert lane["y_min"] >= box["y_min"] and lane["y_max"] <= box["y_max"]
        assert lane["y_max"] > lane["y_min"]
    # Strict non-overlap + >= 24px gutters
    assert l2["y_min"] - l1["y_max"] >= gutter
    assert l3["y_min"] - l2["y_max"] >= gutter
    # 2026 IG 3:4 & 4:5 profile crops
    assert sz["ig_profile_crops"]["grid_3_4"]["height"] == 1440
    assert sz["ig_profile_crops"]["feed_4_5"]["height"] == 1350


def test_wcag_role_aware_tokens_css() -> None:
    css = (ROOT / "web/tokens.css").read_text(encoding="utf-8")
    tokens = dict(re.findall(r"(--[a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})", css))
    # Body & captions AAA >= 7.0:1
    assert _wcag_ratio(tokens["--noir-ink"], tokens["--noir-bg"]) >= 7.0
    assert _wcag_ratio(tokens["--editorial-ink"], tokens["--editorial-bg"]) >= 7.0
    # Editorial brass micro-text rides ink pill >= 4.5:1 (actual ~9.8:1)
    assert _wcag_ratio(tokens["--editorial-pill-brass"], tokens["--editorial-pill-bg"]) >= 4.5
    # Graphical accents/hairlines AA UI >= 3.0:1
    assert _wcag_ratio(tokens["--editorial-brass-ui"], tokens["--editorial-bg"]) >= 3.0
    assert _wcag_ratio(tokens["--noir-brass"], tokens["--noir-bg"]) >= 7.0
    # Offline fonts only (no CDN urls)
    assert "http://" not in css and "https://" not in css
    assert "font-display: block" in css


def test_budget_soft_halt_and_hard_ceiling(tmp_path: Path) -> None:
    bpath = tmp_path / "budget.json"
    record_modal_usage("audio", "audio_l4", 72600.0, "ep_heavy", path=bpath, month="2026-11")
    # 72600 * 0.00027504 = $19.9679 -> adding 150s ($0.0413) crosses $20.00 soft-halt
    with pytest.raises(BudgetExceededError, match="SOFT-HALT TRIGGERED"):
        check_budget_before_dispatch("audio_l4", 150.0, path=bpath, month="2026-11")

    # Explicit override allowed below $30 ceiling
    ok = check_budget_before_dispatch(
        "audio_l4", 150.0, path=bpath, month="2026-11", override_soft_halt=True
    )
    assert ok["projected_usd"] < 30.0

    # Hard ceiling ($30) blocks even with override
    with pytest.raises(BudgetExceededError, match="HARD CEILING BLOCK"):
        check_budget_before_dispatch(
            "audio_l4", 40000.0, path=bpath, month="2026-11", override_soft_halt=True
        )


def test_license_manifest_spdx_and_sha256_integrity() -> None:
    manifest = json.loads((ROOT / "references/license_manifest.json").read_text(encoding="utf-8"))
    allowed = set(manifest["allowed_spdx"])
    for m in manifest["models"]:
        assert m["spdx"] in allowed, f"Disallowed model license: {m}"
        assert "NC" not in m["spdx"]

    assert len(manifest["bundled_assets"]) >= 25
    for asset in manifest["bundled_assets"]:
        assert asset["spdx"] in allowed
        p = ROOT / asset["path"]
        assert p.exists(), f"Missing bundled asset: {p}"
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        assert actual == asset["sha256"], f"SHA-256 mismatch for {asset['path']}"
        if p.suffix == ".wav":
            data, _ = sf.read(p, dtype="float32")
            assert np.isfinite(data).all(), f"NaN/Inf detected in {asset['path']}"


def test_stage_b_1ms_onset_snapper_accuracy() -> None:
    # Synthesize 2 seconds @ 48 kHz with crisp consonant-like burst at exact 512.0 ms
    n = SR * 2
    rng = np.random.default_rng(99)
    sig = np.zeros(n, dtype=np.float32)
    true_onset_ms = 512.0
    i0 = int(round(true_onset_ms * SR / 1000.0))
    burst_len = int(SR * 0.08)
    t = np.arange(burst_len) / SR
    sig[i0 : i0 + burst_len] = rng.standard_normal(burst_len) * np.exp(-t * 30.0) * 0.8

    # Feed coarse Stage-A timestamp intentionally off by -12 ms (simulating 20ms CTC quantization)
    coarse = [{"id": "w_001", "beat_id": "B01", "display": "free", "start_ms": 500.0, "end_ms": 620.0}]
    refined = refine_words_with_1ms_onsets(sig, SR, coarse)
    err_ms = abs(refined[0]["onset_ms"] - true_onset_ms)
    assert err_ms <= 3.0, f"Onset snapper error {err_ms:.2f}ms exceeded tolerance"


def test_score_engine_mastering_and_silence_gate(tmp_path: Path) -> None:
    # Synthetic dry narrator voice (speech-like modulated cadence with natural pauses for LRA 4-7.5 LU)
    script = json.loads(FIXTURE_SCRIPT.read_text(encoding="utf-8"))
    dur_s = 13.5
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(123)
    # Speech-like vocal formants with phrase pauses (dynamic envelope -> realistic LRA)
    carrier = (
        0.55 * np.sin(2 * np.pi * 135 * t)
        + 0.30 * np.sin(2 * np.pi * 270 * t)
        + 0.15 * np.sin(2 * np.pi * 680 * t)
        + 0.05 * rng.standard_normal(n)
    ).astype(np.float32)
    env = np.zeros(n, dtype=np.float32)
    for p0, p1, amp in (
        (0.2, 2.4, 0.25),
        (3.0, 5.2, 0.42),
        (5.7, 7.6, 0.36),
        (8.05, 10.6, 0.50),
        (11.1, 13.2, 0.28),
    ):
        s0, s1 = int(p0 * SR), int(p1 * SR)
        env[s0:s1] = amp * (0.65 + 0.35 * np.sin(2 * np.pi * 3.8 * t[s0:s1]))
    vo = carrier * env
    vo_path = tmp_path / "2_vo_dry.wav"
    sf.write(vo_path, vo, SR, subtype="PCM_24")

    words_doc = {
        "episode_id": script["episode_id"],
        "duration_ms": dur_s * 1000.0,
        "twist_silence_window_ms": {"beat_id": "B04", "start_ms": 7700.0, "end_ms": 7940.0},
        "words": [
            {"id": "w_001", "beat_id": "B01", "display": "costs", "start_ms": 200.0, "end_ms": 500.0, "onset_ms": 202.0},
            {"id": "w_002", "beat_id": "B02", "display": "Two", "start_ms": 3000.0, "end_ms": 3300.0, "onset_ms": 3002.0},
            {"id": "w_003", "beat_id": "B03", "display": "Over", "start_ms": 5700.0, "end_ms": 6000.0, "onset_ms": 5701.0},
            {"id": "w_004", "beat_id": "B04", "display": "thirty-eight", "start_ms": 8050.0, "end_ms": 8450.0, "onset_ms": 8052.0},
            {"id": "w_005", "beat_id": "B05", "display": "Which", "start_ms": 11100.0, "end_ms": 11400.0, "onset_ms": 11101.0},
        ],
    }
    out_wav = tmp_path / "2_audio.wav"
    metrics = mix_and_master_episode(vo_path, words_doc, script, out_wav)
    assert out_wav.exists()
    assert -14.5 <= metrics["integrated_lufs"] <= -13.5, f"LUFS out of range: {metrics}"
    assert metrics["true_peak_dbtp"] <= -1.0, f"True peak > -1.0 dBTP: {metrics}"
    assert metrics["twist_silence_dbfs"] <= -48.0, f"Silence drop too loud: {metrics}"
    assert metrics["loop_seam_delta_db"] < -36.0, f"Loop seam click: {metrics}"


def test_direct_compiler_deterministic_30fps() -> None:
    ep1 = json.loads(EP1_SCRIPT.read_text(encoding="utf-8"))
    sz = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
    # Build realistic Audio-Master word timestamps matching Section 5 beat timing
    timings = [
        ("B01", 0, 1250), ("B02", 1800, 3900), ("B03", 4300, 6700), ("B04", 7300, 9150),
        ("B05", 9400, 12600), ("B06", 12600, 15400), ("B08", 16300, 18100), ("B09", 18100, 20400),
        ("B10", 20400, 24200), ("B11", 24460, 27350), ("B12", 28200, 30000),
        ("B13", 30000, 33000), ("B14", 33600, 36750), ("B15", 37400, 39200), ("B16", 39200, 40000),
    ]
    words = [
        {"id": f"w_{i:03d}", "beat_id": b, "display": "tok", "start_ms": s, "end_ms": e, "onset_ms": s + 2.0}
        for i, (b, s, e) in enumerate(timings, start=1)
    ]
    words_doc = {"duration_ms": 40000.0, "twist_silence_window_ms": {"beat_id": "B11", "start_ms": 24200, "end_ms": 24460}, "words": words}

    d1 = compile_direction(ep1, words_doc, sz)
    d2 = compile_direction(ep1, words_doc, sz)
    assert d1 == d2  # 100% deterministic
    assert d1["fps"] == 30 and d1["total_frames"] == 1200
    assert d1["pacing_stats"]["beat_interval_stdev_s"] >= 0.45
    assert d1["stages"][0]["frame0_staged_pct"] == 80


def test_modal_app_isolation_and_scars_guardrails() -> None:
    src = (ROOT / "modal_app.py").read_text(encoding="utf-8")
    # Zero coupling to legacy repos/volumes
    assert "dollar-mechanics-v2-studio" not in src
    assert "dm-v2-model-cache" not in src
    # SCARS.md Modal guardrails baked in
    assert "HF_HUB_DISABLE_XET" in src
    assert "_safe_volume_reload" in src
    assert "libatomic1" in src
    assert "retries=0" in src
    assert "scaledown_window=2" in src
    assert "ffmpeg-n8.1-latest-linux64-gpl-8.1.tar.xz" in src
    assert '.add_local_python_source("scripts")' in src


def test_single_utterance_loop_split_zero_click() -> None:
    from scripts.vo_assemble import assemble_vo_stem

    ep1 = json.loads(EP1_SCRIPT.read_text(encoding="utf-8"))

    def fake_tts(text: str, _acting: str):
        n = max(4800, len(text.split()) * 7200)
        t = np.arange(n, dtype=np.float32) / 24000.0
        return 0.35 * np.sin(2 * np.pi * 160.0 * t), 24000

    vo_bytes, word_entries, twist_win, seam_db = assemble_vo_stem(ep1, fake_tts)
    assert len(vo_bytes) > 40000
    assert len(word_entries) >= 85
    assert twist_win is not None and twist_win["beat_id"] == "B11"
    assert abs((twist_win["end_ms"] - twist_win["start_ms"]) - 260.0) < 2.0
    assert seam_db < -36.0, f"Single-utterance loop split click too loud: {seam_db} dB"


def test_one_in_one_out_and_file_discipline() -> None:
    modal_src = (ROOT / "modal_app.py").read_text(encoding="utf-8")
    # Losing Kokoro engine & slower snap=True permanently deleted (One In, One Out)
    assert "kokoro" not in modal_src.lower()
    assert "snap=True" not in modal_src
    # Zero Three.js in 2D visual engine (SCARS.md)
    for web_file in (ROOT / "web").glob("*"):
        txt = web_file.read_text(encoding="utf-8").lower()
        assert "three.js" not in txt and "from 'three'" not in txt
    # Simplicity Law: every .py/.js file <= 350 lines
    for p in list((ROOT / "scripts").glob("*.py")) + list((ROOT / "web").glob("*.js")) + [ROOT / "modal_app.py"]:
        n_lines = len(p.read_text(encoding="utf-8").splitlines())
        assert n_lines <= 350, f"{p.name} has {n_lines} lines (> 350 limit)"


