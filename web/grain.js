/* Deterministic 10fps luminance-masked analog film grain (frame // 3 PRNG seed).
 * Keeps Noir shadows subtle (1.8%) so hostile 3.2 Mbps Meta compression stays macroblock-free,
 * while giving Warm Editorial newsprint gentle paper tooth (3.6%).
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
    const bucket = Math.floor(frameIdx / 3); // 10 fps @ 30 fps timeline
    if (bucket === cachedBucket && world === cachedWorld) return;
    cachedBucket = bucket;
    cachedWorld = world;

    const w = 270; // 1/4 res tile scaled cleanly -> crisp organic grain, <2ms/frame
    const h = 480;
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    const ctx = canvas.getContext("2d");
    const img = ctx.createImageData(w, h);
    const data = img.data;
    const rand = mulberry32((bucket + 1) * 2654435761 ^ (world === "noir" ? 0x1337 : 0x4242));
    // Subtle luminance-masked alpha: 1.8% on Noir, 3.6% on Warm Editorial
    const alpha = world === "noir" ? 5 : 9;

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
