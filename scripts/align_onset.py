#!/usr/bin/env python3
"""2-Stage Hybrid Sub-Frame Word & Onset Aligner (<2ms lock).

Stage A: torchaudio.functional.forced_align + facebook/wav2vec2-base-960h (MIT, 20ms stride).
Stage B: Pure-Python scipy 1ms RMS + spectral-flux onset snapper (<2ms physical lock).
Zero CC-BY-NC MMS_FA weights; zero 80ms quantized grid.
"""
from __future__ import annotations

from functools import lru_cache
import math
from typing import Any

import numpy as np
from scipy.signal import butter, filtfilt, stft

WAV2VEC2_MODEL_ID = "facebook/wav2vec2-base-960h"
_DIGIT_WORDS = ("ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE")


def _ctc_word_letters(raw: str) -> str:
    """Convert any word (including digit/mixed tokens like '$400,000', '30-year', '7%') into CTC A-Z' letters."""
    s = str(raw or "").upper()
    parts: list[str] = []
    for ch in s:
        if "A" <= ch <= "Z" or ch == "'":
            parts.append(ch)
        elif ch.isdigit():
            parts.append(_DIGIT_WORDS[int(ch)])
    if not any("A" <= ch <= "Z" for ch in s):
        if "%" in s:
            parts.append("PERCENT")
        if "$" in s:
            parts.append("DOLLARS")
    return "".join(parts) or "A"


@lru_cache(maxsize=2)
def _load_wav2vec2(device: str, cache_dir: str | None) -> tuple[Any, Any]:
    from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor

    processor = Wav2Vec2Processor.from_pretrained(WAV2VEC2_MODEL_ID, cache_dir=cache_dir)
    model = Wav2Vec2ForCTC.from_pretrained(WAV2VEC2_MODEL_ID, cache_dir=cache_dir).to(device)
    model.eval()
    return processor, model


def _highpass_speech(mono: np.ndarray, sr: int) -> np.ndarray:
    nyq = 0.5 * sr
    b, a = butter(3, min(120.0 / nyq, 0.45), btype="high")
    return filtfilt(b, a, mono.astype(np.float64)).astype(np.float32)


def compute_onset_envelope_1ms(mono: np.ndarray, sr: int) -> tuple[np.ndarray, float]:
    """Compute a 1.0 ms resolution combined RMS + positive spectral-flux onset curve."""
    if mono.ndim == 2:
        mono = np.mean(mono, axis=1)
    hp = _highpass_speech(mono, sr)
    hop = max(1, int(round(sr * 0.001)))  # 1.0 ms hop (48 samples @ 48 kHz)
    nperseg = max(hop * 4, int(round(sr * 0.012)))  # 12 ms analysis window

    _, _, zxx = stft(hp, fs=sr, nperseg=nperseg, noverlap=nperseg - hop, boundary="zeros")
    mag = np.abs(zxx)
    diff = np.maximum(0.0, np.diff(mag, axis=1, prepend=mag[:, :1]))
    flux = np.sum(diff, axis=0)

    # Vectorized frame-aligned RMS at the same 1 ms hop
    n_frames = flux.shape[0]
    sq_mean = np.convolve(hp.astype(np.float64) ** 2, np.ones(nperseg, dtype=np.float64) / nperseg, mode="same")
    rms_all = np.sqrt(np.maximum(sq_mean[::hop], 0.0) + 1e-12)
    rms = np.zeros(n_frames, dtype=np.float64)
    take = min(n_frames, len(rms_all))
    rms[:take] = rms_all[:take]

    rms_diff = np.maximum(0.0, np.diff(rms, prepend=rms[0]))
    f_norm = flux / (np.max(flux) + 1e-9)
    r_norm = rms_diff / (np.max(rms_diff) + 1e-9)
    env = 0.65 * f_norm + 0.35 * r_norm
    ms_per_step = (hop / float(sr)) * 1000.0
    return env.astype(np.float32), ms_per_step


def snap_onset_ms(
    coarse_start_ms: float,
    coarse_end_ms: float,
    env: np.ndarray,
    ms_per_step: float,
    search_before_ms: float = 24.0,
    search_after_ms: float = 36.0,
    min_ms: float = 0.0,
) -> float:
    """Snap a Stage-A 20ms CTC boundary to the nearest 1ms acoustic onset peak."""
    n = len(env)
    floor_ms = max(0.0, float(min_ms))
    if n == 0:
        return round(max(floor_ms, coarse_start_ms), 2)
    win_start = max(int(math.ceil(floor_ms / ms_per_step)), int(round((coarse_start_ms - search_before_ms) / ms_per_step)))
    max_end = max(floor_ms, min(coarse_end_ms, coarse_start_ms + search_after_ms))
    win_end = min(n, max(win_start + 1, int(round(max_end / ms_per_step)) + 1))
    window = env[win_start:win_end]
    if window.size == 0 or float(np.max(window)) < 1e-4:
        return round(max(floor_ms, coarse_start_ms), 2)

    # Pick the earliest strong onset peak (>= 45% of local window max) so consonant
    # attacks snap to leading edge rather than mid-vowel energy.
    peak_val = float(np.max(window))
    threshold = 0.45 * peak_val
    candidates = np.where(window >= threshold)[0]
    first_idx = int(candidates[0])
    # Walk forward up to 6 ms to land on the crisp local maximum of that attack
    climb_end = min(window.size, first_idx + max(1, int(round(6.0 / ms_per_step))))
    local_peak = first_idx + int(np.argmax(window[first_idx:climb_end]))
    snapped_ms = max(floor_ms, (win_start + local_peak) * ms_per_step)
    return round(float(snapped_ms), 2)


