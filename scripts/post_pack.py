#!/usr/bin/env python3
"""Zero-cost ($0.00) Episode Distribution Packager & Trial Reel A/B Hook Variant Builder.

Generates from existing episode artifacts (zero extra Modal/Playwright compute):
- 4_captions.srt   : Native SRT subtitles from 2_words.json (2-4 words, <=26 chars, clause-aware)
- 4_cover_4x5.png  : Symmetric 1080x1350 IG Profile Grid cover cropped from 4_cover.png via FFmpeg
- 4_post_pack.md   : Ready-to-publish IG/YT/TT copy, 125-char fold, QA + viral scores, 48h launch plan
- hook_variants/   : Optional validated Trial Reel A/B 1_script.json variants (--emit-variants)
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from scripts.ffmpeg_metrics import build_visual_audit_sheet
from scripts.script_lint import lint_script
from scripts.validate import validate_script

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SAFE_ZONES = ROOT / "references/safe_zones_2026.json"
_DANGLE = frozenset({"a", "an", "the", "of", "to", "in", "on", "for", "and", "or", "but", "with", "at", "by"})


def fmt_srt_time(ms: float) -> str:
    """Format milliseconds into HH:MM:SS,mmm SRT timestamp."""
    total_ms = max(0, int(round(ms)))
    h, rem = divmod(total_ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms_part = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms_part:03d}"


def _derive_pause_flags(words: list[dict[str, Any]], script: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Attach pause_after flags from script beat punctuation without mutating 2_words.json."""
    beat_text = {
        str(b.get("beat_id", "")): str(b.get("text", ""))
        for st in (script or {}).get("stages") or []
        for b in (st.get("beats") or [])
    }
    out: list[dict[str, Any]] = []
    i = 0
    while i < len(words):
        bid = str(words[i].get("beat_id", ""))
        j = i
        while j < len(words) and str(words[j].get("beat_id", "")) == bid:
            j += 1
        grp = words[i:j]
        raw_txt = beat_text.get(bid, "").replace("...", " ").replace("\u2014", " ").replace("\u2013", " ")
        toks = [t for t in raw_txt.split() if re.sub(r"^[.,?!'\"]+|[.,?!'\"]+$", "", t)]
        if len(toks) == len(grp):
            for w, tok in zip(grp, toks):
                item = dict(w)
                if re.search(r"[.!?,;:][\"'\u2019\u201d]*$", tok):
                    item["pause_after"] = True
                out.append(item)
        else:
            out.extend(dict(w) for w in grp)
        i = j
    return out


def build_srt(
    words_doc: dict[str, Any],
    script: dict[str, Any] | None = None,
    *,
    max_words: int = 4,
    max_chars: int = 26,
) -> str:
    """Build crisp 2-4 word (<=26 char) SRT captions from 2_words.json honoring onset_ms & clauses."""
    words = _derive_pause_flags(list(words_doc.get("words") or []), script)
    chunks: list[tuple[float, float, str]] = []
    i = 0
    while i < len(words):
        rem = len(words) - i
        grp = words[i : i + max_words]
        cut, paused = len(grp), False
        char_acc = 0
        for idx, w in enumerate(grp):
            tok = str(w.get("display") or w.get("text") or "").strip()
            wlen = len(tok) + (1 if idx > 0 else 0)
            if idx >= 1 and char_acc + wlen > max_chars:
                cut = idx
                break
            char_acc += wlen
            if idx >= 1 and (w.get("pause_after") or re.search(r"[.!?,;:]$", tok)):
                cut, paused = idx + 1, True
                break
        if not paused and cut == max_words and rem == max_words + 1:
            cut = 3
        elif not paused and cut >= 3 and i + cut < len(words):
            last_tok = str(grp[cut - 1].get("display") or grp[cut - 1].get("text") or "").lower().strip(".,!?")
            if last_tok in _DANGLE:
                cut -= 1
        grp = grp[: max(1, cut)]
        st_ms = float(grp[0].get("onset_ms", grp[0].get("start_ms", 0.0)))
        en_ms = max(st_ms + 80.0, float(grp[-1].get("end_ms", st_ms + 250.0)))
        line = " ".join(str(w.get("display") or w.get("text") or "").strip() for w in grp).strip()
        if line:
            chunks.append((st_ms, en_ms, line))
        i += len(grp)

    blocks: list[str] = []
    for idx, (st_ms, en_ms, line) in enumerate(chunks, start=1):
        if idx < len(chunks):
            next_st = chunks[idx][0]
            if next_st > st_ms:
                en_ms = min(en_ms, next_st - 10.0 if next_st - st_ms > 20.0 else next_st)
        blocks.append(f"{idx}\n{fmt_srt_time(st_ms)} --> {fmt_srt_time(en_ms)}\n{line}\n")
    return "\n".join(blocks)


