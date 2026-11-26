"""Step 2 — Digit-Normalized Gate 2 WER, 0.0% Numeric WER, and Story Payload Loader.

Standalone: reads ONLY episodes/<id>/1_story.json (zero imports from studio.episodes/kernel).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from studio.contracts import StoryScriptV1

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")

_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_SCALES = {"hundred": 100, "thousand": 1000, "million": 1_000_000}


def normalize_for_wer(text: str) -> list[str]:
    """Normalize currency/percent/punctuation and collapse spoken numbers into canonical digits."""
    s = text.lower().replace(",", "").replace("$", " ").replace("%", " percent ")
    s = s.replace("—", " ").replace("-", " ").replace("'", "")
    raw = _TOKEN_RE.findall(s)
    # Collapse simple word-numbers (e.g. "five" -> "5", "thirty" -> "30", "six point four" -> "6.4")
    out: list[str] = []
    i = 0
    while i < len(raw):
        if raw[i] in _UNITS or raw[i] in _TENS:
            total, current = 0, 0
            j = i
            while j < len(raw) and (raw[j] in _UNITS or raw[j] in _TENS or raw[j] in _SCALES):
                tok = raw[j]
                if tok in _UNITS:
                    current += _UNITS[tok]
                elif tok in _TENS:
                    current += _TENS[tok]
                elif tok == "hundred":
                    current = max(1, current) * 100
                else:
                    total += max(1, current) * _SCALES[tok]
                    current = 0
                j += 1
            num_val = total + current
            # Handle "point X" decimals (e.g. "nineteen point three" -> "19.3")
            if j + 1 < len(raw) and raw[j] == "point" and raw[j + 1] in _UNITS:
                out.append(f"{num_val}.{_UNITS[raw[j + 1]]}")
                i = j + 2
            else:
                out.append(str(num_val))
                i = j
        else:
            out.append(raw[i])
            i += 1
    return out


def _levenshtein(ref: list[str], hyp: list[str]) -> int:
    if not ref:
        return len(hyp)
    if not hyp:
        return len(ref)
    prev = list(range(len(hyp) + 1))
    for i, r_tok in enumerate(ref, start=1):
        curr = [i] + [0] * len(hyp)
        for j, h_tok in enumerate(hyp, start=1):
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + (0 if r_tok == h_tok else 1))
        prev = curr
    return prev[-1]


def compute_word_error_rate(reference_text: str, hypothesis_text: str) -> float:
    """Digit-normalized Levenshtein WER comparing spoken_text vs Whisper ASR transcript."""
    ref, hyp = normalize_for_wer(reference_text), normalize_for_wer(hypothesis_text)
    return 0.0 if not ref else round(_levenshtein(ref, hyp) / len(ref), 4)


def compute_numeric_wer(reference_text: str, hypothesis_text: str) -> float:
    """Strict Gate 2 numeric WER over canonical digit tokens (target: 0.0%)."""
    ref_nums = [t for t in normalize_for_wer(reference_text) if any(ch.isdigit() for ch in t)]
    hyp_nums = [t for t in normalize_for_wer(hypothesis_text) if any(ch.isdigit() for ch in t)]
    return 0.0 if not ref_nums else round(_levenshtein(ref_nums, hyp_nums) / len(ref_nums), 4)


def load_audio_beats_from_story_file(
    story_json_path: Path,
    cfg_weight_boost: float = 0.14,
) -> tuple[str, list[dict[str, Any]]]:
    """Read Step 1 file (1_story.json) and emit calmer-paced Chatterbox beat payloads."""
    story = StoryScriptV1.from_json(story_json_path.read_text(encoding="utf-8"))
    payload: list[dict[str, Any]] = []
    for idx, beat in enumerate(story.beats):
        act = beat.acting or {}
        base_cfg = float(act.get("chatterbox_cfg_weight", 0.42))
        base_exag = float(act.get("chatterbox_exaggeration", 0.48))
        base_pause = int(act.get("pause_after_ms", 160))
        # Calmer broadcast cadence per Founder ear-test: higher cfg_weight + natural breath
        calmer_cfg = round(min(0.64, max(0.50, base_cfg + cfg_weight_boost)), 2)
        calmer_exag = round(max(0.36, base_exag - 0.04), 2)
        is_last = idx == len(story.beats) - 1
        pause_ms = 0 if is_last else (base_pause if beat.pre_twist_silence_ms > 0 else base_pause + 60)
        payload.append({
            "beat_id": beat.beat_id,
            "act": beat.act,
            "tts_text": beat.tts_normalized_text,
            "spoken_text": beat.spoken_text,
            "chatterbox_exaggeration": calmer_exag,
            "chatterbox_cfg_weight": calmer_cfg,
            "pause_after_ms": pause_ms,
            "pre_twist_silence_ms": beat.pre_twist_silence_ms,
        })
    return story.episode_id, payload
