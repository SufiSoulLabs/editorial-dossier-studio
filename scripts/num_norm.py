#!/usr/bin/env python3
"""Pure-stdlib English spoken-number normalizer for Gate 1 WER grading."""
from __future__ import annotations

from decimal import Decimal
import re

_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
_TEENS = {
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_SMALL = {**_UNITS, **_TEENS, **_TENS}
_SCALES = {"thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000, "trillion": 1_000_000_000_000}
_DROP_WORDS = frozenset({"dollar", "dollars", "percent"})
_BREAK = "<BRK>"

_TOK_RE = re.compile(r"\$?\d+(?:\.\d+)?[kmbt]\b|\$?\d+(?:\.\d+)?|[a-z]+|[.,!?;:()]")
_CURRENCY_CENTS_RE = re.compile(r"^\$([1-9]\d?)\.(\d{2})$")
_SCALE_SUFFIX_RE = re.compile(r"^\$?(\d+(?:\.\d+)?)([kmbt])$")
_SUFFIX_MULT = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000, "t": 1_000_000_000_000}
_NUM_LIT_RE = re.compile(r"^\$?(\d+(?:\.\d+)?)$")
_INT_LIT_RE = re.compile(r"^\$?\d+$")


def _fmt_decimal(val: Decimal) -> str:
    return str(int(val)) if val == val.to_integral_value() else format(val.normalize(), "f")


def _tokenize(text: str) -> list[str]:
    s = re.sub(r"(?<=\d),(?=\d)", "", text.lower().replace("-", " ").replace("\u2013", " ").replace("\u2014", " "))
    merged: list[str] = []
    for tok in _TOK_RE.findall(s):
        if tok in ".,!?;:()":
            merged.append(_BREAK)
        elif tok == "000" and merged and _INT_LIT_RE.fullmatch(merged[-1]):
            merged[-1] += "000"
        else:
            merged.append(tok)
    return merged


def _parse_pair_tail(tokens: list[str], idx: int) -> tuple[int, int] | None:
    if idx >= len(tokens):
        return None
    tok = tokens[idx]
    if tok in _TEENS:
        return _TEENS[tok], idx + 1
    if tok in _TENS:
        if idx + 1 < len(tokens) and _UNITS.get(tokens[idx + 1], 0) > 0:
            return _TENS[tok] + _UNITS[tokens[idx + 1]], idx + 2
        return _TENS[tok], idx + 1
    return None


def _parse_frac_digits(tokens: list[str], idx: int) -> tuple[str, int] | None:
    parts: list[str] = []
    j = idx
    while j < len(tokens):
        tok = tokens[j]
        if tok in _UNITS:
            parts.append(str(_UNITS[tok]))
            j += 1
        elif tok in _TEENS or tok.isdigit():
            parts.append(str(_TEENS[tok]) if tok in _TEENS else tok)
            j += 1
            break
        elif tok in _TENS:
            tail = _parse_pair_tail(tokens, j)
            parts.append(str(tail[0]))
            j = tail[1]
            break
        else:
            break
    return ("".join(parts), j) if parts else None


def _parse_number(tokens: list[str], start: int) -> tuple[str, int] | None:
    tok = tokens[start]
    nxt = tokens[start + 1] if start + 1 < len(tokens) else ""

    if tok != "401k" and (sm := _SCALE_SUFFIX_RE.fullmatch(tok)):
        return _fmt_decimal(Decimal(sm.group(1)) * _SUFFIX_MULT[sm.group(2)]), start + 1
    if (cm := _CURRENCY_CENTS_RE.fullmatch(tok)) and nxt not in _SCALES and nxt != "hundred":
        dollars, cents = int(cm.group(1)), int(cm.group(2))
        return (str(dollars) if cents == 0 else str(dollars * 100 + cents)), start + 1
    if nm := _NUM_LIT_RE.fullmatch(tok):
        raw = nm.group(1)
        if "." in raw:
            val, j = Decimal(raw), start + 1
            if j < len(tokens) and tokens[j] in _SCALES:
                val, j = val * _SCALES[tokens[j]], j + 1
            return _fmt_decimal(val), j
        current, from_digit, is_zero, i = int(raw), True, int(raw) == 0, start + 1
    elif tok == "a" and (nxt == "hundred" or nxt in _SCALES):
        current, from_digit, is_zero, i = 1, False, False, start + 1
    elif tok in _SMALL:
        current, from_digit, is_zero, i = _SMALL[tok], False, tok == "zero", start + 1
    elif tok == "point" and (frac := _parse_frac_digits(tokens, start + 1)) is not None:
        val, j = Decimal(f"0.{frac[0]}"), frac[1]
        if j < len(tokens) and tokens[j] in _SCALES:
            val, j = val * _SCALES[tokens[j]], j + 1
        return _fmt_decimal(val), j
    else:
        return None

    total, paired, last_scale, last_scale_idx = 0, False, 10**18, start
    while i < len(tokens):
        t = tokens[i]
        if t == "point" and not paired and (frac := _parse_frac_digits(tokens, i + 1)) is not None:
            dec_val, i = Decimal(f"{total + current}.{frac[0]}"), frac[1]
            if i < len(tokens) and tokens[i] in _SCALES:
                dec_val, i = dec_val * _SCALES[tokens[i]], i + 1
            return _fmt_decimal(dec_val), i
        if is_zero:
            break
        if t == "and" and ((total > 0 and current == 0) or (current >= 100 and current % 100 == 0)):
            if i + 1 < len(tokens) and tokens[i + 1] in _SMALL:
                i += 1
                continue
            break
        if t == "hundred" and 1 <= current <= 99 and not paired:
            current, i = current * 100, i + 1
        elif t in _SCALES:
            scale = _SCALES[t]
            if scale >= last_scale:
                i, current = last_scale_idx, 0
                break
            if current == 0:
                break
            total += current * scale
            current, last_scale, last_scale_idx, paired, i = 0, scale, i + 1, False, i + 1
        elif not from_digit and total == 0 and 1 <= current <= 9 and not paired and t.isdigit():
            if 10_000 <= int(t) < 100_000:
                total, current, i = current * 100_000 + int(t), 0, i + 1
            break
        elif t in _SMALL and (not from_digit or total > 0):
            val = _SMALL[t]
            if (current == 0 and val > 0) or (current > 0 and current % 100 == 0 and val > 0):
                current, i = current + val, i + 1
            elif 20 <= (current % 100) <= 90 and current % 10 == 0 and 1 <= val <= 9:
                current, i = current + val, i + 1
            elif not from_digit and total == 0 and 1 <= current <= 99 and not paired and (tail := _parse_pair_tail(tokens, i)):
                current, i, paired = current * 100 + tail[0], tail[1], True
            else:
                break
        else:
            break
    return str(total + current), i


def normalize_tokens(text: str) -> list[str]:
    """Canonicalize English text + spoken/numeric figures into WER tokens."""
    tokens, out, i = _tokenize(text), [], 0
    while i < len(tokens):
        if tokens[i] == _BREAK or tokens[i] in _DROP_WORDS:
            i += 1
        elif (parsed := _parse_number(tokens, i)) is not None:
            out.append(parsed[0])
            i = parsed[1]
        else:
            out.append(tokens[i])
            i += 1
    return out
