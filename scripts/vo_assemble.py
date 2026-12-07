#!/usr/bin/env python3
"""Continuous VO assembly + CTC-exact zero-crossing loop splitter + anti-repeat guard."""
from __future__ import annotations

import io
import math
import re
from collections.abc import Callable
from typing import Any

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly


def _norm_word(word: str) -> str:
    return re.sub(r"[^a-z0-9']+", "", word.lower())


def tokenize_spoken_words(text: str) -> list[str]:
    cleaned = str(text or "").replace("...", " ").replace("\u2014", " ").replace("\u2013", " ")
    return [clean for tok in cleaned.split() if (clean := tok.strip(".,?!'\""))]


def to_48k_mono(wav: np.ndarray, sr: int, sr_target: int = 48000) -> np.ndarray:
    arr = np.asarray(wav, dtype=np.float32)
    if arr.ndim == 2:
        arr = np.mean(arr, axis=1)
    if sr != sr_target:
        g = math.gcd(sr, sr_target)
        arr = resample_poly(arr, sr_target // g, sr // g).astype(np.float32)
    return arr


def split_loop_utterance(
    loop_48k: np.ndarray,
    full_sentence: str,
    split_after_word: str,
    sr: int = 48000,
    split_ms_override: float | None = None,
    split_word_count: int | None = None,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Split one continuous spoken sentence at exact CTC word boundary (snapped to zero crossing)."""
    margin = min(int(sr * 0.15), max(1, len(loop_48k) // 4))
    if split_ms_override is not None and split_ms_override > 0:
        approx_idx = int(round((split_ms_override / 1000.0) * sr))
        approx_idx = max(margin, min(max(margin, len(loop_48k) - margin), approx_idx))
    else:
        words = tokenize_spoken_words(full_sentence)
        target = _norm_word(split_after_word)
        if split_word_count is not None and 1 <= split_word_count < len(words) and _norm_word(words[split_word_count - 1]) == target:
            split_pos = split_word_count
        else:
            split_pos = next((i + 1 for i, w in enumerate(words) if _norm_word(w) == target), len(words) // 2)
        frac = max(0.25, min(0.85, split_pos / float(max(1, len(words)))))
        approx_idx = max(1, min(len(loop_48k) - 1, int(round(len(loop_48k) * frac))))

    win = int(sr * 0.012)
    lo, hi = max(1, approx_idx - win), min(len(loop_48k) - 1, approx_idx + win)
    zc_idx = lo + int(np.argmin(np.abs(loop_48k[lo:hi]))) if hi > lo else max(1, min(len(loop_48k) - 1, approx_idx))

    closing_wav = loop_48k[:zc_idx].copy()
    opening_wav = loop_48k[zc_idx:].copy()
    seam_delta = float(np.max(np.abs(opening_wav[0] - closing_wav[-1])))
    seam_db = round(20.0 * math.log10(max(seam_delta, 1e-6)), 2)

    fade = min(int(sr * 0.003), len(closing_wav) // 4, len(opening_wav) // 4)
    if fade > 2:
        closing_wav[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        opening_wav[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)

    return closing_wav, opening_wav, seam_db


def _pronounce_regex(overrides: dict[str, Any] | None) -> tuple[re.Pattern[str] | None, dict[str, str]]:
    items = {str(k): str(v) for k, v in (overrides or {}).items() if str(k)}
    if not items:
        return None, {}
    pat = re.compile("|".join(rf"(?<!\w){re.escape(k)}(?!\w)" for k in sorted(items, key=len, reverse=True)))
    return pat, items


def apply_pronounce(text: str, overrides: dict[str, Any] | None) -> str:
    """Apply whole-token phonetic overrides for TTS only without mutating displayed captions."""
    out = str(text)
    pat, items = _pronounce_regex(overrides)
    return pat.sub(lambda m: items[m.group(0)], out) if pat else out


def build_word_entries(
    text: str,
    beat_id: str,
    pronounce: dict[str, Any] | None = None,
    emphasis_words: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Build caption/aligner word entries while preserving multi-word & dotted pronounce overrides."""
    emph = {e.lower() for e in (emphasis_words or [])}
    pat, items = _pronounce_regex(pronounce)
    raw = str(text or "")
    entries: list[dict[str, Any]] = []

    def _append_plain(segment: str) -> None:
        for clean in tokenize_spoken_words(segment):
            entries.append({"beat_id": beat_id, "text": clean, "emphasis": any(e in clean.lower() for e in emph)})

    pos = 0
    for m in (pat.finditer(raw) if pat else ()):
        _append_plain(raw[pos : m.start()])
        disp_words = tokenize_spoken_words(m.group(0))
        spoken_words = items[m.group(0)].split()
        k, n = len(disp_words), len(spoken_words)
        for i, clean in enumerate(disp_words):
            ent: dict[str, Any] = {"beat_id": beat_id, "text": clean, "emphasis": any(e in clean.lower() for e in emph)}
            part = " ".join(spoken_words[(i * n) // k : ((i + 1) * n) // k]) if n >= k else (" ".join(spoken_words) if i == 0 else "")
            if part != clean:
                ent["align_text"] = part
            entries.append(ent)
        pos = m.end()
    _append_plain(raw[pos:])
    return entries


def _synth_with_repeat_guard(
    synth_utterance: Callable[..., tuple[np.ndarray, int]],
    text: str,
    acting: str,
    sr_target: int,
    max_retries: int = 2,
) -> np.ndarray:
    """Retry synthesis on non-finite fp16 output or anomalous duration (catches TTS clause repeat)."""
    n_words = max(1, len(text.split()))
    max_dur_s = max(2.8, n_words * 0.68)
    best_wav: np.ndarray | None = None
    best_dur = float("inf")

    for attempt in range(max_retries + 1):
        try:
            raw, sr = synth_utterance(text, acting, attempt)
        except TypeError:
            raw, sr = synth_utterance(text, acting)
        wav = to_48k_mono(raw, sr, sr_target)
        if not np.isfinite(wav).all():
            print(f"[vo_assemble] Non-finite TTS output retry {attempt + 1}/{max_retries} for {text[:40]!r}", flush=True)
            continue
        dur_s = len(wav) / float(sr_target)
        if dur_s < best_dur:
            best_dur = dur_s
            best_wav = wav
        if dur_s <= max_dur_s:
            return wav
        print(
            f"[vo_assemble] Repeat-guard retry {attempt + 1}/{max_retries} "
            f"(dur={dur_s:.2f}s > {max_dur_s:.2f}s for {n_words}w: {text[:40]!r})",
            flush=True,
        )
    if best_wav is None:
        raise RuntimeError(f"TTS produced non-finite audio on all {max_retries + 1} attempts for {text[:40]!r}")
    return best_wav


def assemble_vo_stem(
    script: dict[str, Any],
    synth_utterance: Callable[..., tuple[np.ndarray, int]],
    sr_target: int = 48000,
    find_split_ms: Callable[[np.ndarray, int, str, str], float | None] | None = None,
) -> tuple[bytes, list[dict[str, Any]], dict[str, float] | None, float]:
    """Synthesize continuous speech + CTC-exact single-utterance loop split -> 48kHz/24-bit dry WAV."""
    loop_cfg = script.get("loop_bridge", {})
    pronounce = (script.get("voice") or {}).get("pronounce") or {}
    loop_opening = np.zeros(0, dtype=np.float32)
    loop_closing = np.zeros(0, dtype=np.float32)
    loop_seam_db = -90.0
    has_loop_role = any(
        b.get("loop_role") in ("opening_tail", "closing_lead")
        for st in script.get("stages", [])
        for b in st.get("beats", [])
    )

    if loop_cfg.get("enabled") and has_loop_role:
        full_sent = str(loop_cfg["full_sentence"])
        split_word = str(loop_cfg["split_after_word"])
        close_n = sum(
            len(tokenize_spoken_words(str(b.get("text", ""))))
            for st in script.get("stages", [])
            for b in st.get("beats", [])
            if b.get("loop_role") in ("closing_lead", "closing_bridge")
        ) or None
        loop_48k = _synth_with_repeat_guard(
            synth_utterance, apply_pronounce(full_sent, pronounce), "Smooth crisp editorial loop cadence, no pauses or repeats.", sr_target
        )
        split_ms = None
        if find_split_ms:
            try:
                split_ms = find_split_ms(loop_48k, sr_target, full_sent, split_word, close_n)
            except TypeError:
                split_ms = find_split_ms(loop_48k, sr_target, full_sent, split_word)
        loop_closing, loop_opening, loop_seam_db = split_loop_utterance(
            loop_48k, full_sent, split_word, sr=sr_target, split_ms_override=split_ms, split_word_count=close_n
        )

    chunks: list[np.ndarray] = []
    word_entries: list[dict[str, Any]] = []
    twist_window: dict[str, float] | None = None
    cursor = 0

    for stage in script["stages"]:
        for beat in stage["beats"]:
            bid = beat["beat_id"]
            text = str(beat.get("text", "")).strip()
            role = beat.get("loop_role")
            pre_sil_ms = int(beat.get("pre_silence_ms", 0))
            hold_ms = int(beat.get("hold_ms", 0))

            if pre_sil_ms > 0:
                s0 = round((cursor / float(sr_target)) * 1000.0, 2)
                sil = np.zeros(int(round(sr_target * pre_sil_ms / 1000.0)), dtype=np.float32)
                chunks.append(sil)
                cursor += len(sil)
                twist_window = {
                    "beat_id": bid,
                    "start_ms": s0,
                    "end_ms": round((cursor / float(sr_target)) * 1000.0, 2),
                }

            if role == "opening_tail" and len(loop_opening):
                wav = loop_opening
            elif role == "closing_lead" and len(loop_closing):
                wav = loop_closing
            elif role == "closing_bridge" and len(loop_closing):
                wav = np.zeros(0, dtype=np.float32)
            elif text:
                wav = _synth_with_repeat_guard(synth_utterance, apply_pronounce(text, pronounce), beat.get("acting", ""), sr_target)
            else:
                wav = np.zeros(0, dtype=np.float32)

            if len(wav):
                chunks.append(wav)
                cursor += len(wav)

            word_entries.extend(build_word_entries(text, bid, pronounce, beat.get("emphasis_words")))

            if hold_ms > 0:
                h_wav = np.zeros(int(round(sr_target * hold_ms / 1000.0)), dtype=np.float32)
                chunks.append(h_wav)
                cursor += len(h_wav)

    full_vo = np.concatenate(chunks) if chunks else np.zeros(sr_target, dtype=np.float32)
    buf = io.BytesIO()
    sf.write(buf, full_vo, sr_target, format="WAV", subtype="PCM_24")
    return buf.getvalue(), word_entries, twist_window, loop_seam_db
