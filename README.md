# `reel-maker` (`@dollarmechanics` — Clean-Slate Studio)

100% commercial-clean, `$0/month` automated faceless short-form editorial cinema studio (*Minimalist Analog-Noir Editorial*, `1080×1920 @ 30.000 fps CFR BT.709`).

> Read [AGENTS.md](AGENTS.md) and [SCARS.md](SCARS.md) before touching any code. Root docs are locked strictly to 3 files: `README.md`, `AGENTS.md`, `SCARS.md`. Skill entrypoint: [.agents/skills/reel-maker/SKILL.md](.agents/skills/reel-maker/SKILL.md).

## Anti-Ripple File Pipeline (`episodes/<id>/`)

`1_script.json` → `2_vo_dry.wav` + `2_words.json` → `2_audio.wav` → `3_direction.json` → `4_video.mp4` (+ `4_cover.png`, on-demand `--carousel`) → `5_qa.json`

| Stage | Script / Worker | Compute | Key Contract |
| :--- | :--- | :--- | :--- |
| **0. Validate** | `scripts/validate.py` | Local (`$0`) | Schema, typed DSL targets, `130–170` active WPM, single `220–280 ms` pre-twist silence, zero banned CTAs |
| **1. Audio** | `scripts/audio.py` + `modal_app.py` + `scripts/align_onset.py` + `scripts/score_engine.py` | Modal `T4` (locked `Qwen3-TTS Ryan`, direct Volume) + local `$0` `--remix-only` | Continuous VO + single-utterance loop split, MIT `wav2vec2-base-960h` + 1 ms `scipy` onset snapper, pure-Python CC0 Felt Piano + VSCO2 CE Contrabass + Foley + FFmpeg `ebur128` (`-14.0 LUFS`, `<= -1 dBTP`, `LRA 4.0–7.5 LU`) |
| **2. Direct** | `scripts/direct.py` | Local (`<50ms`, `$0`) | Deterministic `30.000 fps` frame plan, `-1f` anticipation, `art_seed` variance, 2026 3-lane HUD safe boxes (`x ∈ [64, 888]`, `y ∈ [270, 1375]`) |
| **3. Render** | `scripts/render.py` + `scripts/render_worker.py` + `web/` | Modal `4-CPU` (`~$0.004/run`) | 4 Playwright tabs → 16-frame queue → 1 `BT.709` H.264 FFmpeg pipe (`4_video.mp4`, `4_cover.png`, on-demand `--carousel`) |
| **4. QA** | `scripts/qa.py` + `scripts/qa_engine.py` | Modal `4-CPU` (`~$0.002/run`) | 5 automated gates: `faster-whisper` WER + `ebur128`, HUD/negative space, `30fps CFR BT.709`, hostile 3.2 Mbps `libvmaf >= 90` + `RapidOCR`, loop & `3:4`/`4:5` cover OCR |

## Quickstart

```bash
# Offline contract & discipline tests (zero Modal credits)
pytest tests/test_contracts.py -v

# Render Episode #1 + Run All 5 Automated QA Gates on Modal 4-CPU
gh workflow run render_episode.yml -f episode_id=ep001_free_shipping_tax
```
