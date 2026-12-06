/* v5.1 Layer 1B: Data & Physics Actors — chart_plot (line|bar|waterfall) & scale_rig (<= 205 lines). */
(function () {
  "use strict";

  const AE = () => window.AECore;
  const P = () => window.AEProps;
  const MT = () => window.GrammarActors.drawMeasuredText;
  const T = () => window.GrammarTheme || (typeof require === "function" ? require("./theme.js") : null);
  const _beatStart = (stage, beatId) => (window.GrammarCinemaActors ? window.GrammarCinemaActors.beatStart(stage, beatId) : -1);
  const _palette = (isSlate) => {
    const p = T().getSurfacePalette(isSlate);
    return {
      card: isSlate ? p.cardRgba : p.card, border: p.border, ink: p.ink, muted: p.muted,
      gold: p.brass, loss: p.loss, gain: p.gain, grid: isSlate ? "rgba(255,255,255,0.09)" : "rgba(22,31,48,0.10)",
    };
  };
  const _barColor = (accent, isSlate) => T().accentColor(accent, isSlate, true);

  function drawChartPlot(ctx, actor, rect, motion, isSlate, stage, frame) {
    const A = AE(), Pr = P(), text = MT(), pal = _palette(isSlate);
    const kind = actor.kind || "waterfall";
    const padX = 22, topBand = 58, botBand = 62;
    const x0 = rect.x + padX, y0 = rect.y + topBand;
    const plotW = Math.max(80, rect.w - padX * 2), plotH = Math.max(120, rect.h - topBand - botBand);

    ctx.save();
    ctx.fillStyle = pal.card;
    Pr.roundRect(ctx, rect.x, rect.y, rect.w, rect.h, 3);
    ctx.fill();
    ctx.strokeStyle = pal.border;
    ctx.lineWidth = 1.4;
    ctx.stroke();
    ctx.fillStyle = actor.accent === "loss" ? pal.loss : pal.gold;
    ctx.fillRect(rect.x, rect.y, rect.w, 3.5);

    if (actor.title) {
      text(ctx, actor.title, rect.x + 20, rect.y + 34, rect.w - 40, {
        font: '700 17px "IBM Plex Mono", monospace', color: pal.muted, align: "left",
      });
    }

    ctx.strokeStyle = pal.grid;
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 5]);
    for (let g = 0; g <= 3; g++) {
      const gy = y0 + (plotH * g) / 3;
      ctx.beginPath(); ctx.moveTo(x0, gy); ctx.lineTo(x0 + plotW, gy); ctx.stroke();
    }
    ctx.setLineDash([]);

    const trace = motion.traceProg ?? 1;
    const firstBid = stage?.beats?.[0]?.beat_id;
    const itemProg = (it, i, n, spread, win) => {
      const bStart = _beatStart(stage, it.enter_beat);
      const lead = it.enter_beat && it.enter_beat === firstBid ? 6 : 0;
      return bStart >= 0
        ? (frame + lead < bStart ? 0 : A.clamp01((frame - bStart + lead - Number(it.delay_f || 0)) / 14))
        : A.clamp01((trace * n - i * spread) / win);
    };

    if (kind === "waterfall") {
      const steps = actor.steps || [];
      let minV = 0, maxV = 1, scanRun = 0;
      for (const s of steps) {
        const v = Number(s.value || 0);
        if (s.type === "start" || s.type === "total") {
          scanRun = v;
          minV = Math.min(minV, 0, v);
          maxV = Math.max(maxV, v);
        } else {
          const nxt = scanRun + v;
          minV = Math.min(minV, scanRun, nxt);
          maxV = Math.max(maxV, scanRun, nxt);
          scanRun = nxt;
        }
      }
      const spanV = Math.max(1, maxV - minV);
      const toY = (v) => y0 + plotH - ((v - minV) / spanV) * (plotH - 36);
      const n = Math.max(1, steps.length);
      const colW = plotW / n;
      const barW = Math.min(84, colW * 0.64);
      let running = 0;
      let prevEndY = toY(0);

      steps.forEach((st, i) => {
        const segP = itemProg(st, i, n, 0.72, 0.95);
        const cx = x0 + colW * (i + 0.5);
        const val = Number(st.value || 0);
        let topV = 0, botV = 0;
        if (st.type === "start" || st.type === "total") {
          topV = Math.max(0, val); botV = Math.min(0, val);
          running = val;
        } else {
          const nextRun = running + val;
          topV = Math.max(running, nextRun);
          botV = Math.min(running, nextRun);
          running = nextRun;
        }
        const yTop = toY(topV);
        const yBot = toY(botV);
        const curH = Math.max(4, (yBot - yTop) * A.easeOutExpo(segP));
        const drawY = val < 0 ? yTop : yBot - curH;

        if (i > 0 && segP > 0.05) {
          ctx.strokeStyle = pal.muted; ctx.lineWidth = 1.2; ctx.setLineDash([3, 3]);
          ctx.beginPath(); ctx.moveTo(cx - colW + barW / 2, prevEndY); ctx.lineTo(cx - barW / 2, prevEndY); ctx.stroke();
          ctx.setLineDash([]);
        }
        if (segP > 0.02) {
          ctx.fillStyle = _barColor(st.accent, isSlate);
          Pr.roundRect(ctx, cx - barW / 2, drawY, barW, curH, 3);
          ctx.fill();
          if (st.highlight) {
            const pulse = ((frame || 0) % 28) / 28;
            ctx.strokeStyle = pal.gold; ctx.lineWidth = 2.6;
            Pr.roundRect(ctx, cx - barW / 2 - 4, drawY - 4, barW + 8, curH + 8, 4);
            ctx.stroke();
            // Continuous radar micro-life pulse around the key damage bar
            ctx.save();
            ctx.strokeStyle = `rgba(198,40,40,${(0.65 * (1 - pulse)).toFixed(2)})`;
            ctx.lineWidth = 2;
            const grow = 6 + pulse * 18;
            Pr.roundRect(ctx, cx - barW / 2 - grow, drawY - grow, barW + grow * 2, curH + grow * 2, 5);
            ctx.stroke();
            ctx.restore();
          }
          text(ctx, st.display || String(val), cx, drawY - 10, colW + 8, {
            font: '700 20px "IBM Plex Mono", monospace', color: st.accent === "loss" ? pal.loss : pal.ink, align: "center",
          });
        }
        text(ctx, st.label || "", cx, y0 + plotH + 26, colW - 4, {
          font: '700 14px "IBM Plex Mono", monospace', color: segP > 0.02 ? pal.muted : "rgba(74,86,107,0.34)", align: "center",
        });
        prevEndY = val < 0 ? yBot : yTop;
      });
    } else if (kind === "bar") {
      const bars = actor.bars || actor.steps || [];
      const maxVal = Math.max(1, ...bars.map((b) => Math.abs(Number(b.value || 0))));
      const n = Math.max(1, bars.length);
      const colW = plotW / n, barW = Math.min(82, colW * 0.62);
      bars.forEach((b, i) => {
        const segP = itemProg(b, i, n, 0.65, 0.9);
        const cx = x0 + colW * (i + 0.5);
        const bh = Math.max(4, ((Math.abs(Number(b.value || 0)) / maxVal) * (plotH - 36)) * A.easeOutExpo(segP));
        if (segP > 0.02) {
          ctx.fillStyle = _barColor(b.accent, isSlate);
          Pr.roundRect(ctx, cx - barW / 2, y0 + plotH - bh, barW, bh, 3);
          ctx.fill();
          text(ctx, b.display || String(b.value), cx, y0 + plotH - bh - 10, colW + 6, {
            font: '700 20px "IBM Plex Mono", monospace', color: pal.ink, align: "center",
          });
        }
        text(ctx, b.label || "", cx, y0 + plotH + 26, colW - 4, {
          font: '700 15px "IBM Plex Mono", monospace', color: segP > 0.02 ? pal.muted : "rgba(74,86,107,0.34)", align: "center",
        });
      });
    } else {
      // line plot (1 or 2 series)
      const series = actor.series || [];
      const allV = series.flatMap((s) => s.points || []);
      const maxV = Math.max(1, ...allV), minV = Math.min(0, ...allV);
      const spanV = Math.max(1, maxV - minV);
      series.forEach((s) => {
        const pts = s.points || [];
        if (pts.length < 2 || trace <= 0.01) return;
        const coords = pts.map((v, i) => [
          x0 + (i / (pts.length - 1)) * plotW,
          y0 + plotH - ((v - minV) / spanV) * (plotH - 28),
        ]);
        const segs = coords.length - 1, pos = trace * segs;
        const idx = Math.min(segs - 1, Math.floor(pos)), frac = pos - idx;
        const ex = A.lerp(coords[idx][0], coords[idx + 1][0], frac);
        const ey = A.lerp(coords[idx][1], coords[idx + 1][1], frac);
        const sCol = _barColor(s.accent, isSlate);
        ctx.strokeStyle = sCol;
        ctx.lineWidth = 5; ctx.lineCap = "round"; ctx.lineJoin = "round";
        ctx.beginPath(); ctx.moveTo(coords[0][0], coords[0][1]);
        for (let i = 1; i <= idx; i++) ctx.lineTo(coords[i][0], coords[i][1]);
        ctx.lineTo(ex, ey); ctx.stroke();
        ctx.fillStyle = sCol;
        ctx.beginPath(); ctx.arc(ex, ey, 7, 0, Math.PI * 2); ctx.fill();
        if (s.end_label && trace > 0.7) {
          const dy = coords[idx + 1][1] - coords[idx][1];
          const lblY = dy > 4 ? Math.min(rect.y + rect.h - 16, ey + 26) : Math.max(y0 + 18, ey - 16);
          text(ctx, s.end_label, ex - 6, lblY, 180, {
            font: '700 17px "IBM Plex Mono", monospace', color: sCol, align: "right",
          });
        }
      });
    }
    ctx.restore();
  }

  function _drawPanObject(ctx, px, panY, icon, col, isSlate) {
    if (!icon) return;
    const H = window.AEHybridProps;
    if (H && H.hasProp(icon)) {
      H.drawHybridProp(ctx, icon, px, panY - 46, { height: 84, maxWidth: 112, shadow: false, isSlate });
      return;
    }
    ctx.save(); ctx.strokeStyle = "#161F30"; ctx.lineWidth = 1.8;
    if (icon === "cash_bundle") {
      for (let i = 0; i < 4; i++) {
        const y = panY - 12 - i * 13;
        ctx.fillStyle = i === 3 ? col : "#1C6B5A";
        ctx.fillRect(px - 44, y, 88, 13); ctx.strokeRect(px - 44, y, 88, 13);
        ctx.fillStyle = "#F2C56B"; ctx.fillRect(px - 10, y, 20, 13); ctx.strokeRect(px - 10, y, 20, 13);
      }
    } else if (icon === "coin_stack") {
      for (let i = 0; i < 4; i++) {
        const y = panY - 8 - i * 11;
        ctx.fillStyle = "#D4A33A"; ctx.beginPath(); ctx.ellipse(px, y, 36, 9, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      }
    } else if (icon === "invoice_stack") {
      for (let i = 0; i < 3; i++) {
        const y = panY - 16 - i * 15;
        ctx.fillStyle = i === 2 ? "#FFFDF8" : "#E5DEC9";
        ctx.fillRect(px - 42, y, 84, 15); ctx.strokeRect(px - 42, y, 84, 15);
      }
      ctx.fillStyle = col; ctx.fillRect(px - 30, panY - 40, 60, 4);
    } else if (icon === "compass") {
      ctx.fillStyle = "#0B7A6E"; ctx.beginPath(); ctx.arc(px, panY - 32, 26, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#FFFDF8"; ctx.beginPath(); ctx.arc(px, panY - 32, 18, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#C62828"; ctx.beginPath(); ctx.moveTo(px - 6, panY - 22); ctx.lineTo(px + 9, panY - 42); ctx.lineTo(px + 2, panY - 26); ctx.closePath(); ctx.fill();
    } else if (icon === "title_deed") {
      ctx.fillStyle = "#FFFDF8"; ctx.fillRect(px - 38, panY - 56, 76, 54); ctx.strokeRect(px - 38, panY - 56, 76, 54);
      ctx.fillStyle = "#0B7A6E"; ctx.fillRect(px - 38, panY - 56, 76, 8);
      ctx.fillStyle = "#B48323"; ctx.beginPath(); ctx.arc(px + 18, panY - 18, 9, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
    ctx.restore();
  }

  function drawScaleRig(ctx, actor, rect, motion, isSlate, stage, frame) {
    const A = AE(), text = MT(), pal = _palette(isSlate);
    const trace = motion.traceProg ?? 1;
    const fStart = actor.enter_beat ? _beatStart(stage, actor.enter_beat) : (stage?.start_frame ?? 0);
    const stRel = frame !== undefined ? Math.max(0, frame - (fStart >= 0 ? fStart : 0)) : 90;
    const useSpring = frame !== undefined && actor.stagger_drops !== false;
    const lw = Number(actor.left_weight ?? 1.0), rw = Number(actor.right_weight ?? 0.6);
    const targetTilt = Math.max(-0.24, Math.min(0.24, (rw - lw) * 0.24));
    const leftDrop = useSpring ? A.clamp01((stRel - 4) / 16) : 1;
    const rightDrop = useSpring ? A.clamp01((stRel - 26) / 16) : 1;
    const tilt = useSpring
      ? (-0.18 * A.dampedSpring(Math.max(0, stRel - 8), 18, 0.48)
        + (targetTilt + 0.18) * A.dampedSpring(Math.max(0, stRel - 30), 20, 0.50)
        + (stRel > 58 ? Math.sin((stRel - 58) * 0.14) * 0.012 : 0))
      : targetTilt * trace;
    const cx = rect.cx, baseY = rect.y + rect.h - 32, pivotY = rect.y + Math.round(rect.h * 0.30);
    // Safe-margin arm & pan clamp guarantees saucer pans + labels stay strictly inside rect across all layouts
    const arm = Math.min(220, Math.max(58, Math.floor(rect.w / 2 - 118)));
    const panHalf = Math.min(74, Math.max(40, Math.floor(arm * 0.78)));

    ctx.save();
    ctx.fillStyle = isSlate ? "rgba(0,0,0,0.34)" : "rgba(22,31,48,0.14)";
    ctx.beginPath(); ctx.ellipse(cx, baseY + 6, Math.min(134, Math.floor(rect.w * 0.42)), 14, 0, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#B48323"; ctx.strokeStyle = "#161F30"; ctx.lineWidth = 2.2;
    ctx.fillRect(cx - 86, baseY - 18, 172, 18); ctx.strokeRect(cx - 86, baseY - 18, 172, 18);
    ctx.fillRect(cx - 52, baseY - 32, 104, 14); ctx.strokeRect(cx - 52, baseY - 32, 104, 14);
    ctx.fillRect(cx - 9, pivotY, 18, baseY - 32 - pivotY); ctx.strokeRect(cx - 9, pivotY, 18, baseY - 32 - pivotY);

    const lx = cx - Math.cos(tilt) * arm, ly = pivotY - Math.sin(tilt) * arm;
    const rx = cx + Math.cos(tilt) * arm, ry = pivotY + Math.sin(tilt) * arm;
    ctx.strokeStyle = "#D4A33A"; ctx.lineWidth = 10; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(lx, ly); ctx.lineTo(rx, ry); ctx.stroke();
    ctx.strokeStyle = "#161F30"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(lx, ly); ctx.lineTo(rx, ry); ctx.stroke();
    ctx.fillStyle = "#F2C56B"; ctx.beginPath(); ctx.arc(cx, pivotY, 11, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

    [
      { px: lx, py: ly, drop: leftDrop, lbl: actor.left_label || "LEFT", val: actor.left_value || "", icon: actor.left_icon, col: actor.left_accent === "gain" ? pal.gain : pal.loss },
      { px: rx, py: ry, drop: rightDrop, lbl: actor.right_label || "RIGHT", val: actor.right_value || "", icon: actor.right_icon, col: actor.right_accent === "loss" ? pal.loss : pal.gain },
    ].forEach((side) => {
      const maxDrop = Math.max(54, rect.y + rect.h - pivotY - Math.round(Math.abs(Math.sin(tilt)) * arm) - (side.icon ? 82 : 44));
      const panY = side.py + Math.min(96, maxDrop);
      const chainDx = Math.max(28, panHalf - 12);
      const sideW = Math.max(72, Math.floor(2 * Math.min(side.px - rect.x, rect.x + rect.w - side.px) - 8));
      ctx.strokeStyle = pal.muted; ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.moveTo(side.px, side.py); ctx.lineTo(side.px - chainDx, panY); ctx.moveTo(side.px, side.py); ctx.lineTo(side.px + chainDx, panY); ctx.stroke();
      if (side.icon) {
        if (side.drop > 0.02) {
          const dropOff = (1 - A.easeOutExpo(side.drop)) * 90;
          ctx.save(); ctx.globalAlpha *= Math.min(1, side.drop * 2.5);
          _drawPanObject(ctx, side.px, panY - dropOff, side.icon, side.col, isSlate);
          ctx.restore();
        }
        ctx.fillStyle = "#D4A33A"; ctx.strokeStyle = "#161F30"; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(side.px - panHalf, panY); ctx.quadraticCurveTo(side.px, panY + 18, side.px + panHalf, panY); ctx.closePath(); ctx.fill(); ctx.stroke();
        const lblW = Math.min(210, sideW, Math.max(120, Math.round(arm * 1.1)));
        text(ctx, side.val, side.px, panY + 48, lblW, { font: '700 30px "IBM Plex Mono", monospace', color: side.col, align: "center" });
        text(ctx, side.lbl, side.px, panY + 76, Math.min(lblW + 12, sideW), { font: '700 22px "IBM Plex Mono", monospace', color: pal.muted, align: "center" });
      } else {
        ctx.fillStyle = side.col; ctx.fillRect(side.px - panHalf, panY, panHalf * 2, 10);
        text(ctx, side.val, side.px, panY - 14, Math.min(196, sideW), { font: '700 30px "IBM Plex Mono", monospace', color: side.col, align: "center" });
        text(ctx, side.lbl, side.px, panY + 38, Math.min(224, sideW), { font: '700 22px "IBM Plex Mono", monospace', color: pal.muted, align: "center" });
      }
    });
    ctx.restore();
  }

  window.GrammarChartActors = { drawChartPlot, drawScaleRig };
})();
