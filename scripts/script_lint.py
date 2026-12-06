#!/usr/bin/env python3
"""Pre-render 7-Dimension Anti-Slop, Spoken Craft & Exact-Math Linter for 1_script.json.

Adapted from social-media-video-agent for Exhibit B Studio (v5.4-frozen):
- <15 ms local CPU ($0.00), zero network calls, zero extra dependencies.
- Checks: hook craft, AI-slop ban + Flesch-Kincaid Grade + cadence variance,
  pacing, specificity + DM-send shareability, 80/20 craft + history rotation,
  AST-safe 28-digit Decimal math formulas, and seamless loop discipline.
"""
from __future__ import annotations

import argparse
import ast
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
import json
import operator
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np

from scripts.scene_grammar import DEFAULT_HISTORY_PATH, interpolate_computed_values

getcontext().prec = 28

FILLER_TAGS = frozenset({
    "#fyp", "#viral", "#explore", "#reels", "#trending",
    "#instagood", "#foryou", "#foryoupage", "#viralreels", "#shorts",
})
CTA_RE = re.compile(r"(?i)\b(?:save this|share this|send this|follow (?:me|us|for)|comment\b|dm me|link in bio)\b")
BAIT_CTA_RE = re.compile(
    r"(?i)\b(?:like and subscribe|smash that|comment yes|drop a |follow for more|share this with \d|link in bio)\b"
)
WEAK_OPENER_RE = re.compile(
    r"(?i)^\s*(?:so|and|but|or|well|hey\s+guys|hi\s+everyone|welcome\s+back|"
    r"in\s+this\s+video|today\s+we(?:'re|\s+are)|let's\s+talk\s+about|did\s+you\s+know)\b"
)
AI_SLOP_RE = re.compile(
    r"(?i)\b(?:delve|tapestry|testament|paramount|multifaceted|intricate|realm|nuanced|game[- ]changer|"
    r"quietly\s+reshaping|quietly\s+revolutionizing|unlock\s+the\s+power|elevate\s+your|"
    r"here(?:'s|\s+is)\s+the\s+(?:dark\s+)?truth|the\s+dark\s+truth|most\s+people\s+don'?t\s+realize|"
    r"nobody\s+talks\s+about\s+this|let'?s\s+break\s+it\s+down|buckle\s+up|you\s+won'?t\s+believe|"
    r"wait\s+until\s+the\s+end|in\s+a\s+world\s+where|what\s+if\s+i\s+told\s+you)\b"
)
SPECIFIC_RE = re.compile(r"(?:\$?\d[\d.,]*[kKmMbBtT%]?|\b(?:19|20)\d{2}\b|\b[A-Z][a-z]{2,}\b)")
_BIN_OPS: dict[type[ast.AST], Any] = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow,
}
_UNARY_OPS: dict[type[ast.AST], Any] = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _count_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def compute_fk_grade(text: str) -> float:
    """Compute Flesch-Kincaid Grade Level for spoken clarity (sweet spot: 5.5 - 9.0)."""
    sents = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    words = re.findall(r"[A-Za-z]+", text)
    if not sents or len(words) < 6:
        return 6.5
    syl = sum(_count_syllables(w) for w in words)
    grade = 0.39 * (len(words) / len(sents)) + 11.8 * (syl / len(words)) - 15.59
    return round(max(1.0, min(18.0, grade)), 1)


