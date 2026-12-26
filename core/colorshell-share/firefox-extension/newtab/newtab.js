(function () {
  "use strict";

  const { DEFAULT_SETTINGS, FALLBACK_PALETTE, mergeSettings } = window.ColorshellDefaults;
  const { rgba, resolveEffectiveTheme } = window.ColorshellPalette;

  const SEARCH_ENGINES = {
    google: { label: "Google", url: "https://www.google.com/search?q=" },
    duckduckgo: { label: "DuckDuckGo", url: "https://duckduckgo.com/?q=" },
    startpage: { label: "Startpage", url: "https://www.startpage.com/do/search?query=" },
    yandex: { label: "Яндекс", url: "https://ya.ru/search/?text=" },
    bing: { label: "Bing", url: "https://www.bing.com/search?q=" }
  };

  function updateClock() {
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, "0");
    const mm = String(now.getMinutes()).padStart(2, "0");
    document.getElementById("clock-time").textContent = `${hh}:${mm}`;
    document.getElementById("clock-date").textContent = now.toLocaleDateString("ru-RU", {
      weekday: "long",
      day: "numeric",
      month: "long"
    });
  }

  function renderLinks(links) {
    const grid = document.getElementById("links-grid");
    grid.innerHTML = "";
    for (const item of links) {
      if (!item || !item.url) continue;
      const a = document.createElement("a");
      a.className = "link-tile";
      a.href = item.url;
      const mono = document.createElement("div");
      mono.className = "link-monogram";
      mono.textContent = (item.title || item.url).trim().charAt(0).toUpperCase();
      const title = document.createElement("div");
      title.className = "link-title";
      title.textContent = item.title || item.url;
      a.append(mono, title);
      grid.appendChild(a);
    }
  }

  function renderSwatches(tokens) {
    const box = document.getElementById("swatches");
    box.innerHTML = "";
    const keys = [
      tokens.bgCanvas,
      tokens.bgElevated,
      tokens.accentPrimary,
      tokens.accentSecondary,
      tokens.accentTertiary,
      tokens.fgPrimary
    ];
    for (const hex of keys) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "swatch";
      btn.style.backgroundColor = hex;
      btn.title = `${hex} — скопировать`;
      btn.addEventListener("click", () => {
        navigator.clipboard.writeText(hex).catch(() => {});
        const st = document.getElementById("palette-status");
        st.textContent = `Скопировано: ${hex}`;
        setTimeout(() => {
          st.textContent = "Colorshell Sync";
        }, 1400);
      });
      box.appendChild(btn);
    }
  }

  function applyState(data) {
    const settings = mergeSettings(data.settings || DEFAULT_SETTINGS);
    const palette = data.palette || FALLBACK_PALETTE;
    const resolved = resolveEffectiveTheme(palette, settings);
    const t = resolved.tokens;

    const root = document.documentElement;
    const surfAlpha = Math.max(0.4, Math.min(1.0, Number(settings.surfaceOpacity) || 0.82));
    root.style.setProperty("--nt-bg", t.bgCanvas);
    root.style.setProperty("--nt-elevated", rgba(t.bgElevated, surfAlpha * 0.85));
    root.style.setProperty("--nt-surface", rgba(t.bgSurface, surfAlpha * 0.8));
    root.style.setProperty("--nt-fg", t.fgPrimary);
    root.style.setProperty("--nt-fg-bold", t.fgBold);
    root.style.setProperty("--nt-fg-muted", t.fgSecondary);
    root.style.setProperty("--nt-accent", t.accentPrimary);
    root.style.setProperty("--nt-accent-2", t.accentSecondary);
    root.style.setProperty("--nt-on-accent", t.onAccent);
    root.style.setProperty("--nt-blur", `${settings.glassBlurPx}px`);
    root.style.setProperty("--nt-radius", `${settings.borderRadiusPx}px`);
    root.style.setProperty("--nt-wp-blur", `${settings.newTabWallpaperBlur}px`);
    root.style.setProperty("--nt-wp-dim", `${(Number(settings.newTabWallpaperDim) || 0) / 100}`);

    let border = `rgba(255,255,255,0.14)`;
    if (settings.borderStyle === "glow") border = rgba(t.accentPrimary, 0.36);
    else if (settings.borderStyle === "accent") border = rgba(t.accentPrimary, 0.65);
    else if (settings.borderStyle === "none") border = "transparent";
    root.style.setProperty("--nt-border", border);

    const bgLayer = document.getElementById("bg-layer");
    bgLayer.classList.remove("gradient-mesh");
    bgLayer.style.backgroundImage = "";
    if (settings.newTabWallpaperMode === "colorshell-wallpaper" && data.wallpaperDataUri) {
      bgLayer.style.backgroundImage = `url("${data.wallpaperDataUri}")`;
    } else if (settings.newTabWallpaperMode === "gradient-mesh" || !data.wallpaperDataUri) {
      if (settings.newTabWallpaperMode !== "solid-canvas") {
        bgLayer.classList.add("gradient-mesh");
      }
    }

    const container = document.getElementById("container");
    container.classList.toggle("compact", Boolean(settings.newTabCompactMode));

    document.getElementById("clock-block").classList.toggle("hidden", !settings.newTabShowClock);
    document.getElementById("palette-bar").classList.toggle("hidden", !settings.newTabShowPalette);

    const engine = SEARCH_ENGINES[settings.newTabSearchEngine] || SEARCH_ENGINES.google;
    document.getElementById("search-badge").textContent = engine.label;
    document.getElementById("search-form").dataset.engineUrl = engine.url;

    const wpName = palette.wallpaperPath ? palette.wallpaperPath.split("/").pop() : palette.engine || "colorshell";
    document.getElementById("wallpaper-name").textContent = wpName;
    document.getElementById("palette-status").textContent =
      data.activePreset && data.activePreset !== "colorshell"
        ? `Пресет: ${data.activePreset}`
        : data.nativeConnected
        ? "Colorshell Sync: онлайн"
        : "Colorshell Sync (кэш)";

    renderLinks(settings.newTabQuickLinks);
    renderSwatches(t);
  }

  async function loadAll() {
    const data = await browser.storage.local.get([
      "settings",
      "palette",
      "wallpaperDataUri",
      "activePreset",
      "nativeConnected"
    ]);
    applyState(data);
  }

  document.getElementById("search-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const q = document.getElementById("search-input").value.trim();
    if (!q) return;
    if (/^https?:\/\//i.test(q) || (/^[a-z0-9.-]+\.[a-z]{2,}(\/.*)?$/i.test(q) && !q.includes(" "))) {
      window.location.href = /^https?:\/\//i.test(q) ? q : `https://${q}`;
    } else {
      const base = e.currentTarget.dataset.engineUrl || SEARCH_ENGINES.google.url;
      window.location.href = base + encodeURIComponent(q);
    }
  });

  document.getElementById("btn-sync").addEventListener("click", () => {
    browser.runtime.sendMessage({ action: "force_sync" }).catch(() => {});
  });

  document.getElementById("btn-options").addEventListener("click", () => {
    browser.runtime.openOptionsPage();
  });

  browser.storage.onChanged.addListener((changes, area) => {
    if (area === "local") loadAll();
  });

  updateClock();
  setInterval(updateClock, 15000);
  loadAll();
})();
