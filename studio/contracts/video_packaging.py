"""Video packaging contracts — Captions (Lane 3), Swiss Cover (3:4), and 6-Slide Carousel."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .common import (
    LANE_3_CAPTIONS,
    PROFILE_GRID_COVER_SAFE_BOX,
    ContractModel,
    ContractValidationError,
    SafeBox,
)


@dataclass(frozen=True)
class CaptionChunk(ContractModel):
    chunk_id: str
    start_frame: int
    end_frame: int
    y_px: int
    tokens: tuple[str, ...]
    emphasis_idx: tuple[int, ...]

    def __post_init__(self) -> None:
        if self.start_frame < 0 or self.end_frame <= self.start_frame:
            raise ContractValidationError(f"Invalid caption range [{self.start_frame}, {self.end_frame}]")
        if not (LANE_3_CAPTIONS.y <= self.y_px <= LANE_3_CAPTIONS.y_max):
            raise ContractValidationError(
                f"Caption y_px={self.y_px} violates dedicated Lane 3 Caption Bounds "
                f"[{LANE_3_CAPTIONS.y}, {LANE_3_CAPTIONS.y_max}]"
            )
        if not (1 <= len(self.tokens) <= 7):
            raise ContractValidationError(
                f"Caption chunk '{self.chunk_id}' has {len(self.tokens)} tokens; max is 7"
            )
        for idx in self.emphasis_idx:
            if not (0 <= idx < len(self.tokens)):
                raise ContractValidationError(
                    f"emphasis_idx {idx} out of bounds for {len(self.tokens)} tokens"
                )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CaptionChunk:
        return cls(
            chunk_id=str(data["chunk_id"]),
            start_frame=int(data["start_frame"]),
            end_frame=int(data["end_frame"]),
            y_px=int(data["y_px"]),
            tokens=tuple(str(t) for t in data["tokens"]),
            emphasis_idx=tuple(int(i) for i in data.get("emphasis_idx", [])),
        )


@dataclass(frozen=True)
class CoverSpec(ContractModel):
    headline: str
    sub: str
    accent: str
    grid_safe_box: SafeBox = PROFILE_GRID_COVER_SAFE_BOX

    def __post_init__(self) -> None:
        if len(self.headline.split()) > 4:
            raise ContractValidationError(
                f"Swiss cover headline exceeds 4-word legibility bar: '{self.headline}'"
            )
        if not self.grid_safe_box.fits_within(PROFILE_GRID_COVER_SAFE_BOX):
            raise ContractValidationError(
                f"Cover grid_safe_box {self.grid_safe_box} exceeds 3:4 profile grid bounds"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CoverSpec:
        box = (
            SafeBox.from_dict(data["grid_safe_box"])
            if "grid_safe_box" in data
            else PROFILE_GRID_COVER_SAFE_BOX
        )
        return cls(
            headline=str(data["headline"]),
            sub=str(data["sub"]),
            accent=str(data["accent"]),
            grid_safe_box=box,
        )


@dataclass(frozen=True)
class CarouselSpec(ContractModel):
    format: str
    slides: int
    template_family: str

    def __post_init__(self) -> None:
        if self.format != "1080x1350":
            raise ContractValidationError(f"Carousel format must be '1080x1350'; got '{self.format}'")
        if self.slides != 6:
            raise ContractValidationError(f"Carousel must have 6 slides; got {self.slides}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CarouselSpec:
        return cls(
            format=str(data["format"]),
            slides=int(data["slides"]),
            template_family=str(data["template_family"]),
        )
