---
name: v2-story
description: Sealed skill for Dollar Mechanics v2 Story & Decimal Financial Kernel (story_script.v1).
---

# `v2-story` — Story & Financial Provenance Module

> Read `AGENTS.md` and `SCARS.md` first. Obey the Simplicity Law (`<= 300` lines/file, 1 active engine).

## 1. Strict Folder Write Fence
- **MAY WRITE ONLY:** `studio/kernel/`, `studio/episodes/`, `episodes/`, `tests/test_finmath_and_bakeoff.py`
- **NEVER EDIT:** `studio/audio/`, `studio/video/`, `studio/direction/`, `studio/guards/`, `cloud/`, `config/`, `studio/contracts/` (without explicit Founder approval).

## 2. Canonical Data Contracts (`studio/contracts/`)
- **Input:** Official US Gov data (`FRED`, `BLS`, `US_TREASURY`, `CFPB`, `IRS`) + Decimal scenario inputs.
- **Output:** `StoryScriptV1` (`schemas/story_script.v1.schema.json`) with:
  - 28-digit Python `Decimal` math + deterministic `sha256` `math_hash` (`0.00%` discrepancy),
  - Opening hook `<= 10` words, seamless rewatch `loop_bridge` (no spoken CTA),
  - `dm_send_trigger` (caption/quiet seal), `comment_trigger`, and 6-slide `carousel_outline`.

## 3. Isolated Local Test Command
```bash
python3 -m unittest tests.test_finmath_and_bakeoff tests.test_repo_discipline -v
python3 -m studio.episodes.golden_mortgage
```
