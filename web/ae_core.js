/* v4 After Effects 2.5D Motion Kernel (100% deterministic, zero Math.random, <= 240 lines).
 * Graph-editor curves, multi-plane 2.5D camera rig + damped impact shake + RGB split,
 * 4-tap CPU-fast directional motion blur, 12fps stop-motion paper boil, wipes & ink strokes.
 */
(function () {
  "use strict";

  const clamp01 = (x) => Math.max(0, Math.min(1, x));
  const lerp = (a, b, t) => a + (b - a) * t;
  const hash = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
  const easeOutExpo = (t) => { const x = clamp01(t); return x >= 1 ? 1 : 1 - Math.pow(2, -10 * x); };
  const aeEase = (t) => { const x = clamp01(t); return x < 0.5 ? 8 * x * x * x * x : 1 - Math.pow(-2 * x + 2, 4) / 2; };
  const dampedSpring = (rel, dur = 16, zeta = 0.58, wn = 13.5) => {
    const p = clamp01(rel / Math.max(1, dur));
    if (p >= 1) return 1;
    const wd = wn * Math.sqrt(Math.max(0.01, 1 - zeta * zeta));
    return 1 - Math.exp(-zeta * wn * p) * (Math.cos(wd * p) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * p));
  };

  function smartTypo(s) {
    const raw = String(s == null ? "" : s);
    if (!raw || /https?:\/\//i.test(raw)) return raw;
    return raw.replace(/\.\.\./g, "\u2026").replace(/(^|\s)--(?=\s|$)/g, "$1\u2014").replace(/(\d)\s*-\s*(\d)/g, "$1\u2013$2")
      .replace(/(^|[\s(\[{—–])'(?=\d{2}s\b)/gi, "$1\u2019").replace(/(^|[\s(\[{—–])"(?=\S)/g, "$1\u201C")
      .replace(/"/g, "\u201D").replace(/(^|[\s(\[{—–])'(?=\S)/g, "$1\u2018").replace(/'/g, "\u2019");
  }

  function computeCamera(frame, spec = {}) {
    // 3-octave incommensurate documentary handheld drift (zero periodic Lissajous loop)
    const t = frame / 30.0;
    const driftX = (Math.sin(t * 1.13) * 0.55 + Math.sin(t * 2.71 + 1.3) * 0.30 + Math.sin(t * 4.37 + 2.6) * 0.15) * 4.2;
    const driftY = (Math.cos(t * 0.97 + 0.5) * 0.55 + Math.sin(t * 2.33 + 0.8) * 0.30 + Math.cos(t * 3.89) * 0.15) * 3.4;
    const driftRot = (Math.sin(t * 0.73 + 0.9) * 0.65 + Math.cos(t * 1.91 + 2.1) * 0.35) * 0.0024;
    const shakeRel = spec.shakeRel ?? 99, shakeAmp = spec.shakeAmp ?? 0;
    const decay = shakeRel < 14 ? Math.exp(-shakeRel * 0.28) : 0;
    const shakeX = shakeAmp * decay * Math.sin(shakeRel * 3.1);
    const shakeY = shakeAmp * decay * Math.cos(shakeRel * 2.4);
    const rgbSplit = shakeRel < 6 ? (spec.rgbSplit ?? 0) * (1 - shakeRel / 6) : 0;
    return { x: (spec.x || 0) + driftX + shakeX, y: (spec.y || 0) + driftY + shakeY, zoom: spec.zoom || 1.0, rot: (spec.rot || 0) + driftRot, shakeX, shakeY, rgbSplit };
  }

  function applyCam(ctx, cam, depth = 1.0, pivot = null) {
    const cx = pivot && Number.isFinite(pivot.cx) ? pivot.cx : 540;
    const cy = pivot && Number.isFinite(pivot.cy) ? pivot.cy : 960;
    const z = 1 + (cam.zoom - 1) * depth;
    ctx.translate(cx, cy); ctx.rotate(cam.rot * depth); ctx.scale(z, z);
    ctx.translate(-cx + cam.x * depth, -cy + cam.y * depth);
  }

  // CPU-fast 4-tap directional motion blur (zero CSS filter: blur overhead)
  function withMotionTrail(ctx, vx, vy, steps, drawFn) {
    if (Math.hypot(vx, vy) < 2.5 || steps <= 1) { drawFn(ctx, 1.0); return; }
    for (let i = steps - 1; i >= 1; i--) {
      const f = i / steps;
      ctx.save(); ctx.globalAlpha *= 0.22 * (1 - f * 0.65); ctx.translate(-vx * f, -vy * f);
      drawFn(ctx, 0.35); ctx.restore();
    }
    drawFn(ctx, 1.0);
  }

  // Multi-plane sunlit architectural drafting paper + warm directional keylight + 12fps paper boil
  function drawDraftingPaper(ctx, frame, cam, world) {
    const pal = typeof window !== "undefined" && window.GrammarTheme ? window.GrammarTheme.getSurfacePalette(false) : null;
    const base = world === "paper" ? (pal?.paperBg || "#EFE9DC") : (pal?.bg || "#F7F3EA");
    const gridStyle = pal?.gridStyle || "grid";
    const bgGrad = ctx.createRadialGradient(420, 480, 60, 540, 960, 1280);
    bgGrad.addColorStop(0, world === "paper" ? (pal?.card || "#F7F2E6") : (pal?.card || "#FFFDF8"));
    bgGrad.addColorStop(1, base);
    ctx.fillStyle = bgGrad; ctx.fillRect(0, 0, 1080, 1920);

    // Z = 0.55x Parallax drafting grid (adapts to archival preset: grid | ruled | cross | fine)
    ctx.save();
    applyCam(ctx, cam, 0.55);
    const step = gridStyle === "fine" ? 36 : gridStyle === "cross" ? 72 : 48;
    ctx.strokeStyle = world === "paper" ? "rgba(22,31,48,0.062)" : "rgba(22,31,48,0.044)";
    ctx.lineWidth = 1; ctx.beginPath();
    if (gridStyle === "ruled") {
      for (let y = -96; y <= 2016; y += step) { ctx.moveTo(-96, y); ctx.lineTo(1176, y); }
    } else {
      for (let x = -96; x <= 1176; x += step) { ctx.moveTo(x, -96); ctx.lineTo(x, 2016); }
      for (let y = -96; y <= 2016; y += step) { ctx.moveTo(-96, y); ctx.lineTo(1176, y); }
    }
    ctx.stroke();
    if (gridStyle === "cross") {
      ctx.fillStyle = "rgba(140,94,8,0.18)";
      for (let x = -96; x <= 1176; x += step) {
        for (let y = -96; y <= 2016; y += step) ctx.fillRect(x - 1.5, y - 1.5, 3, 3);
      }
    }

    // Subtle registration ruler ticks along outer print margin
    ctx.strokeStyle = "rgba(140,94,8,0.20)"; ctx.lineWidth = 1.5;
    for (let y = 180; y <= 1740; y += 240) {
      ctx.beginPath(); ctx.moveTo(22, y); ctx.lineTo(38, y); ctx.moveTo(1042, y); ctx.lineTo(1058, y); ctx.stroke();
    }

    // Soft upper-left window keylight (exhibit-b keyLight: diagonal warm sheen, no hard polygon edge)
    const sunShift = Math.sin(frame * 0.014) * 34;
    const sun = ctx.createLinearGradient(0, 0, 860 + sunShift, 1180);
    sun.addColorStop(0, "rgba(255,238,208,0.34)");
    sun.addColorStop(0.38, "rgba(255,238,208,0.10)");
    sun.addColorStop(0.62, "rgba(255,238,208,0)");
    ctx.fillStyle = sun; ctx.fillRect(-120, -120, 1320, 2160);
    ctx.restore();

    // Exact 15fps "On Twos" Stop-Motion Archival Paper-Fiber Boil (zero 3-2-3-2 stutter at 30fps)
    const boilStep = Math.floor(frame / 2);
    ctx.save(); ctx.fillStyle = "rgba(72,46,24,0.042)";
    for (let i = 0; i < 60; i++) {
      const px = hash(boilStep * 101 + i * 7) * 1080, py = hash(boilStep * 197 + i * 13) * 1920;
      const r = 0.8 + hash(i * 31 + boilStep) * 1.5;
      ctx.fillRect(px, py, r, r);
    }
    ctx.restore();

    // Warm-umber directional corner falloff + delicate print-margin folio rules
    const vig = ctx.createRadialGradient(420, 680, 320, 520, 940, 1220);
    vig.addColorStop(0, "rgba(80,58,44,0)");
    vig.addColorStop(0.72, "rgba(80,58,44,0.07)");
    vig.addColorStop(1, "rgba(52,36,30,0.19)");
    ctx.fillStyle = vig; ctx.fillRect(0, 0, 1080, 1920);
    ctx.strokeStyle = "rgba(22,31,48,0.10)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(64, 165); ctx.lineTo(888, 165); ctx.moveTo(64, 1765); ctx.lineTo(888, 1765); ctx.stroke();
  }

  // Grounded studio tabletop horizon plane (soft sunlit falloff, called only for desk-anchored scenes)
  function drawStudioHorizon(ctx, horizonY, cam, world) {
    ctx.save(); applyCam(ctx, cam, 0.85);
    const tint = world === "paper" ? "rgba(186,164,132,0.14)" : "rgba(194,176,148,0.13)";
    const g = ctx.createLinearGradient(0, horizonY, 0, 1920);
    g.addColorStop(0, tint); g.addColorStop(0.24, "rgba(72,46,24,0.03)"); g.addColorStop(1, "rgba(52,36,30,0.085)");
    ctx.fillStyle = g; ctx.fillRect(-120, horizonY, 1320, 1920 - horizonY + 120);
    ctx.strokeStyle = "rgba(72,46,24,0.13)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(-120, horizonY); ctx.lineTo(1200, horizonY); ctx.stroke();
    ctx.restore();
  }

  // Prussian-Slate Chiaroscuro Studio: deep navy falloff, warm tungsten keylight pool & subtle haze shaft
  function drawSlateStudio(ctx, frame, cam, vacuumP = 0) {
    const pal = typeof window !== "undefined" && window.GrammarTheme ? window.GrammarTheme.getSurfacePalette(true) : null;
    ctx.fillStyle = pal?.card || "#0E1626"; ctx.fillRect(0, 0, 1080, 1920);
    const sway = Math.sin(frame * 0.026) * 20, breathe = 1 + 0.02 * Math.sin(frame * 0.018);
    const rad = lerp(740, 420, vacuumP) * breathe;
    const spot = ctx.createRadialGradient(420 + sway, 680, 24, 460 + sway, 780, rad);
    spot.addColorStop(0, `rgba(42,64,104,${lerp(0.76, 0.58, vacuumP).toFixed(2)})`);
    spot.addColorStop(0.46, "rgba(22,34,58,0.46)");
    spot.addColorStop(1, "rgba(6,10,20,0.92)");
    ctx.fillStyle = spot; ctx.fillRect(0, 0, 1080, 1920);

    // Warm tungsten-amber upper-left lamp pool & diagonal haze beam (exhibit-b keyLight + haze)
    const lamp = ctx.createRadialGradient(390 + sway * 0.6, 610, 16, 420 + sway * 0.6, 650, 560 * breathe);
    lamp.addColorStop(0, `rgba(255,206,150,${lerp(0.15, 0.08, vacuumP).toFixed(3)})`);
    lamp.addColorStop(0.55, "rgba(255,190,120,0.045)");
    lamp.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = lamp; ctx.fillRect(0, 0, 1080, 1920);

    // Restrained architectural blueprint micro-grid (soft enough to read as room craft, never a UI overlay)
    ctx.save(); applyCam(ctx, cam, 0.5);
    ctx.strokeStyle = "rgba(242,197,107,0.032)"; ctx.lineWidth = 1; ctx.beginPath();
    for (let x = -96; x <= 1176; x += 64) { ctx.moveTo(x, -96); ctx.lineTo(x, 2016); }
    for (let y = -96; y <= 2016; y += 64) { ctx.moveTo(-96, y); ctx.lineTo(1176, y); }
    ctx.stroke(); ctx.restore();

    ctx.strokeStyle = "rgba(242,197,107,0.14)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(64, 165); ctx.lineTo(888, 165); ctx.moveTo(64, 1765); ctx.lineTo(888, 1765); ctx.stroke();

    if (vacuumP > 0.1) {
      const vr = 148 + Math.sin(frame * 0.22) * 10;
      ctx.save(); ctx.strokeStyle = "rgba(242,197,107,0.28)"; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.arc(476, 735, vr, 0, Math.PI * 2); ctx.stroke();
      ctx.setLineDash([5, 7]); ctx.strokeStyle = "rgba(242,197,107,0.16)";
      ctx.beginPath(); ctx.arc(476, 735, vr + 26, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }

    // Warm dust motes turning softly inside the upper-left lamp pool (zero motes in black corners)
    ctx.save();
    for (let i = 0; i < 26; i++) {
      const bx = 130 + hash(i * 19 + 3) * 680 + Math.sin(frame * 0.025 + i) * 14;
      const by = 220 + ((hash(i * 37 + 11) * 980 - frame * (0.35 + hash(i) * 0.45) + 1960) % 980);
      const dist = Math.hypot((bx - 420) / 420, (by - 680) / 560);
      if (dist > 1.0) continue;
      const r = 1.1 + hash(i * 53) * 2.0;
      const alpha = (0.10 + 0.18 * Math.sin(frame * 0.07 + i)) * (1 - dist * 0.72) * (1 - vacuumP * 0.4);
      ctx.fillStyle = `rgba(248,216,156,${Math.max(0.02, alpha).toFixed(3)})`;
      ctx.beginPath(); ctx.arc(bx, by, r, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }

  // Hand-drawn organic highlighter stroke (multiply feel)
  function drawHighlighter(ctx, x, y, w, h, p, color = "rgba(242,197,107,0.52)") {
    const t = easeOutExpo(p);
    if (t <= 0.01) return;
    ctx.save(); ctx.fillStyle = color; ctx.beginPath();
    ctx.moveTo(x, y + 3); ctx.lineTo(x + w * t, y); ctx.lineTo(x + w * t - 4, y + h); ctx.lineTo(x - 3, y + h - 2);
    ctx.closePath(); ctx.fill(); ctx.restore();
  }

  // Hand-drawn animated editorial marker circle (double-pass natural ink)
  function drawMarkerCircle(ctx, cx, cy, rx, ry, p, color = "#C62828") {
    const t = easeOutExpo(p);
    if (t <= 0.02) return;
    const total = Math.PI * 2.18 * t, steps = 42;
    ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = 5.5; ctx.lineCap = "round"; ctx.beginPath();
    for (let i = 0; i <= steps; i++) {
      const a = -Math.PI * 0.72 + (total * i) / steps, wob = 1 + 0.035 * Math.sin(a * 3.0);
      const px = cx + Math.cos(a) * rx * wob, py = cy + Math.sin(a) * ry * wob;
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
    ctx.stroke(); ctx.restore();
  }

  // Animated curved dashed/solid red callout arrow
  function drawCurvedArrow(ctx, x1, y1, cx, cy, x2, y2, p, color = "#C62828") {
    const t = easeOutExpo(p);
    if (t <= 0.02) return;
    ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = 5; ctx.lineCap = "round"; ctx.setLineDash([14, 9]); ctx.beginPath();
    const n = 28;
    let lx = x1, ly = y1, px = x1, py = y1;
    for (let i = 0; i <= n; i++) {
      const u = (i / n) * t, inv = 1 - u;
      px = lx; py = ly;
      lx = inv * inv * x1 + 2 * inv * u * cx + u * u * x2;
      ly = inv * inv * y1 + 2 * inv * u * cy + u * u * y2;
      if (i === 0) ctx.moveTo(lx, ly); else ctx.lineTo(lx, ly);
    }
    ctx.stroke(); ctx.setLineDash([]);
    if (t > 0.78) {
      const ang = Math.atan2(ly - py, lx - px), ah = 18;
      ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(lx, ly);
      ctx.lineTo(lx - ah * Math.cos(ang - 0.5), ly - ah * Math.sin(ang - 0.5));
      ctx.lineTo(lx - ah * Math.cos(ang + 0.5), ly - ah * Math.sin(ang + 0.5));
      ctx.closePath(); ctx.fill();
    }
    ctx.restore();
  }

  // AE Solid Diagonal Whip-Wipe with speed streaks
  function drawDiagonalWipe(ctx, p, colorA = "#C62828", colorB = "#1E2A42") {
    if (p <= 0.001 || p >= 0.999) return;
    const xLead = lerp(-420, 1520, aeEase(p));
    ctx.save();
    ctx.fillStyle = colorA; ctx.beginPath();
    ctx.moveTo(xLead, 0); ctx.lineTo(xLead + 340, 0); ctx.lineTo(xLead - 40, 1920); ctx.lineTo(xLead - 380, 1920);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = colorB; ctx.beginPath();
    ctx.moveTo(xLead - 260, 0); ctx.lineTo(xLead - 120, 0); ctx.lineTo(xLead - 500, 1920); ctx.lineTo(xLead - 640, 1920);
    ctx.closePath(); ctx.fill(); ctx.restore();
  }

  // Clip to incoming (left) or outgoing (right) side of drawDiagonalWipe's center seam (exhibit-b slashSeamAt)
  function clipWipeRegion(ctx, p, revealIncoming) {
    const xLead = lerp(-420, 1520, aeEase(clamp01(p)));
    const topX = xLead + 170, botX = xLead - 210;
    ctx.beginPath();
    if (revealIncoming) {
      ctx.moveTo(-1000, 0); ctx.lineTo(topX, 0); ctx.lineTo(botX, 1920); ctx.lineTo(-1000, 1920);
    } else {
      ctx.moveTo(topX, 0); ctx.lineTo(2200, 0); ctx.lineTo(2200, 1920); ctx.lineTo(botX, 1920);
    }
    ctx.closePath(); ctx.clip();
  }

  // Plot-driven daylight cooling & iris closing before a Noir twist (exhibit-b storyLight)
  function drawStoryLight(ctx, k) {
    const a = clamp01(k);
    if (a <= 0.01) return;
    ctx.save();
    ctx.globalCompositeOperation = "multiply";
    ctx.fillStyle = `rgba(188,204,228,${(0.24 * a).toFixed(3)})`;
    ctx.fillRect(0, 0, 1080, 1920);
    const g = ctx.createRadialGradient(486, 768, 190, 486, 768, 1140);
    g.addColorStop(0, "rgba(255,255,255,0)");
    g.addColorStop(0.45, `rgba(46,54,74,${(0.10 * a).toFixed(3)})`);
    g.addColorStop(1, `rgba(46,54,74,${(0.38 * a).toFixed(3)})`);
    ctx.fillStyle = g; ctx.fillRect(0, 0, 1080, 1920);
    ctx.restore();
  }

  // AE Expanding Golden-Ring Iris Wipe (S3 -> S4 reveal)
  function drawIrisWipe(ctx, p, outerColor = "#172236") {
    if (p <= 0.001 || p >= 0.999) return;
    const r = lerp(20, 1480, easeOutExpo(p));
    ctx.save(); ctx.beginPath(); ctx.rect(0, 0, 1080, 1920); ctx.arc(480, 860, r, 0, Math.PI * 2, true);
    ctx.fillStyle = outerColor; ctx.fill("evenodd");
    ctx.strokeStyle = "#F2C56B"; ctx.lineWidth = 10 * (1 - p);
    ctx.beginPath(); ctx.arc(480, 860, r, 0, Math.PI * 2); ctx.stroke(); ctx.restore();
  }

  // Cached 180x180 woven cotton-rag paper pattern stamped in multiply over ALL props (<1ms/frame) + Z=1.22x marks
  let _paperPat = null;
  function _getPaperPattern(ctx) {
    if (_paperPat) return _paperPat;
    const c = document.createElement("canvas"); c.width = 180; c.height = 180;
    const g = c.getContext("2d"), img = g.createImageData(180, 180);
    const hFib = new Float32Array(180), vFib = new Float32Array(180);
    for (let k = 0; k < 180; k++) {
      hFib[k] = (hash(k * 13.7 + 5) - 0.5) * 16;
      vFib[k] = (hash(k * 19.3 + 11) - 0.5) * 12;
    }
    for (let y = 0; y < 180; y++) {
      for (let x = 0; x < 180; x++) {
        const i = (y * 180 + x) * 4;
        const n = Math.max(196, Math.min(252, Math.round(229 + (hash(i * 0.17 + 9) - 0.5) * 28 + hFib[y] + vFib[x])));
        img.data[i] = n; img.data[i + 1] = n - 2; img.data[i + 2] = n - 6; img.data[i + 3] = 255;
      }
    }
    g.putImageData(img, 0, 0); _paperPat = ctx.createPattern(c, "repeat"); return _paperPat;
  }

  function applyPrintCraftPass(ctx, frame, cam, isSlate) {
    const pat = _getPaperPattern(ctx), boil = Math.floor(frame / 2);
    ctx.save();
    ctx.globalCompositeOperation = isSlate ? "soft-light" : "multiply";
    ctx.globalAlpha = isSlate ? 0.14 : 0.16;
    ctx.translate((boil * 29) % 180, (boil * 47) % 180);
    ctx.fillStyle = pat; ctx.fillRect(-180, -180, 1440, 2280); ctx.restore();

    if (isSlate) {
      // 2-stop Noir lamp-pool falloff so cards sit in one warm pool, never flat on dark blue (exhibit-b NOIR_FLOOR)
      ctx.save();
      const nf = ctx.createRadialGradient(468, 760, 240, 486, 820, 1080);
      nf.addColorStop(0, "rgba(2,5,12,0)");
      nf.addColorStop(0.52, "rgba(2,5,12,0.16)");
      nf.addColorStop(1, "rgba(2,5,12,0.46)");
      ctx.fillStyle = nf; ctx.fillRect(0, 0, 1080, 1920);
      ctx.restore();
    }

    ctx.save(); applyCam(ctx, cam, 1.22);
    ctx.strokeStyle = isSlate ? "rgba(242,197,107,0.22)" : "rgba(22,31,48,0.16)"; ctx.lineWidth = 2;
    [[46, 248], [916, 248], [46, 1404], [916, 1404]].forEach(([mx, my]) => {
      ctx.beginPath(); ctx.moveTo(mx - 10, my); ctx.lineTo(mx + 10, my); ctx.moveTo(mx, my - 10); ctx.lineTo(mx, my + 10); ctx.stroke();
    });
    ctx.restore();
  }

  const api = {
    clamp01, lerp, hash, easeOutExpo, aeEase, dampedSpring, smartTypo,
    computeCamera, applyCam, withMotionTrail, drawDraftingPaper, drawStudioHorizon, drawSlateStudio,
    drawHighlighter, drawMarkerCircle, drawCurvedArrow, drawDiagonalWipe, clipWipeRegion, drawStoryLight,
    drawIrisWipe, applyPrintCraftPass,
  };
  if (typeof window !== "undefined") window.AECore = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
