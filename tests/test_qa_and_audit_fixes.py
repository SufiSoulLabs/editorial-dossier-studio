#!/usr/bin/env python3
"""Focused offline regression & QA tests for Tier 3 audit fixes."""
from __future__ import annotations

import json
import subprocess
import sys
import types
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from scripts.align_onset import _ctc_word_letters
from scripts.build_cc0_assets import build_license_manifest
from scripts.ffmpeg_metrics import audit_cut_and_tail_frames, hold_policy_for_script, measure_loop_seam_db
from scripts.num_norm import normalize_tokens
from scripts.qa_engine import _mfcc_and_f0_stability
from scripts.scene_grammar import check_anti_repeat
from scripts.validate import validate_script
from scripts.vo_assemble import assemble_vo_stem, split_loop_utterance

ROOT = Path(__file__).resolve().parent.parent
EP6_PATH = ROOT / "episodes/ep006_airline_miles_bank/1_script.json"


def _load_ep6() -> dict:
    return json.loads(EP6_PATH.read_text(encoding="utf-8"))


def test_spoken_word_anti_spoiler_and_v54_custom_id_parity(tmp_path: Path) -> None:
    hist = tmp_path / "empty.jsonl"
    assert normalize_tokens("seven billion dollars") == normalize_tokens("$7B")
    assert normalize_tokens("one point five million") == normalize_tokens("$1.5M")

    # Spoken-word spoiler in ep006 (B10 speaks 'seven billion dollars', Frame-0 header leaks '$7B')
    sc = _load_ep6()
    sc["episode_id"] = "custom_brand_new_ep"
    sc.pop("pacing_version", None)  # custom ID without pacing_version MUST still enforce strict v5.4
    sc["stages"][2]["scene_graph"]["actors"].append(
        {"id": "s3_leak", "type": "stat_plate", "slot": "header", "eyebrow": "PARTNER PAYS $7B"}
    )
    with pytest.raises(ValueError, match="Frame-0 spoiler leaks numeric punchline '\\$7B'"):
        validate_script(sc, history_path=hist)

    # Numeric pacing_version comparison must treat v5.10 as >= v5.4 (not < v5.4)
    assert hold_policy_for_script({"episode_id": "ep003_test", "pacing_version": "v5.10"})[1] is True
    assert hold_policy_for_script({"episode_id": "ep003_test", "pacing_version": "v5.3"})[1] is False
    assert hold_policy_for_script({"episode_id": "custom_no_ver"})[1] is True

    # Real history.jsonl now records ep006 so ep007 cannot clone ep006 props/layouts
    ep7_clone = _load_ep6()
    ep7_clone["episode_id"] = "ep007_clone"
    errs = "\n".join(check_anti_repeat(ep7_clone))
    assert "ep006_airline_miles_bank" in errs


def test_loop_split_exact_word_and_unused_loop_bridge_skip() -> None:
    sr = 48000
    t = np.arange(sr * 2, dtype=np.float32) / sr
    sig = 0.25 * np.sin(2 * np.pi * 150.0 * t)
    # 'car' must NOT match earlier 'card' -> split after word 6 of 8 (0.75), not word 2 of 8 (0.25)
    closing, opening, seam_db = split_loop_utterance(sig, "The card fee funds the car every month", "car", sr=sr)
    assert 0.65 <= (len(closing) / len(sig)) <= 0.85
    assert seam_db < -36.0

    # Unused loop_bridge (enabled=True, zero loop_role beats) must NOT invoke TTS for full_sentence
    ep3 = json.loads((ROOT / "episodes/ep003_401k_fee_erosion/1_script.json").read_text(encoding="utf-8"))
    seen_texts: list[str] = []

    def fake_tts(text: str, _acting: str, _attempt: int = 0):
        seen_texts.append(text)
        return np.zeros(int(24000 * 0.4), dtype=np.float32), 24000

    assemble_vo_stem(ep3, fake_tts)
    assert ep3["loop_bridge"]["full_sentence"] not in seen_texts


def test_loop_seam_metric_and_ctc_digit_expansion(tmp_path: Path) -> None:
    sr = 48000
    t = np.arange(sr * 2, dtype=np.float32) / sr
    # Un-tapered loud wrap discontinuity MUST exceed -36 dB (fails Gate 5)
    bad = np.linspace(-0.4, 0.4, sr, dtype=np.float32)
    assert measure_loop_seam_db(bad) > -10.0

    # Tapered 5ms wrap passes < -36 dB
    good = bad.copy()
    edge = int(sr * 0.005)
    good[:edge] *= np.linspace(0.0, 1.0, edge, dtype=np.float32)
    good[-edge:] *= np.linspace(1.0, 0.0, edge, dtype=np.float32)
    assert measure_loop_seam_db(good) < -40.0

    # Digit tokens expand to spoken letters instead of collapsing to 'A'
    assert _ctc_word_letters("$400,000") == "FOURZEROZEROZEROZEROZERODOLLARS"
    assert _ctc_word_letters("7%") == "SEVENPERCENT"
    assert _ctc_word_letters("free") == "FREE"

    # MFCC & F0 stability passes on steady pitched audio and flags large F0 drift between halves
    vo_p = tmp_path / "vo.wav"
    tone = (0.25 * np.sin(2 * np.pi * 140.0 * t) + 0.1 * np.sin(2 * np.pi * 280.0 * t)).astype(np.float32)
    sf.write(vo_p, tone, sr, subtype="PCM_24")
    cos, drift = _mfcc_and_f0_stability(vo_p)
    assert cos >= 0.94 and drift <= 5.0
    shifted = np.concatenate([tone[:sr], (0.25 * np.sin(2 * np.pi * 210.0 * t[:sr])).astype(np.float32)])
    sf.write(vo_p, shifted, sr, subtype="PCM_24")
    _, bad_drift = _mfcc_and_f0_stability(vo_p)
    assert bad_drift > 18.0


