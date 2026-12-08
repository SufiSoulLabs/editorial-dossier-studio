/* v5.1 Layer 3: 6 Composable Motion Verbs (<= 160 lines).
 * Supports single verb, parallel composition, or sequence composition on any actor:
 *   drop_settle | ink_wipe | stamp_slam | xray_laser_scan | draw_trace | dim_spotlight
 */
(function () {
  "use strict";

  const { clamp01, easeOutExpo, aeEase, dampedSpring } =
    (typeof window !== "undefined" && window.AECore) || require("./ae_core.js");

  function defaultState() {
    return {
      dx: 0,
      dy: 0,
      scale: 1,
      rot: 0,
      alpha: 1,
      squash: 0,
      vx: 0,
      vy: 0,
      clipProg: 1,
      clipDir: "ltr",
      xraySplit: 0,
      traceProg: 1,
      countProg: 1,
      stampProg: 1,
      annotations: [],
      dustRel: -1,
      shakeAmp: 0,
      shakeRel: 99,
      rgbSplit: 0,
    };
  }

  function applyOneVerb(state, spec, relFrame, isBeatOverlay = false) {
    if (!spec || !spec.verb) return;
    const delay = Number(spec.delay_f || 0);
    const dur = Math.max(4, Number(spec.dur_f || 18));
    const f = relFrame - delay;
    const p = clamp01(f / dur);
    const v = spec.verb;

    if (v === "drop_settle") {
      const dist = Number(spec.distance_px || 260);
      if (f < 0) {
        if (!isBeatOverlay) {
          state.alpha = 0;
          state.dy -= dist;
        }
        return;
      }
      const fallF = Math.max(6, Math.round(dur * 0.55));
      if (f < fallF) {
        const ft = clamp01(f / fallF), air = 1 - ft * ft;
        const ant = f < 2 ? -Math.sin(((f + 1) / 3) * Math.PI) * 3.5 : 0;
        state.dy += -dist * air + ant;
        state.vy += (dist / fallF) * 2 * ft * 0.5;
        state.scale *= 1 + 0.055 * air;
        state.rot += -0.028 * air;
        if (!isBeatOverlay) state.alpha *= clamp01((f + 1) / 3);
      } else {
        const landF = f - fallF;
        state.squash += landF < 12 ? Math.sin(landF * 0.85) * Math.exp(-landF * 0.32) : 0;
        if (landF < 14) state.rot += Math.sin(landF * 0.72) * Math.exp(-landF * 0.34) * 0.022;
        state.dustRel = landF;
      }
    } else if (v === "ink_wipe") {
      state.clipDir = spec.dir || "ltr";
      if (f < 0) {
        if (!isBeatOverlay) {
          state.clipProg = 0;
          state.alpha = 0;
        }
        return;
      }
      state.clipProg = easeOutExpo(clamp01((f + 1) / dur));
    } else if (v === "stamp_slam") {
      if (f < 0) {
        if (!isBeatOverlay) {
          state.alpha = 0;
          state.stampProg = 0;
        }
        return;
      }
      const sp = dampedSpring(f, Math.min(14, dur), 0.52);
      state.scale *= 1.52 - 0.52 * sp;
      if (!isBeatOverlay) state.alpha *= clamp01((f + 1) / 3);
      state.countProg = easeOutExpo(clamp01((f + 1) / Math.max(12, dur)));
      state.stampProg = clamp01((f - 6) / 6);
      if (f < 14) {
        state.shakeAmp = Math.max(state.shakeAmp, Number(spec.shake_amp || 10));
        state.shakeRel = Math.min(state.shakeRel, f);
        state.rgbSplit = Math.max(state.rgbSplit, Number(spec.rgb_split || 7));
      }
    } else if (v === "xray_laser_scan") {
      const scanDur = Math.max(12, Number(spec.dur_f || 32));
      const sp = clamp01(f / scanDur);
      state.xraySplit = Math.max(state.xraySplit, aeEase(sp));
    } else if (v === "draw_trace") {
      state.traceProg = f <= 0 ? 0 : easeOutExpo(p);
    } else if (v === "ink_annotate") {
      if (f > 0) state.annotations.push({ spec, prog: easeOutExpo(p) });
    } else if (v === "dim_spotlight") {
      const targetAlpha = spec.focus ? 1.0 : Number(spec.dim_alpha ?? 0.24);
      const t = f <= 0 ? 0 : easeOutExpo(p);
      state.alpha *= 1.0 + (targetAlpha - 1.0) * t;
      if (spec.focus) state.scale *= 1.0 + 0.04 * t;
    }
  }

  function _collectVerbNames(node, out = new Set()) {
    if (!node) return out;
    if (Array.isArray(node)) { node.forEach((it) => _collectVerbNames(it, out)); return out; }
    if ((node.mode === "parallel" || node.mode === "sequence") && Array.isArray(node.items)) {
      node.items.forEach((it) => _collectVerbNames(it, out));
      return out;
    }
    if (node.verb) out.add(node.verb);
    return out;
  }

  function evalVerbNode(state, node, relFrame, isBeatOverlay = false) {
    if (!node) return;
    if (Array.isArray(node)) {
      node.forEach((item) => evalVerbNode(state, item, relFrame, isBeatOverlay));
      return;
    }
    if (node.mode === "parallel" && Array.isArray(node.items)) {
      const d0 = Number(node.delay_f || 0);
      node.items.forEach((item) => evalVerbNode(state, item, relFrame - d0, isBeatOverlay));
      return;
    }
    if (node.mode === "sequence" && Array.isArray(node.items)) {
      let offset = Number(node.delay_f || 0);
      for (const item of node.items) {
        evalVerbNode(state, item, relFrame - offset, isBeatOverlay);
        offset += Math.max(4, Number(item.dur_f || 14)) + Number(item.delay_f || 0);
      }
      return;
    }
    applyOneVerb(state, node, relFrame, isBeatOverlay);
  }

  function evalActorVerbs(actor, stage, frame) {
    const state = defaultState();
    const beats = stage.beats || [];
    const enterIdx = actor.enter_beat
      ? Math.max(0, beats.findIndex((b) => b.beat_id === actor.enter_beat))
      : 0;
    const rawStart = beats[enterIdx]?.start_frame ?? stage.start_frame ?? 0;
    // Pre-stage opening-stage Frame 0 actors so Frame 0 is NEVER blank even if B01 starts at frame 2
    const isOpenerActor = enterIdx === 0 && (stage.stage_id === "S1" || (stage.start_frame || 0) <= 4);
    const enterStart = isOpenerActor ? 0 : rawStart;

    if (frame < enterStart) {
      state.alpha = 0;
      return state;
    }
    let exitE = 0;
    if (actor.exit_beat) {
      const exIdx = beats.findIndex((b) => b.beat_id === actor.exit_beat);
      if (exIdx >= 0) {
        const exStart = beats[exIdx].start_frame;
        if (frame >= exStart) { state.alpha = 0; return state; }
        const exitWin = 5;
        if (exStart - frame < exitWin && exStart - enterStart >= exitWin + 4) {
          const u = clamp01(1 - (exStart - frame) / exitWin);
          exitE = u * u * u; // Asymmetric fast cubic ease-in exit (never scale(0))
        }
      }
    }

    const baseRel = isOpenerActor ? frame + 10 : (enterIdx === 0 ? (frame - enterStart) + 6 : frame - enterStart);
    if (actor.verbs) evalVerbNode(state, actor.verbs, baseRel, false);
    const enterBid = actor.enter_beat || beats[0]?.beat_id;
    const enterVerbs = _collectVerbNames(actor.verbs);

    // Evaluate any beat-triggered verb overlays (allows persistent stage mutations across beats!)
    for (const bt of beats) {
      if (frame < bt.start_frame) continue;
      const bVerbs = bt.verbs || bt.action?.verbs;
      if (!Array.isArray(bVerbs)) continue;
      for (const bv of bVerbs) {
        if (bv.actor === actor.id || bv.actor === "*") {
          if (enterBid && bt.beat_id === enterBid && bv.verb && enterVerbs.has(bv.verb)) continue;
          evalVerbNode(state, bv, frame - bt.start_frame, true);
        }
      }
    }
    if (exitE > 0) {
      state.alpha *= 1 - exitE;
      state.dy -= 12 * exitE;
      state.scale *= 1 - 0.05 * exitE;
    }
    return state;
  }

  const api = { defaultState, evalVerbNode, evalActorVerbs };
  if (typeof window !== "undefined") window.GrammarVerbs = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
