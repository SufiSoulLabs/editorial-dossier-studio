#!/usr/bin/env python3
"""Offline parity, generality, false-positive & WER tests for scripts/num_norm.py."""
from __future__ import annotations

import pytest

from scripts.num_norm import normalize_tokens
from scripts.qa_engine import _norm_tokens, _word_error_rate

LEGACY_EP001_TO_EP005_CASES = [
    ("zero dollars", "$0"),
    ("fourteen dollars", "$14"),
    ("nineteen fifty", "1950"),
    ("twenty nineteen", "2019"),
    ("fourteen twenty", "$14.20"),
    ("one point zero seven", "1.07"),
    ("one hundred thousand", "100,000"),
    ("three hundred thousand", "300,000"),
    ("seven hundred sixty nine thousand", "769,000"),
    ("seven sixty nine thousand", "769,000"),
    ("two hundred eighty two thousand", "282,000"),
    ("two eighty two thousand", "282,000"),
    ("two 82,000", "282,000"),
    ("two 82 000", "282,000"),
    ("one million", "1,000,000"),
    ("1 million", "1,000,000"),
    ("forty-five thousand", "45,000"),
    ("fifty-nine thousand", "59,000"),
    ("twenty-two thousand", "22,000"),
    ("fourteen thousand", "14,000"),
    ("eight thousand", "8,000"),
    ("six thousand", "6,000"),
    ("seven hundred", "700"),
    ("eighty-four", "84"),
    ("forty-eight", "48"),
    ("twenty-eight", "28"),
    ("thirty-five", "35"),
    ("forty", "40"),
    ("nineteen", "19"),
    ("eight", "8"),
    ("seven", "7"),
    ("six", "6"),
    ("four", "4"),
    ("one", "1"),
    ("14 percent", "14%"),
]

UNSEEN_EP006_PLUS_CASES = [
    ("three point five billion dollars", "$3.5 billion"),
    ("three point five billion dollars", "3,500,000,000"),
    ("$3.5 billion", "3,500,000,000"),
    ("twenty-one billion dollars", "$21 billion"),
    ("sixty-three thousand four hundred", "63,400"),
    ("one thousand two hundred and fifty dollars", "$1,250"),
    ("twelve hundred fifty dollars", "$1,250"),
    ("fifteen hundred", "1500"),
    ("twenty twenty six", "2026"),
    ("nineteen ninety nine", "$19.99"),
    ("zero point eight five percent", "0.85%"),
    ("two point four million", "2.4 million"),
    ("one point five million", "1.5 million"),
    ("one point five million", "1500000"),
    ("thirty-eight percent", "38%"),
    ("four hundred twelve thousand five hundred dollars", "$412,500"),
    ("forty-five thousand", "45k"),
    ("forty-five thousand", "45K"),
    ("one hundred and twenty", "120"),
    ("a hundred", "100"),
    ("a thousand", "1,000"),
    ("a million", "1,000,000"),
    ("a billion", "1,000,000,000"),
]


@pytest.mark.parametrize(("spoken", "numeric"), LEGACY_EP001_TO_EP005_CASES)
def test_legacy_ep001_to_ep005_spoken_numeric_parity(spoken: str, numeric: str) -> None:
    assert normalize_tokens(spoken) == normalize_tokens(numeric)


@pytest.mark.parametrize(("spoken", "numeric"), UNSEEN_EP006_PLUS_CASES)
def test_unseen_ep006_plus_general_number_parity(spoken: str, numeric: str) -> None:
    assert normalize_tokens(spoken) == normalize_tokens(numeric)


def test_false_positive_guard_preserves_prose_and_indefinite_a() -> None:
    prose = "A quiet New Yorker film about someone before stone weight often costs money"
    assert normalize_tokens(prose) == [
        "a", "quiet", "new", "yorker", "film", "about",
        "someone", "before", "stone", "weight", "often", "costs", "money",
    ]
    assert normalize_tokens("From day one. 20 years pass between one and two.") == [
        "from", "day", "1", "20", "years", "pass", "between", "1", "and", "2",
    ]
    assert normalize_tokens("At one point in time, a 401k grew 45 km away.") == [
        "at", "1", "point", "in", "time", "a", "401k", "grew", "45", "km", "away",
    ]


def test_gate1_qa_engine_wer_zero_on_realistic_unseen_transcripts() -> None:
    assert _norm_tokens is normalize_tokens
    pairs = [
        (
            "In 2026, retail chains booked $3.5 billion in unredeemed gift cards—nearly 38% of breakage.",
            "In twenty twenty six, retail chains booked three point five billion dollars in unredeemed gift cards, nearly thirty-eight percent of breakage.",
        ),
        (
            "A $19.99 subscription hides a $1,250 annual bill, while a 0.85% fee erodes $412,500 across 2.4 million accounts.",
            "A nineteen ninety nine subscription hides a twelve hundred fifty dollar annual bill, while a zero point eight five percent fee erodes four hundred twelve thousand five hundred dollars across two point four million accounts.",
        ),
        (
            "Airlines hold $21 billion in unused miles; redeeming 45k points rarely yields $14.20 per 1,000 miles.",
            "Airlines hold twenty-one billion dollars in unused miles; redeeming forty-five thousand points rarely yields fourteen twenty per a thousand miles.",
        ),
    ]
    for ref_text, hyp_text in pairs:
        wer = _word_error_rate(_norm_tokens(ref_text), _norm_tokens(hyp_text))
        assert wer == 0.0, f"Unexpected WER={wer}: ref={_norm_tokens(ref_text)} vs hyp={_norm_tokens(hyp_text)}"
