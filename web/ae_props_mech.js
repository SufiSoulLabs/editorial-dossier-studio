/* v4.3 Risograph-Shaded Mechanical Props — Isometric Boxes & Engraved Brass Scale (<= 240 lines). */
(function () {
  "use strict";
  const AE = () => window.AECore;
  const rr = (ctx, x, y, w, h, r) => window.AEProps.roundRect(ctx, x, y, w, h, r);

  function drawIsometricBox(ctx, cx, cy, size, squash = 0, shadowScale = 1, isHero = false, hasBelow = false) {
    const sx = 1 + squash * 0.14;
    const sy = 1 - squash * 0.12;
    const w = size * 0.86 * sx, h = size * 0.44 * sy, d = size * 0.88 * sy;

    ctx.save();
    if (shadowScale > 0.05) {
      AE().drawGroundedShadow(ctx, cx, cy + h * 0.68, w * 1.02 * shadowScale, h * 0.68 * shadowScale, shadowScale);
    }

    ctx.translate(cx, cy);
    // Ambient occlusion dark crease where a stacked box meets the box beneath it
    if (hasBelow) {
      ctx.fillStyle = "rgba(22,31,48,0.22)";
      ctx.beginPath();
      ctx.moveTo(-w * 0.96, 2); ctx.lineTo(0, h + 5); ctx.lineTo(w * 0.96, 2);
      ctx.lineTo(0, h - 4); ctx.closePath(); ctx.fill();
    }

    // Top sunlit face
    ctx.fillStyle = isHero ? "#E7C796" : "#DFBC8A";
    ctx.beginPath();
    ctx.moveTo(0, -d - h); ctx.lineTo(w, -d); ctx.lineTo(0, -d + h); ctx.lineTo(-w, -d);
    ctx.closePath(); ctx.fill();

    // Left mid-tone face
    ctx.fillStyle = "#BE935F";
    ctx.beginPath();
    ctx.moveTo(-w, -d); ctx.lineTo(0, -d + h); ctx.lineTo(0, h); ctx.lineTo(-w, 0);
    ctx.closePath(); ctx.fill();

    // Right deep shadow face + 45-deg Risograph halftone dot-screen!
    ctx.fillStyle = "#8C653A";
    ctx.beginPath();
    ctx.moveTo(w, -d); ctx.lineTo(0, -d + h); ctx.lineTo(0, h); ctx.lineTo(w, 0);
    ctx.closePath(); ctx.fill();
    AE().fillRisoShade(ctx, 0.52, false);

    // Packing tape strip across top seam + fold
    ctx.fillStyle = "rgba(249,240,219,0.68)";
    ctx.beginPath();
    ctx.moveTo(-w * 0.16, -d - h * 0.84); ctx.lineTo(w * 0.16, -d - h * 0.52);
    ctx.lineTo(-w * 0.52, -d + h * 0.16); ctx.lineTo(-w * 0.84, -d - h * 0.16);
    ctx.closePath(); ctx.fill();

    // Sunlit top-left cardboard bevel rim highlight
    ctx.strokeStyle = "rgba(255,250,238,0.55)"; ctx.lineWidth = isHero ? 2.4 : 1.6;
    ctx.beginPath(); ctx.moveTo(-w, -d); ctx.lineTo(0, -d - h); ctx.lineTo(w, -d); ctx.stroke();

    // Archival ink outline
    ctx.strokeStyle = "rgba(22,31,48,0.38)"; ctx.lineWidth = isHero ? 2.2 : 1.5;
    ctx.beginPath();
    ctx.moveTo(0, -d - h); ctx.lineTo(w, -d); ctx.lineTo(w, 0); ctx.lineTo(0, h);
    ctx.lineTo(-w, 0); ctx.lineTo(-w, -d); ctx.closePath();
    ctx.moveTo(0, -d + h); ctx.lineTo(0, h);
    ctx.stroke();

    // Corrugated flute ribs on right shadow face
    ctx.strokeStyle = "rgba(22,31,48,0.12)"; ctx.lineWidth = 1.2;
    for (let k = 1; k <= 4; k++) {
      const frac = k / 5;
      ctx.beginPath();
      ctx.moveTo(w * frac, -d + h * (1 - frac));
      ctx.lineTo(w * frac, h * (1 - frac));
      ctx.stroke();
    }

    // Crisp white shipping label decal + tiny barcode lines on left face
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
    // Two-stage 35-deg grounding shadow under brass pedestal
    AE().drawGroundedShadow(ctx, cx, cy + 166, 162, 22, 1.0);

    const brassG = ctx.createLinearGradient(cx - 140, cy, cx + 140, cy);
    brassG.addColorStop(0, "#754E0E"); brassG.addColorStop(0.32, "#E8BE61");
    brassG.addColorStop(0.68, "#A6731A"); brassG.addColorStop(1, "#5F3D09");
    ctx.fillStyle = brassG;
    rr(ctx, cx - 140, cy + 128, 280, 38, 6); ctx.fill();
    // Risograph shadow stipple on right half of brass pedestal
    ctx.save(); ctx.beginPath(); ctx.rect(cx + 12, cy + 128, 130, 38); AE().fillRisoShade(ctx, 0.35, false); ctx.restore();
    rr(ctx, cx - 96, cy + 106, 192, 26, 4); ctx.fill();
    rr(ctx, cx - 14, cy - 115, 28, 224, 5); ctx.fill();
    ctx.fillStyle = "rgba(255,248,220,0.38)";
    rr(ctx, cx - 7, cy - 102, 5, 200, 2); ctx.fill();

    const arm = 225, pivotY = cy - 102;
    // Engraved semicircular brass calibration dial behind the swinging center needle
    ctx.save();
    ctx.strokeStyle = "rgba(125,84,16,0.55)"; ctx.lineWidth = 2.2;
    ctx.beginPath(); ctx.arc(cx, pivotY, 72, Math.PI * 1.18, Math.PI * 1.82); ctx.stroke();
    for (let k = -4; k <= 4; k++) {
      const a = -Math.PI * 0.5 + k * 0.14;
      const r0 = k === 0 ? 58 : 64;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * r0, pivotY + Math.sin(a) * r0);
      ctx.lineTo(cx + Math.cos(a) * 76, pivotY + Math.sin(a) * 76);
      ctx.stroke();
    }
    ctx.restore();

    const lx = cx - Math.cos(tiltRad) * arm, ly = pivotY - Math.sin(tiltRad) * arm;
    const rx = cx + Math.cos(tiltRad) * arm, ry = pivotY + Math.sin(tiltRad) * arm;

    ctx.save();
    ctx.translate(cx, pivotY); ctx.rotate(tiltRad);
    ctx.fillStyle = brassG;
    ctx.beginPath();
    ctx.moveTo(-arm - 12, -5); ctx.lineTo(0, -13); ctx.lineTo(arm + 12, -5);
    ctx.lineTo(arm + 12, 6); ctx.lineTo(0, 12); ctx.lineTo(-arm - 12, 6);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#161F30";
    ctx.beginPath(); ctx.moveTo(-5, -12); ctx.lineTo(0, -70); ctx.lineTo(5, -12); ctx.closePath(); ctx.fill();
    ctx.restore();

    ctx.fillStyle = "#F2C56B";
    ctx.beginPath(); ctx.arc(cx, pivotY, 17, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#6A450B"; ctx.lineWidth = 3; ctx.stroke();

    const drawPan = (px, py, contentFn) => {
      const panY = py + 128;
      ctx.strokeStyle = "#8C5E08"; ctx.lineWidth = 2.6;
      ctx.beginPath();
      ctx.moveTo(px, py); ctx.lineTo(px - 86, panY);
      ctx.moveTo(px, py); ctx.lineTo(px + 86, panY);
      ctx.moveTo(px, py); ctx.lineTo(px, panY - 6);
      ctx.stroke();
      contentFn(px, panY);
      const dishG = ctx.createLinearGradient(px - 100, panY, px + 100, panY);
      dishG.addColorStop(0, "#754E0E"); dishG.addColorStop(0.42, "#EECA74"); dishG.addColorStop(1, "#6A450B");
      ctx.fillStyle = dishG;
      ctx.beginPath();
      ctx.moveTo(px - 102, panY); ctx.quadraticCurveTo(px, panY + 34, px + 102, panY);
      ctx.lineTo(px + 90, panY - 8); ctx.quadraticCurveTo(px, panY + 12, px - 90, panY - 8);
      ctx.closePath(); ctx.fill();
    };

    drawPan(lx, ly, (px, panY) => {
      if (leftDropP <= 0.01) return;
      const dropY = (1 - AE().dampedSpring(leftDropP * 18, 18, 0.56)) * -210;
      drawIsometricBox(ctx, px, panY - 8 + dropY, 64, 0, 0, false, false);
    });

    drawPan(rx, ry, (px, panY) => {
      if (rightDropP <= 0.01) return;
      const dropY = (1 - AE().dampedSpring(rightDropP * 18, 18, 0.56)) * -210;
      ctx.save(); ctx.translate(px, panY - 22 + dropY);
      for (let i = 0; i < 4; i++) {
        ctx.fillStyle = i === 3 ? "#D7F0E9" : "#9ACBBF";
        rr(ctx, -64, -i * 8 - 10, 128, 22, 3); ctx.fill();
        ctx.strokeStyle = "#0B7A6E"; ctx.lineWidth = 1.6; ctx.stroke();
      }
      ctx.fillStyle = "#0B7A6E"; ctx.fillRect(-18, -34, 36, 46);
      ctx.restore();
    });
    ctx.restore();
  }

  window.AEProps = Object.assign(window.AEProps || {}, {
    drawIsometricBox, drawDustPuffs, drawShockwaveAndSplatter, drawBalanceScale,
  });
})();
