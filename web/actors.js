/* v5.1 Layer 1A: 6 Core Reusable Actors + Canvas ctx.measureText() Safe-Zone Auditor (<= 260 lines).
 * Actors: gouache_prop | stat_plate | receipt_card | pull_quote | hanging_tag | connector_arrow
 *         (+ delegates chart_plot & scale_rig to window.GrammarChartActors).
 */
(function () {
  "use strict";

  const AE = () => window.AECore, P = () => window.AEProps, HP = () => window.AEHybridProps;
  const T = () => window.GrammarTheme || (typeof require === "function" ? require("./theme.js") : null);
  const GL = () => (typeof window !== "undefined" && window.GrammarLayouts) || (typeof require === "function" ? require("./layouts.js") : null);

  function drawMeasuredText(ctx, text, x, y, maxW, opts = {}) {
    const raw = String(text ?? ""), str = raw && AE()?.smartTypo ? AE().smartTypo(raw) : raw;
    if (!str) return null;
    const align = opts.align || "center", fontStr = opts.font || '700 24px "IBM Plex Mono", monospace';
    const sizeMatch = fontStr.match(/(\d+(?:\.\d+)?)px/), minPx = opts.minPx || 13;
    let px = sizeMatch ? parseFloat(sizeMatch[1]) : 24;
    ctx.save(); ctx.font = fontStr;
    let w = ctx.measureText(str).width;
    while (w > maxW && px > minPx) { px = Math.max(minPx, px - 2); ctx.font = fontStr.replace(/(\d+(?:\.\d+)?)px/, `${px}px`); w = ctx.measureText(str).width; }
    ctx.fillStyle = opts.color || "#161F30"; ctx.textAlign = align; ctx.textBaseline = opts.baseline || "alphabetic";
    ctx.fillText(str, x, y); ctx.restore();
    const left = align === "center" ? x - w / 2 : align === "right" ? x - w : x;
    const rawBox = { left, top: y - px * 0.9, right: left + w, bottom: y + px * 0.25 };
    const mat = typeof ctx.getTransform === "function" ? ctx.getTransform() : null;
    const proj = GL()?.projectTransformedBox(rawBox, mat) || { left: Math.round(rawBox.left), top: Math.round(rawBox.top), right: Math.round(rawBox.right), bottom: Math.round(rawBox.bottom) };
    const box = { cls: "canvas-text", ...proj };
    if (typeof window !== "undefined" && Array.isArray(window.__CANVAS_HUD_BOXES__) && !opts.skipAudit && !window.__AUDIT_SKIP_CANVAS_TEXT__ && !(typeof ctx.globalAlpha === "number" && ctx.globalAlpha <= 0.01)) window.__CANVAS_HUD_BOXES__.push(box);
    return box;
  }

  function _wrapLines(ctx, text, maxW, font) {
    ctx.save(); ctx.font = font;
    const src = AE()?.smartTypo ? AE().smartTypo(String(text || "")) : String(text || "");
    const words = src.split(/\s+/).filter(Boolean), lines = [];
    let cur = "";
    for (const w of words) { const cand = cur ? `${cur} ${w}` : w; if (ctx.measureText(cand).width <= maxW || !cur) cur = cand; else { lines.push(cur); cur = w; } }
    if (cur) lines.push(cur);
    if (lines.length === 2 && words.length >= 4) {
      let bestK = -1, bestDiff = Infinity;
      for (let k = 1; k < words.length; k++) {
        const w1 = ctx.measureText(words.slice(0, k).join(" ")).width, w2 = ctx.measureText(words.slice(k).join(" ")).width;
        const score = Math.abs(w1 - w2) + (words.length - k === 1 ? 260 : 0);
        if (w1 <= maxW && w2 <= maxW && score < bestDiff) { bestDiff = score; bestK = k; }
      }
      if (bestK > 0) { lines[0] = words.slice(0, bestK).join(" "); lines[1] = words.slice(bestK).join(" "); }
    }
    ctx.restore(); return lines;
  }

  const _beatStart = (stage, beatId) => (window.GrammarCinemaActors ? window.GrammarCinemaActors.beatStart(stage, beatId) : -1);

  function _liveCountValue(actor, motion) {
    if (typeof actor.count_to !== "number") return actor.value || "";
    const p = motion.countProg ?? 1;
    if (p >= 0.995) return actor.value || "";
    const v = Math.round((actor.count_from || 0) + (actor.count_to - (actor.count_from || 0)) * p);
    const fmt = actor.count_fmt || "usd_int";
    if (fmt === "usd_plus") return `+$${v.toLocaleString("en-US")}`;
    if (fmt === "pct0") return `${v}%`;
    return `$${v.toLocaleString("en-US")}`;
  }

  function drawGouacheProp(ctx, actor, rect, motion, frame, isSlate) {
    const H = HP();
    if (!H || !H.hasProp(actor.prop_key)) return;
    const isHero = rect.w >= 620 || actor.slot === "hero" || actor.slot === "primary" || actor.slot === "full";
    const widthPct = Math.max(0.60, Math.min(0.70, Number(actor.width_pct || 0.65)));
    const targetWidth = isHero ? Math.min(rect.w - 16, Math.round(1080 * widthPct)) : 0;
    const maxH = Math.min(rect.h - 20, actor.max_height || (isHero ? 620 : 420));
    const bob = actor.bob ? Math.sin(frame * 0.085) * 2.5 : 0;
    const breath = actor.bob ? 1.0 + 0.008 * Math.sin(frame * 0.07) : 1.0;
    const rot = (actor.spin_speed ? frame * actor.spin_speed : 0) + (actor.rot_rad || 0) + motion.rot;
    const split = actor.xray_only ? 0 : Math.max(actor.xray_split || 0, motion.xraySplit || 0);
    H.drawHybridProp(ctx, actor.prop_key, rect.cx, rect.cy + bob, {
      targetWidth, maxHeight: Math.max(180, maxH), height: Math.max(140, maxH),
      maxWidth: !isHero && rect.w < 500 ? Math.max(140, rect.w - 36) : Math.max(160, rect.w - 16),
      scale: motion.scale * breath, rotRad: rot,
      squash: motion.squash, vx: motion.vx, vy: motion.vy, liftY: Math.max(0, -(motion.dy || 0)),
      shadow: actor.shadow !== undefined ? actor.shadow : !isSlate, xrayOnly: Boolean(actor.xray_only),
      xraySplit: split, specimenLabel: actor.specimen_label || "", showSpecimen: actor.show_specimen === true,
      specimenProg: motion.traceProg ?? 1, isSlate,
    });
    if (motion.dustRel >= 0 && motion.dustRel < 16) P().drawDustPuffs(ctx, rect.cx, rect.cy + maxH / 2 + 4, motion.dustRel);
  }

  function drawStatPlate(ctx, actor, rect, motion, isSlate, stage, frame) {
    if (actor.display_style === "cold_open" && window.GrammarCinemaActors) {
      window.GrammarCinemaActors.drawColdOpenHeadline(ctx, actor, rect, isSlate); return;
    }
    const Pr = P(), CA = window.GrammarCinemaActors, th = T(), pal = th.getSurfacePalette(isSlate);
    const mut = CA ? CA.evalMutationState(actor, stage, frame) : { active: false, prog: 0 };
    const effAccent = mut.active && actor.mutated_accent ? actor.mutated_accent : actor.accent;
    const bg = isSlate ? pal.cardRgba : pal.card, border = pal.border, accent = th.accentColor(effAccent, isSlate);

    ctx.save();
    if (actor.display_style === "editorial_masthead") {
      const hlColor = isSlate ? "#FAF7F0" : pal.ink;
      const hSize = Math.min(108, Math.max(82, Number(actor.headline_size || 96)));
      drawMeasuredText(ctx, actor.headline_serif || actor.value || "", rect.cx, rect.y + Math.round(hSize * 0.92), rect.w - 20, {
        font: `400 ${hSize}px "Instrument Serif", Georgia, serif`, color: hlColor,
      });
      const ribText = mut.active && actor.mutated_ribbon ? actor.mutated_ribbon : actor.ribbon;
      const rStart = actor.ribbon_enter_beat ? _beatStart(stage, actor.ribbon_enter_beat) : -1;
      const rAlpha = rStart >= 0 ? AE().clamp01((frame - rStart) / 6) : 1;
      if (ribText && rAlpha > 0.02) {
        const rw = Math.min(rect.w - 36, Math.max(360, ribText.length * 16 + 44));
        const ry = rect.y + Math.round(hSize * 0.92) + 22;
        ctx.save(); ctx.globalAlpha *= rAlpha;
        ctx.fillStyle = actor.ribbon_bg || (effAccent === "loss" ? "#C62828" : "#161F30");
        Pr.roundRect(ctx, rect.cx - rw / 2, ry, rw, 42, 2); ctx.fill();
        drawMeasuredText(ctx, ribText, rect.cx, ry + 28, rw - 24, { font: '700 22px "IBM Plex Mono", monospace', color: "#FFFFFF" });
        ctx.restore();
      }
      ctx.restore(); return;
    }

    if (motion.shakeRel >= 0 && motion.shakeRel < 24 && rect.h >= 240) Pr.drawShockwaveAndSplatter(ctx, rect.cx, rect.cy, motion.shakeRel);
    const hasBreak = rect.h >= 280 && Array.isArray(actor.breakdown) && actor.breakdown.length > 0;
    const isClimax = rect.h >= 360 || hasBreak;
    const plateH = isClimax ? Math.min(rect.h, hasBreak ? 560 : 390) : rect.h;
    const compactBreak = hasBreak && plateH < 520;
    const py = isClimax ? rect.cy - Math.round(plateH / 2) : rect.y;

    if (actor.framed !== false) {
      Pr.drawPaperCard(ctx, rect.x, py, rect.w, plateH, { isSlate, fill: bg, border, topBarColor: accent, topBarHeight: 4 });
    } else {
      const ruleW = Math.min(rect.w * 0.72, 460);
      ctx.fillStyle = accent; ctx.fillRect(rect.cx - ruleW / 2, py + (hasBreak ? (compactBreak ? plateH - 134 : 378) : plateH - 6), ruleW, 3);
    }

    const compactStamp = Boolean(actor.stamp) && plateH < 160;
    const framelessHdr = actor.framed === false && plateH < 170;
    const eyY = py + (compactBreak ? 34 : isClimax ? 52 : framelessHdr ? 28 : compactStamp ? 24 : Math.min(36, Math.round(plateH * 0.24)));
    if (actor.eyebrow) {
      drawMeasuredText(ctx, actor.eyebrow, rect.cx, eyY, rect.w - 28, {
        font: `700 ${isClimax || framelessHdr ? 22 : 18}px "IBM Plex Mono", monospace`, color: isSlate ? pal.brass : pal.muted,
      });
    }
    const liveVal = mut.active && actor.mutated_value ? actor.mutated_value : _liveCountValue(actor, motion);
    const by = compactBreak ? py + plateH - 114 : py + 414, bH = compactBreak ? 102 : 114;
    const valSize = compactBreak ? (plateH < 380 ? 58 : 76) : isClimax ? 116 : framelessHdr ? 62 : compactStamp ? (actor.sublabel ? 40 : 44) : actor.framed === false ? 78 : plateH < 155 ? 54 : rect.w < 340 ? 60 : 84;
    const valY = compactBreak ? (plateH < 380 ? py + 94 : py + 122) : isClimax ? py + 186 : framelessHdr ? py + 108 : compactStamp ? (actor.sublabel ? py + 64 : py + 74) : py + Math.round(plateH / 2) + Math.round(valSize * 0.30);
    const valColor = th.statPlateValueColor(isClimax, effAccent, isSlate);
    drawMeasuredText(ctx, liveVal, rect.cx, valY, rect.w - 32, { font: `700 ${valSize}px "IBM Plex Mono", monospace`, color: valColor });
    if (actor.sublabel) {
      const subY = compactBreak ? by - 12 : hasBreak ? py + 356 : !isClimax && actor.stamp ? (compactStamp ? py + 94 : py + plateH - 58) : py + plateH - (isClimax ? 34 : 18);
      drawMeasuredText(ctx, actor.sublabel, rect.cx, subY, rect.w - 28, {
        font: `700 ${isClimax && !(compactBreak && plateH < 380) ? 22 : compactStamp ? 16 : 18}px "IBM Plex Mono", monospace`, color: pal.sublabel,
      });
    }
    if (actor.stamp && (motion.stampProg ?? 1) > 0.05) {
      const sp = motion.stampProg ?? 1;
      ctx.save();
      ctx.translate(rect.cx, compactBreak ? (actor.sublabel ? by - 46 : by - 26) : isClimax ? py + 278 : py + plateH - (compactStamp ? 22 : 28));
      ctx.rotate(compactStamp ? -0.02 : -0.055); ctx.scale(1.3 - 0.3 * sp, 1.3 - 0.3 * sp); ctx.globalAlpha *= sp;
      ctx.strokeStyle = pal.loss; ctx.lineWidth = isClimax ? 3.2 : 2.2;
      const bw = Math.min(rect.w - 40, isClimax ? 376 : 240), bh = isClimax && !compactBreak ? 48 : (compactStamp ? 26 : 32);
      Pr.roundRect(ctx, -bw / 2, -bh / 2, bw, bh, 2); ctx.stroke();
      drawMeasuredText(ctx, actor.stamp, 0, isClimax && !compactBreak ? 9 : 5, bw - 16, {
        font: `700 ${isClimax && !compactBreak ? 24 : (compactStamp ? 16 : 18)}px "IBM Plex Mono", monospace`, color: pal.loss,
      });
      ctx.restore();
    }
    if (hasBreak && (motion.stampProg ?? 1) > 0.05) {
      const bp = motion.stampProg ?? 1;
      const colW = Math.floor((rect.w - 24) / actor.breakdown.length);
      ctx.save(); ctx.globalAlpha *= bp;
      ctx.strokeStyle = pal.divider; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(rect.x + 12, by); ctx.lineTo(rect.x + rect.w - 12, by);
      ctx.moveTo(rect.x + 12, by + bH); ctx.lineTo(rect.x + rect.w - 12, by + bH); ctx.stroke();
      actor.breakdown.forEach((b, i) => {
        const bx = rect.x + 12 + Math.round(colW * (i + 0.5));
        const bcol = th.accentColor(b.accent, isSlate);
        drawMeasuredText(ctx, b.label || "", bx, by + (compactBreak ? 30 : 34), colW - 14, { font: '700 22px "IBM Plex Mono", monospace', color: pal.muted });
        drawMeasuredText(ctx, b.value || "", bx, by + (compactBreak ? 78 : 84), colW - 14, { font: '700 32px "IBM Plex Mono", monospace', color: bcol });
      });
      ctx.restore();
    }
    ctx.restore();
  }

  function receiptCardLayout(actor, rect) {
    const rows = actor.rows || [], cardW = Math.min(rect.w, 600), cx0 = rect.cx - Math.round(cardW / 2), topPad = actor.callback_pill || actor.mutated_banner ? 40 : 0, cardH = Math.min(rect.h - topPad, Math.max(300, 126 + rows.length * 58 + 92)), rowStep = Math.min(58, Math.max(36, Math.floor((cardH - 210) / Math.max(1, rows.length))));
    return { rows, cardW, cx0, rowStep, cardH, cy0: rect.y + topPad + Math.round((rect.h - topPad - cardH) / 2) };
  }
  function drawReceiptCard(ctx, actor, rect, motion, isSlate, stage, frame) {
    const Pr = P(), CA = window.GrammarCinemaActors;
    const mut = CA ? CA.evalMutationState(actor, stage, frame) : { active: false, prog: 0 };
    const xray = Boolean(actor.xray || motion.xraySplit > 0.5);
    const pal = T().getSurfacePalette(xray || isSlate);
    const bg = xray || isSlate ? pal.cardRgba : pal.card, ink = pal.ink, muted = pal.muted, loss = pal.loss;
    const { rows, cardW, cx0, rowStep, cardH, cy0 } = receiptCardLayout(actor, rect);

    ctx.save();
    if (actor.callback_pill && CA) CA.drawMutateBanner(ctx, { tag: actor.callback_pill }, rect.cx, cy0, cardW, 1);
    else if (mut.active && actor.mutated_banner && CA) CA.drawMutateBanner(ctx, actor.mutated_banner, rect.cx, cy0, cardW, mut.prog);
    Pr.drawPaperCard(ctx, cx0, cy0, cardW, cardH, {
      isSlate: xray || isSlate, fill: bg, border: xray ? "#F2C56B" : pal.border,
      lineWidth: xray ? 2.2 : 1.4, serrated: actor.serrated !== false,
      topBarColor: xray ? "#F2C56B" : "#161F30", topBarHeight: 5,
    });
    drawMeasuredText(ctx, actor.merchant || "STATEMENT", rect.cx, cy0 + 44, cardW - 30, { font: '700 24px "IBM Plex Mono", monospace', color: xray ? "#F2C56B" : ink });
    if (actor.subtitle) drawMeasuredText(ctx, actor.subtitle, rect.cx, cy0 + 68, cardW - 30, { font: '600 20px "IBM Plex Mono", monospace', color: muted });
    ctx.strokeStyle = loss; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(cx0 + 18, cy0 + 84); ctx.lineTo(cx0 + cardW - 18, cy0 + 84); ctx.stroke();

    const rowTop = cy0 + 126;
    rows.forEach((r, i) => {
      const bStart = _beatStart(stage, r.enter_beat);
      const rAlpha = bStart >= 0 ? AE().clamp01((frame - bStart - Number(r.delay_f || 0) + (r.enter_beat === stage?.beats?.[0]?.beat_id ? 6 : 0)) / 8) : 1;
      if (rAlpha <= 0.02) return;
      const ry = rowTop + i * rowStep;
      const flipped = mut.active && r.mutated_value !== undefined;
      const val = flipped ? r.mutated_value : r.value;
      const acc = flipped && r.mutated_accent ? r.mutated_accent : r.accent;
      ctx.save(); ctx.globalAlpha *= rAlpha;
      if (r.highlight || (flipped && r.mutated_highlight)) {
        ctx.fillStyle = xray ? "rgba(242,197,107,0.16)" : "rgba(198,40,40,0.10)";
        ctx.fillRect(cx0 + 14, ry - 24, cardW - 28, 36);
      } else {
        ctx.strokeStyle = pal.divider; ctx.lineWidth = 1; ctx.setLineDash([2, 5]);
        ctx.beginPath(); ctx.moveTo(cx0 + 22, ry + 11); ctx.lineTo(cx0 + cardW - 22, ry + 11); ctx.stroke();
        ctx.setLineDash([]);
      }
      drawMeasuredText(ctx, r.label, cx0 + 22, ry, cardW * 0.54, { font: '700 22px "IBM Plex Mono", monospace', color: muted, align: "left" });
      drawMeasuredText(ctx, val, cx0 + cardW - 22, ry, cardW * 0.44, { font: '700 24px "IBM Plex Mono", monospace', color: acc === "loss" ? loss : ink, align: "right" });
      if (flipped && r.mutated_circle && mut.prog > 0.05) {
        ctx.strokeStyle = loss; ctx.lineWidth = 3.2;
        ctx.beginPath(); ctx.ellipse(cx0 + cardW - 86, ry - 7, 74 * Math.min(1, mut.prog * 1.4), 21, -0.05, 0, Math.PI * 2); ctx.stroke();
      }
      ctx.restore();
    });

    const fStart = _beatStart(stage, actor.footer_enter_beat);
    const fAlpha = fStart >= 0 ? AE().clamp01((frame - fStart) / 8) : 1;
    if (fAlpha > 0.02) {
      const fy = cy0 + cardH - 30;
      const fVal = mut.active && actor.mutated_footer_value !== undefined ? actor.mutated_footer_value : (actor.footer_value || "");
      ctx.save(); ctx.globalAlpha *= fAlpha;
      ctx.strokeStyle = muted; ctx.lineWidth = 1; ctx.setLineDash([4, 4]);
      ctx.beginPath(); ctx.moveTo(cx0 + 18, fy - 36); ctx.lineTo(cx0 + cardW - 18, fy - 36); ctx.stroke();
      ctx.setLineDash([]);
      drawMeasuredText(ctx, actor.footer_label || "NET TOTAL", cx0 + 22, fy, cardW * 0.50, { font: '700 22px "IBM Plex Mono", monospace', color: muted, align: "left" });
      drawMeasuredText(ctx, fVal, cx0 + cardW - 22, fy, cardW * 0.46, { font: '700 30px "IBM Plex Mono", monospace', color: loss, align: "right" });
      ctx.restore();
    }
    ctx.restore();
  }

  function drawPullQuote(ctx, actor, rect, motion, isSlate, stage, frame) {
    if (actor.display_style === "thesis_plaque" && window.GrammarCinemaActors) {
      window.GrammarCinemaActors.drawThesisPlaque(ctx, actor, rect, stage, frame, isSlate); return;
    }
    const Pr = P(), th = T(), pal = th.getSurfacePalette(isSlate);
    const bg = isSlate ? pal.cardRgba : pal.card, ink = pal.ink, accent = th.accentColor(actor.accent, isSlate);
    ctx.save();
    if (actor.framed !== false) {
      Pr.drawPaperCard(ctx, rect.x, rect.y, rect.w, rect.h, { isSlate, fill: bg, border: pal.border, topBarColor: accent, topBarHeight: 3.5 });
    } else if (actor.left_rule) {
      ctx.fillStyle = accent; ctx.fillRect(rect.x + 8, rect.y + 24, 5, rect.h - 48);
    }
    const maxW = rect.w - 36, topPad = actor.eyebrow ? 52 : 16, botPad = actor.citation ? 62 : 28;
    const availH = Math.max(80, rect.h - topPad - botPad);
    let fSize = actor.font_size || (actor.framed === false ? (rect.w > 500 ? (rect.h >= 450 ? 92 : 74) : 48) : (rect.w < 320 ? 36 : rect.h < 180 ? 52 : 64));
    let font = `400 ${fSize}px "Instrument Serif", Georgia, serif`, lines = _wrapLines(ctx, actor.quote || "", maxW, font), lh = Math.round(fSize * 1.04);
    while (lines.length * lh > availH && fSize > 28) {
      fSize = Math.max(28, fSize - 4); font = `400 ${fSize}px "Instrument Serif", Georgia, serif`;
      lines = _wrapLines(ctx, actor.quote || "", maxW, font); lh = Math.round(fSize * 1.04);
    }
    const blockH = lines.length * lh, bodyCy = rect.y + topPad + availH / 2;
    const startY = Math.max(rect.y + topPad + Math.round(fSize * 0.85), Math.round(bodyCy - blockH / 2 + fSize * 0.76));
    if (actor.eyebrow) drawMeasuredText(ctx, actor.eyebrow, rect.cx, Math.max(rect.y + 30, startY - fSize - 18), maxW, { font: '700 22px "IBM Plex Mono", monospace', color: accent });
    lines.forEach((ln, i) => drawMeasuredText(ctx, ln, rect.cx, startY + i * lh, maxW, { font, color: ink }));
    const ruleW = Math.min(maxW * 0.62, 300) * (motion.traceProg ?? 1);
    const ruleY = Math.min(rect.y + rect.h - (actor.citation ? 48 : 16), startY + (lines.length - 1) * lh + 22);
    ctx.fillStyle = accent; ctx.fillRect(rect.cx - ruleW / 2, ruleY, ruleW, 3.5);
    if (actor.citation) drawMeasuredText(ctx, actor.citation, rect.cx, Math.min(rect.y + rect.h - 14, ruleY + 34), maxW, { font: '700 22px "IBM Plex Mono", monospace', color: pal.muted });
    ctx.restore();
  }

  function drawConnectorArrow(ctx, actor, actorRects, motion, isSlate) {
    const rA = actorRects[actor.from], rB = actorRects[actor.to];
    if (!rA || !rB) return;
    const prog = motion.traceProg ?? 1;
    if (prog <= 0.02) return;
    const horiz = Math.abs(rB.cx - rA.cx) >= Math.abs(rB.cy - rA.cy);
    const x1 = horiz ? (rB.cx > rA.cx ? rA.x + rA.w - 36 : rA.x + 36) : rA.cx;
    const y1 = horiz ? rA.y + 78 : (rB.cy > rA.cy ? rA.y + rA.h - 4 : rA.y + 4);
    const x2 = horiz ? (rB.cx > rA.cx ? rB.x + 36 : rB.x + rB.w - 36) : rB.cx;
    const y2 = horiz ? rB.y + 78 : (rB.cy > rA.cy ? rB.y + 4 : rB.y + rB.h - 4);
    const cx = (x1 + x2) / 2 + (horiz ? 0 : 44), cy = (y1 + y2) / 2 + (horiz ? -46 : 0);
    const col = T().accentColor(actor.accent === "gain" ? "gain" : "loss", isSlate);
    AE().drawCurvedArrow(ctx, x1, y1, cx, cy, x2, y2, prog, col);
    if (actor.badge && prog > 0.55) {
      const bx = 0.25 * x1 + 0.5 * cx + 0.25 * x2, by = 0.25 * y1 + 0.5 * cy + 0.25 * y2 - 14;
      ctx.save(); ctx.font = '700 15px "IBM Plex Mono", monospace';
      const pillW = Math.min(132, Math.max(84, Math.round(ctx.measureText(actor.badge).width) + 22));
      ctx.fillStyle = col; P().roundRect(ctx, bx - pillW / 2, by - 14, pillW, 28, 3); ctx.fill();
      drawMeasuredText(ctx, actor.badge, bx, by + 5, pillW - 10, { font: '700 15px "IBM Plex Mono", monospace', color: "#FFFFFF" });
      ctx.restore();
    }
  }

  function renderActor(ctx, actor, rect, actorRects, motion, frame, isSlate, stage) {
    if (!motion || motion.alpha <= 0.01) return;
    if (actor.type === "connector_arrow") { drawConnectorArrow(ctx, actor, actorRects, motion, isSlate); return; }
    if (!rect) return;
    ctx.save();
    ctx.globalAlpha *= motion.alpha;
    const layout = stage?.scene_graph?.layout;
    if ((layout === "split_lr" || layout === "asymmetric_2_1") && (!actor.slot || /^(left|right|main|aside|primary)$/.test(actor.slot))) { ctx.beginPath(); ctx.rect(rect.x, 378, rect.w, 828); ctx.clip(); }
    ctx.translate(motion.dx, motion.dy);
    if (actor.type === "gouache_prop" && typeof motion.cueZoom === "number" && motion.cueZoom > 1.002) {
      ctx.beginPath(); ctx.rect(rect.x, rect.y, rect.w, rect.h); ctx.clip();
      ctx.translate(rect.cx, rect.cy); ctx.scale(motion.cueZoom, motion.cueZoom); ctx.translate(-rect.cx, -rect.cy);
    } else if (actor.type !== "gouache_prop" && typeof motion.scale === "number" && Math.abs(motion.scale - 1) > 0.001) {
      ctx.translate(rect.cx, rect.cy); ctx.scale(motion.scale, motion.scale); ctx.translate(-rect.cx, -rect.cy);
    }
    if (motion.clipProg < 0.995) {
      ctx.beginPath();
      if (motion.clipDir === "ttb") ctx.rect(rect.x - 16, rect.y - 16, rect.w + 32, (rect.h + 32) * motion.clipProg);
      else ctx.rect(rect.x - 16, rect.y - 16, (rect.w + 32) * motion.clipProg, rect.h + 32);
      ctx.clip();
    }
    if (actor.type === "gouache_prop") drawGouacheProp(ctx, actor, rect, motion, frame, isSlate);
    else if (actor.type === "stat_plate") drawStatPlate(ctx, actor, rect, motion, isSlate, stage, frame);
    else if (actor.type === "receipt_card") drawReceiptCard(ctx, actor, rect, motion, isSlate, stage, frame);
    else if (actor.type === "pull_quote") drawPullQuote(ctx, actor, rect, motion, isSlate, stage, frame);
    else if (actor.type === "hanging_tag") window.GrammarCinemaActors.drawHangingTag(ctx, actor, rect, frame);
    else if (actor.type === "kinetic_intercut") window.GrammarCinemaActors.drawKineticIntercut(ctx, actor, rect, stage, frame);
    else if (actor.type === "chart_plot") window.GrammarChartActors.drawChartPlot(ctx, actor, rect, motion, isSlate, stage, frame);
    else if (actor.type === "scale_rig") window.GrammarChartActors.drawScaleRig(ctx, actor, rect, motion, isSlate, stage, frame);
    else if (actor.type === "stacked_units") window.GrammarPhysicalActors.drawStackedUnits(ctx, actor, rect, motion, isSlate, stage, frame);
    else if (actor.type === "strip_sequence") window.GrammarPhysicalActors.drawStripSequence(ctx, actor, rect, motion, isSlate, stage, frame);
    if (motion.annotations?.length && window.GrammarPhysicalActors) window.GrammarPhysicalActors.drawInkAnnotation(ctx, actor, rect, motion, isSlate);
    ctx.restore();
  }

  const api = { drawMeasuredText, wrapLines: _wrapLines, drawStatPlate, receiptCardLayout, renderActor };
  if (typeof window !== "undefined") window.GrammarActors = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
