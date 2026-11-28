# `editorial-dossier-studio` (`@dollarmechanics` — v4.4 Tactile Swiss-Editorial 2.5D Motion Graphics Studio)

100% commercial-clean, `$0/month` out-of-pocket automated faceless **Tactile Swiss-Editorial 2.5D Motion Graphics** studio (*Monocle × The New Yorker × Vox × Bloomberg × Apple Editorial* style, `1080×1920 @ 30.000 fps CFR BT.709`, `~$0.020/video` in Modal free credits → `$1.20/mo` at 60 videos/mo).

> Read [AGENTS.md](AGENTS.md) and [SCARS.md](SCARS.md) before touching any code. Root docs are locked strictly to 3 files: `README.md`, `AGENTS.md`, `SCARS.md`. Skill entrypoint: [.agents/skills/editorial-dossier-studio/SKILL.md](.agents/skills/editorial-dossier-studio/SKILL.md).

## Anti-Ripple File Pipeline (`episodes/<id>/`)

`1_script.json` → `2_vo_dry.wav` + `2_words.json` → `2_audio.wav` → `3_direction.json` → `4_video.mp4` (+ `4_cover.png`, `4_hud_audit.json`, on-demand `--carousel`) → `5_qa.json`

| Stage | Script / Worker | Compute | Key Contract |
| :--- | :--- | :--- | :--- |
| **0. Validate** | `scripts/validate.py` | Local (`$0`) | Schema, typed DSL targets, `130–170` active WPM, single `220–280 ms` pre-twist silence, zero banned CTAs |
| **1. Audio** | `scripts/audio.py` + `modal_app.py` + `scripts/align_onset.py` + `scripts/score_engine.py` + `scripts/voice_dsp.py` + `scripts/foley_timeline.py` | Modal `T4` (`~$0.005`, locked `Qwen3-TTS Ryan`, direct Volume) + local `$0` score/DSP | Continuous VO + CTC-exact loop split, MIT `wav2vec2-base-960h` + 1 ms onset snapper, Broadcast Voice Clarity Strip, 3-Act CC0 Felt Piano + VSCO2 CE Contrabass + Act-2 clockwork pulse + 16 CC0 multi-hit stereo Foley WAVs (`-14.0 LUFS`, `LRA 4.0–7.5 LU`, `<= -1.0 dBTP`, `-120 dBFS` twist silence) |
| **2. Direct** | `scripts/direct.py` | Local (`<50ms`, `$0`) | Deterministic `30.000 fps` frame plan, `-1f` anticipation, `art_seed` variance, 2026 3-lane HUD safe boxes (`x ∈ [64, 888]`, `y ∈ [270, 1375]`) |
| **3. Render** | `scripts/render.py` + `scripts/render_worker.py` + `web/` | Modal `4-CPU` (`~$0.011/run`) | Dual-layer `1080×1920` Canvas 2D + DOM 2.5D AE compositor (`3px` architectural Swiss plates, matte gouache/risograph flats, sapphire-slate Noir, Blueprint X-Ray receipts, context-aware studio horizon, truthful physics, 4-tap CPU motion-blur trails, paper-tooth multiply print craft, zero-occlusion wipes), 4 Playwright tabs → JPEG 97 MJPEG pipe → BT.709 H.264 + semantic DOM `4_hud_audit.json` |
| **4. QA** | `scripts/qa.py` + `scripts/qa_engine.py` | Modal `4-CPU` (`~$0.004/run`) | 5 automated gates: `faster-whisper` WER + `ebur128`, `0 px` semantic DOM HUD safe-zone, `30fps CFR BT.709`, hostile 3.2 Mbps `libvmaf >= 90` + `RapidOCR >= 95%`, loop seam & episode-agnostic `3:4`/`4:5` cover OCR |

## Quickstart

```bash
# Offline contract, WCAG, license manifest, AST import-fence & <=350-line tests (zero Modal credits)
pytest tests/test_contracts.py -v

# Render Episode #1 + Run All 5 Automated QA Gates on Modal 4-CPU
gh workflow run render_episode.yml -f episode_id=ep001_free_shipping_tax -f carousel=false
```
