/* v5.0 Hybrid 4-Stage AE Choreographer + Cover for ep002_memory_rewrite (<= 330 lines). */
(function () {
  "use strict";
  const AE = () => window.AECore, P = () => window.AEProps, MP = () => window.AEMemoryProps, HP = () => window.AEHybridProps, KW = () => window.KineticWidgets;

  function drawReelActor(ctx, x, y, scale, rotRad, opts = {}) {
    if (HP()?.hasProp("tape_reel")) {
      return HP().drawHybridProp(ctx, "tape_reel", x, y, Object.assign({ height: 265, scale, rotRad }, opts));
    }
    MP().drawFilmReel(ctx, x, y, scale, rotRad);
  }

  function stageS1(ctx, stage, frame) {
    const A = AE(), M = MP(), W = KW(), { activeIdx, rel } = W.beatState(stage, frame);
    const stRel = frame - stage.start_frame, isB1 = activeIdx === 0;
    const hiIdx = W.hasOp(stage, activeIdx, "highlight_row"), flipIdx = W.hasOp(stage, activeIdx, "strike_and_flip"), dimIdx = W.hasOp(stage, activeIdx, "dim_except_delta");
    const flipRel = flipIdx >= 0 ? frame - stage.beats[flipIdx].start_frame : -1, dimRel = dimIdx >= 0 ? frame - stage.beats[dimIdx].start_frame : -1;

    if (dimIdx >= 0) {
      const cam = A.computeCamera(frame, { zoom: 1.0 + 0.04 * A.easeOutExpo(dimRel / 18), shakeRel: dimRel, shakeAmp: 10, rgbSplit: 8 });
      A.drawSlateStudio(ctx, frame, cam, 0);
      if (HP()?.hasProp("tape_reel")) {
        ctx.save(); ctx.globalAlpha = 0.24;
        HP().drawHybridProp(ctx, "tape_reel", 718, 780, { height: 320, rotRad: -frame * 0.035, xrayOnly: true, shadow: false });
        ctx.restore();
      }
      ctx.fillStyle = "#C62828"; ctx.fillRect(72, 535, 6, 360);
      const p1 = A.dampedSpring(dimRel, 10, 0.56), p2 = A.dampedSpring(dimRel - 5, 10, 0.54), p3 = A.dampedSpring(dimRel - 10, 12, 0.52);
      const rgb = cam.rgbSplit > 0.4 ? `text-shadow:-${cam.rgbSplit.toFixed(1)}px 0 rgba(255,90,90,.85),${cam.rgbSplit.toFixed(1)}px 0 rgba(56,223,201,.85);` : "";
      if (stage.end_frame - frame < 8) A.drawDiagonalWipe(ctx, (8 - (stage.end_frame - frame)) / 8, "#C62828", "#EFE9DC");
      const html = `<div class="hud-safe kt-block" style="top:150px;"><div class="kt-sm" style="opacity:${A.clamp01(dimRel / 5).toFixed(2)};transform:translateY(${((1 - p1) * 32).toFixed(1)}px);">SYNAPTIC RECONSOLIDATION</div><div class="kt-big" style="${rgb}opacity:${A.clamp01((dimRel - 4) / 4).toFixed(2)};transform:scale(${(0.76 + 0.24 * p2).toFixed(3)});">Recall<br/>Unlocks<br/>The File.</div><div class="kt-pill tabular" style="opacity:${A.clamp01((dimRel - 9) / 4).toFixed(2)};transform:scale(${(0.62 + 0.38 * p3).toFixed(3)}) rotate(-2.5deg);">EDIT ON READ</div></div>`;
      return { worldOverride: "slate", cam, overlayHtml: html };
    }

    const cam = A.computeCamera(frame, { zoom: flipIdx >= 0 ? 1.0 + 0.05 * A.easeOutExpo(flipRel / 22) : 1.0 + 0.02 * A.clamp01(stRel / 90), shakeRel: flipIdx >= 0 ? flipRel : 99, shakeAmp: flipIdx >= 0 ? 7 : 0 });
    A.drawDraftingPaper(ctx, frame, cam, "daylight"); A.drawStudioHorizon(ctx, 1142, cam, "daylight");
    ctx.save(); A.applyCam(ctx, cam, 1.0);
    if (isB1) {
      const swing = Math.sin(stRel * 0.17) * 0.34 * Math.exp(-stRel * 0.032) + Math.sin(frame * 0.06) * 0.035;
      M.drawArchiveTag(ctx, 476, 610, swing, 1.08);
      drawReelActor(ctx, 758, 1005, 0.94, frame * 0.045);
    } else {
      const feedP = A.clamp01((frame - stage.beats[1].start_frame) / 22);
      const hiP = hiIdx >= 0 ? A.clamp01((frame - stage.beats[hiIdx].start_frame) / 14) : 0, flipP = flipIdx >= 0 ? A.clamp01(flipRel / 20) : 0;
      M.drawArchivalCard(ctx, 326, 560, feedP, { width: 392, height: 422, hiP, flipP, footerVal: flipP > 0.35 ? "OVERWRITTEN" : "INTACT" });
      const reelP = A.dampedSpring(Math.max(0, frame - stage.beats[1].start_frame - 6), 16, 0.56);
      drawReelActor(ctx, 742, 1002 + (1 - reelP) * 90, 0.98, frame * (flipP > 0.35 ? -0.09 : 0.05), { vy: (1 - reelP) * 45 });
      if (flipIdx >= 0) A.drawCurvedArrow(ctx, 514, 704, 646, 692, 698, 868, (flipRel - 8) / 14, "#C62828");
    }
    ctx.restore();

    let html = "";
    if (isB1) {
      const p = A.dampedSpring(rel, 14, 0.58), p2 = A.dampedSpring(rel - 4, 12, 0.62);
      html = `<div class="hud-safe tm-head" style="top:16px;"><div class="tm-clip"><div class="mega-serif" style="transform:translateY(${((1 - p) * 105).toFixed(1)}px);">MEMORY</div></div><div class="hook-contra tabular" style="opacity:${A.clamp01((rel - 3) / 5).toFixed(2)};transform:translateY(${((1 - p2) * 14).toFixed(1)}px) rotate(-1.2deg);">NOT A VIDEO ARCHIVE</div></div>`;
    } else if (flipIdx >= 0) {
      const sp = A.dampedSpring(flipRel, 12, 0.54);
      html = `<div class="hud-safe top-diff" style="top:14px;transform:scale(${(0.92 + 0.08 * sp).toFixed(3)});"><span class="td-old tabular">READ-ONLY</span><span class="td-arr">→</span><span class="td-new tabular" style="font-size:44px;">OVERWRITE</span><span class="td-tag tabular">EDIT ON READ</span></div>`;
    } else {
      html = `<div class="hud-safe badge-strip" style="top:20px;"><span class="pill-gain tabular">EXPECTED: LOCKED FILM VAULT</span></div>`;
    }
    return { worldOverride: null, cam, overlayHtml: html };
  }

  function stageS2(ctx, stage, frame) {
    const A = AE(), Pr = P(), M = MP(), W = KW(), { activeIdx } = W.beatState(stage, frame), stRel = frame - stage.start_frame;
    const b6Idx = W.hasOp(stage, activeIdx, "draw_series") === 0 && activeIdx >= 1 ? 1 : -1;
    const retIdx = W.hasOp(stage, activeIdx, "reticle_lock"), noteIdx = W.hasOp(stage, activeIdx, "type_footnote"), colIdx = W.hasOp(stage, activeIdx, "collapse_to_rules");
    const p0 = A.clamp01(stRel / 26), p1 = b6Idx >= 0 ? A.clamp01((frame - stage.beats[b6Idx].start_frame) / 26) : 0;
    const retRel = retIdx >= 0 ? frame - stage.beats[retIdx].start_frame : -1, noteRel = noteIdx >= 0 ? frame - stage.beats[noteIdx].start_frame : -1, colRel = colIdx >= 0 ? frame - stage.beats[colIdx].start_frame : -1;
    const cam = A.computeCamera(frame, { zoom: retIdx >= 0 && noteIdx < 0 ? 1.0 + 0.05 * A.clamp01(retRel / 26) : 1.0, y: noteIdx >= 0 ? 0 : 12 - 16 * p0 });

    if (colIdx >= 0) {
      A.drawSlateStudio(ctx, frame, cam, 0);
      ctx.save(); A.applyCam(ctx, cam, 1.0);
      if (HP()?.hasProp("brain_hippocampus")) {
        HP().drawHybridProp(ctx, "brain_hippocampus", 476, 884, { height: 385, shadow: false, xraySplit: A.aeEase(A.clamp01(colRel / 34)) });
      } else {
        M.drawArchivalCard(ctx, 476, 700, 0.94, { width: 356, height: 390, flipP: 1, footerVal: "RE-SAVING" });
      }
      ctx.restore();
      if (colRel < 8) A.drawDiagonalWipe(ctx, colRel / 8, "#C62828", "#F2C56B");
      const bP = A.dampedSpring(colRel, 10, 0.62);
      return { worldOverride: "slate", cam, overlayHtml: `<div class="hud-safe wit-banner dark" style="top:24px;transform:translateY(${((1 - bP) * 14).toFixed(1)}px);"><div class="wb-hl" style="color:#F8F5EE;font-size:62px;">Every recall opens a 6-hour edit window.</div></div>` };
    }

    A.drawDraftingPaper(ctx, frame, cam, "paper");
    A.drawStudioHorizon(ctx, noteIdx >= 0 ? 1008 : 1146, cam, "paper");
    ctx.save(); A.applyCam(ctx, cam, 1.0);
    if (noteIdx >= 0) {
      const hP = 0.72 + 0.28 * A.dampedSpring(noteRel, 11, 0.56);
      if (HP()?.hasProp("brain_hippocampus")) {
        HP().drawHybridProp(ctx, "brain_hippocampus", 476, 838 + Math.sin(noteRel * 0.14) * 5, {
          height: 315, scale: hP, rotRad: Math.sin(noteRel * 0.09) * 0.025,
          specimenLabel: "SPECIMEN 02  //  RECONSOLIDATION WINDOW (6 HRS)", specimenProg: A.clamp01(noteRel / 10),
        });
      } else { M.drawSynapseBridge(ctx, 476, 822, A.clamp01(noteRel / 12), frame); }
    } else {
      const cols = [{ x: 200, yr: "DAY 1" }, { x: 384, yr: "YR 1" }, { x: 568, yr: "YR 2" }, { x: 752, yr: "YR 3" }], floorY = 1138;
      ctx.strokeStyle = "rgba(22,31,48,0.10)"; ctx.lineWidth = 1.2; ctx.setLineDash([4, 6]);
      cols.forEach((c) => { ctx.beginPath(); ctx.moveTo(c.x, 575); ctx.lineTo(c.x, floorY + 24); ctx.stroke(); });
      ctx.setLineDash([]);
      cols.forEach((c, ci) => {
        const bRel = stRel - ci * 7; if (bRel < 0) return;
        const fallT = A.clamp01(bRel / 12), landRel = bRel - 12;
        const curY = fallT < 1 ? A.lerp(floorY - 460, floorY, fallT * fallT) : floorY;
        const squash = landRel >= 0 && landRel < 10 ? Math.sin(landRel * 0.9) * Math.exp(-landRel * 0.35) : 0;
        M.drawPolaroidGen(ctx, c.x, curY, ci, squash);
        if (landRel >= 0 && landRel < 16) Pr.drawDustPuffs(ctx, c.x, floorY + 6, landRel);
        ctx.fillStyle = "#434E63"; ctx.font = '700 19px "IBM Plex Mono", monospace'; ctx.textAlign = "center"; ctx.fillText(c.yr, c.x, floorY + 46);
      });
      const ptsConf = [[200, 622], [384, 628], [568, 634], [752, 640]], ptsAcc = [[200, 634], [384, 712], [568, 792], [752, 872]];
      const drawCurve = (pts, prog, col, shade) => {
        if (prog <= 0.01) return null;
        const segs = pts.length - 1, pos = prog * segs, idx = Math.min(segs - 1, Math.floor(pos)), frac = pos - idx;
        const ex = A.lerp(pts[idx][0], pts[idx + 1][0], frac), ey = A.lerp(pts[idx][1], pts[idx + 1][1], frac);
        if (shade) {
          ctx.fillStyle = "rgba(198,40,40,0.14)"; ctx.beginPath(); ctx.moveTo(ptsConf[0][0], ptsConf[0][1]);
          for (let i = 1; i <= idx; i++) ctx.lineTo(ptsConf[i][0], ptsConf[i][1]);
          ctx.lineTo(ex, A.lerp(ptsConf[idx][1], ptsConf[idx + 1][1], frac)); ctx.lineTo(ex, ey);
          for (let i = idx; i >= 0; i--) ctx.lineTo(pts[i][0], pts[i][1]);
          ctx.closePath(); ctx.fill();
        }
        ctx.strokeStyle = col; ctx.lineWidth = 6.5; ctx.lineCap = "round"; ctx.lineJoin = "round";
        ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
        for (let i = 1; i <= idx; i++) ctx.lineTo(pts[i][0], pts[i][1]);
        ctx.lineTo(ex, ey); ctx.stroke();
        ctx.fillStyle = col; ctx.beginPath(); ctx.arc(ex, ey, 9, 0, Math.PI * 2); ctx.fill();
        return { x: ex, y: ey };
      };
      drawCurve(ptsConf, A.easeOutExpo(p0), "#8C5E08", false);
      const tipAcc = b6Idx >= 0 ? drawCurve(ptsAcc, A.easeOutExpo(p1), "#C62828", true) : null;
      if (tipAcc) {
        const lockP = retIdx >= 0 ? A.clamp01(retRel / 12) : 0;
        ctx.strokeStyle = "#C62828"; ctx.lineWidth = 2.6;
        ctx.beginPath(); ctx.arc(tipAcc.x, tipAcc.y, A.lerp(34, 20, lockP), 0, Math.PI * 2); ctx.stroke();
        if (retIdx >= 0) {
          const flagP = A.dampedSpring(retRel, 12, 0.6), pulse = (retRel % 22) / 22;
          ctx.strokeStyle = `rgba(198,40,40,${(0.75 * (1 - pulse)).toFixed(2)})`;
          ctx.beginPath(); ctx.arc(tipAcc.x, tipAcc.y, 22 + pulse * 44, 0, Math.PI * 2); ctx.stroke();
          ctx.save(); ctx.globalAlpha = A.clamp01(retRel / 5); ctx.translate(tipAcc.x - 166, tipAcc.y - 34 + (1 - flagP) * 10);
          ctx.fillStyle = "#C62828"; Pr.roundRect(ctx, 0, 0, 142, 34, 3); ctx.fill();
          ctx.fillStyle = "#FFFFFF"; ctx.font = '700 17px "IBM Plex Mono", monospace'; ctx.textAlign = "center"; ctx.fillText("DRIFT -40%", 71, 22); ctx.restore();
        }
      }
    }
    ctx.restore();

    if (stRel < 6) A.drawDiagonalWipe(ctx, 0.5 + stRel / 12, "#EFE9DC", "#C62828");
    const confV = Math.round(90 * A.easeOutExpo(p0)), driftV = Math.round(40 * A.easeOutExpo(p1));
    const col2 = b6Idx >= 0
      ? `<div class="sp-box hot"><div class="sp-k tabular">3-YEAR FACTUAL DRIFT</div><div class="sp-n tabular" style="color:var(--day-loss);">-${driftV}%</div></div>`
      : `<div class="sp-box pending"><div class="sp-k tabular">3-YEAR FACTUAL DRIFT</div><div class="sp-pending tabular">AUDITING…</div></div>`;
    const nP = noteIdx >= 0 ? A.dampedSpring(noteRel, 10, 0.62) : 1;
    const html = noteIdx >= 0
      ? `<div class="hud-safe wit-banner" style="top:18px;transform:translateY(${((1 - nP) * 12).toFixed(1)}px);"><div class="wb-hl">Not a broken brain.</div><div class="wb-sub tabular">FIG 2. NADER ET AL. (NATURE, 2000)</div></div>`
      : `<div class="hud-safe stat-pair" style="top:10px;"><div class="sp-box"><div class="sp-k tabular">SUBJECTIVE CONFIDENCE</div><div class="sp-n tabular" style="color:var(--day-brass);">${confV}%</div></div>${col2}</div>`;
    return { worldOverride: null, cam, overlayHtml: html };
  }

  function stageS3(ctx, stage, frame, dir) {
    const A = AE(), Pr = P(), W = KW(), { activeIdx } = W.beatState(stage, frame), rows = stage.payload?.rows || [];
    const seqIdx = W.hasOp(stage, activeIdx, "reveal_rows_sequential"), heroIdx = W.hasOp(stage, activeIdx, "hero_lock_and_stamp"), glowIdx = W.hasOp(stage, activeIdx, "glow_pin");
    const tw = dir.twist_silence_window_ms, ms = (frame / 30.0) * 1000.0, inVacuum = tw && ms >= tw.start_ms && ms <= tw.end_ms;
    const seqRel = seqIdx >= 0 ? Math.max(0, frame - stage.beats[seqIdx].start_frame) : 0;
    const seqDur = seqIdx >= 0 ? Math.max(24, stage.beats[seqIdx].end_frame - stage.beats[seqIdx].start_frame) : 80;
    const heroRel = heroIdx >= 0 ? Math.max(0, frame - stage.beats[heroIdx].start_frame) : 0;
    const cam = A.computeCamera(frame, {
      zoom: heroIdx >= 0 ? 1.0 + 0.04 * A.easeOutExpo(heroRel / 25) : 1.0 + 0.05 * A.clamp01(seqRel / seqDur),
      shakeRel: heroIdx >= 0 ? heroRel : 99, shakeAmp: heroIdx >= 0 ? 12 : 0, rgbSplit: heroIdx >= 0 ? 9 : 0,
    });
    A.drawSlateStudio(ctx, frame, cam, inVacuum ? 1 : 0);

    ctx.save(); A.applyCam(ctx, cam, 1.0);
    if (heroIdx >= 0) {
      Pr.drawShockwaveAndSplatter(ctx, 476, 720, heroRel);
      if (glowIdx >= 0) {
        const gRel = Math.max(0, frame - stage.beats[glowIdx].start_frame);
        const gens = [
          { y: "1998", v: "100%", h: 164, c: "rgba(248,245,238,0.85)" }, { y: "2005", v: "72%", h: 120, c: "rgba(242,197,107,0.82)" },
          { y: "2012", v: "46%", h: 80, c: "rgba(242,197,107,0.62)" }, { y: "2019", v: "21%", h: 42, c: "rgba(255,107,87,0.75)" },
          { y: "TODAY", v: "0% RAW", h: 12, c: "#FF6B57" },
        ];
        ctx.fillStyle = "rgba(242,197,107,0.92)"; ctx.font = '700 20px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
        ctx.fillText("ORIGINAL FIDELITY REMAINING  //  RECALL DECAY", 476, 944);
        gens.forEach((b, i) => {
          if (gRel < i * 4) return;
          const bp = A.dampedSpring(gRel - i * 4, 11, 0.62), bx = 176 + i * 150, bh = b.h * bp;
          ctx.fillStyle = b.c; Pr.roundRect(ctx, bx - 44, 1140 - bh, 88, Math.max(6, bh), 4); ctx.fill();
          ctx.fillStyle = i === 4 ? "#FF6B57" : "#F8F5EE"; ctx.font = '700 20px "IBM Plex Mono", monospace'; ctx.fillText(b.v, bx, 1140 - bh - 12);
          ctx.fillStyle = "#B8C4D8"; ctx.font = '600 18px "IBM Plex Mono", monospace'; ctx.fillText(b.y, bx, 1168);
        });
      } else {
        const lP = A.easeOutExpo(A.clamp01((heroRel - 6) / 14));
        if (lP > 0.02) {
          ctx.save(); ctx.globalAlpha = lP; ctx.strokeStyle = "rgba(242,197,107,0.34)"; ctx.lineWidth = 1.4;
          ctx.beginPath(); ctx.moveTo(136, 946); ctx.lineTo(816, 946); ctx.moveTo(136, 1074); ctx.lineTo(816, 1074); ctx.stroke();
          [["ORIGINAL", "1998", "#F2C56B"], ["WINDOW", "6 HRS", "#FF6B57"], ["ACTIVE FILE", "COPY #47", "#FF6B57"]].forEach(([k, v, c], idx) => {
            const ix = 226 + idx * 250;
            ctx.fillStyle = "#B8C4D8"; ctx.font = '700 16px "IBM Plex Mono", monospace'; ctx.textAlign = "center"; ctx.fillText(k, ix, 996);
            ctx.fillStyle = c; ctx.font = '700 36px "IBM Plex Mono", monospace'; ctx.fillText(v, ix, 1044);
          });
          ctx.restore();
        }
      }
    } else if (!inVacuum && seqIdx >= 0) {
      const pBar = A.clamp01(seqRel / (seqDur * 0.85)), barW = 740, barX = 106, barY = 980;
      ctx.strokeStyle = "rgba(242,197,107,0.55)"; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.moveTo(220, 882); ctx.lineTo(220, 912); ctx.lineTo(732, 912); ctx.lineTo(732, 882); ctx.moveTo(476, 912); ctx.lineTo(476, 962); ctx.stroke();
      ctx.fillStyle = "rgba(255,255,255,0.08)"; Pr.roundRect(ctx, barX, barY, barW, 38, 4); ctx.fill();
      ctx.fillStyle = "#FF6B57"; Pr.roundRect(ctx, barX, barY, Math.max(8, barW * A.easeOutExpo(pBar)), 38, 4); ctx.fill();
      const copyN = Math.max(1, Math.round(47 * A.easeOutExpo(pBar)));
      ctx.fillStyle = "#F8F5EE"; ctx.font = '700 42px "IBM Plex Mono", monospace'; ctx.textAlign = "center";
      ctx.fillText(`RECALL GENERATION: COPY #${String(copyN).padStart(2, "0")}`, 476, barY + 96);
    }
    ctx.restore();

    let html = "";
    if (heroIdx >= 0) {
      const hP = A.dampedSpring(heroRel, 12, 0.52), stP = A.dampedSpring(heroRel - 7, 10, 0.5);
      const copyN = Math.max(1, Math.round(1 + 46 * A.easeOutExpo(A.clamp01(heroRel / 12))));
      const rgb = cam.rgbSplit > 0.4 ? `text-shadow:-${cam.rgbSplit.toFixed(1)}px 0 rgba(255,90,90,.8),${cam.rgbSplit.toFixed(1)}px 0 rgba(56,223,201,.8);` : "";
      html = `<div class="hud-safe" style="position:absolute;left:12px;right:12px;top:${glowIdx >= 0 ? 48 : 88}px;"><div class="slam-card" style="transform:translate(${cam.shakeX.toFixed(1)}px,${cam.shakeY.toFixed(1)}px) scale(${(1.55 - 0.55 * hP).toFixed(3)});"><div class="sc-eye tabular">ACTIVE MEMORY FILE</div><div class="sc-num tabular" style="font-size:120px;${rgb}">COPY #${copyN}</div><div class="sc-stamp tabular" style="opacity:${A.clamp01((heroRel - 6) / 4).toFixed(2)};transform:rotate(-4.5deg) scale(${(1.6 - 0.6 * stP).toFixed(3)});">ORIGINAL OVERWRITTEN</div>${glowIdx >= 0 ? `<div class="yr-ticker tabular">COPY OF A COPY OF A COPY</div>` : ""}</div></div>`;
    } else if (inVacuum) {
      html = `<div class="hud-safe vacuum-bar" style="top:340px;"><div class="vac-lbl tabular">OVERWRITING ORIGINAL</div><div class="vac-rule" style="width:${(180 + 120 * Math.abs(Math.sin(frame * 0.25))).toFixed(0)}px;"></div></div>`;
    } else {
      const slips = rows.map((r, i) => {
        const rRel = seqRel - Math.floor((i / Math.max(1, rows.length)) * seqDur * 0.62), p = rRel >= 0 ? A.dampedSpring(rRel, 12, 0.58) : 0;
        const col = r.accent === "loss" ? "var(--day-loss)" : "var(--day-ink)";
        return `<div class="ae-slip" style="opacity:${A.clamp01(rRel / 5).toFixed(2)};transform:translateX(${((1 - p) * (i % 2 === 0 ? -1 : 1) * 260).toFixed(1)}px) rotate(${[-1.4, 1.2, -0.8][i]}deg);"><span class="tabular">${W.esc(r.label)}</span><span class="tabular" style="color:${col};font-size:32px;">${W.esc(r.value)}</span></div>`;
      }).join("");
      html = `<div class="hud-safe slips-wrap" style="top:42px;">${slips}</div>`;
    }
    return { worldOverride: null, cam, overlayHtml: html };
  }

  function stageS4(ctx, stage, frame) {
    const A = AE(), M = MP(), W = KW(), { activeIdx } = W.beatState(stage, frame), stRel = frame - stage.start_frame;
    const quoteIdx = W.hasOp(stage, activeIdx, "dim_and_quote"), loopPrimeIdx = W.hasOp(stage, activeIdx, "stage_loop_prime");
    const qRel = quoteIdx >= 0 ? frame - stage.beats[quoteIdx].start_frame : -1, lpRel = loopPrimeIdx >= 0 ? frame - stage.beats[loopPrimeIdx].start_frame : -1;
    const cam = A.computeCamera(frame, { zoom: 1.0 + 0.03 * A.clamp01(stRel / 90) });
    A.drawDraftingPaper(ctx, frame, cam, "daylight");
    if (quoteIdx < 0 && loopPrimeIdx < 0) A.drawStudioHorizon(ctx, 1072, cam, "daylight");

    ctx.save(); A.applyCam(ctx, cam, 1.0);
    if (loopPrimeIdx >= 0) {
      M.drawArchivalCard(ctx, 476, 512, A.clamp01(lpRel / 24), { width: 394, height: 428, flipP: 1, modeVal: "OVERWRITE", footerLabel: "CURRENT STATUS", footerVal: "LIVE DRAFT" });
    } else if (quoteIdx >= 0) {
      const barP = A.easeOutExpo(A.clamp01((qRel - 3) / 14));
      if (barP > 0.02) {
        const halfW = 350 * barP, topY = 964, h = 64;
        ctx.fillStyle = "#162135"; ctx.fillRect(476 - halfW, topY, halfW, h);
        ctx.fillStyle = "#FFFDF8"; ctx.fillRect(476, topY, halfW, h);
        ctx.strokeStyle = "rgba(22,31,48,0.26)"; ctx.lineWidth = 1.4; ctx.strokeRect(476, topY, halfW, h);
        ctx.fillStyle = "#8C5E08"; ctx.fillRect(474, topY - 12, 4, h + 24);
        if (barP > 0.55) {
          ctx.textAlign = "center"; ctx.font = '700 18px "IBM Plex Mono", monospace';
          ctx.fillStyle = "#F2C56B"; ctx.fillText("STATIC ARCHIVE", 476 - halfW * 0.5, topY + 38);
          ctx.fillStyle = "#0B7A6E"; ctx.fillText("LIVING DRAFT", 476 + halfW * 0.5, topY + 38);
          ctx.fillStyle = "#434E63"; ctx.font = '700 16px "IBM Plex Mono", monospace';
          ctx.fillText("FIG 4.  ADAPTIVE MEMORY MODEL  //  BUILT FOR TOMORROW", 476, topY + h + 38);
        }
      }
    } else {
      const leftDrop = A.clamp01((stRel - 8) / 18), rightDrop = A.clamp01((stRel - 34) / 18);
      const tiltL = -0.24 * A.dampedSpring(Math.max(0, stRel - 14), 20, 0.48), tiltR = 0.10 * A.dampedSpring(Math.max(0, stRel - 40), 22, 0.50);
      M.drawMemoryScale(ctx, 476, 910, tiltL + tiltR + (stRel > 68 ? Math.sin((stRel - 68) * 0.14) * 0.012 : 0), leftDrop, rightDrop, A.clamp01((stRel - 56) / 16));
    }
    ctx.restore();

    if (stRel < 11) A.drawIrisWipe(ctx, stRel / 11, "#162135");
    if (quoteIdx >= 0 && qRel < 10) A.drawDiagonalWipe(ctx, qRel / 10, "#EFE9DC", "#C62828");

    let html = "";
    if (loopPrimeIdx >= 0) {
      html = `<div class="hud-safe badge-strip" style="top:18px;"><span class="pill-dark tabular">COGNITIVE ARCHIVE // DOSSIER #002</span></div>`;
    } else if (quoteIdx >= 0) {
      const qP = A.dampedSpring(Math.max(0, qRel - 2), 13, 0.62), ulW = (A.easeOutExpo(A.clamp01((qRel - 6) / 16)) * 100).toFixed(1);
      html = `<div class="hud-safe thesis-ae" style="top:145px;opacity:${A.clamp01((qRel - 1) / 5).toFixed(2)};transform:translateY(${((1 - qP) * 20).toFixed(1)}px);"><div class="th-l1" style="font-size:84px;">NOT AN ARCHIVE</div><div class="th-bar" style="width:${ulW}%;"></div><div class="th-l2" style="font-size:84px;color:var(--day-ink);">A LIVING DRAFT</div><div class="th-sub tabular">MEMORY EDITS THE PAST TO GUIDE TOMORROW</div></div>`;
    } else {
      const showL = stRel >= 8, showR = stRel >= 34, pL = showL ? A.dampedSpring(stRel - 8, 12, 0.62) : 0, pR = showR ? A.dampedSpring(stRel - 34, 12, 0.62) : 0;
      const pulse = stRel > 68 ? 1.0 + 0.045 * Math.sin((stRel - 68) * 0.22) : 1.0;
      html = `<div class="hud-safe scale-cards" style="top:16px;">${showL ? `<div class="sc-p loss" style="opacity:${A.clamp01((stRel - 8) / 4).toFixed(2)};transform:translateY(${((1 - pL) * 20).toFixed(1)}px);"><div class="sp-k tabular">PAST ARCHIVE</div><div class="sp-v tabular" style="font-size:48px;">RIGID</div><div class="sp-s tabular">STATIC RECORD</div></div>` : `<div></div>`}${showR ? `<div class="sc-p gain" style="opacity:${A.clamp01((stRel - 34) / 4).toFixed(2)};transform:translateY(${((1 - pR) * 20).toFixed(1)}px);"><div class="sp-k tabular">FUTURE MODEL</div><div class="sp-v tabular" style="font-size:46px;">ADAPTIVE</div><div class="sp-b tabular" style="transform:scale(${pulse.toFixed(3)});">BUILT TO GUIDE</div></div>` : `<div></div>`}</div>`;
    }
    return { worldOverride: null, cam, overlayHtml: html };
  }

  function renderCover(ctx) {
    const A = AE(), M = MP(), cam = A.computeCamera(0, {});
    A.drawDraftingPaper(ctx, 0, cam, "daylight"); A.drawStudioHorizon(ctx, 1315, cam, "daylight");
    M.drawArchivalCard(ctx, 355, 955, 1.0, { width: 344, height: 424, hiP: 1, flipP: 1, footerVal: "OVERWRITTEN" });
    drawReelActor(ctx, 742, 1188, 1.04, 0.35);
    M.drawArchiveTag(ctx, 845, 760, 0.14, 0.84);
    A.applyPrintCraftPass(ctx, 0, cam, false);
  }

  function renderStage(ctx, stage, frame, dir) {
    if (stage.stage_id === "S1") return stageS1(ctx, stage, frame);
    if (stage.stage_id === "S2") return stageS2(ctx, stage, frame);
    if (stage.stage_id === "S3") return stageS3(ctx, stage, frame, dir);
    return stageS4(ctx, stage, frame);
  }

  window.AEMemory = { renderStage, renderCover };
})();
