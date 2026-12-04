"""Offline contract, WCAG, AST import-fence & discipline tests for reel-maker ($0 Modal credits)."""
from __future__ import annotations

import ast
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
from scripts.vo_assemble import assemble_vo_stem, split_loop_utterance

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
    assert validate_script(fix)["status"] == "PASS"


def test_validator_rejects_bad_dsl_wpm_cta_and_silence() -> None:
    base = json.loads(EP1_SCRIPT.read_text(encoding="utf-8"))

    bad_dsl = copy.deepcopy(base)
    bad_dsl["stages"][0]["beats"][0]["action"]["target"] = "nonexistent_id"
    with pytest.raises(ValueError, match="not found in S1.payload"):
        validate_script(bad_dsl)

    bad_cta = copy.deepcopy(base)
    bad_cta["stages"][0]["beats"][1]["text"] = "Save this reel and follow us now."
    with pytest.raises(ValueError, match="banned engagement-bait CTA"):
        validate_script(bad_cta)

    bad_wpm = copy.deepcopy(base)
    bad_wpm["target_duration_s"] = 35.0
    with pytest.raises(ValueError, match="outside 130..170 WPM"):
        validate_script(bad_wpm)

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

    l1, l2, l3 = sz["lanes"]["lane_1_headline"], sz["lanes"]["lane_2_proof"], sz["lanes"]["lane_3_captions"]
    for lane in (l1, l2, l3):
        assert lane["x_min"] >= box["x_min"] and lane["x_max"] <= box["x_max"]
        assert lane["y_min"] >= box["y_min"] and lane["y_max"] <= box["y_max"]
    assert l2["y_min"] - l1["y_max"] >= gutter
    assert l3["y_min"] - l2["y_max"] >= gutter
    assert sz["ig_profile_crops"]["grid_3_4"]["height"] == 1440
    assert sz["ig_profile_crops"]["feed_4_5"]["height"] == 1350


def test_wcag_bright_daylight_and_blueprint_slate_tokens() -> None:
    css = (ROOT / "web/tokens.css").read_text(encoding="utf-8")
    tokens = dict(re.findall(r"(--[a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})", css))
    # Zero flat obsidian black (#0B0F17)
    assert "#0B0F17" not in css.upper()
    # Daylight Ivory & Sunlit Paper AAA/AA contrast
    assert _wcag_ratio(tokens["--day-ink"], tokens["--day-bg"]) >= 7.0
    assert _wcag_ratio(tokens["--day-ink"], tokens["--day-paper-bg"]) >= 7.0
    assert _wcag_ratio(tokens["--day-loss"], tokens["--day-bg"]) >= 4.5
    assert _wcag_ratio(tokens["--day-gain"], tokens["--day-bg"]) >= 4.5
    assert _wcag_ratio(tokens["--day-brass"], tokens["--day-bg"]) >= 4.5
    # Luminous Blueprint Slate + Floating Paper Cards AAA/AA contrast
    assert _wcag_ratio(tokens["--slate-ink"], tokens["--slate-bg"]) >= 7.0
    assert _wcag_ratio(tokens["--slate-brass"], tokens["--slate-bg"]) >= 7.0
    assert _wcag_ratio(tokens["--day-ink"], tokens["--slate-card"]) >= 7.0
    assert "http://" not in css and "https://" not in css
    assert "font-display: block" in css


def test_budget_soft_halt_and_hard_ceiling(tmp_path: Path) -> None:
    bpath = tmp_path / "budget.json"
    record_modal_usage("audio", "audio_l4", 72600.0, "ep_heavy", path=bpath, month="2026-11")
    with pytest.raises(BudgetExceededError, match="SOFT-HALT TRIGGERED"):
        check_budget_before_dispatch("audio_l4", 150.0, path=bpath, month="2026-11")
    ok = check_budget_before_dispatch("audio_l4", 150.0, path=bpath, month="2026-11", override_soft_halt=True)
    assert ok["projected_usd"] < 30.0
    with pytest.raises(BudgetExceededError, match="HARD CEILING BLOCK"):
        check_budget_before_dispatch("audio_l4", 40000.0, path=bpath, month="2026-11", override_soft_halt=True)


def test_license_manifest_spdx_and_sha256_integrity() -> None:
    manifest = json.loads((ROOT / "references/license_manifest.json").read_text(encoding="utf-8"))
    allowed = set(manifest["allowed_spdx"])
    for m in manifest["models"]:
        assert m["spdx"] in allowed and "NC" not in m["spdx"]
    assert len(manifest["bundled_assets"]) >= 25
    for asset in manifest["bundled_assets"]:
        assert asset["spdx"] in allowed
        p = ROOT / asset["path"]
        assert p.exists()
        assert hashlib.sha256(p.read_bytes()).hexdigest() == asset["sha256"]
        if p.suffix == ".wav":
            data, _ = sf.read(p, dtype="float32")
            assert np.isfinite(data).all()


