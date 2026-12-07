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

  const PRESETS = Object.freeze({
    exhibit_b: SURFACES,
    archive_sepia: Object.freeze({
      light: Object.freeze({
        bg: "#F3ECE0", paperBg: "#E8DEC9", card: "#FAF5EB", border: "rgba(30,36,30,0.20)",
        ink: "#1E241E", climaxInk: "#1E241E", muted: "#4B5449", sublabel: "#434C41",
        loss: "#B82924", gain: "#1B5E3F", brass: "#855A0E", divider: "rgba(30,36,30,0.20)",
        gridStyle: "ruled",
      }),
      slate: Object.freeze({
        bg: "#1B1A16", card: "#13120F", cardRgba: "rgba(19,18,15,0.95)", border: "rgba(229,190,108,0.34)",
        ink: "#F7F2E8", climaxInk: "#FFFFFF", muted: "#C2BAA9", sublabel: "#C2BAA9",
        loss: "#FF6B57", gain: "#3AD2BE", brass: "#E5BE6C", divider: "rgba(229,190,108,0.28)",
      }),
    }),
    cartography: Object.freeze({
      light: Object.freeze({
        bg: "#F1EADB", paperBg: "#E5DBC6", card: "#FAF6EC", border: "rgba(28,35,45,0.22)",
        ink: "#1C232D", climaxInk: "#1C232D", muted: "#4A5360", sublabel: "#424B58",
        loss: "#B83227", gain: "#0B7065", brass: "#8A5B0D", divider: "rgba(28,35,45,0.22)",
        gridStyle: "cross",
      }),
      slate: Object.freeze({
        bg: "#11212D", card: "#0C1822", cardRgba: "rgba(12,24,34,0.95)", border: "rgba(232,184,95,0.34)",
        ink: "#F4EFE4", climaxInk: "#FFFFFF", muted: "#B3C5D4", sublabel: "#B3C5D4",
        loss: "#FF6E5C", gain: "#34D3C3", brass: "#E8B85F", divider: "rgba(232,184,95,0.28)",
      }),
    }),
    forensic_mint: Object.freeze({
      light: Object.freeze({
        bg: "#F2F6F4", paperBg: "#E4EEE9", card: "#FFFFFF", border: "rgba(16,33,36,0.20)",
        ink: "#102124", climaxInk: "#102124", muted: "#3F565B", sublabel: "#394F54",
        loss: "#C22A2E", gain: "#0B7065", brass: "#84590A", divider: "rgba(16,33,36,0.20)",
        gridStyle: "fine",
      }),
      slate: Object.freeze({
        bg: "#0E1F22", card: "#0A171A", cardRgba: "rgba(10,23,26,0.95)", border: "rgba(45,212,191,0.32)",
        ink: "#F2F7F6", climaxInk: "#FFFFFF", muted: "#AEC7CB", sublabel: "#AEC7CB",
        loss: "#FF6B57", gain: "#2DD4BF", brass: "#F0C46B", divider: "rgba(45,212,191,0.26)",
      }),
    }),
  });

  let activePreset = "exhibit_b";

  function setPreset(name) {
    const key = String(name || "exhibit_b").trim().toLowerCase();
    activePreset = Object.prototype.hasOwnProperty.call(PRESETS, key) ? key : "exhibit_b";
    return activePreset;
  }

  function getPreset() {
    return activePreset;
  }

  function getSurfacePalette(isSlate, presetName) {
    const table = PRESETS[presetName ? String(presetName).trim().toLowerCase() : activePreset] || SURFACES;
    return isSlate ? table.slate : table.light;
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

  const api = { SURFACES, PRESETS, setPreset, getPreset, getSurfacePalette, accentColor, statPlateValueColor };
  if (typeof window !== "undefined") window.GrammarTheme = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
