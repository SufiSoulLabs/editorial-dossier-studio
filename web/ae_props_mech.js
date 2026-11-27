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

  function drawBalanceScale(ctx, cx, cy, tiltRad, leftDropP, rightDropP) {
    ctx.save();
    ctx.fillStyle = "rgba(22,31,48,0.16)";
    ctx.beginPath(); ctx.ellipse(cx + 10, cy + 168, 178, 22, 0, 0, Math.PI * 2); ctx.fill();

    const brassG = ctx.createLinearGradient(cx - 140, cy, cx + 140, cy);
    brassG.addColorStop(0, "#7D5410"); brassG.addColorStop(0.35, "#E0B455");
    brassG.addColorStop(0.68, "#A6731A"); brassG.addColorStop(1, "#6A450B");
    ctx.fillStyle = brassG;
    rr(ctx, cx - 140, cy + 128, 280, 38, 10); ctx.fill();
    rr(ctx, cx - 96, cy + 106, 192, 26, 7); ctx.fill();
    rr(ctx, cx - 14, cy - 115, 28, 224, 8); ctx.fill();
    // Crisp specular highlight rib on brass pillar
    ctx.fillStyle = "rgba(255,248,220,0.34)";
    rr(ctx, cx - 7, cy - 102, 5, 200, 2); ctx.fill();

    const arm = 225, pivotY = cy - 102;
    const lx = cx - Math.cos(tiltRad) * arm, ly = pivotY - Math.sin(tiltRad) * arm;
    const rx = cx + Math.cos(tiltRad) * arm, ry = pivotY + Math.sin(tiltRad) * arm;

    ctx.save();
    ctx.translate(cx, pivotY);
    ctx.rotate(tiltRad);
    ctx.fillStyle = brassG;
    ctx.beginPath();
    ctx.moveTo(-arm - 12, -5); ctx.lineTo(0, -13); ctx.lineTo(arm + 12, -5);
    ctx.lineTo(arm + 12, 6); ctx.lineTo(0, 12); ctx.lineTo(-arm - 12, 6);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#161F30";
    ctx.beginPath(); ctx.moveTo(-6, -12); ctx.lineTo(0, -64); ctx.lineTo(6, -12); ctx.closePath(); ctx.fill();
    ctx.restore();

    ctx.fillStyle = "#F2C56B";
    ctx.beginPath(); ctx.arc(cx, pivotY, 17, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#6A450B"; ctx.lineWidth = 3; ctx.stroke();

    const drawPan = (px, py, contentFn) => {
      const panY = py + 128;
      ctx.strokeStyle = "#8C5E08"; ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(px, py); ctx.lineTo(px - 86, panY);
      ctx.moveTo(px, py); ctx.lineTo(px + 86, panY);
      ctx.moveTo(px, py); ctx.lineTo(px, panY - 6);
      ctx.stroke();
      contentFn(px, panY);
      const dishG = ctx.createLinearGradient(px - 100, panY, px + 100, panY);
      dishG.addColorStop(0, "#7D5410"); dishG.addColorStop(0.45, "#E9C268"); dishG.addColorStop(1, "#7D5410");
      ctx.fillStyle = dishG;
      ctx.beginPath();
      ctx.moveTo(px - 102, panY); ctx.quadraticCurveTo(px, panY + 34, px + 102, panY);
      ctx.lineTo(px + 90, panY - 8); ctx.quadraticCurveTo(px, panY + 12, px - 90, panY - 8);
      ctx.closePath(); ctx.fill();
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
        ctx.fillStyle = i === 3 ? "#D7F0E9" : "#9ACBBF";
        rr(ctx, -64, -i * 8 - 10, 128, 22, 4); ctx.fill();
        ctx.strokeStyle = "#0B7A6E"; ctx.lineWidth = 1.6; ctx.stroke();
      }
      ctx.fillStyle = "#0B7A6E";
      ctx.fillRect(-18, -34, 36, 46);
      ctx.restore();
    });
    ctx.restore();
  }

  window.AEProps = Object.assign(window.AEProps || {}, {
    drawIsometricBox,
    drawDustPuffs,
    drawShockwaveAndSplatter,
    drawBalanceScale,
  });
})();
