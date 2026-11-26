---
name: v2-ops
description: Sealed skill for Dollar Mechanics v2 Billing Circuit Breakers, Preflight, CI Workflows & WIP=1 Evolution OS.
---

# `v2-ops` — Guardrails, Billing Circuit Breakers, CI & Evolution OS

> Read `AGENTS.md` and `SCARS.md` first. Protect `$0/month` hard caps and the 4 GB Laptop Law at all times.

## 1. Strict Folder Write Fence
- **MAY WRITE ONLY:** `studio/guards/`, `studio/preflight.py`, `studio/config.py`, `config/`, `.github/workflows/`, `tests/test_guards.py`, `tests/test_repo_discipline.py`
- **NEVER EDIT:** `studio/kernel/`, `studio/audio/`, `studio/video/`, `studio/direction/`, `studio/contracts/` (without explicit Founder approval).

## 2. Canonical Data Contracts (`studio/contracts/`)
- **Input / Output:** `config/studio_config.json`, `QAGateVerdict`, `TelemetrySnapshotV1` (`T+48h+`, API-verified `EFS`), `FailureLedgerEntry` (90-day block).
- **Hard Guards:** Modal `$20` soft-halt (`GHA_FALLBACK_CPU` / `KAGGLE_FALLBACK_GPU`) / `$30` hard cap, R2 `8.0 GB` Pre-PUT abort (`-> GITHUB_RELEASES`), Gemini Flash `<= 20 RPD` router, IG `< 1,000` Trial Reels gate, YT pre-audit `private` + Telegram alert, 14-day cadence ramp.

## 3. Isolated Local Test Command
```bash
python3 -m unittest tests.test_guards tests.test_repo_discipline -v && python3 -m studio.preflight
```
