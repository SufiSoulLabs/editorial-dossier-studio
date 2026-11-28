---
name: editorial-dossier-studio
description: Standalone, $0/mo, commercial-clean faceless Tactile Swiss-Editorial 2.5D Motion Graphics studio (Monocle x New Yorker x Vox x Bloomberg x Apple Editorial style). Turns an immutable 1_script.json into a 1080x1920 30fps CFR BT.709 Reel/Short, Swiss Cover, and on-demand 6-slide Carousel (~$0.020/video on Modal free credits -> $1.20/mo at 60 videos/mo).
---

# `editorial-dossier-studio` — Tactile Swiss-Editorial 2.5D Motion Graphics Skill (`v4.4` Locked)

## Visual Craft Constitution (Founder Master Taste Spec)
- **Visual Style:** **Tactile Swiss-Editorial 2.5D Motion Graphics** (*Monocle × The New Yorker × Vox × Bloomberg × Apple Editorial* precision).
  - **80/20 Palette & Lighting:** **80% Sunlit Archival Paper** (`#F7F3EA` Daylight Ivory / `#EFE9DC` Drafting Paper) + **20% Luminous Prussian-Slate Noir** (`#141F33` / `#1E2A42`) with crisp sapphire-slate architectural keylight (`#2D446C`) and warm brass (`#F2C56B`), reserved strictly for twists and climaxes. Zero flat `#000` black; zero muddy yellow-over-navy spotlight smudges.
  - **Print Materiality Over SaaS UI:** Razor-crisp `3px` architectural plates with `1px` hairlines and `3–4px` top accent rules (never `12px` rounded SaaS cards or drop-shadow UI boxes). Unified `180×180` paper-tooth `multiply` grain, 12fps paper boil, archival folio margin hairlines (`y=165`/`1765`), and **matte 3-tone gouache/risograph flats with ink contours and crosshatched shadows** (zero glossy stock-vector gradients, zero cartoon sparkles, zero collage clutter).
  - **Context-Aware Grounded Physics:** Multi-plane camera parallax (`0.55×` grid → `0.85×` horizon → `1.0×` articulated props → `1.22×` foreground crop marks). Draw `drawStudioHorizon` **only** for desk-anchored scenes (never under floating wall-mounted elements). Every movement must obey truthful physical & mathematical logic (heavier pan sits lower, live height-delta measurement, tactile paper folds, Blueprint X-Ray receipts on slate bridges, itemized audit ledgers filling climax holds).
  - **Swiss Typography & Zero-Occlusion Transitions:** Bundled offline SIL OFL 1.1 fonts (`Instrument Serif` monumental display `-0.02em` with zero orphan wraps, `Newsreader` frameless editorial captions with `3px` chamfered highlight blocks, `IBM Plex Mono` tabular numerals & hairline-ruled `FOLIO 01 / 04` masthead). Locked 2-column stat grids (zero layout jumps) and contrast-safe wipes (warm paper-vellum + crimson ribbon on Daylight→Daylight cuts so `#lane-1` masthead and captions hold `>= 11:1` WCAG contrast on 100% of frames).
