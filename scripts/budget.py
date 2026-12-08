#!/usr/bin/env python3
"""Local monthly Modal credit ledger with automatic $20.00/mo soft-halt."""
from __future__ import annotations

import datetime as dt
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BUDGET_PATH = ROOT / "budget.json"


class BudgetExceededError(RuntimeError):
    """Raised when projected or accrued monthly Modal spend hits soft_halt_usd."""


def load_budget(path: Path = DEFAULT_BUDGET_PATH) -> dict[str, Any]:
    if not path.exists():
        return {
            "schema": "reel-maker/budget-v1",
            "monthly_free_ceiling_usd": 30.0,
            "soft_halt_usd": 20.0,
            "rates_per_sec_usd": {
                "audio_t4": 0.00021684,
                "l40s": 0.000542,
                "cpu_4c_8g": 0.00007016,
            },
            "months": {},
        }
    return json.loads(path.read_text(encoding="utf-8"))


def save_budget(data: dict[str, Any], path: Path = DEFAULT_BUDGET_PATH) -> None:
    import os
    import tempfile

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, indent=2) + "\n")
        os.replace(tmp_name, path)
    except Exception:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def current_month_key(now: dt.datetime | None = None) -> str:
    ref = now or dt.datetime.now(dt.timezone.utc)
    return ref.strftime("%Y-%m")


def check_budget_before_dispatch(
    tier: str,
    est_seconds: float,
    *,
    path: Path = DEFAULT_BUDGET_PATH,
    month: str | None = None,
    override_soft_halt: bool = False,
) -> dict[str, float]:
    """Fail closed before any Modal call if monthly spend would reach soft_halt_usd."""
    data = load_budget(path)
    rates = data.get("rates_per_sec_usd", {})
    if tier not in rates:
        raise ValueError(f"Unknown compute tier '{tier}'. Expected one of {sorted(rates)}")
    soft_halt = float(data.get("soft_halt_usd", 20.0))
    ceiling = float(data.get("monthly_free_ceiling_usd", 30.0))
    spent = round(float(data.get("months", {}).get(month or current_month_key(), {}).get("total_usd", 0.0)), 6)
    est_cost = round(max(0.0, float(est_seconds)) * float(rates[tier]), 6)
    projected = round(spent + est_cost, 6)

    if projected >= ceiling:
        raise BudgetExceededError(
            f"HARD CEILING BLOCK: projected ${projected:.4f} >= ${ceiling:.2f}/mo free limit."
        )
    if projected >= soft_halt and not override_soft_halt:
        raise BudgetExceededError(
            f"SOFT-HALT TRIGGERED: projected ${projected:.4f} >= ${soft_halt:.2f}/mo "
            f"(spent=${spent:.4f}, est=${est_cost:.4f}). Pass --override-soft-halt to proceed."
        )
    return {
        "spent_usd": spent,
        "estimated_usd": est_cost,
        "projected_usd": projected,
        "headroom_to_soft_halt_usd": round(soft_halt - projected, 6),
    }


def record_modal_usage(
    stage: str,
    tier: str,
    billed_seconds: float,
    episode_id: str,
    *,
    path: Path = DEFAULT_BUDGET_PATH,
    month: str | None = None,
) -> dict[str, Any]:
    """Append actual billed container seconds to budget.json and return summary."""
    data = load_budget(path)
    rates = data.get("rates_per_sec_usd", {})
    if tier not in rates:
        raise ValueError(f"Unknown compute tier '{tier}'")
    mkey = month or current_month_key()
    months = data.setdefault("months", {})
    bucket = months.setdefault(mkey, {"total_usd": 0.0, "total_seconds": 0.0, "runs": []})

    cost = round(max(0.0, float(billed_seconds)) * float(rates[tier]), 6)
    record = {
        "ts_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "episode_id": episode_id,
        "stage": stage,
        "tier": tier,
        "billed_seconds": round(float(billed_seconds), 3),
        "cost_usd": cost,
    }
    bucket["runs"].append(record)
    bucket["total_seconds"] = round(float(bucket["total_seconds"]) + record["billed_seconds"], 3)
    bucket["total_usd"] = round(float(bucket["total_usd"]) + cost, 6)
    save_budget(data, path)
    return record


def run_billed_modal(
    stage: str,
    tier: str,
    est_seconds: float,
    episode_id: str,
    fn: Callable[[], Any],
    *,
    extract_billed_s: Callable[[Any], float] | None = None,
    override_soft_halt: bool = False,
    path: Path = DEFAULT_BUDGET_PATH,
    month: str | None = None,
) -> tuple[Any, dict[str, Any]]:
    """Enforce budget before dispatch and record billed seconds even if the remote call fails."""
    check_budget_before_dispatch(tier, est_seconds, path=path, month=month, override_soft_halt=override_soft_halt)
    t0 = time.monotonic()
    try:
        res = fn()
    except Exception:
        record_modal_usage(stage, tier, max(1.0, time.monotonic() - t0) + 2.0, episode_id, path=path, month=month)
        raise
    billed_s = extract_billed_s(res) if extract_billed_s else max(1.0, time.monotonic() - t0) + 2.0
    usage = record_modal_usage(stage, tier, billed_s, episode_id, path=path, month=month)
    return res, usage


def count_cache_files(mount: str | Path) -> int:
    root = Path(mount)
    return sum(1 for _ in root.rglob("*")) if root.exists() else 0


def reload_modal_volume(volume: Any, tag: str = "reel-maker") -> None:
    try:
        volume.reload()
    except Exception as exc:
        print(f"[{tag}] Skipping Volume reload on warm container ({exc})", flush=True)


def commit_volume_if_changed(volume: Any, mount: str | Path, before: int) -> int:
    cur = count_cache_files(mount)
    if cur != before:
        volume.commit()
    return cur

