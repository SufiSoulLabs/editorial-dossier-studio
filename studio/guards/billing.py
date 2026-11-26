"""Billing Circuit Breakers, LLM Free-Tier Router, Platform Capability & Cadence Guards."""

from __future__ import annotations

from dataclasses import dataclass

from studio.contracts.common import ExecutionMode

BYTES_PER_GB = 1024**3


@dataclass(frozen=True)
class R2GuardDecision:
    allowed: bool
    projected_gb: float
    limit_gb: float
    storage_target: str
    reason: str


@dataclass(frozen=True)
class ModalSpendDecision:
    mode: ExecutionMode
    mtd_usd: float
    remaining_credit_usd: float
    reason: str


@dataclass(frozen=True)
class LLMRouteDecision:
    provider: str
    reason: str


@dataclass(frozen=True)
class PublishCapabilityDecision:
    ig_mode: str
    yt_privacy_status: str
    send_telegram_flip_alert: bool
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class CadenceDecision:
    phase: str
    videos_per_day: int
    carousels_per_week: int
    reason: str


def check_r2_pre_put_guard(
    current_bucket_bytes: int,
    incoming_object_bytes: int,
    hard_abort_gb: float = 8.0,
) -> R2GuardDecision:
    """Enforce mandatory Cloudflare R2 Pre-PUT guard (hard-abort above 8.0 GB -> GitHub Releases)."""
    if current_bucket_bytes < 0 or incoming_object_bytes < 0:
        raise ValueError("Byte counts must be non-negative")
    projected_gb = (current_bucket_bytes + incoming_object_bytes) / BYTES_PER_GB
    if projected_gb > hard_abort_gb:
        return R2GuardDecision(
            allowed=False,
            projected_gb=round(projected_gb, 4),
            limit_gb=hard_abort_gb,
            storage_target="GITHUB_RELEASES",
            reason=(
                f"R2 Pre-PUT Guard triggered: projected {projected_gb:.3f} GB > "
                f"{hard_abort_gb:.1f} GB hard cap (10 GB billing cliff). Rerouting to GitHub Releases."
            ),
        )
    return R2GuardDecision(
        allowed=True,
        projected_gb=round(projected_gb, 4),
        limit_gb=hard_abort_gb,
        storage_target="CLOUDFLARE_R2",
        reason=f"Within R2 free-tier safety envelope ({projected_gb:.3f} GB / {hard_abort_gb:.1f} GB).",
    )


def check_modal_spend_guard(
    mtd_spend_usd: float,
    soft_halt_usd: float = 20.0,
    hard_cap_usd: float = 30.0,
    prefer_kaggle_gpu_fallback: bool = False,
) -> ModalSpendDecision:
    """Protect $0/mo guarantee on Modal Starter $30 credit pool.

    4 GB Laptop Law: NEVER route degraded rendering to local machine.
    Fallback routes strictly to GitHub Actions (16 GB free Linux runner) or Kaggle T4.
    """
    if mtd_spend_usd < 0:
        raise ValueError("mtd_spend_usd cannot be negative")
    remaining = round(max(0.0, hard_cap_usd - mtd_spend_usd), 2)
    if mtd_spend_usd >= hard_cap_usd:
        return ModalSpendDecision(
            mode=ExecutionMode.HARD_ABORT,
            mtd_usd=mtd_spend_usd,
            remaining_credit_usd=0.0,
            reason=f"Modal spend ${mtd_spend_usd:.2f} reached ${hard_cap_usd:.2f} hard cap. Modal aborted.",
        )
    if mtd_spend_usd >= soft_halt_usd:
        fb_mode = (
            ExecutionMode.KAGGLE_FALLBACK_GPU
            if prefer_kaggle_gpu_fallback
            else ExecutionMode.GHA_FALLBACK_CPU
        )
        return ModalSpendDecision(
            mode=fb_mode,
            mtd_usd=mtd_spend_usd,
            remaining_credit_usd=remaining,
            reason=(
                f"Modal spend ${mtd_spend_usd:.2f} crossed ${soft_halt_usd:.2f} soft-halt. "
                f"Routing to {fb_mode.value} (4 GB Laptop Law: zero local rendering)."
            ),
        )
    return ModalSpendDecision(
        mode=ExecutionMode.CLOUD_MODAL_GPU,
        mtd_usd=mtd_spend_usd,
        remaining_credit_usd=remaining,
        reason=f"Modal spend ${mtd_spend_usd:.2f} safely under ${soft_halt_usd:.2f} soft-halt.",
    )


