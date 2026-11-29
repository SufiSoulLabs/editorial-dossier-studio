---
name: editorial-dossier-studio
description: Standalone, $0/mo, commercial-clean faceless Tactile Swiss-Editorial 2.5D Motion Graphics studio (v5.3.1 Zero-Code Grammar of Motion + Composable Hybrid Gouache Props — Monocle x New Yorker x Vox x Bloomberg x Apple Editorial style). Official Champion visual benchmark is ep002_v5 (quiet New Yorker physical storytelling). Turns an immutable 1_script.json into a 1080x1920 30fps CFR BT.709 Reel/Short, Swiss Cover, and 6-slide Carousel with zero per-episode JS (~$0.025-$0.033/video on Modal free credits).
---

# `editorial-dossier-studio` — Tactile Swiss-Editorial 2.5D Motion Graphics Skill (`v5.3.1` Locked)

## Visual Craft Constitution & Official Champion Benchmark (`ep002`)
- **Official Visual & Emotional Champion:** **`ep002_v5_master.mp4`** (reference hero frames saved in `references/champion_ep002/`). Future episodes MUST chase `ep002`'s quiet *New Yorker* short-film soul — leading with rich organic physical storytelling metaphors (spinning reel, illustrated Polaroids, organic matte gouache cutouts, quiet spacious Noir intercuts, real objects on brass scale pans) rather than crowding 70% of frames with dollar boxes and spreadsheets.
- **80/20 Palette & Print Materiality:** **80% Sunlit Archival Paper** (`#F7F3EA` / `#EFE9DC`) + **20% Luminous Prussian-Slate Noir** (`#141F33` / `#1E2A42`) with sapphire-slate keylight and warm brass (`#F2C56B`), rotating opening polarity (`Daylight-first` vs `Noir-first`). Frameless `82–108px` `Instrument Serif` mastheads + thesis ribbons at `0:00`, top-third KPI anchors (`y ∈ [385, 565]`), `<= 4` macro-act progress rail, `>= 22px` mobile sub-label floor, `3px` architectural plates, `180×180` paper-tooth `multiply` grain, and 12fps paper boil.
- **v5.3.1 Zero-Code 4-Layer Grammar of Motion (`web/actors.js`, `web/actors_charts.js`, `web/actors_physical.js`, `web/layouts.js`, `web/verbs.js`, `web/camera.js`, `scripts/scene_grammar.py`):**
  1. **10 Reusable Actors:** `gouache_prop` (matte cutout + live coral-laser Gold X-Ray + breathing bob), `stat_plate` (`editorial_masthead` / frameless / full-stage climax + 3-col breakdown + live count-up + angled stamp), `receipt_card` (centered `<= 600px` + beat-by-beat rows), `chart_plot` (`line | bar | waterfall`), `scale_rig` (cupped brass pans holding real physical icons or `gouache_prop` cutouts), `stacked_units` (`bills | coins | boxes | bars`), `strip_sequence` (crosshatched archival slips with L-crop marks & stamped seals), `pull_quote`, `hanging_tag`, and `connector_arrow`.
  2. **5 Safe-Zone Layouts (`x ∈ [64, 888]`, `y ∈ [378, 1206]`):** `solo_center | split_lr | stack_tb | asymmetric_2_1 | timeline_rail` with `14f` auto-glide centering and DOM + Canvas `ctx.measureText()` HUD audit.
  3. **7 Composable Motion Verbs:** `drop_settle | ink_wipe | stamp_slam | xray_laser_scan | draw_trace | dim_spotlight | ink_annotate` (live multi-mark red grease-pencil `circle | strikethrough | underline` + auto `pen_underline` stereo Foley).
  4. **Atomic Desk Camera & Cut Integrity:** Cut-straddling atomic wipes `[cut - 5f, cut + 7f]`, outgoing actors clamped alive `>= cut`, incoming stage-opening actors pre-staged `+6f`, Lane-2 strictly clipped `camera_cue` documentary zoom (`<= 1.18×`, `0 px` HUD spill).
  5. **Mechanical Guardrails:** `references/history.jsonl` anti-repeat (vs previous 2 episodes), `computed_values` key binding, `<= 10.5s` visual-state hold pacing lock, and `ep005+` weak conjunction opener ban (`So/And/But/Or/Well`).
- **v5.0 Hybrid Gouache Props (`Stage 0.5`):** Ungated `unsloth/FLUX.1-schnell` (`Apache-2.0`) + `ZhengPeng7/BiRefNet` (`MIT`) + edge decontamination + gold X-Ray twins, SHA-256 cached (`~$0.007–$0.014` batched / `$0.00` cache HIT).
- **Broadcast Audio SSOT:** `Qwen3-TTS 1.7B` speaker **Ryan** on Modal `T4` (direct Volume load, `snap=False`), MIT `wav2vec2-base-960h` + 1 ms onset snapper, local `$0` score/DSP/stereo-Foley (`-14.0 LUFS`, `LRA 2.8–7.5 LU`, `<= -1.0 dBTP`, `-120 dBFS` twist silence).
- **Hygiene & Budget:** `$0/mo` out-of-pocket (`~$0.025–$0.033/video` against `$30/mo` Modal free credits, `$20` soft-halt), strictly MIT/Apache-2.0/BSD/CC0/SIL OFL, active `.githooks/pre-commit`, 6-stage AST import fence, every `.py`/`.js` file `<= 350` lines, Founder Artifact Gate before publish.

## Anti-Ripple Stage Pipeline (`episodes/<id>/`)
```bash
# 0. Offline contract, hygiene locks, v5.3.1 grammar, pacing & opener tests ($0.00)
.venv/bin/pytest tests/ -v

# 1. Full End-to-End Cloud Run (Stage 0.5 Props + Audio + Render + Carousel + 5 QA Gates)
gh workflow run render_episode.yml -f episode_id=<episode_id> -f carousel=true
```

## 5 Automated QA Gates (`5_qa.json`)
1. **Gate 1 — Audio / Voice / Silence:** `faster-whisper` WER `<= 3.5%`, `-14.0 ± 0.5 LUFS`, `LRA 2.8–7.5 LU`, `<= -1.0 dBTP`, `-48 dBFS` twist silence, `mfcc_cosine >= 0.94`, `f0_drift <= 18%`.
2. **Gate 2 — DOM + Canvas HUD Safe-Zone:** `max_hud_spill_px == 0` inside `x ∈ [64, 888]`, `y ∈ [270, 1375]`.
3. **Gate 3 — Sync / Pacing / BT.709:** `1080×1920 @ 30/1 CFR`, `yuv420p`, `bt709`, `beat_interval_stdev_s >= 0.50`.
4. **Gate 4 — Hostile 3.2 Mbps VMAF & OCR:** `libvmaf >= 90` (`p05 >= 84`) + `RapidOCR >= 85%`.
5. **Gate 5 — Loop, `±6f` Zero-Blank Cut Integrity, Tail & Cover Crops:** Audio loop seam `< -36 dB`, `final_frame_non_blank: true`, **`cuts_zero_blank: true` (`±6f` around EVERY stage cut, `stage_std >= 12.0`)**, and `3:4` / `4:5` cover OCR pass.
