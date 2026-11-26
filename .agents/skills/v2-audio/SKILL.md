---
name: v2-audio
description: Sealed skill for Dollar Mechanics v2 Cinema Audio & Modal GPU Voice/Score Workers (audio_timeline.v1).
---

# `v2-audio` — Single-Engine Voice, Alignment, Score & Foley Module

> Read `AGENTS.md` and `SCARS.md` first. Obey the 4 GB Laptop Law (zero local TTS/ML execution) and Simplicity Law (`<= 300` lines/file, delete bakeoff losers immediately).

## 1. Strict Folder Write Fence
- **MAY WRITE ONLY:** `studio/audio/`, `cloud/`, `tests/test_finmath_and_bakeoff.py`
- **NEVER EDIT:** `studio/kernel/`, `studio/video/`, `studio/direction/`, `studio/guards/`, `studio/contracts/` (without explicit Founder approval).

## 2. Canonical Data Contracts (`studio/contracts/`)
- **Input:** Saved Step 1 file `episodes/<id>/1_story.json` (`StoryScriptV1`) — NEVER import `studio.episodes` or `studio.kernel`.
- **Output:** `episodes/<id>/2_audio.wav` + `episodes/<id>/2_words.json` (`AudioTimelineV1`, `schemas/audio_timeline.v1.schema.json`) enforcing:
  - Strictly **1 unified `voice_engine`** per episode (`voice_splicing_allowed = false`),
  - `48,000 Hz` master clock, `-14.0 ± 0.5 LUFS`, `<= -1.0 dBTP`, `LRA 4.0–7.5 LU`,
  - Faster-Whisper Gate 2: `wer_global <= 1.5%`, **`wer_numeric == 0.0%`**,
  - `acestep_*` stems generated strictly on Modal **L4 `torch.bfloat16`** + `cc0_*` Foley only.

## 3. Isolated Local Test Command
```bash
python3 -m compileall -q studio/audio cloud
python3 -m unittest tests.test_contracts tests.test_finmath_and_bakeoff tests.test_repo_discipline -v
```
