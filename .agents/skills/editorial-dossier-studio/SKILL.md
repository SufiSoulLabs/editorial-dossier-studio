---
name: editorial-dossier-studio
description: Standalone, $0/mo, commercial-clean faceless Tactile Swiss-Editorial 2.5D Motion Graphics studio for Exhibit B (v5.4-frozen Zero-Code Grammar of Motion + Hybrid Gouache Props — Monocle x New Yorker x Vox x Bloomberg style). Official Champion benchmark is ep002_v5 (quiet New Yorker physical storytelling); all numeric thresholds live in config/thresholds.json.
---

# `editorial-dossier-studio` — Exhibit B 2.5D Motion Graphics Skill (`v5.4-frozen`)

## Visual Craft Constitution & Official Champion Benchmark (`ep002`)
- **Official Visual & Emotional Champion:** **`ep002_v5_master.mp4`** (hero frames in `references/champion_ep002/`). Future episodes MUST chase `ep002`'s quiet *New Yorker* short-film soul — never clean finance explainers like archived `ep005` (logged in `SCARS.md`).
- **Single Source of Truth (`config/thresholds.json`):** Every numeric threshold (`engine_version`, `max_static_hold_s`, `silence_target_dbfs`, `silence_qa_floor_dbfs`, `ocr_min_legible_pct`, `beat_interval_stdev_min_s`, `vmaf_min_mean`, `vmaf_min_p05`, `safe_zone_ig`, `hero_prop_width_pct`, `props_per_episode`, `min_pytest_count`) lives strictly in `config/thresholds.json`. Never hardcode contradicting numbers in docs or scripts.
- **80/20 Palette & Spacious Illustration Craft:** 80% Sunlit Archival Paper (`#F7F3EA` / `#EFE9DC`) + 20% Luminous Prussian-Slate Noir (`#141F33` / `#1E2A42`) with warm brass (`#F2C56B`), `60–70%` frame-width hero matte gouache illustrations, clean 1-line `EXHIBIT B // <PILLAR>` eyebrow (zero `FOLIO`/`EP.XX`/barcode/`SPECIMEN` micro-chrome clutter), `180×180` paper grain, and 12fps paper boil.
- **`v5.4-frozen` Zero-Code 4-Layer Grammar of Motion (`web/actors.js`, `web/actors_cinema.js`, `web/actors_charts.js`, `web/actors_physical.js`, `web/layouts.js`, `web/verbs.js`, `web/camera.js`, `web/kinetic_widgets.js`, `scripts/scene_grammar.py`):**
  1. **11 Reusable Actors:** `gouache_prop` (`60–70%` hero width + live Gold X-Ray), `kinetic_intercut` (full-bleed Noir slam + ghosted X-Ray watermark), `stat_plate` (`editorial_masthead` / `cold_open` / `mutate_beat`), `receipt_card` (`mutate_beat` + `callback_pill`), `chart_plot` (`line | bar | waterfall`), `scale_rig` (spring-drop physics + safe-margin clamp), `stacked_units`, `strip_sequence`, `pull_quote` (`thesis_plaque` 3-beat closer), `hanging_tag`, and `connector_arrow`.
  2. **6 Safe-Zone Layouts (`config/thresholds.json["safe_zone_ig"]`):** `cold_open | solo_center | split_lr | stack_tb | asymmetric_2_1 | timeline_rail` plus `slot: "full"`.
  3. **7 Composable Motion Verbs:** `drop_settle | ink_wipe | stamp_slam | xray_laser_scan | draw_trace | dim_spotlight | ink_annotate`.
  4. **Audio Soul (`scripts/foley_timeline.py`, `scripts/score_engine.py`, `scripts/voice_dsp.py`):** `Qwen3-TTS 1.7B` speaker **Ryan** (`Modal T4`) + `wav2vec2` + 1ms onset snap, 4 distinct `audio_mood.arc` scores + Act-3 coda contrabass drop-out, auto stereo multi-hit Foley + `0.44` climax `sub_boom`/stamp.
  5. **Hybrid Matte Props (`scripts/prop_gen.py`):** `4–6` batched flat-matte gouache cutouts (`768px` native `max_side`) in 1 warm Modal `L40S` call (`Tongyi-MAI/Z-Image-Turbo` + `ZhengPeng7/BiRefNet`), gloss/3D trigger words blocked, 6-episode `prop_archetypes`/`scale_icons` no-repeat in `references/history.jsonl`.
  6. **OLED Noir Encode (`scripts/render_worker.py`):** BT.709 H.264 with `aq-mode=3:aq-strength=0.9`.

## Anti-Ripple Stage Pipeline (`episodes/<id>/`)
```bash
# 0. Offline contract, hygiene, doc-drift & v5.4-frozen tests ($0.00)
.venv/bin/pytest tests/ -q

# 1. Full End-to-End Cloud Run (Stage 0.5 Props + Audio + Render + Carousel + 5 QA Gates)
gh workflow run render_episode.yml -f episode_id=<episode_id> -f carousel=true
```

## 5 Automated QA Gates (`5_qa.json` — Thresholds From `config/thresholds.json`)
1. **Gate 1 — Audio / Voice / Silence:** `faster-whisper` WER, `-14.0 ± 0.5 LUFS`, `LRA 2.8–7.5 LU`, `<= -1.0 dBTP`, twist silence `<= silence_qa_floor_dbfs`, `mfcc_cosine >= 0.94`, `f0_drift <= 18%`.
2. **Gate 2 — DOM + Canvas HUD Safe-Zone:** `max_hud_spill_px == 0` inside `safe_zone_ig`.
3. **Gate 3 — Sync / Pacing / Static-Hold / BT.709:** `1080×1920 @ 30/1 CFR`, `yuv420p`, `bt709`, `beat_interval_stdev_s >= beat_interval_stdev_min_s`, and `max_static_hold_s <= 4.5s`.
4. **Gate 4 — Hostile 3.2 Mbps VMAF & OCR:** `libvmaf >= vmaf_min_mean` (`p05 >= vmaf_min_p05`) + `RapidOCR >= ocr_min_legible_pct` (`95%`).
5. **Gate 5 — Loop, `±6f` Zero-Blank Cut Integrity, Tail & Cover Crops:** Audio loop seam `< -36 dB`, `final_frame_non_blank: true`, `cuts_zero_blank: true`, and `3:4` / `4:5` cover OCR pass.
