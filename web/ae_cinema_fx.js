/* v4.3 Museum Print-Surface & 3-Plane Cinematography FX (100% deterministic, <= 245 lines).
 * Cached 45-deg Risograph halftone dot-screen, two-stage 35-deg grounding shadows,
 * sunlit window-gobo shafts, oversized ghost folio numerals, Prussian Slate overhead
 * brass-lamp canopy + bokeh orbs, multi-strip editorial folio wipes & paper multiply pass.
 */
(function () {
  "use strict";
  const A = () => window.AECore;

  let _risoDark = null;
  let _risoLight = null;
  let _paperPat = null;

  function _getRisoPattern(ctx, light = false) {
    if (!light && _risoDark) return _risoDark;
    if (light && _risoLight) return _risoLight;
    const c = document.createElement("canvas");
    c.width = 12; c.height = 12;
    const g = c.getContext("2d");
    g.fillStyle = light ? "rgba(255,250,235,0.45)" : "rgba(22,31,48,0.42)";
    g.beginPath(); g.arc(3, 3, 1.55, 0, Math.PI * 2); g.fill();
    g.beginPath(); g.arc(9, 9, 1.55, 0, Math.PI * 2); g.fill();
    const pat = ctx.createPattern(c, "repeat");
    if (light) _risoLight = pat; else _risoDark = pat;
    return pat;
  }

  // Stamp cached 45-degree Risograph stipple screen inside the current path/clip (<0.4ms CPU)
  function fillRisoShade(ctx, alpha = 0.28, light = false) {
    ctx.save();
    ctx.globalAlpha *= alpha;
    ctx.fillStyle = _getRisoPattern(ctx, light);
    ctx.fill();
    ctx.restore();
  }

  // Two-stage physical shadow: tight AO contact crease + long 35-deg warm directional sun shadow
  function drawGroundedShadow(ctx, cx, cy, rx, ry, alpha = 1.0) {
    if (alpha <= 0.02) return;
    ctx.save();
    // Long directional sunlit cast shadow (lower-right 35 deg)
    const sg = ctx.createRadialGradient(cx + rx * 0.42, cy + ry * 0.35, ry * 0.2, cx + rx * 0.48, cy + ry * 0.4, rx * 1.48);
    sg.addColorStop(0, `rgba(22,31,48,${(0.16 * alpha).toFixed(3)})`);
    sg.addColorStop(1, "rgba(22,31,48,0)");
    ctx.fillStyle = sg;
    ctx.beginPath();
    ctx.ellipse(cx + rx * 0.44, cy + ry * 0.36, rx * 1.42, ry * 0.92, 0.14, 0, Math.PI * 2);
    ctx.fill();
    // Tight dark ambient-occlusion contact crease right beneath the base
    ctx.fillStyle = `rgba(22,31,48,${(0.24 * alpha).toFixed(3)})`;
    ctx.beginPath();
    ctx.ellipse(cx + 3, cy + 2, rx * 0.94, ry * 0.56, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  // 3-Plane Daylight Ivory / Sunlit Paper Studio + Window-Gobo + Ghost Folio Watermark
  function drawDraftingPaper(ctx, frame, cam, world, folioNum = "01") {
    const { applyCam, hash } = A();
    const base = world === "paper" ? "#EFE9DC" : "#F7F3EA";
    const bgGrad = ctx.createRadialGradient(340, 420, 60, 540, 960, 1400);
    bgGrad.addColorStop(0, world === "paper" ? "#FAF5EA" : "#FFFDF9");
    bgGrad.addColorStop(0.55, base);
    bgGrad.addColorStop(1, world === "paper" ? "#E2D9C6" : "#E9E1D1");
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, 1080, 1920);

    // Z = 0.38x Window-blind gobo light & architectural shadow shafts
    ctx.save();
    applyCam(ctx, cam, 0.38);
    const drift = Math.sin(frame * 0.014) * 32;
    const shaft1 = ctx.createLinearGradient(0, 0, 820 + drift, 1450);
    shaft1.addColorStop(0, "rgba(255,248,228,0.44)");
    shaft1.addColorStop(0.6, "rgba(255,246,220,0.10)");
    shaft1.addColorStop(1, "rgba(255,246,220,0)");
    ctx.fillStyle = shaft1;
    ctx.beginPath();
    ctx.moveTo(-80, 0); ctx.lineTo(540 + drift, 0); ctx.lineTo(1060 + drift, 1620); ctx.lineTo(360 + drift, 1920);
    ctx.closePath(); ctx.fill();

    // Subtle secondary diagonal window-mullion shadow band
    ctx.fillStyle = "rgba(22,31,48,0.032)";
    ctx.beginPath();
    ctx.moveTo(640 + drift, 0); ctx.lineTo(840 + drift, 0); ctx.lineTo(1180 + drift, 1180); ctx.lineTo(980 + drift, 1280);
    ctx.closePath(); ctx.fill();

    // Oversized Monocle-grade 3.8% Ghost Folio Numeral in upper-right perimeter
    ctx.fillStyle = "rgba(22,31,48,0.038)";
    ctx.font = 'italic 400 340px "Instrument Serif", Georgia, serif';
    ctx.textAlign = "right";
    ctx.fillText(String(folioNum), 1035, 315);
    ctx.restore();

    // Z = 0.55x Architectural drafting grid & fine brass registration marks
    ctx.save();
    applyCam(ctx, cam, 0.55);
    ctx.strokeStyle = world === "paper" ? "rgba(22,31,48,0.062)" : "rgba(22,31,48,0.044)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = -96; x <= 1176; x += 48) { ctx.moveTo(x, -96); ctx.lineTo(x, 2016); }
    for (let y = -96; y <= 2016; y += 48) { ctx.moveTo(-96, y); ctx.lineTo(1176, y); }
    ctx.stroke();

    // Archival vertical dossier spine line along x = 26px + brass millimeter ticks
    ctx.strokeStyle = "rgba(140,94,8,0.24)";
    ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(26, 120); ctx.lineTo(26, 1800); ctx.stroke();
    for (let y = 160; y <= 1760; y += 80) {
      const maj = y % 240 === 0;
      ctx.beginPath(); ctx.moveTo(26, y); ctx.lineTo(maj ? 44 : 34, y); ctx.stroke();
    }
    ctx.restore();

    // 12fps Stop-Motion Vox Paper-Fiber Boil
    const boil = Math.floor(frame / 2.5);
    ctx.save();
    ctx.fillStyle = "rgba(22,31,48,0.045)";
    for (let i = 0; i < 60; i++) {
      const px = hash(boil * 101 + i * 7) * 1080;
      const py = hash(boil * 197 + i * 13) * 1920;
      const r = 0.8 + hash(i * 31 + boil) * 1.5;
      ctx.fillRect(px, py, r, r);
    }
    ctx.restore();

    // Warm optical lens vignette
    const vig = ctx.createRadialGradient(500, 860, 380, 540, 960, 1240);
    vig.addColorStop(0, "rgba(22,31,48,0)");
    vig.addColorStop(1, "rgba(22,31,48,0.14)");
    ctx.fillStyle = vig;
    ctx.fillRect(0, 0, 1080, 1920);
  }

  // 3-Plane Midnight Prussian Slate Studio + Overhead Brass Banker's-Lamp Canopy + Warm Bokeh
  function drawSlateStudio(ctx, frame, cam, vacuumP = 0, folioNum = "03") {
    const { applyCam, hash, lerp } = A();
    ctx.fillStyle = "#162135";
    ctx.fillRect(0, 0, 1080, 1920);

    // Z = 0.45x Blueprint ledger grid + ghost folio numeral
    ctx.save();
    applyCam(ctx, cam, 0.45);
    ctx.strokeStyle = "rgba(242,197,107,0.055)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = -96; x <= 1176; x += 64) { ctx.moveTo(x, -96); ctx.lineTo(x, 2016); }
    for (let y = -96; y <= 2016; y += 64) { ctx.moveTo(-96, y); ctx.lineTo(1176, y); }
    ctx.stroke();
    ctx.fillStyle = "rgba(242,197,107,0.045)";
    ctx.font = 'italic 400 340px "Instrument Serif", Georgia, serif';
    ctx.textAlign = "right";
    ctx.fillText(String(folioNum), 1035, 315);
    ctx.restore();

    // Overhead brass banker's-lamp volumetric light cone pouring down onto the audit desk
    const sway = Math.sin(frame * 0.03) * 28;
    const cone = ctx.createLinearGradient(480 + sway, 0, 480 + sway, 1380);
    cone.addColorStop(0, `rgba(242,197,107,${lerp(0.28, 0.42, vacuumP).toFixed(2)})`);
    cone.addColorStop(0.45, `rgba(242,197,107,${lerp(0.11, 0.16, vacuumP).toFixed(2)})`);
    cone.addColorStop(1, "rgba(22,33,53,0)");
    ctx.fillStyle = cone;
    ctx.beginPath();
    ctx.moveTo(310 + sway * 0.4, 92); ctx.lineTo(650 + sway * 0.4, 92);
    ctx.lineTo(1040 + sway, 1480); ctx.lineTo(-80 + sway, 1480);
    ctx.closePath(); ctx.fill();

    // Subtle overhead architectural brass banker's-lamp shade silhouette at top margin (y = 0..104)
    ctx.save();
    ctx.fillStyle = "#0F1726";
    ctx.fillRect(468, 0, 24, 52);
    const shadeG = ctx.createLinearGradient(320, 52, 640, 102);
    shadeG.addColorStop(0, "#6E4B0E"); shadeG.addColorStop(0.5, "#C99A3B"); shadeG.addColorStop(1, "#5C3D0A");
    ctx.fillStyle = shadeG;
    ctx.beginPath();
    ctx.moveTo(395, 48); ctx.lineTo(565, 48); ctx.lineTo(638, 104); ctx.lineTo(322, 104);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = "rgba(255,235,175,0.65)";
    ctx.beginPath(); ctx.ellipse(480, 104, 148, 9, 0, 0, Math.PI * 2); ctx.fill();
    ctx.restore();

    // Desk radial pool + warm golden bokeh orbs
    const rad = lerp(660, 270, vacuumP);
    const spot = ctx.createRadialGradient(480 + sway, 800, 30, 480 + sway, 860, rad);
    spot.addColorStop(0, `rgba(242,197,107,${lerp(0.22, 0.34, vacuumP).toFixed(2)})`);
    spot.addColorStop(0.6, "rgba(38,54,84,0.22)");
    spot.addColorStop(1, "rgba(16,24,40,0.72)");
    ctx.fillStyle = spot;
    ctx.fillRect(0, 0, 1080, 1920);

    ctx.save();
    for (let i = 0; i < 14; i++) {
      const bx = hash(i * 43 + 7) * 1080;
      const by = (hash(i * 71 + 19) * 1920 - frame * (0.28 + hash(i) * 0.35) + 3840) % 1920;
      const r = 14 + hash(i * 29) * 26;
      const og = ctx.createRadialGradient(bx, by, 1, bx, by, r);
      og.addColorStop(0, `rgba(242,197,107,${((0.06 + 0.04 * Math.sin(frame * 0.05 + i)) * (1 - vacuumP * 0.6)).toFixed(3)})`);
      og.addColorStop(1, "rgba(242,197,107,0)");
      ctx.fillStyle = og;
      ctx.beginPath(); ctx.arc(bx, by, r, 0, Math.PI * 2); ctx.fill();
    }
    for (let i = 0; i < 32; i++) {
      const bx = hash(i * 19 + 3) * 1080;
      const by = (hash(i * 37 + 11) * 1920 - frame * (0.45 + hash(i) * 0.65) + 3840) % 1920;
      const r = 1.2 + hash(i * 53) * 2.2;
      const alpha = (0.12 + 0.22 * Math.sin(frame * 0.08 + i)) * (1 - vacuumP * 0.5);
      ctx.fillStyle = `rgba(242,197,107,${Math.max(0.03, alpha).toFixed(3)})`;
      ctx.beginPath(); ctx.arc(bx + Math.sin(frame * 0.03 + i) * 12, by, r, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }

  // Multi-strip editorial folio diagonal wipe (3 ribbons + brass leading hairline)
  function drawDiagonalWipe(ctx, p, colorA = "#C62828", colorB = "#1E2A42") {
    if (p <= 0.001 || p >= 0.999) return;
    const xLead = A().lerp(-460, 1560, A().aeEase(p));
    ctx.save();
    const band = (x0, w, col) => {
      ctx.fillStyle = col;
      ctx.beginPath();
      ctx.moveTo(x0, 0); ctx.lineTo(x0 + w, 0); ctx.lineTo(x0 + w - 380, 1920); ctx.lineTo(x0 - 380, 1920);
      ctx.closePath(); ctx.fill();
    };
    band(xLead + 18, 22, "rgba(22,31,48,0.22)");
    band(xLead, 320, colorA);
    band(xLead - 14, 14, "#F2C56B");
    band(xLead - 240, 160, colorB);
    ctx.restore();
  }

  function drawSlateCurtain(ctx, p) {
    const t = A().aeEase(p);
    if (t <= 0.005) return;
    const h = 1920 * t;
    ctx.save();
    ctx.fillStyle = "#162135"; ctx.fillRect(0, 0, 1080, h);
    ctx.fillStyle = "#F2C56B"; ctx.fillRect(0, h - 6, 1080, 6);
    ctx.fillStyle = "rgba(22,31,48,0.25)"; ctx.fillRect(0, h, 1080, 16);
    ctx.restore();
  }

  function drawIrisWipe(ctx, p, outerColor = "#162135") {
    if (p <= 0.001 || p >= 0.999) return;
    const r = A().lerp(20, 1480, A().easeOutExpo(p));
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, 1080, 1920);
    ctx.arc(480, 860, r, 0, Math.PI * 2, true);
    ctx.fillStyle = outerColor; ctx.fill("evenodd");
    ctx.strokeStyle = "#F2C56B"; ctx.lineWidth = 10 * (1 - p);
    ctx.beginPath(); ctx.arc(480, 860, r, 0, Math.PI * 2); ctx.stroke();
    ctx.restore();
  }

  function _getPaperPattern(ctx) {
    if (_paperPat) return _paperPat;
    const c = document.createElement("canvas");
    c.width = 180; c.height = 180;
    const g = c.getContext("2d");
    const img = g.createImageData(180, 180);
    for (let i = 0; i < img.data.length; i += 4) {
      const n = 228 + Math.floor((A().hash(i * 0.17 + 9) - 0.5) * 44);
      img.data[i] = n; img.data[i + 1] = n - 2; img.data[i + 2] = n - 6; img.data[i + 3] = 255;
    }
    g.putImageData(img, 0, 0);
    _paperPat = ctx.createPattern(c, "repeat");
    return _paperPat;
  }

  function applyPrintCraftPass(ctx, frame, cam, isSlate) {
    const boil = Math.floor(frame / 2.5);
    ctx.save();
    ctx.globalCompositeOperation = isSlate ? "soft-light" : "multiply";
    ctx.globalAlpha = isSlate ? 0.15 : 0.17;
    ctx.translate((boil * 29) % 180, (boil * 47) % 180);
    ctx.fillStyle = _getPaperPattern(ctx);
    ctx.fillRect(-180, -180, 1440, 2280);
    ctx.restore();

    ctx.save();
    A().applyCam(ctx, cam, 1.22);
    ctx.strokeStyle = isSlate ? "rgba(242,197,107,0.24)" : "rgba(22,31,48,0.18)";
    ctx.lineWidth = 1.8;
    [[46, 248], [916, 248], [46, 1404], [916, 1404]].forEach(([mx, my]) => {
      ctx.beginPath();
      ctx.moveTo(mx - 11, my); ctx.lineTo(mx + 11, my);
      ctx.moveTo(mx, my - 11); ctx.lineTo(mx, my + 11);
      ctx.stroke();
    });
    ctx.restore();
  }

  Object.assign(window.AECore, {
    fillRisoShade, drawGroundedShadow, drawDraftingPaper, drawSlateStudio,
    drawDiagonalWipe, drawSlateCurtain, drawIrisWipe, applyPrintCraftPass,
  });
})();
