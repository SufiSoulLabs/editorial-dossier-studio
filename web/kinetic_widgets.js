/* Hybrid Illustrated Cinema Motion & Caption Primitives (strictly deterministic, <= 190 lines).
 * Unified Vox-disciplined easing, 2.5D camera parallax math, animated curved SVG leader arrows,
 * rolling tabular odometers, and centered 3-4 word kinetic editorial captions.
 */
(function () {
  "use strict";

  const clamp01 = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - clamp01(x), 3);
  const easeInOut = (x) => {
    const t = clamp01(x);
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function spring(t, durFrames) {
    const p = clamp01(t / Math.max(1, durFrames));
    if (p >= 1) return 1;
    const zeta = 0.72, wn = 9.8, wd = wn * Math.sqrt(1 - zeta * zeta);
    return 1 - Math.exp(-zeta * wn * p) * (Math.cos(wd * p) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * p));
  }

  function beatState(stage, frame) {
    let activeIdx = 0;
    for (let i = 0; i < stage.beats.length; i++) if (frame >= stage.beats[i].start_frame) activeIdx = i;
    const active = stage.beats[activeIdx] || stage.beats[0];
    const rel = Math.max(0, frame - active.start_frame);
    const dur = Math.max(1, active.end_frame - active.start_frame);
    return { activeIdx, active, rel, dur, p: clamp01(rel / dur) };
  }

  function hasOp(stage, activeIdx, opName) {
    for (let i = 0; i <= activeIdx; i++) if (stage.beats[i]?.action?.op === opName) return i;
    return -1;
  }

  function animateNumber(from, to, progress, mode) {
    const val = from + (to - from) * easeOutCubic(progress);
    if (mode === "usd_cents") return `$${val.toFixed(2)}`;
    if (mode === "usd_int") return `$${Math.round(val).toLocaleString("en-US")}`;
    if (mode === "pct1") return `+${val.toFixed(1)}%`;
    if (mode === "pct0") return `+${Math.round(val)}%`;
    return val.toFixed(1);
  }

  function renderCurvedArrow(x1, y1, cx, cy, x2, y2, progress, color) {
    const p = easeOutCubic(progress);
    if (p <= 0.02) return "";
    const len = 520;
    const ang = Math.atan2(y2 - cy, x2 - cx);
    const ah = 16;
    const a1x = x2 - ah * Math.cos(ang - 0.52);
    const a1y = y2 - ah * Math.sin(ang - 0.52);
    const a2x = x2 - ah * Math.cos(ang + 0.52);
    const a2y = y2 - ah * Math.sin(ang + 0.52);
    return `
      <svg class="leader-svg" viewBox="0 0 824 828" preserveAspectRatio="none">
        <path d="M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}" fill="none" stroke="${color}" stroke-width="5"
              stroke-linecap="round" stroke-dasharray="${len}" stroke-dashoffset="${((1 - p) * len).toFixed(1)}"/>
        ${p > 0.82 ? `<polygon points="${x2},${y2} ${a1x.toFixed(1)},${a1y.toFixed(1)} ${a2x.toFixed(1)},${a2y.toFixed(1)}" fill="${color}"/>` : ""}
      </svg>`;
  }

  function renderMinimalChrome(stage, stIdx, totalStages, frameIdx, totalFrames) {
    const pct = Math.min(100, Math.max(0, (frameIdx / Math.max(1, totalFrames - 1)) * 100));
    const isSlate = stage.world === "slate";
    return `
      <div class="hud-safe chrome-bar ${isSlate ? "slate" : "day"}">
        <span class="chrome-eyebrow tabular">${esc(stage.eyebrow)}</span>
        <span class="chrome-idx tabular">0${stIdx + 1} / 0${totalStages}</span>
      </div>
      <div class="hud-safe progress-track"><div class="progress-fill" style="width:${pct.toFixed(1)}%"></div></div>`;
  }

  function renderCenteredCaptions(bt, frameIdx, fps, isSlate) {
    const words = bt.words || [];
    if (!words.length) return "";
    const ms = (frameIdx / Math.max(1, fps || 30)) * 1000.0;
    let cur = 0;
    for (let i = 0; i < words.length; i++) if (ms >= words[i].start_ms - 33) cur = i;

    // Smart 3-4 word kinetic chunks (zero 1-word orphans, zero 8-word clunky paragraphs)
    let chunks = [];
    const n = words.length;
    if (n <= 4) {
      chunks = [[0, n]];
    } else if (n <= 7) {
      const mid = Math.ceil(n / 2);
      chunks = [[0, mid], [mid, n]];
    } else {
      const c1 = Math.ceil(n / 3);
      const c2 = Math.ceil((2 * n) / 3);
      chunks = [[0, c1], [c1, c2], [c2, n]];
    }
    const [s0, s1] = chunks.find(([a, b]) => cur >= a && cur < b) || chunks[chunks.length - 1];
    const slice = words.slice(s0, s1);
    const activeW = words[cur] || slice[0];
    const popRel = Math.max(0, (ms - (activeW.start_ms - 33)) / 1000.0 * 30.0);
    const popScale = 1.0 + 0.055 * (1 - clamp01(popRel / 6));

    const spans = slice
      .map((w, i) => {
        const isAct = s0 + i === cur;
        const st = isAct ? `style="transform:scale(${popScale.toFixed(3)});"` : "";
        return `<span class="cap-w${isAct ? " active" : ""}" ${st}>${esc(w.display)}</span>`;
      })
      .join(" ");
    return `<div class="hud-safe cap-pill ${isSlate ? "slate" : "day"}">${spans}</div>`;
  }

  window.KineticWidgets = {
    clamp01,
    easeOutCubic,
    easeInOut,
    esc,
    spring,
    beatState,
    hasOp,
    animateNumber,
    renderCurvedArrow,
    renderMinimalChrome,
    renderCenteredCaptions,
  };
})();
