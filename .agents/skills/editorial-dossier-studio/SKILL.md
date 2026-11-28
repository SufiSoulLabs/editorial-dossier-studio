---
name: editorial-dossier-studio
description: Standalone, $0/mo, commercial-clean faceless Tactile Swiss-Editorial 2.5D Motion Graphics studio (v5.0 Composable Hybrid Gouache Prop Engine — Monocle x New Yorker x Vox x Bloomberg x Apple Editorial style). Turns an immutable 1_script.json into a 1080x1920 30fps CFR BT.709 Reel/Short, Swiss Cover, and on-demand 6-slide Carousel (~$0.033/video with custom FLUX.1-schnell + BiRefNet matte gouache props and live coral-laser Blueprint X-Ray morphs on Modal free credits).
---

# `editorial-dossier-studio` — Tactile Swiss-Editorial 2.5D Motion Graphics Skill (`v5.0` Locked)

## Visual Craft Constitution (Founder Master Taste Spec)
- **Visual Style:** **Tactile Swiss-Editorial 2.5D Motion Graphics** (*Monocle × The New Yorker × Vox × Bloomberg × Apple Editorial* precision).
  - **80/20 Palette & Lighting:** **80% Sunlit Archival Paper** (`#F7F3EA` Daylight Ivory / `#EFE9DC` Drafting Paper) + **20% Luminous Prussian-Slate Noir** (`#141F33` / `#1E2A42`) with crisp sapphire-slate architectural keylight (`#2D446C`) and warm brass (`#F2C56B`), reserved strictly for twists and climaxes. Zero flat `#000` black; zero muddy yellow-over-navy spotlight smudges.
  - **Print Materiality Over SaaS UI:** Razor-crisp `3px` architectural plates with `1px` hairlines and `3–4px` top accent rules (never `12px` rounded SaaS cards or drop-shadow UI boxes). Unified `180×180` paper-tooth `multiply` grain, 12fps paper boil, archival folio margin hairlines (`y=165`/`1765`), and **matte 2D *New Yorker* gouache/risograph flats with dark charcoal ink outlines and crosshatched shadows** (zero glossy 3D metal, zero stock gradients, zero cartoon sparkles, zero collage clutter).
  - **v5.0 Composable Hybrid Cutout Prop Engine (`Stage 0.5` + `web/ae_props_hybrid.js`):** Declare any episode-specific hero props inside `1_script.json["props"]` (`key`, `subject`, `seed`). `scripts/prop_gen.py` generates all missing props in ONE batched Modal `L40S` boot (`~$0.014` total / `~$0.007`/prop, `$0.00` on SHA-256 cache HIT) using **100% commercial-clean ungated `unsloth/FLUX.1-schnell` (`Apache-2.0`)** + **`ZhengPeng7/BiRefNet` (`MIT`)** + border-sampled edge spill decontamination (zero white halos on `#1E2A42`, zero eaten cream interiors) + bilateral-smoothed **gold Blueprint X-Ray twins** (`<key>_xray.png`).
    - **Prompt Discipline:** Always let `build_house_prompt()` wrap subjects in the locked matte *New Yorker* gouache prefix/suffix; omit metallic/label words and literal animal metaphors (e.g., write `"curved C-shaped inner limbic arch"`, never `"seahorse-shaped"`).
    - **Zero Blind Interior Anchors:** Drive hybrid cutouts via `AEHybridProps.drawHybridProp()` with grounded dual shadows, springs, 4-tap motion trails, **live `0..1` coral-laser Blueprint X-Ray scanline morph (`xraySplit`)**, and **100% bounding-box relative `SPECIMEN` corner brackets**.
  - **Context-Aware Grounded Physics & Typography:** Multi-plane camera parallax (`0.55×` grid → `0.85×` horizon → `1.0×` props → `1.22×` crop marks). Draw `drawStudioHorizon` only for desk-anchored scenes. Bundled offline SIL OFL 1.1 fonts (`Instrument Serif`, `Newsreader`, `IBM Plex Mono`), locked 2-column stat grids, filler-word caption highlight skip, and crisp zero-occlusion wipes.