def crop_cover_4x5(
    cover_path: Path,
    out_path: Path,
    *,
    safe_zones_path: Path = DEFAULT_SAFE_ZONES,
    ffmpeg_bin: str = "ffmpeg",
) -> Path:
    """Crop symmetric 1080x1350 IG Profile Grid cover from 4_cover.png using safe_zones_2026.json."""
    sz = json.loads(safe_zones_path.read_text(encoding="utf-8"))
    rect = sz["ig_profile_crops"]["feed_4_5"]
    crop_expr = f"crop={int(rect['width'])}:{int(rect['height'])}:{int(rect['x'])}:{int(rect['y'])}"
    subprocess.run(
        [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error", "-i", str(cover_path), "-vf", crop_expr, str(out_path)],
        check=True,
    )
    return out_path


def build_hook_variant_script(script: dict[str, Any], variant: dict[str, Any]) -> dict[str, Any]:
    """Create a validated Trial Reel A/B variant of 1_script.json (reuses Stage 0.5 props at $0 GPU)."""
    raw_lbl = str(variant.get("label") or "v1").strip().lower()
    lbl = re.sub(r"[^a-z0-9_-]+", "_", raw_lbl).strip("_") or "v1"
    vp = copy.deepcopy(script)
    vp["episode_id"] = f"{script['episode_id']}_hook_{lbl}"
    vp.pop("hook_variants", None)

    stages = vp.get("stages") or []
    if not stages or not (stages[0].get("beats") or []):
        raise ValueError("Cannot build hook variant: script has no stages[0].beats[0]")
    b0 = stages[0]["beats"][0]
    b0_id = str(b0.get("beat_id", ""))

    if variant.get("b01_text"):
        new_b0 = str(variant["b01_text"]).strip()
        b0["text"] = new_b0
        lb = vp.get("loop_bridge") or {}
        if lb.get("enabled") and b0.get("loop_role") == "opening_tail":
            if variant.get("loop_full_sentence"):
                lb["full_sentence"] = str(variant["loop_full_sentence"]).strip()
            else:
                close_parts = [
                    str(b.get("text", "")).strip(" .,:;")
                    for st in stages
                    for b in (st.get("beats") or [])
                    if b.get("loop_role") in ("closing_lead", "closing_bridge")
                ]
                if close_parts:
                    lb["full_sentence"] = f"{' '.join(close_parts)}, {new_b0.lstrip('. ')}"
            if variant.get("loop_split_after_word"):
                lb["split_after_word"] = str(variant["loop_split_after_word"]).strip()

    sg = stages[0].get("scene_graph") or {}
    for actor in sg.get("actors") or []:
        if str(actor.get("enter_beat") or b0_id) != b0_id:
            continue
        for src_k, dst_k in (("headline_serif", "headline_serif"), ("sublabel", "sublabel"), ("quote", "quote")):
            if variant.get(src_k) and dst_k in actor:
                actor[dst_k] = str(variant[src_k])

    cov = vp.setdefault("cover", {})
    if variant.get("cover_headline"):
        cov["headline"] = str(variant["cover_headline"])
    if variant.get("cover_hero_stat"):
        cov["hero_stat"] = str(variant["cover_hero_stat"])

    validate_script(vp)
    return vp


def generate_post_pack(
    script_path: Path,
    *,
    emit_variants: bool = False,
    safe_zones_path: Path = DEFAULT_SAFE_ZONES,
    ffmpeg_bin: str = "ffmpeg",
) -> dict[str, Any]:
    """Generate 4_captions.srt, 4_cover_4x5.png, 4_post_pack.md (+ optional hook_variants/)."""
    script_path = script_path.resolve()
    ep_dir = script_path.parent
    script = json.loads(script_path.read_text(encoding="utf-8"))
    lint = lint_script(script)

    written: list[str] = []
    words_p = ep_dir / "2_words.json"
    if words_p.exists():
        srt_text = build_srt(json.loads(words_p.read_text(encoding="utf-8")), script)
        (ep_dir / "4_captions.srt").write_text(srt_text, encoding="utf-8")
        written.append("4_captions.srt")

    cover_p = ep_dir / "4_cover.png"
    if cover_p.exists():
        crop_cover_4x5(cover_p, ep_dir / "4_cover_4x5.png", safe_zones_path=safe_zones_path, ffmpeg_bin=ffmpeg_bin)
        written.append("4_cover_4x5.png")

    pixel_checks: dict[str, Any] = {}
    if (ep_dir / "4_video.mp4").exists():
        dir_p = ep_dir / "3_direction.json"
        dir_obj = json.loads(dir_p.read_text(encoding="utf-8")) if dir_p.exists() else None
        sheet_p, pixel_checks = build_visual_audit_sheet(ep_dir, dir_obj, ffmpeg_bin=ffmpeg_bin)
        if sheet_p and sheet_p.exists():
            written.append(sheet_p.name)

    qa_p = ep_dir / "5_qa.json"
    qa_doc = json.loads(qa_p.read_text(encoding="utf-8")) if qa_p.exists() else {}
    g1 = (qa_doc.get("gates") or {}).get("gate_1_audio_voice_silence") or {}
    g4 = (qa_doc.get("gates") or {}).get("gate_4_hostile_3p2m_vmaf_ocr") or {}
    ebur = g1.get("ebur128") or {}

    variant_rows: list[str] = []
    variant_files: list[str] = []
    for vi, hv in enumerate(script.get("hook_variants") or [], start=1):
        lbl = re.sub(r"[^a-z0-9_-]+", "_", str(hv.get("label") or f"v{vi}").lower()).strip("_") or f"v{vi}"
        hl_txt = str(hv.get("cover_headline") or hv.get("headline_serif") or hv.get("b01_text") or "")
        variant_rows.append(f"| `{lbl}` | `hook_variants/{lbl}/1_script.json` | {hl_txt} |")
        if emit_variants:
            vp = build_hook_variant_script(script, {**hv, "label": lbl})
            v_dir = ep_dir / "hook_variants" / lbl
            v_dir.mkdir(parents=True, exist_ok=True)
            (v_dir / "1_script.json").write_text(json.dumps(vp, indent=2) + "\n", encoding="utf-8")
            variant_files.append(f"hook_variants/{lbl}/1_script.json")

    meta = script.get("social_metadata") or {}
    tags = " ".join(lint["clean_tags"])
    bd_str = " | ".join(f"{k}: `{v}`" for k, v in lint["breakdown"].items())
    qa_line = (
        f"QA `{qa_doc.get('status', 'PENDING')}` | LUFS `{ebur.get('integrated_lufs', 'n/a')}` | "
        f"VMAF `{g4.get('vmaf_mean', 'n/a')}` | OCR `{g4.get('hostile_ocr_legible_frames_pct', 'n/a')}%`"
        if qa_doc else "QA `PENDING` (run Stage 4 `scripts.qa`)"
    )
    f0_px = pixel_checks.get("frame0") or {}
    px_line = (
        f"\n- **Visual Proof Sheet:** `4_visual_audit_sheet.png` | Frame-0 Squint Spread `{f0_px.get('squint_contrast_spread')}` | Right-Rail Std `{f0_px.get('right_rail_std')}`"
        if f0_px else ""
    )
    warn_block = ("\n## Pre-Render Viral Lint Warnings\n" + "\n".join(f"- {w}" for w in lint["warnings"]) + "\n") if lint["warnings"] else ""
    var_block = (
        "\n## Trial Reel A/B Hook Matrix (Test T+0h -> Promote Winner T+4h via `growth_ops.py log-ab`)\n"
        "| Variant | Script Path | Opening Hook |\n|---|---|---|\n"
        f"| `control` | `1_script.json` | {script['stages'][0]['beats'][0].get('text', '')} |\n"
        + "\n".join(variant_rows) + "\n"
    ) if variant_rows else ""
    srcs = script.get("sources") or []
    src_block = ("\n## Verified Sources\n" + "\n".join(f"- {s.get('label', 'Source')}: {s.get('url', '')}" for s in srcs) + "\n") if srcs else ""

    send_persona = meta.get("send_persona") or "Friend / partner / coworker affected by this hidden cost"
    story_teaser = meta.get("story_teaser") or "New Exhibit B dossier just dropped — check this math before paying it again."
    pack_md = (
        f"# {script.get('title', script['episode_id'])}\n\n"
        f"- **Episode ID:** `{script['episode_id']}` | **Viral Craft Score:** `{lint['viral_score']}/100` ({bd_str})\n"
        f"- **Spoken Craft:** FK Grade `{lint['fk_grade_level']}` | Specificity `{lint['specificity_per_50w']}/50w` | {qa_line}{px_line}\n"
        f"- **Deliverables:** `4_video.mp4` | `4_cover.png` (9:16) | `4_cover_4x5.png` (4:5 IG Grid) | `4_captions.srt` | `4_carousel_01..06.png`\n"
        f"- **Target DM-Send Persona:** {send_persona}\n"
        f"{warn_block}{var_block}\n"
        f"## 48-Hour Launch Sequence\n"
        f"1. **T+0h (Native Upload):** Upload `4_video.mp4` natively to IG Trial Reels, YT Shorts (+ `4_captions.srt`), and TikTok.\n"
        f"2. **T+2m (Comment + Story):** Post the Pinned Comment and share `4_cover_4x5.png` to Story: *\"{story_teaser}\"*\n"
        f"3. **T+4h (A/B Winner):** If testing hooks, run `python3 -m scripts.growth_ops log-ab` and promote the winner to Main IG Grid with `4_cover_4x5.png`.\n"
        f"4. **T+24h (Save Multiplier):** Publish `4_carousel_01..06.png` to IG Feed & TikTok Photo Mode.\n"
        f"5. **T+48h (Closed-Loop Log):** Log Insights via `python3 -m scripts.growth_ops log` and run `diagnose` / `rebalance`.\n\n"
        f"## Instagram Reels\n> **125-char feed fold:** {lint['ig_fold_preview']}\n\n"
        f"{meta.get('instagram_caption', '')}\n\n{tags}\n\n"
        f"- **SEO Alt-Text:** `{meta.get('alt_text') or script.get('title', '')}`\n\n"
        f"## YouTube Shorts\n**{meta.get('youtube_title') or script.get('title', '')}**\n\n"
        f"{meta.get('youtube_description', '')}\n\n{tags}\n\n"
        f"## TikTok\n{meta.get('tiktok_caption', '')}\n\n{tags}\n\n"
        f"## Pinned Comment\n> {meta.get('pinned_comment', '')}\n"
        f"{src_block}"
    )
    (ep_dir / "4_post_pack.md").write_text(pack_md, encoding="utf-8")
    written.append("4_post_pack.md")
    return {
        "status": "OK",
        "episode_id": script["episode_id"],
        "viral_score": lint["viral_score"],
        "written": written,
        "variant_scripts": variant_files,
        "pixel_checks": pixel_checks,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Build 4_captions.srt, 4_cover_4x5.png, 4_post_pack.md (+ optional hook_variants).")
    ap.add_argument("script_path", type=Path)
    ap.add_argument("--emit-variants", action="store_true", help="Write validated hook_variants/<label>/1_script.json copies.")
    args = ap.parse_args()
    out = generate_post_pack(args.script_path, emit_variants=args.emit_variants)
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
