---
name: editorial-dossier-studio
description: Standalone, $0/mo, commercial-clean faceless Tactile Swiss-Editorial 2.5D Motion Graphics studio (v5.2 Zero-Code 4-Layer Grammar of Motion + Composable Hybrid Gouache Prop Engine — Monocle x New Yorker x Vox x Bloomberg x Apple Editorial style). Turns an immutable 1_script.json into a 1080x1920 30fps CFR BT.709 Reel/Short, Swiss Cover, and on-demand 6-slide Carousel with zero per-episode JS (~$0.033/video with custom FLUX.1-schnell + BiRefNet matte gouache props and live coral-laser Blueprint X-Ray morphs on Modal free credits).
---

# `editorial-dossier-studio` — Tactile Swiss-Editorial 2.5D Motion Graphics Skill (`v5.2` Locked)

## Visual Craft Constitution (Founder Master Taste Spec)
- **Visual Style:** **Tactile Swiss-Editorial 2.5D Motion Graphics** (*Monocle × The New Yorker × Vox × Bloomberg × Apple Editorial* precision).
  - **80/20 Palette & Lighting:** **80% Sunlit Archival Paper** (`#F7F3EA` Daylight Ivory / `#EFE9DC` Drafting Paper) + **20% Luminous Prussian-Slate Noir** (`#141F33` / `#1E2A42`) with crisp sapphire-slate architectural keylight (`#2D446C`) and warm brass (`#F2C56B`), rotating opening polarity (`Daylight-first` vs `Noir-first`). Zero flat `#000` black; zero muddy yellow-over-navy spotlight smudges.
  - **Frameless Editorial Display + Print Materiality:** Openers, headers, climaxes, and closers breathe directly on open paper/slate (`framed: false` + `Instrument Serif` display), balanced with razor-crisp `3px` architectural plates (`1px` hairlines, `3–4px` top rules, snug card heights with zero hollow bottom void, true typographic `→`). Unified `180×180` paper-tooth `multiply` grain, 12fps paper boil, archival folio margin hairlines (`y=165`/`1765`), and **matte 2D *New Yorker* gouache/risograph flats with dark charcoal ink outlines and crosshatched shadows**.
  - **v5.2 Zero-Code 4-Layer Grammar of Motion (`web/actors.js`, `web/actors_charts.js`, `web/layouts.js`, `web/verbs.js`, `web/camera.js`, `scripts/scene_grammar.py`):**
    1. **8 Reusable Actors:** `gouache_prop` (matte cutout + live coral-laser Gold X-Ray + breathing bob), `stat_plate` (frameless or framed + full-stage climax shockwave/splatter + live numeric count-up + angled ink stamp), `receipt_card` (snug height + beat-by-beat row reveals), `chart_plot` (`line | bar | waterfall` with beat-by-beat bar reveals + pulsing crimson radar highlight), `scale_rig`, `pull_quote`, `hanging_tag`, and `connector_arrow`.
    2. **5 Safe-Zone Spatial Layouts (`x ∈ [64, 888]`, `y ∈ [378, 1206]`):** `solo_center | split_lr | stack_tb | asymmetric_2_1 | timeline_rail`, with automatic center-to-left `14f` AE glide when a companion actor enters later (zero blank halves), audited via BOTH DOM `getBoundingClientRect()` and Canvas `ctx.measureText()`.
    3. **6 Composable Motion Verbs:** `drop_settle | ink_wipe | stamp_slam | xray_laser_scan | draw_trace | dim_spotlight` composable in `parallel` or `sequence`, automatically triggering matched CC0 stereo Foley.
    4. **Continuous Drafting Desk Camera:** Shared world coordinates with `cold_open | pan | dolly | zoom_detail | crimson_slash | paper_pull | hard_ink_cut`.
    5. **Mechanical Anti-Repeat & Data Integrity:** `references/history.jsonl` + `scripts/scene_grammar.py` reject any episode reusing the opener layout+camera, closer layout, or `> 50%` of the `(layout, primary_actor)` sequence of the previous 2 episodes; all displayed metrics bind strictly to verified `computed_values` keys; Lane-3 captions convert spoken figures to punchy numerals (`$100K`, `7%`, `$1.07M`, `$769K`, `$1M`, `$282K`) and skip filler words (`the`, `a`, `that`, `you`, `your`, `why`, `so`, etc.).
  - **v5.0 Composable Hybrid Cutout Prop Engine (`Stage 0.5` + `web/ae_props_hybrid.js`):** Declare any episode-specific hero props inside `1_script.json["props"]` (`key`, `subject`, `seed`). `scripts/prop_gen.py` generates all missing props in ONE batched Modal `L40S` boot (`~$0.014` total / `$0.00` on SHA-256 cache HIT) using **100% commercial-clean ungated `unsloth/FLUX.1-schnell` (`Apache-2.0`)** + **`ZhengPeng7/BiRefNet` (`MIT`)** + border-sampled edge spill decontamination + bilateral-smoothed **gold Blueprint X-Ray twins** (`<key>_xray.png`).
    - **Prompt Discipline:** Always let `build_house_prompt()` wrap subjects in the locked matte *New Yorker* gouache prefix/suffix; omit metallic/label words and literal animal metaphors.
