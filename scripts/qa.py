#!/usr/bin/env python3
"""Stage 4 Automated 5-Gate QA Dispatcher (Modal 4-CPU -> 5_qa.json, hard exit != 0 on FAIL)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.budget import run_billed_modal


def run_qa(script_path: Path, *, override_soft_halt: bool = False) -> dict[str, Any]:
    import modal_app

    script_path = script_path.resolve()
    ep_dir = script_path.parent
    required = ("2_vo_dry.wav", "2_audio.wav", "2_words.json", "3_direction.json", "4_video.mp4", "4_cover.png")
    for name in required:
        if not (ep_dir / name).exists():
            raise FileNotFoundError(f"Missing {ep_dir / name}; complete prior pipeline stages first.")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    words_doc = json.loads((ep_dir / "2_words.json").read_text(encoding="utf-8"))
    direction = json.loads((ep_dir / "3_direction.json").read_text(encoding="utf-8"))
    safe_zones = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
    ep_id = script["episode_id"]

    hud_path = ep_dir / "4_hud_audit.json"
    hud_audit = json.loads(hud_path.read_text(encoding="utf-8")) if hud_path.exists() else None

    def _call() -> dict[str, Any]:
        with modal_app.app.run():
            return modal_app.qa_episode_cpu.remote(
                script,
                words_doc,
                direction,
                safe_zones,
                (ep_dir / "2_vo_dry.wav").read_bytes(),
                (ep_dir / "2_audio.wav").read_bytes(),
                (ep_dir / "4_video.mp4").read_bytes(),
                (ep_dir / "4_cover.png").read_bytes(),
                hud_audit=hud_audit,
            )

    report, usage = run_billed_modal(
        "qa",
        "cpu_4c_8g",
        60.0,
        ep_id,
        _call,
        extract_billed_s=lambda r: float(r.get("elapsed_s", 30.0)) + 2.0,
        override_soft_halt=override_soft_halt,
    )
    report["usage"] = usage
    (ep_dir / "5_qa.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run all 5 automated QA gates on Modal 4-CPU.")
    parser.add_argument("script_path", type=Path)
    parser.add_argument("--override-soft-halt", action="store_true")
    args = parser.parse_args()
    rep = run_qa(args.script_path, override_soft_halt=args.override_soft_halt)
    print(json.dumps(rep, indent=2))
    return 0 if rep.get("status") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
