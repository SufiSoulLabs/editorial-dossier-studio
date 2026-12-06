#!/usr/bin/env python3
"""Focused offline tests for adaptations from exhibit-b & social-media-video-agent."""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from scripts.build_cc0_assets import RECORDED_CC0_FOLEY
from scripts.ffmpeg_metrics import audit_motion_energy
from scripts.render_worker import build_grade_filter, write_series_lut
from scripts.validate import validate_script
from scripts.vo_assemble import apply_pronounce, assemble_vo_stem

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_SCRIPT = ROOT / "tests/fixture_script.json"


def test_series_luts_and_ffmpeg_grade_filter_execute_cleanly(tmp_path: Path) -> None:
    day = write_series_lut(tmp_path / "day.cube", noir=False, size=17)
    noir = write_series_lut(tmp_path / "noir.cube", noir=True, size=17)
    assert len(day.read_text(encoding="utf-8").splitlines()) == 2 + 17**3
    assert len(noir.read_text(encoding="utf-8").splitlines()) == 2 + 17**3
    assert day.read_text(encoding="utf-8") != noir.read_text(encoding="utf-8")

    direction = {
        "fps": 30,
        "stages": [
            {"stage_id": "S1", "world": "daylight", "start_frame": 0, "end_frame": 30},
            {"stage_id": "S2", "world": "slate", "start_frame": 30, "end_frame": 60},
        ],
    }
    fc = build_grade_filter(direction, day, noir)
    assert "lut3d=" in fc and "overlay=enable='gte(t,1.000)*lt(t,2.000)'" in fc
    out_mp4 = tmp_path / "graded.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc2=size=128x128:rate=30:duration=2",
            "-filter_complex", fc, "-map", "[v]",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(out_mp4),
        ],
        check=True,
    )
    assert out_mp4.exists() and out_mp4.stat().st_size > 1000


def test_audit_motion_energy_distinguishes_static_and_cut_clips(tmp_path: Path) -> None:
    still_p, cut_p = tmp_path / "still.mp4", tmp_path / "cut.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=108x192:r=30:d=1",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(still_p)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", "color=c=black:s=108x192:r=30:d=0.5",
         "-f", "lavfi", "-i", "color=c=white:s=108x192:r=30:d=0.5",
         "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(cut_p)],
        check=True,
    )
    m_still = audit_motion_energy(still_p)
    m_cut = audit_motion_energy(cut_p)
    assert m_still["hard_cuts"] == 0 and m_still["still_pct"] == 100.0
    assert m_cut["hard_cuts"] >= 1 and m_cut["mean_energy"] > 1.0


def test_caption_chunking_and_warm_height_linked_shadows() -> None:
    node_code = r"""
    global.window = global;
    require('./web/ae_core.js');
    require('./web/kinetic_widgets.js');
    require('./web/ae_props_hybrid.js');
    const KW = window.KineticWidgets;

    const mk = (s) => s.split(' ').map((d, i) => ({ display: d, start_ms: i * 100, end_ms: (i + 1) * 100 }));
    const c5 = KW.chunkCaptionWords(mk('Roughly thirty-four percent of viewers'), 4);
    const c5Texts = c5.map(([a, b]) => mk('Roughly thirty-four percent of viewers').slice(a, b).map((w) => w.display).join(' '));
    const cDangle = KW.chunkCaptionWords(mk('Banks buy miles from the airline every day'), 4);
    const cDangleTexts = cDangle.map(([a, b]) => mk('Banks buy miles from the airline every day').slice(a, b).map((w) => w.display).join(' '));
    const cPunct = KW.chunkCaptionWords(mk('Pay $59K. Over 84 mos'), 4);
    const cPunctTexts = cPunct.map(([a, b]) => mk('Pay $59K. Over 84 mos').slice(a, b).map((w) => w.display).join(' '));

    const fills = [];
    const ctx = {
      fillStyle: '', save() {}, restore() {}, translate() {}, rotate() {}, scale() {},
      beginPath() {}, ellipse(x, y, rx, ry) { fills.push({ x, y, style: this.fillStyle }); },
      fill() {}, drawImage() {},
    };
    global.Image = class { set src(_) { this.naturalWidth = 200; this.naturalHeight = 200; this.onload && this.onload(); } };
    window.AEHybridProps.preloadProps({ box: 'data:image/png;base64,AA==' });
    window.AEHybridProps.drawHybridProp(ctx, 'box', 400, 600, { height: 200, liftY: 0, isSlate: false });
    window.AEHybridProps.drawHybridProp(ctx, 'box', 400, 600, { height: 200, liftY: 180, isSlate: false });
    window.AEHybridProps.drawHybridProp(ctx, 'box', 400, 600, { height: 200, liftY: 0, isSlate: true });
    console.log(JSON.stringify({ c5Texts, cDangleTexts, cPunctTexts, fills }));
    """
    proc = subprocess.run(["node", "-e", node_code], cwd=ROOT, capture_output=True, text=True, check=True)
    out = json.loads(proc.stdout)
    assert out["c5Texts"] == ["Roughly thirty-four percent", "of viewers"]
    assert not out["cDangleTexts"][0].endswith((" the", " from", " of"))
    assert out["cPunctTexts"] == ["Pay $59K.", "Over 84 mos"]
    assert "72,46,24" in out["fills"][0]["style"]
    assert out["fills"][3]["x"] > out["fills"][1]["x"]  # higher liftY -> larger cast shadow offset
    assert "10,18,32" in out["fills"][4]["style"]


def test_pronounce_override_nan_retry_and_recorded_foley_manifest() -> None:
    assert apply_pronounce("Check your APR and HSA.", {"APR": "A P R", "HSA": "H S A"}) == "Check your A P R and H S A."

    script = json.loads(FIXTURE_SCRIPT.read_text(encoding="utf-8"))
    script["voice"]["pronounce"] = {"costs": "KAWSTS"}
    spoken_seen: list[str] = []
    calls = [0]

    def tts_with_nan_once(text: str, _acting: str, attempt: int = 0):
        spoken_seen.append(text)
        calls[0] += 1
        if calls[0] == 1:
            return np.array([np.nan, 0.1, 0.2], dtype=np.float32), 24000
        return np.zeros(int(24000 * 0.4), dtype=np.float32), 24000

    _, words, _, _ = assemble_vo_stem(script, tts_with_nan_once)
    assert any("KAWSTS" in s for s in spoken_seen)
    assert any(w["text"].lower() == "costs" for w in words)

    bad = copy.deepcopy(script)
    bad["stages"][-1]["beats"][-1]["text"] = "Thanks for watching this breakdown."
    with pytest.raises(ValueError, match="banned engagement-bait CTA"):
        validate_script(bad)

    manifest = json.loads((ROOT / "references/license_manifest.json").read_text(encoding="utf-8"))
    by_path = {a["path"]: a for a in manifest["bundled_assets"]}
    for fname, expected_src in RECORDED_CC0_FOLEY.items():
        entry = by_path[f"assets/foley/{fname}"]
        assert entry["spdx"] == "CC0-1.0" and entry["source"] == expected_src
