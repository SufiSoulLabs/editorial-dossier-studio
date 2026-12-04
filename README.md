# `editorial-dossier-studio` (**Exhibit B** — `v5.4-frozen` Zero-Code Grammar of Motion + Hybrid 2.5D Studio)

100% commercial-clean, `$0/month` out-of-pocket automated faceless **Tactile Swiss-Editorial 2.5D Motion Graphics** studio (*Monocle × The New Yorker × Vox × Bloomberg × Apple Editorial* style, `1080×1920 @ 30.000 fps CFR BT.709`, `~$0.03/video` against `$30/mo` Modal free credits).

> Read [AGENTS.md](AGENTS.md), [SCARS.md](SCARS.md), [references/HANDOFF.md](references/HANDOFF.md), and [config/thresholds.json](config/thresholds.json) before touching any code. Official visual & emotional Champion benchmark: [references/champion_ep002/](references/champion_ep002/). Root docs are locked strictly to 3 files: `README.md`, `AGENTS.md`, `SCARS.md`. Skill entrypoint: [.agents/skills/editorial-dossier-studio/SKILL.md](.agents/skills/editorial-dossier-studio/SKILL.md).

## Anti-Ripple File Pipeline (`episodes/<id>/`)

`1_script.json` → `props/*.png` (Stage 0.5) → `2_vo_dry.wav` + `2_words.json` → `2_audio.wav` → `3_direction.json` → `4_video.mp4` (+ `4_cover.png`, `4_hud_audit.json`, on-demand `--carousel`) → `5_qa.json`

| Stage | Script / Worker | Compute | Key Contract (Numeric SSOT: `config/thresholds.json`) |
| :--- | :--- | :--- | :--- |
| **0. Validate** | `scripts/validate.py` + `scripts/scene_grammar.py` | Local (`$0`) | Schema, zero-code `scene_graph` + `cold_open` + `camera_cue`, `computed_values` binding, 6-episode `references/history.jsonl` prop/scale anti-repeat, Anti-Spoiler gate, matte-only props (`4–6` per episode for `ep006+`), zero burned-in `EP.XX` eyebrows, `130–170` WPM, single `220–280 ms` pre-twist silence |
| **0.5. Hybrid Props** | `scripts/prop_gen.py` + `web/ae_props_hybrid.js` | Modal `L40S` (`~$0.015` batched / `$0.00` HIT) | Generates `4–6` isolated flat-matte *New Yorker* gouache cutouts (`768px` native `max_side`) + gold Blueprint X-Ray twins in 1 warm GPU boot (`Tongyi-MAI/Z-Image-Turbo` `Apache-2.0` + `ZhengPeng7/BiRefNet` `MIT`), SHA-256 cached, gloss/3D trigger words blocked |
| **1. Audio** | `scripts/audio.py` + `modal_app.py` + `scripts/align_onset.py` + `scripts/score_engine.py` + `scripts/voice_dsp.py` + `scripts/foley_timeline.py` | Modal `T4` (`~$0.005`, `Qwen3-TTS Ryan`) + local `$0` DSP | Continuous VO + CTC loop split, MIT `wav2vec2-base-960h` + 1 ms onset snap, 4 distinct `audio_mood.arc` CC0 Felt Piano + Contrabass scores with Act-3 coda bass drop-out, auto stereo multi-hit Foley + `0.44` climax `sub_boom`/stamp, broadcast master (`-14.0 LUFS`, `<= -1.0 dBTP`, silence target per `config/thresholds.json`) |
| **2. Direct** | `scripts/direct.py` + `scripts/scene_grammar.py` | Local (`<50ms`, `$0`) | Deterministic `30.000 fps` frame plan, `{computed_values}` interpolation, `-1f` anticipation, 2026 IG safe zone (`config/thresholds.json["safe_zone_ig"]`) |
| **3. Render** | `scripts/render.py` + `scripts/render_worker.py` + `web/` | Modal `4-CPU` (`~$0.015/run`) | **`v5.4-frozen` Zero-Code Grammar of Motion** (`web/actors.js`, `web/actors_cinema.js`, `web/actors_charts.js`, `web/actors_physical.js`, `web/layouts.js`, `web/verbs.js`, `web/camera.js`, `web/kinetic_widgets.js`): `60–70%` width hero matte illustrations, bold `cold_open` layout, `kinetic_intercut`, `mutate_beat` flips, 3-beat closer, clean 1-line `EXHIBIT B` eyebrow, cut-straddling wipes, BT.709 H.264 with `aq-mode=3:aq-strength=0.9` |
| **4. QA** | `scripts/qa.py` + `scripts/qa_engine.py` + `scripts/ffmpeg_metrics.py` | Modal `4-CPU` (`~$0.005/run`) | 5 automated gates reading strictly from `config/thresholds.json`: WER + `ebur128` + silence floor, `0 px` HUD spill, `30fps CFR BT.709` + `max_static_hold_s <= 4.5s`, hostile 3.2 Mbps `libvmaf` + `RapidOCR >= 95%`, loop seam + `final_frame_non_blank` + `±6f` zero-blank cuts + cover OCR |

## Quickstart

```bash
# Offline contract, hygiene, doc-drift & v5.4-frozen tests (zero Modal credits)
.venv/bin/pytest tests/ -q

# Render any zero-code episode + 6-slide IG carousel + All 5 Automated QA Gates
gh workflow run render_episode.yml -f episode_id=<episode_id> -f carousel=true
```