def _eval_decimal_expr(expr: str, env: dict[str, Decimal]) -> Decimal:
    """AST-safe 28-digit Decimal arithmetic evaluator (zero eval() risk)."""
    def _go(node: ast.AST) -> Decimal:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return Decimal(str(node.value))
        if isinstance(node, ast.Name) and node.id in env:
            return env[node.id]
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](_go(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            left, right = _go(node.left), _go(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > Decimal("20"):
                raise ValueError(f"Exponent {right} exceeds safe bound (20)")
            return _BIN_OPS[type(node.op)](left, right)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("round", "abs"):
            args = [_go(a) for a in node.args]
            if node.func.id == "abs" and len(args) == 1:
                return abs(args[0])
            if node.func.id == "round" and len(args) in (1, 2):
                digits = int(args[1]) if len(args) == 2 else 0
                q = Decimal("1") if digits <= 0 else Decimal("1").scaleb(-digits)
                return args[0].quantize(q, rounding=ROUND_HALF_UP)
        raise ValueError(f"Unsupported math node: {type(node).__name__}")
    return _go(ast.parse(expr, mode="eval").body)


def verify_computed_formulas(formulas: dict[str, Any] | None) -> list[str]:
    """Verify exact 28-digit Decimal math specs in script['computed_formulas']."""
    errs: list[str] = []
    env: dict[str, Decimal] = {}
    for k, spec in (formulas or {}).items():
        if not isinstance(spec, dict) or "expr" not in spec or "expected" not in spec:
            errs.append(f"invalid formula spec '{k}': expected object with 'expr' and 'expected'")
            continue
        try:
            actual = _eval_decimal_expr(str(spec["expr"]), env)
            expected = Decimal(str(spec["expected"]))
            tol = Decimal(str(spec.get("tol", "0.01")))
            if abs(actual - expected) > tol:
                errs.append(f"math mismatch '{k}': {spec['expr']} = {actual} != expected {expected} (tol={tol})")
            else:
                env[str(k)] = actual
        except (ValueError, SyntaxError, InvalidOperation, ZeroDivisionError) as exc:
            errs.append(f"invalid math expr '{k}': {exc}")
    return errs


def _extract_frame0_headline(script: dict[str, Any]) -> str:
    stages = script.get("stages") or []
    if not stages:
        return ""
    s0 = stages[0]
    computed = script.get("computed_values") or {}
    sg = s0.get("scene_graph") or {}
    beats = s0.get("beats") or []
    b0_id = str(beats[0].get("beat_id", "")) if beats else ""
    for actor in sg.get("actors") or []:
        if str(actor.get("enter_beat") or b0_id) != b0_id:
            continue
        for key in ("headline_serif", "quote", "value", "eyebrow"):
            val = actor.get(key)
            if isinstance(val, str) and val.strip():
                return str(interpolate_computed_values(val, computed)).strip()
    cov_hl = str((script.get("cover") or {}).get("headline") or "").strip()
    return str(interpolate_computed_values(cov_hl, computed)).strip()


def _load_recent_history(history_path: Path, n: int = 5) -> list[dict[str, Any]]:
    if not history_path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for ln in history_path.read_text(encoding="utf-8").splitlines()[-n:]:
        if ln.strip():
            try:
                rows.append(json.loads(ln))
            except json.JSONDecodeError as exc:
                print(f"[script_lint] skipping malformed history line: {exc}", file=sys.stderr)
    return rows


def lint_script(script: dict[str, Any], *, history_path: Path = DEFAULT_HISTORY_PATH) -> dict[str, Any]:
    """Score viral readiness & craft (0-100) across 7 dimensions for 1_script.json."""
    warns: list[str] = []
    dims = {"hook": 100, "pacing": 100, "shareability": 100, "craft": 100, "math": 100, "voice_clarity": 100, "loop": 100}
    score = 100

    def deduct(dim: str, pts: int, msg: str) -> None:
        nonlocal score
        warns.append(msg)
        score -= pts
        dims[dim] = max(0, dims[dim] - min(100, pts * 4))

    stages = script.get("stages") or []
    beats = [b for st in stages for b in (st.get("beats") or [])]
    meta = script.get("social_metadata") or {}
    all_nar = " ".join(str(b.get("text", "")).strip() for b in beats if str(b.get("text", "")).strip())
    words_all = all_nar.split()

    # 1. Hook (4-Axis Frame-0 check)
    h0 = _extract_frame0_headline(script)
    b0_text = str(beats[0].get("text", "")).strip() if beats else ""
    if h0:
        if len(h0.split()) > 10:
            deduct("hook", 7, f"Frame-0 headline is {len(h0.split())} words (aim <=8, max 10)")
        if h0.endswith("?") and re.search(r"\d", h0):
            deduct("hook", 4, "avoid '?' stat-upspeak in Frame-0 headline (state tension declaratively)")
        if b0_text and h0.lower().rstrip(".!?") == b0_text.lower().rstrip(".!?"):
            deduct("hook", 5, "Frame-0 headline repeats B01 narration verbatim (make visual complementary)")
    if b0_text:
        if WEAK_OPENER_RE.match(b0_text):
            deduct("hook", 10, f"B01 opens with weak/throat-clearing filler: '{b0_text}'")
        if len(b0_text.split()) > 13:
            deduct("hook", 5, f"B01 narration is {len(b0_text.split())} words (aim <=11 for <=3.2s hook)")

    # 2. Voice clarity (AI-Slop Ban + Flesch-Kincaid + Cadence Variance)
    ig_cap = str(meta.get("instagram_caption") or "").strip()
    all_text = f"{all_nar} {h0} {script.get('title', '')} {ig_cap}"
    slop_hits = sorted({m.group(0).lower() for m in AI_SLOP_RE.finditer(all_text)})
    if slop_hits:
        deduct("voice_clarity", min(15, 6 + 3 * len(slop_hits)),
               f"AI-slop cliché detected ({', '.join(slop_hits[:5])}) — rewrite in sharp concrete spoken English")
    fk_grade = compute_fk_grade(all_nar) if all_nar else 6.5
    if len(words_all) >= 20 and fk_grade > 10.5:
        deduct("voice_clarity", 5, f"spoken Flesch-Kincaid grade is {fk_grade} (simplify to Grade 5.5-9.0)")
    sents = [s.strip() for s in re.split(r"[.!?]+", all_nar) if s.strip()]
    sent_lens = [len(s.split()) for s in sents]
    if sent_lens:
        avg_sw = sum(sent_lens) / len(sent_lens)
        if avg_sw > 19.0:
            deduct("pacing", 5, f"average sentence length is {avg_sw:.1f} words (tighten to 9-15)")
        if len(sent_lens) >= 5 and float(np.std(sent_lens)) < 1.8:
            deduct("voice_clarity", 3, "flat uniform sentence rhythm (alternate 12-16w setups with 3-6w hammers)")

    # 3. Pacing & Craft (80/20 polarity + history anti-template)
    if len(stages) < 4:
        deduct("pacing", 5, f"only {len(stages)} stages (aim 4-6 for sustained visual velocity)")
    for bt in beats[1:]:
        nw = len(str(bt.get("text", "")).split())
        if nw > 19:
            deduct("pacing", 4, f"{bt.get('beat_id', '?')} has {nw} words (>19 word spoken beat budget)")
    worlds = {str(st.get("world", "")) for st in stages}
    if len(stages) >= 3 and "slate" not in worlds:
        deduct("craft", 6, "no Prussian-Slate Noir twist stage (maintain 80/20 paper-to-slate contrast)")
    hist = _load_recent_history(history_path, n=5)
    ep_id = str(script.get("episode_id", ""))
    prior = [h for h in hist if h.get("episode_id") != ep_id]
    if len(prior) >= 3 and stages:
        w0 = str(stages[0].get("world", ""))
        arc0 = str((script.get("audio_mood") or {}).get("arc", ""))
        if all(h.get("opening_world") == w0 and h.get("score_arc") == arc0 for h in prior[-3:] if h.get("opening_world")):
            deduct("craft", 4, "last 3 episodes share identical opening world + score arc (rotate to beat anti-template filters)")

    # 4. Shareability (specificity + DM-send reflex + platform metadata hygiene)
    wc = max(1, len(words_all))
    spec_density = round(len(SPECIFIC_RE.findall(all_nar)) / (wc / 50.0), 2)
    if wc >= 30 and spec_density < 1.5:
        deduct("shareability", 6, f"low specificity density ({spec_density}/50w; add concrete figures, dates, or names)")
    if BAIT_CTA_RE.search(all_nar) or BAIT_CTA_RE.search(ig_cap):
        deduct("shareability", 6, "engagement-bait CTA detected (remove hype/follow-begging)")
    raw_tags = [str(t).strip() for t in (meta.get("hashtags") or []) if str(t).strip()]
    clean_tags = [t for t in raw_tags if t.lower() not in FILLER_TAGS][:5]
    if len(clean_tags) < len(raw_tags):
        deduct("shareability", 4, "hashtags trimmed to <=5 non-filler tags (2026 IG cap)")
    if len(set(m.group(0).lower() for m in CTA_RE.finditer(ig_cap))) > 1:
        deduct("shareability", 5, "instagram_caption stacks multiple CTAs (pick 1 single CTA)")
    yt_title = str(meta.get("youtube_title") or script.get("title") or "").strip()
    if len(yt_title) > 65:
        deduct("shareability", 3, f"youtube_title is {len(yt_title)} chars (keep <=60 for mobile)")
    if meta:
        if not str(meta.get("send_persona") or "").strip():
            deduct("shareability", 4, "social_metadata.send_persona missing (name exact DM recipient + 1-line text)")
        if not str(meta.get("pinned_comment") or "").strip():
            deduct("shareability", 3, "social_metadata.pinned_comment missing (add debate or Part-2 binge prompt)")
    fold = ig_cap[:125] + ("... more" if len(ig_cap) > 125 else "")

    # 5. Exact Math (28-digit Decimal formula verifier)
    math_errs = verify_computed_formulas(script.get("computed_formulas"))
    for me in math_errs:
        deduct("math", 15, me)

    # 6. Seamless Loop Discipline
    last_nar = str(beats[-1].get("text", "")).lower() if beats else ""
    if "thanks for watching" in last_nar:
        deduct("loop", 8, "avoid 'thanks for watching' outro (kills seamless replay loop)")
    if not (script.get("loop_bridge") or {}).get("enabled") and len(beats) >= 2:
        b0_toks = {re.sub(r"[^a-z0-9]", "", w.lower()) for w in b0_text.split() if len(w) >= 4}
        end_toks = {re.sub(r"[^a-z0-9]", "", w.lower()) for w in last_nar.split() if len(w) >= 4}
        if not (b0_toks & end_toks) and not last_nar.endswith("..."):
            deduct("loop", 5, "no loop_bridge and closing beat neither bridges syntactically nor echoes a hook keyword")

    return {
        "episode_id": ep_id,
        "viral_score": max(0, min(100, score)),
        "breakdown": dims,
        "fk_grade_level": fk_grade,
        "specificity_per_50w": spec_density,
        "slop_hits": slop_hits,
        "math_errors": math_errs,
        "clean_tags": clean_tags,
        "ig_fold_preview": fold,
        "warnings": warns,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="7-Dimension Anti-Slop, Craft & Decimal-Math Linter for 1_script.json.")
    ap.add_argument("script_path", type=Path)
    ap.add_argument("--strict", action="store_true", help="Exit 1 if viral_score < 75 or slop_hits non-empty.")
    args = ap.parse_args()
    script = json.loads(args.script_path.read_text(encoding="utf-8"))
    report = lint_script(script)
    print(json.dumps(report, indent=2))
    if report["math_errors"]:
        return 1
    if args.strict and (report["viral_score"] < 75 or report["slop_hits"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
