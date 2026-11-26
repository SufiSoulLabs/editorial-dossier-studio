---
name: v2-video
description: Sealed skill for Dollar Mechanics v2 Tactile Editorial 2D Video, Cover & 6-Slide Carousel Renderer (scene_graph.v1).
---

# `v2-video` — Tactile 3-Lane Editorial Motion Engine

> Read `AGENTS.md` and `SCARS.md` first. **Zero Three.js in 2D modules**, **static `<audio>` + synchronous `__STUDIO_SEEK__(f)`**, and **zero local Playwright rendering on the 4 GB laptop**.

## 1. Strict Folder Write Fence
- **MAY WRITE ONLY:** `studio/video/`, `web_engine/`, `tests/test_video*.py`
- **NEVER EDIT:** `studio/kernel/`, `studio/audio/`, `studio/direction/`, `studio/guards/`, `studio/contracts/` (without explicit Founder approval).

## 2. Canonical Data Contracts (`studio/contracts/`)
- **Input:** Saved `SceneGraphV1` + `AudioTimelineV1` JSON fixtures.
- **Output:** Deterministic `1080×1920 @ 30.000 fps` CFR `bt709` `yuv420p` `+faststart` MP4, Swiss Cover (`x:[64..888], y:[260..1440]`), and 6-slide `1080×1350` Carousel PNGs obeying:
  - 3 strict non-overlapping vertical lanes (`x:[64..888]`): Headline `y:[260..440]`, Proof Stage `y:[460..1220]`, Captions `y:[1240..1390]`,
  - Tabular numerals (`tabular-nums`), WCAG AAA `>= 7.0:1`, Gate 5 hostile `3.2 Mbps` VMAF `>= 88` / SSIM `>= 0.94`.

## 3. Isolated Local Test Command
```bash
python3 -m unittest tests.test_contracts tests.test_repo_discipline -v
```
