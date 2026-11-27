#!/usr/bin/env python3
"""Phase 0 Gate Runner:
1. TTS A/B/C Audition (Qwen3-TTS Aiden vs Ryan + Kokoro-82M) on Episode #1's 97-word script
   with single-utterance loop split, wav2vec2+1ms onset alignment, and score_engine.py mastering.
2. GPU Memory Snapshot (snap=True) vs Direct Volume (snap=False) cold-start benchmark.
3. Static --enable-libvmaf FFmpeg container check.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.budget import check_budget_before_dispatch, record_modal_usage
from scripts.score_engine import mix_and_master_episode
from scripts.validate import validate_script


def run_phase0(
    script_path: Path,
    *,
    gpu: str = "T4",
    run_snap_benchmark: bool = True,
    override_soft_halt: bool = False,
) -> dict[str, Any]:
    import modal_app

    script_path = script_path.resolve()
    script = json.loads(script_path.read_text(encoding="utf-8"))
    val_summary = validate_script(script)
    ep_id = script["episode_id"]
    out_dir = script_path.parent / "phase0_audition"
    out_dir.mkdir(parents=True, exist_ok=True)

    gpu_tier = "audio_l4" if gpu.upper() == "L4" else "audio_t4"
    check_budget_before_dispatch(gpu_tier, 90.0, override_soft_halt=override_soft_halt)
    check_budget_before_dispatch("cpu_4c_8g", 45.0, override_soft_halt=override_soft_halt)

    report: dict[str, Any] = {
        "episode_id": ep_id,
        "validation": val_summary,
        "ffmpeg_check": {},
        "audition_candidates": {},
        "snapshot_benchmark": {},
    }

    with modal_app.app.run():
        # Check 3: Static --enable-libvmaf FFmpeg inside Modal container
        print("[phase0] 1/4 Checking pinned static FFmpeg (libvmaf + ebur128)...", flush=True)
        ff = modal_app.verify_static_ffmpeg.remote()
        record_modal_usage("phase0_ffmpeg", "cpu_2c_4g", ff["elapsed_s"] + 2.0, ep_id)
        report["ffmpeg_check"] = ff
        print(f"[phase0] FFmpeg check: {ff}", flush=True)
        if not ff["passed"]:
            raise RuntimeError(f"Static FFmpeg check FAILED: {ff}")

        # Check 1A/1B: Qwen3-TTS Aiden + Ryan batched in ONE container call (SCARS.md fix)
        print(f"[phase0] 2/4 Running Qwen3-TTS Aiden + Ryan on Modal {gpu.upper()}...", flush=True)
        t_q = time.perf_counter()
        q_fn = modal_app.synthesize_qwen3_l4_direct if gpu.upper() == "L4" else modal_app.synthesize_qwen3_t4
        q_res = q_fn.remote(script, speakers=["Aiden", "Ryan"])
        q_wall = round(time.perf_counter() - t_q, 3)
        record_modal_usage("phase0_qwen3_ab", gpu_tier, q_res["total_s"] + 2.0, ep_id)
        print(f"[phase0] Qwen3 A+B complete in {q_wall}s wall ({q_res['model_load_s']}s model load)", flush=True)

        # Check 1C: Kokoro-82M CPU-only strict-provenance candidate
        print("[phase0] 3/4 Running Kokoro-82M (am_adam) on Modal CPU...", flush=True)
        t_k = time.perf_counter()
        k_res = modal_app.synthesize_kokoro_cpu.remote(script, voice="am_adam")
        k_wall = round(time.perf_counter() - t_k, 3)
        record_modal_usage("phase0_kokoro_c", "cpu_4c_8g", k_res["total_s"] + 2.0, ep_id)
        print(f"[phase0] Kokoro C complete in {k_wall}s wall", flush=True)

        all_cands = {**q_res["candidates"], **k_res["candidates"]}
        for key, cand in all_cands.items():
            vo_path = out_dir / f"{key}_vo_dry.wav"
            mix_path = out_dir / f"{key}_master.wav"
            words_path = out_dir / f"{key}_words.json"
            vo_path.write_bytes(cand["vo_dry_wav_bytes"])
            words_doc = {
                "episode_id": ep_id,
                "engine": cand["engine"],
                "speaker": cand["speaker"],
                "duration_ms": cand["duration_ms"],
                "twist_silence_window_ms": cand["twist_silence_window_ms"],
                "words": cand["words"],
            }
            words_path.write_text(json.dumps(words_doc, indent=2) + "\n", encoding="utf-8")
            metrics = mix_and_master_episode(vo_path, words_doc, script, mix_path)
            report["audition_candidates"][key] = {
                "engine": cand["engine"],
                "speaker": cand["speaker"],
                "duration_ms": cand["duration_ms"],
                "vo_dry_path": str(vo_path.relative_to(ROOT)),
                "master_path": str(mix_path.relative_to(ROOT)),
                "loop_seam_delta_db": cand["loop_seam_delta_db"],
                "align_meta": cand["align_meta"],
                "master_metrics": metrics,
            }

        report["timings_wall_s"] = {"qwen3_ab_wall_s": q_wall, "kokoro_c_wall_s": k_wall}

        # Check 2: Empirical snap=True vs Direct Volume benchmark (non-fatal if GPU snap unsupported)
        if run_snap_benchmark:
            print("[phase0] 4/4 Running GPU Memory Snapshot (snap=True) vs Direct Volume benchmark...", flush=True)
            try:
                t_s = time.perf_counter()
                snap_res = modal_app.Qwen3T4SnapshotBench().ping_warmup.remote()
                snap_wall = round(time.perf_counter() - t_s, 3)
                record_modal_usage("phase0_snap_bench", "audio_t4", snap_res["gen_s"] + 4.0, ep_id)
                report["snapshot_benchmark"] = {
                    "status": "OK",
                    "t4_snap_true_wall_s": snap_wall,
                    "t4_snap_true_gen_s": snap_res["gen_s"],
                    "direct_volume_model_load_s": q_res["model_load_s"],
                    "direct_volume_gpu": q_res["gpu_name"],
                    "recommendation": (
                        "KEEP snap=True"
                        if snap_wall < (q_res["model_load_s"] + 3.0)
                        else "DISABLE snap=True (direct Volume load is faster/cheaper)"
                    ),
                }
            except Exception as exc:
                report["snapshot_benchmark"] = {
                    "status": "SKIPPED_ERROR",
                    "error": str(exc),
                    "direct_volume_model_load_s": q_res["model_load_s"],
                    "recommendation": "DISABLE snap=True (fallback to direct Volume load)",
                }

    rep_path = out_dir / "phase0_report.json"
    rep_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute Phase 0 Modal Audio/FFmpeg/Snapshot Gate.")
    parser.add_argument("script_path", type=Path)
    parser.add_argument("--gpu", choices=["T4", "L4"], default="T4")
    parser.add_argument("--skip-snap-bench", action="store_true")
    parser.add_argument("--override-soft-halt", action="store_true")
    args = parser.parse_args()
    rep = run_phase0(
        args.script_path,
        gpu=args.gpu,
        run_snap_benchmark=not args.skip_snap_bench,
        override_soft_halt=args.override_soft_halt,
    )
    print(json.dumps(rep, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
