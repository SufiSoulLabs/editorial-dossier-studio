/* v4 After Effects Motion Chrome & Track-Matte Kinetic Captions (<= 140 lines).
 * Minimal top dossier progress bar + 3-4 word kinetic captions with baseline track-matte
 * slide-up per chunk and active-word scale pop at -33ms anticipation.
 */
(function () {
  "use strict";

  const clamp01 = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - clamp01(x), 3);

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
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

  function renderMinimalChrome(stage, stIdx, totalStages, frameIdx, totalFrames, isSlate) {
    const pct = Math.min(100, Math.max(0, (frameIdx / Math.max(1, totalFrames - 1)) * 100));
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
    const chunkStartMs = (slice[0]?.start_ms || 0) - 33;
    const chunkRelF = Math.max(0, ((ms - chunkStartMs) / 1000.0) * 30.0);
    const slideY = (1 - easeOutCubic(chunkRelF / 5)) * 22;

    const activeW = words[cur] || slice[0];
    const popRel = Math.max(0, ((ms - (activeW.start_ms - 33)) / 1000.0) * 30.0);
    const popScale = 1.0 + 0.08 * (1 - clamp01(popRel / 5));

    const spans = slice
      .map((w, i) => {
        const isAct = s0 + i === cur;
        const st = isAct ? `style="transform:scale(${popScale.toFixed(3)});"` : "";
        return `<span class="cap-w${isAct ? " active" : ""}" ${st}>${esc(w.display)}</span>`;
      })
      .join(" ");
    return `<div class="hud-safe tm-clip"><div class="cap-pill ${isSlate ? "slate" : "day"}" style="transform:translateY(${slideY.toFixed(1)}px);">${spans}</div></div>`;
  }

  window.KineticWidgets = {
    clamp01,
    easeOutCubic,
    esc,
    beatState,
    hasOp,
    animateNumber,
    renderMinimalChrome,
    renderCenteredCaptions,
  };
})();
