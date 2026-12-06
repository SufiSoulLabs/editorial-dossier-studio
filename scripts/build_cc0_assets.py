#!/usr/bin/env python3
"""Generate deterministic CC0-1.0 tactile Foley WAVs + Dark Room IR and build license_manifest.json."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from scipy.signal import butter, filtfilt

from scripts.ffmpeg_metrics import sha256_file

ROOT = Path(__file__).resolve().parent.parent
SR = 48000


def _bp(sig: np.ndarray, lo: float, hi: float, order: int = 3) -> np.ndarray:
    nyq = 0.5 * SR
    b, a = butter(order, [max(10.0, lo) / nyq, min(nyq * 0.92, hi) / nyq], btype="band")
    return filtfilt(b, a, sig).astype(np.float32)


def _lp(sig: np.ndarray, cutoff: float, order: int = 3) -> np.ndarray:
    b, a = butter(order, min(cutoff / (0.5 * SR), 0.92), btype="low")
    return filtfilt(b, a, sig).astype(np.float32)


def _norm(sig: np.ndarray, peak: float = 0.85) -> np.ndarray:
    m = float(np.max(np.abs(sig))) + 1e-9
    return (sig / m * peak).astype(np.float32)


def build_dark_room_ir(out_path: Path) -> None:
    """Deterministic stereo dark-room impulse response (~1.15s RT60, warm studio decay)."""
    rng = np.random.default_rng(4091)
    n = int(SR * 1.25)
    t = np.arange(n, dtype=np.float64) / SR
    env = np.exp(-t * 5.2)
    stereo = np.zeros((n, 2), dtype=np.float32)
    for ch in range(2):
        noise = rng.standard_normal(n) * env
        # Warm dark room: tame highs above 2.6 kHz, keep body 140..2200 Hz
        tail = _lp(_bp(noise, 120.0, 3200.0, order=2), 2400.0, order=2)
        # Early reflections (wooden editorial booth)
        for delay_ms, gain in ((11 + ch * 2, 0.32), (23 + ch * 3, 0.21), (41 - ch * 2, 0.14)):
            idx = int(SR * delay_ms / 1000.0)
            if idx < n:
                tail[idx] += gain
        stereo[:, ch] = tail
    stereo[0, :] = 0.0  # wet-only IR (dry mixed explicitly in score_engine)
    stereo = _norm(stereo, peak=0.75)
    sf.write(out_path, stereo, SR, subtype="PCM_24")


RECORDED_CC0_FOLEY: dict[str, str] = {
    "heavy_ink_stamp.wav": "Kenney Impact/RPG Audio CC0-1.0 composite stamp-thud (https://kenney.nl/assets/impact-sounds)",
    "paper_flip_crisp.wav": "Kenney RPG Audio bookFlip1.ogg, CC0-1.0 (https://kenney.nl/assets/rpg-audio)",
    "paper_flip_soft.wav": "Luckius Various Paper Sound Effects Paper Sound - 2.wav, CC0-1.0 (https://opengameart.org/content/various-paper-sound-effects)",
    "dossier_slide.wav": "Kenney Casino Audio card-slide-1.ogg, CC0-1.0 (https://kenney.nl/assets/casino-audio)",
    "pen_underline.wav": "AntumDeluge/NachtmahrTV pencil_write.ogg, CC0-1.0 (https://opengameart.org/content/pencil-sounds)",
    "mechanical_click.wav": "Kenney UI Audio click1.ogg, CC0-1.0 (https://kenney.nl/assets/ui-audio)",
}


def build_foley_library(foley_dir: Path) -> None:
    """Synthesize fallback tactile CC0-1.0 Foley WAVs (preserving verified recorded CC0 WAVs)."""
    foley_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2026)

    def write(name: str, mono: np.ndarray) -> None:
        out = foley_dir / f"{name}.wav"
        if f"{name}.wav" in RECORDED_CC0_FOLEY and out.exists():
            return
        # Subtle fade-out to guarantee zero boundary click
        fade = min(len(mono), int(SR * 0.004))
        mono[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        sf.write(out, _norm(mono, 0.82), SR, subtype="PCM_24")

    # 1. ink_stamp_soft: muted rubber thud + paper contact
    t = np.arange(int(SR * 0.14)) / SR
    thud = np.sin(2 * np.pi * (145 * np.exp(-t * 28)) * t) * np.exp(-t * 32)
    crisp = _bp(rng.standard_normal(len(t)), 900, 3400) * np.exp(-t * 55) * 0.35
    write("ink_stamp_soft", thud + crisp)

    # 2. heavy_ink_stamp: authoritative archival punch + low wood desk resonance
    t = np.arange(int(SR * 0.22)) / SR
    punch = np.sin(2 * np.pi * (112 * np.exp(-t * 22)) * t) * np.exp(-t * 20)
    desk = np.sin(2 * np.pi * 64 * t) * np.exp(-t * 14) * 0.55
    snap = _bp(rng.standard_normal(len(t)), 700, 4200) * np.exp(-t * 48) * 0.45
    write("heavy_ink_stamp", punch + desk + snap)

    # 3. mechanical_click: crisp brass typewriter/ledger detent
    t = np.arange(int(SR * 0.06)) / SR
    click = _bp(rng.standard_normal(len(t)), 1800, 6800) * np.exp(-t * 140)
    body = np.sin(2 * np.pi * 920 * t) * np.exp(-t * 110) * 0.4
    write("mechanical_click", click + body)

    # 4. detent_click: tighter precision dial notch
    t = np.arange(int(SR * 0.045)) / SR
    write("detent_click", _bp(rng.standard_normal(len(t)), 2400, 7600) * np.exp(-t * 180))

    # 5. paper_tick: subtle receipt index tick
    t = np.arange(int(SR * 0.05)) / SR
    write("paper_tick", _bp(rng.standard_normal(len(t)), 1400, 5200) * np.exp(-t * 150))

    # 6. highlighter_swipe: warm felt-marker friction sweep
    t = np.arange(int(SR * 0.20)) / SR
    env = np.maximum(0.0, np.sin(np.pi * t / t[-1])) ** 1.4
    write("highlighter_swipe", _bp(rng.standard_normal(len(t)), 650, 2600) * env)

    # 7. paper_flip_crisp: archival folio page turn
    t = np.arange(int(SR * 0.24)) / SR
    env = np.exp(-((t - 0.07) ** 2) / 0.0022) + 0.45 * np.exp(-((t - 0.14) ** 2) / 0.003)
    write("paper_flip_crisp", _bp(rng.standard_normal(len(t)), 900, 4600) * env)

    # 8. paper_flip_soft: gentler coda page settle
    t = np.arange(int(SR * 0.22)) / SR
    env = np.maximum(0.0, np.sin(np.pi * t / t[-1])) ** 2.0
    write("paper_flip_soft", _bp(rng.standard_normal(len(t)), 550, 2400) * env)

    # 9. pencil_notch: graphite tick on editorial chart
    t = np.arange(int(SR * 0.075)) / SR
    env = np.maximum(0.0, np.sin(np.pi * t / t[-1])) * np.exp(-t * 25)
    write("pencil_notch", _bp(rng.standard_normal(len(t)), 1600, 5600) * env)

    # 10. cardboard_tap: dry deadpan hollow box knock
    t = np.arange(int(SR * 0.11)) / SR
    knock = (
        np.sin(2 * np.pi * 210 * t) * np.exp(-t * 45)
        + 0.45 * np.sin(2 * np.pi * 340 * t) * np.exp(-t * 60)
        + 0.2 * _bp(rng.standard_normal(len(t)), 600, 2200) * np.exp(-t * 75)
    )
    write("cardboard_tap", knock)

    # 11. dossier_slide: heavy paper folder glide
    t = np.arange(int(SR * 0.26)) / SR
    env = (1 - np.exp(-t * 35)) * np.exp(-t * 10)
    write("dossier_slide", _bp(rng.standard_normal(len(t)), 420, 2100) * env)

    # 12. pen_underline: crisp fountain-nib stroke
    t = np.arange(int(SR * 0.18)) / SR
    env = np.maximum(0.0, np.sin(np.pi * t / t[-1])) ** 1.2
    write("pen_underline", _bp(rng.standard_normal(len(t)), 1500, 4800) * env)

    # 13. receipt_feed_zip: micro thermal-printer paper advance into loop
    t = np.arange(int(SR * 0.16)) / SR
    pulses = 0.5 + 0.5 * np.sin(2 * np.pi * 95 * t)
    env = np.maximum(0.0, np.sin(np.pi * t / t[-1])) * pulses
    write("receipt_feed_zip", _bp(rng.standard_normal(len(t)), 1200, 4400) * env)

    # 14. whip_whoosh: smooth AE wipe transition air whoosh
    t = np.arange(int(SR * 0.26)) / SR
    env = (np.maximum(0.0, np.sin(np.pi * t / t[-1])) ** 1.5) * np.exp(-np.abs(t - 0.11) * 8.0)
    air = 0.65 * _bp(rng.standard_normal(len(t)), 350, 2600) + 0.35 * _bp(rng.standard_normal(len(t)), 180, 900)
    write("whip_whoosh", air * env)

    # 15. sub_boom: broadcast sub-bass pitch-drop impact for $1,420 twist & kinetic slams
    t = np.arange(int(SR * 0.50)) / SR
    freq = 44.0 + 52.0 * np.exp(-t * 14.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    boom = np.sin(phase) * (1.0 - np.exp(-t * 180.0)) * np.exp(-t * 6.5)
    transient = 0.16 * _bp(rng.standard_normal(len(t)), 180, 1100) * np.exp(-t * 65.0)
    write("sub_boom", boom + transient)

    # 16. box_thud: hollow corrugated cardboard landing thump for falling staircase & scale
    t = np.arange(int(SR * 0.13)) / SR
    thud = (
        0.75 * np.sin(2 * np.pi * 135 * t) * np.exp(-t * 34)
        + 0.40 * np.sin(2 * np.pi * 245 * t) * np.exp(-t * 52)
        + 0.28 * _bp(rng.standard_normal(len(t)), 480, 1900) * np.exp(-t * 70)
    )
    write("box_thud", thud)


def build_license_manifest() -> Path:
    """Create references/license_manifest.json with SPDX licenses, provenance & SHA-256 hashes."""
    assets_list: list[dict[str, Any]] = []

    font_meta = {
        "InstrumentSerif": ("SIL OFL 1.1", "https://github.com/google/fonts/tree/main/ofl/instrumentserif"),
        "Newsreader": ("SIL OFL 1.1", "https://github.com/google/fonts/tree/main/ofl/newsreader"),
        "IBMPlexMono": ("SIL OFL 1.1", "https://github.com/google/fonts/tree/main/ofl/ibmplexmono"),
    }
    for f in sorted((ROOT / "assets/fonts").glob("*.ttf")):
        prefix = next(k for k in font_meta if f.name.startswith(k))
        spdx, src = font_meta[prefix]
        assets_list.append(
            {
                "path": str(f.relative_to(ROOT)),
                "category": "font",
                "spdx": spdx,
                "source": src,
                "sha256": sha256_file(f),
            }
        )

    for f in sorted((ROOT / "assets/instruments").glob("*.wav")):
        is_ir = f.name == "dark_room_ir.wav"
        assets_list.append(
            {
                "path": str(f.relative_to(ROOT)),
                "category": "instrument_ir" if is_ir else "instrument_sample",
                "spdx": "CC0-1.0",
                "source": (
                    "reel-maker deterministic procedural CC0-1.0 synthesis"
                    if is_ir
                    else "https://github.com/sgossner/VSCO-2-CE (Versilian Studios VSCO 2 CE, CC0-1.0)"
                ),
                "sha256": sha256_file(f),
            }
        )

    for f in sorted((ROOT / "assets/foley").glob("*.wav")):
        assets_list.append(
            {
                "path": str(f.relative_to(ROOT)),
                "category": "foley",
                "spdx": "CC0-1.0",
                "source": RECORDED_CC0_FOLEY.get(f.name, "reel-maker deterministic physical-model CC0-1.0 synthesis"),
                "sha256": sha256_file(f),
            }
        )

    manifest = {
        "schema": "reel-maker/license-manifest-v1",
        "allowed_spdx": [
            "MIT",
            "Apache-2.0",
            "CC0-1.0",
            "BSD-2-Clause",
            "BSD-3-Clause",
            "BSD-2-Clause-Patent",
            "OFL-1.1",
            "SIL OFL 1.1",
        ],
        "models": [
            {
                "id": "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
                "role": "Locked Narrator TTS (Phase 0 Winner: Ryan)",
                "spdx": "Apache-2.0",
                "provenance_note": "Apache-2.0 weights; proprietary Alibaba training manifest unpublished.",
            },
            {
                "id": "facebook/wav2vec2-base-960h",
                "role": "Stage-A Forced Aligner (20ms CTC stride)",
                "spdx": "MIT",
                "provenance_note": "MIT weights trained on LibriSpeech 960h (CC-BY-4.0 attribution satisfied here).",
            },
            {
                "id": "Systran/faster-whisper-small.en",
                "role": "Gate 1 ASR WER Back-Check",
                "spdx": "MIT",
                "provenance_note": "MIT CTranslate2 conversion of OpenAI Whisper small.en (MIT).",
            },
            {
                "id": "Tongyi-MAI/Z-Image-Turbo",
                "role": "Stage 0.5 Matte Gouache Hero Prop Generator (v5.4)",
                "spdx": "Apache-2.0",
                "provenance_note": "Ungated Apache-2.0 Tongyi-MAI Z-Image-Turbo 8-NFE distilled weights.",
            },
            {
                "id": "ZhengPeng7/BiRefNet",
                "role": "Stage 0.5 High-Precision Alpha Matting Knockout (v5.0)",
                "spdx": "MIT",
                "provenance_note": "MIT-licensed bilateral reference foreground segmentation model (zero CC-BY-NC RMBG).",
            },
        ],
        "external_cli_binaries": [
            {
                "name": "ffmpeg-n8.1.3-1018-g945159fc5b-linux64-gpl-8.1",
                "role": "External un-vendored server CLI (ebur128, BT.709 H.264 mux, libvmaf QA)",
                "source": "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45/ffmpeg-n8.1.3-1018-g945159fc5b-linux64-gpl-8.1.tar.xz",
                "sha256": "3bd3f0fbc19de29dc1ab395ca8539cd4f202d6a95be6a7ff7a8e2ddb966f92da",
                "license_note": "External CLI process only (zero Python/C linking); MP4/WAV output is commercially clean.",
            }
        ],
        "bundled_assets": assets_list,
    }
    out = ROOT / "references/license_manifest.json"
    out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> None:
    build_dark_room_ir(ROOT / "assets/instruments/dark_room_ir.wav")
    build_foley_library(ROOT / "assets/foley")
    out = build_license_manifest()
    print(f"Built CC0 IR + 16 Foley WAVs + {out} ({len(json.loads(out.read_text())['bundled_assets'])} assets hashed)")


if __name__ == "__main__":
    main()
