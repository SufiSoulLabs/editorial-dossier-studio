#!/usr/bin/env python3
"""Zero-disk streaming Playwright renderer (4 tabs -> 16-frame queue -> 1 FFmpeg BT.709 pipe).

Runs inside Modal 4-CPU / 8 GiB container (zero local Playwright; cloud-only render).
Fails loudly on any browser pageerror or console.error (SCARS.md).
"""
from __future__ import annotations

import asyncio
import functools
import http.server
import math
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from scripts.ffmpeg_metrics import apply_lut_png_bytes, load_thresholds


def write_series_lut(out_path: Path, *, noir: bool, size: int = 33) -> Path:
    """Write a pure-stdlib 3D .cube LUT with C1 pre-clip highlight shoulder (preserves warm paper/brass hue)."""
    k, top = 0.86, 0.978
    span = max(top - k, 1e-5)
    inv_gamma = 1.0 / 0.97
    step = 1.0 / (size - 1)
    lines = [f'TITLE "exhibit-b {"noir" if noir else "day"}"', f"LUT_3D_SIZE {size}"]
    for bi in range(size):
        b0 = bi * step
        for gi in range(size):
            g0 = gi * step
            for ri in range(size):
                r0 = ri * step
                rgb = [max(0.0, min(1.0, (c - 0.5) * 1.06 + 0.5)) ** inv_gamma for c in (r0, g0, b0)]
                lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
                rgb = [lum + (c - lum) * 0.95 for c in rgb]
                lift = 0.02 if noir else 0.03
                rgb = [lift + (1.0 - lift) * c for c in rgb]
                s, m, hi = (1.0 - lum) ** 2, 4.0 * lum * (1.0 - lum), lum * lum
                if noir:
                    delta = (s * -0.012 + m * 0.016, s * -0.004 + m * 0.008, s * 0.022 + m * -0.006)
                else:
                    delta = (hi * 0.012 + s * -0.004, hi * 0.004, hi * -0.010 + s * 0.010)
                graded = []
                for c, d in zip(rgb, delta):
                    v = max(0.0, c + d)
                    if v > k:
                        v = k + span * (1.0 - math.exp(-(v - k) / span))
                    graded.append(min(1.0, v))
                lines.append(f"{graded[0]:.6f} {graded[1]:.6f} {graded[2]:.6f}")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def build_grade_filter(direction: dict[str, Any], day_lut: Path, noir_lut: Path) -> str:
    """Build FFmpeg filter_complex applying day/noir 3D LUTs across slate stages + BT.709 TV-range output."""
    stages = direction.get("stages") or []
    total_f = int(direction.get("total_frames") or 0)
    windows: list[tuple[int, int]] = []
    for idx, st in enumerate(stages):
        vis_s = 0 if idx == 0 else int(st.get("start_frame") or 0)
        vis_e = int(stages[idx + 1]["start_frame"]) if idx + 1 < len(stages) else max(total_f, int(st.get("end_frame") or 0))
        if st.get("world") == "slate" and vis_e > vis_s:
            windows.append((vis_s, vis_e))
            continue
        beats = {str(b.get("beat_id")): b for b in (st.get("beats") or [])}
        for a in (st.get("scene_graph") or {}).get("actors") or []:
            if a.get("type") == "kinetic_intercut" and (a.get("world_override") or "slate") == "slate":
                ent = beats.get(str(a.get("enter_beat") or ""))
                ex = beats.get(str(a.get("exit_beat") or ""))
                a_s = int(ent["start_frame"]) if ent else vis_s
                a_e = int(ex["start_frame"]) if ex else vis_e
                if a_e > a_s:
                    windows.append((a_s, a_e))
        if not st.get("scene_graph"):
            for b in st.get("beats") or []:
                if (b.get("action") or {}).get("op") in ("dim_except_delta", "collapse_to_rules"):
                    b_s = int(b.get("start_frame") or 0)
                    if vis_e > b_s:
                        windows.append((b_s, vis_e))
                    break
    d_p, n_p = day_lut.as_posix().replace(":", r"\:"), noir_lut.as_posix().replace(":", r"\:")
    film = (
        "split[fx][fy];"
        "[fy]format=gbrp,curves=all='0/0 0.74/0 1/1',gblur=sigma=20,colorchannelmixer=rr=1:gg=0.78:bb=0.50[fh];"
        "[fx]format=gbrp[fr];"
        "[fr][fh]blend=all_mode=screen:all_opacity=0.16,"
        "curves=master='0/0.012 0.25/0.24 0.75/0.77 1/0.988',"
        "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p"
    )
    if not windows:
        return f"[0:v]lut3d=file='{d_p}':interp=tetrahedral[g0];[g0]{film}[v]"
    expr = "+".join(f"gte(n,{a})*lt(n,{b})" for a, b in windows)
    return (
        f"[0:v]split[ga][gb];[ga]lut3d=file='{d_p}':interp=tetrahedral[gd];"
        f"[gb]lut3d=file='{n_p}':interp=tetrahedral[gn];"
        f"[gd][gn]overlay=enable='{expr}'[g0];[g0]{film}[v]"
    )


