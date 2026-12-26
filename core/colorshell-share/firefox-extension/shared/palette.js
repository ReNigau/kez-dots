(function (global) {
  "use strict";

  function hexToRgb(hex) {
    let h = String(hex || "#000000").trim().replace(/^#/, "");
    if (h.length === 3) {
      h = h.split("").map((c) => c + c).join("");
    }
    if (h.length < 6) return [0, 0, 0];
    return [
      parseInt(h.slice(0, 2), 16) || 0,
      parseInt(h.slice(2, 4), 16) || 0,
      parseInt(h.slice(4, 6), 16) || 0
    ];
  }

  function rgbToHex(rgb) {
    const clamp = (v) => Math.max(0, Math.min(255, Math.round(v)));
    return (
      "#" +
      rgb
        .slice(0, 3)
        .map((v) => clamp(v).toString(16).padStart(2, "0"))
        .join("")
    );
  }

  function rgba(hex, alpha) {
    const [r, g, b] = hexToRgb(hex);
    const a = Math.max(0, Math.min(1, Number(alpha)));
    return `rgba(${r}, ${g}, ${b}, ${a.toFixed(3)})`;
  }

  function mixHex(hex1, hex2, t) {
    const c1 = hexToRgb(hex1);
    const c2 = hexToRgb(hex2);
    const w = Math.max(0, Math.min(1, t));
    return rgbToHex([
      c1[0] * (1 - w) + c2[0] * w,
      c1[1] * (1 - w) + c2[1] * w,
      c1[2] * (1 - w) + c2[2] * w
    ]);
  }

  function adjustVibrancy(hex, factor) {
    const [r, g, b] = hexToRgb(hex).map((v) => v / 255);
    const avg = (r + g + b) / 3;
    const f = Math.max(0.4, Math.min(1.8, Number(factor) || 1));
    return rgbToHex([
      (avg + (r - avg) * f) * 255,
      (avg + (g - avg) * f) * 255,
      (avg + (b - avg) * f) * 255
    ]);
  }

  function relLuminance(hex) {
    const lin = hexToRgb(hex).map((c) => {
      const s = c / 255;
      return s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
  }

  function bestOnColor(hex) {
    return relLuminance(hex) > 0.36 ? "#0d0e14" : "#ffffff";
  }

  function resolveEffectiveTheme(palette, settings) {
    const base = (palette && palette.tokens) ? palette : global.ColorshellDefaults.FALLBACK_PALETTE;
    const t = Object.assign({}, base.tokens);

    let isLight = Boolean(base.isLight);
    if (settings.colorSchemeMode === "dark") isLight = false;
    if (settings.colorSchemeMode === "light") isLight = true;

    // If user forced dark/light opposite to native palette, adapt surfaces cleanly
    if (isLight && !base.isLight) {
      t.bgCanvas = mixHex("#f2f4f8", t.accentPrimary, 0.06);
      t.bgElevated = mixHex("#ffffff", t.accentPrimary, 0.03);
      t.bgSurface = "#ffffff";
      t.bgHover = mixHex("#e4e8f0", t.accentPrimary, 0.09);
      t.bgActive = mixHex("#d6def0", t.accentPrimary, 0.18);
      t.activeTabBg = "#ffffff";
      t.fgPrimary = "#1c202c";
      t.fgBold = "#0c0f17";
      t.fgSecondary = "#4e566d";
      t.fgMuted = "#778099";
      t.hairline = mixHex("#d2d8e6", t.accentPrimary, 0.12);
    } else if (!isLight && base.isLight) {
      t.bgCanvas = mixHex("#0e0d15", t.accentPrimary, 0.07);
      t.bgElevated = mixHex("#171522", t.accentPrimary, 0.08);
      t.bgSurface = mixHex("#1e1b2c", t.accentPrimary, 0.08);
      t.bgHover = mixHex("#282438", t.accentPrimary, 0.10);
      t.bgActive = mixHex("#342b47", t.accentPrimary, 0.18);
      t.activeTabBg = mixHex("#272138", t.accentPrimary, 0.18);
      t.fgPrimary = "#edeaf5";
      t.fgBold = "#faf9fd";
      t.fgSecondary = "#b5aec7";
      t.fgMuted = "#817a96";
      t.hairline = mixHex("#2c273b", t.accentPrimary, 0.14);
    }

    let chosenAccent = t.accentPrimary;
    if (settings.accentSource === "secondary") chosenAccent = t.accentSecondary;
    else if (settings.accentSource === "tertiary") chosenAccent = t.accentTertiary;
    else if (settings.accentSource === "custom") chosenAccent = settings.customAccentColor || t.accentPrimary;

    chosenAccent = adjustVibrancy(chosenAccent, settings.accentVibrancy);
    t.accentPrimary = chosenAccent;
    t.onAccent = bestOnColor(chosenAccent);
    t.accentBtn = mixHex(chosenAccent, isLight ? "#000000" : "#0e0c16", isLight ? 0.15 : 0.25);
    t.onAccentBtn = bestOnColor(t.accentBtn);

    if (settings.pageThemeMode === "oled-pure" && !isLight) {
      t.bgCanvas = "#000000";
      t.bgElevated = mixHex("#07070b", chosenAccent, 0.05);
      t.bgSurface = mixHex("#0e0e14", chosenAccent, 0.07);
    }

    // Apply text contrast boost
    const boost = Number(settings.textContrastBoost) || 1.0;
    if (boost > 1.0) {
      const target = isLight ? "#000000" : "#ffffff";
      t.fgPrimary = mixHex(t.fgPrimary, target, Math.min(0.6, (boost - 1.0) * 1.4));
      t.fgSecondary = mixHex(t.fgSecondary, t.fgPrimary, Math.min(0.6, (boost - 1.0) * 1.2));
    } else if (boost < 1.0) {
      t.fgPrimary = mixHex(t.fgPrimary, t.bgCanvas, Math.min(0.35, (1.0 - boost) * 1.1));
    }

    return {
      isLight,
      tokens: t
    };
  }

  function isDomainExcluded(hostname, excludedText) {
    if (!hostname || !excludedText) return false;
    const host = hostname.toLowerCase();
    const list = String(excludedText)
      .split(/[\n,;]+/)
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);

    for (const rule of list) {
      const clean = rule.replace(/^\*\./, "");
      if (!clean) continue;
      if (host === clean || host.endsWith("." + clean)) {
        return true;
      }
    }
    return false;
  }

  global.ColorshellPalette = {
    hexToRgb,
    rgbToHex,
    rgba,
    mixHex,
    adjustVibrancy,
    relLuminance,
    bestOnColor,
    resolveEffectiveTheme,
    isDomainExcluded
  };
})(typeof globalThis !== "undefined" ? globalThis : window);