def test_stage_b_1ms_onset_snapper_accuracy() -> None:
    n = SR * 2
    rng = np.random.default_rng(99)
    sig = np.zeros(n, dtype=np.float32)
    true_onset_ms = 512.0
    i0 = int(round(true_onset_ms * SR / 1000.0))
    burst_len = int(SR * 0.08)
    t = np.arange(burst_len) / SR
    sig[i0 : i0 + burst_len] = rng.standard_normal(burst_len) * np.exp(-t * 30.0) * 0.8
    coarse = [{"id": "w_001", "beat_id": "B01", "display": "free", "start_ms": 500.0, "end_ms": 620.0}]
    refined = refine_words_with_1ms_onsets(sig, SR, coarse)
    assert abs(refined[0]["onset_ms"] - true_onset_ms) <= 3.0


def test_score_engine_mastering_and_silence_gate(tmp_path: Path) -> None:
    script = json.loads(FIXTURE_SCRIPT.read_text(encoding="utf-8"))
    dur_s = 13.5
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(123)
    carrier = (
        0.55 * np.sin(2 * np.pi * 135 * t)
        + 0.30 * np.sin(2 * np.pi * 270 * t)
        + 0.15 * np.sin(2 * np.pi * 680 * t)
        + 0.05 * rng.standard_normal(n)
    ).astype(np.float32)
    env = np.zeros(n, dtype=np.float32)
    for p0, p1, amp in ((0.2, 2.4, 0.25), (3.0, 5.2, 0.42), (5.7, 7.6, 0.36), (8.05, 10.6, 0.50), (11.1, 13.2, 0.28)):
        s0, s1 = int(p0 * SR), int(p1 * SR)
        env[s0:s1] = amp * (0.65 + 0.35 * np.sin(2 * np.pi * 3.8 * t[s0:s1]))
    vo_path = tmp_path / "2_vo_dry.wav"
    sf.write(vo_path, carrier * env, SR, subtype="PCM_24")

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
    assert -14.5 <= metrics["integrated_lufs"] <= -13.5
    assert metrics["true_peak_dbtp"] <= -1.0
    assert metrics["twist_silence_dbfs"] <= -48.0
    assert metrics["loop_seam_delta_db"] < -36.0


def test_direct_compiler_deterministic_30fps() -> None:
    ep1 = json.loads(EP1_SCRIPT.read_text(encoding="utf-8"))
    sz = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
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
    assert d1 == compile_direction(ep1, words_doc, sz)
    assert d1["fps"] == 30 and d1["total_frames"] == 1200
    assert d1["pacing_stats"]["beat_interval_stdev_s"] >= 0.45


def test_ctc_exact_loop_split_and_repeat_guard() -> None:
    t = np.arange(SR * 4, dtype=np.float32) / SR
    sig = 0.35 * np.sin(2 * np.pi * 160.0 * t)
    closing, opening, seam_db = split_loop_utterance(
        sig, "Which is why the costliest word in retail is the word free.", "retail", sr=SR, split_ms_override=2650.0
    )
    assert abs((len(closing) / SR * 1000.0) - 2650.0) <= 15.0
    assert seam_db < -36.0

    ep1 = json.loads(EP1_SCRIPT.read_text(encoding="utf-8"))
    attempts_seen: list[int] = []

    def flaky_tts(text: str, _acting: str, attempt: int = 0):
        attempts_seen.append(attempt)
        # First attempt on loop sentence intentionally too long -> triggers repeat-guard retry
        dur_s = 12.0 if ("retail" in text and attempt == 0) else max(0.4, len(text.split()) * 0.35)
        n = int(24000 * dur_s)
        tt = np.arange(n, dtype=np.float32) / 24000.0
        return 0.3 * np.sin(2 * np.pi * 150.0 * tt), 24000

    vo_bytes, _, twist_win, seam2 = assemble_vo_stem(ep1, flaky_tts)
    assert 1 in attempts_seen, "Repeat-guard did not retry anomalously long utterance"
    assert len(vo_bytes) > 40000 and twist_win is not None and seam2 < -36.0


def test_ast_stage_import_fence_and_file_discipline() -> None:
    # AST import fence: the 5 pipeline stages must NEVER cross-import one another
    fenced = {"audio", "score_engine", "direct", "render", "qa"}
    for mod in fenced:
        src_path = ROOT / "scripts" / f"{mod}.py"
        tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))
        others = fenced - {mod}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    parts = set(alias.name.split("."))
                    assert not (parts & others), f"AST fence violation: {mod}.py imports {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                parts = set(node.module.split("."))
                assert not (parts & others), f"AST fence violation: {mod}.py imports from {node.module}"

    # One In, One Out + SCARS.md Modal guardrails
    modal_src = (ROOT / "modal_app.py").read_text(encoding="utf-8")
    assert "dollar-mechanics-v2-studio" not in modal_src and "dm-v2-model-cache" not in modal_src
    assert "kokoro" not in modal_src.lower() and "snap=True" not in modal_src
    for req in ("HF_HUB_DISABLE_XET", "_safe_volume_reload", "libatomic1", "retries=0", "scaledown_window=2", "ffmpeg-n8.1"):
        assert req in modal_src

    # Zero Three.js in web/ + <= 350 lines per .py/.js file
    for web_file in (ROOT / "web").glob("*"):
        txt = web_file.read_text(encoding="utf-8").lower()
        assert "three.js" not in txt and "from 'three'" not in txt
    for p in list((ROOT / "scripts").glob("*.py")) + list((ROOT / "web").glob("*.js")) + [ROOT / "modal_app.py"]:
        n_lines = len(p.read_text(encoding="utf-8").splitlines())
        assert n_lines <= 350, f"{p.name} has {n_lines} lines (> 350 limit)"


