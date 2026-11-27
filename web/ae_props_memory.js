/* Bespoke 2.5D Matte Editorial Props for ep002_memory_rewrite (Memory Reconsolidation).
 * Strictly <= 350 lines, zero glossy gradients, 100% deterministic, grounded contact shadows.
 */
(function () {
  "use strict";
  const AE = () => window.AECore;
  const P = () => window.AEProps;

  // 1. Matte 35mm Archival Film Reel with spinning spokes, brass hub & sprocketed celluloid tail
  function drawFilmReel(ctx, cx, cy, scale, rotRad) {
    const r = 112 * scale;
    ctx.save();
    ctx.translate(cx, cy);
    // Grounded tabletop contact + cast shadow
    ctx.fillStyle = "rgba(18,26,42,0.14)";
    ctx.beginPath(); ctx.ellipse(10 * scale, r + 14 * scale, r * 1.05, 16 * scale, 0, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "rgba(18,26,42,0.26)";
    ctx.beginPath(); ctx.ellipse(2 * scale, r + 6 * scale, r * 0.65, 8 * scale, 0, 0, Math.PI * 2); ctx.fill();

    // Unspooling matte celluloid film strip tail (right side, resting on tabletop)
    ctx.save();
    ctx.strokeStyle = "#1E2A42"; ctx.lineWidth = 24 * scale; ctx.lineCap = "butt";
    ctx.beginPath(); ctx.moveTo(0, r * 0.88); ctx.quadraticCurveTo(r * 0.85, r * 1.12, r * 1.65, r * 0.92); ctx.stroke();
    ctx.strokeStyle = "#F7F3EA"; ctx.lineWidth = 4 * scale; ctx.setLineDash([7 * scale, 9 * scale]);
    ctx.beginPath(); ctx.moveTo(6, r * 0.82); ctx.quadraticCurveTo(r * 0.85, r * 1.04, r * 1.62, r * 0.85); ctx.stroke();
    ctx.setLineDash([]); ctx.restore();

    // Outer matte Prussian-slate flange + archival brass inner rim
    ctx.rotate(rotRad);
    ctx.fillStyle = "#1C283E";
    ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#B5852A"; ctx.lineWidth = 4 * scale;
    ctx.beginPath(); ctx.arc(0, 0, r * 0.92, 0, Math.PI * 2); ctx.stroke();

    // Wound magnetic tape ring inside reel
    ctx.fillStyle = "#3A2C22";
    ctx.beginPath(); ctx.arc(0, 0, r * 0.78, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "rgba(216,178,94,0.22)"; ctx.lineWidth = 1.4;
    for (let k = 0.42; k <= 0.74; k += 0.08) {
      ctx.beginPath(); ctx.arc(0, 0, r * k, 0, Math.PI * 2); ctx.stroke();
    }

    // 3 architectural reel cutout windows showing warm drafting paper through the flange
    ctx.fillStyle = "#F3EDE0";
    for (let i = 0; i < 3; i++) {
      const a0 = i * ((Math.PI * 2) / 3) + 0.22;
      const a1 = a0 + 1.12;
      ctx.beginPath();
      ctx.arc(0, 0, r * 0.82, a0, a1);
      ctx.arc(0, 0, r * 0.36, a1, a0, true);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "#161F30"; ctx.lineWidth = 1.6; ctx.stroke();
    }

    // Matte 3-tone archival brass hub
    ctx.fillStyle = "#C99B3B"; ctx.beginPath(); ctx.arc(0, 0, r * 0.28, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#9A6D1C"; ctx.beginPath(); ctx.arc(0, 0, r * 0.28, -0.4, 1.8); ctx.lineTo(0, 0); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#161F30"; ctx.beginPath(); ctx.arc(0, 0, r * 0.09, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#161F30"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();
  }

  // 2. Matte Archival Library Index Card (FILE #1998) with ruled lines, crimson overwrite & barcode
  function drawArchivalCard(ctx, cx, topY, feedP, opts = {}) {
    const A = AE(), Pr = P();
    const w = opts.width || 396, h = opts.height || 412;
    const visH = Math.max(24, h * A.easeOutExpo(feedP));
    const x = cx - w / 2, y = topY;

    ctx.save();
    // Archival metal filing slot header
    ctx.fillStyle = "#161F30"; Pr.roundRect(ctx, x - 20, y - 16, w + 40, 22, 4); ctx.fill();
    ctx.fillStyle = "rgba(22,31,48,0.16)"; ctx.fillRect(x + 12, y + 12, w, visH);

    // Clip card body
    ctx.beginPath(); ctx.rect(x, y, w, visH); ctx.clip();
    ctx.fillStyle = "#FAF7EF"; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = "rgba(22,31,48,0.22)"; ctx.lineWidth = 1.5; ctx.strokeRect(x, y, w, h);

    // Classic library index card red top rule + pale slate horizontal lines
    ctx.fillStyle = "#C62828"; ctx.fillRect(x, y + 72, w, 2.5);
    ctx.strokeStyle = "rgba(42,74,116,0.16)"; ctx.lineWidth = 1;
    for (let ly = y + 114; ly < y + h - 76; ly += 36) {
      ctx.beginPath(); ctx.moveTo(x + 18, ly); ctx.lineTo(x + w - 18, ly); ctx.stroke();
    }

    // Header
    ctx.fillStyle = "#161F30"; ctx.font = '700 20px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
    ctx.fillText(opts.header || "HIPPOCAMPUS ARCHIVE #1998", cx, y + 36);
    ctx.fillStyle = "#5B6577"; ctx.font = '600 14px "IBM Plex Mono", monospace';
    ctx.fillText(opts.sub || "EPISODIC MEMORY  //  SYNAPTIC FILE", cx, y + 58);

    // Row 1: Mode (flips READ-ONLY -> OVERWRITE)
    ctx.textAlign = "left"; ctx.fillStyle = "#161F30"; ctx.font = '700 21px "IBM Plex Mono", monospace';
    ctx.fillText("ACCESS MODE", x + 24, y + 144);
    ctx.textAlign = "right";
    const isOver = (opts.flipP || 0) > 0.35;
    ctx.fillStyle = isOver ? "#C62828" : "#161F30";
    ctx.fillText(opts.modeVal || (isOver ? "OVERWRITE" : "READ-ONLY"), x + w - 24, y + 144);

    // Row 2: Highlighted status row
    if ((opts.hiP || 0) > 0.01) A.drawHighlighter(ctx, x + 20, y + 188, w - 40, 38, opts.hiP, "rgba(15,118,110,0.22)");
    ctx.textAlign = "left"; ctx.fillStyle = "#0F766E"; ctx.font = '700 21px "IBM Plex Mono", monospace';
    ctx.fillText("PLAYBACK LOCK", x + 24, y + 214);
    ctx.textAlign = "right"; ctx.fillText(opts.lockVal || "UNLOCKED", x + w - 24, y + 214);

    // Footer status
    ctx.strokeStyle = "rgba(22,31,48,0.24)"; ctx.setLineDash([5, 5]);
    ctx.beginPath(); ctx.moveTo(x + 22, y + 258); ctx.lineTo(x + w - 22, y + 258); ctx.stroke(); ctx.setLineDash([]);
    ctx.textAlign = "left"; ctx.fillStyle = "#161F30"; ctx.font = '700 20px "IBM Plex Mono", monospace';
    ctx.fillText(opts.footerLabel || "ORIGINAL FILE", x + 24, y + 300);
    ctx.textAlign = "right"; ctx.fillStyle = "#C62828"; ctx.font = '700 26px "IBM Plex Mono", monospace';
    ctx.fillText(opts.footerVal || "MODIFIED", x + w - 24, y + 300);

    // Archival barcode
    ctx.fillStyle = "#161F30";
    for (let i = 0; i < 36; i++) {
      const bw = 2 + Math.floor(A.hash(i * 19 + 5) * 4.5);
      ctx.fillRect(x + 48 + i * 8.2, y + 332, bw, 46);
    }
    ctx.restore();

    if ((opts.flipP || 0) > 0.25) {
      A.drawMarkerCircle(ctx, x + w - 88, y + 136, 78, 25, (opts.flipP - 0.25) / 0.75, "#C62828");
    }
  }

  // 3. Matte Archival Polaroid / Print Frame that visibly degrades across copy generations (0..3)
  function drawPolaroidGen(ctx, cx, baseY, genIdx, squash = 0) {
    const w = 132, h = 152;
    const tilts = [-0.03, 0.025, -0.055, 0.085];
    const skies = ["#DCE6EE", "#E3E1D8", "#E6D8C8", "#E8CCC4"];
    const hills = ["#2F4563", "#4E586B", "#7A5B56", "#A44642"];
    const suns = ["#D49B42", "#C9853B", "#C65A38", "#C62828"];
    const labels = ["GEN 1 · RAW", "GEN 2 · EDIT", "GEN 5 · DRIFT", "GEN 10 · COPY"];
    const sx = 1 + squash * 0.14, sy = 1 - squash * 0.14;

    ctx.save();
    ctx.translate(cx, baseY);
    // Grounded shadow on tabletop
    ctx.fillStyle = "rgba(18,26,42,0.16)";
    ctx.beginPath(); ctx.ellipse(4, 6, w * 0.52, 9, 0, 0, Math.PI * 2); ctx.fill();

    ctx.rotate(tilts[genIdx] || 0);
    ctx.scale(sx, sy);
    ctx.fillStyle = "#FAF7F0"; ctx.fillRect(-w / 2, -h, w, h);
    ctx.strokeStyle = "rgba(22,31,48,0.28)"; ctx.lineWidth = 1.6; ctx.strokeRect(-w / 2, -h, w, h);

    // Inner matte landscape print (degrading/shifting hue + scan lines by generation)
    const ix = -w / 2 + 10, iy = -h + 10, iw = w - 20, ih = 104;
    ctx.fillStyle = skies[genIdx]; ctx.fillRect(ix, iy, iw, ih);
    ctx.fillStyle = suns[genIdx];
    ctx.beginPath(); ctx.arc(ix + 28 + genIdx * 16, iy + 30 + genIdx * 6, 15 - genIdx * 1.4, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = hills[genIdx];
    ctx.beginPath();
    ctx.moveTo(ix, iy + ih); ctx.lineTo(ix, iy + 64 + genIdx * 4);
    ctx.lineTo(ix + 46 - genIdx * 6, iy + 40 + genIdx * 7);
    ctx.lineTo(ix + 84, iy + 58 + genIdx * 3);
    ctx.lineTo(ix + iw, iy + 46 + genIdx * 8); ctx.lineTo(ix + iw, iy + ih);
    ctx.closePath(); ctx.fill();

    // Photocopy drift artifacts on later generations
    if (genIdx >= 2) {
      ctx.strokeStyle = "rgba(198,40,40,0.45)"; ctx.lineWidth = 1.4;
      for (let k = 0; k < genIdx + 1; k++) {
        ctx.beginPath(); ctx.moveTo(ix, iy + 22 + k * 24); ctx.lineTo(ix + iw, iy + 22 + k * 24); ctx.stroke();
      }
    }
    ctx.strokeStyle = "rgba(22,31,48,0.25)"; ctx.lineWidth = 1; ctx.strokeRect(ix, iy, iw, ih);

    // Handwritten-mono Polaroid footer
    ctx.fillStyle = genIdx === 3 ? "#C62828" : "#434E63";
    ctx.font = '700 13px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
    ctx.fillText(labels[genIdx], 0, -14);
    ctx.restore();
  }

  // 4. Magnified Anatomical Print of Synaptic Reconsolidation Cleft (6-Hour Edit Window)
  function drawSynapseBridge(ctx, cx, cy, openP, frame) {
    const A = AE();
    const gap = A.lerp(18, 66, A.dampedSpring(openP * 18, 16, 0.56));
    ctx.save();
    ctx.translate(cx, cy);

    // Left Axon Terminal (matte Prussian slate gouache + fine ink outline)
    const drawBulb = (dir, fillMain, fillLit) => {
      ctx.save(); ctx.scale(dir, 1);
      ctx.fillStyle = fillMain;
      ctx.beginPath();
      ctx.moveTo(-210, -24); ctx.bezierCurveTo(-130, -24, -105, -74, -gap / 2, -62);
      ctx.quadraticCurveTo(-gap / 2 + 16, 0, -gap / 2, 62);
      ctx.bezierCurveTo(-105, 74, -130, 24, -210, 24);
      ctx.closePath(); ctx.fill();
      // Lit upper facet
      ctx.fillStyle = fillLit;
      ctx.beginPath();
      ctx.moveTo(-210, -24); ctx.bezierCurveTo(-130, -24, -105, -74, -gap / 2, -62);
      ctx.lineTo(-gap / 2 - 12, -16); ctx.lineTo(-210, -6); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "#161F30"; ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.moveTo(-210, -24); ctx.bezierCurveTo(-130, -24, -105, -74, -gap / 2, -62);
      ctx.quadraticCurveTo(-gap / 2 + 16, 0, -gap / 2, 62);
      ctx.bezierCurveTo(-105, 74, -130, 24, -210, 24);
      ctx.stroke();
      ctx.restore();
    };
    drawBulb(1, "#1E2A42", "#2C3D5E");
    drawBulb(-1, "#9A6D1C", "#C99B3B");

    // Neurotransmitter rewrite pulses crossing the open cleft
    for (let i = 0; i < 6; i++) {
      const t = ((frame * 0.045 + i / 6) % 1);
      const px = A.lerp(-gap * 0.36, gap * 0.36, t);
      const py = (i - 2.5) * 18 + Math.sin(frame * 0.14 + i) * 4;
      ctx.fillStyle = i % 2 === 0 ? "#C62828" : "#F2C56B";
      ctx.beginPath(); ctx.arc(px, py, 4.5, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }

  // 5. Matte Archival Brass Balance Scale comparing Heavy Stone Archive vs Adaptive Compass
  function drawMemoryScale(ctx, cx, cy, tiltRad, leftDropP, rightDropP, deltaP = 0) {
    const A = AE(), Pr = P();
    ctx.save(); ctx.translate(cx, cy);
    ctx.fillStyle = "rgba(18,26,42,0.16)"; ctx.beginPath(); ctx.ellipse(0, 164, 152, 18, 0, 0, Math.PI * 2); ctx.fill();

    // Matte stepped brass plinth & column
    const plinth = (x, y, w, h) => {
      ctx.fillStyle = "#B5852A"; Pr.roundRect(ctx, x, y, w, h, 3); ctx.fill();
      ctx.fillStyle = "#D4AC56"; ctx.fillRect(x + 2, y + 2, w * 0.32, h - 4);
      ctx.fillStyle = "#7C5612"; ctx.fillRect(x + w * 0.68, y + 2, w * 0.30, h - 4);
      ctx.strokeStyle = "#161F30"; ctx.lineWidth = 1.8; Pr.roundRect(ctx, x, y, w, h, 3); ctx.stroke();
    };
    plinth(-112, 134, 224, 28); plinth(-74, 114, 148, 22); plinth(-10, -90, 20, 206);

    // Beam
    ctx.save(); ctx.translate(0, -82); ctx.rotate(tiltRad);
    ctx.fillStyle = "#B5852A"; ctx.beginPath(); ctx.moveTo(-188, -5); ctx.lineTo(188, -5); ctx.lineTo(184, 7); ctx.lineTo(-184, 7); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#D4AC56"; ctx.fillRect(-186, -5, 372, 4);
    ctx.strokeStyle = "#161F30"; ctx.lineWidth = 1.6; ctx.strokeRect(-186, -5, 372, 11);
    ctx.fillStyle = "#161F30"; ctx.beginPath(); ctx.moveTo(-7, -6); ctx.lineTo(7, -6); ctx.lineTo(0, -50); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#D4AC56"; ctx.beginPath(); ctx.arc(0, 0, 14, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "#161F30"; ctx.lineWidth = 2; ctx.stroke();
    ctx.fillStyle = "#161F30"; ctx.beginPath(); ctx.arc(0, 0, 5, 0, Math.PI * 2); ctx.fill();
    ctx.restore();

    const arm = 182;
    const lx = -arm * Math.cos(tiltRad), ly = -82 - arm * Math.sin(tiltRad);
    const rx = arm * Math.cos(tiltRad), ry = -82 + arm * Math.sin(tiltRad);

    const drawPan = (px, py, cargoFn) => {
      ctx.strokeStyle = "#5B4318"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px - 62, py + 98); ctx.moveTo(px, py); ctx.lineTo(px + 62, py + 98); ctx.moveTo(px, py); ctx.lineTo(px, py + 100); ctx.stroke();
      cargoFn(px, py + 98);
      ctx.fillStyle = "#B5852A"; ctx.beginPath(); ctx.moveTo(px - 74, py + 98); ctx.quadraticCurveTo(px, py + 122, px + 74, py + 98); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "#161F30"; ctx.lineWidth = 1.6; ctx.stroke();
    };

    // Left pan: heavy stacked stone archive slabs (sits LOWER)
    drawPan(lx, ly, (px, py) => {
      if (leftDropP <= 0.01) return;
      const dy = (1 - A.dampedSpring(leftDropP * 18, 16, 0.56)) * -200;
      ctx.save(); ctx.translate(px, py + dy);
      for (let i = 0; i < 3; i++) {
        ctx.fillStyle = i % 2 === 0 ? "#2E3B52" : "#44526A";
        Pr.roundRect(ctx, -46, -20 - i * 20, 92, 18, 2); ctx.fill();
        ctx.strokeStyle = "#161F30"; ctx.lineWidth = 1.5; ctx.stroke();
      }
      ctx.restore();
    });

    // Right pan: matte emerald-and-brass navigational compass (sits HIGHER / ADAPTIVE)
    drawPan(rx, ry, (px, py) => {
      if (rightDropP <= 0.01) return;
      const dy = (1 - A.dampedSpring(rightDropP * 18, 16, 0.56)) * -200;
      ctx.save(); ctx.translate(px, py - 34 + dy);
      ctx.fillStyle = "#0F766E"; ctx.beginPath(); ctx.arc(0, 0, 32, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#FAF7F0"; ctx.beginPath(); ctx.arc(0, 0, 24, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#161F30"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, 32, 0, Math.PI * 2); ctx.stroke();
      ctx.rotate(-0.55);
      ctx.fillStyle = "#C62828"; ctx.beginPath(); ctx.moveTo(0, -19); ctx.lineTo(5, 0); ctx.lineTo(-5, 0); ctx.closePath(); ctx.fill();
      ctx.fillStyle = "#161F30"; ctx.beginPath(); ctx.moveTo(0, 19); ctx.lineTo(5, 0); ctx.lineTo(-5, 0); ctx.closePath(); ctx.fill();
      ctx.restore();
    });

    if (deltaP > 0.02) {
      const t = A.easeOutExpo(deltaP), yL = ly + 106, yR = ry + 106, xBr = rx + 96;
      ctx.save(); ctx.globalAlpha = t;
      ctx.strokeStyle = "#0F766E"; ctx.lineWidth = 2; ctx.setLineDash([6, 5]);
      ctx.beginPath(); ctx.moveTo(lx + 78, yL); ctx.lineTo(xBr, yL); ctx.stroke(); ctx.setLineDash([]);
      ctx.beginPath(); ctx.moveTo(xBr - 10, yR); ctx.lineTo(xBr, yR); ctx.lineTo(xBr, A.lerp(yR, yL, t)); ctx.stroke();
      ctx.fillStyle = "#0F766E"; Pr.roundRect(ctx, xBr - 54, yR - 36, 114, 28, 3); ctx.fill();
      ctx.fillStyle = "#FFFFFF"; ctx.font = '700 15px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
      ctx.fillText("ADAPTIVE", xBr + 3, yR - 17);
      ctx.restore();
    }
    ctx.restore();
  }

  // 6. Pendulum Archival Specimen Tag ("READ-ONLY?" / "FILE #1998")
  function drawArchiveTag(ctx, ax, ay, angleRad, scale = 1.0) {
    ctx.save(); ctx.translate(ax, ay); ctx.rotate(angleRad); ctx.scale(scale, scale);
    ctx.strokeStyle = "#8C5E08"; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, 148); ctx.stroke();
    ctx.save(); ctx.translate(0, 148);
    ctx.fillStyle = "rgba(18,26,42,0.16)";
    ctx.beginPath(); ctx.moveTo(-104, 34); ctx.lineTo(0, -4); ctx.lineTo(104, 34); ctx.lineTo(104, 152); ctx.lineTo(-104, 152); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#1E2A42";
    ctx.beginPath(); ctx.moveTo(-110, 26); ctx.lineTo(0, -12); ctx.lineTo(110, 26); ctx.lineTo(110, 144); ctx.lineTo(-110, 144); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = "rgba(242,197,107,0.5)"; ctx.lineWidth = 2; ctx.setLineDash([7, 5]); ctx.strokeRect(-92, 34, 184, 96); ctx.setLineDash([]);
    ctx.fillStyle = "#F2C56B"; ctx.beginPath(); ctx.arc(0, 12, 13, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#F7F3EA"; ctx.beginPath(); ctx.arc(0, 12, 6, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#FFFFFF"; ctx.font = '700 32px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
    ctx.fillText("FILE #98", 0, 84);
    ctx.fillStyle = "#F2C56B"; ctx.font = '700 15px "IBM Plex Mono", monospace';
    ctx.fillText("READ-ONLY?", 0, 114);
    ctx.restore(); ctx.restore();
  }

  window.AEMemoryProps = { drawFilmReel, drawArchivalCard, drawPolaroidGen, drawSynapseBridge, drawMemoryScale, drawArchiveTag };
})();
