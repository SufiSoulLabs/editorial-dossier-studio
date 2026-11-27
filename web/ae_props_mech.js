/* v4 Articulated Mechanical Props — Isometric Boxes, Dust/Splatter FX & Live Balance Scale (<= 230 lines). */
(function () {
  "use strict";
  const AE = () => window.AECore;
  const rr = (ctx, x, y, w, h, r) => window.AEProps.roundRect(ctx, x, y, w, h, r);

  function drawIsometricBox(ctx, cx, cy, size, squash = 0, shadowScale = 1, isHero = false) {
    const sx = 1 + squash * 0.14;
    const sy = 1 - squash * 0.12;
    const w = size * 0.86 * sx;
    const h = size * 0.44 * sy;
    const d = size * 0.88 * sy;

    ctx.save();
    if (shadowScale > 0.05) {
      ctx.fillStyle = `rgba(22,31,48,${(0.16 * shadowScale).toFixed(2)})`;
      ctx.beginPath();
      ctx.ellipse(cx + 6, cy + h * 0.7, w * 1.05 * shadowScale, h * 0.72 * shadowScale, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.translate(cx, cy);
    ctx.fillStyle = isHero ? "#E2C08D" : "#D9B684";
    ctx.beginPath();
    ctx.moveTo(0, -d - h); ctx.lineTo(w, -d); ctx.lineTo(0, -d + h); ctx.lineTo(-w, -d);
    ctx.closePath(); ctx.fill();

    ctx.fillStyle = "#BC915E";
    ctx.beginPath();
    ctx.moveTo(-w, -d); ctx.lineTo(0, -d + h); ctx.lineTo(0, h); ctx.lineTo(-w, 0);
    ctx.closePath(); ctx.fill();

    ctx.fillStyle = "#916A3F";
    ctx.beginPath();
    ctx.moveTo(w, -d); ctx.lineTo(0, -d + h); ctx.lineTo(0, h); ctx.lineTo(w, 0);
    ctx.closePath(); ctx.fill();

    ctx.fillStyle = "rgba(247,237,214,0.62)";
    ctx.beginPath();
    ctx.moveTo(-w * 0.16, -d - h * 0.84); ctx.lineTo(w * 0.16, -d - h * 0.52);
    ctx.lineTo(-w * 0.52, -d + h * 0.16); ctx.lineTo(-w * 0.84, -d - h * 0.16);
    ctx.closePath(); ctx.fill();

    ctx.strokeStyle = "rgba(22,31,48,0.34)";
    ctx.lineWidth = isHero ? 2.4 : 1.6;
    ctx.beginPath();
    ctx.moveTo(0, -d - h); ctx.lineTo(w, -d); ctx.lineTo(w, 0); ctx.lineTo(0, h);
    ctx.lineTo(-w, 0); ctx.lineTo(-w, -d); ctx.closePath();
    ctx.moveTo(0, -d + h); ctx.lineTo(0, h);
    ctx.stroke();

    // Subtle corrugated cardboard flute ribs on right shadow face
    ctx.strokeStyle = "rgba(22,31,48,0.11)";
    ctx.lineWidth = 1.2;
    for (let k = 1; k <= 4; k++) {
      const frac = k / 5;
      ctx.beginPath();
      ctx.moveTo(w * frac, -d + h * (1 - frac));
      ctx.lineTo(w * frac, h * (1 - frac));
      ctx.stroke();
    }

    ctx.fillStyle = "#FAF7F0";
    ctx.beginPath();
    ctx.moveTo(-w * 0.72, -d * 0.52); ctx.lineTo(-w * 0.24, -d * 0.26);
    ctx.lineTo(-w * 0.24, -d * 0.04); ctx.lineTo(-w * 0.72, -d * 0.30);
    ctx.closePath(); ctx.fill();
    ctx.restore();
  }

  function drawDustPuffs(ctx, cx, cy, rel) {
    if (rel < 0 || rel > 16) return;
    const p = rel / 16;
    ctx.save();
    for (let i = 0; i < 6; i++) {
      const ang = Math.PI + (i / 5) * Math.PI;
      const dist = 24 + p * 68 * (0.7 + AE().hash(i * 19) * 0.5);
      const r = (1 - p) * (12 + AE().hash(i * 7) * 8);
      ctx.fillStyle = `rgba(188,145,94,${((1 - p) * 0.42).toFixed(2)})`;
      ctx.beginPath();
      ctx.arc(cx + Math.cos(ang) * dist, cy + Math.sin(ang) * dist * 0.35 + 10, Math.max(0.5, r), 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawShockwaveAndSplatter(ctx, cx, cy, rel) {
    if (rel < 0) return;
    ctx.save();
    if (rel < 22) {
      const p = AE().easeOutExpo(rel / 22);
      ctx.strokeStyle = `rgba(242,197,107,${((1 - p) * 0.85).toFixed(2)})`;
      ctx.lineWidth = 10 * (1 - p) + 1.5;
      ctx.beginPath(); ctx.arc(cx, cy, 40 + p * 380, 0, Math.PI * 2); ctx.stroke();
    }
    const sp = AE().easeOutExpo(Math.min(1, rel / 12));
    for (let i = 0; i < 18; i++) {
      const a = AE().hash(i * 29 + 1) * Math.PI * 2;
      const d = (110 + AE().hash(i * 41 + 9) * 190) * sp;
      const r = 2 + AE().hash(i * 13 + 3) * 5.5;
      ctx.fillStyle = i % 3 === 0 ? "rgba(242,197,107,0.72)" : "rgba(255,107,87,0.75)";
      ctx.beginPath(); ctx.arc(cx + Math.cos(a) * d, cy + Math.sin(a) * d * 0.48, r, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }

  function drawBalanceScale(ctx, cx, cy, tiltRad, leftDropP, rightDropP, deltaP = 0) {
    ctx.save();
    // Grounded two-layer contact + studio cast shadow on tabletop
    ctx.fillStyle = "rgba(22,31,48,0.18)";
    ctx.beginPath(); ctx.ellipse(cx + 2, cy + 167, 148, 12, 0, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "rgba(22,31,48,0.08)";
    ctx.beginPath(); ctx.ellipse(cx + 22, cy + 170, 194, 20, 0, 0, Math.PI * 2); ctx.fill();

    // Matte 3-tone archival brass pedestal + pillar (zero glossy PowerPoint metal gradient)
    const ink = "rgba(22,31,48,0.38)";
    const drawMatteBrass = (x, y, w, h, r) => {
      ctx.fillStyle = "#B18329"; rr(ctx, x, y, w, h, r); ctx.fill();
      ctx.fillStyle = "#CE9F3E"; ctx.fillRect(x + 2, y + 2, w * 0.34, h - 4);
      ctx.fillStyle = "#875F15"; ctx.fillRect(x + w * 0.68, y + 2, w * 0.32 - 2, h - 4);
      ctx.strokeStyle = ink; ctx.lineWidth = 1.8; rr(ctx, x, y, w, h, r); ctx.stroke();
    };
    drawMatteBrass(cx - 140, cy + 132, 280, 34, 4);
    drawMatteBrass(cx - 94, cy + 108, 188, 24, 3);
    drawMatteBrass(cx - 13, cy - 114, 26, 222, 3);

    const arm = 225, pivotY = cy - 102;
    const lx = cx - Math.cos(tiltRad) * arm, ly = pivotY - Math.sin(tiltRad) * arm;
    const rx = cx + Math.cos(tiltRad) * arm, ry = pivotY + Math.sin(tiltRad) * arm;

    // Rotating matte brass beam + indicator needle
    ctx.save();
    ctx.translate(cx, pivotY);
    ctx.rotate(tiltRad);
    ctx.fillStyle = "#B18329";
    ctx.beginPath();
    ctx.moveTo(-arm - 10, -4); ctx.lineTo(0, -12); ctx.lineTo(arm + 10, -4);
    ctx.lineTo(arm + 10, 5); ctx.lineTo(0, 11); ctx.lineTo(-arm - 10, 5);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#D4A747";
    ctx.beginPath(); ctx.moveTo(-arm - 10, -4); ctx.lineTo(0, -12); ctx.lineTo(arm + 10, -4); ctx.lineTo(0, -2); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = ink; ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.moveTo(-arm - 10, -4); ctx.lineTo(0, -12); ctx.lineTo(arm + 10, -4);
    ctx.lineTo(arm + 10, 5); ctx.lineTo(0, 11); ctx.lineTo(-arm - 10, 5); ctx.closePath(); ctx.stroke();
    ctx.fillStyle = "#161F30";
    ctx.beginPath(); ctx.moveTo(-5, -12); ctx.lineTo(0, -64); ctx.lineTo(5, -12); ctx.closePath(); ctx.fill();
    ctx.restore();

    // Matte brass pivot medallion
    ctx.fillStyle = "#DFB858";
    ctx.beginPath(); ctx.arc(cx, pivotY, 15, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = ink; ctx.lineWidth = 2.2; ctx.stroke();
    ctx.fillStyle = "#161F30";
    ctx.beginPath(); ctx.arc(cx, pivotY, 4.5, 0, Math.PI * 2); ctx.fill();

    const drawPan = (px, py, contentFn) => {
      const panY = py + 128;
      ctx.strokeStyle = "#7D5612"; ctx.lineWidth = 2.4;
      ctx.beginPath();
      ctx.moveTo(px, py); ctx.lineTo(px - 86, panY);
      ctx.moveTo(px, py); ctx.lineTo(px + 86, panY);
      ctx.moveTo(px, py); ctx.lineTo(px, panY - 6);
      ctx.stroke();
      contentFn(px, panY);
      // Matte 2-tone brass dish with crisp ink edge
      ctx.fillStyle = "#B18329";
      ctx.beginPath();
      ctx.moveTo(px - 100, panY); ctx.quadraticCurveTo(px, panY + 30, px + 100, panY);
      ctx.lineTo(px + 88, panY - 7); ctx.quadraticCurveTo(px, panY + 11, px - 88, panY - 7);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = ink; ctx.lineWidth = 1.8; ctx.stroke();
    };

    drawPan(lx, ly, (px, panY) => {
      if (leftDropP <= 0.01) return;
      const dropY = (1 - AE().dampedSpring(leftDropP * 18, 18, 0.56)) * -210;
      drawIsometricBox(ctx, px, panY - 8 + dropY, 64, 0, 0, false);
    });

    drawPan(rx, ry, (px, panY) => {
      if (rightDropP <= 0.01) return;
      const dropY = (1 - AE().dampedSpring(rightDropP * 18, 18, 0.56)) * -210;
      ctx.save();
      ctx.translate(px, panY - 22 + dropY);
      for (let i = 0; i < 4; i++) {
        ctx.fillStyle = i === 3 ? "#DCEFE8" : "#A2CCC0";
        rr(ctx, -64, -i * 8 - 10, 128, 22, 2); ctx.fill();
        ctx.strokeStyle = "#0B7A6E"; ctx.lineWidth = 1.6; ctx.stroke();
      }
      ctx.fillStyle = "#0B7A6E";
      ctx.fillRect(-18, -34, 36, 46);
      ctx.restore();
    });

    // Live vertical dashed height-delta bracket between lower heavy left pan & lighter right pan (35s -> 37s progression!)
    if (deltaP > 0.02) {
      const dp = AE().easeOutExpo(deltaP);
      const yLow = ly + 132, yHigh = ry + 132;
      const bx = rx + 118;
      ctx.save();
      ctx.globalAlpha = dp;
      ctx.strokeStyle = "#0B7A6E"; ctx.lineWidth = 2.2; ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo(lx + 102, yLow); ctx.lineTo(bx, yLow);
      ctx.moveTo(rx + 102, yHigh); ctx.lineTo(bx, yHigh);
      ctx.stroke(); ctx.setLineDash([]);
      ctx.lineWidth = 2.6;
      ctx.beginPath(); ctx.moveTo(bx, yLow); ctx.lineTo(bx, yLow - (yLow - yHigh) * dp); ctx.stroke();
      ctx.fillStyle = "#0B7A6E";
      rr(ctx, bx - 52, yHigh - 42, 108, 30, 3); ctx.fill();
      ctx.fillStyle = "#FFFFFF"; ctx.font = '700 16px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
      ctx.fillText("-$1.60", bx + 2, yHigh - 22);
      ctx.restore();
    }
    ctx.restore();
  }

  window.AEProps = Object.assign(window.AEProps || {}, {
    drawIsometricBox,
    drawDustPuffs,
    drawShockwaveAndSplatter,
    drawBalanceScale,
  });
})();