def test_audit_cut_and_tail_frames_catches_blank_and_passes_textured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    vid = tmp_path / "clip.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(vid),
        ],
        check=True,
    )
    blank_vid = tmp_path / "blank.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30:d=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(blank_vid),
        ],
        check=True,
    )

    # Lightweight PIL stub using ffmpeg raw RGB decode so this runs without Pillow installed
    class _FakeImg:
        def __init__(self, arr: np.ndarray) -> None:
            self._arr = arr

        def convert(self, _mode: str) -> "_FakeImg":
            return self

        def __array__(self, dtype=None):
            return self._arr.astype(dtype) if dtype is not None else self._arr

    def _open(path: Path):
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
            capture_output=True, check=True,
        ).stdout
        return _FakeImg(np.frombuffer(raw, dtype=np.uint8).reshape(1920, 1080, 3))

    pil_mod = types.ModuleType("PIL")
    img_mod = types.ModuleType("PIL.Image")
    img_mod.open = _open
    pil_mod.Image = img_mod
    monkeypatch.setitem(sys.modules, "PIL", pil_mod)
    monkeypatch.setitem(sys.modules, "PIL.Image", img_mod)

    direction = {"fps": 30, "total_frames": 60, "stages": [{"stage_id": "S1", "start_frame": 0}, {"stage_id": "S2", "start_frame": 30}]}
    ok_dir, bad_dir = tmp_path / "ok", tmp_path / "bad"
    ok_dir.mkdir()
    bad_dir.mkdir()
    ok = audit_cut_and_tail_frames(vid, direction, ok_dir, ocr_fn=lambda _p: ([[None, "TEXT", 0.99]], None))
    assert ok["final_frame_non_blank"] and ok["cuts_zero_blank"] and ok["cut_frames_checked"] == 5

    bad = audit_cut_and_tail_frames(blank_vid, direction, bad_dir, ocr_fn=lambda _p: ([], None))
    assert not bad["final_frame_non_blank"] and not bad["cuts_zero_blank"]


def test_build_cc0_manifest_keeps_stage05_models_and_js_fixes() -> None:
    manifest = json.loads(build_license_manifest().read_text(encoding="utf-8"))
    model_ids = {m["id"] for m in manifest["models"]}
    assert {"Tongyi-MAI/Z-Image-Turbo", "ZhengPeng7/BiRefNet"}.issubset(model_ids)

    # Verify JS fixes: stamp_slam shake/rgbSplit in camera.js, motion.scale in actors.js, parallel delay_f in verbs.js
    node_code = r"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/theme.js');
    require('./web/ae_props_desk.js');
    require('./web/layouts.js');
    require('./web/verbs.js');
    require('./web/actors_cinema.js');
    require('./web/actors_charts.js');
    require('./web/actors_physical.js');
    require('./web/actors.js');
    require('./web/camera.js');

    // 1. Parallel verb delay_f honored (at f=5 with delay_f=10, drop_settle must still be alpha=0)
    const stPar = window.GrammarVerbs.defaultState();
    window.GrammarVerbs.evalVerbNode(stPar, { mode: 'parallel', delay_f: 10, items: [{ verb: 'drop_settle', dur_f: 12 }] }, 5);
    if (stPar.alpha !== 0) throw new Error('parallel delay_f ignored: alpha=' + stPar.alpha);

    // 2. camera.js wires stamp_slam shake & rgbSplit into cam, and actors.js applies motion.scale on receipt_card
    const scales = [];
    const ctx = {
      save() {}, restore() {}, translate() {}, rotate() {},
      scale(sx, sy) { scales.push([sx, sy]); },
      beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, quadraticCurveTo() {},
      arc() {}, arcTo() {}, ellipse() {}, rect() {}, clip() {}, fill() {}, stroke() {},
      fillRect() {}, strokeRect() {}, setLineDash() {}, clearRect() {},
      createLinearGradient() { return { addColorStop() {} }; },
      createRadialGradient() { return { addColorStop() {} }; },
      measureText(s) { return { width: String(s).length * 10 }; },
      fillText() {},
    };
    const stage = {
      stage_id: 'S3', world: 'slate', start_frame: 0, end_frame: 60,
      beats: [{ beat_id: 'B09', start_frame: 0 }, { beat_id: 'B10', start_frame: 20, verbs: [{ actor: 'rc', verb: 'stamp_slam', dur_f: 16, shake_amp: 12, rgb_split: 9 }] }],
      scene_graph: { layout: 'solo_center', actors: [{ id: 'rc', type: 'receipt_card', slot: 'primary', merchant: 'BANK', rows: [{ label: 'FEE', value: '$7B' }] }] },
    };
    const out = window.GrammarScene.renderStage(ctx, stage, 22, { stages: [stage], fps: 30 });
    if (!(Math.abs(out.cam.shakeX) > 0.1 && out.cam.rgbSplit > 0.1)) throw new Error('stamp_slam camera shake/rgbSplit dropped: ' + JSON.stringify(out.cam));
    if (!scales.some(([sx]) => sx > 1.05)) throw new Error('motion.scale not applied to receipt_card: ' + JSON.stringify(scales));

    // 3. No WCAG-failing #9E6D12 left in actors_physical.js
    const fs = require('fs');
    if (fs.readFileSync('./web/actors_physical.js', 'utf8').includes('#9E6D12')) throw new Error('WCAG-failing #9E6D12 still present');
    """
    proc = subprocess.run(["node", "-e", node_code], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, f"node failed:\n{proc.stderr}"
