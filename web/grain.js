/* Deterministic 10fps tactile paper/studio grain (frame // 3 PRNG seed).
 * Subtle enough to preserve 0px Gate 2 HUD spill and >= 90 VMAF under 3.2 Mbps crush.
 */
(function () {
  "use strict";

  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  let cachedBucket = -1;
  let cachedWorld = "";

  window.renderGrain = function renderGrain(canvas, frameIdx, world) {
    if (!canvas) return;
    const bucket = Math.floor(frameIdx / 3);
    if (bucket === cachedBucket && world === cachedWorld) return;
    cachedBucket = bucket;
    cachedWorld = world;

    const w = 270;
    const h = 480;
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    const ctx = canvas.getContext("2d");
    const img = ctx.createImageData(w, h);
    const data = img.data;
    const isSlate = world === "slate";
    const rand = mulberry32((bucket + 1) * 2654435761 ^ (isSlate ? 0x1e2a : 0xf7f3));
    const alpha = isSlate ? 5 : 8;

    for (let i = 0; i < data.length; i += 4) {
      const v = rand() > 0.5 ? 255 : 0;
      data[i] = v;
      data[i + 1] = v;
      data[i + 2] = v;
      data[i + 3] = alpha;
    }
    ctx.putImageData(img, 0, 0);
  };
})();
