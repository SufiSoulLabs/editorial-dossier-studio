---
name: reel-maker
description: Standalone, $0/mo, commercial-clean faceless short-form editorial cinema skill. Turns an immutable 1_script.json into a 1080x1920 30fps CFR BT.709 Reel/Short, Swiss Cover, and on-demand 6-slide Carousel.
---

# `reel-maker` — Minimalist Analog-Noir Editorial Cinema Skill

## Aesthetic & Engineering Constitution
- **Visual DNA:** `#0B0F17` Noir <-> `#F3EFE6` Warm Editorial, `>= 45%` negative space, 85% analog tactile / 15% futuristic precision, dry visual wit.
- **Typography (Bundled Offline SIL OFL 1.1):** `Instrument Serif` (display) + `Newsreader` (editorial body) + `IBM Plex Mono` (tabular readouts). Zero runtime CDN calls.
- **2026 3-Lane Safe Layout (`1080x1920 @ 30.000 fps CFR BT.709`):** `x in [64, 888]`, Lane 1 `y: 270-354`, Lane 2 `y: 378-1206`, Lane 3 Captions `y: 1230-1375` (`24 px` gutters).
- **Audio SSOT:** Single narrator per episode, continuous act synthesis + single-utterance loop split, 2-stage `facebook/wav2vec2-base-960h` (MIT) + 1 ms `scipy` onset snapper (`<2 ms`), pure-Python CC0 Felt-Voiced Piano + VSCO2 CE Contrabass + Foley + `220-280 ms` pre-twist silence drop, FFmpeg `ebur128=peak=true` broadcast master (`-14.0 +/- 0.5 LUFS`, `<= -1.0 dBTP`, `LRA 4.0-7.5 LU`).
- **Budget & Licenses:** `$0/mo` Modal Starter ceiling (`$30/mo` free credits, local `budget.json` automatic `$20.00/mo` soft-halt). Strictly `MIT` / `Apache-2.0` / `BSD` / `CC0-1.0` / `SIL OFL 1.1`.

## Anti-Ripple Stage CLI
Every stage reads ONLY its predecessor files inside `episodes/<id>/` and stamps SHA-256 input hashes:

```bash
# 0. Validate script contract, WPM budget, typed DSL & banned CTAs (Local, $0.00)
.venv/bin/python scripts/validate.py episodes/ep001_free_shipping_tax/1_script.json

# Phase 0 Gate: Run Modal TTS A/B/C audition + snap=True vs Volume benchmark + libvmaf check
.venv/bin/python scripts/phase0_spike.py episodes/ep001_free_shipping_tax/1_script.json

# 1. Generate dry VO + sub-frame 2_words.json + 2_audio.wav (Modal GPU or CPU Kokoro)
.venv/bin/python scripts/audio.py episodes/ep001_free_shipping_tax/1_script.json

# 1b. Re-mix score/Foley/EQ locally on existing 2_vo_dry.wav ($0.00, zero TTS rerun)
.venv/bin/python scripts/audio.py episodes/ep001_free_shipping_tax/1_script.json --remix-only

# 2. Compile deterministic 30fps choreography -> 3_direction.json (Local, <50ms, $0.00)
.venv/bin/python scripts/direct.py episodes/ep001_free_shipping_tax/1_script.json

# Offline contract test suite
.venv/bin/pytest tests/test_contracts.py -v
```
