#!/usr/bin/env python3
"""Closed-loop 0-to-100K Faceless Growth OS CLI for Exhibit B Studio (pure stdlib, <= 350 lines).

Commands: init | score-topics | add-outlier | log | log-ab | rebalance | diagnose | schedule
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

PILLAR_TEMPLATES = (("Hidden Mechanism", "paper", "Design Conspiracy"), ("Receipt / Teardown", "paper", "Hidden Cost Receipt"), ("Contrarian Reversal", "slate", "Contrarian Myth Strike"))
HOOK_ROTATION = (
    "Design Conspiracy", "Hidden Cost Receipt", "Contrarian Myth Strike", "Smoking-Gun Clause", "Absurd Math Delta",
    "Before/After Visual Proof", "Supply-Chain Paradox", "Silent Status Signal", "Time-Compressed Turning Point", "Specific Identity Mirror",
)
SCORE_ARC_ROTATION = ("noir_investigative", "daylight_investigative", "ledger_tension", "quiet_elegy")
MILESTONES_60D = (
    {"day": 14, "phase": "calibration", "target_followers": 3_000}, {"day": 30, "phase": "amplification", "target_followers": 20_000},
    {"day": 45, "phase": "compounding", "target_followers": 55_000}, {"day": 60, "phase": "compounding", "target_followers": 100_000},
)
SWIPE_HDR = "# Winning Hook Swipe File\n\n| Date | Episode | Platform | Archetype | 3s Hold | Sends/Reach | Winning Hook |\n|---|---|---|---|---|---|---|\n"


def _ep_key(ep: Any) -> str:
    return head if (head := (s := str(ep or "")).split("_", 1)[0].lower()).startswith("ep") and head[2:].isdigit() else s

def _read_jsonl(path: Path, *, latest_by_ep_plat: bool = False) -> list[dict[str, Any]]:
    rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()] if path.exists() else []
    if not latest_by_ep_plat:
        return rows
    seen: dict[tuple[Any, Any], dict[str, Any]] = {}
    for r in rows:
        if "_hook_" not in str(r.get("episode") or ""):
            k = (_ep_key(r.get("episode")), r.get("platform")); seen.pop(k, None); seen[k] = r
    return list(seen.values())


def cmd_init(workspace: Path, handle: str = "@EXHIBITB", niche: str = "US Hidden Money & Consumer Math") -> dict[str, Any]:
    workspace.mkdir(parents=True, exist_ok=True)
    today = dt.date.today()
    cal_p = workspace / "series_calendar.json"
    if not cal_p.exists():
        sprint = [{
            "day": d, "episode_id": f"ep{d:03d}", "date": (today + dt.timedelta(days=d - 1)).isoformat(),
            "status": "planned", "priority": "NORMAL", "pillar": PILLAR_TEMPLATES[(d - 1) % 3][0],
            "opening_world": PILLAR_TEMPLATES[(d - 1) % 3][1],
            "score_arc": SCORE_ARC_ROTATION[(d - 1) % len(SCORE_ARC_ROTATION)],
            "hook_archetype": HOOK_ROTATION[(d - 1) % len(HOOK_ROTATION)],
            "trial_reel_ab": (d % 3 == 0), "carousel_companion": (d % 2 == 1), "topic": "",
        } for d in range(1, 61)]
        cal_p.write_text(json.dumps({"handle": handle, "niche": niche, "milestones": list(MILESTONES_60D), "sprint": sprint}, indent=2) + "\n", encoding="utf-8")
    for fn, default in (("hook_swipe_file.md", SWIPE_HDR), ("performance_log.jsonl", ""), ("outliers.jsonl", ""), ("topic_backlog.json", "[]\n")):
        p = workspace / fn
        if not p.exists():
            p.write_text(default, encoding="utf-8")
    return {"status": "INITIALIZED", "workspace": str(workspace), "handle": handle, "days": 60}


def score_topic(item: dict[str, Any]) -> dict[str, Any]:
    """Score a candidate topic across the 5 Viral Multipliers (0-20 each -> 0-100)."""
    keys = ("everyday_villain", "math_delta", "frame0_visual", "dm_send_reflex", "sequel_depth")
    vals = {k: max(0, min(20, int(item.get(k, 10)))) for k in keys}
    total = sum(vals.values())
    return {**item, **vals, "viral_score": total, "verdict": "PRIORITY" if total >= 88 else ("GREENLIGHT" if total >= 76 else "HOLD")}


def _merge_backlog(workspace: Path, ranked: list[dict[str, Any]]) -> list[dict[str, Any]]:
    bp = workspace / "topic_backlog.json"
    existing = json.loads(bp.read_text(encoding="utf-8")) if bp.exists() else []
    by_topic = {str(x.get("topic", "")).strip().lower(): x for x in existing if x.get("topic")}
    for item in ranked:
        by_topic[str(item.get("topic", "")).strip().lower()] = item
    merged = sorted(by_topic.values(), key=lambda x: (-int(x.get("viral_score", 0)), str(x.get("topic", ""))))
    bp.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    return merged


def cmd_score_topics(workspace: Path, candidates_json: Path) -> list[dict[str, Any]]:
    workspace.mkdir(parents=True, exist_ok=True)
    return _merge_backlog(workspace, [score_topic(it) for it in json.loads(candidates_json.read_text(encoding="utf-8"))])


def cmd_add_outlier(
    workspace: Path, *, topic: str, outlier_views: int, channel_avg_views: int,
    hook: str = "", pillar: str = "Hidden Mechanism", source_url: str = "",
) -> dict[str, Any]:
    workspace.mkdir(parents=True, exist_ok=True)
    mult = round(outlier_views / max(1, channel_avg_views), 2)
    is_breakout = mult >= 5.0
    row = {
        "date": dt.date.today().isoformat(), "topic": topic, "pillar": pillar, "hook": hook,
        "outlier_views": outlier_views, "channel_avg_views": channel_avg_views,
        "outlier_multiplier": mult, "breakout_outlier": is_breakout, "source_url": source_url,
    }
    with (workspace / "outliers.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    base = 18 if is_breakout else (16 if mult >= 3.0 else 13)
    queued = score_topic({
        "topic": topic, "pillar": pillar, "hook": hook, "outlier_multiplier": mult,
        "everyday_villain": base, "math_delta": base, "frame0_visual": base,
        "dm_send_reflex": min(20, base + 1), "sequel_depth": 16,
    })
    _merge_backlog(workspace, [queued])
    return {**row, "queued_score": queued["viral_score"], "verdict": queued["verdict"]}


def diagnose_episode(row: dict[str, Any]) -> tuple[str, str]:
    """Pinpoint the exact failing funnel filter with Exhibit B v5.4-frozen prescriptions."""
    views, hold3s, avg_w = max(1, int(row.get("views", 0))), float(row.get("hold3s", 0.0)), float(row.get("avg_watch", 0.0))
    viewed_pct, drop_s = row.get("viewed_pct"), row.get("drop_second")
    sends_pct, follow_pct = (float(row.get("sends", 0)) / views) * 100.0, (float(row.get("follows", 0)) / views) * 100.0
    drop_hint = f" (add visual shift/mutate_beat at t={max(1.5, float(drop_s) - 1.0):.1f}s)" if drop_s else ""
    if hold3s < 64.0 or (viewed_pct is not None and float(viewed_pct) < 70.0):
        return "HOOK_LEAK", "Switch S1 to bold cold_open + 60-70% matte gouache prop, tighten B01 <=11w, test Trial Reel hook_variants."
    if avg_w < 68.0:
        return "RETENTION_LEAK", f"Mid-video drop{drop_hint}: enforce <=4.5s focal turns, sharpen Slate Noir pre_silence_ms twist & loop_bridge."
    if sends_pct < 1.3:
        return "SEND_LEAK", "Strong watch time, weak DM share: sharpen everyday villain + send_persona + screenshotable receipt_card/chart_plot."
    if views >= 20_000 and follow_pct < 0.50:
        return "FUNNEL_LEAK", "High reach, low follows: lock clean EXHIBIT B eyebrow, upload 4_cover_4x5.png grid covers, pin top 3 Reels."
    if sends_pct >= 2.2 and avg_w >= 88.0:
        return "BREAKOUT_WINNER", "WINNER: auto-queued 2 HIGH_SEQUEL slots in winning pillar + hook; ship 4_carousel_01..06.png at T+24h and rebalance."
    if sends_pct >= 1.6 and avg_w >= 80.0:
        return "VIRAL_CONTENDER", "Strong contender: spin 2 Trial Reel hook_variants via post_pack.py --emit-variants to push Sends/Reach >=2.5%."
    return "SOLID_PERFORMER", "Healthy baseline: test alternate Trial Reel hooks and sharpen Act-3 proof visual."


def _append_swipe(workspace: Path, episode: str, platform: str, archetype: str, hold3s: float, sends_pct: float, hook: str) -> None:
    if not hook:
        return
    swipe = workspace / "hook_swipe_file.md"
    if not swipe.exists():
        swipe.write_text(SWIPE_HDR, encoding="utf-8")
    with swipe.open("a", encoding="utf-8") as fh:
        fh.write(f"| {dt.date.today().isoformat()} | `{episode}` | {platform} | {archetype} | {hold3s:.0f}% | {sends_pct:.2f}% | {' '.join(hook.split()).replace('|', '/')} |\n")


def _sync_calendar_on_log(workspace: Path, row: dict[str, Any]) -> int:
    cal_p, ep_id = workspace / "series_calendar.json", str(row["episode"])
    if not cal_p.exists() or "_hook_" in ep_id:
        return 0
    cal = json.loads(cal_p.read_text(encoding="utf-8"))
    sprint = cal.get("sprint") or []
    for ep in sprint:
        cid = str(ep.get("episode_id") or "")
        if cid and (cid == ep_id or ep_id.startswith(f"{cid}_") or cid.startswith(f"{ep_id}_")):
            m = ep["metrics"] if isinstance(ep.get("metrics"), dict) and "views" not in ep["metrics"] else {}
            ep.update({"episode_id": ep_id if len(ep_id) >= len(cid) else cid, "status": "published", "metrics": {**m, row["platform"]: {k: row[k] for k in ("views", "hold3s", "avg_watch", "sends_pct", "follows", "tier")}}})
            if row.get("hook") and not ep.get("topic"):
                ep["topic"] = row["hook"][:80]
            break
    sequels = 0
    if row["tier"] == "BREAKOUT_WINNER" and not any(f"to {ep_id} (" in str(ep.get("topic", "")) for ep in sprint):
        for ep in sprint:
            if ep.get("status") == "planned" and ep.get("priority") != "HIGH_SEQUEL":
                sequels += 1
                ep.update({
                    "priority": "HIGH_SEQUEL", "pillar": row["pillar"], "hook_archetype": row["hook_type"],
                    "trial_reel_ab": True, "carousel_companion": True,
                    "topic": f"SEQUEL #{sequels} to {ep_id} ({row['pillar']} // {row['hook_type']})",
                })
                if sequels >= 2:
                    break
    cal_p.write_text(json.dumps(cal, indent=2) + "\n", encoding="utf-8")
    return sequels


def cmd_log(workspace: Path, args: argparse.Namespace) -> dict[str, Any]:
    workspace.mkdir(parents=True, exist_ok=True)
    views = max(1, int(args.views))
    row: dict[str, Any] = {
        "date": dt.date.today().isoformat(), "episode": args.episode, "platform": args.platform,
        "pillar": args.pillar, "hook_type": args.hook_type, "hook": args.hook,
        "views": args.views, "hold3s": args.hold3s, "viewed_pct": args.viewed_pct,
        "avg_watch": args.avg_watch, "drop_second": args.drop_second,
        "sends": args.sends, "saves": args.saves, "follows": args.follows,
        "sends_pct": round(args.sends / views * 100.0, 2),
        "saves_pct": round(args.saves / views * 100.0, 2),
        "follow_pct": round(args.follows / views * 100.0, 2),
    }
    row["tier"], row["diagnosis"] = diagnose_episode(row)
    with (workspace / "performance_log.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    row["sequels_auto_queued"] = _sync_calendar_on_log(workspace, row)
    if args.hook and (row["sends_pct"] >= 2.0 or (args.hold3s >= 76.0 and args.avg_watch >= 88.0)):
        _append_swipe(workspace, args.episode, args.platform, args.hook_type, args.hold3s, row["sends_pct"], args.hook)
    return row


def cmd_log_ab(workspace: Path, episode: str, variants: list[str], hooks: list[str] | None = None) -> dict[str, Any]:
    """Evaluate Trial Reel A/B variants: Composite = hold3s * sends_pct (>=300 views, >=15% lift)."""
    if len(variants) < 2:
        raise ValueError("Need at least 2 --variant specs for an A/B test")
    workspace.mkdir(parents=True, exist_ok=True)
    hooks_map = {k.strip().lower(): v.strip() for h in (hooks or []) if ":" in h for k, v in [h.split(":", 1)]}
    parsed = []
    for spec in variants:
        parts = spec.split(":")
        if len(parts) < 4:
            raise ValueError(f"Invalid --variant '{spec}'; expected label:views:hold3s:sends_pct[:avg_watch]")
        lbl, v_n, h3, sp = parts[0].strip().lower(), int(parts[1]), float(parts[2]), float(parts[3])
        aw = float(parts[4]) if len(parts) >= 5 else 80.0
        parsed.append({"label": lbl, "views": v_n, "hold3s": h3, "sends_pct": sp, "avg_watch": aw,
                       "composite": round(h3 * sp, 2), "hook": hooks_map.get(lbl, "")})
    parsed.sort(key=lambda x: x["composite"], reverse=True)
    best, runner = parsed[0], parsed[1]
    lift = round(((best["composite"] - runner["composite"]) / max(runner["composite"], 0.01)) * 100.0, 1)
    confident = all(v["views"] >= 300 for v in parsed) and lift >= 15.0
    res = {
        "date": dt.date.today().isoformat(), "episode": episode, "winner": best["label"],
        "lift_over_runner_up_pct": lift, "statistically_clear": confident,
        "promote_video": "4_video.mp4" if best["label"] == "control" else f"hook_variants/{best['label']}/4_video.mp4",
        "promote_cover": "4_cover_4x5.png" if best["label"] == "control" else f"hook_variants/{best['label']}/4_cover_4x5.png",
        "variants": parsed,
    }
    with (workspace / "ab_results.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(res) + "\n")
    if confident and best["hook"]:
        _append_swipe(workspace, f"{episode}:{best['label']}", "ig-trial", "Trial-AB-Winner", best["hold3s"], best["sends_pct"], best["hook"])
    return res


def cmd_rebalance(workspace: Path) -> dict[str, Any]:
    """Shift remaining planned slots (preserving HIGH_SEQUEL) from 33/33/33 -> 70/20/10 winner compounding."""
    cal_p = workspace / "series_calendar.json"
    if not cal_p.exists():
        raise FileNotFoundError(f"Missing {cal_p}; run 'init' first.")
    rows = _read_jsonl(workspace / "performance_log.jsonl", latest_by_ep_plat=True)
    if not rows:
        return {"rebalanced_slots": 0, "reason": "No performance_log.jsonl data yet."}
    by_p: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows[-14:]:
        by_p[r.get("pillar") or "Hidden Mechanism"].append(r)
    ranked = sorted(by_p, key=lambda k: sum(x["sends_pct"] * x["avg_watch"] for x in by_p[k]) / len(by_p[k]), reverse=True)
    ranked.extend(nm for nm, _, _ in PILLAR_TEMPLATES if nm not in ranked)
    p1, p2, p3 = ranked[0], ranked[1], ranked[2]
    world_map = {nm: w for nm, w, _ in PILLAR_TEMPLATES}
    pattern = (p1, p1, p2, p1, p1, p1, p2, p1, p1, p3)
    cal = json.loads(cal_p.read_text(encoding="utf-8"))
    changed = 0
    for ep in cal.get("sprint") or []:
        if ep.get("status") == "planned" and ep.get("priority") != "HIGH_SEQUEL":
            tp = pattern[changed % len(pattern)]
            ep.update({"pillar": tp, "opening_world": world_map.get(tp, "paper"), "score_arc": SCORE_ARC_ROTATION[changed % len(SCORE_ARC_ROTATION)]})
            changed += 1
    cal_p.write_text(json.dumps(cal, indent=2) + "\n", encoding="utf-8")
    return {"rebalanced_slots": changed, "allocation": {"70%": p1, "20%": p2, "10%": p3}}


def cmd_diagnose(workspace: Path) -> dict[str, Any]:
    """Rank pillars, hooks & platforms (all-time + rolling last-7) and emit weekly_postmortem.md."""
    rows = _read_jsonl(workspace / "performance_log.jsonl", latest_by_ep_plat=True)
    if not rows:
        return {"episodes_logged": 0, "status": "NO_DATA", "next_action": "Log T+48h Insights via growth_ops.py log."}
    _agg = lambda sub: {
        "n": len(sub), "views": (tv := sum(r["views"] for r in sub)), "follows": (tf := sum(r["follows"] for r in sub)),
        "avg_hold3s": round(sum(r["hold3s"] for r in sub) / len(sub), 1),
        "avg_watch": round(sum(r["avg_watch"] for r in sub) / len(sub), 1),
        "avg_sends_pct": round(sum(r["sends_pct"] for r in sub) / len(sub), 2),
        "follow_conv_pct": round((tf / max(1, tv)) * 100.0, 3),
    }
    all_agg, rec_agg = _agg(rows), _agg(rows[-7:])
    by_p, by_h, by_pl, tiers = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(int)
    for r in rows:
        by_p[r.get("pillar") or "Unspecified"].append(r)
        by_h[r.get("hook_type") or "Unspecified"].append(r)
        by_pl[r.get("platform") or "ig"].append(r)
        tiers[r.get("tier", "SOLID_PERFORMER")] += 1
    _rank = lambda grp: sorted(
        [{"name": k, "n": len(v), "avg_views": int(sum(x["views"] for x in v) / len(v)),
          "avg_sends_pct": round(sum(x["sends_pct"] for x in v) / len(v), 2),
          "avg_watch": round(sum(x["avg_watch"] for x in v) / len(v), 1)} for k, v in grp.items()],
        key=lambda x: (x["avg_sends_pct"], x["avg_views"]), reverse=True,
    )
    p_rank, h_rank, pl_rank = _rank(by_p), _rank(by_h), _rank(by_pl)
    rem_f = max(0, 100_000 - all_agg["follows"])
    breakouts = max(0, math.ceil((rem_f / max(all_agg["follow_conv_pct"] / 100.0, 0.004)) / 1_500_000)) if rem_f else 0
    n_eps = max(1, len({_ep_key(r.get("episode")) for r in rows}))
    mi = next((i for i, m in enumerate(MILESTONES_60D) if n_eps <= m["day"]), len(MILESTONES_60D) - 1)
    pd, pf = (MILESTONES_60D[mi - 1]["day"], MILESTONES_60D[mi - 1]["target_followers"]) if mi else (0, 0)
    pace = "AHEAD_OF_100K_PACE" if all_agg["follows"] >= int(pf + (MILESTONES_60D[mi]["target_followers"] - pf) * min(1.0, (n_eps - pd) / max(1, MILESTONES_60D[mi]["day"] - pd))) else "BEHIND_PACE"
    top_leak = max(((k, v) for k, v in tiers.items() if k.endswith("_LEAK")), key=lambda kv: kv[1], default=("NONE", 0))[0]
    report = {"episodes_logged": len(rows), "sprint_pace_status": pace, "primary_bottleneck": top_leak, "all_time": all_agg, "rolling_last_7": rec_agg, "breakouts_1_5m_needed": breakouts, "top_pillar": p_rank[0], "top_hook": h_rank[0], "platforms": pl_rank}
    (workspace / "weekly_postmortem.md").write_text(
        f"# Weekly Growth Post-Mortem ({dt.date.today().isoformat()})\n\n"
        f"- **Pace:** `{pace}` (`{all_agg['follows']:,}` / `100,000` follows across `{len(rows)}` posts | `{all_agg['views']:,}` views)\n"
        f"- **All-Time:** Hold `{all_agg['avg_hold3s']}%` | Watch `{all_agg['avg_watch']}%` | Sends `{all_agg['avg_sends_pct']}%` | Follow Conv `{all_agg['follow_conv_pct']}%`\n"
        f"- **Last-7 Trend:** Hold `{rec_agg['avg_hold3s']}%` | Watch `{rec_agg['avg_watch']}%` | Sends `{rec_agg['avg_sends_pct']}%`\n"
        f"- **Primary Bottleneck:** `{top_leak}` | **Top Pillar:** `{p_rank[0]['name']}` | **Top Hook:** `{h_rank[0]['name']}` | **Breakouts Needed:** `{breakouts}`\n",
        encoding="utf-8",
    )
    return report


def cmd_schedule(workspace: Path, days: int = 14) -> dict[str, Any]:
    cal_p = workspace / "series_calendar.json"
    if not cal_p.exists():
        raise FileNotFoundError(f"Missing {cal_p}; run 'init' first.")
    planned = [ep for ep in (json.loads(cal_p.read_text(encoding="utf-8")).get("sprint") or []) if ep.get("status") == "planned"][:days]
    bp = workspace / "topic_backlog.json"
    backlog = json.loads(bp.read_text(encoding="utf-8")) if bp.exists() else []
    csv_p = workspace / "schedule.csv"
    cols = ["day", "date", "episode_id", "priority", "pillar", "opening_world", "score_arc", "hook_archetype", "trial_reel_ab", "carousel_companion", "topic"]
    with csv_p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows({k: ep.get(k, "") for k in cols} for ep in planned)
    nxt = planned[0] if planned else {}
    top_t = next((t for t in backlog if t.get("verdict") in ("PRIORITY", "GREENLIGHT")), backlog[0] if backlog else {})
    (workspace / "next_episode_brief.md").write_text(
        f"# Next Episode Brief — `{nxt.get('episode_id', 'TBD')}`\n\n"
        f"- **Priority:** `{nxt.get('priority', 'NORMAL')}` | **Pillar:** `{nxt.get('pillar', '')}` | **World/Arc:** `{nxt.get('opening_world', 'paper')}` / `{nxt.get('score_arc', '')}`\n"
        f"- **Hook:** `{nxt.get('hook_archetype', '')}` | **Trial A/B:** `{nxt.get('trial_reel_ab', False)}` | **Carousel:** `{nxt.get('carousel_companion', True)}`\n"
        f"- **Topic:** {nxt.get('topic') or top_t.get('topic') or '(select from topic_backlog.json)'}\n",
        encoding="utf-8",
    )
    return {"scheduled_days": len(planned), "schedule_csv": str(csv_p), "next_episode": nxt.get("episode_id")}


def main() -> int:
    ap = argparse.ArgumentParser(description="Exhibit B 0-to-100K Closed-Loop Growth OS CLI.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("workspace", type=Path); p.add_argument("--handle", default="@EXHIBITB"); p.add_argument("--niche", default="US Hidden Money & Consumer Math")
    p = sub.add_parser("score-topics"); p.add_argument("workspace", type=Path); p.add_argument("candidates_json", type=Path)
    p = sub.add_parser("add-outlier"); p.add_argument("workspace", type=Path); p.add_argument("--topic", required=True); p.add_argument("--outlier-views", type=int, required=True); p.add_argument("--channel-avg-views", type=int, required=True); p.add_argument("--hook", default=""); p.add_argument("--pillar", default="Hidden Mechanism"); p.add_argument("--source-url", default="")
    p = sub.add_parser("log"); p.add_argument("workspace", type=Path); p.add_argument("--episode", required=True); p.add_argument("--platform", default="ig", choices=["ig", "yt", "tt"]); p.add_argument("--pillar", default="Hidden Mechanism"); p.add_argument("--hook-type", default="Hidden Cost Receipt"); p.add_argument("--hook", default=""); p.add_argument("--views", type=int, required=True); p.add_argument("--hold3s", type=float, required=True); p.add_argument("--avg-watch", type=float, required=True); p.add_argument("--sends", type=int, default=0); p.add_argument("--saves", type=int, default=0); p.add_argument("--follows", type=int, default=0); p.add_argument("--viewed-pct", type=float, default=None); p.add_argument("--drop-second", type=float, default=None)
    p = sub.add_parser("log-ab"); p.add_argument("workspace", type=Path); p.add_argument("--episode", required=True); p.add_argument("--variant", action="append", required=True); p.add_argument("--hook", action="append", default=[])
    for nm in ("rebalance", "diagnose"):
        sub.add_parser(nm).add_argument("workspace", type=Path)
    p = sub.add_parser("schedule"); p.add_argument("workspace", type=Path); p.add_argument("--days", type=int, default=14)
    a = ap.parse_args()
    out = {
        "init": lambda: cmd_init(a.workspace, handle=a.handle, niche=a.niche),
        "score-topics": lambda: cmd_score_topics(a.workspace, a.candidates_json),
        "add-outlier": lambda: cmd_add_outlier(a.workspace, topic=a.topic, outlier_views=a.outlier_views, channel_avg_views=a.channel_avg_views, hook=a.hook, pillar=a.pillar, source_url=a.source_url),
        "log": lambda: cmd_log(a.workspace, a), "log-ab": lambda: cmd_log_ab(a.workspace, a.episode, a.variant, a.hook),
        "rebalance": lambda: cmd_rebalance(a.workspace), "diagnose": lambda: cmd_diagnose(a.workspace),
        "schedule": lambda: cmd_schedule(a.workspace, days=a.days),
    }[a.cmd]()
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
