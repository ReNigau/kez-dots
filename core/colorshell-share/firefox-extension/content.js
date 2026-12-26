(function () {
  "use strict";

  const STYLE_ID = "colorshell-glass-style";
  const { DEFAULT_SETTINGS, FALLBACK_PALETTE, mergeSettings } = window.ColorshellDefaults;
  const { rgba, mixHex, resolveEffectiveTheme, isDomainExcluded } = window.ColorshellPalette;

  let currentSettings = mergeSettings(DEFAULT_SETTINGS);
  let currentPalette = FALLBACK_PALETTE;

  function removeStyle() {
    const existing = document.getElementById(STYLE_ID);
    if (existing) existing.remove();
  }

  function buildPageCss(settings, palette) {
    if (!settings.syncWebPages) return "";
    if (isDomainExcluded(window.location.hostname, settings.excludedDomains)) return "";

    const resolved = resolveEffectiveTheme(palette, settings);
    const t = resolved.tokens;
    const isLight = resolved.isLight;

    const tintMix = Math.max(0, Math.min(1, (Number(settings.tintStrength) || 0) / 100));
    const surfAlpha = Math.max(0.4, Math.min(1.0, Number(settings.surfaceOpacity) || 0.86));
    const blurPx = Math.max(0, Math.min(40, Number(settings.glassBlurPx) || 0));
    const radiusPx = Math.max(0, Math.min(28, Number(settings.borderRadiusPx) || 0));

    const bgCanvas = mixHex(isLight ? "#ffffff" : "#111114", t.bgCanvas, tintMix);
    const bgElevated = mixHex(isLight ? "#f8f9fb" : "#18181c", t.bgElevated, tintMix);
    const bgSurface = mixHex(isLight ? "#ffffff" : "#202026", t.bgSurface, tintMix);

    let borderCss = `1px solid ${rgba(t.hairline, 0.65)}`;
    if (settings.borderStyle === "glow") {
      borderCss = `1px solid ${rgba(t.accentPrimary, 0.35)}`;
    } else if (settings.borderStyle === "accent") {
      borderCss = `1.5px solid ${rgba(t.accentPrimary, 0.65)}`;
    } else if (settings.borderStyle === "none") {
      borderCss = `1px solid transparent`;
    }

    const fontMap = {
      "site-default": "",
      "system-ui": "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
      "Inter": "'Inter', system-ui, sans-serif",
      "JetBrains Mono": "'JetBrains Mono', 'Fira Code', monospace",
      "serif": "Georgia, 'Noto Serif', serif"
    };
    const fontFamily = fontMap[settings.pageFontOverride] || "";

    const parts = [];
    parts.push(`
      :root {
        color-scheme: ${isLight ? "light" : "dark"} !important;
        --cs-bg: ${bgCanvas};
        --cs-elevated: ${rgba(bgElevated, surfAlpha)};
        --cs-surface: ${rgba(bgSurface, surfAlpha)};
        --cs-hover: ${rgba(t.bgHover, Math.min(1, surfAlpha + 0.08))};
        --cs-fg: ${t.fgPrimary};
        --cs-fg-bold: ${t.fgBold};
        --cs-fg-muted: ${t.fgSecondary};
        --cs-accent: ${t.accentPrimary};
        --cs-accent-2: ${t.accentSecondary};
        --cs-on-accent: ${t.onAccent};
        --cs-border: ${borderCss};
        --cs-blur: ${blurPx}px;
        --cs-radius: ${radiusPx}px;
        accent-color: ${t.accentPrimary} !important;
      }
    `);

    if (fontFamily) {
      parts.push(`
        html, body, input, button, select, textarea {
          font-family: ${fontFamily} !important;
        }
      `);
    }

    if (settings.animationsEnabled) {
      parts.push(`
        a, button, input, textarea, select, [role="button"] {
          transition: background-color 160ms ease, color 160ms ease, border-color 160ms ease, box-shadow 160ms ease !important;
        }
      `);
    }

    // Mode-specific surface & page recoloring
    if (settings.pageThemeMode === "adaptive-glass" || settings.pageThemeMode === "oled-pure") {
      parts.push(`
        html, body {
          background-color: ${bgCanvas} !important;
          color: ${t.fgPrimary} !important;
        }
        body :is(main, article, section, aside, nav, header, footer, dialog, [role="dialog"], [role="menu"], [role="listbox"]) {
          background-color: ${rgba(bgElevated, surfAlpha)} !important;
          color: ${t.fgPrimary} !important;
          border-color: ${rgba(t.hairline, 0.55)} !important;
        }
        body :is(header, nav, dialog, [role="dialog"], [role="menu"], [class*="navbar"], [class*="header"], [class*="modal"], [class*="dropdown"], [class*="popover"], [class*="sticky"], [class*="fixed"]) {
          backdrop-filter: blur(${blurPx}px) saturate(1.2) !important;
        }
        body :is([class*="card"], [class*="panel"], [class*="box"], [class*="container"], [class*="sidebar"], [class*="widget"], table, pre, blockquote) {
          background-color: ${rgba(bgSurface, surfAlpha)} !important;
          color: ${t.fgPrimary} !important;
          border: ${borderCss} !important;
          border-radius: ${radiusPx}px !important;
        }
        body :is(h1, h2, h3, h4, h5, h6, strong, b, th) {
          color: ${t.fgBold} !important;
        }
        body :is(p, li, td, span, label, dd, dt) {
          color: inherit;
        }
        body :is(code, pre, kbd, samp) {
          background-color: ${rgba(t.bgCanvas, 0.88)} !important;
          color: ${t.accentSecondary} !important;
          border-radius: ${Math.max(4, Math.round(radiusPx * 0.6))}px !important;
        }
        body :is(input, textarea, select) {
          background-color: ${rgba(t.bgCanvas, 0.84)} !important;
          color: ${t.fgBold} !important;
          border: ${borderCss} !important;
          border-radius: ${Math.max(4, Math.round(radiusPx * 0.75))}px !important;
        }
        body :is(input, textarea, select):focus {
          outline: none !important;
          border-color: ${t.accentPrimary} !important;
          box-shadow: 0 0 0 2px ${rgba(t.accentPrimary, 0.25)} !important;
        }
        body hr {
          border-color: ${rgba(t.hairline, 0.5)} !important;
        }
      `);
    } else if (settings.pageThemeMode === "deep-tint") {
      parts.push(`
        html, body {
          background-color: ${bgCanvas} !important;
          color: ${t.fgPrimary} !important;
        }
        body :is(div, main, article, section, aside, nav, header, footer, ul, ol, form, table, pre, dialog) {
          background-color: ${rgba(bgElevated, Math.max(0.32, surfAlpha * 0.55))} !important;
          color: ${t.fgPrimary} !important;
          border-color: ${rgba(t.hairline, 0.48)} !important;
        }
        body :is(header, nav, dialog, [role="dialog"], [class*="card"], [class*="modal"], [class*="panel"]) {
          backdrop-filter: blur(${blurPx}px) saturate(1.25) !important;
          border-radius: ${radiusPx}px !important;
        }
        body :is(h1, h2, h3, h4, h5, h6) {
          color: ${t.fgBold} !important;
        }
        body :is(input, textarea, select) {
          background-color: ${rgba(bgSurface, 0.85)} !important;
          color: ${t.fgBold} !important;
          border: ${borderCss} !important;
          border-radius: ${Math.max(4, Math.round(radiusPx * 0.75))}px !important;
        }
      `);
    } else {
      // subtle-accent
      parts.push(`
        body :is(input, textarea, select):focus {
          outline-color: ${t.accentPrimary} !important;
          border-color: ${t.accentPrimary} !important;
        }
      `);
    }

    // Media preservation
    if (settings.recolorMediaSafe) {
      parts.push(`
        img, video, canvas, picture, iframe, svg, [style*="background-image"] {
          background-color: transparent !important;
          filter: none !important;
        }
      `);
    }

    // Links
    if (settings.linkStyle === "accent") {
      parts.push(`
        a:not([role="button"]), a:not([role="button"]) * {
          color: ${t.accentPrimary} !important;
        }
        a:not([role="button"]):hover {
          color: ${t.accentSecondary} !important;
        }
      `);
    } else if (settings.linkStyle === "glow-hover") {
      parts.push(`
        a:not([role="button"]) {
          color: ${t.accentPrimary} !important;
          text-decoration: none !important;
        }
        a:not([role="button"]):hover {
          color: ${t.fgBold} !important;
          text-shadow: 0 0 10px ${rgba(t.accentPrimary, 0.75)} !important;
        }
      `);
    } else if (settings.linkStyle === "underline") {
      parts.push(`
        a:not([role="button"]) {
          color: ${t.accentPrimary} !important;
          text-decoration: underline solid ${rgba(t.accentPrimary, 0.6)} !important;
          text-underline-offset: 3px !important;
        }
      `);
    } else if (settings.linkStyle === "subtle") {
      parts.push(`
        a:not([role="button"]) {
          color: ${mixHex(t.fgPrimary, t.accentPrimary, 0.45)} !important;
        }
      `);
    }

    // Buttons
    if (settings.buttonStyle === "pill-accent") {
      parts.push(`
        body :is(button, input[type="submit"], input[type="button"], [role="button"]):not([aria-label*="close" i]) {
          background-color: ${rgba(t.accentBtn, 0.88)} !important;
          color: ${t.onAccentBtn} !important;
          border: 1px solid ${rgba(t.accentPrimary, 0.45)} !important;
          border-radius: ${Math.max(radiusPx, 8)}px !important;
        }
        body :is(button, input[type="submit"], input[type="button"], [role="button"]):hover {
          background-color: ${t.accentPrimary} !important;
          color: ${t.onAccent} !important;
        }
      `);
    } else if (settings.buttonStyle === "glass-outline") {
      parts.push(`
        body :is(button, input[type="submit"], input[type="button"], [role="button"]) {
          background-color: ${rgba(t.bgElevated, 0.72)} !important;
          color: ${t.fgBold} !important;
          border: 1px solid ${rgba(t.accentPrimary, 0.55)} !important;
          border-radius: ${radiusPx}px !important;
          backdrop-filter: blur(${Math.round(blurPx * 0.6)}px) !important;
        }
        body :is(button, input[type="submit"], input[type="button"], [role="button"]):hover {
          background-color: ${rgba(t.accentPrimary, 0.24)} !important;
        }
      `);
    } else if (settings.buttonStyle === "flat-tinted") {
      parts.push(`
        body :is(button, input[type="submit"], input[type="button"], [role="button"]) {
          background-color: ${rgba(t.accentPrimary, 0.16)} !important;
          color: ${t.accentPrimary} !important;
          border: 1px solid transparent !important;
          border-radius: ${radiusPx}px !important;
        }
      `);
    }

    // Selection highlight
    if (settings.selectionHighlight) {
      parts.push(`
        ::selection {
          background-color: ${t.accentPrimary} !important;
          color: ${t.onAccent} !important;
        }
      `);
    }

    // Custom scrollbar
    if (settings.customScrollbar) {
      parts.push(`
        * {
          scrollbar-color: ${rgba(t.accentPrimary, 0.45)} ${rgba(t.bgCanvas, 0.35)} !important;
          scrollbar-width: thin !important;
        }
      `);
    }

    // Custom user CSS
    if (settings.customUserCss && settings.customUserCss.trim()) {
      parts.push(settings.customUserCss);
    }

    return parts.join("\n");
  }

  function applyTheme() {
    const css = buildPageCss(currentSettings, currentPalette);
    if (!css) {
      removeStyle();
      return;
    }
    let styleEl = document.getElementById(STYLE_ID);
    if (!styleEl) {
      styleEl = document.createElement("style");
      styleEl.id = STYLE_ID;
      const target = document.head || document.documentElement;
      if (target) target.appendChild(styleEl);
    }
    if (styleEl.textContent !== css) {
      styleEl.textContent = css;
    }
  }

  async function init() {
    const data = await browser.storage.local.get(["settings", "palette"]);
    currentSettings = mergeSettings(data.settings);
    currentPalette = data.palette || FALLBACK_PALETTE;
    applyTheme();
  }

  browser.storage.onChanged.addListener((changes, area) => {
    if (area !== "local") return;
    let dirty = false;
    if (changes.settings) {
      currentSettings = mergeSettings(changes.settings.newValue);
      dirty = true;
    }
    if (changes.palette) {
      currentPalette = changes.palette.newValue || FALLBACK_PALETTE;
      dirty = true;
    }
    if (dirty) applyTheme();
  });

  browser.runtime.onMessage.addListener((msg) => {
    if (msg && msg.type === "apply_theme") {
      init();
    }
  });

  init();
})();
