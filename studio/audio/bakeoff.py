"""Step 2 — Standalone Day-1 Blind US-Narrator Voice Bakeoff Harness.

Communicates ONLY via episodes/<id>/1_story.json (zero imports from studio.episodes or studio.kernel).
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from studio.contracts import StoryScriptV1, VoiceEngine

_WORD_RE = re.compile(r"[a-z0-9]+")

_NUMERIC_WORDS: frozenset[str] = frozenset({
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty",
    "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million",
    "billion", "percent", "point", "dollar", "dollars",
})


@dataclass(frozen=True)
class BakeoffContender:
    contender_id: str
    voice_engine: VoiceEngine
    speaker_id: str
    gpu_type: str
    notes: str


BLIND_CONTENDERS: tuple[BakeoffContender, ...] = (
    BakeoffContender(
        "qwen3_ryan", VoiceEngine.QWEN3_TTS_1_7B_CUSTOMVOICE, "Ryan", "L4",
        "Qwen3-TTS-12Hz-1.7B-CustomVoice (Apache 2.0, bfloat16, sdpa) — speaker=Ryan + instruct",
    ),
    BakeoffContender(
        "qwen3_aiden", VoiceEngine.QWEN3_TTS_1_7B_CUSTOMVOICE, "Aiden", "L4",
        "Qwen3-TTS-12Hz-1.7B-CustomVoice (Apache 2.0, bfloat16, sdpa) — speaker=Aiden + instruct",
    ),
    BakeoffContender(
        "chatterbox_us_ref", VoiceEngine.CHATTERBOX_LOCKED_REF, "dm_v2_narrator_ref", "T4",
        "Chatterbox TTS (MIT) — locked persistent dry reference WAV + exaggeration/cfg_weight",
    ),
)


def _tokenize(text: str) -> list[str]:
    return _WORD_RE.findall(text.lower())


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
    ref, hyp = _tokenize(reference_text), _tokenize(hypothesis_text)
    return 0.0 if not ref else round(_levenshtein(ref, hyp) / len(ref), 4)


def compute_numeric_wer(reference_text: str, hypothesis_text: str) -> float:
    """Strict Gate 2 numeric/currency WER (must be 0.0% for release)."""
    ref_nums = [t for t in _tokenize(reference_text) if t.isdigit() or t in _NUMERIC_WORDS]
    hyp_nums = [t for t in _tokenize(hypothesis_text) if t.isdigit() or t in _NUMERIC_WORDS]
    return 0.0 if not ref_nums else round(_levenshtein(ref_nums, hyp_nums) / len(ref_nums), 4)


def load_bakeoff_beats_from_story_file(story_json_path: Path) -> tuple[str, list[dict[str, Any]]]:
    """Read Step 1 file (1_story.json) directly and emit standalone GPU beat payloads."""
    story = StoryScriptV1.from_json(story_json_path.read_text(encoding="utf-8"))
    payload: list[dict[str, Any]] = []
    for beat in story.beats:
        act = beat.acting or {}
        payload.append({
            "beat_id": beat.beat_id,
            "act": beat.act,
            "tts_text": beat.tts_normalized_text,
            "spoken_text": beat.spoken_text,
            "qwen_instruct": str(act.get("qwen_instruct", "Measured American financial documentary narrator.")),
            "chatterbox_exaggeration": float(act.get("chatterbox_exaggeration", 0.48)),
            "chatterbox_cfg_weight": float(act.get("chatterbox_cfg_weight", 0.40)),
            "pause_after_ms": int(act.get("pause_after_ms", 140)),
            "pre_twist_silence_ms": beat.pre_twist_silence_ms,
        })
    return story.episode_id, payload


def create_blind_mapping(
    contenders: tuple[BakeoffContender, ...] = BLIND_CONTENDERS,
    seed: int = 20261127,
) -> dict[str, dict[str, str]]:
    items = list(contenders)
    random.Random(seed).shuffle(items)
    return {
        f"take_{idx}": {
            "contender_id": c.contender_id,
            "voice_engine": c.voice_engine.value,
            "speaker_id": c.speaker_id,
            "gpu_type": c.gpu_type,
            "notes": c.notes,
        }
        for idx, c in enumerate(items, start=1)
    }


def render_blind_listening_card(
    episode_id: str,
    blind_metrics: dict[str, dict[str, Any]],
) -> str:
    lines = [
        f"# Day-1 Blind US-Narrator Voice Bakeoff — `{episode_id}`",
        "",
        "> Listen blindly to `take_1.wav`, `take_2.wav`, `take_3.wav` and `*_loop_preview.wav` "
        "(loudness-matched `-14.0 LUFS` / `<= -1.0 dBTP`). Do **NOT** open `blind_key.json` first.",
        "",
        "| Blind Take | Duration | LUFS | True Peak | Global WER (<=1.5%) | Numeric WER (==0.0%) | Gate 2 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for tid in sorted(blind_metrics):
        m = blind_metrics[tid]
        lines.append(
            f"| **`{tid}`** | `{m['duration_s']:.2f}s` | `{m['lufs']:.2f}` | `{m['true_peak_dbtp']:.2f}` | "
            f"`{m['wer_global']*100:.2f}%` | `{m['wer_numeric']*100:.2f}%` | `{'PASS' if m['gate2_ok'] else 'CHECK'}` |"
        )
    lines += [
        "",
        "## Lock Winner (Then Delete Losing Engine per Simplicity Law)",
        f"```bash\npython3 -m studio.audio.bakeoff --episode {episode_id} --lock-winner take_X\n```",
    ]
    return "\n".join(lines) + "\n"


def lock_bakeoff_winner(
    blind_take_id: str,
    blind_key_path: Path,
    studio_config_path: Path,
) -> dict[str, str]:
    key_data = json.loads(blind_key_path.read_text(encoding="utf-8"))
    if blind_take_id not in key_data:
        raise KeyError(f"Unknown blind take '{blind_take_id}'; expected one of {sorted(key_data)}")
    winner = key_data[blind_take_id]
    cfg = json.loads(studio_config_path.read_text(encoding="utf-8"))
    cfg["locked_founder_decisions"]["voice_strategy_v1"] = winner["voice_engine"]
    cfg["locked_founder_decisions"]["locked_voice_speaker_id"] = winner["speaker_id"]
    cfg["locked_founder_decisions"]["voice_bakeoff_winner_take"] = blind_take_id
    cfg["locked_founder_decisions"]["voice_splicing_allowed"] = False
    studio_config_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return winner


if __name__ == "__main__":
    import argparse
    from studio.config import DEFAULT_CONFIG_PATH, PROJECT_ROOT

    parser = argparse.ArgumentParser(description="Lock Day-1 Blind Voice Bakeoff winner")
    parser.add_argument("--episode", default="ep_01_mortgage_frontload")
    parser.add_argument("--lock-winner", required=True, help="Winning blind take (e.g. take_1)")
    args = parser.parse_args()
    key_p = PROJECT_ROOT / "episodes" / args.episode / "bakeoff" / "blind_key.json"
    win = lock_bakeoff_winner(args.lock_winner, key_p, DEFAULT_CONFIG_PATH)
    print(f"LOCKED SINGLE VOICE ENGINE -> {win['voice_engine']} (speaker={win['speaker_id']}, from {args.lock_winner})")
