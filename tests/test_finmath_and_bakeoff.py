"""Unit tests for Decimal Financial Kernel, Golden Mortgage Script, Blind Bakeoff & Modal v2 isolation."""

from __future__ import annotations

import ast
import json
import shutil
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from studio.audio.bakeoff import (
    BLIND_CONTENDERS,
    compute_numeric_wer,
    compute_word_error_rate,
    create_blind_mapping,
    load_bakeoff_beats_from_story_file,
    lock_bakeoff_winner,
    render_blind_listening_card,
)
from studio.config import DEFAULT_CONFIG_PATH, PROJECT_ROOT
from studio.contracts import StoryScriptV1
from studio.episodes.golden_mortgage import (
    GOLDEN_EPISODE_ID,
    build_golden_mortgage_script,
    export_golden_mortgage_script,
)
from studio.kernel.finmath import compute_mortgage_frontload


class FinMathAndBakeoffTests(unittest.TestCase):
    def test_decimal_mortgage_frontload_exact_ground_truth(self) -> None:
        proof = compute_mortgage_frontload(
            principal=Decimal("400000"),
            annual_rate_pct=Decimal("6.42"),
            term_years=30,
            extra_monthly=Decimal("100"),
        )
        self.assertEqual(proof.monthly_pi, Decimal("2507.26"))
        self.assertEqual(proof.month1_interest, Decimal("2140.00"))
        self.assertEqual(proof.month1_principal, Decimal("367.26"))
        self.assertEqual(proof.month1_interest_pct, Decimal("85.4"))
        self.assertEqual(proof.year1_interest, Decimal("25547.98"))
        self.assertEqual(proof.year1_principal, Decimal("4539.19"))
        self.assertEqual(proof.year1_interest_pct, Decimal("84.9"))
        self.assertEqual(proof.crossover_month, 232)
        self.assertEqual(proof.crossover_year, Decimal("19.3"))
        self.assertEqual(proof.total_interest_30yr, Decimal("502615.07"))
        self.assertEqual(proof.extra_years_shaved, Decimal("3.1"))
        self.assertEqual(proof.extra_interest_saved, Decimal("62559.92"))

        facts = proof.to_verified_facts()
        self.assertEqual(facts["extra_interest_saved"], "$62,560")
        self.assertTrue(proof.math_hash().startswith("sha256:"))
        self.assertEqual(proof.math_hash(), compute_mortgage_frontload().math_hash())

    def test_golden_mortgage_script_round_trip_and_prestige_loop_tweak(self) -> None:
        story = build_golden_mortgage_script()
        self.assertEqual(StoryScriptV1.from_json(story.to_json()), story)

        # Verify Founder's craft tweak: ZERO spoken "send this" CTA; clean seamless loop cadence
        closing_beat = story.beats[-1]
        self.assertNotIn("send this", closing_beat.spoken_text.lower())
        self.assertNotIn("send this", closing_beat.tts_normalized_text.lower())
        self.assertTrue(closing_beat.tts_normalized_text.lower().endswith("is the exact reason"))
        self.assertIn("caption_and_quiet_seal", story.dm_send_trigger)

        self.assertEqual(story.episode_id, "ep_01_mortgage_frontload")
        self.assertEqual(GOLDEN_EPISODE_ID, "ep_01_mortgage_frontload")
        # Step 1 -> Step 2 file-only handoff (1_story.json)
        with tempfile.TemporaryDirectory() as td:
            p = export_golden_mortgage_script(Path(td))
            self.assertEqual(p.name, "1_story.json")
            ep_id, payload = load_bakeoff_beats_from_story_file(p)
            self.assertEqual(ep_id, "ep_01_mortgage_frontload")
            self.assertEqual(len(payload), len(story.beats))
            self.assertEqual(payload[4]["pause_after_ms"], 240)  # Pre-twist silence pocket

    def test_wer_numeric_wer_and_blind_winner_lock(self) -> None:
        ref = "On a six point four percent mortgage eighty five percent vanishes"
        self.assertEqual(compute_word_error_rate(ref, ref), 0.0)
        self.assertEqual(compute_numeric_wer(ref, ref), 0.0)

        # Catch mangled numeric token even when global WER is small
        bad_num = "On a six point four percent mortgage ninety five percent vanishes"
        self.assertGreater(compute_numeric_wer(ref, bad_num), 0.0)

        blind_map = create_blind_mapping(BLIND_CONTENDERS, seed=20261127)
        self.assertEqual(sorted(blind_map.keys()), ["take_1", "take_2", "take_3"])
        self.assertEqual(
            {v["contender_id"] for v in blind_map.values()},
            {"qwen3_ryan", "qwen3_aiden", "chatterbox_us_ref"},
        )

        card = render_blind_listening_card(
            "dm_v2_01_mortgage_frontload",
            {
                "take_1": {
                    "duration_s": 41.8,
                    "lufs": -14.02,
                    "true_peak_dbtp": -1.10,
                    "wer_global": 0.005,
                    "wer_numeric": 0.0,
                    "gate2_ok": True,
                }
            },
        )
        # Ensure listening card NEVER leaks model identities
        self.assertNotIn("qwen", card.lower())
        self.assertNotIn("chatterbox", card.lower())

        with tempfile.TemporaryDirectory() as td:
            key_p = Path(td) / "blind_key.json"
            cfg_p = Path(td) / "studio_config.json"
            key_p.write_text(json.dumps(blind_map), encoding="utf-8")
            shutil.copyfile(DEFAULT_CONFIG_PATH, cfg_p)

            winner = lock_bakeoff_winner("take_2", key_p, cfg_p)
            updated = json.loads(cfg_p.read_text(encoding="utf-8"))
            self.assertEqual(
                updated["locked_founder_decisions"]["voice_strategy_v1"],
                winner["voice_engine"],
            )
            self.assertEqual(
                updated["locked_founder_decisions"]["locked_voice_speaker_id"],
                winner["speaker_id"],
            )
            self.assertFalse(updated["locked_founder_decisions"]["voice_splicing_allowed"])

    def test_modal_v2_standalone_isolation_and_gpu_lessons(self) -> None:
        images_src = (PROJECT_ROOT / "cloud" / "images.py").read_text(encoding="utf-8")
        modal_src = (PROJECT_ROOT / "cloud" / "modal_v2.py").read_text(encoding="utf-8")
        dsp_src = (PROJECT_ROOT / "cloud" / "audio_dsp.py").read_text(encoding="utf-8")
        for src in (images_src, modal_src, dsp_src):
            ast.parse(src)
        combined = images_src + "\n" + modal_src
        self.assertIn('APP_NAME = "dollar-mechanics-v2-studio"', images_src)
        self.assertIn('VOLUME_NAME = "dm-v2-model-cache"', images_src)
        self.assertNotIn("dollar-mechanics-studio", combined)
        self.assertNotIn("dm-studio-model-cache", combined)
        self.assertIn("torch.bfloat16", modal_src)
        self.assertIn("DummyWatermarker", modal_src)
        self.assertIn("libatomic1", images_src)
        self.assertIn('add_local_python_source("cloud")', images_src)
        self.assertIn('attn_implementation="sdpa"', modal_src)


if __name__ == "__main__":
    unittest.main()
