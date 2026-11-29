# Studio Handoff (`references/HANDOFF.md`) — Ready for Next Fresh Chat

> **Updated:** 2026-11-28 | **Branch:** `main` (`v5.3.1` locked & green, `25/25` offline tests + `.githooks/pre-commit` active) | **Monthly Cost:** `$0/mo` out-of-pocket (`~$0.025–$0.033/video` on Modal free credits)

## 1. Official Champion Benchmark (Creative North Star)
- **Champion Episode:** **`ep002_v5_master.mp4`** (`ep002_memory_rewrite`, Drive ID `1bB3HrTZZorOV4iW2gSDGHBSmjc0wsNb9`).
- **Hero Reference Frames Saved in Repo:** `references/champion_ep002/`:
  - `01_opener_tape_reel.png` — playful sunlit tabletop opener (giant serif word + red contradiction bar + swinging tag + spinning reel)
  - `02_illustrated_polaroids.png` — tactile illustrated Polaroid strip with narrative charm
  - `03_noir_brain_xray.png` — quiet spacious Prussian-Slate Noir + organic matte gouache brain + live coral-gold X-Ray laser
  - `04_closer_scale_compass.png` — sunlit desk brass balance scale weighing physical metaphors (archive slabs vs compass)
- **Creative Taste Rule (logged in `SCARS.md`):** **`ep002` beats `ep004`** emotionally and visually. While `v5.3.1` locked rock-solid zero-code engineering (`0` blank cut frames, `<= 4` macro acts, `>= 22px` mobile floor, `±6f` cut QA), future episodes (`ep005+`) MUST chase **`ep002`'s quiet *New Yorker* short-film soul** — generous whitespace, organic custom matte gouache metaphors, and visual wit — instead of packing 70% of frames with dollar boxes and spreadsheets.

## 2. Locked Production Engine on `main` (`v5.3.1`)
- **Zero-Code 4-Layer Grammar of Motion:** `web/actors.js` (`339L`), `web/actors_charts.js` (`274L`), `web/actors_physical.js` (`307L`), `web/layouts.js` (`95L`), `web/verbs.js` (`170L`), `web/camera.js` (`237L`), `web/kinetic_widgets.js` (`212L`), `scripts/scene_grammar.py` (`267L`).
- **Cut-Integrity & Anti-Blank Locks:** Atomic cut-straddling wipes `[cut - 5f, cut + 7f]`, outgoing actors clamped alive `>= cut`, stage-opening actors pre-staged `+6f`, and Gate 5 `audit_cut_and_tail_frames` (`scripts/ffmpeg_metrics.py`) checking `±6f` around every scene cut + final frame.
- **Anti-Repeat & Opener Guards:** `references/history.jsonl` tracks `ep001`–`ep004`; `scripts/validate.py` bans weak conjunction openers (`So/And/But/Or/Well`) for `ep005+`.
- **Single Narrator Audio SSOT:** `Qwen3-TTS 1.7B` speaker **Ryan** (`Modal T4`) + `wav2vec2-base-960h` + 1ms onset snapper + `$0` local score/DSP/stereo-Foley.
- **2-Box Isolation:** Keep script-maker and 28-digit `Decimal` math verifier in a separate repo later; this repo strictly renders immutable validated `1_script.json` with verified `computed_values` keys.

## 3. Ready-to-Publish Episode Library (Google Drive `dollar-mechanics-v2`, Folder `14QoJfSla_BRraFBAckACXO_33dC0HSNG`)
| Episode | Master Video (Drive ID) | QA Status | Notes |
| :--- | :--- | :--- | :--- |
| **`ep001_free_shipping_tax`** | `ep001_v4_4_1_master.mp4` | 5/5 PASS | Benchmark #1 (Daylight mug + box tower + X-Ray receipt) |
| **`ep002_memory_rewrite`** | `1bB3HrTZZorOV4iW2gSDGHBSmjc0wsNb9` (`ep002_v5_master.mp4`) | 5/5 PASS (`93.49` VMAF) | **OFFICIAL CHAMPION BENCHMARK** |
| **`ep003_401k_fee_erosion`** | `1UScG-i1tT4YlHplpmKi_M5fDh4h1I3uv` (`ep003_v5_2_master.mp4`) | 5/5 PASS (`93.20` VMAF, `0.0%` WER) | First zero-code finance episode |
| **`ep004_car_loan_84_month_trap`** | `14NUahhrj5Ff3xq0HAMHOI_EHAhXFZQLt` (`ep004_v5_3_1_master.mp4`) | 5/5 PASS (`92.54` VMAF, `0.0%` WER, `25/25` cut frames zero-blank) | Full publishing pack (`4_cover.png` + 6-slide `1080×1350` carousel) |

## 4. Recommended Next Steps in Fresh Chat
1. **Design `ep005` chasing `ep002`'s quiet *New Yorker* short-film soul** (2 bespoke organic matte gouache props, generous open paper, quiet spacious Noir intercut, strong non-conjunction opening hook, zero dense spreadsheets — proving zero-code can match `ep002`'s emotional magic!).
2. **Optional separate repo:** Build the isolated 2-box `script-maker + 28-digit Decimal verifier` repo that emits validated `1_script.json` payloads directly into this renderer.
