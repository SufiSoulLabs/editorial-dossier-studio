# Studio Handoff (`references/HANDOFF.md`)

- **ENGINE FROZEN AT `v5.4-frozen` — NO NEW ENGINE VERSIONS UNTIL 14 DAYS OF LIVE POSTING DATA.**
- **Brand & Cost:** **Exhibit B** (US hidden money & consumer math) — `$0/mo` out-of-pocket (Modal `$20/mo` soft-halt, `~$0.03/video`), all `.py`/`.js` `<= 350L`.
- **Single Source of Truth:** All numeric limits (`max_static_hold_s`, `ocr_min_legible_pct`, `silence_qa_floor_dbfs`, `safe_zone_ig`, `hero_prop_width_pct`, `props_per_episode`) live strictly in `config/thresholds.json` (enforced by `tests/test_doc_drift.py` & `.githooks/pre-commit`).
- **Sole Champion Benchmark:** **`ep002_v5_master.mp4`** (`references/champion_ep002/`) — quiet *New Yorker* short-film soul.
- **Archived Anti-Pattern:** **`ep005_mortgage_bank_eats_first`** archived in `SCARS.md` (NOT flagship).
- **Locked `v5.4-frozen` Stack:** `60–70%` width matte hero art (`4–6` props batched at `768px` on Modal `L40S`), bold Frame-0 `cold_open`, `kinetic_intercut`, `mutate_beat`, 3-beat closer, clean 1-line `EXHIBIT B` eyebrow, OLED `aq-mode=3` H.264, stereo multi-hit Foley + 4 score arcs + Act-3 coda bass drop-out, Anti-Spoiler + `4.5s` static-hold QA.
- **Hardening & CI Guards:** WER spoken-number canonicalization (`scripts/num_norm.py` via `scripts/qa_engine.py`), caption shorthand (`web/kinetic_widgets.js`), prior-only anti-repeat (`scripts/scene_grammar.py`), interpolated/comma-normalized Gate 5 cover OCR (`scripts/qa_engine.py`), pre-render choreography, slot/beat-ID, overlap & real-audio `4.5s` freeze gate (`scripts/direct.py` + `tests/test_direct_preflight.py`), CPU stray-island alpha cleanup + `1%..92%` coverage guard (`scripts/prop_gen.py` + `tests/test_prop_alpha_cleanup.py`), beat-complete transform-aware HUD & Lane-2 containment audit (`scripts/render_worker.py`, `web/layouts.js`, `web/actors.js` + `tests/test_hud_audit.py`), CI concurrency/timeouts (`.github/workflows/ci.yml`, `.github/workflows/render_episode.yml`), and pinned `pyproject.toml` deps (`tests/test_contracts.py`).
- **Verify Command:** `.venv/bin/pytest tests/ -q` (never `unittest`).
- **Next Step:** Verify `ep006` sight+sound parity vs. `ep002` and begin 14 days of live posting.
