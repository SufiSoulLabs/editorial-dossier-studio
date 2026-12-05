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
  const easeInExpo = (t) => { const x = clamp01(t); return x <= 0 ? 0 : Math.pow(2, 10 * (x - 1)); };
  const aeEase = (t) => { const x = clamp01(t); return x < 0.5 ? 8 * x * x * x * x : 1 - Math.pow(-2 * x + 2, 4) / 2; };
  const overshoot = (t, s = 1.75) => { const x = clamp01(t) - 1; return 1 + (s + 1) * x * x * x + s * x * x; };
  const anticipate = (t, pull = 1.6) => {
    const x = clamp01(t);
    return x < 0.25 ? -0.12 * Math.sin((x / 0.25) * Math.PI) * pull : easeOutExpo((x - 0.2) / 0.8);
  };
  const dampedSpring = (rel, dur = 16, zeta = 0.58, wn = 13.5) => {
    const p = clamp01(rel / Math.max(1, dur));
    if (p >= 1) return 1;
    const wd = wn * Math.sqrt(Math.max(0.01, 1 - zeta * zeta));
    return 1 - Math.exp(-zeta * wn * p) * (Math.cos(wd * p) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * p));
  };

  function computeCamera(frame, spec = {}) {
    // Organic Lissajous handheld micro-drift so frame is never frozen
    const driftX = Math.sin(frame * 0.055) * 3.2 + Math.cos(frame * 0.029) * 1.8;
    const driftY = Math.cos(frame * 0.047) * 2.8 + Math.sin(frame * 0.023) * 1.5;
    const driftRot = Math.sin(frame * 0.038) * 0.0022;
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

  // Multi-plane sunlit architectural drafting paper + 12fps stop-motion paper boil
  function drawDraftingPaper(ctx, frame, cam, world) {
    const base = world === "paper" ? "#EFE9DC" : "#F7F3EA";
    const bgGrad = ctx.createRadialGradient(460, 520, 80, 540, 960, 1280);
    bgGrad.addColorStop(0, world === "paper" ? "#F7F2E6" : "#FFFDF8");
    bgGrad.addColorStop(1, base);
    ctx.fillStyle = bgGrad; ctx.fillRect(0, 0, 1080, 1920);

    // Z = 0.55x Parallax drafting dot/line grid
    ctx.save();
    applyCam(ctx, cam, 0.55);
    const step = 48;
    ctx.strokeStyle = world === "paper" ? "rgba(22,31,48,0.065)" : "rgba(22,31,48,0.048)";
    ctx.lineWidth = 1; ctx.beginPath();
    for (let x = -96; x <= 1176; x += step) { ctx.moveTo(x, -96); ctx.lineTo(x, 2016); }
    for (let y = -96; y <= 2016; y += step) { ctx.moveTo(-96, y); ctx.lineTo(1176, y); }
    ctx.stroke();

    // Subtle registration crosshairs & ruler ticks
    ctx.strokeStyle = "rgba(140,94,8,0.22)"; ctx.lineWidth = 1.5;
    for (let y = 180; y <= 1740; y += 240) {
      ctx.beginPath(); ctx.moveTo(22, y); ctx.lineTo(38, y); ctx.moveTo(1042, y); ctx.lineTo(1058, y); ctx.stroke();
    }

    // Warm diagonal sunlit shaft drifting slowly
    const sunShift = Math.sin(frame * 0.015) * 45;
    const sun = ctx.createLinearGradient(120 + sunShift, 0, 920 + sunShift, 1500);
    sun.addColorStop(0, "rgba(255,244,214,0.34)"); sun.addColorStop(0.5, "rgba(255,244,214,0.08)"); sun.addColorStop(1, "rgba(255,244,214,0.0)");
    ctx.fillStyle = sun; ctx.beginPath();
    ctx.moveTo(-100, 0); ctx.lineTo(740 + sunShift, 0); ctx.lineTo(1180 + sunShift, 1600); ctx.lineTo(240, 1920);
    ctx.closePath(); ctx.fill(); ctx.restore();

    // 12fps Stop-Motion Vox/Johnny Harris Paper-Fiber Boil
    const boilStep = Math.floor(frame / 2.5);
    ctx.save(); ctx.fillStyle = "rgba(22,31,48,0.045)";
    for (let i = 0; i < 65; i++) {
      const px = hash(boilStep * 101 + i * 7) * 1080, py = hash(boilStep * 197 + i * 13) * 1920;
      const r = 0.8 + hash(i * 31 + boilStep) * 1.6;
      ctx.fillRect(px, py, r, r);
    }
    ctx.restore();

    // Soft editorial vignette + delicate archival print-margin folio rules
    const vig = ctx.createRadialGradient(540, 920, 380, 540, 960, 1180);
    vig.addColorStop(0, "rgba(22,31,48,0)"); vig.addColorStop(1, "rgba(22,31,48,0.12)");
    ctx.fillStyle = vig; ctx.fillRect(0, 0, 1080, 1920);
    ctx.strokeStyle = "rgba(22,31,48,0.10)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(64, 165); ctx.lineTo(888, 165); ctx.moveTo(64, 1765); ctx.lineTo(888, 1765); ctx.stroke();
  }

  // Grounded studio tabletop horizon plane (soft sunlit falloff, called only for desk-anchored scenes)
  function drawStudioHorizon(ctx, horizonY, cam, world) {
    ctx.save(); applyCam(ctx, cam, 0.85);
    const tint = world === "paper" ? "rgba(186,164,132,0.13)" : "rgba(194,176,148,0.12)";
    const g = ctx.createLinearGradient(0, horizonY, 0, 1920);
    g.addColorStop(0, tint); g.addColorStop(0.24, "rgba(22,31,48,0.025)"); g.addColorStop(1, "rgba(22,31,48,0.075)");
    ctx.fillStyle = g; ctx.fillRect(-120, horizonY, 1320, 1920 - horizonY + 120);
    ctx.strokeStyle = "rgba(22,31,48,0.11)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(-120, horizonY); ctx.lineTo(1200, horizonY); ctx.stroke();
    ctx.restore();
  }

  // Prussian Slate Studio with clean sapphire-slate architectural keylight & fine brass axes (zero olive smudge)
  function drawSlateStudio(ctx, frame, cam, vacuumP = 0) {
    ctx.fillStyle = "#141F33"; ctx.fillRect(0, 0, 1080, 1920);
    const sway = Math.sin(frame * 0.03) * 24, rad = lerp(740, 420, vacuumP);
    const spot = ctx.createRadialGradient(476 + sway, 780, 30, 476 + sway, 820, rad);
    spot.addColorStop(0, `rgba(45,68,108,${lerp(0.68, 0.56, vacuumP).toFixed(2)})`);
    spot.addColorStop(0.5, "rgba(26,40,66,0.34)");
    spot.addColorStop(1, "rgba(12,19,32,0.84)");
    ctx.fillStyle = spot; ctx.fillRect(0, 0, 1080, 1920);

    ctx.save(); applyCam(ctx, cam, 0.5);
    ctx.strokeStyle = "rgba(242,197,107,0.055)"; ctx.lineWidth = 1; ctx.beginPath();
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

    ctx.save();
    for (let i = 0; i < 32; i++) {
      const bx = hash(i * 19 + 3) * 1080;
      const by = (hash(i * 37 + 11) * 1920 - frame * (0.45 + hash(i) * 0.6) + 3840) % 1920;
      const r = 1.1 + hash(i * 53) * 2.2;
      const alpha = (0.11 + 0.18 * Math.sin(frame * 0.08 + i)) * (1 - vacuumP * 0.4);
      ctx.fillStyle = `rgba(242,197,107,${Math.max(0.03, alpha).toFixed(3)})`;
      ctx.beginPath(); ctx.arc(bx + Math.sin(frame * 0.03 + i) * 12, by, r, 0, Math.PI * 2); ctx.fill();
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

  // AE Top-Down Slate Curtain Wipe with glowing brass leading edge (hides bar cleanly at completion)
  function drawSlateCurtain(ctx, p) {
    const t = aeEase(p);
    if (t <= 0.005) return;
    const h = 1920 * t;
    ctx.save(); ctx.fillStyle = "#141F33"; ctx.fillRect(0, 0, 1080, h);
    if (t < 0.995) { ctx.fillStyle = "#F2C56B"; ctx.fillRect(0, h - 6, 1080, 6); }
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

  // Cached 180x180 paper-tooth pattern stamped in multiply over ALL props (<1ms/frame) + Z=1.22x editorial marks
  let _paperPat = null;
  function _getPaperPattern(ctx) {
    if (_paperPat) return _paperPat;
    const c = document.createElement("canvas"); c.width = 180; c.height = 180;
    const g = c.getContext("2d"), img = g.createImageData(180, 180);
    for (let i = 0; i < img.data.length; i += 4) {
      const n = 228 + Math.floor((hash(i * 0.17 + 9) - 0.5) * 44);
      img.data[i] = n; img.data[i + 1] = n - 2; img.data[i + 2] = n - 6; img.data[i + 3] = 255;
    }
    g.putImageData(img, 0, 0); _paperPat = ctx.createPattern(c, "repeat"); return _paperPat;
  }

  function applyPrintCraftPass(ctx, frame, cam, isSlate) {
    const pat = _getPaperPattern(ctx), boil = Math.floor(frame / 2.5);
    ctx.save();
    ctx.globalCompositeOperation = isSlate ? "soft-light" : "multiply";
    ctx.globalAlpha = isSlate ? 0.14 : 0.16;
    ctx.translate((boil * 29) % 180, (boil * 47) % 180);
    ctx.fillStyle = pat; ctx.fillRect(-180, -180, 1440, 2280); ctx.restore();

    ctx.save(); applyCam(ctx, cam, 1.22);
    ctx.strokeStyle = isSlate ? "rgba(242,197,107,0.22)" : "rgba(22,31,48,0.16)"; ctx.lineWidth = 2;
    [[46, 248], [916, 248], [46, 1404], [916, 1404]].forEach(([mx, my]) => {
      ctx.beginPath(); ctx.moveTo(mx - 10, my); ctx.lineTo(mx + 10, my); ctx.moveTo(mx, my - 10); ctx.lineTo(mx, my + 10); ctx.stroke();
    });
    ctx.restore();
  }

  window.AECore = {
    clamp01, lerp, hash, easeOutExpo, easeInExpo, aeEase, overshoot, anticipate, dampedSpring,
    computeCamera, applyCam, withMotionTrail, drawDraftingPaper, drawStudioHorizon, drawSlateStudio,
    drawHighlighter, drawMarkerCircle, drawCurvedArrow, drawDiagonalWipe, drawSlateCurtain,
    drawIrisWipe, applyPrintCraftPass,
  };
})();
