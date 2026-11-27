/* v4.3 After Effects 2.5D Math, Camera Rig & Ink Stroke Kernel (100% deterministic, <= 190 lines).
 * Surface/lighting/Risograph/wipe FX live in web/ae_cinema_fx.js (loaded immediately after).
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
    const driftX = Math.sin(frame * 0.055) * 3.0 + Math.cos(frame * 0.029) * 1.6;
    const driftY = Math.cos(frame * 0.047) * 2.6 + Math.sin(frame * 0.023) * 1.4;
    const driftRot = Math.sin(frame * 0.038) * 0.0020;
    const shakeRel = spec.shakeRel ?? 99;
    const shakeAmp = spec.shakeAmp ?? 0;
    const decay = shakeRel < 14 ? Math.exp(-shakeRel * 0.28) : 0;
    const shakeX = shakeAmp * decay * Math.sin(shakeRel * 3.1);
    const shakeY = shakeAmp * decay * Math.cos(shakeRel * 2.4);
    const rgbSplit = shakeRel < 6 ? (spec.rgbSplit ?? 0) * (1 - shakeRel / 6) : 0;
    return {
      x: (spec.x || 0) + driftX + shakeX,
      y: (spec.y || 0) + driftY + shakeY,
      zoom: spec.zoom || 1.0,
      rot: (spec.rot || 0) + driftRot,
      shakeX,
      shakeY,
      rgbSplit,
    };
  }

  function applyCam(ctx, cam, depth = 1.0) {
    const cx = 540, cy = 960;
    ctx.translate(cx, cy);
    ctx.rotate(cam.rot * depth);
    const z = 1 + (cam.zoom - 1) * depth;
    ctx.scale(z, z);
    ctx.translate(-cx + cam.x * depth, -cy + cam.y * depth);
  }

  // CPU-fast 4-tap directional motion blur (zero CSS filter: blur overhead)
  function withMotionTrail(ctx, vx, vy, steps, drawFn) {
    const speed = Math.hypot(vx, vy);
    if (speed < 2.5 || steps <= 1) {
      drawFn(ctx, 1.0);
      return;
    }
    for (let i = steps - 1; i >= 1; i--) {
      const f = i / steps;
      ctx.save();
      ctx.globalAlpha *= 0.22 * (1 - f * 0.65);
      ctx.translate(-vx * f, -vy * f);
      drawFn(ctx, 0.35);
      ctx.restore();
    }
    drawFn(ctx, 1.0);
  }

  // Hand-drawn organic highlighter stroke
  function drawHighlighter(ctx, x, y, w, h, p, color = "rgba(242,197,107,0.52)") {
    const t = easeOutExpo(p);
    if (t <= 0.01) return;
    ctx.save();
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(x, y + 3);
    ctx.lineTo(x + w * t, y);
    ctx.lineTo(x + w * t - 4, y + h);
    ctx.lineTo(x - 3, y + h - 2);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  // Hand-drawn animated editorial marker circle
  function drawMarkerCircle(ctx, cx, cy, rx, ry, p, color = "#C62828") {
    const t = easeOutExpo(p);
    if (t <= 0.02) return;
    const total = Math.PI * 2.18 * t;
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = 5.5;
    ctx.lineCap = "round";
    ctx.beginPath();
    const steps = 42;
    for (let i = 0; i <= steps; i++) {
      const a = -Math.PI * 0.72 + (total * i) / steps;
      const wob = 1 + 0.035 * Math.sin(a * 3.0);
      const px = cx + Math.cos(a) * rx * wob;
      const py = cy + Math.sin(a) * ry * wob;
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
    ctx.stroke();
    ctx.restore();
  }

  // Animated curved dashed crimson callout arrow
  function drawCurvedArrow(ctx, x1, y1, cx, cy, x2, y2, p, color = "#C62828") {
    const t = easeOutExpo(p);
    if (t <= 0.02) return;
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = 5;
    ctx.lineCap = "round";
    ctx.setLineDash([14, 9]);
    ctx.beginPath();
    const n = 28;
    let lx = x1, ly = y1, px = x1, py = y1;
    for (let i = 0; i <= n; i++) {
      const u = (i / n) * t;
      const inv = 1 - u;
      px = lx; py = ly;
      lx = inv * inv * x1 + 2 * inv * u * cx + u * u * x2;
      ly = inv * inv * y1 + 2 * inv * u * cy + u * u * y2;
      if (i === 0) ctx.moveTo(lx, ly); else ctx.lineTo(lx, ly);
    }
    ctx.stroke();
    ctx.setLineDash([]);
    if (t > 0.78) {
      const ang = Math.atan2(ly - py, lx - px);
      const ah = 18;
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.moveTo(lx, ly);
      ctx.lineTo(lx - ah * Math.cos(ang - 0.5), ly - ah * Math.sin(ang - 0.5));
      ctx.lineTo(lx - ah * Math.cos(ang + 0.5), ly - ah * Math.sin(ang + 0.5));
      ctx.closePath(); ctx.fill();
    }
    ctx.restore();
  }

  window.AECore = {
    clamp01, lerp, hash, easeOutExpo, easeInExpo, aeEase, overshoot, anticipate, dampedSpring,
    computeCamera, applyCam, withMotionTrail, drawHighlighter, drawMarkerCircle, drawCurvedArrow,
  };
})();
