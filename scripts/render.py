#!/usr/bin/env python3
"""Stage 3 Video/Cover/Carousel Dispatcher (budget-checked Modal 4-CPU streaming pipe)."""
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
from scripts.ffmpeg_metrics import sha256_file
from scripts.validate import validate_script


def _load_declared_props_b64(script: dict[str, Any], ep_dir: Path) -> dict[str, str]:
    import base64

    prop_keys = [str(p["key"]) for p in (script.get("props") or []) if isinstance(p, dict) and p.get("key")]
    if not prop_keys:
        return {}
    parent_props = ep_dir.parent.parent / "props"
    props_dir = parent_props if ep_dir.parent.name == "hook_variants" and parent_props.is_dir() else (ep_dir / "props")
    props_b64: dict[str, str] = {}
    missing: list[str] = []
    for key in prop_keys:
        for stem in (key, f"{key}_xray"):
            p_img = props_dir / f"{stem}.png"
            if not p_img.is_file():
                missing.append(str(p_img))
            else:
                props_b64[stem] = "data:image/png;base64," + base64.b64encode(p_img.read_bytes()).decode("ascii")
    if missing:
        raise FileNotFoundError(f"Missing declared Stage 0.5 prop asset(s); run prop_gen.py first: {missing}")
    return props_b64


def run_render(
    script_path: Path,
    *,
    carousel: bool = False,
    override_soft_halt: bool = False,
) -> dict[str, Any]:
    import modal_app

    script_path = script_path.resolve()
    ep_dir = script_path.parent
    dir_path = ep_dir / "3_direction.json"
    aud_path = ep_dir / "2_audio.wav"
    if not dir_path.exists() or not aud_path.exists():
        raise FileNotFoundError(f"Missing {dir_path} or {aud_path}; run audio.py and direct.py first.")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    validate_script(script)
    direction = json.loads(dir_path.read_text(encoding="utf-8"))
    hashes = direction.get("input_hashes") or {}
    if hashes.get("script_sha256") and hashes["script_sha256"] != sha256_file(script_path):
        raise ValueError(f"Stale {dir_path.name}: script_sha256 mismatch with {script_path.name}; re-run direct.py first.")
    words_path = ep_dir / "2_words.json"
    if hashes.get("words_sha256") and words_path.exists() and hashes["words_sha256"] != sha256_file(words_path):
        raise ValueError(f"Stale {dir_path.name}: words_sha256 mismatch with {words_path.name}; re-run direct.py first.")
    ep_id = script["episode_id"]

    props_b64 = _load_declared_props_b64(script, ep_dir)
    if props_b64:
        direction["_props_b64"] = props_b64

    def _call() -> dict[str, Any]:
        with modal_app.app.run():
            return modal_app.render_episode_cpu.remote(
                direction, script, aud_path.read_bytes(), render_carousel=carousel
            )

    res, usage = run_billed_modal(
        "render",
        "cpu_4c_8g",
        90.0,
        ep_id,
        _call,
        extract_billed_s=lambda r: float(r["elapsed_s"]) + 2.0,
        override_soft_halt=override_soft_halt,
    )
    (ep_dir / "4_video.mp4").write_bytes(res["video_bytes"])
    (ep_dir / "4_cover.png").write_bytes(res["cover_bytes"])
    if res.get("hud_audit"):
        (ep_dir / "4_hud_audit.json").write_text(json.dumps(res["hud_audit"], indent=2) + "\n", encoding="utf-8")
    written_carousel = []
    for fname, data in res.get("carousel_slides", {}).items():
        (ep_dir / fname).write_bytes(data)
        written_carousel.append(fname)

    return {
        "status": "OK",
        "episode_id": ep_id,
        "total_frames": res["total_frames"],
        "video_bytes": len(res["video_bytes"]),
        "cover_bytes": len(res["cover_bytes"]),
        "carousel_files": written_carousel,
        "elapsed_s": res["elapsed_s"],
        "usage": usage,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Render 4_video.mp4 + 4_cover.png (+ optional --carousel).")
    parser.add_argument("script_path", type=Path)
    parser.add_argument("--carousel", action="store_true", help="Also render 6-slide 1080x1350 carousel")
    parser.add_argument("--override-soft-halt", action="store_true")
    args = parser.parse_args()
    out = run_render(args.script_path, carousel=args.carousel, override_soft_halt=args.override_soft_halt)
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
