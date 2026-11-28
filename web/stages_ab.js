/* v4 AE Stage Choreographers A & B — Stage 1 (Decoy Checkout) & Stage 2 (Cardboard Tower) (<= 270 lines). */
(function () {
  "use strict";
  const AE = () => window.AECore;
  const P = () => window.AEProps;
  const KW = () => window.KineticWidgets;

  function stageS1(ctx, stage, frame) {
    const A = AE(), Pr = P(), W = KW();
    const { activeIdx } = W.beatState(stage, frame);
    const hiIdx = W.hasOp(stage, activeIdx, "highlight_row");
    const flipIdx = W.hasOp(stage, activeIdx, "strike_and_flip");
    const dimIdx = W.hasOp(stage, activeIdx, "dim_except_delta");

    const hiRel = hiIdx >= 0 ? frame - stage.beats[hiIdx].start_frame : -1;
    const flipRel = flipIdx >= 0 ? frame - stage.beats[flipIdx].start_frame : -1;
    const dimRel = dimIdx >= 0 ? frame - stage.beats[dimIdx].start_frame : -1;

    const cam = A.computeCamera(frame, {
      zoom: dimIdx >= 0 ? 1.04 : flipIdx >= 0 ? 1.0 + 0.05 * A.easeOutExpo(flipRel / 24) : 1.0,
      shakeRel: dimIdx >= 0 ? dimRel : 99,
      shakeAmp: dimIdx >= 0 ? 9 : 0,
      rgbSplit: dimIdx >= 0 ? 7 : 0,
    });

    if (dimIdx >= 0) {
      A.drawSlateStudio(ctx, frame, cam, 0);
      ctx.save();
      ctx.globalAlpha = 0.22;
      Pr.drawThermalReceipt(ctx, 710, 620, 1.0, { width: 320, height: 370, flipP: 1, mugPrice: "$19.50", footerVal: "+$5.50", xray: true });
      ctx.restore();
      ctx.fillStyle = "#C62828"; ctx.fillRect(72, 535, 6, 360);
      ctx.fillStyle = "rgba(242,197,107,0.35)"; ctx.fillRect(72, 1398, 808, 1.5);
      A.drawDiagonalWipe(ctx, A.clamp01(dimRel / 10), "#C62828", "#F2C56B");

      const endRem = stage.end_frame - frame;
      if (endRem <= 7) A.drawDiagonalWipe(ctx, (7 - endRem) / 14, "#EFE9DC", "#C62828");

      const p1 = A.dampedSpring(dimRel - 2, 12);
      const p2 = A.dampedSpring(dimRel - 12, 12);
      const rgb = cam.rgbSplit > 0.3 ? `text-shadow:-${cam.rgbSplit.toFixed(1)}px 0 rgba(255,80,80,.75),${cam.rgbSplit.toFixed(1)}px 0 rgba(56,223,201,.75);` : "";
      const html = `
        <div class="hud-safe kt-block" style="top:156px;transform:translate(${cam.shakeX.toFixed(1)}px,${cam.shakeY.toFixed(1)}px);">
          <div class="tm-clip"><div class="kt-sm" style="transform:translateY(${((1 - p1) * 110).toFixed(1)}%);">YOU NEVER SKIPPED SHIPPING</div></div>
          <div class="tm-clip"><div class="kt-big" style="transform:translateY(${((1 - p2) * 110).toFixed(1)}%);${rgb}">YOU<br/>SWALLOWED IT.</div></div>
          <div class="kt-pill tabular" style="opacity:${A.clamp01((dimRel - 14) / 8).toFixed(2)};transform:scale(${(0.85 + 0.15 * p2).toFixed(3)});">+$5.50 EMBEDDED IN THE MUG</div>
        </div>`;
      return { worldOverride: "slate", cam, overlayHtml: html };
    }

    A.drawDraftingPaper(ctx, frame, cam, "daylight");
    if (hiIdx < 0 || flipIdx >= 0) A.drawStudioHorizon(ctx, hiIdx < 0 ? 1142 : 988, cam, "daylight");
    ctx.save();
    A.applyCam(ctx, cam, 1.0);
    if (hiIdx < 0) {
      const enterP = A.dampedSpring(frame, 18, 0.55);
      const swing = Math.sin(frame * 0.24) * Math.exp(-frame * 0.04) * 0.42 + Math.sin(frame * 0.08) * 0.04;
      const ty = A.lerp(450, 775, enterP);
      A.withMotionTrail(ctx, 0, (1 - enterP) * 90, 4, () => Pr.drawPendulumTag(ctx, 476, ty, swing, 1.16));
      Pr.drawCeramicMug(ctx, 790, 1080, 0.85, -0.05 + Math.sin(frame * 0.09) * 0.02, frame);
    } else {
      const feedP = A.clamp01(hiRel / 26);
      const shiftP = flipIdx >= 0 ? A.easeOutExpo(flipRel / 18) : 0;
      const recX = A.lerp(476, 335, shiftP);
      const flipP = flipIdx >= 0 ? A.clamp01(flipRel / 22) : 0;
      const livePrice = flipIdx >= 0 ? W.animateNumber(14.0, 19.5, flipP, "usd_cents") : "$14.00";
      Pr.drawThermalReceipt(ctx, recX, 566, feedP, {
        width: 375, height: 445, hiP: A.clamp01((hiRel - 14) / 16),
        checkP: flipIdx < 0 ? A.clamp01((hiRel - 36) / 14) : 0,
        flipP, mugPrice: livePrice, footerVal: livePrice,
      });
      if (flipIdx >= 0) {
        const mugP = A.dampedSpring(flipRel - 2, 18, 0.56);
        const mugX = A.lerp(1160, 725, mugP);
        A.withMotionTrail(ctx, (1 - mugP) * -110, 0, 4, () => Pr.drawCeramicMug(ctx, mugX, 878, 1.15, (1 - mugP) * 0.18, frame));
        A.drawCurvedArrow(ctx, 515, 722, 625, 695, 675, 782, A.clamp01((flipRel - 10) / 16), "#C62828");
      }
    }
    ctx.restore();

    let html = "";
    if (hiIdx < 0) {
      const tP = A.dampedSpring(frame, 14, 0.62);
      const hookP = A.dampedSpring(Math.max(0, frame - 8), 11, 0.54);
      html = `
        <div class="hud-safe tm-head" style="top:12px;">
          <div class="tm-clip"><div class="mega-serif" style="transform:translateY(${((1 - tP) * 105).toFixed(1)}%);">“FREE”</div></div>
          <div class="hook-contra tabular" style="opacity:${A.clamp01((frame - 7) / 4).toFixed(2)};transform:scale(${(1.25 - 0.25 * hookP).toFixed(3)}) rotate(-1.5deg);">HIDDEN COST: $1,420/YR?</div>
        </div>`;
    } else if (flipIdx < 0) {
      const tP = A.dampedSpring(hiRel, 14);
      html = `<div class="hud-safe badge-strip" style="top:16px;opacity:${A.clamp01(hiRel / 8).toFixed(2)};transform:translateY(${((1 - tP) * 18).toFixed(1)}px);"><span class="pill-gain tabular">CONVENIENCE TAX: COMPLIMENTARY</span></div>`;
    } else {
      const tP = A.dampedSpring(flipRel, 12);
      const livePrice = W.animateNumber(14.0, 19.5, A.clamp01(flipRel / 22), "usd_cents");
      html = `<div class="hud-safe top-diff" style="top:12px;transform:scale(${(0.92 + 0.08 * tP).toFixed(3)});"><span class="td-old tabular">$14.00</span><span class="td-arr">→</span><span class="td-new tabular">${livePrice}</span><span class="td-tag tabular">SAME MUG</span></div>`;
    }
    return { worldOverride: null, cam, overlayHtml: html };
  }

  function stageS2(ctx, stage, frame) {
    const A = AE(), Pr = P(), W = KW();
    const { activeIdx } = W.beatState(stage, frame);
    const stRel = frame - stage.start_frame;
    const b6Idx = activeIdx >= 1 ? 1 : -1;
    const retIdx = W.hasOp(stage, activeIdx, "reticle_lock");
    const noteIdx = W.hasOp(stage, activeIdx, "type_footnote");
    const colIdx = W.hasOp(stage, activeIdx, "collapse_to_rules");

    const p0 = A.clamp01(stRel / 34);
    const b6Rel = b6Idx >= 0 ? frame - stage.beats[b6Idx].start_frame : -1;
    const p1 = b6Idx >= 0 ? A.clamp01(b6Rel / 30) : 0;
    const retRel = retIdx >= 0 ? frame - stage.beats[retIdx].start_frame : -1;
    const noteRel = noteIdx >= 0 ? frame - stage.beats[noteIdx].start_frame : -1;
    const colRel = colIdx >= 0 ? frame - stage.beats[colIdx].start_frame : -1;

    const cam = A.computeCamera(frame, {
      zoom: retIdx >= 0 && noteIdx < 0 ? 1.0 + 0.05 * A.clamp01(retRel / 26) : 1.0,
      y: noteIdx >= 0 ? 0 : 14 - 18 * p0,
    });

    if (colIdx >= 0) {
      // B09 22.37s..24.07s: Crisp cut straight into Prussian-Slate Blueprint X-Ray scene (zero chart bleed or grey ghost!)
      A.drawSlateStudio(ctx, frame, cam, 0);
      const scanP = A.clamp01(colRel / 36);
      const recP = A.clamp01((colRel + 4) / 14);
      ctx.save();
      A.applyCam(ctx, cam, 1.0);
      Pr.drawThermalReceipt(ctx, 476, 686, recP, { width: 356, height: 398, hiP: 0, flipP: 1, mugPrice: "$19.50", footerVal: "$1,420", xray: true });
      const scanY = A.lerp(712, 1072, A.aeEase(scanP));
      ctx.strokeStyle = "#FF6B57"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(268, scanY); ctx.lineTo(684, scanY); ctx.stroke();
      const sg = ctx.createLinearGradient(0, scanY - 38, 0, scanY);
      sg.addColorStop(0, "rgba(255,107,87,0)"); sg.addColorStop(1, "rgba(255,107,87,0.28)");
      ctx.fillStyle = sg; ctx.fillRect(268, scanY - 38, 416, 38);
      ctx.restore();
      if (colRel < 8) A.drawDiagonalWipe(ctx, colRel / 8, "#C62828", "#F2C56B");
      const bP = A.dampedSpring(colRel, 10, 0.62);
      const html = `<div class="hud-safe wit-banner dark" style="top:72px;transform:translateY(${((1 - bP) * 14).toFixed(1)}px);"><div class="wb-hl" style="color:#F8F5EE;">Free always hides on the receipt.</div></div>`;
      return { worldOverride: "slate", cam, overlayHtml: html };
    }

    A.drawDraftingPaper(ctx, frame, cam, "paper");
    A.drawStudioHorizon(ctx, noteIdx >= 0 ? 972 : 1146, cam, "paper");
    ctx.save();
    A.applyCam(ctx, cam, 1.0);

    if (noteIdx >= 0) {
      // B08 20.47s: Instant crisp onset on beat start (zero empty/ghost flash)
      const boxP = 0.68 + 0.32 * A.dampedSpring(noteRel, 11, 0.56);
      const bob = Math.sin(noteRel * 0.14) * 5;
      ctx.save();
      ctx.translate(476, 868 + bob);
      ctx.rotate(Math.sin(noteRel * 0.1) * 0.025);
      Pr.drawIsometricBox(ctx, 0, 52, 162 * boxP, (1 - boxP) * 0.55, 1.0, true);
      ctx.restore();

      const dp = 0.45 + 0.55 * A.easeOutExpo(noteRel / 10);
      ctx.strokeStyle = "rgba(22,31,48,0.42)"; ctx.lineWidth = 1.6;
      const bx0 = 266, bx1 = 686, by0 = 640, by1 = 994;
      [[bx0, by0, 1, 1], [bx1, by0, -1, 1], [bx0, by1, 1, -1], [bx1, by1, -1, -1]].forEach(([x, y, sx, sy]) => {
        ctx.beginPath(); ctx.moveTo(x, y + sy * 18 * dp); ctx.lineTo(x, y); ctx.lineTo(x + sx * 18 * dp, y); ctx.stroke();
      });
      ctx.strokeStyle = "#8C5E08"; ctx.lineWidth = 1.8; ctx.setLineDash([6, 5]);
      ctx.beginPath(); ctx.moveTo(270, 1004); ctx.lineTo(270 + 412 * dp, 1004); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = "#434E63"; ctx.font = '700 18px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
      ctx.fillText("SPECIMEN 02  //  CORRUGATED BOX ($0.42 UNIT)", 476, 1036);
    } else {
      const cols = [
        { x: 205, boxes: 1, yr: "2019", lbl: "$25" },
        { x: 385, boxes: 2, yr: "2021", lbl: "$29" },
        { x: 565, boxes: 3, yr: "2023", lbl: "$32" },
        { x: 745, boxes: 4, yr: "2026", lbl: "$35" },
      ];
      const floorY = 1135, bSize = 62;
      ctx.strokeStyle = "rgba(22,31,48,0.10)"; ctx.lineWidth = 1.2; ctx.setLineDash([4, 6]);
      cols.forEach((c) => {
        ctx.beginPath(); ctx.moveTo(c.x, 575); ctx.lineTo(c.x, floorY + 24); ctx.stroke();
      });
      ctx.setLineDash([]);

      cols.forEach((c, ci) => {
        for (let bi = 0; bi < c.boxes; bi++) {
          const bRel = stRel - (ci * 6 + bi * 4);
          if (bRel < 0) continue;
          const fallT = A.clamp01(bRel / 11);
          const targetY = floorY - bi * 54;
          const curY = fallT < 1 ? A.lerp(targetY - 520, targetY, fallT * fallT) : targetY;
          const landRel = bRel - 11;
          const squash = landRel >= 0 && landRel < 10 ? Math.sin(landRel * 0.9) * Math.exp(-landRel * 0.35) : 0;
          Pr.drawIsometricBox(ctx, c.x, curY, bSize, squash, bi === 0 ? fallT : 0, false);
          if (landRel >= 0 && landRel < 16) Pr.drawDustPuffs(ctx, c.x, targetY + 8, landRel);
        }
        ctx.fillStyle = "#434E63"; ctx.font = '700 20px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
        ctx.fillText(c.yr, c.x, floorY + 56);
        ctx.fillStyle = "#8C5E08"; ctx.font = '700 22px "IBM Plex Mono", monospace';
        ctx.fillText(c.lbl, c.x, floorY - c.boxes * 54 - 46);
      });

      if (stRel > 42) {
        const jumps = [{ x: 295, y: 970, t: "+$4" }, { x: 475, y: 916, t: "+$3" }, { x: 655, y: 862, t: "+$3" }];
        jumps.forEach((j, ji) => {
          const jp = A.dampedSpring(stRel - (42 + ji * 8), 10, 0.58);
          if (stRel < 42 + ji * 8) return;
          ctx.save();
          ctx.translate(j.x, j.y - (1 - jp) * 14);
          ctx.globalAlpha = A.clamp01((stRel - (42 + ji * 8)) / 5);
          ctx.fillStyle = "#8C5E08";
          Pr.roundRect(ctx, -28, -15, 56, 26, 3); ctx.fill();
          ctx.fillStyle = "#FFFDF8"; ctx.font = '700 16px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
          ctx.fillText(j.t, 0, 4);
          ctx.restore();
        });
      }

      const pts0 = [[205, 860], [385, 815], [565, 775], [745, 725]];
      const pts1 = [[205, 820], [385, 750], [565, 670], [745, 585]];
      const drawCurve = (pts, prog, col, fillGrad) => {
        if (prog <= 0.01) return null;
        const segs = pts.length - 1, pos = prog * segs, idx = Math.min(segs - 1, Math.floor(pos)), frac = pos - idx;
        const endX = A.lerp(pts[idx][0], pts[idx + 1][0], frac), endY = A.lerp(pts[idx][1], pts[idx + 1][1], frac);
        if (fillGrad) {
          const g = ctx.createLinearGradient(0, 580, 0, 880);
          g.addColorStop(0, "rgba(198,40,40,0.18)"); g.addColorStop(1, "rgba(198,40,40,0.0)");
          ctx.fillStyle = g;
          ctx.beginPath(); ctx.moveTo(pts[0][0], 880);
          for (let i = 0; i <= idx; i++) ctx.lineTo(pts[i][0], pts[i][1]);
          ctx.lineTo(endX, endY); ctx.lineTo(endX, 880); ctx.closePath(); ctx.fill();
        }
        ctx.strokeStyle = col; ctx.lineWidth = 6.5; ctx.lineCap = "round"; ctx.lineJoin = "round";
        ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
        for (let i = 1; i <= idx; i++) ctx.lineTo(pts[i][0], pts[i][1]);
        ctx.lineTo(endX, endY); ctx.stroke();
        ctx.fillStyle = col; ctx.beginPath(); ctx.arc(endX, endY, 9, 0, Math.PI * 2); ctx.fill();
        return { x: endX, y: endY };
      };
      drawCurve(pts0, A.easeOutExpo(p0), "#8C5E08", false);
      const tip1 = b6Idx >= 0 ? drawCurve(pts1, A.easeOutExpo(p1), "#C62828", true) : null;

      if (tip1) {
        const lockP = retIdx >= 0 ? A.clamp01(retRel / 12) : 0;
        ctx.strokeStyle = "#C62828"; ctx.lineWidth = 2.6;
        ctx.beginPath(); ctx.arc(tip1.x, tip1.y, A.lerp(34, 20, lockP), 0, Math.PI * 2); ctx.stroke();
        if (retIdx >= 0) {
          const flagP = A.dampedSpring(retRel, 12, 0.6);
          const pulse = (retRel % 22) / 22;
          ctx.strokeStyle = `rgba(198,40,40,${(0.75 * (1 - pulse)).toFixed(2)})`;
          ctx.beginPath(); ctx.arc(tip1.x, tip1.y, 22 + pulse * 44, 0, Math.PI * 2); ctx.stroke();
          ctx.save();
          ctx.globalAlpha = A.clamp01(retRel / 5);
          ctx.translate(tip1.x - 165, tip1.y - 34 + (1 - flagP) * 10);
          ctx.fillStyle = "#C62828"; Pr.roundRect(ctx, 0, 0, 142, 34, 3); ctx.fill();
          ctx.fillStyle = "#FFFFFF"; ctx.font = '700 17px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
          ctx.fillText("PEAK +19.4%", 71, 22);
          ctx.restore();
        }
      }
    }
    ctx.restore();

    if (stRel < 6) A.drawDiagonalWipe(ctx, 0.5 + stRel / 12, "#EFE9DC", "#C62828");

    const pct0 = W.animateNumber(0, 40, p0, "pct0"), pct1 = W.animateNumber(0, 19.4, p1, "pct1");
    const col2 = b6Idx >= 0
      ? `<div class="sp-box hot"><div class="sp-k tabular">STAPLE PRICES</div><div class="sp-n tabular" style="color:var(--day-loss);">${pct1}</div></div>`
      : `<div class="sp-box pending"><div class="sp-k tabular">STAPLE PRICES</div><div class="sp-pending tabular">AUDITING…</div></div>`;
    const nP = noteIdx >= 0 ? A.dampedSpring(noteRel, 10, 0.62) : 1;
    const html =
      noteIdx >= 0
        ? `<div class="hud-safe wit-banner" style="top:18px;transform:translateY(${((1 - nP) * 12).toFixed(1)}px);"><div class="wb-hl">Not exotic cardboard.</div><div class="wb-sub tabular">FIG 2. GRAVITY, FOR CART MINIMUMS.</div></div>`
        : `<div class="hud-safe stat-pair" style="top:10px;"><div class="sp-box"><div class="sp-k tabular">FREE-SHIP MINIMUM</div><div class="sp-n tabular" style="color:var(--day-brass);">${pct0}</div></div>${col2}</div>`;
    return { worldOverride: null, cam, overlayHtml: html };
  }

  window.AEStagesAB = { stageS1, stageS2 };
})();
