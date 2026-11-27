#!/usr/bin/env python3
"""Stage 1 Audio Dispatcher: budget-checked Modal TTS + local $0 --remix-only score engine."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from scripts.budget import check_budget_before_dispatch, record_modal_usage
from scripts.score_engine import mix_and_master_episode
from scripts.validate import validate_script


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_remix_only(script_path: Path) -> dict[str, Any]:
    """Re-run score_engine.py locally on existing 2_vo_dry.wav ($0.00, zero TTS rerun)."""
    script_path = script_path.resolve()
    ep_dir = script_path.parent
    vo_path = ep_dir / "2_vo_dry.wav"
    words_path = ep_dir / "2_words.json"
    if not vo_path.exists() or not words_path.exists():
        raise FileNotFoundError(f"Missing {vo_path} or {words_path}; run full audio.py first.")
    script = json.loads(script_path.read_text(encoding="utf-8"))
    validate_script(script)
    words_doc = json.loads(words_path.read_text(encoding="utf-8"))
    metrics = mix_and_master_episode(vo_path, words_doc, script, ep_dir / "2_audio.wav")
    return {"mode": "remix_only", "cost_usd": 0.0, "master_metrics": metrics}


def run_modal_audio(
    script_path: Path,
    *,
    gpu: str = "T4",
    override_soft_halt: bool = False,
) -> dict[str, Any]:
    """Validate script, enforce budget.json, run Modal TTS + align, then master locally."""
    import modal_app

    script_path = script_path.resolve()
    script = json.loads(script_path.read_text(encoding="utf-8"))
    validate_script(script)
    ep_id = script["episode_id"]
    ep_dir = script_path.parent
    voice_cfg = script["voice"]
    engine = voice_cfg["engine"]
    speaker = voice_cfg["speaker"]

    if engine == "kokoro_82m":
        tier, est_s = "cpu_4c_8g", 25.0
    else:
        tier, est_s = ("audio_l4" if gpu.upper() == "L4" else "audio_t4"), 25.0

    check_budget_before_dispatch(tier, est_s, override_soft_halt=override_soft_halt)

    with modal_app.app.run():
        if engine == "kokoro_82m":
            res = modal_app.synthesize_kokoro_cpu.remote(script, voice=speaker)
            cand_key = f"kokoro_{speaker}"
        elif gpu.upper() == "L4":
            res = modal_app.synthesize_qwen3_l4_direct.remote(script, speakers=[speaker])
            cand_key = speaker.lower()
        else:
            res = modal_app.synthesize_qwen3_t4.remote(script, speakers=[speaker])
            cand_key = speaker.lower()

    billed_s = float(res.get("total_s", est_s)) + 2.0  # include scaledown_window=2s
    usage = record_modal_usage("audio", tier, billed_s, ep_id)
    cand = res["candidates"][cand_key]

    vo_path = ep_dir / "2_vo_dry.wav"
    vo_path.write_bytes(cand["vo_dry_wav_bytes"])

    words_doc = {
        "$schema": "reel-maker/words-v1.json",
        "episode_id": ep_id,
        "engine": cand["engine"],
        "speaker": cand["speaker"],
        "duration_ms": cand["duration_ms"],
        "loop_seam_delta_db": cand["loop_seam_delta_db"],
        "twist_silence_window_ms": cand["twist_silence_window_ms"],
        "align_meta": cand["align_meta"],
        "input_hashes": {
            "script_sha256": _sha256(script_path),
            "vo_dry_sha256": _sha256(vo_path),
        },
        "words": cand["words"],
    }
    words_path = ep_dir / "2_words.json"
    words_path.write_text(json.dumps(words_doc, indent=2) + "\n", encoding="utf-8")

    metrics = mix_and_master_episode(vo_path, words_doc, script, ep_dir / "2_audio.wav")
    return {"mode": f"modal_{tier}", "usage": usage, "master_metrics": metrics}


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or remix reel-maker episode audio.")
    parser.add_argument("script_path", type=Path)
    parser.add_argument("--remix-only", action="store_true", help="Re-mix locally on 2_vo_dry.wav ($0)")
    parser.add_argument("--gpu", choices=["T4", "L4"], default="T4", help="Modal GPU for Qwen3-TTS")
    parser.add_argument("--override-soft-halt", action="store_true")
    args = parser.parse_args()

    out = (
        run_remix_only(args.script_path)
        if args.remix_only
        else run_modal_audio(args.script_path, gpu=args.gpu, override_soft_halt=args.override_soft_halt)
    )
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
