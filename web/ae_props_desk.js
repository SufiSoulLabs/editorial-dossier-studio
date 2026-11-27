/* v4.3 Risograph-Shaded Desk Props — Tag, Ceramic Mug + Steam, Thermal Receipt (<= 290 lines). */
(function () {
  "use strict";
  const AE = () => window.AECore;

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function drawPendulumTag(ctx, ax, ay, angleRad, scale = 1.0) {
    ctx.save();
    ctx.translate(ax, ay);
    ctx.rotate(angleRad);
    ctx.scale(scale, scale);

    // Braided twine string + knot loop at brass grommet
    ctx.strokeStyle = "#8C5E08"; ctx.lineWidth = 3.5;
    ctx.beginPath(); ctx.moveTo(0, -140); ctx.lineTo(0, 14); ctx.stroke();
    ctx.fillStyle = "#6E4706";
    ctx.beginPath(); ctx.ellipse(0, 14, 5.5, 4, 0.2, 0, Math.PI * 2); ctx.fill();

    // Hard offset editorial cutout shadow + beveled paper thickness
    ctx.fillStyle = "rgba(22,31,48,0.16)";
    ctx.beginPath();
    ctx.moveTo(-100, 54); ctx.lineTo(-32, 10); ctx.lineTo(52, 10); ctx.lineTo(120, 54);
    ctx.lineTo(120, 188); ctx.lineTo(-100, 188); ctx.closePath(); ctx.fill();

    ctx.fillStyle = "#0B7A6E";
    ctx.beginPath();
    ctx.moveTo(-110, 44); ctx.lineTo(-42, 0); ctx.lineTo(42, 0); ctx.lineTo(110, 44);
    ctx.lineTo(110, 178); ctx.lineTo(-110, 178); ctx.closePath();
    ctx.fill();

    // 45-deg Risograph halftone shading strip on lower-right side
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(15, 0); ctx.lineTo(42, 0); ctx.lineTo(110, 44); ctx.lineTo(110, 178); ctx.lineTo(-30, 178);
    ctx.closePath(); ctx.clip();
    ctx.beginPath(); ctx.rect(-110, 0, 220, 180);
    AE().fillRisoShade(ctx, 0.42, false);
    ctx.restore();

    // Sunlit top-left paper rim highlight
    ctx.strokeStyle = "rgba(255,252,240,0.42)"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(-109, 176); ctx.lineTo(-109, 45); ctx.lineTo(-42, 1); ctx.lineTo(40, 1); ctx.stroke();

    // Brass eyelet grommet
    ctx.fillStyle = "#E9C268";
    ctx.beginPath(); ctx.arc(0, 26, 13, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#7D5410"; ctx.lineWidth = 2; ctx.stroke();
    ctx.fillStyle = "#F7F3EA";
    ctx.beginPath(); ctx.arc(0, 26, 6.5, 0, Math.PI * 2); ctx.fill();

    ctx.strokeStyle = "rgba(255,255,255,0.40)"; ctx.lineWidth = 1.8; ctx.setLineDash([6, 5]);
    roundRect(ctx, -94, 52, 188, 110, 4); ctx.stroke(); ctx.setLineDash([]);

    ctx.fillStyle = "#FFFFFF"; ctx.textAlign = "center";
    ctx.font = '700 46px "IBM Plex Mono", monospace';
    ctx.fillText("$0.00", 0, 114);
    ctx.font = '600 17px "IBM Plex Mono", monospace'; ctx.fillStyle = "#D4F5EE";
    ctx.fillText("2-DAY SHIPPING", 0, 146);
    ctx.restore();
  }

  function drawCeramicMug(ctx, cx, cy, scale, tiltRad, frame) {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(tiltRad);
    ctx.scale(scale, scale);

    // Two-stage 35-deg directional cast shadow + AO contact crease
    AE().drawGroundedShadow(ctx, 6, 94, 86, 26, 1.0);

    // Animated rising steam wisps
    ctx.save();
    ctx.strokeStyle = "rgba(255,255,255,0.62)"; ctx.lineWidth = 3.8; ctx.lineCap = "round";
    for (let i = 0; i < 3; i++) {
      const sx = -26 + i * 26, ph = frame * 0.09 + i * 1.9;
      ctx.beginPath();
      ctx.moveTo(sx, -96);
      ctx.bezierCurveTo(sx + Math.sin(ph) * 14, -126, sx - Math.cos(ph) * 14, -152, sx + Math.sin(ph + 1) * 10, -182);
      ctx.stroke();
    }
    ctx.restore();

    // Ceramic handle with rim highlight
    ctx.strokeStyle = "#A9482C"; ctx.lineWidth = 20; ctx.lineCap = "round";
    ctx.beginPath(); ctx.arc(72, 2, 42, -Math.PI * 0.45, Math.PI * 0.45); ctx.stroke();
    ctx.strokeStyle = "#E59678"; ctx.lineWidth = 4.5;
    ctx.beginPath(); ctx.arc(72, 2, 46, -Math.PI * 0.35, Math.PI * 0.22); ctx.stroke();

    // Mug stoneware body + clip for Risograph shadow screen
    ctx.save();
    roundRect(ctx, -74, -84, 148, 178, 22);
    const bodyG = ctx.createLinearGradient(-74, 0, 74, 0);
    bodyG.addColorStop(0, "#E08462"); bodyG.addColorStop(0.28, "#CE6947");
    bodyG.addColorStop(0.72, "#B34F31"); bodyG.addColorStop(1, "#82331D");
    ctx.fillStyle = bodyG; ctx.fill();
    ctx.clip();

    // Raw cream unglazed stoneware dip at base
    const baseG = ctx.createLinearGradient(-74, 0, 74, 0);
    baseG.addColorStop(0, "#FAF4E8"); baseG.addColorStop(0.45, "#ECE3D2"); baseG.addColorStop(1, "#BFB19B");
    ctx.fillStyle = baseG; ctx.fillRect(-76, 48, 154, 52);
    ctx.strokeStyle = "rgba(130,51,29,0.28)"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(-74, 48); ctx.lineTo(74, 48); ctx.stroke();

    // 45-deg Risograph halftone shading on right shadow curve
    ctx.beginPath(); ctx.rect(12, -88, 66, 188);
    AE().fillRisoShade(ctx, 0.55, false);

    // Warm sunlit left rim specular glaze
    ctx.fillStyle = "rgba(255,249,238,0.34)";
    roundRect(ctx, -60, -56, 13, 92, 6); ctx.fill();
    ctx.restore();

    // Rim + dark espresso interior + subtle coffee meniscus sheen
    ctx.fillStyle = "#EAA083";
    ctx.beginPath(); ctx.ellipse(0, -82, 74, 20, 0, 0, Math.PI * 2); ctx.fill();
    const inG = ctx.createRadialGradient(-12, -80, 6, 0, -80, 64);
    inG.addColorStop(0, "#351B13"); inG.addColorStop(1, "#6C3424");
    ctx.fillStyle = inG;
    ctx.beginPath(); ctx.ellipse(0, -81, 63, 14, 0, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "rgba(255,235,210,0.32)"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.ellipse(0, -79, 50, 8, 0, Math.PI * 1.1, Math.PI * 1.85); ctx.stroke();
    ctx.restore();
  }

  function drawThermalReceipt(ctx, cx, topY, feedP, opts = {}) {
    const t = AE().easeOutExpo(feedP);
    const w = opts.width || 370, maxH = opts.height || 430;
    const curH = Math.max(18, maxH * t), left = cx - w / 2;

    ctx.save();
    const slotG = ctx.createLinearGradient(left - 24, topY - 18, left - 24, topY + 14);
    slotG.addColorStop(0, "#2B3A57"); slotG.addColorStop(0.5, "#161F30"); slotG.addColorStop(1, "#0E1420");
    ctx.fillStyle = slotG;
    roundRect(ctx, left - 24, topY - 18, w + 48, 30, 5); ctx.fill();
    ctx.fillStyle = "#080C14";
    roundRect(ctx, left - 8, topY - 2, w + 16, 8, 2); ctx.fill();
    ctx.restore();

    ctx.save();
    ctx.beginPath(); ctx.rect(left - 30, topY + 4, w + 60, curH + 60); ctx.clip();

    // Hard offset editorial cutout shadow + serrated paper ribbon
    ctx.fillStyle = "rgba(22,31,48,0.16)";
    ctx.fillRect(left + 11, topY + 12, w, curH - 8);
    ctx.fillStyle = "#FFFDFA";
    ctx.beginPath();
    ctx.moveTo(left, topY + 4); ctx.lineTo(left + w, topY + 4); ctx.lineTo(left + w, topY + curH);
    const teeth = 16, tw = w / teeth;
    for (let i = teeth - 1; i >= 0; i--) {
      ctx.lineTo(left + i * tw + tw * 0.5, topY + curH - 10);
      ctx.lineTo(left + i * tw, topY + curH);
    }
    ctx.closePath(); ctx.fill();

    // Top dispenser contact shadow + subtle mid-fold paper light/shadow band
    const topSh = ctx.createLinearGradient(0, topY + 4, 0, topY + 32);
    topSh.addColorStop(0, "rgba(22,31,48,0.18)"); topSh.addColorStop(1, "rgba(22,31,48,0)");
    ctx.fillStyle = topSh; ctx.fillRect(left, topY + 4, w, 28);
    const foldY = topY + curH * 0.56;
    const foldG = ctx.createLinearGradient(0, foldY - 16, 0, foldY + 18);
    foldG.addColorStop(0, "rgba(22,31,48,0)"); foldG.addColorStop(0.5, "rgba(22,31,48,0.045)"); foldG.addColorStop(1, "rgba(22,31,48,0)");
    ctx.fillStyle = foldG; ctx.fillRect(left, foldY - 16, w, 34);

    ctx.strokeStyle = "rgba(22,31,48,0.20)"; ctx.lineWidth = 1.5;
    ctx.strokeRect(left, topY + 4, w, curH - 8);

    const cy = topY + curH - maxH + 4;
    ctx.fillStyle = "#161F30"; ctx.textAlign = "center";
    ctx.font = '700 18px "IBM Plex Mono", monospace';
    ctx.fillText("EVERYTHING STORE #409", cx, cy + 48);
    ctx.font = '500 14px "IBM Plex Mono", monospace'; ctx.fillStyle = "#5A6578";
    ctx.fillText("ORDER AUDIT // VERIFIED", cx, cy + 72);

    ctx.strokeStyle = "#D3CBB8"; ctx.setLineDash([6, 5]);
    ctx.beginPath(); ctx.moveTo(left + 22, cy + 94); ctx.lineTo(left + w - 22, cy + 94); ctx.stroke();
    ctx.setLineDash([]);

    if ((opts.hiP || 0) > 0.01) {
      AE().drawHighlighter(ctx, left + 18, cy + 196, w - 36, 44, opts.hiP, "rgba(11,122,110,0.20)");
    }

    const mugVal = opts.mugPrice || "$14.00", flipP = opts.flipP || 0;
    ctx.textAlign = "left"; ctx.font = '600 19px "IBM Plex Mono", monospace'; ctx.fillStyle = "#161F30";
    ctx.fillText("CERAMIC MUG", left + 26, cy + 150);
    ctx.textAlign = "right"; ctx.font = '700 26px "IBM Plex Mono", monospace';
    ctx.fillStyle = flipP > 0.15 ? "#C62828" : "#161F30";
    ctx.fillText(mugVal, left + w - 26, cy + 152);

    if (flipP > 0.02 && flipP < 0.7) {
      const sp = AE().clamp01(flipP / 0.45);
      ctx.strokeStyle = "#C62828"; ctx.lineWidth = 4.5; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(left + w - 132, cy + 152); ctx.lineTo(left + w - 132 + 112 * sp, cy + 132); ctx.stroke();
    }
    if (flipP > 0.35) AE().drawMarkerCircle(ctx, left + w - 76, cy + 143, 66, 26, (flipP - 0.35) / 0.65, "#C62828");

    ctx.textAlign = "left"; ctx.font = '600 19px "IBM Plex Mono", monospace'; ctx.fillStyle = "#0B7A6E";
    ctx.fillText("2-DAY SHIPPING", left + 26, cy + 225);
    ctx.textAlign = "right"; ctx.font = '700 26px "IBM Plex Mono", monospace';
    ctx.fillText("$0.00", left + w - 26, cy + 227);

    if ((opts.checkP || 0) > 0.02) {
      const cp = AE().dampedSpring(opts.checkP * 14, 14, 0.55);
      ctx.save();
      ctx.translate(cx + 52, cy + 268); ctx.rotate(-0.14);
      ctx.scale(1.35 - 0.35 * cp, 1.35 - 0.35 * cp); ctx.globalAlpha = AE().clamp01(opts.checkP * 4);
      ctx.strokeStyle = "#0B7A6E"; ctx.lineWidth = 3;
      roundRect(ctx, -84, -19, 168, 38, 3); ctx.stroke();
      ctx.fillStyle = "rgba(11,122,110,0.10)"; ctx.fill();
      ctx.fillStyle = "#0B7A6E"; ctx.font = '700 16px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
      ctx.fillText("✓ FREE SHIP OK", 0, 6);
      ctx.restore();
    }

    ctx.strokeStyle = "#D3CBB8"; ctx.setLineDash([6, 5]);
    ctx.beginPath(); ctx.moveTo(left + 22, cy + 286); ctx.lineTo(left + w - 22, cy + 286); ctx.stroke();
    ctx.setLineDash([]);

    ctx.textAlign = "left"; ctx.font = '700 19px "IBM Plex Mono", monospace'; ctx.fillStyle = "#161F30";
    ctx.fillText(opts.footerLabel || "CHECKOUT TOTAL", left + 26, cy + 332);
    ctx.textAlign = "right"; ctx.font = '700 30px "IBM Plex Mono", monospace';
    ctx.fillStyle = flipP > 0.2 ? "#C62828" : "#161F30";
    ctx.fillText(opts.footerVal || mugVal, left + w - 26, cy + 334);

    ctx.fillStyle = "#161F30";
    for (let i = 0; i < 34; i++) {
      const bw = AE().hash(i * 17 + 5) > 0.5 ? 4 : 2;
      ctx.fillRect(left + 44 + i * 8.2, cy + 360, bw, 34);
    }
    ctx.restore();
  }

  window.AEProps = Object.assign(window.AEProps || {}, {
    roundRect, drawPendulumTag, drawCeramicMug, drawThermalReceipt,
  });
})();
