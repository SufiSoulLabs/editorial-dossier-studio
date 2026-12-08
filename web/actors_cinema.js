/* v5.4 Cinema Sub-Scene Actors (<= 220 lines):
 * - kinetic_intercut: full-bleed Noir typography slam + crimson bar + ghosted X-Ray prop watermark
 * - drawThesisPlaque: ep002-grade 3-beat closer plaque + animated divider + dual toggle bar
 * - evalMutationState: shared beat-triggered card/plate mutation helper (READ-ONLY -> OVERWRITE)
 */
(function () {
  "use strict";

  const AE = () => window.AECore;
  const P = () => window.AEProps;
  const HP = () => window.AEHybridProps;
  const MT = () => window.GrammarActors.drawMeasuredText;
  const T = () => window.GrammarTheme || (typeof require === "function" ? require("./theme.js") : null);

  function beatStart(stage, beatId) {
    if (!beatId || !stage?.beats) return -1;
    const b = stage.beats.find((x) => x.beat_id === beatId);
    return b ? b.start_frame : -1;
  }

  function evalMutationState(actor, stage, frame) {
    const mStart = beatStart(stage, actor?.mutate_beat);
    if (mStart < 0 || frame < mStart) return { active: false, rel: -1, prog: 0 };
    const rel = frame - mStart;
    return { active: true, rel, prog: AE().clamp01(rel / 16) };
  }

  function computeThesisPlaquePhases(actor, stage, frame) {
    const A = AE();
    const beats = stage?.beats || [];
    const foundIdx = actor?.enter_beat ? beats.findIndex((b) => b.beat_id === actor.enter_beat) : 0;
    const enterIdx = foundIdx >= 0 ? foundIdx : 0;
    const rem = beats.slice(enterIdx);
    const startF = rem[0]?.start_frame ?? (stage?.start_frame || 0);
    let quoteStart, toggleStart, lockStart;
    if (rem.length >= 3) {
      quoteStart = rem[0].start_frame;
      toggleStart = rem[1].start_frame;
      lockStart = rem[2].start_frame;
    } else if (rem.length === 2) {
      quoteStart = rem[0].start_frame;
      toggleStart = rem[1].start_frame;
      lockStart = rem[1].start_frame + 12;
    } else {
      quoteStart = startF;
      toggleStart = startF + 3;
      lockStart = startF + 18;
    }
    const quoteRel = Math.max(0, frame - quoteStart);
    const ulProg = A.easeOutExpo(A.clamp01((quoteRel - 5) / 14));
    const citationAlpha = frame < toggleStart ? 0 : A.easeOutExpo(A.clamp01((frame - toggleStart) / 12));
    const toggleProg = frame < toggleStart ? 0 : A.easeOutExpo(A.clamp01((frame - toggleStart) / 14));
    const lockProg = frame < lockStart ? 0 : A.easeOutExpo(A.clamp01((frame - lockStart) / 12));
    return { quoteRel, ulProg, citationAlpha, toggleProg, lockProg, starts: { quoteStart, toggleStart, lockStart } };
  }

  function drawKineticIntercut(ctx, actor, rect, stage, frame) {
    const A = AE(), Pr = P(), text = MT();
    const startF = actor.enter_beat ? beatStart(stage, actor.enter_beat) : (stage?.start_frame || 0);
    const rel = Math.max(0, frame - (startF >= 0 ? startF : 0));
    const p1 = A.dampedSpring(rel, 10, 0.56);
    const p2 = A.dampedSpring(rel - 4, 10, 0.54);
    const p3 = A.dampedSpring(rel - 9, 12, 0.52);

    ctx.save();
    // Optional ghosted X-Ray prop watermark spinning/floating behind Noir typography
    if (actor.watermark_prop && HP()?.hasProp(actor.watermark_prop)) {
      ctx.save();
      ctx.globalAlpha *= 0.24 * A.clamp01((rel + 1) / 6);
      const rot = actor.watermark_spin ? -frame * Number(actor.watermark_spin) : Math.sin(frame * 0.05) * 0.04;
      HP().drawHybridProp(ctx, actor.watermark_prop, rect.x + rect.w * 0.74, rect.cy + 16, {
        height: 310, maxWidth: 320, rotRad: rot, xrayOnly: true, shadow: false, isSlate: true,
      });
      ctx.restore();
    }

    // Crimson vertical editorial accent bar (ep002 00:11 signature)
    const barH = Math.min(360, rect.h * 0.54) * A.easeOutExpo(A.clamp01((rel + 2) / 10));
    ctx.fillStyle = "#C62828";
    ctx.fillRect(rect.x + 8, rect.cy - barH / 2, 6, barH);

    // Giant Instrument Serif multi-line slam with brief RGB split impact
    const rawLines = String(actor.headline || "").split(/\n|\\n/).filter(Boolean);
    const fSize = Math.min(108, Math.max(66, Number(actor.font_size || 92)));
    const lh = Math.round(fSize * 1.04);
    const hlStart = rect.cy - Math.round((rawLines.length * lh) / 2) + Math.round(fSize * 0.62);
    const rgb = rel < 8 ? (8 - rel) * 0.9 : 0;

    // Kicker eyebrow positioned above line 1 so 2-line and 3-line headlines never collide
    if (actor.kicker) {
      const curY = Math.max(rect.y + 32, hlStart - Math.round(fSize * 0.9) - 24);
      ctx.save();
      ctx.globalAlpha *= A.clamp01((rel + 2) / 5);
      text(ctx, actor.kicker, rect.cx, curY + (1 - p1) * 24, rect.w - 48, {
        font: '700 22px "IBM Plex Mono", monospace', color: "#F2C56B", align: "center",
      });
      ctx.restore();
    }

    ctx.save();
    ctx.globalAlpha *= A.clamp01((rel + 1) / 4);
    ctx.translate(rect.cx, rect.cy);
    const sc = 0.78 + 0.22 * p2;
    ctx.scale(sc, sc);
    ctx.translate(-rect.cx, -rect.cy);
    rawLines.forEach((ln, i) => {
      const ly = hlStart + i * lh;
      if (rgb > 0.5) {
        text(ctx, ln, rect.cx - rgb, ly, rect.w - 56, {
          font: `400 ${fSize}px "Instrument Serif", Georgia, serif`, color: "rgba(255,90,90,0.75)", skipAudit: true,
        });
        text(ctx, ln, rect.cx + rgb, ly, rect.w - 56, {
          font: `400 ${fSize}px "Instrument Serif", Georgia, serif`, color: "rgba(56,223,201,0.75)", skipAudit: true,
        });
      }
      text(ctx, ln, rect.cx, ly, rect.w - 56, {
        font: `400 ${fSize}px "Instrument Serif", Georgia, serif`, color: "#FAF7F0",
      });
    });
    ctx.restore();

    // Tilted crimson rubber stamp pill below headline
    if (actor.stamp && rel >= 8) {
      const stAlpha = A.clamp01((rel - 8) / 4);
      const stScale = 0.64 + 0.36 * p3;
      const pillY = hlStart + rawLines.length * lh + 34;
      ctx.save();
      ctx.globalAlpha *= stAlpha;
      ctx.translate(rect.cx, pillY);
      ctx.rotate(-0.044);
      ctx.scale(stScale, stScale);
      const pw = Math.min(rect.w - 80, Math.max(220, String(actor.stamp).length * 16 + 52));
      ctx.fillStyle = "#C62828";
      Pr.roundRect(ctx, -pw / 2, -24, pw, 48, 3);
      ctx.fill();
      text(ctx, actor.stamp, 0, 8, pw - 24, {
        font: '700 24px "IBM Plex Mono", monospace', color: "#FFFFFF",
      });
      ctx.restore();
    }
    ctx.restore();
  }

  function drawThesisPlaque(ctx, actor, rect, stage, frame, isSlate) {
    const A = AE(), text = MT(), th = T();
    const ph = computeThesisPlaquePhases(actor, stage, frame);
    const rel = ph.quoteRel;
    const qP = A.dampedSpring(Math.max(0, rel - 1), 13, 0.62);
    const pal = th.getSurfacePalette(isSlate);
    const effAcc = actor.accent || "loss";
    const ink = pal.ink, muted = pal.muted, accent = th.accentColor(effAcc, isSlate);

    ctx.save();
    ctx.globalAlpha *= A.clamp01((rel + 1) / 5);
    const maxF = rect.h < 420 ? Math.max(40, Math.floor((rect.h - 170) / 3)) : 90;
    const fSize = Math.min(maxF, Math.max(Math.min(58, maxF), Number(actor.font_size || 78)));
    const minTopY = rect.y + Math.round(fSize * 0.9) + (actor.eyebrow ? 34 : 12);
    const topY = Math.max(minTopY, rect.y + Math.round(rect.h * 0.22)) + (1 - qP) * 20;
    const parts = String(actor.quote || "").split(/\n|\\n|>/).map((s) => s.trim()).filter(Boolean);
    const l1 = parts[0] || "";
    const l2 = parts[1] || "";

    if (actor.eyebrow) {
      text(ctx, actor.eyebrow, rect.cx, topY - fSize * 0.9, rect.w - 36, {
        font: '700 22px "IBM Plex Mono", monospace', color: accent,
      });
    }
    text(ctx, l1, rect.cx, topY, rect.w - 36, { font: `400 ${fSize}px "Instrument Serif", Georgia, serif`, color: ink });
    const barW = Math.min(rect.w - 72, 540) * ph.ulProg;
    ctx.fillStyle = accent;
    ctx.fillRect(rect.cx - barW / 2, topY + 22, barW, 4);
    if (l2) {
      text(ctx, l2, rect.cx, topY + fSize + 28, rect.w - 36, {
        font: `400 ${fSize}px "Instrument Serif", Georgia, serif`, color: ink,
      });
    }
    const subY = topY + (l2 ? fSize + 68 : 66);
    if (actor.citation && ph.citationAlpha > 0.02) {
      ctx.save();
      ctx.globalAlpha *= ph.citationAlpha;
      text(ctx, actor.citation, rect.cx, subY, rect.w - 40, {
        font: '700 22px "IBM Plex Mono", monospace', color: muted,
      });
      ctx.restore();
    }

    // Beat-staged 2-half toggle bar: expands on Phase 1 (toggleStart), locks toggle_right on Phase 2 (lockStart)
    if (actor.toggle_left && actor.toggle_right && ph.toggleProg > 0.02) {
      const barP = ph.toggleProg;
      const halfW = Math.min(340, Math.floor((rect.w - 48) / 2)) * barP;
      const bh = rect.h < 420 ? 52 : 62;
      const by = Math.max(subY + 24, Math.min(rect.y + rect.h - bh - 48, subY + 54));
      const locked = ph.lockProg > 0.02;
      const lockFill = th.accentColor(effAcc, false);
      ctx.fillStyle = "#162135"; ctx.fillRect(rect.cx - halfW, by, halfW, bh);
      ctx.fillStyle = "#FFFDF8"; ctx.fillRect(rect.cx, by, halfW, bh);
      ctx.strokeStyle = "rgba(22,31,48,0.26)"; ctx.lineWidth = 1.4;
      ctx.strokeRect(rect.cx - halfW, by, halfW * 2, bh);
      if (locked) {
        ctx.save();
        ctx.globalAlpha *= ph.lockProg;
        ctx.fillStyle = lockFill; ctx.fillRect(rect.cx, by, halfW, bh);
        ctx.strokeStyle = isSlate ? "#F2C56B" : "#161F30"; ctx.lineWidth = 2.5;
        ctx.strokeRect(rect.cx, by, halfW, bh);
        ctx.restore();
      }
      ctx.fillStyle = "#8C5E08"; ctx.fillRect(rect.cx - 2, by - 10, 4, bh + 20);
      if (barP > 0.55) {
        const ty = by + Math.round(bh * 0.61);
        text(ctx, actor.toggle_left, rect.cx - halfW * 0.5, ty, halfW - 16, {
          font: '700 18px "IBM Plex Mono", monospace', color: locked ? "#B8C4D8" : "#F2C56B",
        });
        text(ctx, actor.toggle_right, rect.cx + halfW * 0.5, ty, halfW - 16, {
          font: '700 18px "IBM Plex Mono", monospace', color: locked ? "#FFFFFF" : "#0B7A6E",
        });
      }
    }
    ctx.restore();
  }

  function drawMutateBanner(ctx, banner, cx, topY, maxW, prog) {
    if (!banner || prog <= 0.02) return;
    const Pr = P(), text = MT();
    ctx.save();
    ctx.globalAlpha *= Math.min(1, prog * 2.2);
    const pillW = Math.min(maxW, 440);
    ctx.fillStyle = "#162135";
    Pr.roundRect(ctx, cx - pillW / 2, topY - 40, pillW, 34, 3);
    ctx.fill();
    const label = banner.old && banner.next ? `${banner.old} -> ${banner.next}` : (banner.tag || "UPDATED");
    text(ctx, label, cx, topY - 17, pillW - 20, {
      font: '700 18px "IBM Plex Mono", monospace', color: "#F2C56B",
    });
    ctx.restore();
  }

  function drawHangingTag(ctx, actor, rect, frame) {
    const text = MT();
    const swing = Math.sin(frame * 0.14) * 0.14 * Math.exp(-Math.min(frame, 80) * 0.025) + Math.sin(frame * 0.05) * 0.02;
    ctx.save(); ctx.translate(rect.cx, rect.y + 10); ctx.rotate(swing);
    ctx.strokeStyle = "#8C5E08"; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, 28); ctx.stroke();
    ctx.translate(0, 28);
    ctx.save();
    ctx.shadowColor = "rgba(72,46,24,0.22)"; ctx.shadowBlur = 18; ctx.shadowOffsetX = 4; ctx.shadowOffsetY = 10;
    ctx.fillStyle = "#162135"; ctx.strokeStyle = "#F2C56B"; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.moveTo(-84, 18); ctx.lineTo(0, 0); ctx.lineTo(84, 18); ctx.lineTo(84, 94); ctx.lineTo(-84, 94); ctx.closePath();
    ctx.fill(); ctx.restore(); ctx.stroke();
    ctx.strokeStyle = "rgba(242,197,107,0.52)"; ctx.lineWidth = 1.4; ctx.setLineDash([5, 4]);
    ctx.strokeRect(-74, 24, 148, 62); ctx.setLineDash([]);
    ctx.fillStyle = "#D9C9A0"; ctx.strokeStyle = "#8C6A24"; ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.arc(0, 14, 6.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    text(ctx, actor.title || "AUDIT", 0, 54, 144, { font: '700 21px "IBM Plex Mono", monospace', color: "#FFFFFF" });
    if (actor.subtitle) text(ctx, actor.subtitle, 0, 78, 144, { font: '700 13px "IBM Plex Mono", monospace', color: "#F2C56B" });
    ctx.restore();
  }

  function drawColdOpenHeadline(ctx, actor, rect, isSlate) {
    // Frame-0 scroll-stopper: opacity=1.0 at t=0.0s, zero fade-in from blank, <=4 bold frameless serif words
    const text = MT(), th = T(), pal = th.getSurfacePalette(isSlate);
    const ink = isSlate ? "#FAF7F0" : pal.ink;
    const accent = th.accentColor(actor.accent || "loss", isSlate);
    const raw = String(actor.headline_serif || actor.quote || actor.value || "").trim();
    const words = raw.split(/\s+/).filter(Boolean).slice(0, 4);
    const label = words.join(" ");
    const fSize = Math.min(104, Math.max(76, Number(actor.headline_size || actor.font_size || 96)));
    ctx.save();
    ctx.globalAlpha = 1.0;
    const baseY = rect.cy + Math.round(fSize * 0.28);
    text(ctx, label, rect.cx, baseY, rect.w - 16, {
      font: `400 ${fSize}px "Instrument Serif", Georgia, serif`, color: ink,
    });
    const ruleW = Math.min(rect.w * 0.42, 280);
    ctx.fillStyle = accent;
    ctx.fillRect(rect.cx - ruleW / 2, Math.min(rect.y + rect.h - 10, baseY + 22), ruleW, 4);
    ctx.restore();
  }

  const api = {
    beatStart, evalMutationState, computeThesisPlaquePhases,
    drawKineticIntercut, drawThesisPlaque, drawMutateBanner, drawHangingTag, drawColdOpenHeadline,
  };
  if (typeof window !== "undefined") window.GrammarCinemaActors = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