def select_hud_audit_frames(direction: dict[str, Any]) -> list[int]:
    """Select Frame 0, final frame, and settled mid/late frames for every beat (12-frame fallback if beatless)."""
    total_frames = max(1, int(direction.get("total_frames") or 1))
    last_f = total_frames - 1
    beats = [bt for st in (direction.get("stages") or []) for bt in (st.get("beats") or [])]
    if not beats:
        return sorted({min(last_f, int((i + 0.5) * total_frames / 12)) for i in range(12)})
    frames = {0, last_f}
    for bt in beats:
        s = max(0, min(last_f, int(bt["start_frame"])))
        e = max(s + 1, min(total_frames, int(bt["end_frame"])))
        dur = e - s
        frames.add(min(e - 1, s + int(dur * 0.55)))
        frames.add(max(s, min(e - 1, e - 6)))
    return sorted(frames)


def evaluate_hud_snapshot(
    frame_idx: int,
    boxes: list[dict[str, Any]],
    *,
    safe_zone: dict[str, int] | None = None,
    safe_lanes: dict[str, dict[str, int]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """Audit DOM .hud-safe boxes and Lane-2 canvas-text boxes for safe-zone overflow, collisions, and gutter dips."""
    sz = safe_zone if safe_zone is not None else load_thresholds()["safe_zone_ig"]
    x_min, x_max, y_min, y_max = int(sz["x_min"]), int(sz["x_max"]), int(sz["y_min"]), int(sz["y_max"])
    lanes = safe_lanes or {}
    l1_ymax = int((lanes.get("lane_1_headline") or {}).get("y_max", 354))
    l2_ymin = int((lanes.get("lane_2_proof") or {}).get("y_min", 378))
    l2_ymax = int((lanes.get("lane_2_proof") or {}).get("y_max", 1206))
    l3_ymin = int((lanes.get("lane_3_captions") or {}).get("y_min", 1230))

    violations: list[dict[str, Any]] = []
    gutter_warnings: list[dict[str, Any]] = []
    max_overflow = 0
    for b in boxes:
        left, top, right, bottom = int(b["left"]), int(b["top"]), int(b["right"]), int(b["bottom"])
        outer_ov = max(0, x_min - left, right - x_max, y_min - top, bottom - y_max)
        if b.get("cls") == "canvas-text":
            lane_ov = max(0, l1_ymax - top, bottom - l3_ymin)
            ov = max(outer_ov, lane_ov)
            if ov > 0:
                max_overflow = max(max_overflow, ov)
                reason = "lane2_collision" if lane_ov > outer_ov else "safe_zone_overflow"
                violations.append({"frame": frame_idx, "overflow_px": ov, "reason": reason, **b})
            elif top < l2_ymin or bottom > l2_ymax:
                dip = max(0, l2_ymin - top, bottom - l2_ymax)
                gutter_warnings.append({"frame": frame_idx, "gutter_dip_px": dip, **b})
        elif outer_ov > 0:
            max_overflow = max(max_overflow, outer_ov)
            violations.append({"frame": frame_idx, "overflow_px": outer_ov, "reason": "safe_zone_overflow", **b})
    return violations, gutter_warnings, max_overflow


def _start_static_server(root_dir: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

    handler = functools.partial(QuietHandler, directory=str(root_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


async def render_all_assets_async(
    direction: dict[str, Any],
    script: dict[str, Any],
    audio_wav_bytes: bytes,
    repo_root: Path,
    *,
    render_carousel: bool = False,
    num_tabs: int = 4,
) -> dict[str, Any]:
    """Stream 1080x1920 @ 30.000fps CFR BT.709 MP4 + 4_cover.png (+ optional carousel)."""
    from playwright.async_api import async_playwright

    t0 = time.perf_counter()
    fps = int(direction.get("fps", 30))
    total_frames = int(direction["total_frames"])
    server, port = _start_static_server(repo_root)
    url = f"http://127.0.0.1:{port}/web/scene.html"
    errors: list[str] = []

    try:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            audio_path = tmp / "2_audio.wav"
            video_path = tmp / "4_video.mp4"
            ff_err_path = tmp / "ffmpeg_render.err"
            audio_path.write_bytes(audio_wav_bytes)

            day_lut = write_series_lut(tmp / "day.cube", noir=False)
            noir_lut = write_series_lut(tmp / "noir.cube", noir=True)
            grade_fc = build_grade_filter(direction, day_lut, noir_lut)

            ffmpeg_cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "pipe:0",
                "-i", str(audio_path),
                "-filter_complex", grade_fc, "-map", "[v]", "-map", "1:a",
                "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
                "-crf", "18", "-tune", "film", "-maxrate", "12M", "-bufsize", "24M",
                "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:aq-mode=3:aq-strength=0.9",
                "-r", str(fps), "-vsync", "cfr",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-shortest", "-movflags", "+faststart",
                str(video_path),
            ]
            with ff_err_path.open("wb") as ff_err_file:
                ff_proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=ff_err_file)
                assert ff_proc.stdin is not None
                try:
                    async with async_playwright() as p:
                        browser = await p.chromium.launch(
                            headless=True,
                            args=["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none"],
                        )
                        context = await browser.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
                        def _raise_if_js_errors() -> None:
                            if errors:
                                raise RuntimeError("Playwright JS errors detected:\n" + "\n".join(errors))

                        pages = []
                        for _ in range(num_tabs):
                            page = await context.new_page()
                            page.on("pageerror", lambda err: errors.append(f"pageerror: {err}"))
                            page.on("console", lambda msg: errors.append(f"console.error: {msg.text}") if msg.type == "error" else None)
                            await page.goto(url, wait_until="networkidle")
                            await page.evaluate("() => document.fonts.ready")
                            await page.evaluate("(d) => window.initDirection(d)", direction)
                            pages.append(page)
                        _raise_if_js_errors()

                        # Bounded 16-frame ordered pipeline (<150 MB RAM, zero /dev/shm PNG dump)
                        slots: dict[int, bytes] = {}
                        slot_cond, next_to_write, max_inflight = asyncio.Condition(), 0, 16
                        frame_q: asyncio.Queue[int | None] = asyncio.Queue()
                        for f_idx in range(total_frames):
                            frame_q.put_nowait(f_idx)
                        for _ in range(num_tabs):
                            frame_q.put_nowait(None)

                        async def worker(page) -> None:
                            while True:
                                f_idx = await frame_q.get()
                                if f_idx is None:
                                    return
                                async with slot_cond:
                                    while len(slots) >= max_inflight and f_idx > next_to_write + max_inflight:
                                        await slot_cond.wait()
                                await page.evaluate("(i) => window.renderFrame(i)", f_idx)
                                _raise_if_js_errors()
                                png_bytes = await page.screenshot(type="jpeg", quality=97, animations="disabled")
                                async with slot_cond:
                                    slots[f_idx] = png_bytes
                                    slot_cond.notify_all()

                        async def writer() -> None:
                            nonlocal next_to_write
                            while next_to_write < total_frames:
                                async with slot_cond:
                                    while next_to_write not in slots:
                                        await slot_cond.wait()
                                    png_bytes = slots.pop(next_to_write)
                                    next_to_write += 1
                                    slot_cond.notify_all()
                                await asyncio.to_thread(ff_proc.stdin.write, png_bytes)
                                if next_to_write % 150 == 0 or next_to_write == total_frames:
                                    print(f"[render] streamed {next_to_write}/{total_frames} frames", flush=True)

                        try:
                            async with asyncio.TaskGroup() as tg:
                                for pg in pages:
                                    tg.create_task(worker(pg))
                                tg.create_task(writer())
                        except* BrokenPipeError as eg:
                            if ff_proc.poll() is None:
                                ff_proc.wait(timeout=5)
                            ff_stderr = ff_err_path.read_text(encoding="utf-8", errors="ignore").strip()
                            raise RuntimeError(f"FFmpeg pipe closed early: {ff_stderr}") from eg
                        ff_proc.stdin.close()
                        if (rc := ff_proc.wait()) != 0:
                            raise RuntimeError(f"FFmpeg encode failed (rc={rc}): {ff_err_path.read_text(encoding='utf-8', errors='ignore')}")

                        # Beat-complete DOM + Canvas HUD Safe-Zone & Lane-2 Containment Audit
                        audit_page, violations, gutter_warnings, max_overflow = pages[0], [], [], 0
                        safe_zone, safe_lanes = load_thresholds()["safe_zone_ig"], direction.get("safe_lanes")
                        sample_frames = select_hud_audit_frames(direction)
                        for sf_idx in sample_frames:
                            await audit_page.evaluate("(i) => window.renderFrame(i)", sf_idx)
                            boxes = await audit_page.evaluate("() => window.measureHudBoxes ? window.measureHudBoxes() : []")
                            f_viol, f_warn, f_max = evaluate_hud_snapshot(sf_idx, boxes, safe_zone=safe_zone, safe_lanes=safe_lanes)
                            violations.extend(f_viol)
                            gutter_warnings.extend(f_warn)
                            max_overflow = max(max_overflow, f_max)
                        hud_audit = {
                            "frames_checked": len(sample_frames),
                            "beats_covered": sum(len(st.get("beats") or []) for st in (direction.get("stages") or [])),
                            "max_overflow_px": max_overflow, "violations": violations,
                            "gutter_warning_count": len(gutter_warnings), "gutter_warnings": gutter_warnings,
                        }

                        # Render 4_cover.png from the exact same template (--mode=cover) + matching 33^3 film LUT
                        await audit_page.evaluate("() => window.renderCover()")
                        cov_lut = noir_lut if (direction.get("cover") or {}).get("world") == "slate" else day_lut
                        cover_bytes = apply_lut_png_bytes(await audit_page.screenshot(type="png"), cov_lut)

                        # Optional 6-slide 1080x1350 carousel (--carousel) + matching LUT
                        carousel_slides: dict[str, bytes] = {}
                        if render_carousel:
                            c_page = await browser.new_page(viewport={"width": 1080, "height": 1350})
                            c_page.on("pageerror", lambda err: errors.append(f"carousel pageerror: {err}"))
                            c_page.on("console", lambda msg: errors.append(f"carousel console.error: {msg.text}") if msg.type == "error" else None)
                            await c_page.goto(url, wait_until="networkidle")
                            await c_page.evaluate("() => document.fonts.ready")
                            await c_page.evaluate("(d) => window.initDirection(d)", direction)
                            stage_worlds = {str(s.get("stage_id", "")): s.get("world") for s in (direction.get("stages") or [])}
                            for idx, slide in enumerate((direction.get("carousel") or script.get("carousel") or {}).get("slides", []), start=1):
                                await c_page.evaluate("(s) => window.renderCarouselSlide(s)", slide)
                                dom_sl = await c_page.evaluate("() => document.getElementById('stage-root')?.className.includes('world-slate')")
                                is_sl = dom_sl if isinstance(dom_sl, bool) else (slide.get("world") == "slate" or slide.get("kind") == "dossier_stamp" or (slide.get("kind") == "cover" and cov_lut == noir_lut) or stage_worlds.get(str(slide.get("ref", ""))) == "slate")
                                carousel_slides[f"4_carousel_{idx:02d}.png"] = apply_lut_png_bytes(await c_page.screenshot(type="png"), noir_lut if is_sl else day_lut)
                            await c_page.close()
                        await browser.close()
                finally:
                    if not ff_proc.stdin.closed:
                        try:
                            ff_proc.stdin.close()
                        except OSError as exc:
                            print(f"[render] Ignoring FFmpeg stdin close error during cleanup: {exc}", flush=True)
                    if ff_proc.poll() is None:
                        ff_proc.terminate()
                        ff_proc.wait(timeout=5)

            _raise_if_js_errors()
            return {
                "video_bytes": video_path.read_bytes(), "cover_bytes": cover_bytes, "hud_audit": hud_audit,
                "carousel_slides": carousel_slides, "total_frames": total_frames, "elapsed_s": round(time.perf_counter() - t0, 3),
            }
    finally:
        server.shutdown()
        server.server_close()
