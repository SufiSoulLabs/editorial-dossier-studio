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
  const WIPE_MODES = new Set(["crimson_slash", "paper_pull", "hard_ink_cut"]);

  function _worldPos(stage, idx) {
    if (Array.isArray(stage?.world_pos) && stage.world_pos.length === 2) {
      return [Number(stage.world_pos[0]) || 0, Number(stage.world_pos[1]) || 0];
    }
    return [idx * 1180, 0];
  }

  function _rectsUnion(rects) {
    if (!Array.isArray(rects) || !rects.length) return null;
    let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    for (const r of rects) {
      if (!r || !Number.isFinite(r.x) || !Number.isFinite(r.y) || !Number.isFinite(r.w) || !Number.isFinite(r.h) || r.w <= 0 || r.h <= 0) continue;
      if (r.x < x1) x1 = r.x; if (r.y < y1) y1 = r.y;
      if (r.x + r.w > x2) x2 = r.x + r.w; if (r.y + r.h > y2) y2 = r.y + r.h;
    }
    return x1 < x2 && y1 < y2 ? { x1, y1, x2, y2 } : null;
  }

  function _clampCueToUnion(scale, cx, cy, u, safe) {
    const safeCx = safe.x + safe.w / 2, safeCy = safe.y + safe.h / 2;
    if (!u) return { scale: 1.0, cx: safeCx, cy: safeCy };
    const bx1 = safe.x + 6, bx2 = safe.x2 - 6, by1 = safe.y + 6, by2 = safe.y2 - 6;
    const maxSafeScale = Math.max(
      1.0,
      Math.min((bx2 - bx1) / Math.max(1, u.x2 - u.x1), (by2 - by1) / Math.max(1, u.y2 - u.y1)),
    );
    const s = Math.min(Math.max(1.0, scale), maxSafeScale);
    if (s <= 1.0001) return { scale: 1.0, cx: safeCx, cy: safeCy };
    const cxMin = (s * u.x2 - bx2) / (s - 1), cxMax = (s * u.x1 - bx1) / (s - 1);
    const cyMin = (s * u.y2 - by2) / (s - 1), cyMax = (s * u.y1 - by1) / (s - 1);
    const clampedCx = cxMin <= cxMax ? Math.max(cxMin, Math.min(cxMax, cx)) : (cxMin + cxMax) / 2;
    const clampedCy = cyMin <= cyMax ? Math.max(cyMin, Math.min(cyMax, cy)) : (cyMin + cyMax) / 2;
    return { scale: s, cx: clampedCx, cy: clampedCy };
  }

  function _evalLane2CameraCue(stage, actorRects, frame, visibleRects) {
    const A = AE(), safe = GL().SAFE;
    const safeCx = safe.x + safe.w / 2, safeCy = safe.y + safe.h / 2;
    const baseUnion = _rectsUnion(visibleRects);
    let fallbackUnion = baseUnion;
    let curScale = 1.0, curCx = safeCx, curCy = safeCy;
    for (const bt of (stage.beats || [])) {
      const cue = bt.camera_cue;
      if (!cue || frame < bt.start_frame) continue;
      const dur = Math.max(6, Number(cue.dur_f || 16));
      const p = A.aeEase(A.clamp01((frame - bt.start_frame) / dur));
      const targetRect = cue.target && actorRects[cue.target] ? actorRects[cue.target] : null;
      const beatUnion = baseUnion || (targetRect ? _rectsUnion([targetRect]) : fallbackUnion);
      if (!baseUnion && targetRect) fallbackUnion = beatUnion;
      const reqScale = Math.min(1.18, Math.max(1.0, Number(cue.scale || 1.16)));
      const rawScale = cue.op === "pull_back" ? 1.0 : reqScale;
      const rawCx = cue.op === "pull_back" ? safeCx : (targetRect ? targetRect.cx : safeCx);
      const rawCy = cue.op === "pull_back" ? safeCy : (targetRect ? targetRect.cy + Number(cue.offset_y || 0) : safeCy);
      const goal = _clampCueToUnion(rawScale, rawCx, rawCy, beatUnion, safe);
      curScale = A.lerp(curScale, goal.scale, p);
      curCx = A.lerp(curCx, goal.cx, p);
      curCy = A.lerp(curCy, goal.cy, p);
    }
    return _clampCueToUnion(curScale, curCx, curCy, baseUnion || fallbackUnion, safe);
  }

  function computeSplitGlideProgress(layoutName, actors, stage, frame) {
    const companionSlot = layoutName === "split_lr" ? "right" : layoutName === "asymmetric_2_1" ? "aside" : null;
    if (!companionSlot) return 1;
    const comps = (actors || []).filter((a) => a.slot === companionSlot);
    if (!comps.length || comps.some((a) => !a.enter_beat)) return 1;
    const stStart = stage?.start_frame || 0;
    const beats = stage?.beats || [];
    const starts = comps.map((a) => beats.find((b) => b.beat_id === a.enter_beat)?.start_frame).filter((f) => typeof f === "number");
    if (!starts.length) return 1;
    const firstCompF = Math.min(...starts);
    if (firstCompF <= stStart) return 1;
    const glideStart = Math.max(stStart, firstCompF - 12);
    const glideDur = Math.max(1, firstCompF - glideStart);
    if (frame < glideStart) return 0;
    if (frame >= firstCompF) return 1;
    const A = AE();
    return A.aeEase(A.clamp01((frame - glideStart) / glideDur));
  }

  function _evalStageActors(stage, frame) {
    const sg = stage?.scene_graph;
    if (!sg) return { actorRects: {}, motions: {}, shakeAmp: 0, shakeRel: 99, rgbSplit: 0 };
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
        if (primarySlot && (!a.slot || a.slot === primarySlot || a.slot === "primary") && glideP < 0.999) {
          const centerX = Math.round(safe.x + (safe.w - r.w) / 2);
          const x = Math.round(A.lerp(centerX, r.x, glideP));
          r = Object.assign({}, r, { x, cx: Math.round(x + r.w / 2) });
        }
        actorRects[a.id] = r;
      }
      const m = GV().evalActorVerbs(a, stage, frame);
      motions[a.id] = m;
      if (m.shakeRel < 14 && (m.shakeAmp > shakeAmp || (m.shakeAmp === shakeAmp && m.shakeRel < shakeRel))) {
        shakeAmp = m.shakeAmp; shakeRel = m.shakeRel;
      }
      if (m.shakeRel < 6 && m.rgbSplit > rgbSplit) rgbSplit = m.rgbSplit;
    }
    const cueZooms = {};
    for (const bt of (stage.beats || [])) {
      const cue = bt.camera_cue;
      if (!cue || frame < bt.start_frame) continue;
      const p = A.aeEase(A.clamp01((frame - bt.start_frame) / Math.max(6, Number(cue.dur_f || 16))));
      const goal = cue.op === "pull_back" ? 1.0 : Math.min(1.18, Math.max(1.0, Number(cue.scale || 1.16)));
      for (const a of actors) if (a.type === "gouache_prop" && (cue.op === "pull_back" || !cue.target || cue.target === a.id)) cueZooms[a.id] = A.lerp(cueZooms[a.id] ?? 1.0, goal, p);
    }
    for (const [id, z] of Object.entries(cueZooms)) if (motions[id]) motions[id].cueZoom = z;
    return { actorRects, motions, shakeAmp, shakeRel, rgbSplit };
  }

  function _renderSceneGraphActors(ctx, stage, frame, isSlate, preEval) {
    const sg = stage.scene_graph;
    if (!sg) return;
    const safe = GL().SAFE;
    const actors = sg.actors || [];
    const { actorRects, motions } = preEval || _evalStageActors(stage, frame);

    const activeIntercut = actors.find((a) => a.type === "kinetic_intercut" && motions[a.id]?.alpha > 0.05);
    if (activeIntercut) {
      GA().renderActor(ctx, activeIntercut, actorRects[activeIntercut.id], actorRects, motions[activeIntercut.id], frame, true, stage);
      return;
    }

    // Lane-2 strictly clipped documentary camera_cue zoom clamped to all visible actors (Lane 1 + Lane 3 stay rock-steady!)
    const visibleRects = [];
    for (const a of actors) {
      if (a.type === "connector_arrow" || a.type === "kinetic_intercut") continue;
      if (!(motions[a.id]?.alpha > 0.05)) continue;
      const r = actorRects[a.id];
      if (r && Number.isFinite(r.x) && Number.isFinite(r.y) && Number.isFinite(r.w) && Number.isFinite(r.h) && r.w > 0 && r.h > 0) {
        visibleRects.push(r);
      }
    }
    const cue = _evalLane2CameraCue(stage, actorRects, frame, visibleRects);
    const zoomed = cue.scale > 1.002;
    ctx.save();
    if (zoomed) {
      ctx.beginPath(); ctx.rect(safe.x, safe.y - 6, safe.w, safe.h + 12); ctx.clip();
      ctx.translate(cue.cx, cue.cy); ctx.scale(cue.scale, cue.scale); ctx.translate(-cue.cx, -cue.cy);
    }
    for (const a of actors) if (a.type !== "connector_arrow" && a.type !== "kinetic_intercut") {
      const m = (zoomed && a.type === "gouache_prop" && motions[a.id]?.cueZoom > 1.002) ? Object.assign({}, motions[a.id], { cueZoom: Math.max(1.0, motions[a.id].cueZoom / cue.scale) }) : motions[a.id];
      GA().renderActor(ctx, a, actorRects[a.id], actorRects, m, frame, isSlate, stage);
    }
    for (const a of actors) if (a.type === "connector_arrow") GA().renderActor(ctx, a, null, actorRects, motions[a.id], frame, isSlate, stage);
    ctx.restore();
  }

  function _activeIntercutWorld(stage, motions) {
    for (const a of (stage?.scene_graph?.actors || [])) if (a.type === "kinetic_intercut" && motions[a.id]?.alpha > 0.05) return a.world_override || "slate";
    return null;
  }

  function _drawTransitionOverlay(ctx, mode, prog) {
    if (prog >= 1 || prog <= 0) return;
    const cols = { crimson_slash: ["#C62828", "#F2C56B"], paper_pull: ["#EFE9DC", "#C62828"], hard_ink_cut: ["#141F33", "#F2C56B"] }[mode];
    if (cols) AE().drawDiagonalWipe(ctx, prog, cols[0], cols[1]);
  }

  function renderStage(ctx, stage, frame, dir) {
    const A = AE(), stages = dir?.stages || [];
    const stIdx = Math.max(0, stages.findIndex((s) => s.stage_id === stage.stage_id));
    const prevStage = stIdx > 0 ? stages[stIdx - 1] : null;
    const nextStage = stIdx + 1 < stages.length ? stages[stIdx + 1] : null;
    const stRel = Math.max(0, frame - (stage.start_frame || 0));
    const stDur = Math.max(1, (stage.end_frame || 1) - (stage.start_frame || 0));
    const sg = stage.scene_graph || {};
    const transMode = stage.camera_transition || sg.camera_transition || (stIdx === 0 ? "cold_open" : "paper_pull");
    const nextMode = nextStage ? (nextStage.camera_transition || nextStage.scene_graph?.camera_transition || "paper_pull") : null;
    const tw = dir?.twist_silence_window_ms, ms = (frame / (dir?.fps || 30)) * 1000.0;
    const inVacuum = Boolean(tw && ms >= tw.start_ms && ms <= tw.end_ms);

    const curEval = _evalStageActors(stage, frame);
    const world = _activeIntercutWorld(stage, curEval.motions) || stage.world || "daylight";
    const isSlate = world === "slate";
    const [curWx, curWy] = _worldPos(stage, stIdx);
    const [prevWx, prevWy] = prevStage ? _worldPos(prevStage, stIdx - 1) : [curWx, curWy];
    const transFrames = CONTINUOUS_MODES.has(transMode) ? 18 : 7;
    const isContinuous = Boolean(prevStage && prevStage.scene_graph && CONTINUOUS_MODES.has(transMode) && stRel < transFrames);
    const tp = isContinuous ? A.aeEase(A.clamp01(stRel / transFrames)) : 1;
    const camWorldX = isContinuous ? A.lerp(prevWx, curWx, tp) : curWx, camWorldY = isContinuous ? A.lerp(prevWy, curWy, tp) : curWy;
    const baseZoom = transMode === "dolly" ? A.lerp(0.95, 1.02, A.easeOutExpo(stRel / Math.max(24, stDur)))
      : transMode === "zoom_detail" ? A.lerp(0.93, 1.05, A.easeOutExpo(stRel / 22)) : 1.0 + 0.024 * A.clamp01(stRel / Math.max(30, stDur));
    const cam = A.computeCamera(frame, { x: 0, y: 0, zoom: baseZoom, shakeAmp: curEval.shakeAmp, shakeRel: curEval.shakeRel, rgbSplit: curEval.rgbSplit });
    const bgCam = Object.assign({}, cam, { x: -(camWorldX % 1080) * 0.25, y: -(camWorldY % 1920) * 0.25 });

    const holdPrevChrome = Boolean(isContinuous && prevStage && tp < 0.5);
    const bgWorld = holdPrevChrome ? (prevStage.world || world) : world;
    const safe = GL().SAFE, safePivot = { cx: safe.x + safe.w / 2, cy: safe.y + safe.h / 2 };
    const fgCam = Object.assign({}, cam, { zoom: Math.min(1.0, cam.zoom) });

    // Cut-straddling split wipe [cut - 5f, cut + 7f]: old world right, new world revealed left under diagonal band
    const preLead = nextStage && nextMode && WIPE_MODES.has(nextMode) ? frame - ((nextStage.start_frame || 0) - 5) : 0;
    const hasPreWipe = preLead > 0 && preLead <= 5 && Boolean(nextStage?.scene_graph);
    const hasPostWipe = WIPE_MODES.has(transMode) && stIdx > 0 && stRel < 7 && Boolean(prevStage?.scene_graph);
    const wipeProg = hasPreWipe ? preLead / 12 : hasPostWipe ? (stRel + 5) / 12 : 0;
    const wipeMode = hasPreWipe ? nextMode : hasPostWipe ? transMode : null;

    const _storyK = (stObj, fAt, w, nxtObj) => {
      if (w === "slate" || typeof A.drawStoryLight !== "function") return 0;
      let k = nxtObj?.world === "slate" ? A.aeEase(A.clamp01((fAt - ((nxtObj.start_frame || 0) - 42)) / 42)) : 0;
      for (const bt of (stObj?.beats || [])) if (bt.light_shift && fAt >= bt.start_frame) k = Math.max(k, A.aeEase(A.clamp01((fAt - bt.start_frame) / 42)));
      return k;
    };
    const _drawWorldBg = (w, stObj, vac) => {
      if (w === "slate") A.drawSlateStudio(ctx, frame, bgCam, vac ? 1 : 0);
      else { A.drawDraftingPaper(ctx, frame, bgCam, w); if (stObj?.scene_graph?.horizon_y) A.drawStudioHorizon(ctx, stObj.scene_graph.horizon_y, bgCam, w); }
    };
    const _drawStageLayer = (stObj, fAt, w, ev, skipAudit, nxtObj) => {
      ctx.save();
      if (skipAudit) window.__AUDIT_SKIP_CANVAS_TEXT__ = true;
      _drawWorldBg(w, stObj, !skipAudit && inVacuum);
      ctx.save(); A.applyCam(ctx, fgCam, 1.0, safePivot);
      if (!skipAudit && inVacuum) ctx.globalAlpha *= 0.88;
      _renderSceneGraphActors(ctx, stObj, fAt, w === "slate", ev);
      ctx.restore();
      const sk = _storyK(stObj, fAt, w, nxtObj);
      if (sk > 0.01) A.drawStoryLight(ctx, sk);
      if (skipAudit) window.__AUDIT_SKIP_CANVAS_TEXT__ = false;
      ctx.restore();
    };

    if (wipeMode && typeof A.clipWipeRegion === "function") {
      const outSt = hasPreWipe ? stage : prevStage, inSt = hasPreWipe ? nextStage : stage;
      const outF = hasPreWipe ? frame : Math.max(prevStage.start_frame, (prevStage.end_frame || 1) - 1);
      const inF = hasPreWipe ? (nextStage.start_frame || 0) : frame;
      ctx.save(); A.clipWipeRegion(ctx, wipeProg, false);
      _drawStageLayer(outSt, outF, hasPreWipe ? world : (prevStage.world || "daylight"), hasPreWipe ? curEval : null, !hasPreWipe, inSt);
      ctx.restore();
      ctx.save(); A.clipWipeRegion(ctx, wipeProg, true);
      _drawStageLayer(inSt, inF, hasPreWipe ? (nextStage.world || "daylight") : world, hasPreWipe ? null : curEval, hasPreWipe, hasPreWipe ? null : nextStage);
      ctx.restore();
      _drawTransitionOverlay(ctx, wipeMode, wipeProg);
    } else {
      _drawWorldBg(bgWorld, stage, inVacuum);
      ctx.save(); A.applyCam(ctx, fgCam, 1.0, safePivot);
      if (isContinuous && prevStage) {
        window.__AUDIT_SKIP_CANVAS_TEXT__ = true;
        ctx.save(); ctx.translate(prevWx - camWorldX, prevWy - camWorldY);
        _renderSceneGraphActors(ctx, prevStage, Math.max(prevStage.start_frame, (prevStage.end_frame || 1) - 1), prevStage.world === "slate");
        ctx.restore(); window.__AUDIT_SKIP_CANVAS_TEXT__ = false;
      }
      ctx.save(); ctx.translate(curWx - camWorldX, curWy - camWorldY);
      if (isContinuous) window.__AUDIT_SKIP_CANVAS_TEXT__ = true;
      if (inVacuum) ctx.globalAlpha *= 0.88;
      _renderSceneGraphActors(ctx, stage, frame, isSlate, curEval);
      window.__AUDIT_SKIP_CANVAS_TEXT__ = false;
      ctx.restore(); ctx.restore();
      const sk = _storyK(stage, frame, bgWorld, nextStage);
      if (sk > 0.01) A.drawStoryLight(ctx, sk);
      if (wipeMode) _drawTransitionOverlay(ctx, wipeMode, wipeProg);
    }

    let overlayHtml = "";
    const twStage = tw?.beat_id ? stages.find((s) => (s.beats || []).some((b) => b.beat_id === tw.beat_id)) : null;
    const rawVac = (twStage?.scene_graph || sg).vacuum_label;
    if (inVacuum && rawVac !== "") {
      const vacW = (180 + 120 * Math.abs(Math.sin(frame * 0.25))).toFixed(0);
      const lbl = (rawVac || "AUDITING TRUE COST").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
      const lblCol = bgWorld === "slate" ? "" : ' style="color:#161F30;"', ruleCol = bgWorld === "slate" ? "" : "background:#8C5E08;";
      overlayHtml = `<div class="hud-safe vacuum-bar" style="top:340px;"><div class="vac-lbl tabular"${lblCol}>${lbl}</div><div class="vac-rule" style="width:${vacW}px;${ruleCol}"></div></div>`;
    }
    return { worldOverride: bgWorld, cam, overlayHtml, chromeStage: holdPrevChrome ? prevStage : stage, chromeStIdx: holdPrevChrome ? stIdx - 1 : stIdx };
  }

  function renderCover(ctx, dir) {
    const A = AE(), cover = dir?.cover || {}, world = cover.world || "daylight", isSlate = world === "slate", cam = A.computeCamera(0, {});
    if (isSlate) A.drawSlateStudio(ctx, 0, cam, 0);
    else { A.drawDraftingPaper(ctx, 0, cam, world); A.drawStudioHorizon(ctx, 1320, cam, world); }
    const actors = (cover.scene_graph || {}).actors || [], slots = GL().solveCoverSlots(actors), actorRects = {}, baseMotion = GV().defaultState();
    for (const a of actors) if (a.type !== "connector_arrow") actorRects[a.id] = slots[a.slot || "center"] || slots.center;
    for (const a of actors) if (a.type !== "connector_arrow") GA().renderActor(ctx, a, actorRects[a.id], actorRects, baseMotion, 0, isSlate);
    for (const a of actors) if (a.type === "connector_arrow") GA().renderActor(ctx, a, null, actorRects, baseMotion, 0, isSlate);
    A.applyPrintCraftPass(ctx, 0, cam, isSlate);
  }

  const api = { computeSplitGlideProgress, evalLane2CameraCue: _evalLane2CameraCue, renderStage, renderCover };
  if (typeof window !== "undefined") window.GrammarScene = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
