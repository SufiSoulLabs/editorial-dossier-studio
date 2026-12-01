# Exhibit B Studio — 2-Zone Safety Shield (`AGENTS.md`)

## Zone A — Project Brain & Autopilot Safety
1. **Brain Map (Read First):** [SCARS.md](SCARS.md), [references/HANDOFF.md](references/HANDOFF.md), [config/thresholds.json](config/thresholds.json), [references/champion_ep002/](references/champion_ep002/), and [.agents/skills/editorial-dossier-studio/SKILL.md](.agents/skills/editorial-dossier-studio/SKILL.md).
2. **Git & Hook Shield:** NEVER commit directly to `main` (always branch + `--no-ff` merge) and NEVER use `--no-verify`. Keep `.githooks/pre-commit` active (`core.hooksPath = .githooks`).
3. **Proof Before Code & Never Fake a Pass:** Inspect real rendered video, audio, and logs before editing. Never skip, weaken, or fake tests to force green.
4. **2-Strike Auto-Pause:** After 2 failed attempts on the same root cause, STOP, log the scar in `SCARS.md`, and escalate to the Founder.
5. **One In, One Out & Single Voice SSOT:** Never splice two TTS engines in one episode. Replacing any engine MUST delete the losing engine in the same commit.
6. **Artifact Gate & Champion Parity:** Never advance or publish until the Founder watches/listens (`2_audio.wav`, `4_video.mp4`) and verifies full sight+sound parity against `ep002` Champion.
7. **Hygiene & Isolation:** Every `.py`/`.js` file `<= 350` lines; root docs strictly 3 files (`README.md`, `AGENTS.md`, `SCARS.md`); zero `*_old*`/`*_legacy*`/`*_backup*` files; end every coding turn with `git diff --stat`.
8. **Cloud-Only Heavy Compute:** Local host runs CLI, audits, git, and playback ONLY — zero local Playwright or GPU ML runs (use GitHub Actions + Modal).

## Zone B — Project Card (`v5.4-frozen`)
- **Brand & North Star:** **Exhibit B** (US hidden money & consumer math) — quiet *New Yorker* short-film soul (`ep002` Champion benchmark, NOT clean finance explainers like archived `ep005`).
- **Hard Cost & License Cap:** `$0/mo` out-of-pocket (Modal `$30` credit / `$20/mo` soft-halt, `~$0.03/video`); strictly MIT / Apache-2.0 / BSD / CC0 / SIL OFL assets.
- **Thresholds & Safe Zone SSOT:** All numeric limits (`max_static_hold_s`, `ocr_min_legible_pct`, `silence_qa_floor_dbfs`, `safe_zone_ig`, `hero_prop_width_pct`, `props_per_episode`) live strictly in `config/thresholds.json`.
- **Mandatory Verify Command:** `.venv/bin/pytest tests/ -q` (NEVER `unittest`, which discovers `0` pytest functions).
- **Code-First Math:** Compute 100% of episode figures in 28-digit Python `Decimal` and bind via `computed_values` keys (`0.00%` drift).