def refine_words_with_1ms_onsets(
    mono: np.ndarray,
    sr: int,
    coarse_words: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Run Stage-B 1ms onset snapping on any list of coarse word dicts."""
    env, ms_per_step = compute_onset_envelope_1ms(mono, sr)
    refined: list[dict[str, Any]] = []
    prev_onset = 0.0
    for w in coarse_words:
        st = float(w["start_ms"])
        en = float(w["end_ms"])
        onset = snap_onset_ms(st, en, env, ms_per_step, min_ms=prev_onset)
        prev_onset = onset
        item = dict(w)
        item["onset_ms"] = onset
        item["onset_delta_ms"] = round(onset - st, 2)
        refined.append(item)
    return refined


def align_wav2vec2_and_snap(
    mono: np.ndarray,
    sr: int,
    word_entries: list[dict[str, Any]],
    *,
    device: str = "cpu",
    cache_dir: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Full 2-stage hybrid aligner: MIT wav2vec2-base-960h CTC + 1ms scipy onset snapper.

    Requires torch, torchaudio, and transformers (installed inside Modal audio container).
    """
    import torch
    import torchaudio

    if mono.ndim == 2:
        mono = np.mean(mono, axis=1)
    dur_ms = (len(mono) / float(sr)) * 1000.0

    wav_t = torch.from_numpy(mono.astype(np.float32)).unsqueeze(0)
    if sr != 16000:
        wav_t = torchaudio.functional.resample(wav_t, sr, 16000)

    processor, model = _load_wav2vec2(device, cache_dir)
    vocab = processor.tokenizer.get_vocab()
    blank_id = int(processor.tokenizer.pad_token_id)
    delim_id = int(vocab.get("|", blank_id))

    with torch.inference_mode():
        logits = model(wav_t.to(device)).logits
        emissions = torch.log_softmax(logits, dim=-1).cpu()

    # Build character target sequence separated by '|' word delimiter
    target_ids: list[int] = []
    word_char_slices: list[tuple[int, int]] = []
    for entry in word_entries:
        if entry.get("align_text") == "":
            word_char_slices.append((len(target_ids), len(target_ids)))
            continue
        spoken_parts = str(entry.get("align_text") or entry["text"]).split() or [str(entry["text"])]
        s0 = len(target_ids)
        for p_idx, part in enumerate(spoken_parts):
            if p_idx > 0:
                target_ids.append(delim_id)
            for ch in _ctc_word_letters(part):
                if ch in vocab:
                    target_ids.append(int(vocab[ch]))
        s1 = len(target_ids)
        if s1 == s0:
            target_ids.append(int(vocab["A"]))
            s1 = len(target_ids)
        word_char_slices.append((s0, s1))
        target_ids.append(delim_id)
    if target_ids and target_ids[-1] == delim_id:
        target_ids.pop()

    targets = torch.tensor([target_ids], dtype=torch.int32)
    aligned_tokens, scores = torchaudio.functional.forced_align(emissions, targets, blank=blank_id)
    spans = torchaudio.functional.merge_tokens(aligned_tokens[0], scores[0].exp(), blank=blank_id)
    ms_per_frame = dur_ms / float(emissions.size(1))

    coarse_words: list[dict[str, Any]] = []
    span_idx = 0
    for idx, (entry, (s0, s1)) in enumerate(zip(word_entries, word_char_slices), start=1):
        char_count = s1 - s0
        if char_count == 0 and coarse_words:
            prev = coarse_words[-1]
            st_ms, en_ms, conf = float(prev["start_ms"]), float(prev["end_ms"]), float(prev["confidence"])
        else:
            word_spans = [sp for sp in spans[span_idx : span_idx + char_count] if sp.token != delim_id]
            if char_count > 0:
                span_idx += char_count + 1  # skip trailing delimiter span
            if word_spans:
                st_ms = round(word_spans[0].start * ms_per_frame, 2)
                en_ms = round(max(st_ms + 30.0, word_spans[-1].end * ms_per_frame), 2)
                conf = round(float(np.mean([sp.score for sp in word_spans])), 4)
            else:
                st_ms = round((idx - 1) * (dur_ms / max(1, len(word_entries))), 2)
                en_ms = round(min(dur_ms, st_ms + 120.0), 2)
                conf = 0.5
        coarse_words.append(
            {
                "id": f"w_{idx:03d}",
                "beat_id": entry["beat_id"],
                "display": entry["text"],
                "start_ms": st_ms,
                "end_ms": min(round(dur_ms, 2), en_ms),
                "confidence": conf,
                "emphasis": bool(entry.get("emphasis", False)),
            }
        )

    refined = refine_words_with_1ms_onsets(mono, sr, coarse_words)
    meta = {
        "aligner_stage_a": WAV2VEC2_MODEL_ID,
        "aligner_stage_a_license": "MIT (LibriSpeech 960h CC-BY-4.0)",
        "aligner_stage_b": "scipy_1ms_rms_spectral_flux_snapper",
        "native_stride_ms": round(ms_per_frame, 2),
        "onset_resolution_ms": 1.0,
        "mean_confidence": round(float(np.mean([w["confidence"] for w in refined])), 4),
    }
    return refined, meta
