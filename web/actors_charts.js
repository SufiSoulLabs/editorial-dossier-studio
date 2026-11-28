/* v5.1 Layer 1B: Data & Physics Actors — chart_plot (line|bar|waterfall) & scale_rig (<= 205 lines). */
(function () {
  "use strict";

  const AE = () => window.AECore;
  const P = () => window.AEProps;
  const MT = () => window.GrammarActors.drawMeasuredText;

  function _palette(isSlate) {
    return isSlate
      ? {
          card: "rgba(18,28,44,0.92)", border: "rgba(242,197,107,0.28)", ink: "#F8F5EE",
          muted: "#B8C4D8", gold: "#F2C56B", loss: "#FF6B57", gain: "#3AD2BE", grid: "rgba(255,255,255,0.09)",
        }
      : {
          card: "#FFFDF8", border: "rgba(22,31,48,0.18)", ink: "#161F30",
          muted: "#4A566B", gold: "#8C5E08", loss: "#C62828", gain: "#0B7A6E", grid: "rgba(22,31,48,0.10)",
        };
  }

  function _barColor(accent, pal) {
    if (accent === "loss") return pal.loss;
    if (accent === "gain") return pal.gain;
    if (accent === "brass" || accent === "gold") return pal.gold;
    return pal.ink;
  }

  function _beatStart(stage, beatId) {
    if (!beatId || !stage?.beats) return -1;
    const b = stage.beats.find((x) => x.beat_id === beatId);
    return b ? b.start_frame : -1;
  }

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

    if (kind === "waterfall") {
      const steps = actor.steps || [];
      const maxVal = Math.max(1, ...steps.map((s) => Math.abs(Number(s.value || 0))));
      const n = Math.max(1, steps.length);
      const colW = plotW / n;
      const barW = Math.min(84, colW * 0.64);
      let running = 0;
      let prevEndY = y0 + plotH;

      steps.forEach((st, i) => {
        const bStart = _beatStart(stage, st.enter_beat);
        let segP = bStart >= 0
          ? (frame < bStart ? 0 : A.clamp01((frame - bStart - Number(st.delay_f || 0)) / 14))
          : A.clamp01((trace * n - i * 0.72) / 0.95);
        const cx = x0 + colW * (i + 0.5);
        const val = Number(st.value || 0);
        let topV = 0, botV = 0;
        if (st.type === "start" || st.type === "total") {
          topV = Math.max(0, val); botV = 0;
          running = val;
        } else {
          const nextRun = running + val;
          topV = Math.max(running, nextRun);
          botV = Math.min(running, nextRun);
          running = nextRun;
        }
        const yTop = y0 + plotH - (topV / maxVal) * (plotH - 36);
        const yBot = y0 + plotH - (botV / maxVal) * (plotH - 36);
        const curH = Math.max(4, (yBot - yTop) * A.easeOutExpo(segP));
        const drawY = st.type === "delta" && val < 0 ? yTop : yBot - curH;

        if (i > 0 && segP > 0.05) {
          ctx.strokeStyle = pal.muted; ctx.lineWidth = 1.2; ctx.setLineDash([3, 3]);
          ctx.beginPath(); ctx.moveTo(cx - colW + barW / 2, prevEndY); ctx.lineTo(cx - barW / 2, prevEndY); ctx.stroke();
          ctx.setLineDash([]);
        }
        if (segP > 0.02) {
          ctx.fillStyle = _barColor(st.accent, pal);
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
        prevEndY = st.type === "delta" && val < 0 ? yBot : yTop;
      });
    } else if (kind === "bar") {
      const bars = actor.bars || actor.steps || [];
      const maxVal = Math.max(1, ...bars.map((b) => Math.abs(Number(b.value || 0))));
      const n = Math.max(1, bars.length);
      const colW = plotW / n, barW = Math.min(82, colW * 0.62);
      bars.forEach((b, i) => {
        const segP = A.clamp01((trace * n - i * 0.65) / 0.9);
        const cx = x0 + colW * (i + 0.5);
        const bh = Math.max(4, ((Number(b.value || 0) / maxVal) * (plotH - 36)) * A.easeOutExpo(segP));
        if (segP > 0.02) {
          ctx.fillStyle = _barColor(b.accent, pal);
          Pr.roundRect(ctx, cx - barW / 2, y0 + plotH - bh, barW, bh, 3);
          ctx.fill();
          text(ctx, b.display || String(b.value), cx, y0 + plotH - bh - 10, colW + 6, {
            font: '700 20px "IBM Plex Mono", monospace', color: pal.ink, align: "center",
          });
        }
        text(ctx, b.label || "", cx, y0 + plotH + 26, colW - 4, {
          font: '700 15px "IBM Plex Mono", monospace', color: pal.muted, align: "center",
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
        ctx.strokeStyle = _barColor(s.accent, pal);
        ctx.lineWidth = 5; ctx.lineCap = "round"; ctx.lineJoin = "round";
        ctx.beginPath(); ctx.moveTo(coords[0][0], coords[0][1]);
        for (let i = 1; i <= idx; i++) ctx.lineTo(coords[i][0], coords[i][1]);
        ctx.lineTo(ex, ey); ctx.stroke();
        ctx.fillStyle = _barColor(s.accent, pal);
        ctx.beginPath(); ctx.arc(ex, ey, 7, 0, Math.PI * 2); ctx.fill();
        if (s.end_label && trace > 0.7) {
          text(ctx, s.end_label, ex - 10, ey - 14, 180, {
            font: '700 17px "IBM Plex Mono", monospace', color: _barColor(s.accent, pal), align: "right",
          });
        }
      });
    }
    ctx.restore();
  }

  function drawScaleRig(ctx, actor, rect, motion, isSlate) {
    const text = MT(), pal = _palette(isSlate);
    const trace = motion.traceProg ?? 1;
    const lw = Number(actor.left_weight ?? 1.0), rw = Number(actor.right_weight ?? 0.6);
    const targetTilt = Math.max(-0.24, Math.min(0.24, (rw - lw) * 0.24));
    const tilt = targetTilt * trace;
    const cx = rect.cx, baseY = rect.y + rect.h - 28, pivotY = rect.y + Math.round(rect.h * 0.34);
    const arm = Math.min(240, Math.floor(rect.w * 0.34));

    ctx.save();
    // Ground shadow + stepped brass base + pillar
    ctx.fillStyle = isSlate ? "rgba(0,0,0,0.34)" : "rgba(22,31,48,0.14)";
    ctx.beginPath(); ctx.ellipse(cx, baseY + 6, 130, 14, 0, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#B48323"; ctx.strokeStyle = "#161F30"; ctx.lineWidth = 2.2;
    ctx.fillRect(cx - 86, baseY - 18, 172, 18); ctx.strokeRect(cx - 86, baseY - 18, 172, 18);
    ctx.fillRect(cx - 52, baseY - 32, 104, 14); ctx.strokeRect(cx - 52, baseY - 32, 104, 14);
    ctx.fillRect(cx - 9, pivotY, 18, baseY - 32 - pivotY); ctx.strokeRect(cx - 9, pivotY, 18, baseY - 32 - pivotY);

    // Beam
    const lx = cx - Math.cos(tilt) * arm, ly = pivotY - Math.sin(tilt) * arm;
    const rx = cx + Math.cos(tilt) * arm, ry = pivotY + Math.sin(tilt) * arm;
    ctx.strokeStyle = "#D4A33A"; ctx.lineWidth = 10; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(lx, ly); ctx.lineTo(rx, ry); ctx.stroke();
    ctx.strokeStyle = "#161F30"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(lx, ly); ctx.lineTo(rx, ry); ctx.stroke();
    ctx.fillStyle = "#F2C56B"; ctx.beginPath(); ctx.arc(cx, pivotY, 11, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

    // Two hanging pans + value cards (heavier pan sits strictly lower!)
    [
      { px: lx, py: ly, lbl: actor.left_label || "LEFT", val: actor.left_value || "", col: pal.loss },
      { px: rx, py: ry, lbl: actor.right_label || "RIGHT", val: actor.right_value || "", col: pal.gain },
    ].forEach((side) => {
      const panY = side.py + 88;
      ctx.strokeStyle = pal.muted; ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.moveTo(side.px, side.py); ctx.lineTo(side.px - 56, panY); ctx.moveTo(side.px, side.py); ctx.lineTo(side.px + 56, panY); ctx.stroke();
      ctx.fillStyle = side.col; ctx.fillRect(side.px - 74, panY, 148, 10);
      text(ctx, side.val, side.px, panY - 14, 176, {
        font: '700 28px "IBM Plex Mono", monospace', color: side.col, align: "center",
      });
      text(ctx, side.lbl, side.px, panY + 34, 184, {
        font: '700 15px "IBM Plex Mono", monospace', color: pal.muted, align: "center",
      });
    });
    ctx.restore();
  }

  window.GrammarChartActors = { drawChartPlot, drawScaleRig };
})();
