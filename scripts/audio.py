#!/usr/bin/env python3
"""Stage 1A Audio TTS Dispatcher (strictly file-isolated; zero import of score_engine.py).

Writes 2_vo_dry.wav + 2_words.json inside episodes/<id>/.
Run `python3 -m scripts.score_engine episodes/<id>/1_script.json` to mix & master 2_audio.wav ($0).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.budget import check_budget_before_dispatch, record_modal_usage
from scripts.validate import validate_script


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_modal_audio(
    script_path: Path,
    *,
    gpu: str = "T4",
    override_soft_halt: bool = False,
) -> dict[str, Any]:
    """Validate script, enforce budget.json, run Modal Qwen3-TTS + hybrid align -> 2_vo_dry.wav + 2_words.json."""
    import modal_app

    script_path = script_path.resolve()
    script = json.loads(script_path.read_text(encoding="utf-8"))
    validate_script(script)
    ep_id = script["episode_id"]
    ep_dir = script_path.parent
    speaker = script["voice"]["speaker"]
    tier = "audio_l4" if gpu.upper() == "L4" else "audio_t4"
    est_s = 40.0
    check_budget_before_dispatch(tier, est_s, override_soft_halt=override_soft_halt)

    with modal_app.app.run():
        fn = modal_app.synthesize_qwen3_l4_direct if gpu.upper() == "L4" else modal_app.synthesize_qwen3_t4
        res = fn.remote(script, speakers=[speaker])
    cand = res["candidates"][speaker.lower()]

    billed_s = float(res.get("total_s", est_s)) + 2.0
    usage = record_modal_usage("audio", tier, billed_s, ep_id)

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
    return {
        "status": "OK",
        "episode_id": ep_id,
        "duration_ms": cand["duration_ms"],
        "loop_seam_delta_db": cand["loop_seam_delta_db"],
        "usage": usage,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize 2_vo_dry.wav + 2_words.json on Modal GPU.")
    parser.add_argument("script_path", type=Path)
    parser.add_argument("--gpu", choices=["T4", "L4"], default="T4")
    parser.add_argument("--override-soft-halt", action="store_true")
    args = parser.parse_args()
    out = run_modal_audio(args.script_path, gpu=args.gpu, override_soft_halt=args.override_soft_halt)
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
