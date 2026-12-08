/* v5.4 Story-Arc Header & General Smart Numeric Editorial Captions (<= 350 lines).
 * Deterministic English spoken-number parser + magazine shorthand formatter (1A strict $, 2A shorthand)
 * preserving word-level -33ms CTC highlight timing spans across any future episode.
 */
(function () {
  "use strict";

  const clamp01 = (x) => Math.max(0, Math.min(1, x));
  const easeOutCubic = (x) => 1 - Math.pow(1 - clamp01(x), 3);
  const NUM_RE = /(\$?\d[\d.,]*%?)/;
  const UNITS = { zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9 };
  const TEENS = { ten: 10, eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19 };
  const TENS = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };
  const SMALL = { ...UNITS, ...TEENS, ...TENS };
  const SCALES = { thousand: 1e3, million: 1e6, billion: 1e9, trillion: 1e12 };
  const SCALE_SYM = { thousand: "K", million: "M", billion: "B", trillion: "T" };
  const HYPHEN_UNITS = new Set(["hour", "year", "day"]);
  const SUFFIX_WORDS = new Set(["dollar", "dollars", "percent", "month", "months"]);
  const YEAR_CUES = new Set(["in", "since", "by", "from", "until", "before", "after", "during", "through", "year", "circa"]);

  function esc(str) {
    const raw = typeof window !== "undefined" && window.AECore?.smartTypo ? window.AECore.smartTypo(str) : String(str ?? "");
    return raw.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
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

  function _splitWord(w) {
    const raw = String(w?.display || ""), m = raw.match(/^(['"‘“\u2014\u2013]*)(.*?)([.,!?;:'"’”\u2014\u2013]*)$/);
    const low = (m ? m[2] : raw).toLowerCase();
    return { raw: w, lead: m ? m[1] : "", low, trail: m ? m[3] : "", parts: low ? low.split("-") : [], hyphen: low.includes("-") };
  }

  const _isNumPart = (t) => t in SMALL || t in SCALES || t === "hundred" || t === "point" || t === "and" || t === "oh" || t === "a";
  const _stripZeros = (s) => s.replace(/(\.\d*?[1-9])0+$/, "$1").replace(/\.0+$/, "");
  const _fmtScale = (num, sym) => `${_stripZeros(num.toFixed(2))}${sym}`;
  const _wordAllowed = (tw) => tw.parts.length > 0 && tw.parts.every(
    (p, idx) => _isNumPart(p) || (idx === tw.parts.length - 1 && (SUFFIX_WORDS.has(p) || (tw.hyphen && HYPHEN_UNITS.has(p))))
  );

  function _parsePairTail(flat, idx, allowOh) {
    if (idx >= flat.length) return null;
    const t = flat[idx].tok, nxt = flat[idx + 1]?.tok;
    if (allowOh && t === "oh" && nxt in UNITS && UNITS[nxt] > 0) return { val: UNITS[nxt], next: idx + 2 };
    if (t in TEENS) return { val: TEENS[t], next: idx + 1 };
    if (t in TENS) return nxt in UNITS && UNITS[nxt] > 0 ? { val: TENS[t] + UNITS[nxt], next: idx + 2 } : { val: TENS[t], next: idx + 1 };
    return null;
  }

  function _parseFrac(flat, idx) {
    const parts = [];
    let j = idx;
    while (j < flat.length) {
      const t = flat[j].tok;
      if (t in UNITS) { parts.push(String(UNITS[t])); j += 1; }
      else if (t in TEENS) { parts.push(String(TEENS[t])); j += 1; break; }
      else if (t in TENS) { const tail = _parsePairTail(flat, j, false); parts.push(String(tail.val)); j = tail.next; break; }
      else break;
    }
    return parts.length ? { frac: parts.join(""), next: j } : null;
  }

  function _parseSpokenSpan(toks, startW) {
    const flat = [];
    for (let k = startW; k < toks.length && k < startW + 16; k++) {
      if ((k > startW && (toks[k - 1].trail || toks[k - 1].raw.pause_after || toks[k].lead)) || !_wordAllowed(toks[k])) break;
      toks[k].parts.forEach((tok, j, arr) => flat.push({ tok, wIdx: k, isLast: j === arr.length - 1, hyphenInWord: toks[k].hyphen && j > 0 }));
    }
    if (!flat.length) return null;

    let current = 0, p = 0, isZero = false, total = 0, lastScale = Infinity, lastScaleP = 0;
    let paired = false, hasScale = false, hasDecimal = false, decText = "", decScale = "", isYear = false;
    const t0 = flat[0].tok;
    if (t0 === "a" && flat[1] && (flat[1].tok === "hundred" || flat[1].tok in SCALES)) { current = 1; p = 1; }
    else if (t0 in SMALL) { current = SMALL[t0]; p = 1; isZero = t0 === "zero"; }
    else if (t0 === "point") {
      const fd = _parseFrac(flat, 1);
      if (!fd) return null;
      hasDecimal = true; decText = `0.${fd.frac}`; p = fd.next;
      if (p < flat.length && flat[p].tok in SCALES) { decScale = SCALE_SYM[flat[p].tok]; hasScale = true; p += 1; }
    } else return null;
    while (!hasDecimal && p < flat.length) {
      const t = flat[p].tok;
      if (t === "point" && !paired) {
        const fd = _parseFrac(flat, p + 1);
        if (!fd) break;
        hasDecimal = true; decText = `${total + current}.${fd.frac}`; p = fd.next;
        if (p < flat.length && flat[p].tok in SCALES) { decScale = SCALE_SYM[flat[p].tok]; hasScale = true; p += 1; }
        break;
      }
      if (isZero) break;
      if (t === "and" && ((total > 0 && current === 0) || (current >= 100 && current % 100 === 0))) {
        if (p + 1 < flat.length && SMALL[flat[p + 1].tok] > 0) { p += 1; continue; }
        break;
      }
      if (t === "hundred" && current >= 1 && current <= 99 && !paired) {
        current *= 100; hasScale = true; p += 1;
      } else if (t in SCALES) {
        const sc = SCALES[t];
        if (sc >= lastScale) { p = lastScaleP; current = 0; break; }
        if (current === 0) break;
        total += current * sc; current = 0; lastScale = sc; lastScaleP = p + 1; paired = false; hasScale = true; p += 1;
      } else if (t in SMALL || (t === "oh" && total === 0 && (current === 19 || current === 20) && !paired)) {
        const v = SMALL[t];
        if (v > 0 && (current === 0 || current % 100 === 0)) { current += v; p += 1; }
        else if (current % 100 >= 20 && current % 100 <= 90 && current % 10 === 0 && t in UNITS && UNITS[t] > 0) { current += UNITS[t]; p += 1; }
        else if (total === 0 && !paired && current >= 1 && current <= 99) {
          const allowYear = (current === 19 || current === 20) && startW > 0 && YEAR_CUES.has(toks[startW - 1].low);
          const tail = _parsePairTail(flat, p, allowYear);
          if (!tail) break;
          const sameWord = flat[tail.next - 1].wIdx === startW, nextScale = tail.next < flat.length && flat[tail.next].tok in SCALES;
          const nextTok = flat[tail.next]?.tok;
          const casualHundred = current >= 1 && current <= 9 && flat[tail.next - 1].isLast && nextTok !== "dollar" && nextTok !== "month";
          if (!nextScale && !(allowYear && flat[tail.next - 1].isLast) && !casualHundred && (!sameWord || current >= 19)) break;
          if (allowYear && !nextScale) isYear = true;
          current = current * 100 + tail.val; paired = true; p = tail.next;
        } else break;
      } else break;
    }

    let isDollar = false, keepArticle = false, unitSuffix = "";
    if (p < flat.length) {
      const u = flat[p];
      if (u.tok === "dollar" || u.tok === "dollars") { isDollar = true; keepArticle = t0 === "a" && u.tok === "dollar"; p += 1; }
      else if (u.tok === "percent") { unitSuffix = "%"; p += 1; }
      else if (u.tok === "months") { unitSuffix = " mos"; p += 1; }
      else if (u.tok === "month" && (u.hyphenInWord || total + current > 1)) { unitSuffix = "-mo"; p += 1; }
      else if (HYPHEN_UNITS.has(u.tok) && u.hyphenInWord && u.isLast) { unitSuffix = `-${u.tok}`; p += 1; }
    }

    const lastTok = flat[p - 1];
    if (!lastTok || !lastTok.isLast) return null;
    const endW = lastTok.wIdx, val = total + current;
    if (isDollar || unitSuffix) isYear = false;
    else if (!hasDecimal && val >= 2000 && val <= 2099 && ((endW === startW && toks[startW].low === "two-thousand") || (startW > 0 && YEAR_CUES.has(toks[startW - 1].low)))) isYear = true;
    if (!hasScale && !hasDecimal && !isDollar && !unitSuffix && !isYear && val >= 0 && val <= 10) return null;

    let numStr;
    if (isYear) numStr = String(val);
    else if (hasDecimal) numStr = `${_stripZeros(decText)}${decScale}`;
    else if (val >= 1e12) numStr = _fmtScale(val / 1e12, "T");
    else if (val >= 1e9) numStr = _fmtScale(val / 1e9, "B");
    else if (val >= 1e6) numStr = _fmtScale(val / 1e6, "M");
    else if (val >= 1000) numStr = val % 100 === 0 ? _fmtScale(val / 1000, "K") : val.toLocaleString("en-US");
    else numStr = String(val);

    const art = keepArticle ? `${toks[startW].raw.display.slice(toks[startW].lead.length)} ` : "";
    return { endW, display: `${toks[startW].lead}${art}${isDollar ? "$" : ""}${numStr}${unitSuffix}${toks[endW].trail}` };
  }

  function formatDisplayWords(rawWords) {
    const toks = rawWords.map(_splitWord), out = [];
    for (let i = 0; i < rawWords.length; i++) {
      const m = _parseSpokenSpan(toks, i);
      if (m) {
        const first = rawWords[i], last = rawWords[m.endW];
        out.push({ display: m.display, start_ms: first.start_ms, ...(first.onset_ms !== undefined ? { onset_ms: first.onset_ms } : {}), end_ms: last.end_ms || first.end_ms, ...(last.pause_after ? { pause_after: true } : {}) });
        i = m.endW;
      } else out.push(rawWords[i]);
    }
    return out;
  }

  function _cleanEyebrow(raw) {
    return String(raw || "EXHIBIT B")
      .replace(/\bEP\.?\s*\d+\s*(?:\/\/|·|:|-)?\s*/gi, "")
      .replace(/(\/\/\s*)\d{2}\s+/g, "$1")
      .trim();
  }

  function renderMinimalChrome(stage, stIdx, totalStages, frameIdx, totalFrames, isSlate, stages, cleanChrome) {
    if (cleanChrome) {
      return `
      <div class="hud-safe chrome-bar ${isSlate ? "slate" : "day"}">
        <span class="chrome-eyebrow tabular">${esc(_cleanEyebrow(stage.eyebrow))}</span>
      </div>`;
    }
    const all = stages && stages.length ? stages : [stage];
    const labels = ["01 DECOY", "02 CREEP", "03 $1,420", "04 FIX"];
    // Group stages into <= 4 clean macro acts (legacy ep001/ep002 parity)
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

  const DANGLE = new Set(["a", "an", "the", "of", "to", "in", "on", "for", "and", "or", "but", "with", "from", "at", "by"]);

  function chunkCaptionWords(words, maxWords = 4) {
    const chunks = [];
    for (let i = 0; i < words.length; ) {
      const rem = words.length - i;
      let cut = Math.min(maxWords, rem), paused = false;
      for (let k = 1; k < cut; k++) {
        if (words[i + k].pause_after || /[.!?,;:]$/.test(String(words[i + k].display || ""))) { cut = k + 1; paused = true; break; }
      }
      if (!paused && cut === maxWords && rem === maxWords + 1) cut = 3; // balance 5 -> 3 + 2 (no 1-word orphan)
      else if (!paused && cut >= 3 && i + cut < words.length) {
        const lastW = String(words[i + cut - 1].display || "").toLowerCase().replace(/[^a-z0-9]/g, "");
        if (DANGLE.has(lastW)) cut -= 1;
      }
      chunks.push([i, i + cut]);
      i += cut;
    }
    return chunks.length ? chunks : [[0, words.length]];
  }

  function renderCenteredCaptions(bt, frameIdx, fps, isSlate) {
    const raw = bt.words || [];
    if (!raw.length) return "";
    const textToks = String(bt.text || "").replace(/\.\.\./g, " ").replace(/[\u2014\u2013]/g, " ").split(/\s+/).filter((t) => t.replace(/^[.,?!'"]+|[.,?!'"]+$/g, ""));
    const tagged = textToks.length === raw.length ? raw.map((w, i) => (/[.!?,;:]["'’”]*$/.test(textToks[i]) ? { ...w, pause_after: true } : w)) : raw;
    const words = formatDisplayWords(tagged);
    const ms = (frameIdx / Math.max(1, fps || 30)) * 1000.0;
    const wStart = (w) => w?.onset_ms ?? w?.start_ms ?? 0;
    let cur = 0;
    for (let i = 0; i < words.length; i++) if (ms >= wStart(words[i]) - 33) cur = i;

    const chunks = chunkCaptionWords(words, 4);
    const [s0, s1] = chunks.find(([a, b]) => cur >= a && cur < b) || chunks[chunks.length - 1];
    const slice = words.slice(s0, s1);
    const chunkStartMs = wStart(slice[0]) - 33;
    const chunkRelF = frameIdx === 0 ? 5 : Math.max(0, ((ms - chunkStartMs) / 1000.0) * 30.0);
    const slideY = (1 - easeOutCubic(chunkRelF / 5)) * 12;

    const activeW = words[cur] || slice[0];
    const popRel = frameIdx === 0 ? 5 : Math.max(0, ((ms - (wStart(activeW) - 33)) / 1000.0) * 30.0);
    const wipePct = (easeOutCubic(popRel / 5) * 100).toFixed(1);

    const STOP = new Set(["the", "a", "an", "in", "of", "to", "on", "is", "it", "and", "for", "that", "you", "your", "why", "so"]);
    const spans = slice
      .map((w, i) => {
        const rawLow = String(w.display || "").toLowerCase().replace(/[^a-z0-9]/g, "");
        const isAct = s0 + i === cur && !STOP.has(rawLow), isNum = NUM_RE.test(w.display || "");
        const cls = `cap-w${isAct ? " active" : ""}${isNum ? " num" : ""}`, txt = esc(w.display);
        const st = isAct ? `data-w="${txt.replace(/"/g, "&quot;")}" style="--wipe:${wipePct}%;"` : "";
        return `<span class="${cls}" ${st}>${txt}</span>`;
      })
      .join(" ");
    return `<div class="hud-safe tm-clip"><div class="cap-frameless ${isSlate ? "slate" : "day"}" style="transform:translateY(${slideY.toFixed(1)}px);">${spans}</div></div>`;
  }

  function renderCarouselCaption(slide, isSlate) {
    const fg = isSlate ? "#F8F5EE" : "#161F30";
    const sub = isSlate ? "#F2C56B" : "#C62828";
    const rule = isSlate ? "rgba(242,197,107,0.32)" : "rgba(22,31,48,0.22)";
    const cap = esc(slide.caption || "");
    const num = esc(slide.num || "");
    return `
      <div style="width:100%;display:flex;flex-direction:column;gap:18px;padding-top:8px;">
        <div style="font-family:var(--font-editorial);font-size:34px;font-weight:600;line-height:1.25;color:${fg};text-align:center;">${cap}</div>
        <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid ${rule};padding-top:14px;font-family:var(--font-mono);font-size:18px;font-weight:700;letter-spacing:0.14em;color:${sub};">
          <span>EXHIBIT B</span><span>${num} &rarr;</span>
        </div>
      </div>`;
  }

  function renderDossierStamp(slide) {
    const items = (slide.bullets || [])
      .map(
        (b, i) => `
      <div style="display:flex;gap:22px;align-items:flex-start;padding:22px 0;border-top:1px solid rgba(242,197,107,0.24);">
        <span style="font-family:var(--font-mono);font-size:26px;font-weight:700;color:#F2C56B;min-width:48px;">0${i + 1}</span>
        <span style="font-family:var(--font-editorial);font-size:36px;line-height:1.28;color:#FAF7F0;">${esc(b)}</span>
      </div>`
      )
      .join("");
    return `
      <div style="position:absolute;left:96px;right:96px;top:118px;bottom:96px;display:flex;flex-direction:column;justify-content:space-between;z-index:15;">
        <div>
          <div style="display:inline-block;padding:8px 18px;border:1px solid rgba(242,197,107,0.45);background:rgba(242,197,107,0.12);font-family:var(--font-mono);font-size:19px;font-weight:700;letter-spacing:0.16em;color:#F2C56B;">${esc(slide.eyebrow || "DOSSIER TAKEAWAY")}</div>
          <div style="margin-top:26px;font-family:var(--font-display);font-size:102px;line-height:0.94;letter-spacing:-0.02em;color:#FAF7F0;">${esc(slide.headline || "")}</div>
          <div style="width:180px;height:4px;background:#FF6B57;margin:30px 0 18px;"></div>
          <div>${items}</div>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid rgba(242,197,107,0.34);padding-top:18px;font-family:var(--font-mono);font-size:19px;font-weight:700;letter-spacing:0.14em;color:#F2C56B;">
          <span>${esc(slide.footer || "EXHIBIT B")}</span><span>${esc(slide.num || "06 / 06")}</span>
        </div>
      </div>`;
  }

  window.KineticWidgets = {
    clamp01, easeOutCubic, esc, beatState, hasOp, animateNumber, formatDisplayWords, chunkCaptionWords,
    renderMinimalChrome, renderCenteredCaptions, renderCarouselCaption, renderDossierStamp,
  };
})();
