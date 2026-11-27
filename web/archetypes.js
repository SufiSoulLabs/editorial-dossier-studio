/* Hybrid Illustrated Cinema Stage Directors (4 bespoke full-bleed art scenes + fallbacks, <= 320 lines).
 * Every stage returns { plate, cam, overlayHtml } so scene.html drives full-bleed 2.5D parallax,
 * macro punch-ins onto physical art subjects, depth-of-field blur, and whip-pan transitions
 * while keeping 100% of readable .hud-safe elements strictly inside x in [64, 888], y in [270, 1375].
 */
(function () {
  "use strict";
  const KW = () => window.KineticWidgets;

  function stageS1MugDesk(stage, frame) {
    const W = KW();
    const { activeIdx, rel } = W.beatState(stage, frame);
    const stampIdx = W.hasOp(stage, activeIdx, "stamp_reveal");
    const hiIdx = W.hasOp(stage, activeIdx, "highlight_row");
    const flipIdx = W.hasOp(stage, activeIdx, "strike_and_flip");
    const dimIdx = W.hasOp(stage, activeIdx, "dim_except_delta");

    const stampP = stampIdx >= 0 ? W.spring(frame - stage.beats[stampIdx].start_frame, 10) : 1;
    const hiP = hiIdx >= 0 ? W.clamp01((frame - stage.beats[hiIdx].start_frame) / 14) : 0;
    const flipRel = flipIdx >= 0 ? frame - stage.beats[flipIdx].start_frame : 0;
    const flipP = flipIdx >= 0 ? W.clamp01(flipRel / 18) : 0;
    const dimP = dimIdx >= 0 ? W.spring(frame - stage.beats[dimIdx].start_frame, 10) : 0;

    // Dynamic 2.5D Camera Grammar across B01 -> B04 (pattern interrupt every ~2.5s)
    let zoom = 1.07 - 0.04 * W.easeOutCubic(frame / 45);
    let panX = 0, panY = 0, blur = 0, tilt = 0;
    if (hiIdx >= 0 && flipIdx < 0) {
      const p = W.easeInOut(rel / 60);
      zoom = 1.03 + 0.05 * p; panX = -16 * p; panY = 10 * p;
    } else if (flipIdx >= 0 && dimIdx < 0) {
      // Macro punch-in directly onto the terracotta ceramic mug!
      const p = W.easeOutCubic(flipRel / 24);
      zoom = 1.08 + 0.22 * p; panX = -58 * p; panY = -12 * p; tilt = -0.8 * p;
    } else if (dimIdx >= 0) {
      zoom = 1.18 - 0.08 * dimP; panX = -24; panY = 0; blur = 3.5 * dimP;
    }

    const livePrice = flipIdx >= 0 ? W.animateNumber(14.0, 19.5, flipP, "usd_cents") : "$14.00";
    let html = "";
    if (flipIdx < 0) {
      // B01 & B02: Explosive Frame-0 silent-scroll stopper over sunlit upper desk
      html = `
        <div class="hud-safe hero-cluster" style="top:18px;transform:scale(${(0.94 + 0.06 * stampP).toFixed(3)});">
          <div class="mega-serif">“FREE”</div>
          <div class="hero-badge gain tabular">2-DAY SHIPPING · $0.00</div>
          ${hiIdx >= 0 ? `<div class="hi-ribbon tabular" style="opacity:${hiP.toFixed(2)};transform:translateY(${((1 - hiP) * 10).toFixed(1)}px);">CONVENIENCE TAX: COMPLIMENTARY</div>` : ""}
        </div>`;
    } else if (dimIdx < 0) {
      // B03: Giant price tag with curved crimson SVG arrow pointing right at the ceramic mug!
      html = `
        <div class="hud-safe price-callout" style="top:28px;left:24px;transform:scale(${(0.9 + 0.1 * W.spring(flipRel, 10)).toFixed(3)});">
          <div class="pc-k tabular">SAME CERAMIC MUG</div>
          <div class="pc-row">
            <span class="pc-old tabular">$14.00</span>
            <span class="pc-arr">→</span>
            <span class="pc-new tabular">${livePrice}</span>
          </div>
        </div>
        ${W.renderCurvedArrow(360, 185, 515, 215, 575, 365, flipP, "#C62828")}`;
    } else {
      // B04: Punchy hidden-delta reveal right before whip-pan transition
      html = `
        <div class="hud-safe delta-slam" style="top:190px;transform:scale(${(0.88 + 0.12 * dimP).toFixed(3)});opacity:${dimP.toFixed(2)};">
          <div class="ds-k tabular">YOU DIDN'T SKIP SHIPPING</div>
          <div class="ds-v tabular">+$5.50</div>
          <div class="ds-sub tabular">EMBEDDED IN THE MUG</div>
        </div>`;
    }
    return { plate: "S1.webp", cam: { zoom, panX, panY, blur, tilt }, overlayHtml: html };
  }

  function stageS2CardboardTower(stage, frame) {
    const W = KW();
    const { activeIdx, rel } = W.beatState(stage, frame);
    const draw0 = W.hasOp(stage, activeIdx, "draw_series");
    const draw1 = activeIdx >= 1 ? 1 : -1;
    const retIdx = W.hasOp(stage, activeIdx, "reticle_lock");
    const noteIdx = W.hasOp(stage, activeIdx, "type_footnote");
    const colIdx = W.hasOp(stage, activeIdx, "collapse_to_rules");

    const p0 = draw0 >= 0 ? W.clamp01((frame - stage.beats[draw0].start_frame) / 28) : 0;
    const p1 = draw1 >= 0 ? W.clamp01((frame - stage.beats[draw1].start_frame) / 28) : 0;
    const retP = retIdx >= 0 ? W.spring(frame - stage.beats[retIdx].start_frame, 10) : 0;
    const noteP = noteIdx >= 0 ? W.clamp01((frame - stage.beats[noteIdx].start_frame) / 18) : 0;

    // Camera choreography across the sunlit cardboard tower
    let zoom = 1.04 + 0.06 * W.easeInOut(p0);
    let panX = 0, panY = 26 - 24 * p0, blur = 0, tilt = 0;
    if (retIdx >= 0 && noteIdx < 0) {
      zoom = 1.14; panY = 8;
    } else if (noteIdx >= 0) {
      // Punch down onto the brown cardboard boxes for the deadpan joke!
      zoom = 1.24; panX = -20 * noteP; panY = -55 * noteP; tilt = 0.7 * noteP;
    }
    if (colIdx >= 0) {
      const cp = W.clamp01((frame - stage.beats[colIdx].start_frame) / 18);
      zoom = 1.24 + 0.16 * cp; blur = 4 * cp;
    }

    const len = 620;
    const pct0 = W.animateNumber(0, 40, p0, "pct0");
    const pct1 = W.animateNumber(0, 19.4, p1, "pct1");

    const html =
      noteIdx >= 0
        ? `
          <div class="hud-safe wit-callout" style="top:42px;left:36px;opacity:${noteP.toFixed(2)};transform:translateY(${((1 - noteP) * 14).toFixed(1)}px);">
            <div class="wc-hl">Not exotic cardboard.</div>
            <div class="wc-sub tabular">FIG 2. GRAVITY, FOR CART MINIMUMS.</div>
          </div>
          ${W.renderCurvedArrow(320, 195, 480, 235, 515, 365, noteP, "#C62828")}`
        : `
          <div class="hud-safe sky-chart">
            <div class="sc-stats">
              <div class="sc-stat">
                <div class="sc-k tabular">FREE-SHIP MINIMUM</div>
                <div class="sc-v tabular" style="color:var(--day-brass);">${pct0}</div>
              </div>
              ${draw1 >= 0 ? `<div class="sc-stat focus" style="transform:scale(${(1 + 0.08 * retP).toFixed(3)});"><div class="sc-k tabular">STAPLE PRICES</div><div class="sc-v tabular" style="color:var(--day-loss);">${pct1}</div></div>` : ""}
            </div>
            <svg class="sky-svg" viewBox="0 0 740 210">
              <line x1="20" y1="185" x2="720" y2="185" stroke="rgba(22,31,48,0.28)" stroke-width="2" stroke-dasharray="6 6"/>
              <path d="M 40 175 L 260 142 L 480 112 L 690 78" fill="none" stroke="#8C5E08" stroke-width="5.5" stroke-linecap="round"
                    stroke-dasharray="${len}" stroke-dashoffset="${((1 - p0) * len).toFixed(1)}"/>
              ${draw1 >= 0 ? `<path d="M 40 155 L 260 114 L 480 68 L 690 22" fill="none" stroke="#C62828" stroke-width="6" stroke-linecap="round" stroke-dasharray="${len}" stroke-dashoffset="${((1 - p1) * len).toFixed(1)}"/>` : ""}
              ${p0 > 0.85 ? `<circle cx="690" cy="78" r="8" fill="#8C5E08"/><text x="680" y="108" fill="#161F30" font-family="IBM Plex Mono" font-size="20" font-weight="700" text-anchor="end">$25 → $35</text>` : ""}
              ${p1 > 0.85 ? `<circle cx="690" cy="22" r="9" fill="#C62828"/>` : ""}
            </svg>
          </div>`;
    return { plate: "S2.webp", cam: { zoom, panX, panY, blur, tilt }, overlayHtml: html };
  }

  function stageS3SlateAudit(stage, frame, dir) {
    const W = KW();
    const { activeIdx } = W.beatState(stage, frame);
    const pay = stage.payload || {};
    const rows = pay.rows || [];
    const seqIdx = W.hasOp(stage, activeIdx, "reveal_rows_sequential");
    const heroIdx = W.hasOp(stage, activeIdx, "hero_lock_and_stamp");
    const glowIdx = W.hasOp(stage, activeIdx, "glow_pin");

    const tw = dir.twist_silence_window_ms;
    const ms = (frame / 30.0) * 1000.0;
    const inVacuum = tw && ms >= tw.start_ms && ms <= tw.end_ms;

    const seqRel = seqIdx >= 0 ? Math.max(0, frame - stage.beats[seqIdx].start_frame) : 0;
    const seqDur = seqIdx >= 0 ? Math.max(24, stage.beats[seqIdx].end_frame - stage.beats[seqIdx].start_frame) : 80;
    const heroRel = heroIdx >= 0 ? Math.max(0, frame - stage.beats[heroIdx].start_frame) : 0;
    const heroP = heroIdx >= 0 ? W.spring(heroRel, 10) : 0;

    // Dramatic camera push + damped 6px stamp recoil on $1,420 twist!
    const recoilY = heroIdx >= 0 && heroRel < 12 ? Math.sin(heroRel * 1.5) * (1 - heroRel / 12) * 7 : 0;
    const zoom = heroIdx >= 0 ? 1.15 + 0.04 * W.easeOutCubic(heroRel / 35) : 1.02 + 0.10 * W.clamp01(seqRel / seqDur);
    const blur = heroIdx >= 0 ? 4.5 * heroP : inVacuum ? 2.5 : 0;

    const rots = [-1.4, 1.1, -0.7];
    const slips = rows
      .map((r, i) => {
        const thresh = Math.floor((i / Math.max(1, rows.length)) * seqDur * 0.65);
        const vis = seqIdx >= 0 && seqRel >= thresh;
        const p = vis ? W.spring(seqRel - thresh, 9) : 0;
        const col = r.accent === "loss" ? "var(--day-loss)" : "var(--day-ink)";
        return `
          <div class="paper-slip" style="opacity:${p.toFixed(2)};transform:translateY(${((1 - p) * -22).toFixed(1)}px) rotate(${rots[i]}deg);">
            <span class="ps-lbl tabular">${W.esc(r.label)}</span>
            <span class="ps-val tabular" style="color:${col};">${W.esc(r.value)}</span>
          </div>`;
      })
      .join("");

    const shownTotal = heroIdx >= 0 ? W.animateNumber(887, 1420, heroRel / 12, "usd_int") : "$1,420";
    let html = "";
    if (heroIdx >= 0) {
      html = `
        <div class="hud-safe twist-cinema" style="top:135px;transform:translateY(${recoilY.toFixed(1)}px) scale(${(0.9 + 0.1 * heroP).toFixed(3)});opacity:${heroP.toFixed(2)};">
          <div class="tc-eyebrow tabular">TRUE ANNUAL COST OF “FREE”</div>
          <div class="tc-mega tabular">${shownTotal}<span class="tc-yr">/yr</span></div>
          <div class="tc-stamp tabular" style="transform:rotate(-4deg) scale(${(1.22 - 0.22 * heroP).toFixed(3)});">PAID IN FULL (BY YOU)</div>
          ${glowIdx >= 0 ? `<div class="tc-coda tabular">● RECURRING EVERY SINGLE YEAR</div>` : ""}
        </div>`;
    } else if (inVacuum) {
      html = `<div class="hud-safe vacuum-line" style="top:350px;"></div>`;
    } else {
      html = `<div class="hud-safe slips-stack" style="top:22px;">${slips}</div>`;
    }
    return { plate: "S3.webp", cam: { zoom, panX: 0, panY: recoilY, blur, tilt: 0 }, overlayHtml: html };
  }

  function stageS4BalanceScale(stage, frame) {
    const W = KW();
    const { activeIdx, rel } = W.beatState(stage, frame);
    const quoteIdx = W.hasOp(stage, activeIdx, "dim_and_quote");
    const qRel = quoteIdx >= 0 ? frame - stage.beats[quoteIdx].start_frame : 0;
    const qP = quoteIdx >= 0 ? W.spring(qRel, 12) : 0;
    const enterP = W.spring(rel, 12);

    const zoom = quoteIdx >= 0 ? 1.12 - 0.04 * W.easeOutCubic(qRel / 45) : 1.02 + 0.08 * W.easeOutCubic(rel / 55);
    const blur = quoteIdx >= 0 ? 5.5 * qP : 0;

    const html =
      quoteIdx >= 0
        ? `
          <div class="hud-safe thesis-cinema" style="top:180px;opacity:${qP.toFixed(2)};transform:translateY(${((1 - qP) * 18).toFixed(1)}px);">
            <div class="th-line"><span class="th-ul">IN DAYLIGHT</span></div>
            <div class="th-line muted">&gt; IN THE DARK</div>
            <div class="th-ref tabular">CHECK DIRECT BEFORE CHECKOUT</div>
          </div>`
        : `
          <div class="hud-safe scale-pills" style="top:40px;opacity:${enterP.toFixed(2)};transform:translateY(${((1 - enterP) * 16).toFixed(1)}px);">
            <div class="sp-card loss">
              <div class="sp-k tabular">PLATFORM “FREE”</div>
              <div class="sp-v tabular">$19.50</div>
              <div class="sp-sub tabular">$19.50 + $0.00</div>
            </div>
            <div class="sp-card gain">
              <div class="sp-k tabular">DIRECT CHECKOUT</div>
              <div class="sp-v tabular">$17.90</div>
              <div class="sp-badge tabular">SAVE $1.60</div>
            </div>
          </div>`;
    return { plate: "S4.webp", cam: { zoom, panX: 0, panY: 0, blur, tilt: 0 }, overlayHtml: html };
  }

  window.renderCinemaStage = function renderCinemaStage(stage, frame, dir) {
    if (stage.archetype === "serrated_receipt") return stageS1MugDesk(stage, frame);
    if (stage.archetype === "hairline_chart") return stageS2CardboardTower(stage, frame);
    if (stage.archetype === "ledger_diff") return stageS3SlateAudit(stage, frame, dir);
    if (stage.archetype === "scale_comparison") return stageS4BalanceScale(stage, frame);
    return stageS1MugDesk(stage, frame);
  };
})();
