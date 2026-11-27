/* High-Energy Bloomberg Data-Kinetic Widgets (strictly deterministic frame math, <= 200 lines).
 * Provides rolling numeric odometers, live SVG sparklines, animated stacked cost bars,
 * telemetry KPI strips, and living Lane 1 chapter/timecode chrome.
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

  function animateNumber(from, to, progress, mode) {
    const val = from + (to - from) * easeOutCubic(progress);
    if (mode === "usd_cents") return `$${val.toFixed(2)}`;
    if (mode === "usd_int") return `$${Math.round(val).toLocaleString("en-US")}`;
    if (mode === "pct1") return `+${val.toFixed(1)}%`;
    if (mode === "pct0") return `+${Math.round(val)}%`;
    return val.toFixed(1);
  }

  function renderTelemetryStrip(items, isSlate) {
    const cls = isSlate ? "tele-strip slate" : "tele-strip day";
    const cells = items
      .map((it) => {
        const hi = it.active ? " active" : "";
        const tone = it.tone ? ` tone-${it.tone}` : "";
        return `
          <div class="tele-cell${hi}${tone}">
            <div class="tele-k tabular">${esc(it.label)}</div>
            <div class="tele-v tabular">${esc(it.value)}</div>
          </div>`;
      })
      .join("");
    return `<div class="${cls}">${cells}</div>`;
  }

  function renderSparkline(points, progress, color, labelLeft, labelRight) {
    const p = easeOutCubic(progress);
    const w = 680;
    const h = 92;
    const padX = 24;
    const padY = 16;
    const minV = Math.min(...points);
    const maxV = Math.max(...points);
    const span = Math.max(0.01, maxV - minV);
    const coords = points.map((v, i) => {
      const x = padX + (i / Math.max(1, points.length - 1)) * (w - padX * 2);
      const y = h - padY - ((v - minV) / span) * (h - padY * 2);
      return [x, y];
    });
    const dLine = coords.map(([x, y], i) => `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
    const dArea = `${dLine} L ${coords[coords.length - 1][0].toFixed(1)} ${h} L ${coords[0][0].toFixed(1)} ${h} Z`;
    const len = 760;
    const lastIdx = Math.min(coords.length - 1, Math.floor(p * (coords.length - 1)));
    const [nx, ny] = coords[lastIdx];

    return `
      <div class="spark-card">
        <div class="spark-head">
          <span class="tabular spark-lbl">${esc(labelLeft)}</span>
          <span class="tabular spark-val" style="color:${color};">${esc(labelRight)}</span>
        </div>
        <svg viewBox="0 0 ${w} ${h}" class="spark-svg">
          <line x1="${padX}" y1="${h - padY}" x2="${w - padX}" y2="${h - padY}" stroke="#D3CBB8" stroke-width="1.5" stroke-dasharray="4 4"/>
          <path d="${dArea}" fill="${color}" fill-opacity="${(0.14 * p).toFixed(3)}"/>
          <path d="${dLine}" fill="none" stroke="${color}" stroke-width="4" stroke-linecap="round"
                stroke-dasharray="${len}" stroke-dashoffset="${((1 - p) * len).toFixed(1)}"/>
          <circle cx="${nx.toFixed(1)}" cy="${ny.toFixed(1)}" r="7" fill="${color}" stroke="#FFFFFF" stroke-width="2.5"/>
        </svg>
      </div>`;
  }

  function renderStackedCostBar(segments, progress, title) {
    const p = easeOutCubic(progress);
    const bars = segments
      .map((s) => {
        const w = (s.pct * p).toFixed(1);
        return `<div class="sbar-seg" style="width:${w}%;background:${s.color};"></div>`;
      })
      .join("");
    const legend = segments
      .map(
        (s) =>
          `<span class="sbar-leg tabular"><i style="background:${s.color};"></i>${esc(s.label)} <b>${esc(s.value)}</b></span>`
      )
      .join("");
    return `
      <div class="sbar-card">
        <div class="sbar-title tabular">${esc(title)}</div>
        <div class="sbar-track">${bars}</div>
        <div class="sbar-legends">${legend}</div>
      </div>`;
  }

  function renderLane1Chrome(stage, stIdx, totalStages, frameIdx, totalFrames, fps) {
    const pct = Math.min(100, Math.max(0, (frameIdx / Math.max(1, totalFrames - 1)) * 100));
    const sec = frameIdx / Math.max(1, fps || 30);
    const tc = `00:${sec.toFixed(1).padStart(4, "0")}`;
    const dots = Array.from({ length: totalStages }, (_, i) => {
      const cls = i === stIdx ? "ch-pill active" : i < stIdx ? "ch-pill done" : "ch-pill";
      return `<span class="${cls} tabular">0${i + 1}</span>`;
    }).join("");
    const pulse = frameIdx % 18 < 9 ? "1" : "0.35";

    return `
      <div class="l1-row">
        <span class="eyebrow"><span class="rec-dot" style="opacity:${pulse};">●</span> ${esc(stage.eyebrow)}</span>
        <span class="l1-right">${dots}<span class="tc-readout tabular">${tc}</span></span>
      </div>
      <div class="progress-track"><div class="progress-fill" style="width:${pct.toFixed(1)}%"></div></div>`;
  }

  function spring(t, durFrames) {
    const p = clamp01(t / Math.max(1, durFrames));
    if (p >= 1) return 1;
    const zeta = 0.72, wn = 9.5, wd = wn * Math.sqrt(1 - zeta * zeta);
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

  window.KineticWidgets = {
    animateNumber,
    renderTelemetryStrip,
    renderSparkline,
    renderStackedCostBar,
    renderLane1Chrome,
    easeOutCubic,
    clamp01,
    spring,
    beatState,
    hasOp,
    esc,
  };
})();
