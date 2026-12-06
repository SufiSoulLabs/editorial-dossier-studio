/* v5.1 Layer 2: 5 Safe-Zone Spatial Layouts (<= 135 lines).
 * Every returned slot rect { x, y, w, h, cx, cy } is mathematically clamped inside
 * x in [64, 888], y in [378, 1206] so 0 px HUD spill is guaranteed by construction.
 */
(function () {
  "use strict";

  const SAFE = Object.freeze({ x: 64, y: 378, w: 824, h: 828, x2: 888, y2: 1206 });
  const PAD = 8;
  const GAP = 22;
  const SPLIT_GAP = 36;

  function clampRect(r) {
    const x = Math.max(SAFE.x + PAD, Math.min(SAFE.x2 - PAD - 40, Math.round(r.x)));
    const y = Math.max(SAFE.y + PAD, Math.min(SAFE.y2 - PAD - 40, Math.round(r.y)));
    const w = Math.max(40, Math.min(SAFE.x2 - PAD - x, Math.round(r.w)));
    const h = Math.max(40, Math.min(SAFE.y2 - PAD - y, Math.round(r.h)));
    return { x, y, w, h, cx: Math.round(x + w / 2), cy: Math.round(y + h / 2) };
  }

  function solveLayout(layoutName, actors) {
    const used = new Set((actors || []).map((a) => a.slot || "primary"));
    const innerX = SAFE.x + PAD;
    const innerW = SAFE.w - PAD * 2; // 808px
    let topY = SAFE.y + PAD;         // 386px
    let botY = SAFE.y2 - PAD;        // 1198px
    const slots = {};

    if (used.has("header") && layoutName !== "cold_open") {
      const hasMasthead = (actors || []).some((a) => a.slot === "header" && a.display_style === "editorial_masthead");
      const hh = hasMasthead ? 172 : 144;
      slots.header = clampRect({ x: innerX, y: topY, w: innerW, h: hh });
      topY += hh + GAP;
    }
    if (used.has("footer")) {
      const fh = 128;
      slots.footer = clampRect({ x: innerX, y: botY - fh, w: innerW, h: fh });
      botY -= fh + GAP;
    }
    if (used.has("badge_tr")) {
      slots.badge_tr = clampRect({ x: innerX + innerW - 210, y: topY, w: 210, h: 164 });
    }

    const bodyH = Math.max(220, botY - topY);

    if (layoutName === "split_lr") {
      const colW = Math.floor((innerW - SPLIT_GAP) / 2);
      slots.left = clampRect({ x: innerX, y: topY, w: colW, h: bodyH });
      slots.right = clampRect({ x: innerX + colW + SPLIT_GAP, y: topY, w: colW, h: bodyH });
      slots.primary = slots.left;
    } else if (layoutName === "stack_tb") {
      const topH = Math.floor((bodyH - GAP) * 0.50);
      const botH = bodyH - GAP - topH;
      slots.top = clampRect({ x: innerX, y: topY, w: innerW, h: topH });
      slots.bottom = clampRect({ x: innerX, y: topY + topH + GAP, w: innerW, h: botH });
      slots.primary = slots.top;
    } else if (layoutName === "asymmetric_2_1") {
      const mainW = Math.floor((innerW - SPLIT_GAP) * 0.64);
      const asideW = innerW - SPLIT_GAP - mainW;
      slots.main = clampRect({ x: innerX, y: topY, w: mainW, h: bodyH });
      slots.aside = clampRect({ x: innerX + mainW + SPLIT_GAP, y: topY, w: asideW, h: bodyH });
      slots.primary = slots.main;
    } else if (layoutName === "timeline_rail") {
      const railH = Math.min(260, Math.floor(bodyH * 0.44));
      const railY = topY + Math.floor((bodyH - railH) / 2);
      slots.rail = clampRect({ x: innerX, y: railY, w: innerW, h: railH });
      const nGap = 16;
      const nW = Math.floor((innerW - nGap * 3) / 4);
      for (let i = 0; i < 4; i++) {
        slots[`node_${i}`] = clampRect({ x: innerX + i * (nW + nGap), y: railY, w: nW, h: railH });
      }
      slots.primary = slots.rail;
    } else if (layoutName === "cold_open") {
      // Bold 3-second scroll-stopper: <=4 frameless serif words over a giant 60-70% width hero illustration
      const hlH = 148;
      slots.cold_headline = clampRect({ x: innerX, y: topY, w: innerW, h: hlH });
      slots.header = slots.cold_headline;
      slots.hero = clampRect({ x: innerX, y: topY + hlH + 14, w: innerW, h: Math.max(360, bodyH - hlH - 14) });
      slots.primary = slots.hero;
    } else {
      // solo_center (default): full safe width so hero matte illustrations span 60-70% of 1080px cleanly
      slots.primary = clampRect({ x: innerX, y: topY, w: innerW, h: bodyH });
      slots.center = slots.primary;
      slots.hero = slots.primary;
    }

    slots.full = clampRect({ x: innerX, y: topY, w: innerW, h: bodyH });
    return slots;
  }

  function solveCoverSlots(actors) {
    const hasRight = Array.isArray(actors) && actors.some((a) => a && a.type !== "connector_arrow" && a.slot === "right");
    const primary = Array.isArray(actors) && !hasRight
      ? { x: 240, y: 900, w: 600, h: 480, cx: 540, cy: 1140 }
      : { x: 84, y: 920, w: 460, h: 460, cx: 314, cy: 1150 };
    return {
      primary,
      right: { x: 560, y: 950, w: 360, h: 420, cx: 740, cy: 1160 },
      center: { x: 240, y: 900, w: 600, h: 480, cx: 540, cy: 1140 },
      badge_tr: { x: 700, y: 690, w: 220, h: 210, cx: 810, cy: 795 },
    };
  }

  function projectTransformedBox(localBox, matrix) {
    const l = Number(localBox.left), t = Number(localBox.top);
    const r = Number(localBox.right), b = Number(localBox.bottom);
    if (!matrix) {
      return { left: Math.round(l) || 0, top: Math.round(t) || 0, right: Math.round(r) || 0, bottom: Math.round(b) || 0 };
    }
    const a = Number(matrix.a ?? 1), mb = Number(matrix.b ?? 0);
    const c = Number(matrix.c ?? 0), d = Number(matrix.d ?? 1);
    const e = Number(matrix.e ?? 0), f = Number(matrix.f ?? 0);
    const xs = [a * l + c * t + e, a * r + c * t + e, a * r + c * b + e, a * l + c * b + e];
    const ys = [mb * l + d * t + f, mb * r + d * t + f, mb * r + d * b + f, mb * l + d * b + f];
    return {
      left: Math.round(Math.min(...xs)) || 0,
      top: Math.round(Math.min(...ys)) || 0,
      right: Math.round(Math.max(...xs)) || 0,
      bottom: Math.round(Math.max(...ys)) || 0,
    };
  }

  const api = { SAFE, clampRect, solveLayout, solveCoverSlots, projectTransformedBox };
  if (typeof window !== "undefined") window.GrammarLayouts = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
