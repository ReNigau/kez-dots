(function () {
  "use strict";

  const { DEFAULT_SETTINGS, FALLBACK_PALETTE, PRESET_PALETTES, mergeSettings } = window.ColorshellDefaults;
  const { rgba, mixHex, resolveEffectiveTheme } = window.ColorshellPalette;

  let nativePort = null;
  let reconnectTimer = null;

  let state = {
    settings: mergeSettings(DEFAULT_SETTINGS),
    palette: FALLBACK_PALETTE,
    activePreset: "colorshell",
    nativeConnected: false,
    nativeError: null,
    lastSync: null
  };

  function buildFirefoxTheme(resolved, settings) {
    const t = resolved.tokens;
    const vib = Math.max(0.35, Math.min(1.0, Number(settings.chromeVibrancy) || 0.78));
    const bgAlpha = Math.max(0.45, vib * 0.92);
    const toolbarAlpha = Math.max(0.45, vib * 0.86);
    const popupAlpha = Math.min(0.96, vib + 0.14);

    return {
      colors: {
        frame: rgba(t.bgCanvas, bgAlpha),
        frame_inactive: rgba(t.bgCanvas, Math.max(0.38, bgAlpha - 0.12)),
        tab_background_text: t.fgSecondary,
        tab_text: t.fgBold,
        tab_selected: rgba(t.activeTabBg, Math.min(0.95, toolbarAlpha + 0.08)),
        tab_line: t.accentPrimary,
        tab_loading: t.accentPrimary,
        toolbar: rgba(t.bgElevated, toolbarAlpha),
        toolbar_text: t.fgPrimary,
        toolbar_field: rgba(t.bgCanvas, Math.min(0.92, toolbarAlpha + 0.05)),
        toolbar_field_text: t.fgPrimary,
        toolbar_field_border: rgba(t.hairline, 0.75),
        toolbar_field_focus: rgba(t.bgSurface, 0.94),
        toolbar_field_text_focus: t.fgBold,
        toolbar_field_border_focus: t.accentPrimary,
        toolbar_field_highlight: t.accentPrimary,
        toolbar_field_highlight_text: t.onAccent,
        toolbar_top_separator: rgba(t.hairline, 0.4),
        toolbar_bottom_separator: rgba(t.hairline, 0.4),
        toolbar_vertical_separator: rgba(t.hairline, 0.35),
        icons: t.fgSecondary,
        icons_attention: t.accentPrimary,
        button_background_hover: rgba(t.fgPrimary, 0.10),
        button_background_active: rgba(t.accentPrimary, 0.24),
        popup: rgba(t.bgElevated, popupAlpha),
        popup_text: t.fgPrimary,
        popup_border: rgba(t.accentPrimary, 0.28),
        popup_highlight: rgba(t.accentPrimary, 0.22),
        popup_highlight_text: t.fgBold,
        sidebar: rgba(t.bgCanvas, Math.min(0.92, bgAlpha + 0.06)),
        sidebar_text: t.fgPrimary,
        sidebar_border: rgba(t.hairline, 0.55),
        sidebar_highlight: rgba(t.accentPrimary, 0.24),
        sidebar_highlight_text: t.fgBold,
        ntp_background: t.bgCanvas,
        ntp_text: t.fgPrimary,
        ntp_card_background: rgba(t.bgElevated, 0.85)
      },
      properties: {
        color_scheme: resolved.isLight ? "light" : "dark",
        content_color_scheme: resolved.isLight ? "light" : "dark"
      }
    };
  }

  function getActivePalette() {
    if (state.activePreset && state.activePreset !== "colorshell" && PRESET_PALETTES[state.activePreset]) {
      return PRESET_PALETTES[state.activePreset];
    }
    return state.palette || FALLBACK_PALETTE;
  }

  async function applyBrowserTheme() {
    try {
      if (state.settings.syncBrowserChrome) {
        const resolved = resolveEffectiveTheme(getActivePalette(), state.settings);
        await browser.theme.update(buildFirefoxTheme(resolved, state.settings));
      } else {
        await browser.theme.reset();
      }
    } catch (err) {
      console.warn("Colorshell theme update failed:", err);
    }
  }

  async function broadcastToTabs() {
    try {
      const tabs = await browser.tabs.query({});
      for (const tab of tabs) {
        if (!tab.id || !tab.url || tab.url.startsWith("about:") || tab.url.startsWith("moz-extension:")) {
          continue;
        }
        browser.tabs.sendMessage(tab.id, { type: "apply_theme" }).catch(() => {});
      }
    } catch (err) {
      console.warn("Broadcast failed:", err);
    }
  }

  async function persistAndApply(extraStorage = {}) {
    const activePalette = getActivePalette();
    await browser.storage.local.set(
      Object.assign(
        {
          settings: state.settings,
          palette: activePalette,
          daemonPalette: state.palette,
          activePreset: state.activePreset,
          nativeConnected: state.nativeConnected,
          nativeError: state.nativeError,
          lastSync: state.lastSync
        },
        extraStorage
      )
    );
    await applyBrowserTheme();
    await broadcastToTabs();
  }

  function disconnectNative() {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (nativePort) {
      try {
        nativePort.disconnect();
      } catch (_) {}
      nativePort = null;
    }
    state.nativeConnected = false;
  }

  function scheduleReconnect() {
    if (!state.settings.syncEnabled) return;
    if (reconnectTimer) return;
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      connectNative();
    }, 5000);
  }

  function connectNative() {
    if (!state.settings.syncEnabled) {
      disconnectNative();
      return;
    }
    if (nativePort) return;

    try {
      nativePort = browser.runtime.connectNative("colorshell_firefox_bridge");
      state.nativeConnected = true;
      state.nativeError = null;

      nativePort.onMessage.addListener(async (msg) => {
        if (!msg || !msg.ok) {
          state.nativeError = (msg && msg.error) || "Unknown bridge error";
          await browser.storage.local.set({ nativeError: state.nativeError });
          return;
        }
        if (msg.type === "palette" && msg.palette) {
          state.palette = msg.palette;
          state.lastSync = Date.now();
          state.nativeConnected = true;
          state.nativeError = null;
          const extra = {};
          if (typeof msg.wallpaperDataUri === "string" && msg.wallpaperDataUri.startsWith("data:image/")) {
            extra.wallpaperDataUri = msg.wallpaperDataUri;
          }
          await persistAndApply(extra);
        }
      });

      nativePort.onDisconnect.addListener(async (p) => {
        const err = (p && p.error && p.error.message) || (browser.runtime.lastError && browser.runtime.lastError.message) || "Native host disconnected";
        nativePort = null;
        state.nativeConnected = false;
        state.nativeError = err;
        await browser.storage.local.set({ nativeConnected: false, nativeError: err });
        scheduleReconnect();
      });

      nativePort.postMessage({ action: "get_palette", includeWallpaper: true });
    } catch (err) {
      nativePort = null;
      state.nativeConnected = false;
      state.nativeError = String(err && err.message ? err.message : err);
      scheduleReconnect();
    }
  }

  async function init() {
    const stored = await browser.storage.local.get([
      "settings",
      "daemonPalette",
      "palette",
      "activePreset"
    ]);
    state.settings = mergeSettings(stored.settings);
    state.palette = stored.daemonPalette || stored.palette || FALLBACK_PALETTE;
    state.activePreset = stored.activePreset || "colorshell";

    await persistAndApply();
    if (state.settings.syncEnabled) {
      connectNative();
    }
  }

  browser.runtime.onMessage.addListener((msg) => {
    if (!msg || !msg.action) return undefined;

    if (msg.action === "get_state") {
      return browser.storage.local.get(["wallpaperDataUri"]).then((res) => ({
        settings: state.settings,
        palette: getActivePalette(),
        daemonPalette: state.palette,
        activePreset: state.activePreset,
        nativeConnected: state.nativeConnected,
        nativeError: state.nativeError,
        lastSync: state.lastSync,
        hasWallpaper: Boolean(res.wallpaperDataUri)
      }));
    }

    if (msg.action === "update_settings") {
      const prevSync = state.settings.syncEnabled;
      state.settings = mergeSettings(Object.assign({}, state.settings, msg.patch || {}));
      return persistAndApply().then(() => {
        if (!prevSync && state.settings.syncEnabled) connectNative();
        else if (prevSync && !state.settings.syncEnabled) disconnectNative();
        return { ok: true, settings: state.settings };
      });
    }

    if (msg.action === "set_preset") {
      state.activePreset = msg.preset || "colorshell";
      return persistAndApply().then(() => ({ ok: true, activePreset: state.activePreset }));
    }

    if (msg.action === "force_sync") {
      state.activePreset = "colorshell";
      if (!nativePort) {
        connectNative();
      }
      if (nativePort) {
        try {
          nativePort.postMessage({ action: "trigger_sync", includeWallpaper: true });
        } catch (_) {}
      }
      return persistAndApply().then(() => ({ ok: true }));
    }

    if (msg.action === "reset_settings") {
      state.settings = mergeSettings(DEFAULT_SETTINGS);
      state.activePreset = "colorshell";
      return persistAndApply().then(() => {
        if (state.settings.syncEnabled) connectNative();
        return { ok: true, settings: state.settings };
      });
    }

    if (msg.action === "toggle_domain_exclusion") {
      const host = String(msg.hostname || "").trim().toLowerCase();
      if (!host) return Promise.resolve({ ok: false });
      const lines = String(state.settings.excludedDomains || "")
        .split(/[\n,;]+/)
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean);
      const idx = lines.indexOf(host);
      let excluded = false;
      if (idx >= 0) {
        lines.splice(idx, 1);
        excluded = false;
      } else {
        lines.push(host);
        excluded = true;
      }
      state.settings.excludedDomains = lines.join("\n");
      return persistAndApply().then(() => ({ ok: true, excluded, excludedDomains: state.settings.excludedDomains }));
    }

    return undefined;
  });

  init();
})();
