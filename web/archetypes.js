/* High-Energy Bloomberg Data-Kinetic Proof Archetypes (6 archetypes, <= 330 lines).
 * Strictly declarative 2D HTML/SVG + window.KineticWidgets.
 * 3-layer stack inside Lane 2: Top Telemetry Strip + Multi-Card Data Proof + Live Sparkline/Bar.
 */
(function () {
  "use strict";
  const getKW = () => window.KineticWidgets;
  const clamp01 = (x) => getKW().clamp01(x);
  const spring = (t, d) => getKW().spring(t, d);
  const esc = (s) => getKW().esc(s);
  const beatState = (st, f) => getKW().beatState(st, f);
  const hasOp = (st, i, op) => getKW().hasOp(st, i, op);

  function renderSerratedReceipt(stage, frame) {
    const W = getKW();
    const { activeIdx } = beatState(stage, frame);
    const pay = stage.payload || {};
    const items = pay.items || [];
    const stampIdx = hasOp(stage, activeIdx, "stamp_reveal");
    const hiIdx = hasOp(stage, activeIdx, "highlight_row");
    const flipIdx = hasOp(stage, activeIdx, "strike_and_flip");
    const dimIdx = hasOp(stage, activeIdx, "dim_except_delta");

    const stampP = stampIdx >= 0 ? spring(frame - stage.beats[stampIdx].start_frame, 10) : 0.85;
    const hiP = hiIdx >= 0 ? clamp01((frame - stage.beats[hiIdx].start_frame) / 14) : 0;
    const flipP = flipIdx >= 0 ? clamp01((frame - stage.beats[flipIdx].start_frame) / 18) : 0;
    const dimP = dimIdx >= 0 ? clamp01((frame - stage.beats[dimIdx].start_frame) / 14) : 0;

    const livePrice = flipIdx >= 0 ? W.animateNumber(14.0, 19.5, flipP, "usd_cents") : "$14.00";
    const liveHidden = flipIdx >= 0 ? `+${W.animateNumber(0.0, 5.5, flipP, "usd_cents")}` : "$0.00";

    const tele = W.renderTelemetryStrip(
      [
        { label: "STATED SHIPPING", value: "$0.00", tone: "gain", active: stampIdx >= 0 && flipIdx < 0 },
        { label: "LIVE SKU PRICE", value: livePrice, tone: flipIdx >= 0 ? "loss" : "", active: flipIdx >= 0 && dimIdx < 0 },
        { label: "EMBEDDED MARKUP", value: liveHidden, tone: flipIdx >= 0 ? "loss" : "", active: dimIdx >= 0 },
      ],
      false
    );

    const teeth = Array.from({ length: 30 }, (_, i) => `${i * 26},${i % 2 === 0 ? 0 : 9}`).join(" ");
    const rowsHtml = items
      .filter((it) => it.id !== "delta_550")
      .map((it) => {
        const isShip = it.id === "ship_fee";
        const isOld = it.id === "mug_2019";
        const isNew = it.id === "mug_2026";
        if (isNew && flipIdx < 0) return "";
        const strike = isOld && flipIdx >= 0;
        const dim = dimIdx >= 0 ? "opacity:0.32;" : "";
        const hiStyle =
          isShip && hiIdx >= 0
            ? `background:linear-gradient(90deg, rgba(242,197,107,${(0.45 * hiP).toFixed(3)}) ${(hiP * 100).toFixed(1)}%, transparent 0%);`
            : "";
        const valColor = isShip ? "var(--day-gain)" : it.accent === "loss" ? "var(--day-loss)" : "var(--day-ink)";
        const tx = isNew ? `transform:translateY(${((1 - spring(frame - stage.beats[flipIdx].start_frame, 10)) * 12).toFixed(1)}px);` : "";
        return `
          <div class="rcpt-row" style="${dim}${hiStyle}${tx}">
            <span class="rcpt-lbl">${esc(it.label)}</span>
            <span class="rcpt-val tabular" style="color:${valColor};${strike ? "text-decoration:line-through;text-decoration-color:var(--day-loss);text-decoration-thickness:3px;opacity:0.55;" : ""}">${esc(isNew ? livePrice : it.value)}</span>
          </div>`;
      })
      .join("");

    const bottomWidget =
      dimIdx >= 0
        ? W.renderStackedCostBar(
            [
              { label: "BASE ITEM", value: "$14.00 (72%)", pct: 72, color: "#1E2A42" },
              { label: "HIDDEN SHIPPING", value: "+$5.50 (28%)", pct: 28, color: "#C62828" },
            ],
            dimP,
            "TRUE CHECKOUT COMPOSITION // 2026"
          )
        : W.renderSparkline(
            [14.0, 14.4, 15.1, 16.2, 17.4, 18.6, 19.5],
            flipIdx >= 0 ? Math.max(0.25, flipP) : 0.25 + 0.12 * hiP,
            flipIdx >= 0 ? "#C62828" : "#0B7A6E",
            "SKU PRICE HISTORY (2019 -> 2026)",
            flipIdx >= 0 ? "+39.3% BASE DRIFT" : "2019 BASELINE $14.00"
          );

    return `
      <div class="stage-stack">
        ${tele}
        <div class="proof-card day-card">
          <svg class="serrated-edge" viewBox="0 0 754 11" preserveAspectRatio="none"><polyline points="${teeth}" fill="none" stroke="var(--day-rule)" stroke-width="2"/></svg>
          <div class="rcpt-head">
            <div class="tabular rcpt-merchant">${esc(pay.merchant || "ARCHIVAL RECEIPT")}</div>
            <div class="tabular rcpt-code">SKU // #0409-US</div>
          </div>
          <div class="rcpt-divider"></div>
          <div class="rcpt-body">${rowsHtml}</div>
          <div class="rcpt-divider"></div>
          <div class="rcpt-hero-row">
            <div>
              <div class="rcpt-hero-lbl tabular">${dimIdx >= 0 ? "HIDDEN SHIPPING DELTA" : "STATED SHIPPING FEE"}</div>
              <div class="rcpt-wit tabular" style="opacity:${hiIdx >= 0 ? "1" : "0.45"};">${esc(stage.wit_label)}</div>
            </div>
            <div class="rcpt-hero-box tabular" style="border-color:${dimIdx >= 0 ? "var(--day-loss)" : "var(--day-gain)"};color:${dimIdx >= 0 ? "var(--day-loss)" : "var(--day-gain)"};transform:scale(${(0.92 + 0.08 * stampP).toFixed(3)});">
              ${esc(dimIdx >= 0 ? "+$5.50" : pay.hero_number || "$0.00")}
            </div>
          </div>
        </div>
        ${bottomWidget}
      </div>`;
  }

  function renderHairlineChart(stage, frame) {
    const W = getKW();
    const { activeIdx } = beatState(stage, frame);
    const pay = stage.payload || {};
    const draw0 = hasOp(stage, activeIdx, "draw_series");
    const draw1 = activeIdx >= 1 ? 1 : -1;
    const retIdx = hasOp(stage, activeIdx, "reticle_lock");
    const noteIdx = hasOp(stage, activeIdx, "type_footnote");
    const colIdx = hasOp(stage, activeIdx, "collapse_to_rules");

    const p0 = draw0 >= 0 ? clamp01((frame - stage.beats[draw0].start_frame) / 28) : 0;
    const p1 = draw1 >= 0 ? clamp01((frame - stage.beats[draw1].start_frame) / 28) : 0;
    const colP = colIdx >= 0 ? clamp01((frame - stage.beats[colIdx].start_frame) / 16) : 0;

    const kpi0 = W.animateNumber(0, 40, p0, "pct0");
    const kpi1 = W.animateNumber(0, 19.4, p1, "pct1");
    const tele = W.renderTelemetryStrip(
      [
        { label: "CART MINIMUM", value: p0 > 0.05 ? `$${Math.round(25 + 10 * W.easeOutCubic(p0))} (${kpi0})` : "$25", tone: "brass", active: activeIdx === 0 },
        { label: "STAPLE DRIFT", value: draw1 >= 0 ? kpi1 : "PENDING", tone: "loss", active: activeIdx >= 1 && activeIdx <= 2 },
        { label: "WINDOW", value: "2019–2026", tone: "", active: activeIdx >= 3 },
      ],
      false
    );

    const path0 = "M 65 270 L 245 224 L 425 182 L 615 130";
    const path1 = "M 65 242 L 245 190 L 425 130 L 615 64";
    const len = 640;
    const pinPts = [
      [65, 270, "$25"],
      [245, 224, "$29"],
      [425, 182, "$32"],
      [615, 130, "$35"],
    ];
    const pinsSvg = pinPts
      .map(([x, y, lbl], i) => {
        const show = p0 >= i / 3.4;
        if (!show) return "";
        return `<line x1="${x}" y1="${y}" x2="${x}" y2="295" stroke="#D3CBB8" stroke-width="1.5" stroke-dasharray="4 4"/>
                <circle cx="${x}" cy="${y}" r="6.5" fill="#8C5E08" stroke="#FFFFFF" stroke-width="2"/>
                <text x="${x}" y="${y + 24}" fill="#161F30" font-family="IBM Plex Mono" font-size="16" font-weight="700" text-anchor="middle">${lbl}</text>`;
      })
      .join("");
    const xTicks = (pay.x_axis || ["2019", "2021", "2023", "2026"])
      .map((yr, i) => `<text x="${65 + i * 183}" y="328" fill="#434E63" font-family="IBM Plex Mono" font-size="18" font-weight="600" text-anchor="middle">${esc(yr)}</text>`)
      .join("");

    // Typewriter reveal on deadpan wit footnote
    const fullNote = pay.footnote?.text || stage.wit_label;
    const noteText =
      noteIdx >= 0
        ? fullNote.slice(0, Math.max(4, Math.floor(clamp01((frame - stage.beats[noteIdx].start_frame) / 22) * fullNote.length)))
        : "INDEXED TO 2019 RETAIL BASKET";

    return `
      <div class="stage-stack">
        ${tele}
        <div class="proof-card day-card">
          <div class="chart-top">
            <div class="chart-title">Free-Shipping Minimum vs. Base SKU Drift</div>
            ${retIdx >= 0 ? `<div class="ink-pill tabular" style="font-size:26px;font-weight:700;">+19.4% FASTER</div>` : `<div class="tabular" style="font-size:15px;color:var(--day-ink-muted);">US RETAIL INDEX</div>`}
          </div>
          <svg class="chart-svg" viewBox="0 0 700 344" style="opacity:${(1 - 0.45 * colP).toFixed(2)};">
            <line x1="50" y1="295" x2="650" y2="295" stroke="#161F30" stroke-width="2.5"/>
            <line x1="50" y1="40" x2="50" y2="295" stroke="#161F30" stroke-width="2.5"/>
            <line x1="50" y1="168" x2="650" y2="168" stroke="#D3CBB8" stroke-width="1.5" stroke-dasharray="6 6"/>
            ${p1 > 0.1 ? `<polygon points="65,242 245,190 425,130 615,64 615,130 425,182 245,224 65,270" fill="rgba(198,40,40,${(0.15 * p1).toFixed(3)})"/>` : ""}
            <path d="${path0}" fill="none" stroke="#8C5E08" stroke-width="4.5" stroke-linecap="round" stroke-dasharray="${len}" stroke-dashoffset="${((1 - p0) * len).toFixed(1)}"/>
            <path d="${path1}" fill="none" stroke="#C62828" stroke-width="4.5" stroke-linecap="round" stroke-dasharray="${len}" stroke-dashoffset="${((1 - p1) * len).toFixed(1)}"/>
            ${pinsSvg}
            ${p1 > 0.85 ? `<circle cx="615" cy="64" r="8" fill="#C62828" stroke="#FFFFFF" stroke-width="2.5"/><text x="612" y="48" fill="#C62828" font-family="IBM Plex Mono" font-size="19" font-weight="700" text-anchor="end">STAPLE INDEX +19.4%</text>` : ""}
            ${xTicks}
          </svg>
        </div>
        <div class="wit-banner tabular">${esc(noteText)}${noteIdx >= 0 ? " ▌" : ""}</div>
      </div>`;
  }

  function renderLedgerDiff(stage, frame, dir) {
    const W = getKW();
    const { activeIdx } = beatState(stage, frame);
    const pay = stage.payload || {};
    const rows = pay.rows || [];
    const seqIdx = hasOp(stage, activeIdx, "reveal_rows_sequential");
    const heroIdx = hasOp(stage, activeIdx, "hero_lock_and_stamp");
    const glowIdx = hasOp(stage, activeIdx, "glow_pin");

    const tw = dir.twist_silence_window_ms;
    const ms = (frame / 30.0) * 1000.0;
    const inVacuum = tw && ms >= tw.start_ms && ms <= tw.end_ms;

    const seqRel = seqIdx >= 0 ? Math.max(0, frame - stage.beats[seqIdx].start_frame) : 0;
    const seqDur = seqIdx >= 0 ? Math.max(24, stage.beats[seqIdx].end_frame - stage.beats[seqIdx].start_frame) : 80;
    const heroRel = heroIdx >= 0 ? Math.max(0, frame - stage.beats[heroIdx].start_frame) : 0;
    const heroP = heroIdx >= 0 ? spring(heroRel, 10) : 0;
    // Damped 3px vertical stamp impact recoil on twist slam
    const recoilY = heroIdx >= 0 && heroRel < 10 ? Math.sin(heroRel * 1.4) * (1 - heroRel / 10) * 4 : 0;

    let running = 0;
    const vals = [139, 748, 533];
    const cardsHtml = rows
      .map((r, i) => {
        const thresh = Math.floor((i / Math.max(1, rows.length)) * seqDur * 0.68);
        const vis = seqIdx >= 0 && seqRel >= thresh;
        const p = vis ? spring(seqRel - thresh, 9) : 0;
        if (vis) running += vals[i] || 0;
        const col = r.accent === "loss" ? "var(--day-loss)" : "var(--day-ink)";
        return `
          <div class="float-paper-row" style="opacity:${p.toFixed(2)};transform:translateX(${((1 - p) * -22).toFixed(1)}px);">
            <span class="fp-idx tabular">0${i + 1}</span>
            <span class="fp-lbl tabular">${esc(r.label)}</span>
            <span class="fp-val tabular" style="color:${col};">${esc(r.value)}</span>
          </div>`;
      })
      .join("");

    const shownTotal = heroIdx >= 0 ? W.animateNumber(running || 887, 1420, heroRel / 14, "usd_int") : `$${running.toLocaleString("en-US")}`;
    const tele = W.renderTelemetryStrip(
      [
        { label: "RUNNING AUDIT", value: shownTotal, tone: "brass", active: true },
        { label: "MONTHLY EQUIV", value: heroIdx >= 0 ? "$118 / MO" : "AUDITING", tone: "loss", active: glowIdx >= 0 },
        { label: "STATED FEE", value: "$0.00", tone: "gain", active: false },
      ],
      true
    );

    const barP = seqIdx >= 0 ? clamp01(seqRel / Math.max(1, seqDur * 0.85)) : 0;
    const costBar = W.renderStackedCostBar(
      [
        { label: "FEE", value: "10%", pct: 10, color: "#4A6491" },
        { label: "SKU MARKUP", value: "53%", pct: 53, color: "#FF6B57" },
        { label: "CART FILLER", value: "37%", pct: 37, color: "#F2C56B" },
      ],
      heroIdx >= 0 ? 1 : barP,
      "ANNUAL COST BREAKDOWN // 100% HOUSEHOLD BURDEN"
    );

    return `
      <div class="stage-stack" style="transform:translateY(${recoilY.toFixed(1)}px);">
        ${tele}
        <div class="slate-cards-wrap">${cardsHtml}</div>
        <div class="slate-rule-wrap"><div class="slate-rule" style="width:${inVacuum || heroIdx >= 0 ? "100%" : (barP * 100).toFixed(1)}%;"></div></div>
        ${
          heroIdx >= 0
            ? `<div class="twist-hero-card" style="transform:scale(${(0.94 + 0.06 * heroP).toFixed(3)});opacity:${heroP.toFixed(2)};">
                 <div>
                   <div class="twist-lbl tabular">${esc(pay.total?.label || "TRUE ANNUAL COST")}</div>
                   <div class="twist-num tabular">${esc(shownTotal)} <span class="twist-yr">/ YR</span></div>
                 </div>
                 <div class="twist-stamp tabular" style="transform:rotate(-5deg) scale(${(1.16 - 0.16 * heroP).toFixed(3)});">${esc(pay.stamp_text || "PAID IN FULL")}</div>
               </div>`
            : `<div class="vacuum-banner tabular">${inVacuum ? "FINALIZING ANNUAL HOUSEHOLD COST ▌" : "SUMMING HIDDEN LINE ITEMS..."}</div>`
        }
        ${costBar}
      </div>`;
  }

  function renderScaleComparison(stage, frame) {
    const W = window.KineticWidgets;
    const { activeIdx, rel } = beatState(stage, frame);
    const pay = stage.payload || {};
    const quoteIdx = hasOp(stage, activeIdx, "dim_and_quote");
    const qP = quoteIdx >= 0 ? spring(frame - stage.beats[quoteIdx].start_frame, 12) : 0;
    const barP = clamp01(rel / 20);
    const leftDim = quoteIdx >= 0 ? "opacity:0.35;" : "";

    const tele = W.renderTelemetryStrip(
      [
        { label: "PLATFORM TOTAL", value: pay.left?.total || "$19.50", tone: "loss", active: false },
        { label: "DIRECT TOTAL", value: pay.right?.total || "$17.90", tone: "gain", active: true },
        { label: "SAVED / ORDER", value: pay.right?.delta || "-$1.60", tone: "gain", active: true },
      ],
      false
    );

    return `
      <div class="stage-stack">
        ${tele}
        <div class="proof-card day-card">
          <div class="cmp-grid">
            <div class="cmp-col" style="${leftDim}">
              <div class="cmp-tag tabular" style="color:var(--day-loss);">${esc(pay.left?.label || "PLATFORM")}</div>
              <div class="cmp-sub tabular">${esc(pay.left?.breakdown || "$19.50 + $0.00")}</div>
              <div class="cmp-total tabular">${esc(pay.left?.total || "$19.50")}</div>
              <div class="cmp-bar-bg"><div class="cmp-bar-fill" style="width:${(100 * (quoteIdx >= 0 ? 1 : barP)).toFixed(1)}%;background:var(--day-loss);"></div></div>
            </div>
            <div class="cmp-col cmp-win">
              <div class="cmp-tag tabular" style="color:var(--day-gain);">${esc(pay.right?.label || "DIRECT")}</div>
              <div class="cmp-sub tabular">${esc(pay.right?.breakdown || "$14.00 + $3.90")}</div>
              <div class="cmp-total tabular" style="color:var(--day-gain);">${esc(pay.right?.total || "$17.90")}</div>
              <div class="cmp-bar-bg"><div class="cmp-bar-fill" style="width:${(91.8 * (quoteIdx >= 0 ? 1 : barP)).toFixed(1)}%;background:var(--day-gain);"></div></div>
              <div class="cmp-delta tabular">${esc(pay.right?.delta || "-$1.60")} LOWER</div>
            </div>
          </div>
          ${
            quoteIdx >= 0
              ? `<div class="pull-quote" style="opacity:${qP.toFixed(2)};transform:translateY(${((1 - qP) * 14).toFixed(1)}px);">
                   <div class="quote-text"><span class="daylight-ul">IN DAYLIGHT</span> &gt; IN THE DARK</div>
                   <div class="quote-ref tabular">${esc(stage.wit_label)}</div>
                 </div>`
              : `<div class="editorial-footnote tabular">PROTOCOL // COMPARE BASE SKU OFF-PLATFORM</div>`
          }
        </div>
      </div>`;
  }

  function renderDossierStamp(stage) {
    const pay = stage.payload || {};
    const bullets = (pay.bullets || []).map((b) => `<li class="tabular">${esc(b)}</li>`).join("");
    return `<div class="proof-card day-card"><div class="rcpt-merchant tabular" style="margin-bottom:14px;">${esc(stage.eyebrow || "ARCHIVAL PROTOCOL")}</div><div class="dossier-hl">${esc(pay.headline || pay.stamp?.text || stage.wit_label)}</div>${bullets ? `<ul class="dossier-list">${bullets}</ul>` : ""}<div class="twist-stamp tabular" style="margin-top:18px;transform:rotate(-3deg);">${esc(pay.stamp?.text || stage.wit_label || "VERIFIED")}</div></div>`;
  }

  function renderTimelineNotch(stage) {
    const html = (stage.payload?.events || []).map((e) => `<div class="rcpt-row"><span class="tabular">${esc(e.year || e.label)}</span><span class="tabular">${esc(e.value || "")}</span></div>`).join("");
    return `<div class="proof-card day-card">${html}</div>`;
  }

  window.renderArchetype = function renderArchetype(stage, frame, dir) {
    if (stage.archetype === "serrated_receipt") return renderSerratedReceipt(stage, frame);
    if (stage.archetype === "hairline_chart") return renderHairlineChart(stage, frame);
    if (stage.archetype === "ledger_diff") return renderLedgerDiff(stage, frame, dir);
    if (stage.archetype === "scale_comparison") return renderScaleComparison(stage, frame);
    if (stage.archetype === "timeline_notch") return renderTimelineNotch(stage);
    return renderDossierStamp(stage);
  };
})();
