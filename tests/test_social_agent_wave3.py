#!/usr/bin/env python3
"""Focused offline tests for Wave-3 aesthetic adaptations from social-media-video-agent (zero Pillow)."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np

from scripts.ffmpeg_metrics import (
    apply_lut_png_bytes,
    audit_motion_energy,
    build_visual_audit_sheet,
    check_frame_pixel_integrity,
)
from scripts.render_worker import write_series_lut
from scripts.voice_dsp import synthesize_pre_twist_riser, synthesize_room_tone

ROOT = Path(__file__).resolve().parent.parent


def _ffmpeg_make_png(vf: str, out_path: Path) -> bytes:
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", vf, "-frames:v", "1", str(out_path)],
        check=True,
    )
    return out_path.read_bytes()


def test_lut_preclip_highlight_shoulder_preserves_warm_hue_and_grades_png(tmp_path: Path) -> None:
    day = write_series_lut(tmp_path / "day.cube", noir=False, size=17)
    lines = [ln.strip() for ln in day.read_text(encoding="utf-8").splitlines() if ln.strip()]
    # Last entry is pure white (1, 1, 1): pre-clip C1 shoulder must keep warm R > G > B under ceiling 0.978
    r, g, b = (float(x) for x in lines[-1].split())
    assert 0.92 < b < g < r <= 0.978

    raw_png = _ffmpeg_make_png("color=c=#F7F3EA:s=64x64:d=0.1", tmp_path / "raw.png")
    graded_png = apply_lut_png_bytes(raw_png, day)
    assert graded_png.startswith(b"\x89PNG") and graded_png != raw_png


def test_smart_typo_balanced_wrap_15fps_twos_handheld_and_asymmetric_exit() -> None:
    js = r"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/theme.js');
    require('./web/layouts.js');
    require('./web/verbs.js');
    require('./web/actors.js');
    require('./web/kinetic_widgets.js');
    const A = window.AECore, V = window.GrammarVerbs, GA = window.GrammarActors, KW = window.KineticWidgets;

    const typo = A.smartTypo(`"Don't pay 10-20% -- really..."`);
    const urlKeep = A.smartTypo("https://example.com/a--b");
    const capEsc = KW.esc(`It's "free" -- check 2024-2026`);

    // Balanced 2-line anti-orphan wrapping (greedy puts 4+1, balanced splits 3+2)
    const mockCtx = { save() {}, restore() {}, font: "", measureText: (s) => ({ width: String(s).length * 10 }) };
    const wrapped = GA.wrapLines(mockCtx, "Banks quietly keep every cent", 240, "400 20px serif");

    // Asymmetric 5-frame smooth exit before exit_beat (never hard 1-frame pop or scale(0))
    const st = { stage_id: "S2", start_frame: 30, beats: [{ beat_id: "B1", start_frame: 30 }, { beat_id: "B2", start_frame: 60 }] };
    const act = { id: "a1", enter_beat: "B1", exit_beat: "B2", verbs: { verb: "drop_settle", dur_f: 18 } };
    const sMid = V.evalActorVerbs(act, st, 48);
    const sExitPre = V.evalActorVerbs(act, st, 58); // 2f before exit_beat
    const sExitDone = V.evalActorVerbs(act, st, 60);

    // 3-octave handheld camera never locks at zero and varies cleanly
    const c0 = A.computeCamera(0), c15 = A.computeCamera(15), c45 = A.computeCamera(45);
    console.log(JSON.stringify({ typo, urlKeep, capEsc, wrapped, sMid, sExitPre, sExitDone, c0, c15, c45 }));
    """
    res = json.loads(subprocess.check_output(["node", "-e", js], cwd=ROOT, text=True))
    assert "\u201C" in res["typo"] and "\u201D" in res["typo"] and "\u2019" in res["typo"]
    assert "\u2013" in res["typo"] and "\u2014" in res["typo"] and "\u2026" in res["typo"]
    assert res["urlKeep"] == "https://example.com/a--b"
    assert "\u2019" in res["capEsc"] and "\u2014" in res["capEsc"] and "\u2013" in res["capEsc"]
    assert len(res["wrapped"]) == 2 and len(res["wrapped"][1].split()) >= 2
    assert res["sMid"]["alpha"] == 1
    assert 0.2 < res["sExitPre"]["alpha"] < 0.95 and res["sExitPre"]["scale"] >= 0.95 and res["sExitPre"]["dy"] < 0
    assert res["sExitDone"]["alpha"] == 0
    assert res["c0"]["x"] != res["c15"]["x"] and res["c15"]["y"] != res["c45"]["y"]


def test_room_tone_and_pre_twist_riser_dsp() -> None:
    sr = 48000
    rt = synthesize_room_tone(sr * 2, sr=sr, level_dbfs=-52.0)
    rms_db = 20.0 * math.log10(max(float(np.sqrt(np.mean(rt**2))), 1e-12))
    assert -53.5 <= rms_db <= -50.5
    assert np.allclose(rt, synthesize_room_tone(sr * 2, sr=sr, level_dbfs=-52.0))

    riser = synthesize_pre_twist_riser(sr * 3, twist_start_ms=2000.0, sr=sr)
    pre_early = float(np.sqrt(np.mean(riser[int(sr * 1.05) : int(sr * 1.35)] ** 2)))
    pre_late = float(np.sqrt(np.mean(riser[int(sr * 1.65) : int(sr * 1.95)] ** 2)))
    post = float(np.max(np.abs(riser[int(sr * 2.02) :])))
    assert pre_late > pre_early * 3.0 and post == 0.0


def test_motion_energy_pacing_arc_pixel_integrity_and_visual_audit_sheet(tmp_path: Path) -> None:
    vid = tmp_path / "4_video.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=180x320:rate=30:duration=1.5",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(vid),
        ],
        check=True,
    )
    en = audit_motion_energy(vid)
    for k in ("p10_floor", "p95_peak", "peak_to_floor_ratio", "rest_ratio_pct"):
        assert k in en and isinstance(en[k], (int, float))

    cov = tmp_path / "4_cover_4x5.png"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=#F7F3EA:s=180x225:d=0.1",
            "-vf", "drawbox=x=20:y=40:w=100:h=100:color=#161F30:t=fill",
            "-frames:v", "1", str(cov),
        ],
        check=True,
    )
    px = check_frame_pixel_integrity(cov)
    assert px["squint_contrast_spread"] >= 45.0 and px["right_rail_std"] < 15.0

    sheet_p, checks = build_visual_audit_sheet(tmp_path, {"fps": 30, "total_frames": 45, "stages": []})
    assert sheet_p is not None and sheet_p.exists() and sheet_p.stat().st_size > 2000
    assert "frame0" in checks and "twist" in checks
