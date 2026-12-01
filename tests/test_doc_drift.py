#!/usr/bin/env python3
"""Automated Documentation & Single-Source-of-Truth (config/thresholds.json) Drift Gate (<= 140 lines).

Fails loudly on every commit if:
1. Any active markdown doc cites a nonexistent repo file, directory, or skill path.
2. Any active markdown doc states a threshold contradicting config/thresholds.json.
3. references/safe_zones_2026.json diverges from config/thresholds.json['safe_zone_ig'].
4. .githooks/pre-commit lacks main-branch protection, GIT_DIR worktree support, or pytest floor.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from scripts.ffmpeg_metrics import load_thresholds

ROOT = Path(__file__).resolve().parent.parent
ACTIVE_DOCS = (
    ROOT / "AGENTS.md",
    ROOT / "README.md",
    ROOT / "references/HANDOFF.md",
    ROOT / ".agents/skills/editorial-dossier-studio/SKILL.md",
)
PATH_PREFIXES = ("scripts/", "web/", "tests/", "config/", "references/", ".agents/", ".githooks/", "episodes/")
EXACT_REPO_FILES = {"AGENTS.md", "README.md", "SCARS.md", "modal_app.py", "pyproject.toml", "budget.json"}
BACKTICK_RE = re.compile(r"`([^`\n]+)`")


def _iter_cited_paths(md_text: str) -> list[str]:
    paths: list[str] = []
    for raw in BACKTICK_RE.findall(md_text):
        tok = raw.strip().split()[0].split("[", 1)[0].strip("()[].,;:")
        if "*" in tok or "<" in tok or ">" in tok or tok.startswith("http"):
            continue
        if tok in EXACT_REPO_FILES or tok.startswith(PATH_PREFIXES):
            paths.append(tok.rstrip("/"))
    return paths


def test_config_thresholds_ssot_and_safe_zone_parity() -> None:
    th = load_thresholds()
    assert th["engine_version"] == "v5.4-frozen"
    assert th["max_static_hold_s"] == 4.5
    assert th["silence_target_dbfs"] == -120.0
    assert th["silence_qa_floor_dbfs"] == -48.0
    assert th["ocr_min_legible_pct"] == 95.0
    assert th["hero_prop_width_pct"] == {"min": 0.60, "max": 0.70}
    assert th["props_per_episode"] == {"min": 4, "max": 6}
    assert th["min_pytest_count"] >= 32

    sz = json.loads((ROOT / "references/safe_zones_2026.json").read_text(encoding="utf-8"))
    box = sz["safe_box"]
    for k in ("x_min", "x_max", "y_min", "y_max"):
        assert box[k] == th["safe_zone_ig"][k], f"safe_zones_2026.json {k}={box[k]} != thresholds.json {th['safe_zone_ig'][k]}"


def test_active_docs_have_zero_broken_paths_and_zero_threshold_drift() -> None:
    th = load_thresholds()
    ocr_min = int(round(float(th["ocr_min_legible_pct"])))
    max_hold = float(th["max_static_hold_s"])
    forbidden_patterns: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("stale v5.3.1 engine version", re.compile(r"\bv5\.3\.1\b")),
        ("stale 10.5s visual-hold limit", re.compile(r"<=\s*10\.5\s*s", re.IGNORECASE)),
        ("stale 85% RapidOCR threshold", re.compile(r"RapidOCR\s*>=\s*85%", re.IGNORECASE)),
        ("stale 0.50 beat stdev threshold", re.compile(r"beat_interval_stdev_s\s*>=\s*0\.50")),
        ("conflicting y:[260..440] lane", re.compile(r"y:\[260\.\.440\]|y:\[1240\.\.1390\]")),
        ("nonexistent studio/kernel/ path", re.compile(r"studio/kernel/")),
        ("nonexistent v2-story skill", re.compile(r"\bv2-(?:story|audio|video|direction|ops)\b")),
    )

    for doc in ACTIVE_DOCS:
        text = doc.read_text(encoding="utf-8")
        rel = doc.relative_to(ROOT)
        assert "config/thresholds.json" in text, f"{rel} must reference config/thresholds.json SSOT"
        for p_str in _iter_cited_paths(text):
            assert (ROOT / p_str).exists(), f"{rel} cites nonexistent repo path: '{p_str}'"
        for label, pat in forbidden_patterns:
            assert not pat.search(text), f"{rel} drifted ({label}): matched {pat.pattern!r}"
        # Cross-check any explicit RapidOCR or max_static_hold_s numbers match thresholds.json
        for m in re.finditer(r"RapidOCR\s*>=\s*(\d+)%", text):
            assert int(m.group(1)) == ocr_min, f"{rel} RapidOCR {m.group(1)}% != {ocr_min}%"
        for m in re.finditer(r"max_static_hold_s\s*<=\s*(\d+(?:\.\d+)?)s", text):
            assert float(m.group(1)) == max_hold, f"{rel} max_static_hold_s {m.group(1)}s != {max_hold}s"

    agents_lines = len((ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines())
    handoff_lines = len((ROOT / "references/HANDOFF.md").read_text(encoding="utf-8").splitlines())
    assert agents_lines <= 28, f"AGENTS.md has {agents_lines} lines (> 28 cap)"
    assert handoff_lines <= 12, f"references/HANDOFF.md has {handoff_lines} lines (> 12 cap)"
    assert "v5.4-frozen" in (ROOT / "references/HANDOFF.md").read_text(encoding="utf-8")


def test_precommit_hook_enforces_main_shield_and_pytest_floor() -> None:
    hook = (ROOT / ".githooks/pre-commit").read_text(encoding="utf-8")
    for req in (
        'GIT_DIR="$(git rev-parse --git-dir)"',
        "MERGE_HEAD",
        "SQUASH_MSG",
        "pytest tests/ -q",
        "min_pytest_count",
        "5242880",
    ):
        assert req in hook, f".githooks/pre-commit missing required guardrail: {req!r}"
