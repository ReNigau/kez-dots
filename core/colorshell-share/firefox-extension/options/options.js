(function () {
  "use strict";

  const { DEFAULT_SETTINGS, mergeSettings } = window.ColorshellDefaults;
  const { rgba, resolveEffectiveTheme } = window.ColorshellPalette;

  let stateCache = null;
  let toastTimer = null;

  function showToast(text) {
    const el = document.getElementById("save-toast");
    el.textContent = text || "Сохранено";
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 1300);
  }

  function formatRangeValue(input, val) {
    if (input.dataset.percent) return `${Math.round(Number(val) * 100)}%`;
    if (input.dataset.suffix) return `${val}${input.dataset.suffix}`;
    if (input.dataset.key === "accentVibrancy" || input.dataset.key === "textContrastBoost") {
      return `${Number(val).toFixed(2)}x`;
    }
    return String(val);
  }

  function paintUi(state) {
    stateCache = state;
    const settings = mergeSettings(state.settings);
    const resolved = resolveEffectiveTheme(state.palette, settings);
    const t = resolved.tokens;

    const root = document.documentElement;
    root.style.setProperty("--op-bg", t.bgCanvas);
    root.style.setProperty("--op-elevated", rgba(t.bgElevated, 0.82));
    root.style.setProperty("--op-surface", rgba(t.bgSurface, 0.78));
    root.style.setProperty("--op-fg", t.fgPrimary);
    root.style.setProperty("--op-fg-bold", t.fgBold);
    root.style.setProperty("--op-muted", t.fgSecondary);
    root.style.setProperty("--op-accent", t.accentPrimary);
    root.style.setProperty("--op-accent-2", t.accentSecondary);
    root.style.setProperty("--op-on-accent", t.onAccent);

    const status = document.getElementById("bridge-status");
    if (!settings.syncEnabled) status.textContent = "Авто-синхр. выключена";
    else if (state.nativeConnected) status.textContent = "Colorshell подключён (live)";
    else status.textContent = "Локальный кэш (bridge offline)";

    document.querySelectorAll(".pill").forEach((p) => {
      p.classList.toggle("active", p.dataset.preset === state.activePreset);
    });

    // Populate all inputs bound by data-key
    document.querySelectorAll("[data-key]").forEach((el) => {
      const key = el.dataset.key;
      const val = settings[key];
      if (el.type === "checkbox") {
        el.checked = Boolean(val);
      } else if (el.type === "range") {
        el.value = val;
        const lbl = document.querySelector(`[data-val-for="${key}"]`);
        if (lbl) lbl.textContent = formatRangeValue(el, val);
      } else {
        el.value = val !== undefined && val !== null ? String(val) : "";
      }
    });

    // Render quick links editor
    const editor = document.getElementById("links-editor");
    editor.innerHTML = "";
    settings.newTabQuickLinks.forEach((item, idx) => {
      const chip = document.createElement("div");
      chip.className = "link-chip";
      const label = document.createElement("span");
      label.textContent = `${item.title} (${item.url})`;
      const del = document.createElement("button");
      del.type = "button";
      del.textContent = "×";
      del.title = "Удалить";
      del.addEventListener("click", () => {
        const next = settings.newTabQuickLinks.slice();
        next.splice(idx, 1);
        savePatch({ newTabQuickLinks: next });
      });
      chip.append(label, del);
      editor.appendChild(chip);
    });

    // Update live preview card
    const pv = document.getElementById("live-preview");
    pv.style.background = rgba(t.bgSurface, settings.surfaceOpacity);
    pv.style.color = t.fgPrimary;
    pv.style.borderRadius = `${settings.borderRadiusPx}px`;
    pv.style.backdropFilter = `blur(${settings.glassBlurPx}px)`;
    if (settings.borderStyle === "accent") pv.style.borderColor = t.accentPrimary;
    else if (settings.borderStyle === "glow") pv.style.borderColor = rgba(t.accentPrimary, 0.45);
    else if (settings.borderStyle === "none") pv.style.borderColor = "transparent";
    else pv.style.borderColor = rgba(t.hairline, 0.7);

    const pvLink = pv.querySelector("a");
    pvLink.style.color = t.accentPrimary;
    const pvBtn = pv.querySelector(".pv-btn");
    pvBtn.style.background = t.accentPrimary;
    pvBtn.style.color = t.onAccent;
    pvBtn.style.borderRadius = `${Math.max(4, Math.round(settings.borderRadiusPx * 0.7))}px`;
    const pvInput = pv.querySelector(".pv-input");
    pvInput.style.borderRadius = `${Math.max(4, Math.round(settings.borderRadiusPx * 0.7))}px`;
  }

  async function refresh() {
    const state = await browser.runtime.sendMessage({ action: "get_state" });
    paintUi(state);
  }

  async function savePatch(patch) {
    await browser.runtime.sendMessage({ action: "update_settings", patch });
    showToast("Сохранено и применено");
    await refresh();
  }

  // Bind all form controls
  document.querySelectorAll("[data-key]").forEach((el) => {
    const key = el.dataset.key;
    if (el.type === "range") {
      el.addEventListener("input", () => {
        const lbl = document.querySelector(`[data-val-for="${key}"]`);
        if (lbl) lbl.textContent = formatRangeValue(el, el.value);
      });
      el.addEventListener("change", () => {
        savePatch({ [key]: Number(el.value) });
      });
    } else if (el.type === "checkbox") {
      el.addEventListener("change", () => {
        savePatch({ [key]: el.checked });
      });
    } else if (el.tagName === "TEXTAREA") {
      let deb = null;
      el.addEventListener("input", () => {
        clearTimeout(deb);
        deb = setTimeout(() => savePatch({ [key]: el.value }), 450);
      });
    } else {
      el.addEventListener("change", () => {
        savePatch({ [key]: el.value });
      });
    }
  });

  document.querySelectorAll(".pill").forEach((pill) => {
    pill.addEventListener("click", async () => {
      await browser.runtime.sendMessage({ action: "set_preset", preset: pill.dataset.preset });
      showToast(`Пресет: ${pill.textContent}`);
      await refresh();
    });
  });

  document.getElementById("btn-add-link").addEventListener("click", () => {
    const titleEl = document.getElementById("new-link-title");
    const urlEl = document.getElementById("new-link-url");
    const title = titleEl.value.trim();
    let url = urlEl.value.trim();
    if (!title || !url) return;
    if (!/^https?:\/\//i.test(url)) url = `https://${url}`;
    const links = (stateCache && stateCache.settings.newTabQuickLinks ? stateCache.settings.newTabQuickLinks : []).slice();
    links.push({ title, url });
    titleEl.value = "";
    urlEl.value = "";
    savePatch({ newTabQuickLinks: links });
  });

  document.getElementById("btn-sync-now").addEventListener("click", async () => {
    await browser.runtime.sendMessage({ action: "force_sync" });
    showToast("Синхронизация запущена");
    setTimeout(refresh, 300);
  });

  document.getElementById("btn-reset").addEventListener("click", async () => {
    await browser.runtime.sendMessage({ action: "reset_settings" });
    showToast("Настройки сброшены");
    await refresh();
  });

  document.getElementById("btn-export").addEventListener("click", () => {
    if (!stateCache) return;
    const blob = new Blob([JSON.stringify(stateCache.settings, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "colorshell-firefox-settings.json";
    a.click();
    URL.revokeObjectURL(a.href);
  });

  document.getElementById("btn-import").addEventListener("click", () => {
    document.getElementById("file-import").click();
  });

  document.getElementById("file-import").addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      await savePatch(mergeSettings(parsed));
      showToast("Настройки импортированы");
    } catch (_) {
      showToast("Ошибка JSON файла");
    }
    e.target.value = "";
  });

  refresh();
})();
