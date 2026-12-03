/* v5.1 Layer 4: Continuous Drafting Desk Camera & Zero-Code Universal Renderer (<= 215 lines).
 * Evaluates Frame = f(t, scene_graph) across shared world coordinates (pan|dolly|zoom_detail)
 * and crisp Noir/Daylight polarity transitions (crimson_slash|paper_pull|hard_ink_cut).
 */
(function () {
  "use strict";

  const AE = () => window.AECore;
  const GL = () => window.GrammarLayouts;
  const GV = () => window.GrammarVerbs;
  const GA = () => window.GrammarActors;

  const CONTINUOUS_MODES = new Set(["pan", "dolly", "zoom_detail"]);

  function _worldPos(stage, idx) {
    if (Array.isArray(stage?.world_pos) && stage.world_pos.length === 2) {
      return [Number(stage.world_pos[0]) || 0, Number(stage.world_pos[1]) || 0];
    }
    return [idx * 1180, 0];
  }

  function _evalLane2CameraCue(stage, actorRects, frame) {
    const A = AE(), safe = GL().SAFE;
    let curScale = 1.0, curCx = safe.x + safe.w / 2, curCy = safe.y + safe.h / 2;
    for (const bt of (stage.beats || [])) {
      const cue = bt.camera_cue;
      if (!cue || frame < bt.start_frame) continue;
      const dur = Math.max(6, Number(cue.dur_f || 16));
      const p = A.aeEase(A.clamp01((frame - bt.start_frame) / dur));
      const targetRect = cue.target && actorRects[cue.target] ? actorRects[cue.target] : null;
      const reqScale = Math.min(1.18, Math.max(1.0, Number(cue.scale || 1.16)));
      const maxSafeScale = targetRect && targetRect.w > safe.w * 0.82 ? 1.03 : reqScale;
      const goalScale = cue.op === "pull_back" ? 1.0 : Math.min(reqScale, maxSafeScale);
      const rawCx = cue.op === "pull_back" ? safe.x + safe.w / 2 : (targetRect ? targetRect.cx : safe.x + safe.w / 2);
      const rawCy = cue.op === "pull_back" ? safe.y + safe.h / 2 : (targetRect ? targetRect.cy + Number(cue.offset_y || 0) : safe.y + safe.h / 2);
      const padX = (safe.w / 2) / Math.max(1, goalScale), padY = (safe.h / 2) / Math.max(1, goalScale);
      const goalCx = Math.max(safe.x + padX, Math.min(safe.x2 - padX, rawCx));
      const goalCy = Math.max(safe.y + padY, Math.min(safe.y2 - padY, rawCy));
      curScale = A.lerp(curScale, goalScale, p);
      curCx = A.lerp(curCx, goalCx, p);
      curCy = A.lerp(curCy, goalCy, p);
    }
    return { scale: curScale, cx: curCx, cy: curCy };
  }

  function computeSplitGlideProgress(layoutName, actors, stage, frame) {
    const companionSlot = layoutName === "split_lr" ? "right" : layoutName === "asymmetric_2_1" ? "aside" : null;
    if (!companionSlot) return 1;
    const comp = (actors || []).find((a) => a.slot === companionSlot && a.enter_beat);
    if (!comp) return 1;
    const cb = (stage?.beats || []).find((b) => b.beat_id === comp.enter_beat);
    if (!cb) return 1;
    const stStart = stage?.start_frame || 0;
    if (cb.start_frame <= stStart) return 1;
    const glideStart = Math.max(stStart, cb.start_frame - 12);
    const glideDur = Math.max(1, cb.start_frame - glideStart);
    if (frame < glideStart) return 0;
    if (frame >= cb.start_frame) return 1;
    const A = AE();
    return A.aeEase(A.clamp01((frame - glideStart) / glideDur));
  }

  function _renderSceneGraphActors(ctx, stage, frame, isSlate) {
    const sg = stage.scene_graph;
    if (!sg) return { shakeAmp: 0, shakeRel: 99, rgbSplit: 0 };
    const A = AE(), safe = GL().SAFE;
    const actors = sg.actors || [];
    const layoutName = sg.layout || "solo_center";
    const slots = GL().solveLayout(layoutName, actors);
    const actorRects = {};
    const motions = {};
    let shakeAmp = 0, shakeRel = 99, rgbSplit = 0;

    // Pre-glide lone left/main actor from dead-center to left column over the 12f before right/aside arrives
    const primarySlot = layoutName === "split_lr" ? "left" : layoutName === "asymmetric_2_1" ? "main" : null;
    const glideP = computeSplitGlideProgress(layoutName, actors, stage, frame);

    for (const a of actors) {
      if (a.type !== "connector_arrow") {
        let r = slots[a.slot || "primary"] || slots.primary;
        if (primarySlot && a.slot === primarySlot && glideP < 0.999) {
          const centerX = Math.round(safe.x + (safe.w - r.w) / 2);
          const x = Math.round(A.lerp(centerX, r.x, glideP));
          r = Object.assign({}, r, { x, cx: Math.round(x + r.w / 2) });
        }
        actorRects[a.id] = r;
      }
      const m = GV().evalActorVerbs(a, stage, frame);
      motions[a.id] = m;
      if (m.shakeAmp > shakeAmp) { shakeAmp = m.shakeAmp; shakeRel = m.shakeRel; }
      if (m.rgbSplit > rgbSplit) rgbSplit = m.rgbSplit;
    }

    // Lane-2 strictly clipped documentary camera_cue zoom (Lane 1 masthead + Lane 3 captions stay rock-steady!)
    const cue = _evalLane2CameraCue(stage, actorRects, frame);
    const zoomed = cue.scale > 1.002;
    ctx.save();
    if (zoomed) {
      ctx.beginPath();
      ctx.rect(safe.x, safe.y - 6, safe.w, safe.h + 12);
      ctx.clip();
      ctx.translate(cue.cx, cue.cy);
      ctx.scale(cue.scale, cue.scale);
      ctx.translate(-cue.cx, -cue.cy);
    }

    const activeIntercut = actors.find((a) => a.type === "kinetic_intercut" && motions[a.id]?.alpha > 0.05);
    if (activeIntercut) {
      GA().renderActor(ctx, activeIntercut, actorRects[activeIntercut.id], actorRects, motions[activeIntercut.id], frame, true, stage);
      ctx.restore();
      return { shakeAmp, shakeRel, rgbSplit };
    }

    for (const a of actors) {
      if (a.type !== "connector_arrow" && a.type !== "kinetic_intercut") {
        GA().renderActor(ctx, a, actorRects[a.id], actorRects, motions[a.id], frame, isSlate, stage);
      }
    }
    for (const a of actors) {
      if (a.type === "connector_arrow") {
        GA().renderActor(ctx, a, null, actorRects, motions[a.id], frame, isSlate, stage);
      }
    }
    ctx.restore();
    return { shakeAmp, shakeRel, rgbSplit };
  }

  function _activeIntercutWorld(stage, frame) {
    const actors = stage?.scene_graph?.actors || [];
    for (const a of actors) {
      if (a.type !== "kinetic_intercut") continue;
      const m = GV().evalActorVerbs(a, stage, frame);
      if (m && m.alpha > 0.05) return a.world_override || "slate";
    }
    return null;
  }

  function _drawTransitionOverlay(ctx, mode, prog) {
    const A = AE();
    if (prog >= 1 || prog <= 0) return;
    if (mode === "crimson_slash") {
      A.drawDiagonalWipe(ctx, prog, "#C62828", "#F2C56B");
    } else if (mode === "paper_pull") {
      A.drawDiagonalWipe(ctx, prog, "#EFE9DC", "#C62828");
    } else if (mode === "hard_ink_cut") {
      A.drawDiagonalWipe(ctx, prog, "#141F33", "#F2C56B");
    }
  }

  function renderStage(ctx, stage, frame, dir) {
    const A = AE();
    const stages = dir?.stages || [];
    const stIdx = Math.max(0, stages.findIndex((s) => s.stage_id === stage.stage_id));
    const prevStage = stIdx > 0 ? stages[stIdx - 1] : null;
    const nextStage = stIdx + 1 < stages.length ? stages[stIdx + 1] : null;
    const stRel = Math.max(0, frame - (stage.start_frame || 0));
    const stDur = Math.max(1, (stage.end_frame || 1) - (stage.start_frame || 0));
    const sg = stage.scene_graph || {};
    const transMode = stage.camera_transition || sg.camera_transition || (stIdx === 0 ? "cold_open" : "paper_pull");
    const nextMode = nextStage ? (nextStage.camera_transition || nextStage.scene_graph?.camera_transition || "paper_pull") : null;

    const tw = dir?.twist_silence_window_ms;
    const ms = (frame / (dir?.fps || 30)) * 1000.0;
    const inVacuum = Boolean(tw && ms >= tw.start_ms && ms <= tw.end_ms);

    const intercutWorld = _activeIntercutWorld(stage, frame);
    const world = intercutWorld || stage.world || "daylight";
    const isSlate = world === "slate";
    const [curWx, curWy] = _worldPos(stage, stIdx);
    const [prevWx, prevWy] = prevStage ? _worldPos(prevStage, stIdx - 1) : [curWx, curWy];

    const transFrames = CONTINUOUS_MODES.has(transMode) ? 18 : 7;
    const isContinuous = Boolean(prevStage && prevStage.scene_graph && CONTINUOUS_MODES.has(transMode) && stRel < transFrames);
    const tp = isContinuous ? A.aeEase(A.clamp01(stRel / transFrames)) : 1;

    const camWorldX = isContinuous ? A.lerp(prevWx, curWx, tp) : curWx;
    const camWorldY = isContinuous ? A.lerp(prevWy, curWy, tp) : curWy;
    const baseZoom = transMode === "dolly"
      ? A.lerp(0.95, 1.02, A.easeOutExpo(stRel / Math.max(24, stDur)))
      : transMode === "zoom_detail"
      ? A.lerp(0.93, 1.05, A.easeOutExpo(stRel / 22))
      : 1.0 + 0.024 * A.clamp01(stRel / Math.max(30, stDur));

    const cam = A.computeCamera(frame, { x: 0, y: 0, zoom: baseZoom });
    const bgCam = Object.assign({}, cam, { x: -(camWorldX % 1080) * 0.25, y: -(camWorldY % 1920) * 0.25 });

    if (isSlate) {
      A.drawSlateStudio(ctx, frame, bgCam, inVacuum ? 1 : 0);
    } else {
      A.drawDraftingPaper(ctx, frame, bgCam, world);
      if (sg.horizon_y) A.drawStudioHorizon(ctx, sg.horizon_y, bgCam, world);
    }

    // Outgoing actors ALWAYS stay clamped alive >= cut (never erased into a blank frame during silence vacuum!)
    ctx.save();
    A.applyCam(ctx, cam, 1.0);
    if (isContinuous && prevStage) {
      window.__AUDIT_SKIP_CANVAS_TEXT__ = true;
      ctx.save();
      ctx.translate(prevWx - camWorldX, prevWy - camWorldY);
      _renderSceneGraphActors(ctx, prevStage, Math.max(prevStage.start_frame, (prevStage.end_frame || 1) - 1), prevStage.world === "slate");
      ctx.restore();
      window.__AUDIT_SKIP_CANVAS_TEXT__ = false;
    }
    ctx.save();
    ctx.translate(curWx - camWorldX, curWy - camWorldY);
    if (isContinuous) window.__AUDIT_SKIP_CANVAS_TEXT__ = true;
    if (inVacuum) ctx.globalAlpha *= 0.88;
    _renderSceneGraphActors(ctx, stage, frame, isSlate);
    window.__AUDIT_SKIP_CANVAS_TEXT__ = false;
    ctx.restore();
    ctx.restore();

    // Atomic cut-straddling wipes across [cut - 5f, cut + 7f] (12f total, peak opacity covers exact cut frame)
    if (nextStage && nextMode && !CONTINUOUS_MODES.has(nextMode)) {
      const preLead = frame - ((nextStage.start_frame || 0) - 5);
      if (preLead > 0 && preLead <= 5) _drawTransitionOverlay(ctx, nextMode, preLead / 12);
    }
    if (!CONTINUOUS_MODES.has(transMode) && stIdx > 0 && stRel < 7) {
      _drawTransitionOverlay(ctx, transMode, (stRel + 5) / 12);
    }

    let overlayHtml = "";
    const rawVac = sg.vacuum_label;
    if (inVacuum && rawVac !== "") {
      const vacW = (180 + 120 * Math.abs(Math.sin(frame * 0.25))).toFixed(0);
      const lbl = (rawVac || "AUDITING TRUE COST").replace(/</g, "&lt;");
      overlayHtml = `<div class="hud-safe vacuum-bar" style="top:340px;"><div class="vac-lbl tabular">${lbl}</div><div class="vac-rule" style="width:${vacW}px;"></div></div>`;
    }

    // Sync folio header swap cleanly to the pan midpoint (tp >= 0.5) so headers never flash 8f early
    const holdPrevChrome = Boolean(isContinuous && prevStage && tp < 0.5);
    return {
      worldOverride: holdPrevChrome ? (prevStage.world || world) : world,
      cam,
      overlayHtml,
      chromeStage: holdPrevChrome ? prevStage : stage,
      chromeStIdx: holdPrevChrome ? stIdx - 1 : stIdx,
    };
  }

  function renderCover(ctx, dir) {
    const A = AE();
    const cover = dir?.cover || {};
    const world = cover.world || "daylight";
    const isSlate = world === "slate";
    const cam = A.computeCamera(0, {});

    if (isSlate) A.drawSlateStudio(ctx, 0, cam, 0);
    else {
      A.drawDraftingPaper(ctx, 0, cam, world);
      A.drawStudioHorizon(ctx, 1320, cam, world);
    }

    const sg = cover.scene_graph || {};
    const actors = sg.actors || [];
    const slots = GL().solveCoverSlots(actors);
    const actorRects = {};
    for (const a of actors) {
      if (a.type !== "connector_arrow") actorRects[a.id] = slots[a.slot || "center"] || slots.center;
    }
    const baseMotion = GV().defaultState();
    for (const a of actors) {
      if (a.type !== "connector_arrow") {
        GA().renderActor(ctx, a, actorRects[a.id], actorRects, baseMotion, 0, isSlate);
      }
    }
    for (const a of actors) {
      if (a.type === "connector_arrow") {
        GA().renderActor(ctx, a, null, actorRects, baseMotion, 0, isSlate);
      }
    }
    A.applyPrintCraftPass(ctx, 0, cam, isSlate);
  }

  const api = { computeSplitGlideProgress, renderStage, renderCover };
  if (typeof window !== "undefined") window.GrammarScene = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
