"""Unit tests for Billing Circuit Breakers, LLM Router, Platform Gates, Cadence & Pre-Flight."""

from __future__ import annotations

import unittest

from studio.config import load_studio_config
from studio.contracts.common import ExecutionMode
from studio.guards import (
    check_cadence_ramp,
    check_modal_spend_guard,
    check_publish_capabilities,
    check_r2_pre_put_guard,
    route_free_llm,
)
from studio.preflight import run_preflight


class GuardsAndPreflightTests(unittest.TestCase):
    def test_r2_pre_put_guard_aborts_before_billing_cliff(self) -> None:
        gb = 1024**3
        ok = check_r2_pre_put_guard(current_bucket_bytes=int(1.2 * gb), incoming_object_bytes=int(0.05 * gb))
        self.assertTrue(ok.allowed)
        self.assertEqual(ok.storage_target, "CLOUDFLARE_R2")

        blocked = check_r2_pre_put_guard(current_bucket_bytes=int(7.98 * gb), incoming_object_bytes=int(0.05 * gb))
        self.assertFalse(blocked.allowed)
        self.assertEqual(blocked.storage_target, "GITHUB_RELEASES")

    def test_modal_spend_circuit_breaker_thresholds(self) -> None:
        self.assertEqual(check_modal_spend_guard(7.50).mode, ExecutionMode.CLOUD_MODAL_GPU)
        self.assertEqual(check_modal_spend_guard(20.00).mode, ExecutionMode.GHA_FALLBACK_CPU)
        self.assertEqual(
            check_modal_spend_guard(20.00, prefer_kaggle_gpu_fallback=True).mode,
            ExecutionMode.KAGGLE_FALLBACK_GPU,
        )
        self.assertEqual(check_modal_spend_guard(30.00).mode, ExecutionMode.HARD_ABORT)

    def test_free_llm_router_protects_gemini_flash_20_rpd_cap(self) -> None:
        r_craft = route_free_llm("CRAFT_CRITICAL", {"gemini_flash": 4, "groq": 10})
        self.assertEqual(r_craft.provider, "gemini_flash")

        r_failover = route_free_llm("CRAFT_CRITICAL", {"gemini_flash": 8, "groq": 10})
        self.assertEqual(r_failover.provider, "groq")

        r_bulk = route_free_llm("HIGH_VOLUME", {"gemini_flash": 0, "groq": 50})
        self.assertEqual(r_bulk.provider, "groq")

    def test_publish_capability_gates_ig_and_youtube_audit(self) -> None:
        pre = check_publish_capabilities(ig_followers=420, yt_audit_approved=False)
        self.assertEqual(pre.ig_mode, "STANDARD_REEL_ONLY")
        self.assertEqual(pre.yt_privacy_status, "private")
        self.assertTrue(pre.send_telegram_flip_alert)

        post = check_publish_capabilities(ig_followers=1250, yt_audit_approved=True)
        self.assertEqual(post.ig_mode, "TRIAL_REEL_ELIGIBLE")
        self.assertEqual(post.yt_privacy_status, "public")
        self.assertFalse(post.send_telegram_flip_alert)

    def test_cadence_14_day_calibration_and_auto_scale(self) -> None:
        c_early = check_cadence_ramp(channel_age_days=10, trailing_7ep_3s_hold=[0.82] * 7)
        self.assertEqual(c_early.phase, "CALIBRATION")
        self.assertEqual(c_early.videos_per_day, 1)

        c_wait = check_cadence_ramp(channel_age_days=15, trailing_7ep_3s_hold=[0.80, 0.72, 0.79, 0.78, 0.81, 0.77, 0.76])
        self.assertEqual(c_wait.phase, "CALIBRATION_EXTENDED")
        self.assertEqual(c_wait.videos_per_day, 1)

        c_scale = check_cadence_ramp(channel_age_days=15, trailing_7ep_3s_hold=[0.78, 0.76, 0.80, 0.75, 0.82, 0.79, 0.81])
        self.assertEqual(c_scale.phase, "SCALE")
        self.assertEqual(c_scale.videos_per_day, 2)
        self.assertEqual(c_scale.carousels_per_week, 7)

    def test_config_and_preflight_pass_offline(self) -> None:
        cfg = load_studio_config()
        self.assertEqual(cfg["studio_handle"], "@dollarmechanics")
        passed, report = run_preflight(strict_env=False, env={})
        self.assertTrue(passed)
        self.assertEqual(len(report["exported_schemas"]), 4)
        self.assertFalse(report["hardware"]["local_render_allowed"])
        self.assertFalse(report["env_ready_for_cloud_live"])


if __name__ == "__main__":
    unittest.main()