- **Procedural + Hybrid 2.5D AE Compositor (`web/`):** Dual-layer `1080×1920` Canvas 2D + DOM HUD (`ae_core.js`, `ae_props_hybrid.js`, `ae_props_desk.js`, `ae_props_mech.js`, `stages_ab.js`, `stages_memory.js`, `archetypes.js`, `kinetic_widgets.js`, `grain.js`, `scene.html`, `tokens.css`). Zero Three.js; zero CSS `filter: blur()`.
- **Broadcast Audio SSOT (Single Locked Narrator):** `Qwen3-TTS 1.7B` speaker **Ryan** on Modal instant-boot `T4` (direct Volume load, `snap=False`, `HF_HUB_DISABLE_XET=1`), CTC-exact `wav2vec2-base-960h` (`MIT`) + 1 ms `scipy` onset snapper, local `$0` pure-NumPy/SciPy `score_engine.py` + `voice_dsp.py` + `foley_timeline.py` + `220–280 ms` hard `-120 dBFS` pre-twist silence drop, mastered to `-14.0 ± 0.5 LUFS`, `LRA 4.0–7.5 LU`, `<= -1.0 dBTP`.
- **Budget, Licenses & Hygiene:** `$0/mo` out-of-pocket on Modal free tier (`$30/mo` credits, `$20.00/mo` soft-halt; measured `~$0.033/video` with 2 custom hybrid props + render + 5-gate QA). Strictly `MIT` / `Apache-2.0` / `BSD` / `CC0-1.0` / `SIL OFL 1.1` (zero `FLUX.1-dev`, zero `RMBG` `CC-BY-NC`). AST stage import fence intact, every `.py`/`.js` file `<= 350` lines, One In One Out, and Founder Artifact Gate before publish.

## Anti-Ripple Stage Pipeline (`episodes/<id>/`)
Every stage reads ONLY its predecessor files and stamps SHA-256 input hashes:

```bash
# 0. Offline contract, WCAG, license manifest, AST import-fence & <=350-line tests ($0.00)
.venv/bin/pytest tests/test_contracts.py -v

# 0.5. Generate Hybrid Gouache Props + Gold Blueprint X-Ray twins (Modal L40S, ~$0.014 batched / $0 cache HIT)
modal run scripts/prop_gen.py --script episodes/<episode_id>/1_script.json

# 1. Validate script contract, WPM budget, typed DSL & banned CTAs ($0.00)
.venv/bin/python -m scripts.validate episodes/<episode_id>/1_script.json

# 2. Synthesize Ryan VO (Modal T4) + local $0 score/stereo-Foley/voice-DSP master
.venv/bin/python -m scripts.audio episodes/<episode_id>/1_script.json --gpu T4
.venv/bin/python -m scripts.score_engine episodes/<episode_id>/1_script.json

# 3. Compile deterministic 30fps choreography -> 3_direction.json (Local, <50ms, $0.00)
.venv/bin/python -m scripts.direct episodes/<episode_id>/1_script.json

# 4. Full End-to-End Cloud Run (Stage 0.5 Props + Audio + Render + 5 Automated QA Gates) via GitHub Actions
gh workflow run render_episode.yml -f episode_id=<episode_id> -f carousel=false
# Reuse certified dry Ryan audio ($0.00 TTS GPU):
gh workflow run render_episode.yml -f episode_id=<episode_id> -f reuse_audition_run_id=<run_id> -f carousel=false
```

## 5 Automated QA Gates (`5_qa.json`)
1. **Gate 1 — Audio / Voice / Silence:** `faster-whisper` WER `<= 3.5%` (0.5s tail-padded ASR), `-14.0 ± 0.5 LUFS`, `LRA 4.0–7.5 LU`, `<= -1.0 dBTP`, `-40 dBFS` twist silence, MFCC cosine `>= 0.90`.
2. **Gate 2 — Semantic DOM HUD Safe-Zone:** Chromium `getBoundingClientRect()` audit across 12 frames (`max_hud_spill_px == 0` inside `x ∈ [64, 888]`, `y ∈ [270, 1375]`).
3. **Gate 3 — Sync / Pacing / BT.709:** `1080×1920 @ 30/1 CFR`, `yuv420p`, explicit `bt709` colorprim/transfer/matrix, variable beat pacing.
4. **Gate 4 — Hostile 3.2 Mbps VMAF & OCR:** Static FFmpeg 8.1 `libvmaf` mean `>= 90` (`p05 >= 85`) + `RapidOCR >= 95%` legible frames (`v5.0 ep002` verified: `93.49` VMAF mean, `90.06` p05, `100%` OCR).
5. **Gate 5 — Loop & Cover Crops:** Seamless audio loop seam + episode-agnostic `3:4` IG grid and `4:5` IG feed cover OCR pass.
