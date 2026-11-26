"""Canonical Story Subsystem Contract — story_script.v1."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .common import (
    BeatPolarity,
    ContractModel,
    ContractValidationError,
    EmotionRegister,
    SourceCitation,
    StoryArchetype,
)

SHA256_RE = re.compile(r"^sha256:[0-9a-f]{16,64}$")


@dataclass(frozen=True)
class ProvenanceBlock(ContractModel):
    kernel_version: str
    sources: tuple[SourceCitation, ...]
    verified_facts: dict[str, str]
    math_hash: str

    def __post_init__(self) -> None:
        if not self.kernel_version.strip():
            raise ContractValidationError("kernel_version must be non-empty")
        if not self.sources:
            raise ContractValidationError("provenance.sources must contain at least one citation")
        if not self.verified_facts:
            raise ContractValidationError("provenance.verified_facts must be non-empty")
        if not SHA256_RE.match(self.math_hash):
            raise ContractValidationError(
                f"Invalid math_hash '{self.math_hash}'; expected 'sha256:<hex>'"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProvenanceBlock:
        return cls(
            kernel_version=str(data["kernel_version"]),
            sources=tuple(SourceCitation.from_dict(s) for s in data["sources"]),
            verified_facts={str(k): str(v) for k, v in data["verified_facts"].items()},
            math_hash=str(data["math_hash"]),
        )


@dataclass(frozen=True)
class StoryBeat(ContractModel):
    beat_id: str
    act: int
    intent: str
    emotion_register: EmotionRegister
    polarity: BeatPolarity
    energy: float
    cognitive_load: float
    spoken_text: str
    tts_normalized_text: str
    fact_refs: tuple[str, ...]
    visual_metaphor_hint: str
    pre_twist_silence_ms: int = 0
    acting: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.act not in (1, 2, 3):
            raise ContractValidationError(f"Beat act must be 1, 2, or 3; got {self.act}")
        if not (0.0 <= self.energy <= 1.0):
            raise ContractValidationError(f"Beat energy must be in [0, 1]; got {self.energy}")
        if not (0.0 <= self.cognitive_load <= 1.0):
            raise ContractValidationError(
                f"Beat cognitive_load must be in [0, 1]; got {self.cognitive_load}"
            )
        if not self.spoken_text.strip() or not self.tts_normalized_text.strip():
            raise ContractValidationError("spoken_text and tts_normalized_text must be non-empty")
        if self.pre_twist_silence_ms < 0 or self.pre_twist_silence_ms > 450:
            raise ContractValidationError(
                f"pre_twist_silence_ms must be in [0, 450]; got {self.pre_twist_silence_ms}"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StoryBeat:
        return cls(
            beat_id=str(data["beat_id"]),
            act=int(data["act"]),
            intent=str(data["intent"]),
            emotion_register=EmotionRegister(data["emotion_register"]),
            polarity=BeatPolarity(data["polarity"]),
            energy=float(data["energy"]),
            cognitive_load=float(data["cognitive_load"]),
            spoken_text=str(data["spoken_text"]),
            tts_normalized_text=str(data["tts_normalized_text"]),
            fact_refs=tuple(str(r) for r in data.get("fact_refs", [])),
            visual_metaphor_hint=str(data["visual_metaphor_hint"]),
            pre_twist_silence_ms=int(data.get("pre_twist_silence_ms", 0)),
            acting=dict(data.get("acting", {})),
        )


@dataclass(frozen=True)
class LoopBridge(ContractModel):
    closing_clause: str
    connects_to_opening_words: str

    def __post_init__(self) -> None:
        if not self.closing_clause.strip() or not self.connects_to_opening_words.strip():
            raise ContractValidationError("loop_bridge fields must be non-empty")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LoopBridge:
        return cls(
            closing_clause=str(data["closing_clause"]),
            connects_to_opening_words=str(data["connects_to_opening_words"]),
        )


@dataclass(frozen=True)
class CarouselSlideOutline(ContractModel):
    slide: int
    role: str
    headline: str
    cta: str | None = None

    def __post_init__(self) -> None:
        if not (1 <= self.slide <= 6):
            raise ContractValidationError(f"Carousel slide index must be 1..6; got {self.slide}")
        if not self.headline.strip():
            raise ContractValidationError("Carousel slide headline must be non-empty")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CarouselSlideOutline:
        return cls(
            slide=int(data["slide"]),
            role=str(data["role"]),
            headline=str(data["headline"]),
            cta=data.get("cta"),
        )


@dataclass(frozen=True)
class StoryScriptV1(ContractModel):
    schema_version: str
    episode_id: str
    archetype: StoryArchetype
    target_duration_s: int
    provenance: ProvenanceBlock
    beats: tuple[StoryBeat, ...]
    loop_bridge: LoopBridge
    dm_send_trigger: str
    comment_trigger: str
    carousel_outline: tuple[CarouselSlideOutline, ...]

    def __post_init__(self) -> None:
        if self.schema_version != "story_script.v1":
            raise ContractValidationError(
                f"Expected schema_version 'story_script.v1', got '{self.schema_version}'"
            )
        if not (30 <= self.target_duration_s <= 58):
            raise ContractValidationError(
                f"target_duration_s must be in [30, 58]; got {self.target_duration_s}"
            )
        if not self.beats:
            raise ContractValidationError("StoryScriptV1 must contain at least one beat")
        # Gate 1 Hook Law: Opening beat <= 10 words for <=1.2s comprehension lock
        hook_words = self.beats[0].spoken_text.split()
        if len(hook_words) > 10:
            raise ContractValidationError(
                f"Opening hook beat exceeds 10-word hard limit ({len(hook_words)} words)"
            )
        # Verify every fact_ref exists in verified_facts
        for beat in self.beats:
            for ref in beat.fact_refs:
                if ref not in self.provenance.verified_facts:
                    raise ContractValidationError(
                        f"Beat '{beat.beat_id}' references unknown fact '{ref}'"
                    )
        if not self.dm_send_trigger.strip() or not self.comment_trigger.strip():
            raise ContractValidationError("dm_send_trigger and comment_trigger must be non-empty")
        if len(self.carousel_outline) != 6:
            raise ContractValidationError(
                f"Companion carousel must have exactly 6 slides; got {len(self.carousel_outline)}"
            )
        slide_nums = [s.slide for s in self.carousel_outline]
        if slide_nums != [1, 2, 3, 4, 5, 6]:
            raise ContractValidationError(
                f"Carousel slides must be ordered [1..6]; got {slide_nums}"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StoryScriptV1:
        return cls(
            schema_version=str(data["schema_version"]),
            episode_id=str(data["episode_id"]),
            archetype=StoryArchetype(data["archetype"]),
            target_duration_s=int(data["target_duration_s"]),
            provenance=ProvenanceBlock.from_dict(data["provenance"]),
            beats=tuple(StoryBeat.from_dict(b) for b in data["beats"]),
            loop_bridge=LoopBridge.from_dict(data["loop_bridge"]),
            dm_send_trigger=str(data["dm_send_trigger"]),
            comment_trigger=str(data["comment_trigger"]),
            carousel_outline=tuple(
                CarouselSlideOutline.from_dict(s) for s in data["carousel_outline"]
            ),
        )
