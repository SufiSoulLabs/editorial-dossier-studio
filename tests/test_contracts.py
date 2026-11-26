"""Unit tests for all 4 canonical subsystem contracts + QA/Evolution contracts."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from studio.contracts import (
    AudioTimelineV1,
    BroadcastMetrics,
    ContractValidationError,
    DirectorCueSheetV1,
    FailureLedgerEntry,
    SafeBox,
    SceneGraphV1,
    StoryScriptV1,
    TelemetrySnapshotV1,
    ThreeLaneLayout,
    compute_6d_similarity,
    export_canonical_json_schemas,
)
from tests.fixtures import sample_audio, sample_director, sample_scene_graph, sample_story


class ContractRoundTripAndInvariantTests(unittest.TestCase):
    def test_all_four_contracts_round_trip(self) -> None:
        story = sample_story()
        self.assertEqual(StoryScriptV1.from_json(story.to_json()), story)

        audio = sample_audio()
        self.assertEqual(AudioTimelineV1.from_json(audio.to_json()), audio)
        ok, errs = audio.broadcast_metrics.passes_gate_2()
        self.assertTrue(ok, errs)
        self.assertEqual(audio.foley_events[0].trigger_sample_48khz(), 1440 * 48)

        sg = sample_scene_graph()
        self.assertEqual(SceneGraphV1.from_json(sg.to_json()), sg)

        cue = sample_director()
        self.assertEqual(DirectorCueSheetV1.from_json(cue.to_json()), cue)
        self.assertEqual(cue.cue_events[0].frame, 43)

    def test_story_rejects_long_hook_and_unknown_fact_ref(self) -> None:
        raw = sample_story().to_dict()
        raw["beats"][0]["spoken_text"] = "one two three four five six seven eight nine ten eleven"
        with self.assertRaises(ContractValidationError):
            StoryScriptV1.from_dict(raw)

        raw2 = sample_story().to_dict()
        raw2["beats"][0]["fact_refs"] = ["hallucinated_fact"]
        with self.assertRaises(ContractValidationError):
            StoryScriptV1.from_dict(raw2)

    def test_audio_enforces_single_voice_engine_and_commercial_clean_stems(self) -> None:
        raw = sample_audio().to_dict()
        raw["voice_engine"] = "spliced_qwen_plus_chatterbox"
        with self.assertRaises(ValueError):
            AudioTimelineV1.from_dict(raw)

        raw2 = sample_audio().to_dict()
        raw2["music_envelope"][0]["stem_id"] = "demucs_stem_01"
        with self.assertRaises(ContractValidationError):
            AudioTimelineV1.from_dict(raw2)

        bad_metrics = BroadcastMetrics(-14.0, -1.1, 5.0, 0.01, 0.02, 0.95)
        ok, errs = bad_metrics.passes_gate_2()
        self.assertFalse(ok)
        self.assertTrue(any("Numeric WER" in e for e in errs))

    def test_video_enforces_3_lanes_persistent_stages_and_micro_beats(self) -> None:
        raw = sample_scene_graph().to_dict()
        raw["canvas"]["fps"] = 60
        with self.assertRaises(ContractValidationError):
            SceneGraphV1.from_dict(raw)

        raw2 = sample_scene_graph().to_dict()
        raw2["captions"][0]["y_px"] = 1190
        with self.assertRaises(ContractValidationError):
            SceneGraphV1.from_dict(raw2)

        raw3 = sample_scene_graph().to_dict()
        raw3["captions"][0]["y_px"] = 1480
        with self.assertRaises(ContractValidationError):
            SceneGraphV1.from_dict(raw3)

        with self.assertRaises(ContractValidationError):
            ThreeLaneLayout(
                headline_lane=SafeBox(64, 260, 824, 180),
                proof_stage_lane=SafeBox(64, 445, 824, 760),
                caption_lane=SafeBox(64, 1240, 824, 150),
            )

        raw4 = sample_scene_graph().to_dict()
        raw4["stages"] = raw4["stages"][:2]
        with self.assertRaises(ContractValidationError):
            SceneGraphV1.from_dict(raw4)

    def test_direction_enforces_stage_vs_micro_beat_pacing_and_6d_entropy(self) -> None:
        raw = sample_director().to_dict()
        raw["pacing_metrics"]["stage_count"] = 17
        with self.assertRaises(ContractValidationError):
            DirectorCueSheetV1.from_dict(raw)

        raw2 = sample_director().to_dict()
        raw2["pacing_metrics"]["micro_beat_cv"] = 0.15
        with self.assertRaises(ContractValidationError):
            DirectorCueSheetV1.from_dict(raw2)

        fp1 = ("A", "W1", "M1", "S1", "P1", "C1")
        fp2 = ("A", "W1", "M2", "S2", "P2", "C2")
        self.assertAlmostEqual(compute_6d_similarity(fp1, fp2), 0.44)

    def test_telemetry_efs_and_failure_ledger_90d_block(self) -> None:
        snap = TelemetrySnapshotV1(
            "telemetry_snapshot.v1", "ep01", 48, 42.0,
            0.22, 46200, 400, 300, 10000, 10000, 8000, 110.0, 80,
        )
        self.assertEqual(snap.compute_efs(), 100.0)

        entry = FailureLedgerEntry(
            "mut_001", "VIDEO", "caption_y_px", "1280", "Adjust caption baseline",
            ("e1", "e2", "e3", "e4"), 72.0, 68.5, "lower_hold_rate", "2026-11-01T00:00:00Z",
        )
        self.assertTrue(
            entry.blocks_proposal("VIDEO", "caption_y_px", "1280", datetime(2026, 12, 1, tzinfo=timezone.utc))
        )
        self.assertFalse(
            entry.blocks_proposal("VIDEO", "caption_y_px", "1280", datetime(2027, 3, 1, tzinfo=timezone.utc))
        )

    def test_json_schema_export(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            paths = export_canonical_json_schemas(Path(td))
            self.assertEqual(len(paths), 4)
            for p in paths:
                doc = json.loads(p.read_text(encoding="utf-8"))
                self.assertIn("$schema", doc)
                self.assertIn("required", doc)


if __name__ == "__main__":
    unittest.main()