- **Procedural 2.5D AE Compositor (`web/`):** Dual-layer `1080×1920` Canvas 2D + DOM HUD (`ae_core.js`, `ae_props_desk.js`, `ae_props_mech.js`, `stages_ab.js`, `archetypes.js`, `kinetic_widgets.js`, `grain.js`, `scene.html`, `tokens.css` — plus episode-specific prop/stage modules like `ae_props_memory.js` / `stages_memory.js`). Zero Three.js; zero CSS `filter: blur()`.
- **Mobile UX & Retention Layer:** `0.0–1.8s` silent-scroll contradiction hook, 4-segment Zeigarnik story-arc header (`01..04`), frameless editorial captions with smart numeric formatting (`"fourteen-twenty"` → `"$1,420"`, `"forty percent"` → `"40%"`), and `0 px` semantic DOM HUD safe-zone audit (`x ∈ [64, 888]`, `y ∈ [270, 1375]`).
- **Broadcast Audio SSOT (Single Locked Narrator):** `Qwen3-TTS 1.7B` speaker **Ryan** on Modal instant-boot `T4` (direct Volume load, `snap=False`, `HF_HUB_DISABLE_XET=1`), CTC-exact `wav2vec2-base-960h` (MIT) + 1 ms `scipy` onset snapper, local `$0` pure-NumPy/SciPy `score_engine.py` + `voice_dsp.py` (`85 Hz` HPF + `+2.2 dB @ 3.2 kHz` phone clarity + gentle optical leveler + Act-2 clockwork pulse) + `foley_timeline.py` (16 CC0 procedural WAVs with visual-synced multi-hit stereo panning, transition whooshes, and sub-bass twist boom) + `220–280 ms` hard `-120 dBFS` pre-twist silence drop, mastered to `-14.0 ± 0.5 LUFS`, `LRA 4.0–7.5 LU`, `<= -1.0 dBTP`.
- **Budget, Licenses & Hygiene:** `$0/mo` out-of-pocket on Modal free tier (`$30/mo` credits, `$20.00/mo` soft-halt; measured `~$0.020/video` full run / `$0.015` render+QA → `$1.20/mo` at 60 videos/mo). Strictly `MIT` / `Apache-2.0` / `BSD` / `CC0-1.0` / `SIL OFL 1.1`. AST stage import fence (`audio.py`, `score_engine.py`, `direct.py`, `render.py`, `qa.py` never cross-import), every `.py`/`.js` file `<= 350` lines, One In One Out, and Founder Artifact Gate before publish.

## Anti-Ripple Stage Pipeline (`episodes/<id>/`)
Every stage reads ONLY its predecessor files and stamps SHA-256 input hashes:

```bash
# 0. Offline contract, WCAG, license manifest, AST import-fence & <=350-line tests ($0.00)
.venv/bin/pytest tests/test_contracts.py -v

# 1. Validate script contract, WPM budget, typed DSL & banned CTAs ($0.00)
.venv/bin/python -m scripts.validate episodes/<episode_id>/1_script.json

# 2. Synthesize Ryan VO (Modal T4) + local $0 score/stereo-Foley/voice-DSP master
.venv/bin/python -m scripts.audio episodes/<episode_id>/1_script.json --gpu T4
.venv/bin/python -m scripts.score_engine episodes/<episode_id>/1_script.json

# 3. Compile deterministic 30fps choreography -> 3_direction.json (Local, <50ms, $0.00)
.venv/bin/python -m scripts.direct episodes/<episode_id>/1_script.json

# 4. Cloud Render (Modal 4-CPU JPEG 97 -> MJPEG BT.709 pipe) + 5 Automated QA Gates via GitHub Actions
gh workflow run render_episode.yml -f episode_id=<episode_id> -f carousel=false
# Reuse certified dry Ryan audio ($0.00 GPU):
gh workflow run render_episode.yml -f episode_id=<episode_id> -f reuse_audition_run_id=<run_id> -f carousel=false
```

## 5 Automated QA Gates (`5_qa.json`)
1. **Gate 1 — Audio / Voice / Silence:** `faster-whisper` WER `<= 3.5%` (0.5s tail-padded ASR), `-14.0 ± 0.5 LUFS`, `LRA 4.0–7.5 LU`, `<= -1.0 dBTP`, `-40 dBFS` twist silence, MFCC cosine `>= 0.90`.
2. **Gate 2 — Semantic DOM HUD Safe-Zone:** Chromium `getBoundingClientRect()` audit across 12 frames (`max_hud_spill_px == 0` inside `x ∈ [64, 888]`, `y ∈ [270, 1375]`).
3. **Gate 3 — Sync / Pacing / BT.709:** `1080×1920 @ 30/1 CFR`, `yuv420p`, explicit `bt709` colorprim/transfer/matrix, variable beat pacing.
4. **Gate 4 — Hostile 3.2 Mbps VMAF & OCR:** Static FFmpeg 8.1 `libvmaf` mean `>= 90` (`p05 >= 85`) + `RapidOCR >= 95%` legible frames (`v4.4` verified: `93.29` VMAF, `100%` OCR).
5. **Gate 5 — Loop & Cover Crops:** Seamless audio loop seam + episode-agnostic `3:4` IG grid and `4:5` IG feed cover OCR pass.
