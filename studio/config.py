"""Typed loader & invariant validator for config/studio_config.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from studio.contracts.common import (
    PROFILE_GRID_COVER_SAFE_BOX,
    ContractValidationError,
    SafeBox,
    ThreeLaneLayout,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "studio_config.json"


def load_studio_config(path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Load and assert critical locked studio invariants from studio_config.json."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("schema_version") != "studio_config.v1":
        raise ContractValidationError(f"Unsupported config schema_version: {raw.get('schema_version')}")

    breakers = raw["billing_circuit_breakers"]
    if float(breakers["modal_hard_cap_usd"]) > 30.0:
        raise ContractValidationError("Modal hard cap cannot exceed $30.00 free starter credit")
    if float(breakers["modal_soft_halt_usd"]) >= float(breakers["modal_hard_cap_usd"]):
        raise ContractValidationError("Modal soft halt must be strictly below hard cap")
    if float(breakers["r2_hard_abort_gb"]) > 8.5:
        raise ContractValidationError("R2 hard-abort guard must stay safely below 10 GB billing cliff")

    canvas = raw["canvas_and_safe_zones"]
    if (canvas["width"], canvas["height"], canvas["fps"]) != (1080, 1920, 30):
        raise ContractValidationError("Canvas must be locked to 1080x1920 @ 30fps CFR")

    ThreeLaneLayout.from_dict(canvas["lanes"])

    cover_box = SafeBox.from_dict(canvas["cover_grid_safe_box"])
    if not cover_box.fits_within(PROFILE_GRID_COVER_SAFE_BOX):
        raise ContractValidationError("Config cover_grid_safe_box exceeds 3:4 profile grid bounds")

    if raw["locked_founder_decisions"].get("voice_splicing_allowed") is not False:
        raise ContractValidationError("Cross-architecture TTS splicing inside one episode is forbidden")

    if int(raw["evolution_os"]["wip_limit"]) != 1:
        raise ContractValidationError("Evolution OS WIP limit must be strictly locked to 1")

    return raw
