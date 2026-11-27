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
      A.drawDraftingPaper(ctx, frame, cam, "daylight", "01");
      ctx.save();
      const curtainH = 1920 * A.aeEase(Math.min(1, dimRel / 7));
      ctx.fillStyle = "#162135";
      ctx.fillRect(0, 0, 1080, curtainH);
      // Architectural crimson editorial dossier band + brass leading separator rule
      const cg = ctx.createLinearGradient(0, 1340, 0, 1920);
      cg.addColorStop(0, "#B72424"); cg.addColorStop(1, "#8A1818");
      ctx.fillStyle = cg;
      ctx.beginPath();
      ctx.moveTo(0, 1468); ctx.lineTo(1080, 1348); ctx.lineTo(1080, 1920); ctx.lineTo(0, 1920);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "#F2C56B"; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(0, 1468); ctx.lineTo(1080, 1348); ctx.stroke();
      ctx.strokeStyle = "rgba(255,255,255,0.08)"; ctx.lineWidth = 1;
      for (let x = -200; x < 1200; x += 44) {
        ctx.beginPath(); ctx.moveTo(x, 1480); ctx.lineTo(x + 260, 1920); ctx.stroke();
      }
      ctx.restore();
      A.drawDiagonalWipe(ctx, A.clamp01(dimRel / 11), "#C62828", "#F2C56B");

      const endRem = stage.end_frame - frame;
      if (endRem <= 7) A.drawDiagonalWipe(ctx, (7 - endRem) / 14, "#EFE9DC", "#C62828");

      const p1 = A.dampedSpring(dimRel - 2, 12);
      const p2 = A.dampedSpring(dimRel - 12, 12);
      const rgb = cam.rgbSplit > 0.3 ? `text-shadow:-${cam.rgbSplit.toFixed(1)}px 0 rgba(255,80,80,.75),${cam.rgbSplit.toFixed(1)}px 0 rgba(56,223,201,.75);` : "";
      const html = `
        <div class="hud-safe kt-block" style="top:145px;transform:translate(${cam.shakeX.toFixed(1)}px,${cam.shakeY.toFixed(1)}px);">
          <div class="tm-clip"><div class="kt-sm" style="transform:translateY(${((1 - p1) * 110).toFixed(1)}%);">YOU NEVER SKIPPED SHIPPING</div></div>
          <div class="tm-clip"><div class="kt-big" style="transform:translateY(${((1 - p2) * 110).toFixed(1)}%);${rgb}">YOU <em class="serif-it">SWALLOWED</em> IT.</div></div>
          <div class="kt-pill tabular" style="opacity:${A.clamp01((dimRel - 14) / 8).toFixed(2)};transform:scale(${(0.85 + 0.15 * p2).toFixed(3)});">+$5.50 EMBEDDED IN THE MUG</div>
        </div>`;
      return { worldOverride: "slate", cam, overlayHtml: html };
    }

    A.drawDraftingPaper(ctx, frame, cam, "daylight", "01");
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
          <div class="tm-clip"><div class="mega-serif" style="transform:translateY(${((1 - tP) * 105).toFixed(1)}%);">“<em class="serif-it">FREE</em>”</div></div>
          <div class="hook-contra tabular" style="opacity:${A.clamp01((frame - 7) / 4).toFixed(2)};transform:scale(${(1.25 - 0.25 * hookP).toFixed(3)}) rotate(-1.4deg);">HIDDEN COST: $1,420/YR?</div>
        </div>`;
    } else if (flipIdx < 0) {
      const tP = A.dampedSpring(hiRel, 14);
      html = `<div class="hud-safe badge-strip" style="top:16px;opacity:${A.clamp01(hiRel / 8).toFixed(2)};transform:translateY(${((1 - tP) * 18).toFixed(1)}px);"><span class="pill-gain tabular">CONVENIENCE TAX: COMPLIMENTARY</span></div>`;
    } else {
      const tP = A.dampedSpring(flipRel, 12);
      const livePrice = W.animateNumber(14.0, 19.5, A.clamp01(flipRel / 22), "usd_cents");
      html = `<div class="hud-safe top-diff" style="top:12px;transform:scale(${(0.92 + 0.08 * tP).toFixed(3)});"><span class="fig-idx tabular">FIG. A1</span><span class="td-old tabular">$14.00</span><span class="td-arr">→</span><span class="td-new tabular">${livePrice}</span><span class="td-tag tabular">SAME MUG</span></div>`;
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
      zoom: retIdx >= 0 && noteIdx < 0 ? 1.0 + 0.06 * A.clamp01(retRel / 28) : 1.0,
      y: noteIdx >= 0 ? 0 : 18 - 22 * p0,
    });

    A.drawDraftingPaper(ctx, frame, cam, "paper", "02");
    ctx.save();
    A.applyCam(ctx, cam, 1.0);

    if (noteIdx >= 0 && colIdx < 0) {
      const boxP = A.dampedSpring(noteRel, 16, 0.54);
      const bob = Math.sin(noteRel * 0.16) * 8;
      ctx.save();
      ctx.translate(476, 865 + bob);
      ctx.rotate(Math.sin(noteRel * 0.12) * 0.05);
      Pr.drawIsometricBox(ctx, 0, 55, 165 * boxP, (1 - boxP) * 0.6, boxP, true, false);
      ctx.restore();

      const dp = A.easeOutExpo(noteRel / 18);
      ctx.strokeStyle = "#8C5E08"; ctx.lineWidth = 2.5; ctx.setLineDash([7, 6]);
      ctx.beginPath(); ctx.moveTo(270, 995); ctx.lineTo(270 + 412 * dp, 995); ctx.stroke(); ctx.setLineDash([]);
      if (dp > 0.7) {
        ctx.fillStyle = "#8C5E08"; ctx.font = '700 20px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
        ctx.fillText("STANDARD CORRUGATED // $0.42 UNIT COST", 476, 1028);
      }
      for (let i = 0; i < 3; i++) {
        const sx = [325, 625, 550][i], sy = [700, 725, 640][i];
        const sr = (8 + 10 * Math.abs(Math.sin(noteRel * 0.22 + i * 2))) * dp;
        ctx.fillStyle = "#F2C56B";
        ctx.beginPath();
        ctx.moveTo(sx, sy - sr); ctx.lineTo(sx + sr * 0.3, sy - sr * 0.3); ctx.lineTo(sx + sr, sy);
        ctx.lineTo(sx + sr * 0.3, sy + sr * 0.3); ctx.lineTo(sx, sy + sr); ctx.lineTo(sx - sr * 0.3, sy + sr * 0.3);
        ctx.lineTo(sx - sr, sy); ctx.lineTo(sx - sr * 0.3, sy - sr * 0.3); ctx.closePath(); ctx.fill();
      }
    } else {
      const cols = [
        { x: 205, boxes: 1, yr: "2019", lbl: "$25" },
        { x: 385, boxes: 2, yr: "2021", lbl: "$29" },
        { x: 565, boxes: 3, yr: "2023", lbl: "$32" },
        { x: 745, boxes: 4, yr: "2026", lbl: "$35" },
      ];
      const floorY = 1135, bSize = 62;
      cols.forEach((c, ci) => {
        for (let bi = 0; bi < c.boxes; bi++) {
          const bRel = stRel - (ci * 6 + bi * 4);
          if (bRel < 0) continue;
          const fallT = A.clamp01(bRel / 11);
          const targetY = floorY - bi * 54;
          const curY = fallT < 1 ? A.lerp(targetY - 520, targetY, fallT * fallT) : targetY;
          const landRel = bRel - 11;
          const squash = landRel >= 0 && landRel < 10 ? Math.sin(landRel * 0.9) * Math.exp(-landRel * 0.35) : 0;
          Pr.drawIsometricBox(ctx, c.x, curY, bSize, squash, bi === 0 ? fallT : 0, false, bi > 0);
          if (landRel >= 0 && landRel < 16) Pr.drawDustPuffs(ctx, c.x, targetY + 8, landRel);
        }
        ctx.fillStyle = "#434E63"; ctx.font = '700 20px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
        ctx.fillText(c.yr, c.x, floorY + 56);
        ctx.fillStyle = "#8C5E08"; ctx.font = '700 22px "IBM Plex Mono", monospace';
        ctx.fillText(c.lbl, c.x, floorY - c.boxes * 54 - 46);
      });

      if (stRel > 42) {
        [{ x: 295, y: 970, t: "+$4" }, { x: 475, y: 916, t: "+$3" }, { x: 655, y: 862, t: "+$3" }].forEach((j, ji) => {
          const jp = A.dampedSpring(stRel - (42 + ji * 8), 10, 0.58);
          if (stRel < 42 + ji * 8) return;
          ctx.save();
          ctx.translate(j.x, j.y - (1 - jp) * 14);
          ctx.globalAlpha = A.clamp01((stRel - (42 + ji * 8)) / 5);
          ctx.fillStyle = "#8C5E08";
          Pr.roundRect(ctx, -28, -15, 56, 28, 3); ctx.fill();
          ctx.fillStyle = "#FFFDF8"; ctx.font = '700 17px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
          ctx.fillText(j.t, 0, 5);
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
          g.addColorStop(0, "rgba(198,40,40,0.22)"); g.addColorStop(1, "rgba(198,40,40,0.0)");
          ctx.fillStyle = g;
          ctx.beginPath(); ctx.moveTo(pts[0][0], 880);
          for (let i = 0; i <= idx; i++) ctx.lineTo(pts[i][0], pts[i][1]);
          ctx.lineTo(endX, endY); ctx.lineTo(endX, 880); ctx.closePath(); ctx.fill();
        }
        ctx.strokeStyle = col; ctx.lineWidth = 7; ctx.lineCap = "round"; ctx.lineJoin = "round";
        ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
        for (let i = 1; i <= idx; i++) ctx.lineTo(pts[i][0], pts[i][1]);
        ctx.lineTo(endX, endY); ctx.stroke();
        ctx.fillStyle = col; ctx.beginPath(); ctx.arc(endX, endY, 10, 0, Math.PI * 2); ctx.fill();
        return { x: endX, y: endY };
      };
      drawCurve(pts0, A.easeOutExpo(p0), "#8C5E08", false);
      const tip1 = b6Idx >= 0 ? drawCurve(pts1, A.easeOutExpo(p1), "#C62828", true) : null;

      if (tip1) {
        const lockP = retIdx >= 0 ? A.clamp01(retRel / 12) : 0;
        ctx.strokeStyle = "#C62828"; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.arc(tip1.x, tip1.y, A.lerp(36, 22, lockP), 0, Math.PI * 2); ctx.stroke();
        if (retIdx >= 0) {
          const pulse = (retRel % 18) / 18;
          ctx.strokeStyle = `rgba(198,40,40,${(1 - pulse).toFixed(2)})`;
          ctx.beginPath(); ctx.arc(tip1.x, tip1.y, 24 + pulse * 52, 0, Math.PI * 2); ctx.stroke();
        }
      }
    }
    ctx.restore();

    if (stRel < 6) A.drawDiagonalWipe(ctx, 0.5 + stRel / 12, "#EFE9DC", "#C62828");
    if (colIdx >= 0) {
      const cp = A.clamp01((colRel - 10) / Math.max(12, stage.end_frame - stage.beats[colIdx].start_frame - 10));
      A.drawSlateCurtain(ctx, cp);
      const scanP = A.clamp01(colRel / 36);
      ctx.save();
      ctx.globalAlpha = 0.24 * A.clamp01(colRel / 8);
      Pr.drawThermalReceipt(ctx, 476, 730, 0.85, { width: 340, height: 370, hiP: 0, flipP: 1, mugPrice: "$19.50", footerVal: "$1,420" });
      ctx.restore();
      const scanY = A.lerp(750, 1080, A.aeEase(scanP));
      ctx.save();
      ctx.strokeStyle = "#FF6B57"; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(270, scanY); ctx.lineTo(682, scanY); ctx.stroke();
      const sg = ctx.createLinearGradient(0, scanY - 36, 0, scanY);
      sg.addColorStop(0, "rgba(255,107,87,0)"); sg.addColorStop(1, "rgba(255,107,87,0.28)");
      ctx.fillStyle = sg; ctx.fillRect(270, scanY - 36, 412, 36);
      ctx.restore();
    }

    const pct0 = W.animateNumber(0, 40, p0, "pct0"), pct1 = W.animateNumber(0, 19.4, p1, "pct1");
    const html =
      noteIdx >= 0 && colIdx < 0
        ? `<div class="hud-safe wit-banner" style="top:18px;opacity:${A.clamp01(noteRel / 8).toFixed(2)};"><div class="wb-hl">Not <em class="serif-it">exotic</em> cardboard.</div><div class="wb-sub tabular">FIG. B2 · GRAVITY, FOR CART MINIMUMS.</div></div>`
        : colIdx >= 0
          ? `<div class="hud-safe wit-banner dark" style="top:90px;opacity:${A.clamp01(colRel / 10).toFixed(2)};"><div class="wb-hl" style="color:#F8F5EE;">Free always <em class="serif-it">hides</em> on the receipt.</div></div>`
          : `<div class="hud-safe stat-pair" style="top:10px;"><div class="sp-box"><div class="sp-k tabular">FIG. B1 · FREE-SHIP MIN</div><div class="sp-n tabular" style="color:var(--day-brass);">${pct0}</div></div>${b6Idx >= 0 ? `<div class="sp-box hot"><div class="sp-k tabular">BASE STAPLE PRICES</div><div class="sp-n tabular" style="color:var(--day-loss);">${pct1}</div></div>` : ""}</div>`;
    return { worldOverride: colIdx >= 0 && colRel > 22 ? "slate" : null, cam, overlayHtml: html };
  }

  window.AEStagesAB = { stageS1, stageS2 };
})();
