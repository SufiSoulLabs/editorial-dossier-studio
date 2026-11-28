/* v5.3 Tactile Physical Metaphor Actors & Live Editorial Red-Ink Annotations (<= 270 lines).
 * Actors: stacked_units (bills|coins|boxes|bars) | strip_sequence (invoice|polaroid|ledger_slip|ticket)
 * Overlay: drawInkAnnotation (circle|underline|strikethrough|bracket) for ink_annotate verb.
 */
(function () {
  "use strict";

  const AE = () => window.AECore;
  const P = () => window.AEProps;
  const MT = () => window.GrammarActors.drawMeasuredText;

  function _beatStart(stage, beatId) {
    if (!beatId || !stage?.beats) return -1;
    const b = stage.beats.find((x) => x.beat_id === beatId);
    return b ? b.start_frame : -1;
  }

  function _toneCol(tone, isSlate) {
    if (tone === "loss") return isSlate ? "#FF6B57" : "#C62828";
    if (tone === "gain") return isSlate ? "#3AD2BE" : "#0B7A6E";
    if (tone === "warn" || tone === "brass") return isSlate ? "#F2C56B" : "#9E6D12";
    return isSlate ? "#E8EEF8" : "#161F30";
  }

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

    cols.forEach((c, idx) => {
      const bStart = _beatStart(stage, c.enter_beat);
      const colP = bStart >= 0
        ? A.clamp01((frame - bStart - Number(c.delay_f || 0)) / 14)
        : A.clamp01(((motion.traceProg ?? 1) * cols.length - idx * 0.55) / 0.85);
      const cx = rect.x + 16 + Math.round(colW * (idx + 0.5));
      const nUnits = Math.max(1, Number(c.units || 1));
      const fillCol = c.accent === "loss" ? "#C62828" : c.accent === "gain" ? "#1C6B5A"
        : c.accent === "brass" ? "#C4912A" : kind === "boxes" ? "#B88E56" : "#256D5C";

      // Soft cast shadow on tabletop
      ctx.fillStyle = isSlate ? "rgba(0,0,0,0.34)" : "rgba(22,31,48,0.14)";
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
        ctx.strokeStyle = `rgba(198,40,40,${(0.32 + 0.45 * pulse).toFixed(2)})`;
        ctx.lineWidth = 2.6;
        Pr.roundRect(ctx, cx - unitW / 2 - 10, topY - 4, unitW + 28, baseY - topY + 12, 6);
        ctx.stroke();
      }
      if (colP > 0.45) {
        text(ctx, c.display || "", cx, topY - 14, colW + 8, {
          font: '700 24px "IBM Plex Mono", monospace', color: c.accent === "loss" ? _toneCol("loss", isSlate) : ink, align: "center",
        });
        if (c.delta && colP > 0.7) {
          ctx.fillStyle = c.accent === "loss" ? "#C62828" : "#8C5E08";
          Pr.roundRect(ctx, cx - 42, topY - 64, 84, 24, 3); ctx.fill();
          text(ctx, c.delta, cx, topY - 47, 80, { font: '700 14px "IBM Plex Mono", monospace', color: "#FFF", align: "center" });
        }
      }
      text(ctx, c.label || "", cx, baseY + 32, colW - 4, {
        font: '700 16px "IBM Plex Mono", monospace', color: colP > 0.05 ? muted : "rgba(74,86,107,0.34)", align: "center",
      });
    });

    if (actor.show_trendline && tops.length >= 2) {
      const activeTops = tops.filter((t) => t[2] > 0.65);
      if (activeTops.length >= 2) {
        ctx.strokeStyle = isSlate ? "#F2C56B" : "#9E6D12"; ctx.lineWidth = 4.5; ctx.lineCap = "round";
        ctx.beginPath();
        activeTops.forEach(([x, y], i) => { const ty = y - 78; if (i === 0) ctx.moveTo(x, ty); else ctx.lineTo(x, ty); });
        ctx.stroke();
        const last = activeTops[activeTops.length - 1];
        ctx.fillStyle = isSlate ? "#F2C56B" : "#9E6D12";
        ctx.beginPath(); ctx.arc(last[0], last[1] - 78, 7, 0, Math.PI * 2); ctx.fill();
      }
    }
    ctx.restore();
  }

  function drawStripSequence(ctx, actor, rect, motion, isSlate, stage, frame) {
    const A = AE(), Pr = P(), text = MT();
    const cards = actor.cards || [];
    if (!cards.length) return;
    const muted = isSlate ? "#B8C4D8" : "#4A566B";
    const gap = 16;
    const cardW = Math.floor((rect.w - gap * (cards.length - 1) - 16) / cards.length);
    const cardH = Math.min(288, Math.max(210, rect.h - 140));
    const cy = rect.cy + 14;
    const tilts = [-0.032, 0.024, -0.020, 0.030];

    ctx.save();
    if (actor.title) {
      text(ctx, actor.title, rect.cx, rect.y + 34, rect.w - 24, {
        font: '700 18px "IBM Plex Mono", monospace', color: muted, align: "center",
      });
    }
    cards.forEach((c, idx) => {
      const bStart = _beatStart(stage, c.enter_beat);
      const p = bStart >= 0
        ? A.clamp01((frame - bStart - Number(c.delay_f || 0)) / 12)
        : A.clamp01(((motion.traceProg ?? 1) * cards.length - idx * 0.55) / 0.75);
      if (p <= 0.02) return;
      const cx = rect.x + 8 + idx * (cardW + gap) + Math.round(cardW / 2);
      const drop = (1 - A.easeOutExpo(p)) * 42;
      const col = _toneCol(c.tone || "ink", false);
      const wash = c.tone === "loss" ? "#F9ECEA" : c.tone === "warn" ? "#F7F1E2" : c.tone === "gain" ? "#ECF5F2" : "#FFFDF8";
      const barFrac = Math.max(0.18, Math.min(1.0, Number(c.meter ?? (1 - idx * 0.18))));

      ctx.save();
      ctx.globalAlpha *= A.clamp01(p * 1.8);
      ctx.fillStyle = isSlate ? "rgba(0,0,0,0.34)" : "rgba(22,31,48,0.13)";
      ctx.beginPath(); ctx.ellipse(cx + 3, cy + cardH / 2 + 12, cardW * 0.45, 9, 0, 0, Math.PI * 2); ctx.fill();

      ctx.translate(cx, cy - drop);
      ctx.rotate(tilts[idx % tilts.length]);
      ctx.fillStyle = wash; Pr.roundRect(ctx, -cardW / 2, -cardH / 2, cardW, cardH, 3); ctx.fill();
      ctx.strokeStyle = c.tone === "loss" ? "#C62828" : "rgba(22,31,48,0.24)";
      ctx.lineWidth = c.tone === "loss" ? 2.2 : 1.4; ctx.stroke();
      ctx.fillStyle = col; ctx.fillRect(-cardW / 2, -cardH / 2, cardW, 6);

      // Mini illustrative bar window inside each desk slip
      const winW = cardW - 24, winH = 74, winY = -cardH / 2 + 46;
      ctx.fillStyle = "#EFE9DC"; ctx.fillRect(-winW / 2, winY, winW, winH);
      ctx.fillStyle = col; ctx.fillRect(-winW / 2 + 8, winY + winH - Math.round((winH - 14) * barFrac) - 6, winW - 16, Math.round((winH - 14) * barFrac));
      ctx.strokeStyle = "rgba(22,31,48,0.22)"; ctx.lineWidth = 1; ctx.strokeRect(-winW / 2, winY, winW, winH);

      text(ctx, c.top_tag || "", 0, -cardH / 2 + 30, cardW - 16, {
        font: '700 13px "IBM Plex Mono", monospace', color: "#4A566B", align: "center", skipAudit: true,
      });
      text(ctx, c.value || "", 0, winY + winH + 46, cardW - 14, {
        font: '700 28px "IBM Plex Mono", monospace', color: col, align: "center", skipAudit: true,
      });
      if (c.sublabel) {
        text(ctx, c.sublabel, 0, winY + winH + 74, cardW - 14, {
          font: '700 13px "IBM Plex Mono", monospace', color: "#4A566B", align: "center", skipAudit: true,
        });
      }
      if (c.stamp && p > 0.72) {
        ctx.save(); ctx.translate(0, cardH / 2 - 26); ctx.rotate(-0.07);
        ctx.strokeStyle = "#C62828"; ctx.lineWidth = 2;
        Pr.roundRect(ctx, -(cardW - 24) / 2, -13, cardW - 24, 26, 2); ctx.stroke();
        text(ctx, c.stamp, 0, 5, cardW - 30, { font: '700 13px "IBM Plex Mono", monospace', color: "#C62828", align: "center", skipAudit: true });
        ctx.restore();
      }
      ctx.restore();

      text(ctx, c.footer || "", cx, cy + cardH / 2 + 38, cardW + 4, {
        font: '700 15px "IBM Plex Mono", monospace', color: muted, align: "center",
      });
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
        const rows = actor.rows || [];
        const cardW = Math.min(rect.w, 600), cx0 = rect.cx - Math.round(cardW / 2);
        const cardH = Math.min(rect.h, Math.max(300, 126 + rows.length * 58 + 92));
        const cy0 = rect.y + Math.round((rect.h - cardH) / 2);
        if (spec.target_row === "footer") {
          ty = cy0 + cardH - 38; tx = cx0 + cardW * 0.835; tw = cardW * 0.28; th = 44;
        } else {
          ty = cy0 + 120 + spec.target_row * 58;
          tx = spec.side === "left" ? cx0 + cardW * 0.28 : spec.side === "full" ? rect.cx : cx0 + cardW * 0.84;
          tw = spec.side === "full" ? cardW * 0.86 : cardW * 0.26; th = 38;
        }
      }

      ctx.save();
      ctx.strokeStyle = col; ctx.lineWidth = 4.6; ctx.lineCap = "round"; ctx.lineJoin = "round";
      if (style === "circle") {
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
