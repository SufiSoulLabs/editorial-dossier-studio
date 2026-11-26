"""Canonical Audio Subsystem Contract — audio_timeline.v1 (Master Clock)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .common import ContractModel, ContractValidationError, VoiceEngine


@dataclass(frozen=True)
class BroadcastMetrics(ContractModel):
    lufs_integrated: float
    true_peak_dbtp: float
    lra_lu: float
    wer_global: float
    wer_numeric: float
    min_align_conf: float

    def __post_init__(self) -> None:
        if not (0.0 <= self.wer_global <= 1.0):
            raise ContractValidationError(f"wer_global out of [0, 1]: {self.wer_global}")
        if not (0.0 <= self.wer_numeric <= 1.0):
            raise ContractValidationError(f"wer_numeric out of [0, 1]: {self.wer_numeric}")
        if not (0.0 <= self.min_align_conf <= 1.0):
            raise ContractValidationError(
                f"min_align_conf out of [0, 1]: {self.min_align_conf}"
            )

    def passes_gate_2(self) -> tuple[bool, list[str]]:
        failures: list[str] = []
        if not (-14.5 <= self.lufs_integrated <= -13.5):
            failures.append(f"LUFS {self.lufs_integrated} outside [-14.5, -13.5]")
        if self.true_peak_dbtp > -1.0:
            failures.append(f"True peak {self.true_peak_dbtp} dBTP > -1.0 dBTP")
        if not (4.0 <= self.lra_lu <= 7.5):
            failures.append(f"LRA {self.lra_lu} LU outside [4.0, 7.5]")
        if self.wer_global > 0.015:
            failures.append(f"Global WER {self.wer_global:.4f} > 0.015")
        if self.wer_numeric > 0.0:
            failures.append(f"Numeric WER {self.wer_numeric:.4f} must be 0.0")
        if self.min_align_conf < 0.88:
            failures.append(f"Align confidence {self.min_align_conf:.2f} < 0.88 (escalate MFA)")
        return (len(failures) == 0, failures)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BroadcastMetrics:
        return cls(
            lufs_integrated=float(data["lufs_integrated"]),
            true_peak_dbtp=float(data["true_peak_dbtp"]),
            lra_lu=float(data["lra_lu"]),
            wer_global=float(data["wer_global"]),
            wer_numeric=float(data["wer_numeric"]),
            min_align_conf=float(data["min_align_conf"]),
        )


@dataclass(frozen=True)
class WordToken(ContractModel):
    id: str
    beat_id: str
    display: str
    spoken: str
    start_ms: int
    end_ms: int
    onset_peak_ms: int
    emphasis: bool = False
    is_numeric: bool = False

    def __post_init__(self) -> None:
        if self.start_ms < 0 or self.end_ms <= self.start_ms:
            raise ContractValidationError(
                f"Invalid word timing [{self.start_ms}, {self.end_ms}] for '{self.id}'"
            )
        if not (self.start_ms <= self.onset_peak_ms <= self.end_ms):
            raise ContractValidationError(
                f"onset_peak_ms {self.onset_peak_ms} outside [{self.start_ms}, {self.end_ms}]"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WordToken:
        return cls(
            id=str(data["id"]),
            beat_id=str(data["beat_id"]),
            display=str(data["display"]),
            spoken=str(data["spoken"]),
            start_ms=int(data["start_ms"]),
            end_ms=int(data["end_ms"]),
            onset_peak_ms=int(data["onset_peak_ms"]),
            emphasis=bool(data.get("emphasis", False)),
            is_numeric=bool(data.get("is_numeric", False)),
        )


@dataclass(frozen=True)
class SilencePocket(ContractModel):
    start_ms: int
    end_ms: int
    reason: str

    def __post_init__(self) -> None:
        dur = self.end_ms - self.start_ms
        if self.start_ms < 0 or dur < 120 or dur > 450:
            raise ContractValidationError(
                f"SilencePocket duration {dur}ms outside editorial bounds [120, 450]"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SilencePocket:
        return cls(
            start_ms=int(data["start_ms"]),
            end_ms=int(data["end_ms"]),
            reason=str(data["reason"]),
        )


@dataclass(frozen=True)
class FoleyEvent(ContractModel):
    event_id: str
    anchor_word_id: str
    sample_id: str
    trigger_ms: int
    pan: float
    gain_db: float
    pitch_semi: float

    def __post_init__(self) -> None:
        if self.trigger_ms < 0:
            raise ContractValidationError(f"trigger_ms cannot be negative: {self.trigger_ms}")
        if not (-1.0 <= self.pan <= 1.0):
            raise ContractValidationError(f"pan must be in [-1.0, 1.0]: {self.pan}")
        if not (-2.0 <= self.pitch_semi <= 2.0):
            raise ContractValidationError(
                f"pitch_semi procedural variation must stay in [-2.0, 2.0]: {self.pitch_semi}"
            )
        if not self.sample_id.startswith("cc0_"):
            raise ContractValidationError(
                f"Foley sample '{self.sample_id}' violates Rule 6 CC0 naming invariant ('cc0_*')"
            )

    def trigger_sample_48khz(self) -> int:
        """Sample-exact trigger position in 48,000 Hz audio master domain."""
        return round(self.trigger_ms * 48)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FoleyEvent:
        return cls(
            event_id=str(data["event_id"]),
            anchor_word_id=str(data["anchor_word_id"]),
            sample_id=str(data["sample_id"]),
            trigger_ms=int(data["trigger_ms"]),
            pan=float(data["pan"]),
            gain_db=float(data["gain_db"]),
            pitch_semi=float(data["pitch_semi"]),
        )


@dataclass(frozen=True)
class MusicActEnvelope(ContractModel):
    act: int
    start_ms: int
    end_ms: int
    stem_id: str
    base_db: float
    duck_db: float

    def __post_init__(self) -> None:
        if self.act not in (1, 2, 3):
            raise ContractValidationError(f"Music act must be 1, 2, or 3; got {self.act}")
        if self.start_ms < 0 or self.end_ms <= self.start_ms:
            raise ContractValidationError(
                f"Invalid music act window [{self.start_ms}, {self.end_ms}]"
            )
        if not self.stem_id.startswith("acestep_"):
            raise ContractValidationError(
                f"Stem '{self.stem_id}' violates Rule 6 commercial-clean prefix ('acestep_*')"
            )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MusicActEnvelope:
        return cls(
            act=int(data["act"]),
            start_ms=int(data["start_ms"]),
            end_ms=int(data["end_ms"]),
            stem_id=str(data["stem_id"]),
            base_db=float(data["base_db"]),
            duck_db=float(data["duck_db"]),
        )


@dataclass(frozen=True)
class AudioTimelineV1(ContractModel):
    schema_version: str
    episode_id: str
    voice_engine: VoiceEngine
    voice_speaker_id: str
    sample_rate_hz: int
    duration_ms: int
    aligner_used: str
    master_wav_uri: str
    broadcast_metrics: BroadcastMetrics
    words: tuple[WordToken, ...]
    silence_pockets: tuple[SilencePocket, ...]
    foley_events: tuple[FoleyEvent, ...]
    music_envelope: tuple[MusicActEnvelope, ...]

    def __post_init__(self) -> None:
        if self.schema_version != "audio_timeline.v1":
            raise ContractValidationError(
                f"Expected schema_version 'audio_timeline.v1', got '{self.schema_version}'"
            )
        if not self.voice_speaker_id.strip():
            raise ContractValidationError(
                "voice_speaker_id must lock a single narrator identity for the entire episode"
            )
        if self.sample_rate_hz != 48000:
            raise ContractValidationError(
                f"Broadcast sample_rate_hz must be locked to 48000; got {self.sample_rate_hz}"
            )
        if self.duration_ms <= 0:
            raise ContractValidationError(f"duration_ms must be positive; got {self.duration_ms}")
        if not self.words:
            raise ContractValidationError("AudioTimelineV1 must contain aligned words")

        word_ids: set[str] = set()
        prev_start = -1
        for w in self.words:
            if w.id in word_ids:
                raise ContractValidationError(f"Duplicate word id '{w.id}'")
            word_ids.add(w.id)
            if w.start_ms < prev_start:
                raise ContractValidationError(
                    f"Word '{w.id}' start_ms ({w.start_ms}) is non-monotonic (< {prev_start})"
                )
            if w.end_ms > self.duration_ms:
                raise ContractValidationError(
                    f"Word '{w.id}' end_ms ({w.end_ms}) exceeds duration_ms ({self.duration_ms})"
                )
            prev_start = w.start_ms

        for f in self.foley_events:
            if f.anchor_word_id not in word_ids:
                raise ContractValidationError(
                    f"Foley event '{f.event_id}' references unknown word '{f.anchor_word_id}'"
                )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AudioTimelineV1:
        return cls(
            schema_version=str(data["schema_version"]),
            episode_id=str(data["episode_id"]),
            voice_engine=VoiceEngine(data["voice_engine"]),
            voice_speaker_id=str(data["voice_speaker_id"]),
            sample_rate_hz=int(data["sample_rate_hz"]),
            duration_ms=int(data["duration_ms"]),
            aligner_used=str(data["aligner_used"]),
            master_wav_uri=str(data["master_wav_uri"]),
            broadcast_metrics=BroadcastMetrics.from_dict(data["broadcast_metrics"]),
            words=tuple(WordToken.from_dict(w) for w in data["words"]),
            silence_pockets=tuple(
                SilencePocket.from_dict(s) for s in data.get("silence_pockets", [])
            ),
            foley_events=tuple(FoleyEvent.from_dict(f) for f in data.get("foley_events", [])),
            music_envelope=tuple(
                MusicActEnvelope.from_dict(m) for m in data.get("music_envelope", [])
            ),
        )
