# Dollar Mechanics v2 (`@dollarmechanics`)

100% standalone, `$0/month` automated faceless US editorial finance cinema studio (*Vox × Economist × Bloomberg*).

> Read [AGENTS.md](AGENTS.md) and [SCARS.md](SCARS.md) before touching any code. Total repository documentation is locked strictly to 3 files: `README.md`, `AGENTS.md`, and `SCARS.md`.

## Module Map (1 Task = 1 Sealed Folder)

| Module | Sealed Write Fence | Input -> Output Contract | Isolated Local Test Command |
| :--- | :--- | :--- | :--- |
| **Story** | `studio/kernel/`, `studio/episodes/`, `episodes/` | US Data -> `story_script.v1` | `python3 -m unittest tests.test_finmath_and_bakeoff -v` |
| **Audio** | `studio/audio/`, `cloud/` | `story_script.v1` -> `audio_timeline.v1` | `python3 -m unittest tests.test_contracts tests.test_finmath_and_bakeoff -v` |
| **Direction** | `studio/direction/` | `story_script.v1` + `audio_timeline.v1` -> `director_cue_sheet.v1` + `scene_graph.v1` | `python3 -m unittest tests.test_contracts -v` |
| **Video** | `studio/video/`, `web_engine/` | `scene_graph.v1` + `audio_timeline.v1` -> `30fps MP4 + Cover + 6-Slide Carousel` | `python3 -m unittest tests.test_contracts -v` |
| **Ops / QA** | `studio/guards/`, `studio/preflight.py`, `config/`, `.github/workflows/` | `studio_config.v1`, `telemetry_snapshot.v1` | `python3 -m unittest tests.test_guards tests.test_repo_discipline -v && python3 -m studio.preflight` |

## Day-1 External Dashboard Pre-Flight (`$0/mo` Guarantee)

1. **YouTube Data API Compliance Audit (Start Day 1 — 2–4 wk lead time):** Enable YouTube Data API v3 + Analytics API in Google Cloud and submit Google's free compliance audit so `videos.insert` unlocks `public`. Until approved, keep `YT_API_AUDIT_APPROVED=false` (auto-uploads `private` drafts + 1-tap Telegram alert).
2. **Modal Starter Spend Limit:** Generate `MODAL_TOKEN_ID` / `MODAL_TOKEN_SECRET` and set **Workspace Spending Limit = `$30.00`** in Modal Billing (`MODAL_SOFT_HALT_USD=20.00` routes fallback to GitHub Actions 16 GB / Kaggle T4). Dedicated app: `dollar-mechanics-v2-studio`, volume: `dm-v2-model-cache`.
3. **Cloudflare R2 Hard Safety:** Create bucket `dm-media` and add a **7-day lifecycle TTL auto-delete rule** (R2 has no native 10 GB cutoff; `check_r2_pre_put_guard` hard-aborts above `8.0 GB` -> GitHub Releases).
4. **Free Keys:** `FRED_API_KEY`, `BLS_API_KEY`, `GEMINI_API_KEY` (`<= 20 RPD` mainline Flash), `GROQ_API_KEY` (`1,000 RPD`), `IG_BUSINESS_ACCOUNT_ID` / `IG_GRAPH_ACCESS_TOKEN`, `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`. Copy `.env.example` -> `.env`.

## Phase 1 File-Only Pipeline (`episodes/<id>/`)

Each step is standalone (zero cross-step Python imports) and communicates ONLY through files:  
`1_story.json` → `2_audio.wav` + `2_words.json` → `3_direction.json` → `4_video.mp4` → `5_qa.json`

## Quickstart Commands (4 GB Laptop Control Plane)

```bash
# Run full offline test suite + discipline checks + preflight
python3 -m unittest discover -s tests -v && python3 -m studio.preflight

# Step 1: Export Decimal-verified Episode #1 -> episodes/ep_01_mortgage_frontload/1_story.json
python3 -m studio.episodes.golden_mortgage

# Step 1.1: Trigger Day-1 Blind US-Narrator Voice Bakeoff on Modal GPU (reads 1_story.json only)
modal run cloud/modal_v2.py --episode ep_01_mortgage_frontload --bakeoff

# Lock winning blind take after headphones review (before opening blind_key.json)
python3 -m studio.audio.bakeoff --episode ep_01_mortgage_frontload --lock-winner take_X
```
