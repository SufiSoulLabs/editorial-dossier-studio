"""QA Gate Verdicts, API-Verified Telemetry, EFS Scoring, and Failure Ledger Contracts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from .common import ContractModel, ContractValidationError, GateStatus


def _clamp_0_100(val: float, low: float, high: float) -> float:
    if high <= low:
        return 0.0
    score = ((val - low) / (high - low)) * 100.0
    return max(0.0, min(100.0, score))


@dataclass(frozen=True)
class QAGateVerdict(ContractModel):
    gate_number: int
    gate_name: str
    status: GateStatus
    metrics: dict[str, float | int | str | bool]
    reasons: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.gate_number not in (1, 2, 3, 4, 5):
            raise ContractValidationError(f"gate_number must be 1..5; got {self.gate_number}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> QAGateVerdict:
        return cls(
            gate_number=int(data["gate_number"]),
            gate_name=str(data["gate_name"]),
            status=GateStatus(data["status"]),
            metrics=dict(data["metrics"]),
            reasons=tuple(str(r) for r in data.get("reasons", [])),
        )


@dataclass(frozen=True)
class TelemetrySnapshotV1(ContractModel):
    """Strictly API-verifiable telemetry snapshot (T+48h / T+72h / T+7d)."""

    schema_version: str
    episode_id: str
    window_hours: int
    duration_s: float
    ig_reels_skip_rate: float
    ig_reels_avg_watch_time_ms: int
    ig_shares: int
    ig_saved: int
    ig_reach: int
    yt_views: int
    yt_engaged_views: int
    yt_average_view_percentage: float
    yt_subscribers_gained: int

    def __post_init__(self) -> None:
        if self.schema_version != "telemetry_snapshot.v1":
            raise ContractValidationError(f"Invalid schema_version '{self.schema_version}'")
        if self.window_hours < 48:
            raise ContractValidationError(
                f"Primary evaluation window must be >= 48h (IG lag guard); got {self.window_hours}h"
            )
        if not (0.0 <= self.ig_reels_skip_rate <= 1.0):
            raise ContractValidationError("ig_reels_skip_rate must be in [0, 1]")
        if self.duration_s <= 0:
            raise ContractValidationError("duration_s must be positive")

    def compute_efs(self) -> float:
        """Compute normalized Episode Fitness Score [0..100] from API-verified metrics."""
        hold_rate = 1.0 - self.ig_reels_skip_rate
        ig_watch_pct = (self.ig_reels_avg_watch_time_ms / 1000.0) / self.duration_s * 100.0
        blended_watch_pct = (ig_watch_pct + self.yt_average_view_percentage) / 2.0
        sends_rate = (self.ig_shares / self.ig_reach) if self.ig_reach > 0 else 0.0
        saves_rate = (self.ig_saved / self.ig_reach) if self.ig_reach > 0 else 0.0
        yt_subs_per_1k = (
            (self.yt_subscribers_gained / self.yt_views) * 1000.0 if self.yt_views > 0 else 0.0
        )

        s_hold = _clamp_0_100(hold_rate, 0.55, 0.78)
        s_watch = _clamp_0_100(blended_watch_pct, 60.0, 110.0)
        s_sends = _clamp_0_100(sends_rate, 0.005, 0.040)
        s_saves = _clamp_0_100(saves_rate, 0.005, 0.030)
        s_yt_sub = _clamp_0_100(yt_subs_per_1k, 1.0, 8.0)

        efs = 0.30 * s_hold + 0.25 * s_watch + 0.25 * s_sends + 0.15 * s_saves + 0.05 * s_yt_sub
        return round(efs, 2)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TelemetrySnapshotV1:
        return cls(
            schema_version=str(data["schema_version"]),
            episode_id=str(data["episode_id"]),
            window_hours=int(data["window_hours"]),
            duration_s=float(data["duration_s"]),
            ig_reels_skip_rate=float(data["ig_reels_skip_rate"]),
            ig_reels_avg_watch_time_ms=int(data["ig_reels_avg_watch_time_ms"]),
            ig_shares=int(data["ig_shares"]),
            ig_saved=int(data["ig_saved"]),
            ig_reach=int(data["ig_reach"]),
            yt_views=int(data["yt_views"]),
            yt_engaged_views=int(data["yt_engaged_views"]),
            yt_average_view_percentage=float(data["yt_average_view_percentage"]),
            yt_subscribers_gained=int(data["yt_subscribers_gained"]),
        )


@dataclass(frozen=True)
class FailureLedgerEntry(ContractModel):
    """Immutable record of a reverted WIP=1 mutation to prevent dead-end repeats."""

    mutation_id: str
    segment: str
    parameter_key: str
    parameter_value: str
    hypothesis: str
    cohort_ids: tuple[str, ...]
    control_efs: float
    treatment_efs: float
    root_cause_tag: str
    timestamp_utc: str

    def __post_init__(self) -> None:
        if self.segment not in {"STORY", "AUDIO", "VIDEO", "DIRECTION"}:
            raise ContractValidationError(f"Invalid craft segment '{self.segment}'")
        if len(self.cohort_ids) < 4:
            raise ContractValidationError(
                f"Evolution cohort requires N>=4 episodes; got {len(self.cohort_ids)}"
            )

    def blocks_proposal(
        self,
        segment: str,
        parameter_key: str,
        parameter_value: str,
        now_utc: datetime,
        cooldown_days: int = 90,
    ) -> bool:
        if (self.segment, self.parameter_key, self.parameter_value) != (
            segment,
            parameter_key,
            parameter_value,
        ):
            return False
        logged_dt = datetime.fromisoformat(self.timestamp_utc.replace("Z", "+00:00"))
        if now_utc.tzinfo is None:
            now_utc = now_utc.replace(tzinfo=timezone.utc)
        return (now_utc - logged_dt) < timedelta(days=cooldown_days)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FailureLedgerEntry:
        return cls(
            mutation_id=str(data["mutation_id"]),
            segment=str(data["segment"]),
            parameter_key=str(data["parameter_key"]),
            parameter_value=str(data["parameter_value"]),
            hypothesis=str(data["hypothesis"]),
            cohort_ids=tuple(str(x) for x in data["cohort_ids"]),
            control_efs=float(data["control_efs"]),
            treatment_efs=float(data["treatment_efs"]),
            root_cause_tag=str(data["root_cause_tag"]),
            timestamp_utc=str(data["timestamp_utc"]),
        )
