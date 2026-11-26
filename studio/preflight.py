"""Phase 0 Pre-Flight CLI — Schema Export, Config Audit, Hardware & Credential Checks."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from studio.config import PROJECT_ROOT, load_studio_config
from studio.contracts import export_canonical_json_schemas

REQUIRED_ENV_GROUPS: dict[str, tuple[str, ...]] = {
    "US Official Data APIs": ("FRED_API_KEY", "BLS_API_KEY"),
    "Free-Tier LLM Router": ("GEMINI_API_KEY", "GROQ_API_KEY"),
    "Modal GPU + Spend Caps": ("MODAL_TOKEN_ID", "MODAL_TOKEN_SECRET"),
    "Cloudflare R2 Storage": (
        "R2_ACCOUNT_ID",
        "R2_ACCESS_KEY_ID",
        "R2_SECRET_ACCESS_KEY",
        "R2_BUCKET_NAME",
    ),
    "Instagram Graph API": ("IG_BUSINESS_ACCOUNT_ID", "IG_GRAPH_ACCESS_TOKEN"),
    "YouTube Data/Analytics API": ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"),
    "Telegram Pre-Audit Bridge": ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"),
}


def _read_total_ram_gb() -> float | None:
    meminfo = Path("/proc/meminfo")
    if not meminfo.exists():
        return None
    for line in meminfo.read_text(encoding="utf-8").splitlines():
        if line.startswith("MemTotal:"):
            kb = int(line.split()[1])
            return round(kb / (1024 * 1024), 2)
    return None


def _check_local_hardware(root: Path) -> dict[str, Any]:
    """4 GB Laptop Law: local host is strictly lightweight control plane (CLI/audits/playback)."""
    cpu_cores = os.cpu_count() or 0
    ram_gb = _read_total_ram_gb()
    free_disk_gb = round(shutil.disk_usage(root).free / (1024**3), 2)
    ffmpeg_path = shutil.which("ffmpeg")
    control_plane_ok = cpu_cores >= 1 and free_disk_gb >= 1.0
    return {
        "cpu_cores": cpu_cores,
        "ram_gb": ram_gb,
        "free_disk_gb": free_disk_gb,
        "ffmpeg_found": ffmpeg_path is not None,
        "ffmpeg_path": ffmpeg_path or "NOT_FOUND",
        "control_plane_ok": control_plane_ok,
        "local_render_allowed": False,
        "degraded_fallback_backend": "GHA_16GB_CPU_OR_KAGGLE_T4",
    }


def _check_env_readiness(env: dict[str, str]) -> dict[str, list[str]]:
    missing_by_group: dict[str, list[str]] = {}
    for group, keys in REQUIRED_ENV_GROUPS.items():
        missing = [k for k in keys if not env.get(k, "").strip()]
        if missing:
            missing_by_group[group] = missing
    return missing_by_group


def run_preflight(
    root: Path = PROJECT_ROOT,
    strict_env: bool = False,
    env: dict[str, str] | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Run all Phase 0 verification steps and export canonical JSON schemas."""
    config = load_studio_config(root / "config" / "studio_config.json")
    schema_paths = export_canonical_json_schemas(root / "schemas")
    hw = _check_local_hardware(root)
    active_env = dict(os.environ) if env is None else env
    missing_env = _check_env_readiness(active_env)

    core_ok = hw["control_plane_ok"] and len(schema_paths) == 4
    env_ok = len(missing_env) == 0
    passed = core_ok and (env_ok if strict_env else True)

    report = {
        "passed": passed,
        "core_ok": core_ok,
        "env_ready_for_cloud_live": env_ok,
        "studio_handle": config["studio_handle"],
        "locked_decisions": config["locked_founder_decisions"],
        "exported_schemas": [str(p.relative_to(root)) for p in schema_paths],
        "hardware": hw,
        "missing_env_groups": missing_env,
    }
    return passed, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dollar Mechanics v2 — Phase 0 Pre-Flight Check")
    parser.add_argument(
        "--strict-env",
        action="store_true",
        help="Fail with non-zero exit if any live cloud/API environment variable is missing.",
    )
    args = parser.parse_args(argv)

    passed, report = run_preflight(strict_env=args.strict_env)
    print("=== Dollar Mechanics v2 — Phase 0 Pre-Flight Report ===")
    print(f"Studio: {report['studio_handle']}")
    print(f"Schemas exported ({len(report['exported_schemas'])}): {', '.join(report['exported_schemas'])}")
    hw = report["hardware"]
    print(
        f"Local Control Plane (4 GB Laptop Law): {hw['cpu_cores']} CPUs, RAM={hw['ram_gb']} GB, "
        f"DiskFree={hw['free_disk_gb']} GB, FFmpeg={hw['ffmpeg_path']} | "
        f"ControlPlaneOK={hw['control_plane_ok']}, LocalRender=DISABLED (Fallback={hw['degraded_fallback_backend']})"
    )
    if report["missing_env_groups"]:
        print("Pending Dashboard Credentials (see README.md Day-1 Pre-Flight):")
        for grp, keys in report["missing_env_groups"].items():
            print(f"  - {grp}: {', '.join(keys)}")
    else:
        print("All live cloud & publishing credentials configured.")
    print(f"Overall Phase 0 Pre-Flight: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
