/* v4 AE Stage Choreographers C & D + Cover & Router (<= 200 lines). */
(function () {
  "use strict";
  const AE = () => window.AECore;
  const P = () => window.AEProps;
  const KW = () => window.KineticWidgets;

  function stageS3(ctx, stage, frame, dir) {
    const A = AE(), Pr = P(), W = KW();
    const { activeIdx } = W.beatState(stage, frame);
    const rows = stage.payload?.rows || [];
    const seqIdx = W.hasOp(stage, activeIdx, "reveal_rows_sequential");
    const heroIdx = W.hasOp(stage, activeIdx, "hero_lock_and_stamp");
    const glowIdx = W.hasOp(stage, activeIdx, "glow_pin");

    const tw = dir.twist_silence_window_ms;
    const ms = (frame / 30.0) * 1000.0;
    const inVacuum = tw && ms >= tw.start_ms && ms <= tw.end_ms;
    const seqRel = seqIdx >= 0 ? Math.max(0, frame - stage.beats[seqIdx].start_frame) : 0;
    const seqDur = seqIdx >= 0 ? Math.max(24, stage.beats[seqIdx].end_frame - stage.beats[seqIdx].start_frame) : 80;
    const heroRel = heroIdx >= 0 ? Math.max(0, frame - stage.beats[heroIdx].start_frame) : 0;

    const cam = A.computeCamera(frame, {
      zoom: heroIdx >= 0 ? 1.0 + 0.04 * A.easeOutExpo(heroRel / 25) : 1.0 + 0.05 * A.clamp01(seqRel / seqDur),
      shakeRel: heroIdx >= 0 ? heroRel : 99,
      shakeAmp: heroIdx >= 0 ? 12 : 0,
      rgbSplit: heroIdx >= 0 ? 9 : 0,
    });

    A.drawSlateStudio(ctx, frame, cam, inVacuum ? 1 : 0);
    ctx.save();
    A.applyCam(ctx, cam, 1.0);

    if (heroIdx >= 0) {
      Pr.drawShockwaveAndSplatter(ctx, 476, 720, heroRel);
      // B12 Viral Climax: Live 5-Year Compounding Drain Chart ($1,420 -> $7,100) filling lower half
      if (glowIdx >= 0) {
        const gRel = Math.max(0, frame - stage.beats[glowIdx].start_frame);
        const yrs = [
          { y: "2026", v: "$1.4K", h: 36 },
          { y: "2027", v: "$2.8K", h: 66 },
          { y: "2028", v: "$4.3K", h: 98 },
          { y: "2029", v: "$5.7K", h: 130 },
          { y: "2030", v: "$7,100", h: 164 },
        ];
        const baseY = 1140;
        ctx.save();
        ctx.fillStyle = "rgba(242,197,107,0.92)";
        ctx.font = '700 20px "IBM Plex Mono", monospace';
        ctx.textAlign = "center";
        ctx.fillText("5-YEAR COMPOUNDING DRAIN  //  $7,100 LOST", 476, 945);
        yrs.forEach((b, i) => {
          const bp = A.dampedSpring(Math.max(0, gRel - i * 4), 11, 0.62);
          if (gRel < i * 4) return;
          const bx = 176 + i * 150;
          const bh = b.h * bp;
          ctx.fillStyle = i === 4 ? "#FF6B57" : "rgba(242,197,107,0.82)";
          Pr.roundRect(ctx, bx - 44, baseY - bh, 88, Math.max(4, bh), 6);
          ctx.fill();
          ctx.fillStyle = i === 4 ? "#FFFFFF" : "#F2C56B";
          ctx.font = '700 22px "IBM Plex Mono", monospace';
          ctx.fillText(b.v, bx, baseY - bh - 10);
          ctx.fillStyle = "#B8C4D8";
          ctx.font = '600 18px "IBM Plex Mono", monospace';
          ctx.fillText(b.y, bx, baseY + 28);
        });
        ctx.restore();
      } else {
        // B11 29.2s: 3-column itemized audit ledger anchored beneath $1,420/yr slam (eliminates empty dark void)
        const items = [
          { k: "MEMBERSHIP", v: "$139", c: "#F2C56B" },
          { k: "ITEM MARKUP", v: "$748", c: "#FF6B57" },
          { k: "CART FILLER", v: "$533", c: "#FF6B57" },
        ];
        const lP = A.easeOutExpo(A.clamp01((heroRel - 6) / 14));
        if (lP > 0.02) {
          ctx.save(); ctx.globalAlpha = lP;
          ctx.strokeStyle = "rgba(242,197,107,0.34)"; ctx.lineWidth = 1.4;
          ctx.beginPath(); ctx.moveTo(136, 946); ctx.lineTo(816, 946); ctx.stroke();
          items.forEach((it, idx) => {
            const ix = 226 + idx * 250;
            ctx.strokeStyle = "rgba(242,197,107,0.36)";
            ctx.beginPath(); ctx.moveTo(ix, 946); ctx.lineTo(ix, 968); ctx.stroke();
            ctx.fillStyle = "#B8C4D8"; ctx.font = '700 16px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
            ctx.fillText(it.k, ix, 996);
            ctx.fillStyle = it.c; ctx.font = '700 38px "IBM Plex Mono", monospace';
            ctx.fillText(it.v, ix, 1044);
          });
          ctx.strokeStyle = "rgba(242,197,107,0.28)";
          ctx.beginPath(); ctx.moveTo(136, 1074); ctx.lineTo(816, 1074); ctx.stroke();
          ctx.fillStyle = "rgba(242,197,107,0.88)"; ctx.font = '700 18px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
          ctx.fillText("AUDIT FORMULA  //  $139 + $748 + $533 = $1,420/YR", 476, 1110);
          ctx.restore();
        }
      }
    } else if (!inVacuum && seqIdx >= 0) {
      const pBar = A.clamp01(seqRel / (seqDur * 0.85));
      const barW = 740, barX = 106, barY = 980;
      ctx.strokeStyle = "rgba(242,197,107,0.55)"; ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(220, 882); ctx.lineTo(220, 912); ctx.lineTo(732, 912); ctx.lineTo(732, 882);
      ctx.moveTo(476, 912); ctx.lineTo(476, 962);
      ctx.stroke();
      ctx.fillStyle = "#F2C56B";
      ctx.beginPath(); ctx.moveTo(468, 954); ctx.lineTo(484, 954); ctx.lineTo(476, 968); ctx.closePath(); ctx.fill();

      ctx.fillStyle = "rgba(255,255,255,0.08)";
      Pr.roundRect(ctx, barX, barY, barW, 38, 8); ctx.fill();
      const segs = [
        { frac: 139 / 1420, col: "#F2C56B" },
        { frac: 748 / 1420, col: "#FF6B57" },
        { frac: 533 / 1420, col: "#C62828" },
      ];
      let curX = barX;
      segs.forEach((s, i) => {
        const sp = A.easeOutExpo(A.clamp01((pBar - i * 0.28) / 0.32));
        const sw = barW * s.frac * sp;
        if (sw > 1) { ctx.fillStyle = s.col; ctx.fillRect(curX, barY, sw, 38); curX += sw; }
      });
      const runTot = Math.round(1420 * A.easeOutExpo(pBar));
      ctx.fillStyle = "#F8F5EE"; ctx.font = '700 44px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
      ctx.fillText(`RUNNING ANNUAL TOTAL: $${runTot.toLocaleString("en-US")}`, 476, barY + 96);
    }
    ctx.restore();

    let html = "";
    if (heroIdx >= 0) {
      const hP = A.dampedSpring(heroRel, 12, 0.52);
      const stP = A.dampedSpring(heroRel - 7, 10, 0.5);
      const shown = W.animateNumber(887, 1420, heroRel / 10, "usd_int");
      const rgb = cam.rgbSplit > 0.4 ? `text-shadow:-${cam.rgbSplit.toFixed(1)}px 0 rgba(255,90,90,.8),${cam.rgbSplit.toFixed(1)}px 0 rgba(56,223,201,.8);` : "";
      const cardTop = glowIdx >= 0 ? 48 : 88;
      html = `
        <div class="hud-safe" style="position:absolute;left:12px;right:12px;top:${cardTop}px;">
          <div class="slam-card" style="transform:translate(${cam.shakeX.toFixed(1)}px,${cam.shakeY.toFixed(1)}px) scale(${(1.55 - 0.55 * hP).toFixed(3)});">
            <div class="sc-eye tabular">TRUE ANNUAL COST OF “FREE”</div>
            <div class="sc-num tabular" style="${rgb}">${shown}<span class="sc-yr">/yr</span></div>
            <div class="sc-stamp tabular" style="opacity:${A.clamp01((heroRel - 6) / 4).toFixed(2)};transform:rotate(-4.5deg) scale(${(1.6 - 0.6 * stP).toFixed(3)});">PAID IN FULL (BY YOU)</div>
            ${glowIdx >= 0 ? `<div class="yr-ticker tabular">2026 → 2027 → 2028 → 2029 → 2030</div>` : ""}
          </div>
        </div>`;
    } else if (inVacuum) {
      const vacW = (180 + 120 * Math.abs(Math.sin(frame * 0.25))).toFixed(0);
      html = `<div class="hud-safe vacuum-bar" style="top:340px;"><div class="vac-lbl tabular">AUDITING ANNUAL TOTAL</div><div class="vac-rule" style="width:${vacW}px;"></div></div>`;
    } else {
      const slips = rows
        .map((r, i) => {
          const thresh = Math.floor((i / Math.max(1, rows.length)) * seqDur * 0.62);
          const rRel = seqRel - thresh;
          const p = rRel >= 0 ? A.dampedSpring(rRel, 12, 0.58) : 0;
          const dirX = i % 2 === 0 ? -1 : 1;
          const rot = [-1.4, 1.2, -0.8][i];
          const col = r.accent === "loss" ? "var(--day-loss)" : "var(--day-ink)";
          return `<div class="ae-slip" style="opacity:${A.clamp01(rRel / 5).toFixed(2)};transform:translateX(${((1 - p) * dirX * 260).toFixed(1)}px) rotate(${rot}deg);">
            <span class="tabular">${W.esc(r.label)}</span><span class="tabular" style="color:${col};font-size:38px;">${W.esc(r.value)}</span>
          </div>`;
        })
        .join("");
      html = `<div class="hud-safe slips-wrap" style="top:42px;">${slips}</div>`;
    }
    return { worldOverride: null, cam, overlayHtml: html };
  }

  function stageS4(ctx, stage, frame) {
    const A = AE(), Pr = P(), W = KW();
    const { activeIdx } = W.beatState(stage, frame);
    const stRel = frame - stage.start_frame;
    const quoteIdx = W.hasOp(stage, activeIdx, "dim_and_quote");
    const loopPrimeIdx = W.hasOp(stage, activeIdx, "stage_loop_prime");
    const qRel = quoteIdx >= 0 ? frame - stage.beats[quoteIdx].start_frame : -1;
    const lpRel = loopPrimeIdx >= 0 ? frame - stage.beats[loopPrimeIdx].start_frame : -1;

    const cam = A.computeCamera(frame, { zoom: 1.0 + 0.03 * A.clamp01(stRel / 90) });
    A.drawDraftingPaper(ctx, frame, cam, "daylight");
    if (quoteIdx < 0 && loopPrimeIdx < 0) A.drawStudioHorizon(ctx, 1072, cam, "daylight");

    ctx.save();
    A.applyCam(ctx, cam, 1.0);
    if (loopPrimeIdx >= 0) {
      const feedP = A.clamp01(lpRel / 24);
      Pr.drawThermalReceipt(ctx, 476, 512, feedP, {
        width: 390, height: 428, mugPrice: "$19.50", footerLabel: "COSTLIEST WORD", footerVal: "“FREE”",
      });
    } else if (quoteIdx >= 0) {
      // B14 39.5s..41.5s: Rich Monocle comparative architectural Daylight vs Dark spread
      const barP = A.easeOutExpo(A.clamp01((qRel - 3) / 14));
      if (barP > 0.02) {
        const halfW = 350 * barP, topY = 964, h = 64;
        ctx.fillStyle = "#FFFDF8"; ctx.fillRect(476 - halfW, topY, halfW, h);
        ctx.strokeStyle = "rgba(22,31,48,0.26)"; ctx.lineWidth = 1.4; ctx.strokeRect(476 - halfW, topY, halfW, h);
        ctx.fillStyle = "#162135"; ctx.fillRect(476, topY, halfW, h);
        ctx.fillStyle = "#8C5E08"; ctx.fillRect(474, topY - 12, 4, h + 24);
        if (barP > 0.55) {
          ctx.textAlign = "center"; ctx.font = '700 18px "IBM Plex Mono", monospace';
          ctx.fillStyle = "#0B7A6E"; ctx.fillText("DIRECT  //  $17.90", 476 - halfW * 0.5, topY + 38);
          ctx.fillStyle = "#F2C56B"; ctx.fillText("HIDDEN  //  $19.50", 476 + halfW * 0.5, topY + 38);
          ctx.fillStyle = "#434E63"; ctx.font = '700 16px "IBM Plex Mono", monospace';
          ctx.fillText("FIG 4.  TRANSPARENCY PREMIUM:  -$1.60 PER ORDER", 476, topY + h + 38);
        }
      }
    } else {
      // B13 0:33.6..0:37.0: True physics — heavier $19.50 left pan stays LOWER (-0.14 rad net tilt!)
      const leftDrop = A.clamp01((stRel - 8) / 18);
      const rightDrop = A.clamp01((stRel - 34) / 18);
      const tiltL = -0.24 * A.dampedSpring(Math.max(0, stRel - 14), 20, 0.48);
      const tiltR = 0.10 * A.dampedSpring(Math.max(0, stRel - 40), 22, 0.50);
      const settle = stRel > 68 ? Math.sin((stRel - 68) * 0.14) * 0.012 : 0;
      const deltaP = A.clamp01((stRel - 56) / 16);
      Pr.drawBalanceScale(ctx, 476, 910, tiltL + tiltR + settle, leftDrop, rightDrop, deltaP);
    }
    ctx.restore();

    if (stRel < 11) A.drawIrisWipe(ctx, stRel / 11, "#162135");
    if (quoteIdx >= 0 && qRel < 10) A.drawDiagonalWipe(ctx, qRel / 10, "#EFE9DC", "#C62828");

    let html = "";
    let worldOverride = null;
    if (loopPrimeIdx >= 0) {
      html = `<div class="hud-safe badge-strip" style="top:18px;"><span class="pill-dark tabular">@DOLLARMECHANICS // AUDIT #014</span></div>`;
    } else if (quoteIdx >= 0) {
      const qP = A.dampedSpring(Math.max(0, qRel - 2), 13, 0.62);
      const ulW = (A.easeOutExpo(A.clamp01((qRel - 6) / 16)) * 100).toFixed(1);
      html = `
        <div class="hud-safe thesis-ae" style="top:145px;opacity:${A.clamp01((qRel - 1) / 5).toFixed(2)};transform:translateY(${((1 - qP) * 20).toFixed(1)}px);">
          <div class="th-l1">IN DAYLIGHT</div>
          <div class="th-bar" style="width:${ulW}%;"></div>
          <div class="th-l2">&gt; IN THE DARK</div>
          <div class="th-sub tabular">CHECK DIRECT BEFORE CHECKOUT</div>
        </div>`;
    } else {
      // Eliminate 33.6s ghost card flicker: crisp track-matte entry starting strictly at stRel >= 8 / 34
      const showL = stRel >= 8, showR = stRel >= 34;
      const pL = showL ? A.dampedSpring(stRel - 8, 12, 0.62) : 0;
      const pR = showR ? A.dampedSpring(stRel - 34, 12, 0.62) : 0;
      const pulse = stRel > 68 ? 1.0 + 0.045 * Math.sin((stRel - 68) * 0.22) : 1.0;
      html = `
        <div class="hud-safe scale-cards" style="top:16px;">
          ${showL ? `<div class="sc-p loss" style="opacity:${A.clamp01((stRel - 8) / 4).toFixed(2)};transform:translateY(${((1 - pL) * 20).toFixed(1)}px);"><div class="sp-k tabular">PLATFORM “FREE”</div><div class="sp-v tabular">$19.50</div><div class="sp-s tabular">$19.50 + $0.00</div></div>` : `<div></div>`}
          ${showR ? `<div class="sc-p gain" style="opacity:${A.clamp01((stRel - 34) / 4).toFixed(2)};transform:translateY(${((1 - pR) * 20).toFixed(1)}px);"><div class="sp-k tabular">DIRECT CHECKOUT</div><div class="sp-v tabular">$17.90</div><div class="sp-b tabular" style="transform:scale(${pulse.toFixed(3)});">SAVE $1.60</div></div>` : `<div></div>`}
        </div>`;
    }
    return { worldOverride, cam, overlayHtml: html };
  }

  function renderCoverScene(ctx) {
    const A = AE(), Pr = P();
    const cam = A.computeCamera(0, {});
    A.drawDraftingPaper(ctx, 0, cam, "daylight");
    A.drawStudioHorizon(ctx, 1315, cam, "daylight");
    Pr.drawThermalReceipt(ctx, 355, 955, 1.0, { width: 340, height: 424, hiP: 1, flipP: 1, mugPrice: "$19.50", footerVal: "$19.50" });
    Pr.drawCeramicMug(ctx, 735, 1240, 1.25, -0.04, 12);
    Pr.drawPendulumTag(ctx, 845, 760, 0.14, 0.85);
    A.applyPrintCraftPass(ctx, 0, cam, false);
  }

  window.renderAEStage = function renderAEStage(ctx, stage, frame, dir) {
    if (stage?.scene_graph && window.GrammarScene) return window.GrammarScene.renderStage(ctx, stage, frame, dir);
    if (dir?.episode_id === "ep002_memory_rewrite" && window.AEMemory) return window.AEMemory.renderStage(ctx, stage, frame, dir);
    if (stage.archetype === "serrated_receipt" || stage.archetype === "dossier_stamp") return window.AEStagesAB.stageS1(ctx, stage, frame);
    if (stage.archetype === "hairline_chart") return window.AEStagesAB.stageS2(ctx, stage, frame);
    if (stage.archetype === "ledger_diff") return stageS3(ctx, stage, frame, dir);
    if (stage.archetype === "scale_comparison") return stageS4(ctx, stage, frame);
    throw new Error(`Unsupported legacy stage archetype: ${stage.archetype}`);
  };
  window.renderAECoverScene = function renderAECoverScene(ctx, dir) {
    if (dir?.cover?.scene_graph && window.GrammarScene) return window.GrammarScene.renderCover(ctx, dir);
    if (dir?.episode_id === "ep002_memory_rewrite" && window.AEMemory) return window.AEMemory.renderCover(ctx);
    return renderCoverScene(ctx);
  };
})();
