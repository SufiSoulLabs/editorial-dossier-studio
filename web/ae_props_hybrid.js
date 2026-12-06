/* v5.0 Reusable 2.5D Hybrid Cutout Prop Actor Renderer (<= 145 lines).
 * Preloads base64 matte New Yorker gouache cutouts + gold Blueprint X-Ray twins before Frame 0,
 * and drives them with grounded dual shadows, springs, motion trails, live coral-laser X-Ray split,
 * and 100% bounding-box relative Swiss SPECIMEN corner brackets (zero blind interior (ax, ay) anchors).
 */
(function () {
  "use strict";
  const AE = () => window.AECore;
  const CACHE = Object.create(null);

  function _loadOne(key, dataUrl) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => {
        CACHE[key] = img;
        resolve(true);
      };
      img.onerror = () => reject(new Error(`Failed to decode prop image: ${key}`));
      img.src = dataUrl;
    });
  }

  function preloadProps(b64Map) {
    const entries = Object.entries(b64Map || {});
    if (!entries.length) return Promise.resolve(true);
    return Promise.all(entries.map(([k, url]) => _loadOne(k, url))).then(() => true);
  }

  function hasProp(key) {
    const im = CACHE[key];
    return Boolean(im && im.naturalWidth > 0);
  }

  function drawSpecimenFrame(ctx, cx, cy, drawW, drawH, prog, label, isSlate) {
    const A = AE();
    const dp = 0.45 + 0.55 * A.easeOutExpo(prog);
    const pad = 22;
    const x0 = cx - drawW / 2 - pad, x1 = cx + drawW / 2 + pad;
    const y0 = cy - drawH / 2 - pad, y1 = cy + drawH / 2 + pad;
    ctx.save();
    ctx.strokeStyle = isSlate ? "rgba(242,197,107,0.62)" : "rgba(22,31,48,0.44)";
    ctx.lineWidth = 1.8;
    [
      [x0, y0, 1, 1],
      [x1, y0, -1, 1],
      [x0, y1, 1, -1],
      [x1, y1, -1, -1],
    ].forEach(([x, y, sx, sy]) => {
      ctx.beginPath();
      ctx.moveTo(x, y + sy * 20 * dp);
      ctx.lineTo(x, y);
      ctx.lineTo(x + sx * 20 * dp, y);
      ctx.stroke();
    });
    ctx.strokeStyle = isSlate ? "#F2C56B" : "#8C5E08";
    ctx.lineWidth = 1.8;
    ctx.setLineDash([6, 5]);
    ctx.beginPath();
    ctx.moveTo(x0, y1 + 14);
    ctx.lineTo(x0 + (x1 - x0) * dp, y1 + 14);
    ctx.stroke();
    ctx.setLineDash([]);
    if (label) {
      ctx.fillStyle = isSlate ? "#F2C56B" : "#434E63";
      ctx.font = '700 17px "IBM Plex Mono", monospace';
      ctx.textAlign = "center";
      ctx.fillText(label, cx, y1 + 42);
    }
    ctx.restore();
  }

  function drawHybridProp(ctx, key, cx, cy, opts = {}) {
    const img = CACHE[key];
    if (!img || !img.naturalWidth) return false;
    const xrayImg = CACHE[`${key}_xray`];
    const scale = opts.scale ?? 1.0;
    const rot = opts.rotRad || 0;
    const squash = opts.squash || 0;
    const aspect = img.naturalWidth / Math.max(1, img.naturalHeight);
    let drawW, drawH;
    if (opts.targetWidth) {
      drawW = opts.targetWidth * scale;
      drawH = drawW / Math.max(0.1, aspect);
      const maxH = (opts.maxHeight || opts.height || 620) * scale;
      if (drawH > maxH) { drawH = maxH; drawW = drawH * aspect; }
    } else {
      drawH = (opts.height || 310) * scale;
      drawW = drawH * aspect;
    }
    if (opts.maxWidth && drawW > opts.maxWidth) {
      drawW = opts.maxWidth;
      drawH = drawW / Math.max(0.1, aspect);
    }
    const liftY = opts.liftY || 0;

    // 1. Grounded two-layer tabletop contact + directional cast shadow (warm umber on paper, deep navy on slate)
    if (opts.shadow !== false) {
      const liftH = Math.min(1.0, Math.max(0, liftY) / 260);
      const shScale = Math.max(0.45, 1.0 - liftH * 0.45);
      const baseY = cy + drawH / 2 + liftY - 4;
      const tint = opts.isSlate ? "10,18,32" : "72,46,24";
      const castDx = 14 + liftH * 20;
      const castDy = 5 + liftH * 12;
      ctx.save();
      ctx.fillStyle = `rgba(${tint},${(0.20 * shScale).toFixed(3)})`;
      ctx.beginPath();
      ctx.ellipse(cx + 3, baseY, drawW * 0.42 * shScale, Math.max(8, drawH * 0.052 * shScale), 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = `rgba(${tint},${(0.10 * shScale).toFixed(3)})`;
      ctx.beginPath();
      ctx.ellipse(cx + castDx, baseY + castDy, drawW * (0.54 + liftH * 0.12) * shScale, Math.max(11, drawH * (0.075 + liftH * 0.03) * shScale), -0.03, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }

    // 2. Draw matte gouache cutout (optionally split live into gold Blueprint X-Ray via coral laser!)
    const drawActor = (c) => {
      c.save();
      c.translate(cx, cy);
      c.rotate(rot);
      if (squash) c.scale(1 + squash * 0.14, 1 - squash * 0.14);
      const x0 = -drawW / 2, y0 = -drawH / 2;
      const split = opts.xraySplit;
      if (xrayImg && typeof split === "number" && split > 0.005) {
        const clamped = Math.max(0, Math.min(1, split));
        const splitY = y0 + drawH * clamped;
        if (clamped < 0.995) {
          c.save();
          c.beginPath(); c.rect(x0 - 8, splitY, drawW + 16, y0 + drawH - splitY + 8); c.clip();
          c.drawImage(img, x0, y0, drawW, drawH);
          c.restore();
        }
        c.save();
        c.beginPath(); c.rect(x0 - 8, y0 - 8, drawW + 16, splitY - y0 + 8); c.clip();
        c.drawImage(xrayImg, x0, y0, drawW, drawH);
        c.restore();
        if (clamped > 0.02 && clamped < 0.98) {
          const beamW = drawW + 56;
          const sg = c.createLinearGradient(0, splitY - 34, 0, splitY);
          sg.addColorStop(0, "rgba(255,107,87,0)"); sg.addColorStop(1, "rgba(255,107,87,0.34)");
          c.fillStyle = sg; c.fillRect(-beamW / 2, splitY - 34, beamW, 34);
          c.strokeStyle = "#FF6B57"; c.lineWidth = 3.2;
          c.beginPath(); c.moveTo(-beamW / 2, splitY); c.lineTo(beamW / 2, splitY); c.stroke();
        }
      } else {
        c.drawImage(opts.xrayOnly && xrayImg ? xrayImg : img, x0, y0, drawW, drawH);
      }
      c.restore();
    };

    const vx = opts.vx || 0, vy = opts.vy || 0;
    if (Math.hypot(vx, vy) >= 2.5) {
      AE().withMotionTrail(ctx, vx, vy, 4, drawActor);
    } else {
      drawActor(ctx);
    }

    // 3. Strictly opt-in Swiss SPECIMEN brackets (off by default in v5.4-frozen for uncluttered art)
    if (opts.specimenLabel && opts.showSpecimen === true) {
      drawSpecimenFrame(ctx, cx, cy, drawW, drawH, opts.specimenProg ?? 1.0, opts.specimenLabel, Boolean(opts.isSlate));
    }
    return { drawW, drawH };
  }

  window.AEHybridProps = { preloadProps, hasProp, drawHybridProp, drawSpecimenFrame };
})();
