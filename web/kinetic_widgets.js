/* v4.2 Story-Arc Header & Smart Numeric Frameless Editorial Captions (<= 145 lines).
 * Converts TTS-spelled number phrases ("fourteen-twenty", "forty percent", "nineteen-fifty")
 * into crisp editorial numerals ("$1,420", "40%", "$19.50") while preserving -33ms CTC sync.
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
    "two-thousand": "2000",
    "six-hour": "6-hour",
    "one-percent": "1%",
    "twenty-eight": "28%",
    "thirty-five": "35",
    "three-hundred": "$300K",
  };
  const PHRASE_MAP = [
    [["one", "point", "zero", "seven", "million"], "$1.07M"],
    [["one", "hundred", "thousand"], "$100K"],
    [["three", "hundred", "thousand"], "$300K"],
    [["seven", "sixty-nine", "thousand"], "$769K"],
    [["seven", "sixty", "nine", "thousand"], "$769K"],
    [["two", "eighty-two", "thousand"], "$282K"],
    [["two", "eighty", "two", "thousand"], "$282K"],
    [["fifty-nine", "thousand", "dollars"], "$59K"],
    [["fifty", "nine", "thousand", "dollars"], "$59K"],
    [["fourteen", "thousand", "dollars"], "$14K"],
    [["six", "thousand", "dollars"], "$6K"],
    [["forty-five", "thousand"], "$45K"],
    [["forty", "five", "thousand"], "$45K"],
    [["fifty-nine", "thousand"], "$59K"],
    [["fifty", "nine", "thousand"], "$59K"],
    [["twenty-two", "thousand"], "$22K"],
    [["twenty", "two", "thousand"], "$22K"],
    [["fourteen", "thousand"], "$14K"],
    [["eight", "thousand"], "$8K"],
    [["six", "thousand"], "$6K"],
    [["seven", "hundred", "one"], "$701"],
    [["seven", "hundred"], "$700"],
    [["eighty-four", "months"], "84 mos"],
    [["eighty-four", "month"], "84-mo"],
    [["forty-eight", "months"], "48 mos"],
    [["forty-eight", "month"], "48-mo"],
    [["one", "million"], "$1M"],
    [["seven", "percent"], "7%"],
    [["eight", "percent"], "8%"],
  ];
  const PCT_MAP = { forty: "40%", nineteen: "19%", ninety: "90%", one: "1%", "twenty-eight": "28%", sixty: "60%", eight: "8%" };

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

  function _cleanTok(w) {
    return String(w?.display || "").toLowerCase().replace(/[.,!?;:'"’”]+$/g, "");
  }

  function formatDisplayWords(rawWords) {
    const out = [];
    for (let i = 0; i < rawWords.length; i++) {
      const w = rawWords[i];
      let matched = false;
      for (const [seq, repl] of PHRASE_MAP) {
        if (i + seq.length <= rawWords.length && seq.every((tok, k) => _cleanTok(rawWords[i + k]) === tok)) {
          out.push({ display: repl, start_ms: w.start_ms, end_ms: rawWords[i + seq.length - 1].end_ms || w.end_ms });
          i += seq.length - 1;
          matched = true;
          break;
        }
      }
      if (matched) continue;
      const low = _cleanTok(w);
      const next = rawWords[i + 1];
      const nextLow = next ? _cleanTok(next) : "";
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
    // Group stages into <= 4 clean macro acts (zero unreadable ant-text on 5-6 stage episodes!)
    const acts = [];
    if (all.length <= 4) {
      all.forEach((s, i) => acts.push({
        lbl: s.payload?.act_label || s.payload?.arc_label || labels[i] || `0${i + 1}`,
        start: s.start_frame || 0,
        end: s.end_frame || 1,
        isTwist: Boolean(s.is_twist_stage || i === 2),
        indices: [i],
      }));
    } else {
      all.forEach((s, i) => {
        const lbl = s.payload?.act_label || (i === 0 ? "01 HOOK" : i === 1 ? "02 PROOF" : i < all.length - 1 ? "03 TRAP" : "04 RULE");
        const prev = acts[acts.length - 1];
        if (prev && prev.lbl === lbl) {
          prev.end = Math.max(prev.end, s.end_frame || 1);
          prev.isTwist = prev.isTwist || Boolean(s.is_twist_stage);
          prev.indices.push(i);
        } else if (acts.length < 4) {
          acts.push({ lbl, start: s.start_frame || 0, end: s.end_frame || 1, isTwist: Boolean(s.is_twist_stage), indices: [i] });
        } else {
          prev.end = Math.max(prev.end, s.end_frame || 1);
          prev.isTwist = prev.isTwist || Boolean(s.is_twist_stage);
          prev.indices.push(i);
        }
      });
    }
    const segs = acts
      .map((a) => {
        const cur = a.indices.includes(stIdx);
        const done = Math.max(...a.indices) < stIdx;
        const span = Math.max(1, a.end - a.start);
        const fill = done ? 100 : cur ? clamp01((frameIdx - a.start) / span) * 100 : 0;
        return `
          <div class="arc-seg ${cur ? "cur" : done ? "done" : ""} ${a.isTwist ? "twist" : ""}">
            <div class="arc-lbl tabular">${esc(a.lbl)}</div>
            <div class="arc-bar"><div class="arc-fill" style="width:${fill.toFixed(1)}%;"></div></div>
          </div>`;
      })
      .join("");
    return `
      <div class="hud-safe chrome-bar ${isSlate ? "slate" : "day"}">
        <span class="chrome-eyebrow tabular">${esc(stage.eyebrow)}</span>
        <span class="chrome-idx tabular">FOLIO 0${stIdx + 1} / 0${totalStages}</span>
      </div>
      <div class="hud-safe arc-track ${isSlate ? "slate" : "day"}" style="grid-template-columns:repeat(${acts.length},1fr);">${segs}</div>`;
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
    const slideY = (1 - easeOutCubic(chunkRelF / 5)) * 20;

    const activeW = words[cur] || slice[0];
    const popRel = Math.max(0, ((ms - (activeW.start_ms - 33)) / 1000.0) * 30.0);
    const popScale = 1.0 + 0.08 * (1 - clamp01(popRel / 5));

    const STOP = new Set(["the", "a", "an", "in", "of", "to", "on", "is", "it", "and", "for", "that", "you", "your", "why", "so"]);
    const spans = slice
      .map((w, i) => {
        const rawLow = String(w.display || "").toLowerCase().replace(/[^a-z0-9]/g, "");
        const isAct = s0 + i === cur && !STOP.has(rawLow);
        const isNum = NUM_RE.test(w.display || "");
        const cls = `cap-w${isAct ? " active" : ""}${isNum ? " num" : ""}`;
        const st = isAct ? `style="transform:scale(${popScale.toFixed(3)});"` : "";
        return `<span class="${cls}" ${st}>${esc(w.display)}</span>`;
      })
      .join(" ");
    return `<div class="hud-safe tm-clip"><div class="cap-frameless ${isSlate ? "slate" : "day"}" style="transform:translateY(${slideY.toFixed(1)}px);">${spans}</div></div>`;
  }

  window.KineticWidgets = {
    clamp01, easeOutCubic, esc, beatState, hasOp, animateNumber, renderMinimalChrome, renderCenteredCaptions,
  };
})();
