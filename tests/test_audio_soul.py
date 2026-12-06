#!/usr/bin/env python3
"""Offline verification tests for v5.4 Batch 1 (Audio Soul): stereo grammar Foley, multi-arc score & coda drop-out."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, filtfilt

from scripts.foley_timeline import build_foley_events
from scripts.score_engine import SR, mix_and_master_episode, synthesize_3act_score
from scripts.voice_dsp import SCORE_ARCS, get_score_arc_profile

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_SCRIPT = ROOT / "tests/fixture_script.json"
EP4_SCRIPT = ROOT / "episodes/ep004_car_loan_84_month_trap/1_script.json"
EP5_SCRIPT = ROOT / "episodes/ep005_mortgage_bank_eats_first/1_script.json"


def _fake_words_for_script(script: dict) -> dict:
    words = []
    t = 120.0
    twist = None
    for st in script["stages"]:
        for b in st["beats"]:
            if int(b.get("pre_silence_ms", 0)) > 0:
                twist = {"beat_id": b["beat_id"], "start_ms": t, "end_ms": t + float(b["pre_silence_ms"])}
                t += float(b["pre_silence_ms"])
            if not str(b.get("text", "")).strip():
                continue
            words.append({"beat_id": b["beat_id"], "start_ms": t, "onset_ms": t, "end_ms": t + 2100.0})
            t += 2600.0
    return {"duration_ms": t + 400.0, "twist_silence_window_ms": twist, "words": words}


def test_grammar_scene_auto_stereo_foley_and_climax_double_hit() -> None:
    for path in (EP4_SCRIPT, EP5_SCRIPT):
        sc = json.loads(path.read_text(encoding="utf-8"))
        words_doc = _fake_words_for_script(sc)
        events = build_foley_events(sc, words_doc)
        stereo_hits = [e for e in events if abs(e["pan"]) >= 0.15]
        booms = [e for e in events if e["foley"] == "sub_boom"]
        stamps = [e for e in events if e["foley"] == "heavy_ink_stamp"]

        assert len(events) >= 24, f"{path.parent.name}: expected >=24 Foley events, got {len(events)}"
        assert len(stereo_hits) >= 10, f"{path.parent.name}: expected >=10 stereo-panned hits, got {len(stereo_hits)}"
        assert any(e["pan"] <= -0.25 for e in events) and any(e["pan"] >= 0.25 for e in events)
        assert any(b["gain"] >= 0.44 for b in booms), f"{path.parent.name}: missing 0.44 climax sub_boom"
        assert stamps, f"{path.parent.name}: missing climax heavy_ink_stamp double-hit"

    # Verify actor.verbs xray_laser_scan and kinetic_intercut auto-emit stereo/climax hits
    synth_script = {
        "stages": [
            {
                "stage_id": "S1",
                "scene_graph": {
                    "actors": [
                        {"id": "p1", "type": "gouache_prop", "slot": "primary", "verbs": {"verb": "xray_laser_scan", "dur_f": 30}},
                        {"id": "ki", "type": "kinetic_intercut", "slot": "full", "enter_beat": "B02"},
                    ]
                },
                "beats": [
                    {"beat_id": "B01", "text": "Scan the artifact.", "foley": "none"},
                    {"beat_id": "B02", "text": "Now watch it flip.", "foley": "none", "pre_silence_ms": 260},
                ],
            }
        ]
    }
    evs = build_foley_events(synth_script, _fake_words_for_script(synth_script))
    names = {e["foley"] for e in evs}
    assert {"mechanical_click", "dossier_slide", "sub_boom", "heavy_ink_stamp"}.issubset(names)
    # Deduplication guarantees no two identical sub_booms within 45ms
    sub_times = sorted(e["trigger_s"] for e in evs if e["foley"] == "sub_boom")
    assert all((b - a) >= 0.045 for a, b in zip(sub_times, sub_times[1:]))


def test_multi_arc_scores_are_distinct_and_coda_drops_bass() -> None:
    dur_s = 18.0
    n = int(SR * dur_s)
    sil = (10000.0, 10260.0)
    coda_s = 14.0

    renders = {}
    for arc in ("noir_investigative", "daylight_investigative", "ledger_tension", "quiet_elegy"):
        sig = synthesize_3act_score(n, sil, bpm=68.0, arc=arc, key="Dm", coda_start_s=coda_s)
        assert sig.shape == (n, 2) and np.all(np.isfinite(sig))
        renders[arc] = sig

    # Every arc must produce a genuinely distinct musical waveform (no identical Dm9 copy-paste)
    arc_names = list(renders)
    for i in range(len(arc_names)):
        for j in range(i + 1, len(arc_names)):
            a, b = renders[arc_names[i]], renders[arc_names[j]]
            corr = float(np.corrcoef(a[:, 0], b[:, 0])[0, 1])
            assert corr < 0.72, f"Arcs {arc_names[i]} and {arc_names[j]} are too similar (corr={corr:.3f})"

    # Key transposition produces distinct pitch content
    cm = synthesize_3act_score(n, sil, bpm=68.0, arc="ledger_tension", key="Cm", coda_start_s=coda_s)
    em = synthesize_3act_score(n, sil, bpm=68.0, arc="ledger_tension", key="Em", coda_start_s=coda_s)
    assert float(np.corrcoef(cm[:, 0], em[:, 0])[0, 1]) < 0.55
    assert get_score_arc_profile("ledger_tension", "Cm")["semitone_shift"] == -2
    assert set(SCORE_ARCS) >= {"noir_investigative", "daylight_investigative", "ledger_tension", "quiet_elegy"}

    # Act-3 coda drop-out: sub-130 Hz bass energy collapses while solo felt piano stays audible
    b_lp, a_lp = butter(3, 130.0 / (0.5 * SR), btype="low")
    noir = renders["noir_investigative"][:, 0].astype(np.float64)
    low = filtfilt(b_lp, a_lp, noir)
    pre_bass_rms = float(np.sqrt(np.mean(low[int(SR * 4.0) : int(SR * 9.5)] ** 2)))
    coda_bass_rms = float(np.sqrt(np.mean(low[int(SR * 14.3) : int(SR * 17.3)] ** 2)))
    coda_full_rms = float(np.sqrt(np.mean(noir[int(SR * 14.3) : int(SR * 17.3)] ** 2)))
    assert coda_bass_rms < pre_bass_rms * 0.35, f"Bass did not drop in coda ({coda_bass_rms:.5f} vs {pre_bass_rms:.5f})"
    assert coda_full_rms > 0.005, "Solo felt piano vanished completely during coda"


def test_mix_and_master_passes_broadcast_gates_across_arcs(tmp_path: Path) -> None:
    base = json.loads(FIXTURE_SCRIPT.read_text(encoding="utf-8"))
    dur_s = 13.5
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(77)
    vo = (0.5 * np.sin(2 * np.pi * 145 * t) + 0.25 * np.sin(2 * np.pi * 290 * t) + 0.04 * rng.standard_normal(n)).astype(np.float32)
    env = np.zeros(n, dtype=np.float32)
    for p0, p1, amp in ((0.2, 2.4, 0.28), (3.0, 5.2, 0.42), (5.7, 7.6, 0.36), (8.05, 10.6, 0.48), (11.1, 13.2, 0.30)):
        s0, s1 = int(p0 * SR), int(p1 * SR)
        env[s0:s1] = amp * (0.65 + 0.35 * np.sin(2 * np.pi * 3.6 * t[s0:s1]))
    vo_path = tmp_path / "2_vo_dry.wav"
    sf.write(vo_path, vo * env, SR, subtype="PCM_24")

    words_doc = {
        "episode_id": base["episode_id"],
        "duration_ms": dur_s * 1000.0,
        "twist_silence_window_ms": {"beat_id": "B04", "start_ms": 7700.0, "end_ms": 7940.0},
        "words": [
            {"id": "w_001", "beat_id": "B01", "display": "costs", "start_ms": 200.0, "end_ms": 500.0, "onset_ms": 202.0},
            {"id": "w_002", "beat_id": "B02", "display": "Two", "start_ms": 3000.0, "end_ms": 3300.0, "onset_ms": 3002.0},
            {"id": "w_003", "beat_id": "B03", "display": "Over", "start_ms": 5700.0, "end_ms": 6000.0, "onset_ms": 5701.0},
            {"id": "w_004", "beat_id": "B04", "display": "thirty", "start_ms": 8050.0, "end_ms": 8450.0, "onset_ms": 8052.0},
            {"id": "w_005", "beat_id": "B05", "display": "Which", "start_ms": 11100.0, "end_ms": 11400.0, "onset_ms": 11101.0},
        ],
    }
    for arc, key in (("ledger_tension", "Cm"), ("quiet_elegy", "Em")):
        sc = copy.deepcopy(base)
        sc["audio_mood"] = {"key": key, "bpm": 68, "arc": arc}
        out = tmp_path / f"2_audio_{arc}.wav"
        m = mix_and_master_episode(vo_path, words_doc, sc, out)
        assert -14.5 <= m["integrated_lufs"] <= -13.5, f"{arc}: LUFS={m['integrated_lufs']}"
        assert m["true_peak_dbtp"] <= -1.0, f"{arc}: dBTP={m['true_peak_dbtp']}"
        assert m["twist_silence_dbfs"] <= -48.0, f"{arc}: sil={m['twist_silence_dbfs']}"
        assert m["loop_seam_delta_db"] < -36.0, f"{arc}: seam={m['loop_seam_delta_db']}"

    # Regression: unit-L2 IR keeps Foley room glue subtle & VO-relative Foley never blasts quiet TTS (~0.045 RMS)
    mix_arr, _ = sf.read(tmp_path / "2_audio_ledger_tension.wav", dtype="float32")
    speech_rms = float(np.sqrt(np.mean(mix_arr[int(3.2 * SR) : int(5.0 * SR)] ** 2)))
    gap_rms = float(np.sqrt(np.mean(mix_arr[int(2.55 * SR) : int(2.90 * SR)] ** 2)))
    assert gap_rms < speech_rms * 0.45, f"Reverb tail swamped inter-beat gap ({gap_rms:.4f} vs speech {speech_rms:.4f})"

    quiet_vo = tmp_path / "2_vo_quiet.wav"
    sf.write(quiet_vo, vo * env * 0.28, SR, subtype="PCM_24")
    sc_q = copy.deepcopy(base)
    sc_q["audio_mood"] = {"key": "Cm", "bpm": 74, "arc": "daylight_investigative"}
    q_out = tmp_path / "2_audio_quiet_vo.wav"
    mix_and_master_episode(quiet_vo, words_doc, sc_q, q_out)
    q_arr, _ = sf.read(q_out, dtype="float32")
    q_sp = float(np.sqrt(np.mean(q_arr[int(3.2 * SR) : int(5.0 * SR)] ** 2)))
    q_hit = float(np.sqrt(np.mean(q_arr[int(8.0 * SR) : int(8.5 * SR)] ** 2)))
    assert q_hit < q_sp * 1.8, f"Foley/sub_boom blasted over quiet VO ({q_hit:.4f} vs speech {q_sp:.4f})"