def route_free_llm(
    task_tier: str,
    used_rpd: dict[str, int],
    gemini_flash_reserved_budget: int = 8,
    gemini_flash_hard_cap: int = 20,
    groq_cap: int = 1000,
    flash_lite_cap: int = 500,
    openrouter_cap: int = 50,
) -> LLMRouteDecision:
    """Task-aware free-tier LLM router respecting Gemini Flash's ~20 RPD free ceiling.

    task_tier:
      - 'CRAFT_CRITICAL': Narrative script polish & Creative Director EDL (prefers Gemini Flash)
      - 'HIGH_VOLUME': Radar, triage, JSON extraction, QA helpers (skips Gemini Flash by default)
    """
    g_flash = used_rpd.get("gemini_flash", 0)
    groq = used_rpd.get("groq", 0)
    g_lite = used_rpd.get("gemini_flash_lite", 0)
    openrouter = used_rpd.get("openrouter_free", 0)

    if task_tier == "CRAFT_CRITICAL":
        if g_flash < min(gemini_flash_reserved_budget, gemini_flash_hard_cap):
            return LLMRouteDecision("gemini_flash", "Reserved craft-critical Gemini Flash budget.")
        if groq < groq_cap:
            return LLMRouteDecision(
                "groq",
                f"Gemini Flash daily craft budget reached ({g_flash}/{gemini_flash_reserved_budget}); failing over to Groq.",
            )
        if g_lite < flash_lite_cap:
            return LLMRouteDecision("gemini_flash_lite", "Groq exhausted; failing over to Flash-Lite.")
        if openrouter < openrouter_cap:
            return LLMRouteDecision("openrouter_free", "Failing over to OpenRouter :free tier.")
        raise RuntimeError("All free-tier LLM RPD quotas exhausted for today.")

    if task_tier == "HIGH_VOLUME":
        if groq < groq_cap:
            return LLMRouteDecision("groq", "High-volume routing preserves Gemini Flash 20 RPD cap.")
        if g_lite < flash_lite_cap:
            return LLMRouteDecision("gemini_flash_lite", "Groq exhausted; routing to Flash-Lite.")
        if openrouter < openrouter_cap:
            return LLMRouteDecision("openrouter_free", "Routing to OpenRouter :free fallback.")
        raise RuntimeError("All high-volume free-tier LLM RPD quotas exhausted for today.")

    raise ValueError(f"Unknown task_tier '{task_tier}'")


def check_publish_capabilities(
    ig_followers: int,
    yt_audit_approved: bool,
    trial_reels_min_followers: int = 1000,
) -> PublishCapabilityDecision:
    """Enforce API-reality publishing rules for IG Trial Reels and YouTube API Audit."""
    reasons: list[str] = []
    if ig_followers >= trial_reels_min_followers:
        ig_mode = "TRIAL_REEL_ELIGIBLE"
        reasons.append(f"IG followers ({ig_followers}) >= {trial_reels_min_followers}: Trial Reels unlocked.")
    else:
        ig_mode = "STANDARD_REEL_ONLY"
        reasons.append(
            f"IG followers ({ig_followers}) < {trial_reels_min_followers}: standard Reel publish (Trial Reels locked)."
        )

    if yt_audit_approved:
        yt_privacy = "public"
        telegram_alert = False
        reasons.append("YouTube API Compliance Audit approved: direct public Shorts upload active.")
    else:
        yt_privacy = "private"
        telegram_alert = True
        reasons.append(
            "YT_AUDIT_PENDING: uploading private Shorts draft + sending 1-tap Telegram publish alert."
        )

    return PublishCapabilityDecision(
        ig_mode=ig_mode,
        yt_privacy_status=yt_privacy,
        send_telegram_flip_alert=telegram_alert,
        reasons=tuple(reasons),
    )


def check_cadence_ramp(
    channel_age_days: int,
    trailing_7ep_3s_hold: list[float],
    calibration_days: int = 14,
    hold_threshold: float = 0.75,
) -> CadenceDecision:
    """Enforce approved 14-day calibration ramp -> auto-scale at >=75% 3s hold for 7 straight eps."""
    if channel_age_days < calibration_days:
        return CadenceDecision(
            phase="CALIBRATION",
            videos_per_day=1,
            carousels_per_week=3,
            reason=f"Channel day {channel_age_days}/{calibration_days}: holding 1 Video/day calibration ramp.",
        )
    if len(trailing_7ep_3s_hold) >= 7 and all(h >= hold_threshold for h in trailing_7ep_3s_hold[-7:]):
        return CadenceDecision(
            phase="SCALE",
            videos_per_day=2,
            carousels_per_week=7,
            reason="Calibration complete & 7 consecutive episodes >= 75% 3s hold: scaled to 2 Videos + 1 Carousel/day.",
        )
    return CadenceDecision(
        phase="CALIBRATION_EXTENDED",
        videos_per_day=1,
        carousels_per_week=3,
        reason="Day >= 14, waiting for 7 consecutive episodes >= 75% 3s hold before doubling volume.",
    )
