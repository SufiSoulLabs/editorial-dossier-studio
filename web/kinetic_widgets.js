/* v4.3 Story-Arc Header & 2-Tier Swiss Editorial Frameless Captions (<= 150 lines).
 * Formats TTS-spelled number phrases into crisp numerals ($1,420, 40%, $19.50) and applies
 * 2-tier emphasis: solid ink highlight block on content/numeric words, crisp underline on
 * function connectors ("the", "to", "a", "is", "in") so filler words never shout.
 */
(function () {
  "use strict";

  const clamp01 = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - clamp01(x), 3);
  const NUM_RE = /(\$?\d[\d.,]*%?)/;
  const SINGLE_MAP = {
    "zero-dollar": "$0",
    "fourteen-dollar": "$14",
    "nineteen-fifty": "$19.50",
    "twenty-nineteen": "2019",
    "thirty-five": "$35",
    "fourteen-twenty": "$1,420",
  };
  const PCT_MAP = { forty: "40%", nineteen: "19%" };
  const FN_WORDS = new Set([
    "is", "the", "a", "an", "to", "of", "in", "on", "it", "and", "or",
    "like", "since", "which", "why", "by", "for", "at", "from", "you", "because",
  ]);

  function esc(str) {
    return String(str ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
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

  function formatDisplayWords(rawWords) {
    const out = [];
    for (let i = 0; i < rawWords.length; i++) {
      const w = rawWords[i];
      const low = String(w.display || "").toLowerCase().replace(/[.,!?;:'"’”]+$/g, "");
      const next = rawWords[i + 1];
      const nextLow = next ? String(next.display || "").toLowerCase().replace(/[.,!?;:'"’”]+$/g, "") : "";
      if (PCT_MAP[low] && nextLow === "percent") {
        out.push({ display: PCT_MAP[low], start_ms: w.start_ms, end_ms: next.end_ms || w.end_ms });
        i += 1;
        continue;
      }
      if (SINGLE_MAP[low]) {
        out.push({ display: SINGLE_MAP[low], start_ms: w.start_ms, end_ms: w.end_ms });
        continue;
      }
      out.push(w);
    }
    return out;
  }

  function renderMinimalChrome(stage, stIdx, totalStages, frameIdx, totalFrames, isSlate, stages) {
    const all = stages && stages.length ? stages : [stage];
    const labels = ["01 DECOY", "02 CREEP", "03 $1,420", "04 FIX"];
    const segs = all
      .map((s, i) => {
        const done = i < stIdx;
        const cur = i === stIdx;
        const span = Math.max(1, (s.end_frame || 1) - (s.start_frame || 0));
        const fill = done ? 100 : cur ? clamp01((frameIdx - (s.start_frame || 0)) / span) * 100 : 0;
        const isTwist = Boolean(s.is_twist_stage || i === 2);
        const lbl = labels[i] || `0${i + 1}`;
        return `
          <div class="arc-seg ${cur ? "cur" : done ? "done" : ""} ${isTwist ? "twist" : ""}">
            <div class="arc-lbl tabular">${esc(lbl)}</div>
            <div class="arc-bar"><div class="arc-fill" style="width:${fill.toFixed(1)}%;"></div></div>
          </div>`;
      })
      .join("");
    return `
      <div class="hud-safe chrome-bar ${isSlate ? "slate" : "day"}">
        <span class="chrome-eyebrow tabular">${esc(stage.eyebrow)}</span>
        <span class="chrome-idx tabular">0${stIdx + 1} / 0${totalStages}</span>
      </div>
      <div class="hud-safe arc-track ${isSlate ? "slate" : "day"}">${segs}</div>`;
  }

  function renderCenteredCaptions(bt, frameIdx, fps, isSlate) {
    const raw = bt.words || [];
    if (!raw.length) return "";
    const words = formatDisplayWords(raw);
    const ms = (frameIdx / Math.max(1, fps || 30)) * 1000.0;
    let cur = 0;
    for (let i = 0; i < words.length; i++) if (ms >= words[i].start_ms - 33) cur = i;

    let chunks = [];
    const n = words.length;
    if (n <= 4) chunks = [[0, n]];
    else if (n <= 7) { const mid = Math.ceil(n / 2); chunks = [[0, mid], [mid, n]]; }
    else { const c1 = Math.ceil(n / 3), c2 = Math.ceil((2 * n) / 3); chunks = [[0, c1], [c1, c2], [c2, n]]; }

    const [s0, s1] = chunks.find(([a, b]) => cur >= a && cur < b) || chunks[chunks.length - 1];
    const slice = words.slice(s0, s1);
    const chunkStartMs = (slice[0]?.start_ms || 0) - 33;
    const chunkRelF = Math.max(0, ((ms - chunkStartMs) / 1000.0) * 30.0);
    const slideY = (1 - easeOutCubic(chunkRelF / 5)) * 18;

    const activeW = words[cur] || slice[0];
    const popRel = Math.max(0, ((ms - (activeW.start_ms - 33)) / 1000.0) * 30.0);
    const popScale = 1.0 + 0.065 * (1 - clamp01(popRel / 5));

    const spans = slice
      .map((w, i) => {
        const isAct = s0 + i === cur;
        const disp = String(w.display || "");
        const cleanLow = disp.toLowerCase().replace(/[.,!?;:'"’”]+$/g, "");
        const isNum = NUM_RE.test(disp);
        const isFn = !isNum && FN_WORDS.has(cleanLow);
        const tier = isAct ? (isFn ? " active fn" : " active punch") : "";
        const cls = `cap-w${tier}${isNum ? " num" : ""}`;
        const st = isAct && !isFn ? `style="transform:scale(${popScale.toFixed(3)});"` : "";
        return `<span class="${cls}" ${st}>${esc(disp)}</span>`;
      })
      .join(" ");
    return `<div class="hud-safe tm-clip"><div class="cap-frameless ${isSlate ? "slate" : "day"}" style="transform:translateY(${slideY.toFixed(1)}px);">${spans}</div></div>`;
  }

  window.KineticWidgets = {
    clamp01, easeOutCubic, esc, beatState, hasOp, animateNumber, renderMinimalChrome, renderCenteredCaptions,
  };
})();
