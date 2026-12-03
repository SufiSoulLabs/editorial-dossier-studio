/* v5.4 Surface-Scoped Grammar Color Token SSOT (<= 90 lines).
 * Single source of truth for daylight/paper vs. slate surface tokens and WCAG-safe accents.
 */
(function () {
  "use strict";

  const SURFACES = Object.freeze({
    light: Object.freeze({
      bg: "#F7F3EA",
      paperBg: "#EFE9DC",
      card: "#FFFDF8",
      border: "rgba(22,31,48,0.18)",
      ink: "#161F30",
      climaxInk: "#161F30",
      muted: "#4A566B",
      sublabel: "#434E63",
      loss: "#C62828",
      gain: "#0B7A6E",
      brass: "#8C5E08",
      divider: "rgba(22,31,48,0.20)",
    }),
    slate: Object.freeze({
      bg: "#1E2A42",
      card: "#121C2C",
      cardRgba: "rgba(18,28,44,0.95)",
      border: "rgba(242,197,107,0.32)",
      ink: "#F8F5EE",
      climaxInk: "#FFFFFF",
      muted: "#B8C4D8",
      sublabel: "#B8C4D8",
      loss: "#FF6B57",
      gain: "#3AD2BE",
      brass: "#F2C56B",
      divider: "rgba(242,197,107,0.28)",
    }),
  });

  function getSurfacePalette(isSlate) {
    return isSlate ? SURFACES.slate : SURFACES.light;
  }

  function accentColor(accent, isSlate, fallbackToInk = false) {
    const pal = getSurfacePalette(isSlate);
    if (accent === "loss") return pal.loss;
    if (accent === "gain") return pal.gain;
    if (accent === "brass" || accent === "gold") return pal.brass;
    return fallbackToInk ? pal.ink : pal.brass;
  }

  function statPlateValueColor(isClimax, effAccent, isSlate) {
    const pal = getSurfacePalette(isSlate);
    if (isSlate) {
      return isClimax ? pal.climaxInk : (effAccent ? accentColor(effAccent, true) : pal.climaxInk);
    }
    return effAccent ? accentColor(effAccent, false, true) : pal.ink;
  }

  const api = { SURFACES, getSurfacePalette, accentColor, statPlateValueColor };
  if (typeof window !== "undefined") window.GrammarTheme = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
