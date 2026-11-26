---
name: v2-direction
description: Sealed skill for Dollar Mechanics v2 Cinema Direction & SSOT Choreography Compiler (director_cue_sheet.v1).
---

# `v2-direction` — Persistent-Stage × Micro-Beat Choreography Compiler

> Read `AGENTS.md` and `SCARS.md` first. Obey the Simplicity Law (`<= 300` lines/file, deterministic pure-Python compiler testable directly from JSON fixtures).

## 1. Strict Folder Write Fence
- **MAY WRITE ONLY:** `studio/direction/`, `tests/test_direction*.py`
- **NEVER EDIT:** `studio/kernel/`, `studio/audio/`, `studio/video/`, `studio/guards/`, `cloud/`, `studio/contracts/` (without explicit Founder approval).

## 2. Canonical Data Contracts (`studio/contracts/`)
- **Input:** Saved `StoryScriptV1` + `AudioTimelineV1` JSON fixtures (`audio_timeline.v1` is master clock).
- **Output:** `DirectorCueSheetV1` (`schemas/director_cue_sheet.v1.schema.json`) + compiled `SceneGraphV1` (`schemas/scene_graph.v1.schema.json`) enforcing:
  - `3–6` persistent visual proof stages × `14–22` directed micro-beats (`mean 1.5–2.8s`, `micro_beat_cv >= 0.35`, `max_static_ms <= 1800`),
  - `-33ms` (`-1 frame @ 30fps`) psychoacoustic visual anticipation, `40ms` loop seam, and 6D Entropy similarity `<= 0.35`.

## 3. Isolated Local Test Command
```bash
python3 -m unittest tests.test_contracts tests.test_repo_discipline -v
```
