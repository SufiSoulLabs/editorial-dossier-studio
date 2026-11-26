"""Canonical Video Subsystem Contract — scene_graph.v1 (Persistent Stages + Micro-Beats + 3 Lanes)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .common import (
    ContractModel,
    ContractValidationError,
    ThreeLaneLayout,
    TransitionType,
    WorldMode,
)
from .video_packaging import CaptionChunk, CarouselSpec, CoverSpec

__all__ = [
    "CameraSpec",
    "CanvasSpec",
    "CaptionChunk",
    "CarouselSpec",
    "CoverSpec",
    "MicroBeat",
    "SceneGraphV1",
    "StageSpec",
    "StageTransition",
]


@dataclass(frozen=True)
class CanvasSpec(ContractModel):
    width: int
    height: int
    fps: int
    color_space: str

    def __post_init__(self) -> None:
        if (self.width, self.height) != (1080, 1920):
            raise ContractValidationError(f"Canvas must be 1080x1920; got {self.width}x{self.height}")
        if self.fps != 30:
            raise ContractValidationError(f"Rule 5 Violation: Master FPS must be 30 CFR; got {self.fps}")
        if self.color_space != "bt709":
            raise ContractValidationError(f"color_space must be 'bt709'; got '{self.color_space}'")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CanvasSpec:
        return cls(int(data["width"]), int(data["height"]), int(data["fps"]), str(data["color_space"]))


@dataclass(frozen=True)
class CameraSpec(ContractModel):
    zoom_from: float
    zoom_to: float
    easing: str

    def __post_init__(self) -> None:
        if self.zoom_from <= 0 or self.zoom_to <= 0:
            raise ContractValidationError("Camera zoom values must be positive")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CameraSpec:
        return cls(float(data["zoom_from"]), float(data["zoom_to"]), str(data["easing"]))


@dataclass(frozen=True)
class StageTransition(ContractModel):
    type: TransitionType
    duration_frames: int

    def __post_init__(self) -> None:
        if not (0 <= self.duration_frames <= 18):
            raise ContractValidationError(f"Transition duration_frames outside [0, 18]: {self.duration_frames}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StageTransition:
        return cls(TransitionType(data["type"]), int(data["duration_frames"]))


@dataclass(frozen=True)
class MicroBeat(ContractModel):
    """Directed visual mutation inside a persistent proof stage (highlight, zoom, stamp, counter lock)."""

    micro_beat_id: str
    trigger_frame: int
    anchor_word_id: str
    mutation_type: str
    prop: str
    offset_ms: int
    from_val: float
    to_val: float
    duration_frames: int
    easing: str

    def __post_init__(self) -> None:
        allowed = {
            "COUNTER_LOCK", "HIGHLIGHT_SWIPE", "INK_STAMP", "CAMERA_PUNCH",
            "ROW_REVEAL", "BAR_SLICE", "CURVE_DRAW", "CALLOUT_PIN",
        }
        if self.mutation_type not in allowed:
            raise ContractValidationError(f"Unknown mutation_type '{self.mutation_type}'")
        if self.trigger_frame < 0 or self.duration_frames <= 0:
            raise ContractValidationError("MicroBeat trigger_frame >= 0 and duration_frames > 0 required")
        if not (-100 <= self.offset_ms <= 100):
            raise ContractValidationError(f"MicroBeat offset_ms {self.offset_ms} outside [-100, 100]")

    def to_dict(self) -> dict[str, Any]:
        return {
            "micro_beat_id": self.micro_beat_id, "trigger_frame": self.trigger_frame,
            "anchor_word_id": self.anchor_word_id, "mutation_type": self.mutation_type,
            "prop": self.prop, "offset_ms": self.offset_ms, "from": self.from_val,
            "to": self.to_val, "duration_frames": self.duration_frames, "easing": self.easing,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MicroBeat:
        return cls(
            str(data["micro_beat_id"]), int(data["trigger_frame"]), str(data["anchor_word_id"]),
            str(data["mutation_type"]), str(data["prop"]), int(data["offset_ms"]),
            float(data["from"]), float(data["to"]), int(data["duration_frames"]), str(data["easing"]),
        )


@dataclass(frozen=True)
class StageSpec(ContractModel):
    """Persistent visual proof stage (3-6 per episode) hosting multiple timed micro-beats."""

    stage_id: str
    start_frame: int
    end_frame: int
    module: str
    headline_lane_text: str
    camera: CameraSpec
    transition_out: StageTransition
    props: dict[str, Any]
    micro_beats: tuple[MicroBeat, ...]

    def __post_init__(self) -> None:
        if self.start_frame < 0 or self.end_frame <= self.start_frame:
            raise ContractValidationError(f"Invalid stage range [{self.start_frame}, {self.end_frame}]")
        if not self.module.startswith("MOD_"):
            raise ContractValidationError(f"Stage module '{self.module}' must start with 'MOD_'")
        if not self.headline_lane_text.strip() or len(self.headline_lane_text.split()) > 7:
            raise ContractValidationError(f"Lane 1 headline '{self.headline_lane_text}' must be 1..7 words")
        if not self.micro_beats:
            raise ContractValidationError(f"Stage '{self.stage_id}' needs >= 1 directed micro-beat")
        for mb in self.micro_beats:
            if not (self.start_frame <= mb.trigger_frame < self.end_frame):
                raise ContractValidationError(f"MicroBeat '{mb.micro_beat_id}' outside stage bounds")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StageSpec:
        return cls(
            str(data["stage_id"]), int(data["start_frame"]), int(data["end_frame"]),
            str(data["module"]), str(data["headline_lane_text"]),
            CameraSpec.from_dict(data["camera"]), StageTransition.from_dict(data["transition_out"]),
            dict(data["props"]), tuple(MicroBeat.from_dict(m) for m in data["micro_beats"]),
        )


@dataclass(frozen=True)
class SceneGraphV1(ContractModel):
    schema_version: str
    canvas: CanvasSpec
    world_mode: WorldMode
    palette: dict[str, str]
    lanes: ThreeLaneLayout
    stages: tuple[StageSpec, ...]
    captions: tuple[CaptionChunk, ...]
    cover_spec: CoverSpec
    carousel_spec: CarouselSpec

    def __post_init__(self) -> None:
        if self.schema_version != "scene_graph.v1":
            raise ContractValidationError(f"Expected 'scene_graph.v1', got '{self.schema_version}'")
        if not (3 <= len(self.stages) <= 6):
            raise ContractValidationError(f"Persistent stages must be in [3, 6]; got {len(self.stages)}")
        total_mb = sum(len(s.micro_beats) for s in self.stages)
        if not (14 <= total_mb <= 22):
            raise ContractValidationError(f"Episode micro-beats must be in [14, 22]; got {total_mb}")
        if self.stages[0].start_frame != 0:
            raise ContractValidationError(f"First stage must start at frame 0; got {self.stages[0].start_frame}")
        for prev, curr in zip(self.stages, self.stages[1:]):
            if curr.start_frame != prev.end_frame:
                raise ContractValidationError(f"Non-contiguous stage boundary: {prev.stage_id} -> {curr.stage_id}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SceneGraphV1:
        return cls(
            str(data["schema_version"]), CanvasSpec.from_dict(data["canvas"]),
            WorldMode(data["world_mode"]), {str(k): str(v) for k, v in data["palette"].items()},
            ThreeLaneLayout.from_dict(data["lanes"]),
            tuple(StageSpec.from_dict(s) for s in data["stages"]),
            tuple(CaptionChunk.from_dict(c) for c in data.get("captions", [])),
            CoverSpec.from_dict(data["cover_spec"]), CarouselSpec.from_dict(data["carousel_spec"]),
        )
