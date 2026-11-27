/* v4 Articulated Desk Props — Swinging Tag, Ceramic Mug + Steam, Thermal Receipt (<= 260 lines). */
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

    ctx.strokeStyle = "#8C5E08";
    ctx.lineWidth = 3.5;
    ctx.beginPath(); ctx.moveTo(0, -140); ctx.lineTo(0, 14); ctx.stroke();

    ctx.save();
    ctx.shadowColor = "rgba(22,31,48,0.22)";
    ctx.shadowBlur = 24;
    ctx.shadowOffsetY = 12;
    ctx.fillStyle = "#0B7A6E";
    ctx.beginPath();
    ctx.moveTo(-110, 44); ctx.lineTo(-42, 0); ctx.lineTo(42, 0); ctx.lineTo(110, 44);
    ctx.lineTo(110, 178); ctx.lineTo(-110, 178); ctx.closePath();
    ctx.fill();
    ctx.restore();

    ctx.fillStyle = "#F2C56B";
    ctx.beginPath(); ctx.arc(0, 26, 13, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#F7F3EA";
    ctx.beginPath(); ctx.arc(0, 26, 6.5, 0, Math.PI * 2); ctx.fill();

    ctx.strokeStyle = "rgba(255,255,255,0.38)";
    ctx.lineWidth = 2;
    ctx.setLineDash([6, 5]);
    roundRect(ctx, -94, 52, 188, 110, 6);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.fillStyle = "#FFFFFF";
    ctx.textAlign = "center";
    ctx.font = '700 46px "IBM Plex Mono", monospace';
    ctx.fillText("$0.00", 0, 114);
    ctx.font = '600 17px "IBM Plex Mono", monospace';
    ctx.fillStyle = "#D4F5EE";
    ctx.fillText("2-DAY SHIPPING", 0, 146);
    ctx.restore();
  }

  function drawCeramicMug(ctx, cx, cy, scale, tiltRad, frame) {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(tiltRad);
    ctx.scale(scale, scale);

    // Grounded two-layer contact + soft directional studio cast shadow
    ctx.fillStyle = "rgba(22,31,48,0.18)";
    ctx.beginPath(); ctx.ellipse(4, 95, 76, 15, 0, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "rgba(22,31,48,0.09)";
    ctx.beginPath(); ctx.ellipse(42, 99, 106, 22, -0.04, 0, Math.PI * 2); ctx.fill();

    // Subtle rising ink-line steam wisps
    ctx.save();
    ctx.strokeStyle = "rgba(22,31,48,0.18)";
    ctx.lineWidth = 2.6;
    ctx.lineCap = "round";
    for (let i = 0; i < 3; i++) {
      const sx = -24 + i * 24;
      const ph = frame * 0.08 + i * 1.9;
      ctx.beginPath();
      ctx.moveTo(sx, -98);
      ctx.bezierCurveTo(sx + Math.sin(ph) * 12, -126, sx - Math.cos(ph) * 12, -150, sx + Math.sin(ph + 1) * 9, -176);
      ctx.stroke();
    }
    ctx.restore();

    // Matte ceramic handle (ink outline + warm clay fill, zero plastic gloss)
    ctx.strokeStyle = "#9D4228";
    ctx.lineWidth = 21;
    ctx.lineCap = "round";
    ctx.beginPath(); ctx.arc(72, 2, 41, -Math.PI * 0.45, Math.PI * 0.45); ctx.stroke();
    ctx.strokeStyle = "#C65D3B";
    ctx.lineWidth = 13;
    ctx.beginPath(); ctx.arc(71, 2, 41, -Math.PI * 0.43, Math.PI * 0.43); ctx.stroke();

    // Matte 3-tone New Yorker terracotta body (sunlit left plane, mid clay, shaded right flank)
    ctx.save();
    roundRect(ctx, -74, -84, 148, 178, 20);
    ctx.clip();
    ctx.fillStyle = "#C96342"; ctx.fillRect(-74, -84, 148, 178);
    ctx.fillStyle = "#D87A59"; ctx.fillRect(-74, -84, 48, 134);
    ctx.fillStyle = "#A3452A"; ctx.fillRect(36, -84, 38, 134);
    // Delicate printmaking ink crosshatch along shaded right flank
    ctx.strokeStyle = "rgba(22,31,48,0.16)"; ctx.lineWidth = 1.3;
    for (let hy = -68; hy < 46; hy += 9) {
      ctx.beginPath(); ctx.moveTo(42, hy); ctx.lineTo(72, hy + 6); ctx.stroke();
    }
    // Raw unglazed stoneware base dip (2-tone matte)
    ctx.fillStyle = "#EFE6D6"; ctx.fillRect(-74, 48, 148, 48);
    ctx.fillStyle = "#D7CCB8"; ctx.fillRect(34, 48, 40, 48);
    ctx.strokeStyle = "rgba(22,31,48,0.18)"; ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.moveTo(-74, 48); ctx.lineTo(74, 48); ctx.stroke();
    ctx.restore();

    // Fine editorial ink contour around mug silhouette
    ctx.strokeStyle = "rgba(22,31,48,0.34)"; ctx.lineWidth = 2;
    roundRect(ctx, -74, -84, 148, 178, 20); ctx.stroke();

    // Matte stoneware rim & deep espresso interior
    ctx.fillStyle = "#E19172";
    ctx.beginPath(); ctx.ellipse(0, -82, 74, 19, 0, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "rgba(22,31,48,0.32)"; ctx.lineWidth = 1.6; ctx.stroke();
    ctx.fillStyle = "#48261B";
    ctx.beginPath(); ctx.ellipse(0, -81, 61, 13, 0, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }

  function drawThermalReceipt(ctx, cx, topY, feedP, opts = {}) {
    const t = AE().easeOutExpo(feedP);
    const w = opts.width || 370;
    const maxH = opts.height || 430;
    const curH = Math.max(18, maxH * t);
    const left = cx - w / 2;

    ctx.save();
    const slotG = ctx.createLinearGradient(left - 24, topY - 18, left - 24, topY + 14);
    slotG.addColorStop(0, "#2B3A57"); slotG.addColorStop(0.5, "#161F30"); slotG.addColorStop(1, "#0E1420");
    ctx.fillStyle = slotG;
    roundRect(ctx, left - 24, topY - 18, w + 48, 30, 8); ctx.fill();
    ctx.fillStyle = "#080C14";
    roundRect(ctx, left - 8, topY - 2, w + 16, 8, 3); ctx.fill();
    ctx.restore();

    ctx.save();
    ctx.beginPath();
    ctx.rect(left - 30, topY + 4, w + 60, curH + 60);
    ctx.clip();

    // Hard Vox cutout shadow + serrated zig-zag bottom
    ctx.fillStyle = "rgba(22,31,48,0.14)";
    ctx.fillRect(left + 10, topY + 12, w, curH - 8);
    ctx.save();
    ctx.shadowColor = "rgba(22,31,48,0.16)";
    ctx.shadowBlur = 22;
    ctx.shadowOffsetY = 12;
    ctx.fillStyle = "#FFFDFA";
    ctx.beginPath();
    ctx.moveTo(left, topY + 4); ctx.lineTo(left + w, topY + 4); ctx.lineTo(left + w, topY + curH);
    const teeth = 16, tw = w / teeth;
    for (let i = teeth - 1; i >= 0; i--) {
      ctx.lineTo(left + i * tw + tw * 0.5, topY + curH - 10);
      ctx.lineTo(left + i * tw, topY + curH);
    }
    ctx.closePath(); ctx.fill();
    ctx.restore();

    ctx.strokeStyle = "rgba(22,31,48,0.18)";
    ctx.lineWidth = 1.6;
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

    const mugVal = opts.mugPrice || "$14.00";
    const flipP = opts.flipP || 0;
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
    if (flipP > 0.35) {
      AE().drawMarkerCircle(ctx, left + w - 76, cy + 143, 66, 26, (flipP - 0.35) / 0.65, "#C62828");
    }

    ctx.textAlign = "left"; ctx.font = '600 19px "IBM Plex Mono", monospace'; ctx.fillStyle = "#0B7A6E";
    ctx.fillText("2-DAY SHIPPING", left + 26, cy + 225);
    ctx.textAlign = "right"; ctx.font = '700 26px "IBM Plex Mono", monospace';
    ctx.fillText("$0.00", left + w - 26, cy + 227);

    // Secondary B02 payoff: emerald "FREE VERIFIED" stamp pops onto receipt
    if ((opts.checkP || 0) > 0.02) {
      const cp = AE().dampedSpring(opts.checkP * 14, 14, 0.55);
      ctx.save();
      ctx.translate(cx + 52, cy + 268);
      ctx.rotate(-0.14);
      ctx.scale(1.35 - 0.35 * cp, 1.35 - 0.35 * cp);
      ctx.globalAlpha = AE().clamp01(opts.checkP * 4);
      ctx.strokeStyle = "#0B7A6E"; ctx.lineWidth = 3;
      roundRect(ctx, -84, -19, 168, 38, 5); ctx.stroke();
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
    roundRect,
    drawPendulumTag,
    drawCeramicMug,
    drawThermalReceipt,
  });
})();
