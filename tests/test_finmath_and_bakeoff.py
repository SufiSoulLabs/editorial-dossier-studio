"""Unit tests for Decimal Financial Kernel, Golden Mortgage Story, Locked Chatterbox Step 2 & WER."""

from __future__ import annotations

import ast
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from studio.audio.wer import (
    compute_numeric_wer,
    compute_word_error_rate,
    load_audio_beats_from_story_file,
    normalize_for_wer,
)
from studio.config import PROJECT_ROOT, load_studio_config
from studio.contracts import StoryScriptV1
from studio.episodes.golden_mortgage import (
    GOLDEN_EPISODE_ID,
    build_golden_mortgage_script,
    export_golden_mortgage_script,
)
from studio.kernel.finmath import compute_mortgage_frontload


class FinMathAndStep2AudioTests(unittest.TestCase):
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
        self.assertEqual(proof.to_verified_facts()["extra_interest_saved"], "$62,560")
        self.assertEqual(proof.math_hash(), compute_mortgage_frontload().math_hash())

    def test_golden_mortgage_file_handoff_and_calmer_chatterbox_pacing(self) -> None:
        story = build_golden_mortgage_script()
        self.assertEqual(StoryScriptV1.from_json(story.to_json()), story)
        self.assertEqual(story.episode_id, GOLDEN_EPISODE_ID)
        self.assertNotIn("send this", story.beats[-1].spoken_text.lower())

        with tempfile.TemporaryDirectory() as td:
            p = export_golden_mortgage_script(Path(td))
            ep_id, payload = load_audio_beats_from_story_file(p, cfg_weight_boost=0.14)
            self.assertEqual(ep_id, "ep_01_mortgage_frontload")
            self.assertEqual(len(payload), len(story.beats))
            # Verify calmer pacing boost applied cleanly (cfg_weight >= 0.50)
            self.assertTrue(all(b["chatterbox_cfg_weight"] >= 0.50 for b in payload))
            self.assertEqual(payload[-1]["pause_after_ms"], 0)

    def test_digit_normalized_wer_and_zero_numeric_wer(self) -> None:
        spoken = "On a 6.4% mortgage, 85% vanishes. Not year five, not year ten, year 19.3. Save $62,560."
        asr_ok = "On a 6.4% mortgage, 85% vanishes. Not year 5, not year 10, year 19.3. Save $62,560."
        self.assertEqual(compute_word_error_rate(spoken, asr_ok), 0.0)
        self.assertEqual(compute_numeric_wer(spoken, asr_ok), 0.0)
        self.assertIn("19.3", normalize_for_wer("year nineteen point three"))

        asr_bad = "On a 6.4% mortgage, 95% vanishes. Not year 5, not year 10, year 19.3. Save $62,560."
        self.assertGreater(compute_numeric_wer(spoken, asr_bad), 0.0)

    def test_one_in_one_out_chatterbox_locked_and_qwen_deleted(self) -> None:
        cfg = load_studio_config()
        self.assertEqual(cfg["locked_founder_decisions"]["voice_strategy_v1"], "chatterbox_locked_ref")
        self.assertEqual(cfg["locked_founder_decisions"]["locked_voice_speaker_id"], "dm_v2_narrator_ref")

        images_src = (PROJECT_ROOT / "cloud" / "images.py").read_text(encoding="utf-8")
        modal_src = (PROJECT_ROOT / "cloud" / "modal_v2.py").read_text(encoding="utf-8")
        dsp_src = (PROJECT_ROOT / "cloud" / "audio_dsp.py").read_text(encoding="utf-8")
        foley_src = (PROJECT_ROOT / "cloud" / "foley_dsp.py").read_text(encoding="utf-8")
        for src in (images_src, modal_src, dsp_src, foley_src):
            ast.parse(src)

        # Standalone isolation + GPU lessons + One In, One Out (zero Qwen3 leftovers!)
        combined = images_src + "\n" + modal_src
        self.assertIn('APP_NAME = "dollar-mechanics-v2-studio"', images_src)
        self.assertIn('VOLUME_NAME = "dm-v2-model-cache"', images_src)
        self.assertNotIn("qwen_tts", combined.lower())
        self.assertNotIn("qwen3", combined.lower())
        self.assertIn("torch.bfloat16", modal_src)
        self.assertIn("DummyWatermarker", modal_src)
        self.assertIn("libatomic1", images_src)
        self.assertIn('add_local_python_source("cloud")', images_src)
        self.assertIn("MMS_FA", modal_src)


if __name__ == "__main__":
    unittest.main()
