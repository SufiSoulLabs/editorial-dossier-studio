# `editorial-dossier-studio` (`@dollarmechanics` — v5.3.1 Zero-Code Grammar of Motion + Hybrid 2.5D Studio)

100% commercial-clean, `$0/month` out-of-pocket automated faceless **Tactile Swiss-Editorial 2.5D Motion Graphics** studio (*Monocle × The New Yorker × Vox × Bloomberg × Apple Editorial* style, `1080×1920 @ 30.000 fps CFR BT.709`, `~$0.025–$0.033/video` with custom matte gouache hybrid props & live Blueprint X-Ray morphs → `~$2.00/mo` at 60 videos/mo against `$30/mo` Modal free credits).

> Read [AGENTS.md](AGENTS.md), [SCARS.md](SCARS.md), and [references/HANDOFF.md](references/HANDOFF.md) before touching any code. Official visual & emotional Champion benchmark frames: [references/champion_ep002/](references/champion_ep002/). Root docs are locked strictly to 3 files: `README.md`, `AGENTS.md`, `SCARS.md`. Skill entrypoint: [.agents/skills/editorial-dossier-studio/SKILL.md](.agents/skills/editorial-dossier-studio/SKILL.md).

## Anti-Ripple File Pipeline (`episodes/<id>/`)

`1_script.json` → `props/*.png` (Stage 0.5) → `2_vo_dry.wav` + `2_words.json` → `2_audio.wav` → `3_direction.json` → `4_video.mp4` (+ `4_cover.png`, `4_hud_audit.json`, on-demand `--carousel`) → `5_qa.json`

| Stage | Script / Worker | Compute | Key Contract |
| :--- | :--- | :--- | :--- |
| **0. Validate** | `scripts/validate.py` + `scripts/scene_grammar.py` | Local (`$0`) | Schema, zero-code `scene_graph` + `camera_cue` validation, `computed_values` key binding, `references/history.jsonl` mechanical anti-repeat, `<= 10.5s` visual-hold pacing lock, `ep005+` weak conjunction opener ban, `130–170` WPM, single `220–280 ms` pre-twist silence, zero banned CTAs |
| **0.5. Hybrid Props** | `scripts/prop_gen.py` + `web/ae_props_hybrid.js` | Modal `L40S` (`~$0.007–$0.014` batched / `$0.00` cache HIT) | Generates isolated matte *New Yorker* gouache cutouts + gold Blueprint X-Ray twins for `1_script.json["props"]` in 1 GPU boot (`unsloth/FLUX.1-schnell` `Apache-2.0` + `ZhengPeng7/BiRefNet` `MIT` + edge spill decontamination), SHA-256 cached, bbox-relative `SPECIMEN` brackets, live coral-laser X-Ray scanline morph |
| **1. Audio** | `scripts/audio.py` + `modal_app.py` + `scripts/align_onset.py` + `scripts/score_engine.py` + `scripts/voice_dsp.py` + `scripts/foley_timeline.py` | Modal `T4` (`~$0.005`, locked `Qwen3-TTS Ryan`, direct Volume) + local `$0` score/DSP | Continuous VO + CTC-exact loop split, MIT `wav2vec2-base-960h` + 1 ms onset snapper, Broadcast Voice Clarity Strip, 3-Act CC0 Felt Piano + VSCO2 CE Contrabass + Act-2 clockwork pulse + 16 CC0 multi-hit stereo Foley WAVs (`-14.0 LUFS`, `LRA 2.8–7.5 LU`, `<= -1.0 dBTP`, `-120 dBFS` twist silence) |
| **2. Direct** | `scripts/direct.py` + `scripts/scene_grammar.py` | Local (`<50ms`, `$0`) | Deterministic `30.000 fps` frame plan, `{computed_values}` interpolation, `camera_cue` & verb→Foley compilation, `-1f` anticipation, `art_seed` variance, 2026 3-lane HUD safe boxes (`x ∈ [64, 888]`, `y ∈ [270, 1375]`) |
| **3. Render** | `scripts/render.py` + `scripts/render_worker.py` + `web/` | Modal `4-CPU` (`~$0.015/run`) | **v5.3.1 4-Layer Zero-Code Grammar of Motion** (`web/actors.js`, `web/actors_charts.js`, `web/actors_physical.js`, `web/layouts.js`, `web/verbs.js`, `web/camera.js`): 10 reusable actors (incl. `stacked_units`, crosshatched `strip_sequence` archival slips, cupped brass `scale_rig` pan objects, frameless `editorial_masthead` & 3-col climax breakdown), `<= 4` macro-act rail, `>= 22px` mobile sub-label floor, 7 motion verbs (incl. live red-ink `ink_annotate`), Lane-2 clipped `camera_cue` documentary zoom, cut-straddling atomic wipes `[cut - 5f, cut + 7f]`, 4 Playwright tabs → JPEG 97 MJPEG pipe → BT.709 H.264 + DOM & Canvas `4_hud_audit.json` |
| **4. QA** | `scripts/qa.py` + `scripts/qa_engine.py` + `scripts/ffmpeg_metrics.py` | Modal `4-CPU` (`~$0.005/run`) | 5 automated gates: `faster-whisper` WER + `ebur128`, `0 px` DOM + Canvas HUD safe-zone, `30fps CFR BT.709`, hostile 3.2 Mbps `libvmaf >= 90` + `RapidOCR >= 95%`, loop seam + **`final_frame_non_blank`** + **`±6f` zero-blank cut audit** + episode-agnostic `3:4`/`4:5` cover OCR |

## Quickstart

```bash
# Offline contract, hygiene locks, v5.3.1 grammar & anti-repeat tests (zero Modal credits)
pytest tests/ -v

# Render any zero-code episode + 6-slide IG carousel + All 5 Automated QA Gates
gh workflow run render_episode.yml -f episode_id=ep004_car_loan_84_month_trap -f carousel=true
```
