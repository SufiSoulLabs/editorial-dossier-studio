"""Shared enums, primitives, 3-lane safe layout geometry, and base contract helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from enum import StrEnum
from typing import Any, TypeVar

T = TypeVar("T", bound="ContractModel")


class ContractValidationError(ValueError):
    """Raised when a canonical studio data contract violates a hard invariant."""


class StoryArchetype(StrEnum):
    THE_HIDDEN_LEAK = "THE_HIDDEN_LEAK"
    THE_TWO_PERSON_SPLIT = "THE_TWO_PERSON_SPLIT"
    THE_REVERSE_AUDIT = "THE_REVERSE_AUDIT"
    THE_INSTITUTIONAL_TRICK = "THE_INSTITUTIONAL_TRICK"
    THE_TIME_MACHINE_COMPOUND = "THE_TIME_MACHINE_COMPOUND"
    THE_COUNTER_INTUITIVE_TRADEOFF = "THE_COUNTER_INTUITIVE_TRADEOFF"


class WorldMode(StrEnum):
    ARCHIVAL_LIGHT = "ARCHIVAL_LIGHT"
    FORENSIC_OBSIDIAN = "FORENSIC_OBSIDIAN"
    TACTILE_DESK_LEDGER = "TACTILE_DESK_LEDGER"


class SonicPalette(StrEnum):
    FORENSIC_TICKER = "FORENSIC_TICKER"
    NOIR_PULSE = "NOIR_PULSE"
    WARM_ANALOG_DOC = "WARM_ANALOG_DOC"
    CRISP_PERCUSSION_SPRINT = "CRISP_PERCUSSION_SPRINT"
    MINIMALIST_PIANO_TENSION = "MINIMALIST_PIANO_TENSION"


class VoiceEngine(StrEnum):
    """Strictly 1 unified voice engine per episode (zero cross-architecture splicing)."""

    QWEN3_TTS_1_7B_CUSTOMVOICE = "qwen3_tts_1.7b_customvoice"
    CHATTERBOX_LOCKED_REF = "chatterbox_locked_ref"
    QWEN3_TTS_1_7B_BASE_5REG = "qwen3_tts_1.7b_base_5reg"


class EmotionRegister(StrEnum):
    URGENT_CONSPIRATORIAL = "urgent_conspiratorial"
    ANALYTICAL_PROOF = "analytical_proof"
    QUIET_DISBELIEF = "quiet_disbelief"
    EMPOWERING_PAYOFF = "empowering_payoff"
    DOCUMENTARY_NEUTRAL = "documentary_neutral"


class BeatPolarity(StrEnum):
    SHOCK = "SHOCK"
    CLARITY = "CLARITY"
    TWIST_DREAD = "TWIST_DREAD"
    MASTERY_RELIEF = "MASTERY_RELIEF"


class TransitionType(StrEnum):
    HARD_CUT_PLOSIVE = "HARD_CUT_PLOSIVE"
    MATCH_CUT_SCALE = "MATCH_CUT_SCALE"
    WHIP_PAN_CONTRAST = "WHIP_PAN_CONTRAST"
    LOOP_MORPH_RETURN = "LOOP_MORPH_RETURN"


class GateStatus(StrEnum):
    PASS = "PASS"
    RETRY_STAGE = "RETRY_STAGE"
    QUARANTINE = "QUARANTINE"


class ExecutionMode(StrEnum):
    """4 GB Laptop Law: zero local rendering; degraded fallback runs in cloud CI/Kaggle."""

    CLOUD_MODAL_GPU = "CLOUD_MODAL_GPU"
    GHA_FALLBACK_CPU = "GHA_FALLBACK_CPU"
    KAGGLE_FALLBACK_GPU = "KAGGLE_FALLBACK_GPU"
    HARD_ABORT = "HARD_ABORT"


def _serialize_value(obj: Any) -> Any:
    if isinstance(obj, ContractModel):
        return obj.to_dict()
    if isinstance(obj, StrEnum):
        return obj.value
    if isinstance(obj, dict):
        return {k: _serialize_value(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_serialize_value(v) for v in obj]
    return obj


@dataclass(frozen=True)
class ContractModel:
    """Base immutable studio contract supporting deterministic JSON round-tripping."""

    def to_dict(self) -> dict[str, Any]:
        return {f.name: _serialize_value(getattr(self, f.name)) for f in fields(self)}

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=False)

    @classmethod
    def from_json(cls: type[T], raw: str) -> T:
        return cls.from_dict(json.loads(raw))

    @classmethod
    def from_dict(cls: type[T], data: dict[str, Any]) -> T:  # pragma: no cover - overridden
        raise NotImplementedError


@dataclass(frozen=True)
class SafeBox(ContractModel):
    """Axis-aligned rectangle in 1080x1920 pixel space."""

    x: int
    y: int
    w: int
    h: int

    def __post_init__(self) -> None:
        if self.x < 0 or self.y < 0 or self.w <= 0 or self.h <= 0:
            raise ContractValidationError(f"Invalid SafeBox dimensions: {self}")
        if self.x + self.w > 1080 or self.y + self.h > 1920:
            raise ContractValidationError(f"SafeBox exceeds 1080x1920 canvas: {self}")

    @property
    def x_max(self) -> int:
        return self.x + self.w

    @property
    def y_max(self) -> int:
        return self.y + self.h

    def fits_within(self, outer: SafeBox) -> bool:
        return (
            self.x >= outer.x
            and self.y >= outer.y
            and self.x_max <= outer.x_max
            and self.y_max <= outer.y_max
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SafeBox:
        return cls(x=int(data["x"]), y=int(data["y"]), w=int(data["w"]), h=int(data["h"]))


# 3 Strict Non-Overlapping Vertical Lanes clearing 2026 IG Reels & YT Shorts HUDs (1080x1920)
# Top HUD cleared: y >= 260 | Right rail cleared: x_max <= 888 (192px) | Bottom HUD cleared: y_max <= 1390 (530px)
LANE_1_HEADLINE = SafeBox(x=64, y=260, w=824, h=180)      # y:[260..440]  (Headline / Premise Lane)
LANE_2_PROOF_STAGE = SafeBox(x=64, y=460, w=824, h=760)   # y:[460..1220] (Persistent Visual Proof Stage)
LANE_3_CAPTIONS = SafeBox(x=64, y=1240, w=824, h=150)     # y:[1240..1390] (Dedicated Semantic Caption Lane)
PROFILE_GRID_COVER_SAFE_BOX = SafeBox(x=64, y=260, w=824, h=1180)  # y:[260..1440] inside 3:4 grid (240..1680)


@dataclass(frozen=True)
class ThreeLaneLayout(ContractModel):
    """Strict 3-lane vertical contract preventing HUD occlusion and text-over-chart collisions."""

    headline_lane: SafeBox = LANE_1_HEADLINE
    proof_stage_lane: SafeBox = LANE_2_PROOF_STAGE
    caption_lane: SafeBox = LANE_3_CAPTIONS

    def __post_init__(self) -> None:
        if not self.headline_lane.fits_within(LANE_1_HEADLINE):
            raise ContractValidationError(
                f"headline_lane {self.headline_lane} exceeds Lane 1 bounds {LANE_1_HEADLINE}"
            )
        if not self.proof_stage_lane.fits_within(LANE_2_PROOF_STAGE):
            raise ContractValidationError(
                f"proof_stage_lane {self.proof_stage_lane} exceeds Lane 2 bounds {LANE_2_PROOF_STAGE}"
            )
        if not self.caption_lane.fits_within(LANE_3_CAPTIONS):
            raise ContractValidationError(
                f"caption_lane {self.caption_lane} exceeds Lane 3 bounds {LANE_3_CAPTIONS}"
            )
        if self.headline_lane.y_max + 20 > self.proof_stage_lane.y:
            raise ContractValidationError("Lane 1 -> Lane 2 requires >= 20px non-overlapping gutter")
        if self.proof_stage_lane.y_max + 20 > self.caption_lane.y:
            raise ContractValidationError("Lane 2 -> Lane 3 requires >= 20px non-overlapping gutter")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ThreeLaneLayout:
        return cls(
            headline_lane=SafeBox.from_dict(data["headline_lane"]),
            proof_stage_lane=SafeBox.from_dict(data["proof_stage_lane"]),
            caption_lane=SafeBox.from_dict(data["caption_lane"]),
        )


@dataclass(frozen=True)
class SourceCitation(ContractModel):
    """Official US government / institutional data citation."""

    provider: str
    series: str
    value: float | str
    as_of: str

    def __post_init__(self) -> None:
        allowed = {"FRED", "BLS", "US_TREASURY", "CFPB", "IRS"}
        if self.provider not in allowed:
            raise ContractValidationError(
                f"Citation provider '{self.provider}' not in authoritative set {sorted(allowed)}"
            )
        if not self.series.strip() or not self.as_of.strip():
            raise ContractValidationError("Citation series and as_of date must be non-empty")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SourceCitation:
        return cls(
            provider=str(data["provider"]),
            series=str(data["series"]),
            value=data["value"],
            as_of=str(data["as_of"]),
        )