- **Broadcast Audio SSOT (Single Locked Narrator):** `Qwen3-TTS 1.7B` speaker **Ryan** on Modal instant-boot `T4` (direct Volume load, `snap=False`, `HF_HUB_DISABLE_XET=1`), CTC-exact `wav2vec2-base-960h` (`MIT`) + 1 ms `scipy` onset snapper, local `$0` pure-NumPy/SciPy `score_engine.py` + `voice_dsp.py` + `foley_timeline.py` + `220–280 ms` hard `-120 dBFS` pre-twist silence drop, mastered to `-14.0 ± 0.5 LUFS`, `LRA 2.8–7.5 LU`, `<= -1.0 dBTP`.
- **Budget, Licenses & Hygiene:** `$0/mo` out-of-pocket on Modal free tier (`$30/mo` credits, `$20.00/mo` soft-halt; measured `~$0.033/video` with 2 custom hybrid props + render + 5-gate QA). Strictly `MIT` / `Apache-2.0` / `BSD` / `CC0-1.0` / `SIL OFL 1.1` (zero `FLUX.1-dev`, zero `RMBG` `CC-BY-NC`). Active `.githooks/pre-commit` + 6-stage AST import fence, every `.py`/`.js` file `<= 350` lines, One In One Out, and Founder Artifact Gate before publish.

## Anti-Ripple Stage Pipeline (`episodes/<id>/`)
Every stage reads ONLY its predecessor files and stamps SHA-256 input hashes:

```bash
# 0. Offline contract, hygiene locks, v5.2 grammar & anti-repeat tests ($0.00)
.venv/bin/pytest tests/ -v

# 0.5. Generate Hybrid Gouache Props + Gold Blueprint X-Ray twins (Modal L40S, ~$0.014 batched / $0 cache HIT)
modal run scripts/prop_gen.py --script episodes/<episode_id>/1_script.json

# 1. Validate script contract, computed_values bindings, anti-repeat, WPM & banned CTAs ($0.00)
.venv/bin/python -m scripts.validate episodes/<episode_id>/1_script.json

# 2. Synthesize Ryan VO (Modal T4) + local $0 score/stereo-Foley/voice-DSP master
.venv/bin/python -m scripts.audio episodes/<episode_id>/1_script.json --gpu T4
.venv/bin/python -m scripts.score_engine episodes/<episode_id>/1_script.json

# 3. Compile deterministic 30fps choreography + verb Foley -> 3_direction.json (Local, <50ms, $0.00)
.venv/bin/python -m scripts.direct episodes/<episode_id>/1_script.json

# 4. Full End-to-End Cloud Run (Stage 0.5 Props + Audio + Render + 5 Automated QA Gates) via GitHub Actions
gh workflow run render_episode.yml -f episode_id=<episode_id> -f carousel=false
```

## 5 Automated QA Gates (`5_qa.json`)
1. **Gate 1 — Audio / Voice / Silence:** `faster-whisper` WER `<= 3.5%` (0.5s tail-padded ASR), `-14.0 ± 0.5 LUFS`, `LRA 2.8–7.5 LU`, `<= -1.0 dBTP`, `-40 dBFS` twist silence, MFCC cosine `>= 0.90`.
2. **Gate 2 — DOM + Canvas HUD Safe-Zone:** Chromium `getBoundingClientRect()` + Canvas `ctx.measureText()` audit across 12 frames (`max_hud_spill_px == 0` inside `x ∈ [64, 888]`, `y ∈ [270, 1375]`).
3. **Gate 3 — Sync / Pacing / BT.709:** `1080×1920 @ 30/1 CFR`, `yuv420p`, explicit `bt709` colorprim/transfer/matrix, variable beat pacing.
4. **Gate 4 — Hostile 3.2 Mbps VMAF & OCR:** Static FFmpeg 8.1 `libvmaf` mean `>= 90` (`p05 >= 85`) + `RapidOCR >= 95%` legible frames (`v5.2 ep003` verified: `93.20` VMAF mean, `90.60` p05, `100%` OCR).
5. **Gate 5 — Loop, Non-Blank Tail & Cover Crops:** Seamless audio loop seam (`< -36 dB`), **`final_frame_non_blank`** guard at `-sseof -0.15` (`stage_std >= 12.0` + non-empty `RapidOCR`), and episode-agnostic `3:4` IG grid / `4:5` IG feed cover OCR pass.