def test_multi_hit_stereo_foley_timeline() -> None:
    from scripts.foley_timeline import build_foley_events

    ep1 = json.loads((ROOT / "episodes/ep001_free_shipping_tax/1_script.json").read_text(encoding="utf-8"))
    words = []
    t = 50.0
    for st in ep1["stages"]:
        for b in st["beats"]:
            if not b.get("text"):
                continue
            words.append({"beat_id": b["beat_id"], "start_ms": t, "onset_ms": t, "end_ms": t + 1800.0})
            t += 2200.0
    events = build_foley_events(ep1, {"words": words})
    names = {e["foley"] for e in events}
    assert len(events) >= 24, f"Expected >=24 multi-hit Foley events, got {len(events)}"
    assert {"whip_whoosh", "sub_boom", "box_thud", "heavy_ink_stamp"}.issubset(names)
    assert any(e["pan"] < -0.2 for e in events) and any(e["pan"] > 0.2 for e in events)


def test_broadcast_voice_strip_and_act2_pulse() -> None:
    import numpy as np
    from scripts.voice_dsp import apply_broadcast_voice_strip, synthesize_act2_pulse

    sr = 48000
    t = np.arange(sr * 2, dtype=np.float32) / sr
    vo = np.stack([0.15 * np.sin(2 * np.pi * 220 * t), 0.15 * np.sin(2 * np.pi * 220 * t)], axis=1)
    cleaned = apply_broadcast_voice_strip(vo, sr=sr)
    assert cleaned.shape == vo.shape and np.all(np.isfinite(cleaned))
    assert float(np.sqrt(np.mean(cleaned**2))) > 0.05

    pulse = synthesize_act2_pulse(sr * 20, act2_start_s=5.0, twist_start_s=14.0, bpm=68.0, sr=sr)
    assert float(np.max(np.abs(pulse[: int(sr * 4.9)]))) == 0.0, "Pulse leaked before Act 2"
    assert float(np.max(np.abs(pulse[int(sr * 14.0) :]))) == 0.0, "Pulse leaked into twist silence"
    assert float(np.max(np.abs(pulse[int(sr * 6.0) : int(sr * 13.0)]))) > 0.02


def test_v5_hybrid_prop_house_prompt_and_spdx() -> None:
    prop_src = (ROOT / "scripts/prop_gen.py").read_text(encoding="utf-8")
    assert "Tongyi-MAI/Z-Image-Turbo" in prop_src and "ZhengPeng7/BiRefNet" in prop_src
    assert "Apache-2.0" in prop_src and '"MIT"' in prop_src
    for banned in ("FLUX.1-schnell", "FluxPipeline", "FLUX.1-dev", "RMBG", "CC-BY-NC", "snap=True"):
        assert banned not in prop_src, f"Banned token in prop_gen.py: {banned}"
    from scripts.prop_gen import build_house_prompt, prompt_sha256

    p = build_house_prompt("vintage brass balance scale.")
    assert p.startswith("Editorial pen-and-ink crosshatched illustration") and "vintage brass balance scale." in p
    assert "Minimalist 2D flat" not in p
    assert build_house_prompt("vintage brass balance scale.", style="flat").startswith("Minimalist 2D flat matte gouache")
    assert len(prompt_sha256(p, 42)) == 16 and prompt_sha256(p, 42) != prompt_sha256(p, 43)
    ep2 = json.loads((ROOT / "episodes/ep002_memory_rewrite/1_script.json").read_text(encoding="utf-8"))
    assert {item["key"] for item in ep2.get("props", [])} == {"tape_reel", "brain_hippocampus"}


def test_workflows_install_pinned_pyproject_deps() -> None:
    wf_dir = ROOT / ".github/workflows"
    for name in ("ci.yml", "render_episode.yml"):
        text = (wf_dir / name).read_text(encoding="utf-8")
        assert 'pip install -q -e ".[dev]"' in text, f"{name} must install pinned pyproject.toml deps"
        assert not re.search(
            r"pip install[^\n]*\b(modal|numpy|scipy|soundfile|requests|pytest)\b",
            text,
        ), f"{name} must not install unpinned ad-hoc Python packages"
