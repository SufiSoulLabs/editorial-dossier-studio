"""Canonical Data Contracts package & JSON Schema Draft 2020-12 exporter."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .audio import (
    AudioTimelineV1,
    BroadcastMetrics,
    FoleyEvent,
    MusicActEnvelope,
    SilencePocket,
    WordToken,
)
from .common import (
    LANE_1_HEADLINE,
    LANE_2_PROOF_STAGE,
    LANE_3_CAPTIONS,
    PROFILE_GRID_COVER_SAFE_BOX,
    BeatPolarity,
    ContractModel,
    ContractValidationError,
    EmotionRegister,
    ExecutionMode,
    GateStatus,
    SafeBox,
    SonicPalette,
    SourceCitation,
    StoryArchetype,
    ThreeLaneLayout,
    TransitionType,
    VoiceEngine,
    WorldMode,
)
from .direction import (
    CueEvent,
    DirectorCueSheetV1,
    LoopSeamSpec,
    PacingMetrics,
    compute_6d_similarity,
    compute_visual_frame,
)
from .evolution import FailureLedgerEntry, QAGateVerdict, TelemetrySnapshotV1
from .story import (
    CarouselSlideOutline,
    LoopBridge,
    ProvenanceBlock,
    StoryBeat,
    StoryScriptV1,
)
from .video import (
    CameraSpec,
    CanvasSpec,
    CaptionChunk,
    CarouselSpec,
    CoverSpec,
    MicroBeat,
    SceneGraphV1,
    StageSpec,
    StageTransition,
)

__all__ = [
    "AudioTimelineV1",
    "BeatPolarity",
    "BroadcastMetrics",
    "CameraSpec",
    "CanvasSpec",
    "CaptionChunk",
    "CarouselSlideOutline",
    "CarouselSpec",
    "ContractModel",
    "ContractValidationError",
    "CoverSpec",
    "CueEvent",
    "DirectorCueSheetV1",
    "EmotionRegister",
    "ExecutionMode",
    "FailureLedgerEntry",
    "FoleyEvent",
    "GateStatus",
    "LANE_1_HEADLINE",
    "LANE_2_PROOF_STAGE",
    "LANE_3_CAPTIONS",
    "LoopBridge",
    "LoopSeamSpec",
    "MicroBeat",
    "MusicActEnvelope",
    "PROFILE_GRID_COVER_SAFE_BOX",
    "PacingMetrics",
    "ProvenanceBlock",
    "QAGateVerdict",
    "SafeBox",
    "SceneGraphV1",
    "SilencePocket",
    "SonicPalette",
    "SourceCitation",
    "StageSpec",
    "StageTransition",
    "StoryArchetype",
    "StoryBeat",
    "StoryScriptV1",
    "TelemetrySnapshotV1",
    "ThreeLaneLayout",
    "TransitionType",
    "VoiceEngine",
    "WordToken",
    "WorldMode",
    "compute_6d_similarity",
    "compute_visual_frame",
    "export_canonical_json_schemas",
]


def _canonical_schemas() -> dict[str, dict[str, Any]]:
    """Authoritative JSON Schema Draft 2020-12 definitions for all 4 core subsystem contracts."""
    draft = "https://json-schema.org/draft/2020-12/schema"
    return {
        "story_script.v1": {
            "$schema": draft,
            "$id": "https://dollarmechanics.studio/schemas/story_script.v1.schema.json",
            "title": "StoryScriptV1",
            "type": "object",
            "required": [
                "schema_version",
                "episode_id",
                "archetype",
                "target_duration_s",
                "provenance",
                "beats",
                "loop_bridge",
                "dm_send_trigger",
                "comment_trigger",
                "carousel_outline",
            ],
            "properties": {
                "schema_version": {"const": "story_script.v1"},
                "episode_id": {"type": "string", "minLength": 1},
                "archetype": {"enum": [e.value for e in StoryArchetype]},
                "target_duration_s": {"type": "integer", "minimum": 30, "maximum": 58},
                "provenance": {
                    "type": "object",
                    "required": ["kernel_version", "sources", "verified_facts", "math_hash"],
                },
                "beats": {"type": "array", "minItems": 1},
                "loop_bridge": {
                    "type": "object",
                    "required": ["closing_clause", "connects_to_opening_words"],
                },
                "dm_send_trigger": {"type": "string", "minLength": 1},
                "comment_trigger": {"type": "string", "minLength": 1},
                "carousel_outline": {"type": "array", "minItems": 6, "maxItems": 6},
            },
        },
        "audio_timeline.v1": {
            "$schema": draft,
            "$id": "https://dollarmechanics.studio/schemas/audio_timeline.v1.schema.json",
            "title": "AudioTimelineV1",
            "type": "object",
            "required": [
                "schema_version",
                "episode_id",
                "voice_engine",
                "voice_speaker_id",
                "sample_rate_hz",
                "duration_ms",
                "aligner_used",
                "master_wav_uri",
                "broadcast_metrics",
                "words",
                "silence_pockets",
                "foley_events",
                "music_envelope",
            ],
            "properties": {
                "schema_version": {"const": "audio_timeline.v1"},
                "voice_engine": {"enum": [e.value for e in VoiceEngine]},
                "voice_speaker_id": {"type": "string", "minLength": 1},
                "sample_rate_hz": {"const": 48000},
                "duration_ms": {"type": "integer", "minimum": 1},
                "words": {"type": "array", "minItems": 1},
            },
        },
        "scene_graph.v1": {
            "$schema": draft,
            "$id": "https://dollarmechanics.studio/schemas/scene_graph.v1.schema.json",
            "title": "SceneGraphV1",
            "type": "object",
            "required": [
                "schema_version",
                "canvas",
                "world_mode",
                "palette",
                "lanes",
                "stages",
                "captions",
                "cover_spec",
                "carousel_spec",
            ],
            "properties": {
                "schema_version": {"const": "scene_graph.v1"},
                "world_mode": {"enum": [e.value for e in WorldMode]},
                "canvas": {
                    "type": "object",
                    "properties": {
                        "width": {"const": 1080},
                        "height": {"const": 1920},
                        "fps": {"const": 30},
                        "color_space": {"const": "bt709"},
                    },
                },
                "lanes": {
                    "type": "object",
                    "required": ["headline_lane", "proof_stage_lane", "caption_lane"],
                },
                "stages": {"type": "array", "minItems": 3, "maxItems": 6},
            },
        },
        "director_cue_sheet.v1": {
            "$schema": draft,
            "$id": "https://dollarmechanics.studio/schemas/director_cue_sheet.v1.schema.json",
            "title": "DirectorCueSheetV1",
            "type": "object",
            "required": [
                "schema_version",
                "episode_id",
                "fps",
                "total_frames",
                "master_clock_source",
                "pacing_metrics",
                "entropy_fingerprint",
                "max_similarity_last_7",
                "cue_events",
                "loop_seam",
            ],
            "properties": {
                "schema_version": {"const": "director_cue_sheet.v1"},
                "fps": {"const": 30},
                "master_clock_source": {"const": "audio_timeline.v1"},
                "pacing_metrics": {
                    "type": "object",
                    "required": [
                        "stage_count",
                        "micro_beat_count",
                        "mean_micro_beat_s",
                        "micro_beat_cv",
                        "max_static_ms",
                    ],
                },
                "entropy_fingerprint": {"type": "array", "minItems": 6, "maxItems": 6},
                "max_similarity_last_7": {"type": "number", "maximum": 0.35},
            },
        },
    }


def export_canonical_json_schemas(output_dir: Path) -> list[Path]:
    """Write all 4 canonical JSON schemas deterministically to disk."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, schema in _canonical_schemas().items():
        path = output_dir / f"{name}.schema.json"
        path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
        written.append(path)
    return written
