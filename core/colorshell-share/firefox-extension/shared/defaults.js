(function (global) {
  "use strict";

  const DEFAULT_QUICK_LINKS = [
    { title: "GitHub", url: "https://github.com" },
    { title: "YouTube", url: "https://youtube.com" },
    { title: "Arch Wiki", url: "https://wiki.archlinux.org" },
    { title: "Reddit", url: "https://reddit.com" },
    { title: "Gmail", url: "https://mail.google.com" },
    { title: "ChatGPT", url: "https://chatgpt.com" }
  ];

  const DEFAULT_SETTINGS = {
    // 1. Colorshell Sync & Theme Engine
    syncEnabled: true,
    syncBrowserChrome: true,
    syncWebPages: true,
    colorSchemeMode: "auto", // "auto" | "dark" | "light"
    accentSource: "primary", // "primary" | "secondary" | "tertiary" | "custom"
    customAccentColor: "#dd92db",
    accentVibrancy: 1.0, // 0.5 .. 1.6
    chromeVibrancy: 0.78, // 0.35 .. 1.0

    // 2. Blur, Glassmorphism & Geometry
    pageThemeMode: "adaptive-glass", // "adaptive-glass" | "deep-tint" | "subtle-accent" | "oled-pure"
    tintStrength: 82, // 0 .. 100
    surfaceOpacity: 0.86, // 0.40 .. 1.00
    glassBlurPx: 18, // 0 .. 40
    borderRadiusPx: 12, // 0 .. 28
    borderStyle: "hairline", // "hairline" | "glow" | "accent" | "none"

    // 3. Web Page Styling
    textContrastBoost: 1.0, // 0.85 .. 1.30
    recolorMediaSafe: true,
    customScrollbar: true,
    selectionHighlight: true,
    linkStyle: "accent", // "accent" | "glow-hover" | "underline" | "subtle"
    buttonStyle: "pill-accent", // "pill-accent" | "glass-outline" | "flat-tinted" | "site-default"
    pageFontOverride: "site-default", // "site-default" | "system-ui" | "Inter" | "JetBrains Mono" | "serif"
    animationsEnabled: true,
    excludedDomains: "localhost\n127.0.0.1",

    // 4. New Tab Customization
    newTabWallpaperMode: "colorshell-wallpaper", // "colorshell-wallpaper" | "gradient-mesh" | "solid-canvas"
    newTabWallpaperBlur: 14, // 0 .. 40
    newTabWallpaperDim: 42, // 0 .. 85
    newTabShowClock: true,
    newTabShowPalette: true,
    newTabSearchEngine: "google", // "google" | "duckduckgo" | "startpage" | "yandex" | "bing"
    newTabCompactMode: false,
    newTabQuickLinks: DEFAULT_QUICK_LINKS,

    // 5. Advanced
    customUserCss: ""
  };

  const FALLBACK_PALETTE = {
    isLight: false,
    engine: "pywal16",
    wallpaperPath: "",
    tokens: {
      bgCanvas: "#0e0c14",
      bgElevated: "#181523",
      bgSurface: "#1f1b2c",
      bgHover: "#282339",
      bgActive: "#362a48",
      activeTabBg: "#2c223b",
      fgPrimary: "#ece8f4",
      fgBold: "#f8f6fc",
      fgSecondary: "#b8afc9",
      fgMuted: "#867d99",
      accentPrimary: "#dd92db",
      accentSecondary: "#9fd6d2",
      accentTertiary: "#f0b98d",
      accentBtn: "#9f5ea0",
      onAccent: "#0d0e14",
      onAccentBtn: "#ffffff",
      hairline: "#2a2538",
      danger: "#f26d78",
      positive: "#6bd68a",
      warning: "#e8b86b"
    }
  };

  const PRESET_PALETTES = {
    colorshell: null, // live from daemon
    cyberpunk: {
      isLight: false,
      engine: "preset",
      tokens: {
        bgCanvas: "#0b0d17",
        bgElevated: "#131728",
        bgSurface: "#1a1f36",
        bgHover: "#232a47",
        bgActive: "#2f2247",
        activeTabBg: "#242245",
        fgPrimary: "#e8ecff",
        fgBold: "#ffffff",
        fgSecondary: "#a7b4db",
        fgMuted: "#7381ab",
        accentPrimary: "#ff5ca8",
        accentSecondary: "#38efdf",
        accentTertiary: "#ffd166",
        accentBtn: "#c7387f",
        onAccent: "#0b0d17",
        onAccentBtn: "#ffffff",
        hairline: "#293252",
        danger: "#ff5577",
        positive: "#4ae89a",
        warning: "#ffd166"
      }
    },
    nordicGlass: {
      isLight: false,
      engine: "preset",
      tokens: {
        bgCanvas: "#141820",
        bgElevated: "#1c222d",
        bgSurface: "#232a38",
        bgHover: "#2d3647",
        bgActive: "#334257",
        activeTabBg: "#283548",
        fgPrimary: "#e5e9f0",
        fgBold: "#eceff4",
        fgSecondary: "#b6c2d4",
        fgMuted: "#7e8ca3",
        accentPrimary: "#88c0d0",
        accentSecondary: "#81a1c1",
        accentTertiary: "#a3be8c",
        accentBtn: "#5e81ac",
        onAccent: "#141820",
        onAccentBtn: "#ffffff",
        hairline: "#2f384a",
        danger: "#bf616a",
        positive: "#a3be8c",
        warning: "#ebcb8b"
      }
    },
    frostLight: {
      isLight: true,
      engine: "preset",
      tokens: {
        bgCanvas: "#eef1f7",
        bgElevated: "#f7f9fc",
        bgSurface: "#ffffff",
        bgHover: "#e2e7f2",
        bgActive: "#d5dff2",
        activeTabBg: "#ffffff",
        fgPrimary: "#1d2230",
        fgBold: "#0e121b",
        fgSecondary: "#545d75",
        fgMuted: "#7d869e",
        accentPrimary: "#5a67d8",
        accentSecondary: "#319795",
        accentTertiary: "#d69e2e",
        accentBtn: "#4c51bf",
        onAccent: "#ffffff",
        onAccentBtn: "#ffffff",
        hairline: "#d4dbe8",
        danger: "#cf3c48",
        positive: "#289448",
        warning: "#b87b1e"
      }
    }
  };

  function mergeSettings(raw) {
    const merged = Object.assign({}, DEFAULT_SETTINGS, raw || {});
    if (!Array.isArray(merged.newTabQuickLinks)) {
      merged.newTabQuickLinks = DEFAULT_QUICK_LINKS.slice();
    }
    return merged;
  }

  global.ColorshellDefaults = {
    DEFAULT_QUICK_LINKS,
    DEFAULT_SETTINGS,
    FALLBACK_PALETTE,
    PRESET_PALETTES,
    mergeSettings
  };
})(typeof globalThis !== "undefined" ? globalThis : window);
