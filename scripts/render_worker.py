#!/usr/bin/env python3
"""Zero-disk streaming Playwright renderer (4 tabs -> 16-frame queue -> 1 FFmpeg BT.709 pipe).

Runs inside Modal 4-CPU / 8 GiB container (zero local Playwright per 4 GB Laptop Law).
Fails loudly on any browser pageerror or console.error (SCARS.md).
"""
from __future__ import annotations

import asyncio
import functools
import http.server
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any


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

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        audio_path = tmp / "2_audio.wav"
        video_path = tmp / "4_video.mp4"
        audio_path.write_bytes(audio_wav_bytes)

        ffmpeg_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "pipe:0",
            "-i", str(audio_path),
            "-vf", "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
            "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
            "-crf", "18", "-maxrate", "4.2M", "-bufsize", "8.4M",
            "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709",
            "-r", str(fps), "-vsync", "cfr",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            str(video_path),
        ]
        ff_proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert ff_proc.stdin is not None

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none"],
            )
            context = await browser.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            pages = []
            ep_id = direction.get("episode_id", "ep001_free_shipping_tax")
            plate_names = [f"S{i}.webp" for i in range(1, 5) if (repo_root / "assets/plates" / ep_id / f"S{i}.webp").exists()]
            for _ in range(num_tabs):
                page = await context.new_page()
                page.on("pageerror", lambda err: errors.append(f"pageerror: {err}"))
                page.on("console", lambda msg: errors.append(f"console.error: {msg.text}") if msg.type == "error" else None)
                await page.goto(url, wait_until="networkidle")
                await page.evaluate("() => document.fonts.ready")
                await page.evaluate(
                    """async (urls) => {
                        await Promise.all(urls.map(u => new Promise(res => {
                            const im = new Image(); im.onload = res; im.onerror = res; im.src = u;
                        })));
                    }""",
                    [f"../assets/plates/{ep_id}/{n}" for n in plate_names],
                )
                await page.evaluate("(d) => window.initDirection(d)", direction)
                pages.append(page)

            # Bounded 16-frame ordered pipeline (<150 MB RAM, zero /dev/shm PNG dump)
            slots: dict[int, bytes] = {}
            slot_cond = asyncio.Condition()
            next_to_write = 0
            max_inflight = 16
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
                    ff_proc.stdin.write(png_bytes)
                    if next_to_write % 150 == 0 or next_to_write == total_frames:
                        print(f"[render] streamed {next_to_write}/{total_frames} frames", flush=True)

            await asyncio.gather(*(worker(pg) for pg in pages), writer())
            ff_proc.stdin.close()
            ff_stderr = ff_proc.stderr.read().decode("utf-8", errors="ignore") if ff_proc.stderr else ""
            rc = ff_proc.wait()
            if rc != 0:
                raise RuntimeError(f"FFmpeg encode failed (rc={rc}): {ff_stderr}")

            # Semantic DOM HUD Safe-Zone Audit across 12 evenly spaced frames (x in [64,888], y in [270,1375])
            audit_page = pages[0]
            violations: list[dict[str, Any]] = []
            max_overflow = 0
            sample_frames = [min(total_frames - 1, int((i + 0.5) * total_frames / 12)) for i in range(12)]
            for sf_idx in sample_frames:
                await audit_page.evaluate("(i) => window.renderFrame(i)", sf_idx)
                boxes = await audit_page.evaluate("() => window.measureHudBoxes ? window.measureHudBoxes() : []")
                for b in boxes:
                    ov = max(0, 64 - b["left"], b["right"] - 888, 270 - b["top"], b["bottom"] - 1375)
                    if ov > max_overflow:
                        max_overflow = ov
                    if ov > 0:
                        violations.append({"frame": sf_idx, "overflow_px": ov, **b})
            hud_audit = {"frames_checked": len(sample_frames), "max_overflow_px": max_overflow, "violations": violations}

            # Render 4_cover.png from the exact same template (--mode=cover)
            await audit_page.evaluate("() => window.renderCover()")
            cover_bytes = await audit_page.screenshot(type="png")

            # Optional 6-slide 1080x1350 carousel (--carousel)
            carousel_slides: dict[str, bytes] = {}
            if render_carousel:
                c_page = await browser.new_page(viewport={"width": 1080, "height": 1350})
                await c_page.goto(url, wait_until="networkidle")
                await c_page.evaluate("() => document.fonts.ready")
                await c_page.evaluate("(d) => window.initDirection(d)", direction)
                for idx, slide in enumerate(script.get("carousel", {}).get("slides", []), start=1):
                    await c_page.evaluate("(s) => window.renderCarouselSlide(s)", slide)
                    carousel_slides[f"4_carousel_{idx:02d}.png"] = await c_page.screenshot(type="png")
                await c_page.close()

            await browser.close()

        server.shutdown()
        if errors:
            raise RuntimeError("Playwright JS errors detected:\n" + "\n".join(errors))

        return {
            "video_bytes": video_path.read_bytes(),
            "cover_bytes": cover_bytes,
            "hud_audit": hud_audit,
            "carousel_slides": carousel_slides,
            "total_frames": total_frames,
            "elapsed_s": round(time.perf_counter() - t0, 3),
        }
