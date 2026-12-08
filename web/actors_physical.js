/* v5.3 Tactile Physical Metaphor Actors & Live Editorial Red-Ink Annotations (<= 270 lines).
 * Actors: stacked_units (bills|coins|boxes|bars) | strip_sequence (invoice|polaroid|ledger_slip|ticket)
 * Overlay: drawInkAnnotation (circle|underline|strikethrough|bracket) for ink_annotate verb.
 */
(function () {
  "use strict";

  const AE = () => window.AECore;
  const P = () => window.AEProps;
  const MT = () => window.GrammarActors.drawMeasuredText;
  const T = () => window.GrammarTheme || (typeof require === "function" ? require("./theme.js") : null);
  const _beatStart = (stage, beatId) => (window.GrammarCinemaActors ? window.GrammarCinemaActors.beatStart(stage, beatId) : -1);
  const _toneCol = (tone, isSlate) => T().accentColor(tone === "warn" ? "brass" : tone, isSlate, true);

  function _drawBillUnit(ctx, cx, y, w, h, col) {
    const d = Math.round(h * 0.42);
    ctx.save();
    // Side edge (stacked cream paper pages)
    ctx.fillStyle = "#F4EFE2"; ctx.strokeStyle = "#161F30"; ctx.lineWidth = 1.6;
    ctx.fillRect(cx - w / 2, y - h, w, h); ctx.strokeRect(cx - w / 2, y - h, w, h);
    // Isometric top face (printed bill face)
    ctx.fillStyle = col;
    ctx.beginPath();
    ctx.moveTo(cx - w / 2, y - h); ctx.lineTo(cx - w / 2 + 10, y - h - d);
    ctx.lineTo(cx + w / 2 + 10, y - h - d); ctx.lineTo(cx + w / 2, y - h);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    // Right bevel
    ctx.fillStyle = "#DDD4BE";
    ctx.beginPath();
    ctx.moveTo(cx + w / 2, y - h); ctx.lineTo(cx + w / 2 + 10, y - h - d);
    ctx.lineTo(cx + w / 2 + 10, y - d); ctx.lineTo(cx + w / 2, y);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    // Center paper currency wrapper band
    ctx.fillStyle = "#F2C56B";
    ctx.fillRect(cx - 11, y - h, 22, h); ctx.strokeRect(cx - 11, y - h, 22, h);
    ctx.beginPath();
    ctx.moveTo(cx - 11, y - h); ctx.lineTo(cx - 1, y - h - d);
    ctx.lineTo(cx + 21, y - h - d); ctx.lineTo(cx + 11, y - h);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.restore();
  }

  function _drawCoinUnit(ctx, cx, y, w, h, col) {
    const rx = w * 0.48, ry = Math.max(7, h * 0.42);
    ctx.save();
    ctx.fillStyle = "#8C5E08"; ctx.strokeStyle = "#161F30"; ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.ellipse(cx, y - h * 0.35, rx, ry, 0, 0, Math.PI);
    ctx.lineTo(cx - rx, y - h);
    ctx.ellipse(cx, y - h, rx, ry, 0, Math.PI, 0, true);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = col;
    ctx.beginPath(); ctx.ellipse(cx, y - h, rx, ry, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.restore();
  }

  function _drawBoxUnit(ctx, cx, y, w, h, col) {
    const d = Math.round(h * 0.36);
    ctx.save();
    ctx.fillStyle = col; ctx.strokeStyle = "#161F30"; ctx.lineWidth = 1.6;
    ctx.fillRect(cx - w / 2, y - h, w, h); ctx.strokeRect(cx - w / 2, y - h, w, h);
    ctx.fillStyle = "#D4B07A";
    ctx.beginPath();
    ctx.moveTo(cx - w / 2, y - h); ctx.lineTo(cx - w / 2 + 12, y - h - d);
    ctx.lineTo(cx + w / 2 + 12, y - h - d); ctx.lineTo(cx + w / 2, y - h);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#9D7642";
    ctx.beginPath();
    ctx.moveTo(cx + w / 2, y - h); ctx.lineTo(cx + w / 2 + 12, y - h - d);
    ctx.lineTo(cx + w / 2 + 12, y - d); ctx.lineTo(cx + w / 2, y);
    ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#F4EFE2"; ctx.fillRect(cx - 12, y - h + 6, 24, 9);
    ctx.restore();
  }

  function drawStackedUnits(ctx, actor, rect, motion, isSlate, stage, frame) {
    const A = AE(), Pr = P(), text = MT();
    const cols = actor.columns || [];
    if (!cols.length) return;
    const kind = actor.unit_kind || "bills";
    const ink = isSlate ? "#F8F5EE" : "#161F30";
    const muted = isSlate ? "#B8C4D8" : "#4A566B";
    const maxUnits = Math.max(1, ...cols.map((c) => Number(c.units || 1)));

    ctx.save();
    if (actor.title) {
      text(ctx, actor.title, rect.cx, rect.y + 30, rect.w - 24, {
        font: '700 18px "IBM Plex Mono", monospace', color: muted, align: "center",
      });
    }
    const baseY = rect.y + rect.h - 54;
    const availH = rect.h - (actor.title ? 168 : 132);
    const colW = Math.floor((rect.w - 32) / cols.length);
    const unitW = Math.min(118, Math.max(76, Math.floor(colW * 0.62)));
    const unitH = Math.min(34, Math.max(20, Math.floor(availH / (maxUnits + 1.2))));
    const stackStep = Math.round(unitH * 0.92);
    const tops = [];

    const firstBid = stage?.beats?.[0]?.beat_id;
    cols.forEach((c, idx) => {
      const bStart = _beatStart(stage, c.enter_beat);
      const lead = c.enter_beat && c.enter_beat === firstBid ? 6 : 0;
      const colP = bStart >= 0
        ? A.clamp01((frame - bStart + lead - Number(c.delay_f || 0)) / 14)
        : A.clamp01(((motion.traceProg ?? 1) * cols.length - idx * 0.55) / 0.85);
      const cx = rect.x + 16 + Math.round(colW * (idx + 0.5));
      const nUnits = Math.max(1, Number(c.units || 1));
      const fillCol = c.accent === "loss" ? "#C62828" : c.accent === "gain" ? "#1C6B5A"
        : c.accent === "brass" ? "#C4912A" : kind === "boxes" ? "#B88E56" : "#256D5C";

      ctx.fillStyle = isSlate ? "rgba(6,12,24,0.40)" : "rgba(72,46,24,0.16)";
      ctx.beginPath(); ctx.ellipse(cx + 4, baseY + 5, unitW * 0.56 * Math.max(0.25, colP), 10, 0, 0, Math.PI * 2); ctx.fill();

      let topY = baseY;
      for (let u = 0; u < nUnits; u++) {
        const up = A.clamp01((colP * nUnits - u * 0.65) / 0.72);
        if (up <= 0.02) continue;
        const dropY = (1 - A.easeOutExpo(up)) * 46;
        const uy = baseY - u * stackStep - dropY;
        ctx.save(); ctx.globalAlpha *= A.clamp01(up * 2);
        if (kind === "coins") _drawCoinUnit(ctx, cx, uy, unitW, unitH, fillCol);
        else if (kind === "boxes") _drawBoxUnit(ctx, cx, uy, unitW, unitH, fillCol);
        else _drawBillUnit(ctx, cx, uy, unitW, unitH, fillCol);
        ctx.restore();
        topY = Math.min(topY, uy - unitH - 12);
      }
      tops.push([cx, topY, colP]);

      if (c.highlight && colP > 0.75) {
        const pulse = 0.5 + 0.5 * Math.sin(frame * 0.18);
        ctx.strokeStyle = `rgba(198,40,40,${(0.32 + 0.45 * pulse).toFixed(2)})`; ctx.lineWidth = 2.6;
        Pr.roundRect(ctx, cx - unitW / 2 - 10, topY - 4, unitW + 28, baseY - topY + 12, 6); ctx.stroke();
      }
      if (colP > 0.45) {
        text(ctx, c.display || "", cx, topY - 14, colW + 8, {
          font: '700 26px "IBM Plex Mono", monospace', color: c.accent === "loss" ? _toneCol("loss", isSlate) : ink, align: "center",
        });
        if (c.delta && colP > 0.7) {
          ctx.fillStyle = c.accent === "loss" ? "#C62828" : "#8C5E08";
          Pr.roundRect(ctx, cx - 48, topY - 68, 96, 28, 3); ctx.fill();
          text(ctx, c.delta, cx, topY - 48, 90, { font: '700 18px "IBM Plex Mono", monospace', color: "#FFF", align: "center" });
        }
      }
      text(ctx, c.label || "", cx, baseY + 36, colW - 4, {
        font: '700 22px "IBM Plex Mono", monospace', color: colP > 0.05 ? muted : "rgba(74,86,107,0.34)", align: "center",
      });
    });

    if (actor.show_trendline && tops.length >= 2) {
      const activeTops = tops.filter((t) => t[2] > 0.65);
      if (activeTops.length >= 2) {
        const trendCol = T().accentColor("brass", isSlate);
        ctx.strokeStyle = trendCol; ctx.lineWidth = 4.5; ctx.lineCap = "round";
        ctx.beginPath();
        activeTops.forEach(([x, y], i) => { const ty = y - 82; if (i === 0) ctx.moveTo(x, ty); else ctx.lineTo(x, ty); });
        ctx.stroke();
        const last = activeTops[activeTops.length - 1];
        ctx.fillStyle = trendCol;
        ctx.beginPath(); ctx.arc(last[0], last[1] - 82, 7, 0, Math.PI * 2); ctx.fill();
      }
    }
    ctx.restore();
  }

  function drawStripSequence(ctx, actor, rect, motion, isSlate, stage, frame) {
    const A = AE(), Pr = P(), text = MT();
    const cards = actor.cards || [];
    if (!cards.length) return;
    const muted = isSlate ? "#B8C4D8" : "#4A566B";
    const gap = 14;
    const cardW = Math.floor((rect.w - gap * (cards.length - 1) - 12) / cards.length);
    const topPad = actor.title ? 48 : 12, botPad = cards.some((c) => Boolean(c.footer)) ? 50 : 12;
    const cardH = Math.min(346, Math.max(150, rect.h - topPad - botPad));
    const cy = rect.y + topPad + Math.round((rect.h - topPad - botPad) / 2);
    const compact = cardH < 246;
    const tilts = [-0.028, 0.022, -0.018, 0.026];
    const firstBid = stage?.beats?.[0]?.beat_id;

    ctx.save();
    if (actor.title) {
      text(ctx, actor.title, rect.cx, rect.y + 30, rect.w - 20, { font: '700 22px "IBM Plex Mono", monospace', color: muted, align: "center" });
    }
    cards.forEach((c, idx) => {
      const bStart = _beatStart(stage, c.enter_beat);
      const lead = c.enter_beat && c.enter_beat === firstBid ? 6 : 0;
      const p = bStart >= 0
        ? A.clamp01((frame - bStart + lead - Number(c.delay_f || 0)) / 12)
        : A.clamp01(((motion.traceProg ?? 1) * cards.length - idx * 0.55) / 0.75);
      if (p <= 0.02) return;
      const cx = rect.x + 6 + idx * (cardW + gap) + Math.round(cardW / 2);
      const drop = (1 - A.easeOutExpo(p)) * 42;
      const col = _toneCol(c.tone || "ink", false);
      const wash = c.tone === "loss" ? "#FAF0EE" : c.tone === "warn" ? "#F8F2E4" : c.tone === "gain" ? "#EEF6F3" : "#FFFDF8";
      const barFrac = Math.max(0.20, Math.min(1.0, Number(c.meter ?? (1 - idx * 0.18))));

      ctx.save();
      ctx.globalAlpha *= A.clamp01(p * 1.8);
      ctx.fillStyle = isSlate ? "rgba(6,12,24,0.40)" : "rgba(72,46,24,0.16)";
      ctx.beginPath(); ctx.ellipse(cx + 3, cy + cardH / 2 + 10, cardW * 0.45, 9, 0, 0, Math.PI * 2); ctx.fill();

      ctx.translate(cx, cy - drop); ctx.rotate(tilts[idx % tilts.length]);
      ctx.fillStyle = wash; Pr.roundRect(ctx, -cardW / 2, -cardH / 2, cardW, cardH, 3); ctx.fill();
      ctx.strokeStyle = c.tone === "loss" ? "#C62828" : "rgba(22,31,48,0.28)";
      ctx.lineWidth = c.tone === "loss" ? 2.4 : 1.5; ctx.stroke();
      ctx.fillStyle = col; ctx.fillRect(-cardW / 2, -cardH / 2, cardW, 7);

      // 4 archival L-shaped corner registration crop marks
      const cm = 10, bx = cardW / 2 - 7, by = cardH / 2 - 7;
      ctx.strokeStyle = "rgba(22,31,48,0.34)"; ctx.lineWidth = 1.4;
      [[-bx, -by + 6, 1, 1], [bx, -by + 6, -1, 1], [-bx, by, 1, -1], [bx, by, -1, -1]].forEach(([x0, y0, sx, sy]) => {
        ctx.beginPath(); ctx.moveTo(x0, y0 + sy * cm); ctx.lineTo(x0, y0); ctx.lineTo(x0 + sx * cm, y0); ctx.stroke();
      });

      // Crosshatched archival valuation meter window
      const winW = cardW - 24, winH = compact ? Math.max(28, Math.round(cardH * 0.24)) : 82, winY = -cardH / 2 + (compact ? 38 : 52);
      ctx.fillStyle = "#EFE9DC"; ctx.fillRect(-winW / 2, winY, winW, winH);
      const fillH = Math.round((winH - 14) * barFrac), fy0 = winY + winH - fillH - 6;
      ctx.save();
      ctx.beginPath(); ctx.rect(-winW / 2 + 6, fy0, winW - 12, fillH); ctx.clip();
      ctx.fillStyle = col; ctx.fillRect(-winW / 2 + 6, fy0, winW - 12, fillH);
      ctx.strokeStyle = "rgba(255,253,248,0.28)"; ctx.lineWidth = 1.4;
      for (let d = -winW; d < winW + winH; d += 10) {
        ctx.beginPath(); ctx.moveTo(-winW / 2 + d, fy0 + fillH); ctx.lineTo(-winW / 2 + d + fillH, fy0); ctx.stroke();
      }
      ctx.restore();
      ctx.strokeStyle = "rgba(22,31,48,0.28)"; ctx.lineWidth = 1.2; ctx.strokeRect(-winW / 2, winY, winW, winH);

      text(ctx, c.top_tag || "", 0, -cardH / 2 + (compact ? 28 : 36), cardW - 22, { font: `700 ${compact ? 17 : 22}px "IBM Plex Mono", monospace`, color: "#344054", align: "center" });
      text(ctx, c.value || "", 0, winY + winH + (compact ? 32 : 46), cardW - 14, { font: `700 ${compact ? 26 : 32}px "IBM Plex Mono", monospace`, color: col, align: "center" });
      if (c.sublabel) text(ctx, c.sublabel, 0, winY + winH + (compact ? 56 : 78), cardW - 16, { font: `700 ${compact ? 16 : 20}px "IBM Plex Mono", monospace`, color: "#4A566B", align: "center" });
      if (c.stamp && p > 0.65) {
        ctx.save(); ctx.translate(0, cardH / 2 - (compact ? 20 : 30)); ctx.rotate(-0.06);
        ctx.strokeStyle = c.tone === "loss" ? "#C62828" : col; ctx.lineWidth = 2.2;
        Pr.roundRect(ctx, -(cardW - 22) / 2, compact ? -13 : -16, cardW - 22, compact ? 26 : 32, 2); ctx.stroke();
        text(ctx, c.stamp, 0, compact ? 5 : 6, cardW - 28, { font: `700 ${compact ? 15 : 18}px "IBM Plex Mono", monospace`, color: c.tone === "loss" ? "#C62828" : col, align: "center" });
        ctx.restore();
      }
      ctx.restore();

      text(ctx, c.footer || "", cx, cy + cardH / 2 + 38, cardW + 4, { font: '700 22px "IBM Plex Mono", monospace', color: muted, align: "center" });
    });
    ctx.restore();
  }

  function drawInkAnnotation(ctx, actor, rect, motion, isSlate) {
    const list = motion?.annotations;
    if (!Array.isArray(list) || !list.length || !rect) return;
    for (const item of list) {
      const spec = item.spec, prog = item.prog || 0;
      if (!spec || prog <= 0.02) continue;
      const style = spec.style || "circle";
      const col = spec.color || (isSlate ? "#FF6B57" : "#C62828");

      let tx = rect.cx, ty = rect.cy, tw = rect.w * 0.42, th = 42;
      if (actor.type === "receipt_card" && (typeof spec.target_row === "number" || spec.target_row === "footer")) {
        const { cardW, cx0, rowStep, cardH, cy0 } = window.GrammarActors.receiptCardLayout(actor, rect);
        if (spec.target_row === "footer") {
          ty = cy0 + cardH - 38; tx = cx0 + cardW * 0.835; tw = cardW * 0.28; th = 44;
        } else {
          ty = cy0 + 120 + spec.target_row * rowStep;
          tx = spec.side === "left" ? cx0 + cardW * 0.28 : spec.side === "full" ? rect.cx : cx0 + cardW * 0.84;
          tw = spec.side === "full" ? cardW * 0.86 : cardW * 0.26; th = 38;
        }
      }

      ctx.save();
      ctx.strokeStyle = col; ctx.lineWidth = 4.6; ctx.lineCap = "round"; ctx.lineJoin = "round";
      if (style === "ruled_box") {
        // Crisp Swiss clockwise-drawn ruled box (exhibit-b circleAt + social-media-video-agent ruled-box)
        const bx = tx - tw * 0.56, by = ty - th * 0.62, bw = tw * 1.12, bh = th * 1.24;
        const perim = 2 * (bw + bh);
        let rem = perim * Math.min(1, prog);
        const segs = [[bx, by, bx + bw, by], [bx + bw, by, bx + bw, by + bh], [bx + bw, by + bh, bx, by + bh], [bx, by + bh, bx, by]];
        ctx.lineWidth = 3.2; ctx.lineCap = "butt"; ctx.lineJoin = "miter";
        ctx.beginPath();
        for (const [x1, y1, x2, y2] of segs) {
          if (rem <= 0) break;
          const len = Math.hypot(x2 - x1, y2 - y1), f = Math.min(1, rem / len);
          ctx.moveTo(x1, y1); ctx.lineTo(x1 + (x2 - x1) * f, y1 + (y2 - y1) * f);
          rem -= len;
        }
        ctx.stroke();
      } else if (style === "redact") {
        // Archival black censor bar wiping left-to-right (exhibit-b strikeStyle('redact'))
        const rx = tx - tw * 0.54, ry = ty - th * 0.44, rw = tw * 1.08 * Math.min(1, prog), rh = th * 0.88;
        ctx.fillStyle = isSlate ? "#070B14" : "#161F30";
        ctx.fillRect(rx, ry, rw, rh);
      } else if (style === "burn") {
        // Narrator's match-burn: jagged mottled ash char, glowing ember strip & rising flakes (exhibit-b)
        const H = AE().hash, bx = tx - tw * 0.52, by = ty - th * 0.42, bw = tw * 1.04, bh = th * 0.84;
        const ex = bx + bw * Math.min(1, prog);
        ctx.fillStyle = isSlate ? "rgba(12,14,18,0.82)" : "rgba(38,35,33,0.74)";
        ctx.beginPath(); ctx.moveTo(bx, by); ctx.lineTo(ex, by);
        for (let s = 1; s <= 5; s++) ctx.lineTo(ex + (H(s * 17.3 + tw) - 0.5) * 9, by + (bh * s) / 6);
        ctx.lineTo(ex, by + bh); ctx.lineTo(bx, by + bh); ctx.closePath(); ctx.fill();
        for (let i = 0; i < 14; i++) {
          const sx = bx + H(i * 11.7 + 3) * Math.max(1, ex - bx - 4), sy = by + H(i * 23.1 + 7) * (bh - 4);
          ctx.fillStyle = i % 3 === 0 ? "rgba(130,124,116,0.52)" : "rgba(18,16,15,0.68)";
          ctx.fillRect(sx, sy, 2 + H(i * 5.9) * 5, 2 + H(i * 9.3) * 4);
        }
        if (prog < 0.98) {
          const eg = ctx.createRadialGradient(ex, ty, 2, ex, ty, 24);
          eg.addColorStop(0, "rgba(255,212,120,0.96)"); eg.addColorStop(0.45, "rgba(235,88,32,0.55)"); eg.addColorStop(1, "rgba(235,88,32,0)");
          ctx.fillStyle = eg; ctx.fillRect(ex - 24, ty - 26, 48, 52);
          for (let f = 0; f < 8; f++) {
            const lift = 6 + H(f * 31.1) * 24 * prog, fx = ex - 6 - H(f * 13.7) * 28;
            ctx.fillStyle = f < 3 ? "rgba(255,148,66,0.75)" : "rgba(92,86,80,0.62)";
            ctx.fillRect(fx, by - lift, 2.5, 2.5);
          }
        }
      } else if (style === "circle") {
        const endA = -Math.PI * 0.85 + prog * Math.PI * 2.18;
        ctx.beginPath();
        for (let i = 0; i <= 40; i++) {
          const t = i / 40;
          const a = -Math.PI * 0.85 + t * (endA + Math.PI * 0.85);
          const rx = (tw * 0.56) * (1 + 0.04 * Math.sin(a * 2));
          const ry = (th * 0.66) * (1 + 0.05 * Math.cos(a * 3));
          const px = tx + Math.cos(a) * rx, py = ty + Math.sin(a) * ry;
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }
        ctx.stroke();
      } else if (style === "strikethrough") {
        const x1 = tx - tw * 0.52, x2 = x1 + tw * 1.04 * prog;
        ctx.beginPath(); ctx.moveTo(x1, ty + 3); ctx.lineTo(x2, ty - 4); ctx.stroke();
        if (prog > 0.55) {
          const p2 = (prog - 0.55) / 0.45;
          ctx.lineWidth = 3.2;
          ctx.beginPath(); ctx.moveTo(x1 + 6, ty - 5); ctx.lineTo(x1 + 6 + (tw * 0.96) * p2, ty + 4); ctx.stroke();
        }
      } else {
        const x1 = tx - tw * 0.5, x2 = x1 + tw * prog;
        ctx.beginPath(); ctx.moveTo(x1, ty + th * 0.42); ctx.quadraticCurveTo(tx, ty + th * 0.54, x2, ty + th * 0.40); ctx.stroke();
      }
      ctx.restore();
    }
  }

  window.GrammarPhysicalActors = { drawStackedUnits, drawStripSequence, drawInkAnnotation };
})();
