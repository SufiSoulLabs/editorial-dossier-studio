# `editorial-dossier-studio` (`@dollarmechanics` — v5.2 Zero-Code Grammar of Motion + Hybrid 2.5D Studio)

100% commercial-clean, `$0/month` out-of-pocket automated faceless **Tactile Swiss-Editorial 2.5D Motion Graphics** studio (*Monocle × The New Yorker × Vox × Bloomberg × Apple Editorial* style, `1080×1920 @ 30.000 fps CFR BT.709`, `~$0.033/video` with custom matte gouache hybrid props & live Blueprint X-Ray morphs → `~$2.00/mo` at 60 videos/mo against `$30/mo` Modal free credits).

> Read [AGENTS.md](AGENTS.md) and [SCARS.md](SCARS.md) before touching any code. Root docs are locked strictly to 3 files: `README.md`, `AGENTS.md`, `SCARS.md`. Skill entrypoint: [.agents/skills/editorial-dossier-studio/SKILL.md](.agents/skills/editorial-dossier-studio/SKILL.md).

## Anti-Ripple File Pipeline (`episodes/<id>/`)

`1_script.json` → `props/*.png` (Stage 0.5) → `2_vo_dry.wav` + `2_words.json` → `2_audio.wav` → `3_direction.json` → `4_video.mp4` (+ `4_cover.png`, `4_hud_audit.json`, on-demand `--carousel`) → `5_qa.json`

| Stage | Script / Worker | Compute | Key Contract |
| :--- | :--- | :--- | :--- |
| **0. Validate** | `scripts/validate.py` + `scripts/scene_grammar.py` | Local (`$0`) | Schema, typed DSL + zero-code `scene_graph` validation, `computed_values` key binding (zero unverified raw metrics), `references/history.jsonl` mechanical anti-repeat (vs previous 2 episodes), `130–170` WPM, single `220–280 ms` pre-twist silence, zero banned CTAs |
| **0.5. Hybrid Props** | `scripts/prop_gen.py` + `web/ae_props_hybrid.js` | Modal `L40S` (`~$0.014` batched / `$0.00` cache HIT) | Generates isolated matte *New Yorker* gouache cutouts + gold Blueprint X-Ray twins for `1_script.json["props"]` in 1 GPU boot (`unsloth/FLUX.1-schnell` `Apache-2.0` + `ZhengPeng7/BiRefNet` `MIT` + edge spill decontamination), SHA-256 cached, bbox-relative `SPECIMEN` brackets, live coral-laser X-Ray scanline morph |
| **1. Audio** | `scripts/audio.py` + `modal_app.py` + `scripts/align_onset.py` + `scripts/score_engine.py` + `scripts/voice_dsp.py` + `scripts/foley_timeline.py` | Modal `T4` (`~$0.005`, locked `Qwen3-TTS Ryan`, direct Volume) + local `$0` score/DSP | Continuous VO + CTC-exact loop split, MIT `wav2vec2-base-960h` + 1 ms onset snapper, Broadcast Voice Clarity Strip, 3-Act CC0 Felt Piano + VSCO2 CE Contrabass + Act-2 clockwork pulse + 16 CC0 multi-hit stereo Foley WAVs (`-14.0 LUFS`, `LRA 2.8–7.5 LU`, `<= -1.0 dBTP`, `-120 dBFS` twist silence) |
| **2. Direct** | `scripts/direct.py` + `scripts/scene_grammar.py` | Local (`<50ms`, `$0`) | Deterministic `30.000 fps` frame plan, `{computed_values}` interpolation, verb→Foley compilation, `-1f` anticipation, `art_seed` variance, 2026 3-lane HUD safe boxes (`x ∈ [64, 888]`, `y ∈ [270, 1375]`) |
| **3. Render** | `scripts/render.py` + `scripts/render_worker.py` + `web/` | Modal `4-CPU` (`~$0.015/run`) | **v5.2 4-Layer Zero-Code Grammar of Motion** (`web/actors.js`, `web/actors_charts.js`, `web/layouts.js`, `web/verbs.js`, `web/camera.js`): 8 reusable actors (`gouache_prop`, `stat_plate`, `receipt_card`, `chart_plot`, `scale_rig`, `pull_quote`, `hanging_tag`, `connector_arrow`), 5 safe-zone layouts with auto-glide centering, 6 composable motion verbs, frameless editorial display, full-stage climax slam + live count-up, continuous drafting desk camera (`pan \| dolly \| zoom_detail \| crimson_slash \| paper_pull \| hard_ink_cut`), numeric captions, 4 Playwright tabs → JPEG 97 MJPEG pipe → BT.709 H.264 + DOM & Canvas `ctx.measureText()` `4_hud_audit.json` |
| **4. QA** | `scripts/qa.py` + `scripts/qa_engine.py` | Modal `4-CPU` (`~$0.005/run`) | 5 automated gates: `faster-whisper` WER + `ebur128`, `0 px` DOM + Canvas HUD safe-zone, `30fps CFR BT.709`, hostile 3.2 Mbps `libvmaf >= 90` + `RapidOCR >= 95%`, loop seam + **`final_frame_non_blank`** tail guard + episode-agnostic `3:4`/`4:5` cover OCR |

## Quickstart

```bash
# Offline contract, hygiene locks, v5.2 grammar & anti-repeat tests (zero Modal credits)
pytest tests/ -v

# Render any zero-code episode (Stage 0.5 Props + Audio + Render + 5 Automated QA Gates)
gh workflow run render_episode.yml -f episode_id=ep003_401k_fee_erosion -f carousel=false
```
