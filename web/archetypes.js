/* 6 Composable Minimalist Analog-Noir Physical Proof Archetypes + Spring Solver.
 * Strictly 2D declarative HTML/SVG (pure DOM), >=2px vector strokes for 3.2 Mbps VMAF survival,
 * role-aware WCAG brass ink-pills on Warm Editorial, and Frame-0 80% pre-staged focal object.
 */
(function () {
  "use strict";

  const clamp01 = (x) => Math.max(0, Math.min(1, x));

  // Critically-underdamped spring (zeta = 0.78) for tactile mechanical settle
  function spring(t, durFrames) {
    const p = clamp01(t / Math.max(1, durFrames));
    if (p >= 1) return 1;
    const zeta = 0.78;
    const wn = 9.2;
    const wd = wn * Math.sqrt(1 - zeta * zeta);
    return 1 - Math.exp(-zeta * wn * p) * (Math.cos(wd * p) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * p));
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function beatState(stage, frame) {
    let activeIdx = 0;
    for (let i = 0; i < stage.beats.length; i++) {
      if (frame >= stage.beats[i].start_frame) activeIdx = i;
    }
    const active = stage.beats[activeIdx] || stage.beats[0];
    const rel = Math.max(0, frame - active.start_frame);
    const dur = Math.max(1, active.end_frame - active.start_frame);
    return { activeIdx, active, rel, dur, p: clamp01(rel / dur) };
  }

  function hasPassedOp(stage, activeIdx, opName) {
    for (let i = 0; i <= activeIdx; i++) {
      if (stage.beats[i]?.action?.op === opName) return i;
    }
    return -1;
  }

  function renderSerratedReceipt(stage, frame) {
    const { activeIdx, active, rel } = beatState(stage, frame);
    const pay = stage.payload || {};
    const items = pay.items || [];
    const stampIdx = hasPassedOp(stage, activeIdx, "stamp_reveal");
    const hiIdx = hasPassedOp(stage, activeIdx, "highlight_row");
    const flipIdx = hasPassedOp(stage, activeIdx, "strike_and_flip");
    const dimIdx = hasPassedOp(stage, activeIdx, "dim_except_delta");

    const stampP = stampIdx >= 0 ? spring(frame - stage.beats[stampIdx].start_frame, 10) : 0;
    const hiP = hiIdx >= 0 ? clamp01((frame - stage.beats[hiIdx].start_frame) / 10) : 0;
    const flipP = flipIdx >= 0 ? spring(frame - stage.beats[flipIdx].start_frame, 9) : 0;
    const dimActive = dimIdx >= 0;

    // Serrated zig-zag SVG edge
    const teeth = Array.from({ length: 28 }, (_, i) => `${i * 26},${i % 2 === 0 ? 0 : 10}`).join(" ");
    const rowsHtml = items
      .filter((it) => it.id !== "delta_550")
      .map((it) => {
        const isShip = it.id === "ship_fee";
        const isOld = it.id === "mug_2019";
        const isNew = it.id === "mug_2026";
        if (isNew && flipIdx < 0) return "";
        const strike = isOld && flipIdx >= 0;
        const dim = dimActive ? "opacity:0.26;" : "";
        const hiStyle =
          isShip && hiIdx >= 0
            ? `background:linear-gradient(90deg, rgba(230,184,92,${(0.24 * hiP).toFixed(3)}) ${(hiP * 100).toFixed(1)}%, transparent 0%);`
            : "";
        const valColor = isShip
          ? "var(--noir-gain)"
          : it.accent === "loss"
            ? "var(--noir-loss)"
            : "var(--noir-ink)";
        const enterTx = isNew ? `transform:translateY(${((1 - flipP) * 14).toFixed(1)}px);opacity:${flipP.toFixed(2)};` : "";
        return `
          <div class="rcpt-row" style="${dim}${hiStyle}${enterTx}">
            <span class="rcpt-lbl">${esc(it.label)}</span>
            <span class="rcpt-val tabular" style="color:${valColor};${strike ? "text-decoration:line-through;text-decoration-color:var(--noir-loss);text-decoration-thickness:3px;opacity:0.55;" : ""}">${esc(it.value)}</span>
          </div>`;
      })
      .join("");

    const deltaItem = items.find((it) => it.id === "delta_550");
    const showReticle = flipIdx >= 0 && !dimActive;
    return `
      <div class="proof-card receipt-card">
        <svg class="serrated-edge" viewBox="0 0 702 12" preserveAspectRatio="none"><polyline points="${teeth}" fill="none" stroke="var(--noir-rule)" stroke-width="2"/></svg>
        <div class="rcpt-head">
          <div class="tabular rcpt-merchant">${esc(pay.merchant || "ARCHIVAL RECEIPT")}</div>
          <div class="tabular rcpt-code">REF // #0409-US</div>
        </div>
        <div class="rcpt-divider"></div>
        <div class="rcpt-body">
          ${rowsHtml}
          ${showReticle ? `<div class="reticle-tag tabular">┌ SKU DRIFT DETECTED ┘</div>` : ""}
        </div>
        <div class="rcpt-divider"></div>
        <div class="rcpt-hero-row">
          <div class="rcpt-hero-lbl tabular">${dimActive ? "EMBEDDED SHIPPING DELTA" : "STATED SHIPPING FEE"}</div>
          <div class="rcpt-hero-box tabular" style="border-color:${dimActive ? "var(--noir-loss)" : "var(--noir-gain)"};color:${dimActive ? "var(--noir-loss)" : "var(--noir-gain)"};transform:scale(${(0.92 + 0.08 * stampP).toFixed(3)});">
            ${esc(dimActive && deltaItem ? deltaItem.value : pay.hero_number || "$0.00")}
          </div>
        </div>
        <div class="rcpt-wit tabular" style="opacity:${hiIdx >= 0 ? "0.95" : "0.45"};">${esc(stage.wit_label)}</div>
      </div>`;
  }

  function renderHairlineChart(stage, frame) {
    const { activeIdx } = beatState(stage, frame);
    const pay = stage.payload || {};
    const s0 = (pay.series || [])[0] || { values: [25, 29, 32, 35], delta: "+40%" };
    const s1 = (pay.series || [])[1] || { values: [100, 106, 113, 119.4], delta: "+19.4%" };

    const draw0 = hasPassedOp(stage, activeIdx, "draw_series");
    const draw1 = activeIdx >= 1 ? 1 : -1;
    const reticleIdx = hasPassedOp(stage, activeIdx, "reticle_lock");
    const noteIdx = hasPassedOp(stage, activeIdx, "type_footnote");
    const collapseIdx = hasPassedOp(stage, activeIdx, "collapse_to_rules");

    const p0 = draw0 >= 0 ? clamp01((frame - stage.beats[draw0].start_frame) / 26) : 0;
    const p1 = draw1 >= 0 ? clamp01((frame - stage.beats[draw1].start_frame) / 26) : 0;
    const retP = reticleIdx >= 0 ? spring(frame - stage.beats[reticleIdx].start_frame, 10) : 0;
    const colP = collapseIdx >= 0 ? clamp01((frame - stage.beats[collapseIdx].start_frame) / 16) : 0;

    // Deterministic SVG coordinates inside 700x360 viewBox
    const path0 = "M 70 280 L 250 230 L 430 185 L 610 132";
    const path1 = "M 70 250 L 250 198 L 430 135 L 610 74";
    const len = 620;
    const xTicks = (pay.x_axis || ["2019", "2021", "2023", "2026"])
      .map((yr, i) => `<text x="${70 + i * 180}" y="330" fill="#454A56" font-family="IBM Plex Mono" font-size="18" text-anchor="middle">${esc(yr)}</text>`)
      .join("");

    return `
      <div class="proof-card editorial-card">
        <div class="chart-top">
          <div class="chart-title">Free-Shipping Minimum vs. Base SKU Drift</div>
          ${reticleIdx >= 0 ? `<div class="editorial-brass-pill tabular" style="font-size:28px;font-weight:700;transform:scale(${(0.9 + 0.1 * retP).toFixed(3)});">${esc(pay.callout?.value || "+19.4%")}</div>` : `<div class="tabular" style="font-size:16px;color:var(--editorial-ink-muted);">INDEX 2019 = BASE</div>`}
        </div>
        <svg class="chart-svg" viewBox="0 0 700 350" style="opacity:${(1 - 0.65 * colP).toFixed(2)};">
          <line x1="55" y1="295" x2="645" y2="295" stroke="#111622" stroke-width="2"/>
          <line x1="55" y1="50" x2="55" y2="295" stroke="#111622" stroke-width="2"/>
          <line x1="55" y1="175" x2="645" y2="175" stroke="#C8C0B0" stroke-width="1.5" stroke-dasharray="6 6"/>
          ${p1 > 0.2 ? `<polygon points="70,250 250,198 430,135 610,74 610,132 430,185 250,230 70,280" fill="rgba(190,38,23,${(0.12 * p1).toFixed(3)})"/>` : ""}
          <path d="${path0}" fill="none" stroke="#94660D" stroke-width="4" stroke-linecap="round" stroke-dasharray="${len}" stroke-dashoffset="${((1 - p0) * len).toFixed(1)}"/>
          <path d="${path1}" fill="none" stroke="#BE2617" stroke-width="4.5" stroke-linecap="round" stroke-dasharray="${len}" stroke-dashoffset="${((1 - p1) * len).toFixed(1)}"/>
          ${p0 > 0.9 ? `<circle cx="610" cy="132" r="7" fill="#94660D"/><text x="615" y="174" fill="#111622" font-family="IBM Plex Mono" font-size="18" font-weight="700" text-anchor="end">$35 (+40%)</text>` : ""}
          ${p1 > 0.9 ? `<circle cx="610" cy="74" r="8" fill="#BE2617"/><text x="615" y="60" fill="#BE2617" font-family="IBM Plex Mono" font-size="20" font-weight="700" text-anchor="end">+19.4% FASTER</text>` : ""}
          ${xTicks}
        </svg>
        <div class="editorial-footnote tabular" style="opacity:${noteIdx >= 0 ? "1" : "0.25"};">${esc(pay.footnote?.text || stage.wit_label)}</div>
      </div>`;
  }

  function renderLedgerDiff(stage, frame, dir) {
    const { activeIdx } = beatState(stage, frame);
    const pay = stage.payload || {};
    const rows = pay.rows || [];
    const seqIdx = hasPassedOp(stage, activeIdx, "reveal_rows_sequential");
    const heroIdx = hasPassedOp(stage, activeIdx, "hero_lock_and_stamp");
    const glowIdx = hasPassedOp(stage, activeIdx, "glow_pin");

    // Check if we are currently inside the 260ms pre-twist dead-air vacuum
    const tw = dir.twist_silence_window_ms;
    const ms = (frame / 30.0) * 1000.0;
    const inVacuum = tw && ms >= tw.start_ms && ms <= tw.end_ms;

    const seqRel = seqIdx >= 0 ? Math.max(0, frame - stage.beats[seqIdx].start_frame) : 0;
    const seqDur = seqIdx >= 0 ? Math.max(18, stage.beats[seqIdx].end_frame - stage.beats[seqIdx].start_frame) : 60;
    const heroP = heroIdx >= 0 ? spring(frame - stage.beats[heroIdx].start_frame, 10) : 0;

    const rowsHtml = rows
      .map((r, i) => {
        const thresh = Math.floor((i / Math.max(1, rows.length)) * seqDur * 0.72);
        const vis = seqIdx >= 0 && seqRel >= thresh;
        const p = vis ? spring(seqRel - thresh, 8) : 0;
        const col = r.accent === "loss" ? "var(--noir-loss)" : "var(--noir-ink)";
        return `
          <div class="ledger-row" style="opacity:${p.toFixed(2)};transform:translateX(${((1 - p) * -14).toFixed(1)}px);">
            <span class="ledger-lbl tabular">${esc(r.label)}</span>
            <span class="ledger-val tabular" style="color:${col};">${esc(r.value)}</span>
          </div>`;
      })
      .join("");

    const ruleW = inVacuum ? "100%" : heroIdx >= 0 ? "100%" : "0%";
    return `
      <div class="proof-card ledger-card">
        <div class="ledger-head tabular">ANNUAL HOUSEHOLD COST AUDIT // USD</div>
        <div class="ledger-rows">${rowsHtml}</div>
        <div class="ledger-rule-wrap">
          <div class="ledger-rule" style="width:${ruleW};"></div>
        </div>
        ${
          heroIdx >= 0
            ? `<div class="ledger-total" style="transform:translateY(${((1 - heroP) * 10).toFixed(1)}px);opacity:${heroP.toFixed(2)};">
                 <div class="ledger-total-lbl tabular">${esc(pay.total?.label || "TRUE ANNUAL COST")}</div>
                 <div class="ledger-hero tabular">${esc(pay.hero_number || "$1,420")} <span class="ledger-yr">/ YR</span>${glowIdx >= 0 ? `<span class="brass-pin">●</span>` : ""}</div>
                 <div class="rubber-stamp tabular" style="transform:rotate(-4deg) scale(${(1.18 - 0.18 * heroP).toFixed(3)});">${esc(pay.stamp_text || "PAID IN FULL")}</div>
               </div>`
            : `<div class="ledger-vacuum tabular">${inVacuum ? "CALCULATING TRUE TOTAL _" : "AUDIT IN PROGRESS"}</div>`
        }
      </div>`;
  }

  function renderScaleComparison(stage, frame) {
    const { activeIdx } = beatState(stage, frame);
    const pay = stage.payload || {};
    const quoteIdx = hasPassedOp(stage, activeIdx, "dim_and_quote");
    const qP = quoteIdx >= 0 ? spring(frame - stage.beats[quoteIdx].start_frame, 12) : 0;
    const leftDim = quoteIdx >= 0 ? "opacity:0.32;" : "";

    return `
      <div class="proof-card editorial-card">
        <div class="cmp-grid">
          <div class="cmp-col" style="${leftDim}">
            <div class="cmp-tag tabular" style="color:var(--editorial-loss);">${esc(pay.left?.label || "PLATFORM")}</div>
            <div class="cmp-sub tabular">${esc(pay.left?.breakdown || "$19.50 + $0.00")}</div>
            <div class="cmp-total tabular" style="color:var(--editorial-ink);">${esc(pay.left?.total || "$19.50")}</div>
          </div>
          <div class="cmp-col cmp-win">
            <div class="cmp-tag tabular" style="color:var(--editorial-gain);">${esc(pay.right?.label || "DIRECT")}</div>
            <div class="cmp-sub tabular">${esc(pay.right?.breakdown || "$14.00 + $3.90")}</div>
            <div class="cmp-total tabular" style="color:var(--editorial-gain);">${esc(pay.right?.total || "$17.90")}</div>
            <div class="cmp-delta tabular">${esc(pay.right?.delta || "-$1.60")}</div>
          </div>
        </div>
        ${
          quoteIdx >= 0
            ? `<div class="pull-quote" style="opacity:${qP.toFixed(2)};transform:translateY(${((1 - qP) * 12).toFixed(1)}px);">
                 <div class="quote-text">${esc(pay.quote?.text || "IN DAYLIGHT > IN THE DARK")}</div>
                 <div class="quote-ref tabular">${esc(stage.wit_label)}</div>
               </div>`
            : `<div class="editorial-footnote tabular">COMPARE BASE SKU OFF-PLATFORM</div>`
        }
      </div>`;
  }

  function renderDossierStamp(stage) {
    const pay = stage.payload || {};
    const bullets = (pay.bullets || []).map((b) => `<li class="tabular">${esc(b)}</li>`).join("");
    return `
      <div class="proof-card ledger-card">
        <div class="ledger-head tabular">${esc(stage.eyebrow || "ARCHIVAL PROTOCOL")}</div>
        <div class="dossier-hl">${esc(pay.headline || pay.stamp?.text || stage.wit_label)}</div>
        ${bullets ? `<ul class="dossier-list">${bullets}</ul>` : ""}
        <div class="rubber-stamp tabular" style="transform:rotate(-3deg);margin-top:16px;">${esc(pay.stamp?.text || stage.wit_label || "VERIFIED")}</div>
      </div>`;
  }

  function renderTimelineNotch(stage) {
    const items = stage.payload?.events || [];
    const html = items
      .map((e) => `<div class="ledger-row"><span class="tabular">${esc(e.year || e.label)}</span><span class="tabular">${esc(e.value || "")}</span></div>`)
      .join("");
    return `<div class="proof-card editorial-card"><div class="ledger-rows">${html}</div></div>`;
  }

  window.renderArchetype = function renderArchetype(stage, frame, dir) {
    switch (stage.archetype) {
      case "serrated_receipt":
        return renderSerratedReceipt(stage, frame);
      case "hairline_chart":
        return renderHairlineChart(stage, frame);
      case "ledger_diff":
        return renderLedgerDiff(stage, frame, dir);
      case "scale_comparison":
        return renderScaleComparison(stage, frame);
      case "timeline_notch":
        return renderTimelineNotch(stage);
      default:
        return renderDossierStamp(stage);
    }
  };
})();
