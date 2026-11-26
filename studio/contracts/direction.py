"""Canonical Direction Subsystem Contract — director_cue_sheet.v1 (SSOT Choreography)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .common import ContractModel, ContractValidationError


def compute_visual_frame(onset_ms: int, anticipation_ms: int = -33, fps: int = 30) -> int:
    """SSOT frame-lock quantization with psychoacoustic visual anticipation (-33ms = -1 frame @ 30fps)."""
    if fps != 30:
        raise ContractValidationError(f"Master FPS must be locked to 30; got {fps}")
    return max(0, round(((onset_ms + anticipation_ms) * fps) / 1000.0))


def compute_6d_similarity(fp_a: tuple[str, ...], fp_b: tuple[str, ...]) -> float:
    """Weighted 6-dimensional structural similarity across trailing episodes.

    Dimensions: (archetype, world_mode, opening_module, sonic_palette, pacing_profile, accent)
    """
    if len(fp_a) != 6 or len(fp_b) != 6:
        raise ContractValidationError("Entropy fingerprint must have exactly 6 dimensions")
    weights = (0.22, 0.22, 0.22, 0.14, 0.12, 0.08)
    return round(sum(w for a, b, w in zip(fp_a, fp_b, weights) if a == b), 4)


@dataclass(frozen=True)
class PacingMetrics(ContractModel):
    """Distinguishes persistent Stage Cuts (3-6) from Directed Micro-Beats (14-22)."""

    stage_count: int
    micro_beat_count: int
    mean_micro_beat_s: float
    micro_beat_cv: float
    max_static_ms: int

    def __post_init__(self) -> None:
        if not (3 <= self.stage_count <= 6):
            raise ContractValidationError(
                f"stage_count {self.stage_count} outside persistent-stage range [3, 6]"
            )
        if not (14 <= self.micro_beat_count <= 22):
            raise ContractValidationError(
                f"micro_beat_count {self.micro_beat_count} outside editorial range [14, 22]"
            )
        if not (1.5 <= self.mean_micro_beat_s <= 2.8):
            raise ContractValidationError(
                f"mean_micro_beat_s {self.mean_micro_beat_s} outside readable cadence [1.5, 2.8]s"
            )
        if self.micro_beat_cv < 0.35:
            raise ContractValidationError(
                f"Anti-metronome violation: micro_beat_cv {self.micro_beat_cv} < 0.35"
            )
        if self.max_static_ms > 1800:
            raise ContractValidationError(
                f"Static hold violation: max_static_ms {self.max_static_ms} > 1800ms"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PacingMetrics:
        return cls(
            stage_count=int(data["stage_count"]),
            micro_beat_count=int(data["micro_beat_count"]),
            mean_micro_beat_s=float(data["mean_micro_beat_s"]),
            micro_beat_cv=float(data["micro_beat_cv"]),
            max_static_ms=int(data["max_static_ms"]),
        )


@dataclass(frozen=True)
class CueEvent(ContractModel):
    frame: int
    time_ms: int
    anchor_word_id: str
    audio_event: str
    music_action: str
    video_action: str
    camera_impulse: str
    anticipation_ms: int = -33

    def __post_init__(self) -> None:
        if self.frame < 0 or self.time_ms < 0:
            raise ContractValidationError("CueEvent frame and time_ms must be non-negative")
        if self.anticipation_ms not in (-33, -16, 0):
            raise ContractValidationError(
                f"anticipation_ms must be -33 (kinetic), -16 (caption), or 0; got {self.anticipation_ms}"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CueEvent:
        return cls(
            frame=int(data["frame"]),
            time_ms=int(data["time_ms"]),
            anchor_word_id=str(data["anchor_word_id"]),
            audio_event=str(data["audio_event"]),
            music_action=str(data.get("music_action", "hold")),
            video_action=str(data["video_action"]),
            camera_impulse=str(data["camera_impulse"]),
            anticipation_ms=int(data.get("anticipation_ms", -33)),
        )


@dataclass(frozen=True)
class LoopSeamSpec(ContractModel):
    fade_frames: int
    audio_crossfade_ms: int
    visual_return_anchor: str

    def __post_init__(self) -> None:
        if not (2 <= self.fade_frames <= 15):
            raise ContractValidationError(f"fade_frames must be in [2, 15]; got {self.fade_frames}")
        if not (20 <= self.audio_crossfade_ms <= 80):
            raise ContractValidationError(
                f"audio_crossfade_ms must be in [20, 80]; got {self.audio_crossfade_ms}"
            )
        if not self.visual_return_anchor.strip():
            raise ContractValidationError("visual_return_anchor must be non-empty")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LoopSeamSpec:
        return cls(
            fade_frames=int(data["fade_frames"]),
            audio_crossfade_ms=int(data["audio_crossfade_ms"]),
            visual_return_anchor=str(data["visual_return_anchor"]),
        )


@dataclass(frozen=True)
class DirectorCueSheetV1(ContractModel):
    schema_version: str
    episode_id: str
    fps: int
    total_frames: int
    master_clock_source: str
    pacing_metrics: PacingMetrics
    entropy_fingerprint: tuple[str, ...]
    max_similarity_last_7: float
    cue_events: tuple[CueEvent, ...]
    loop_seam: LoopSeamSpec

    def __post_init__(self) -> None:
        if self.schema_version != "director_cue_sheet.v1":
            raise ContractValidationError(
                f"Expected schema_version 'director_cue_sheet.v1', got '{self.schema_version}'"
            )
        if self.fps != 30:
            raise ContractValidationError(f"Director FPS must be locked to 30; got {self.fps}")
        if self.total_frames <= 0:
            raise ContractValidationError("total_frames must be positive")
        if self.master_clock_source != "audio_timeline.v1":
            raise ContractValidationError(
                "Rule 5 Violation: master_clock_source must be 'audio_timeline.v1'"
            )
        if len(self.entropy_fingerprint) != 6:
            raise ContractValidationError(
                f"entropy_fingerprint must contain 6 dimensions; got {len(self.entropy_fingerprint)}"
            )
        if self.max_similarity_last_7 > 0.35:
            raise ContractValidationError(
                f"6D Entropy Violation: similarity {self.max_similarity_last_7} > 0.35 hard cap"
            )
        for ev in self.cue_events:
            if ev.frame >= self.total_frames:
                raise ContractValidationError(
                    f"CueEvent frame {ev.frame} exceeds total_frames ({self.total_frames})"
                )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DirectorCueSheetV1:
        return cls(
            schema_version=str(data["schema_version"]),
            episode_id=str(data["episode_id"]),
            fps=int(data["fps"]),
            total_frames=int(data["total_frames"]),
            master_clock_source=str(data["master_clock_source"]),
            pacing_metrics=PacingMetrics.from_dict(data["pacing_metrics"]),
            entropy_fingerprint=tuple(str(x) for x in data["entropy_fingerprint"]),
            max_similarity_last_7=float(data["max_similarity_last_7"]),
            cue_events=tuple(CueEvent.from_dict(e) for e in data.get("cue_events", [])),
            loop_seam=LoopSeamSpec.from_dict(data["loop_seam"]),
        )
