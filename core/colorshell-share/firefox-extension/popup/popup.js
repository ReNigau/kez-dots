(function () {
  "use strict";

  const { resolveEffectiveTheme, isDomainExcluded } = window.ColorshellPalette;
  let currentHost = "";

  function paintPopup(state) {
    const resolved = resolveEffectiveTheme(state.palette, state.settings);
    const t = resolved.tokens;
    const root = document.documentElement;
    root.style.setProperty("--p-bg", t.bgCanvas);
    root.style.setProperty("--p-card", t.bgElevated);
    root.style.setProperty("--p-fg", t.fgPrimary);
    root.style.setProperty("--p-muted", t.fgSecondary);
    root.style.setProperty("--p-accent", t.accentPrimary);
    root.style.setProperty("--p-on-accent", t.onAccent);

    const status = document.getElementById("sync-status");
    if (!state.settings.syncEnabled) {
      status.textContent = "Авто-синхр. выключена";
    } else if (state.nativeConnected) {
      status.textContent = "Colorshell подключён (live)";
    } else {
      status.textContent = state.nativeError ? "Кэш (bridge offline)" : "Ожидание bridge...";
    }

    document.getElementById("toggle-sync").checked = Boolean(state.settings.syncEnabled);
    document.getElementById("toggle-chrome").checked = Boolean(state.settings.syncBrowserChrome);
    document.getElementById("toggle-pages").checked = Boolean(state.settings.syncWebPages);

    document.getElementById("range-blur").value = state.settings.glassBlurPx;
    document.getElementById("val-blur").textContent = `${state.settings.glassBlurPx}px`;

    const chromePct = Math.round((Number(state.settings.chromeVibrancy) || 0.78) * 100);
    document.getElementById("range-chrome").value = chromePct;
    document.getElementById("val-chrome").textContent = `${chromePct}%`;

    document.querySelectorAll(".preset-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.preset === state.activePreset);
    });

    const exBtn = document.getElementById("btn-exclude");
    if (!currentHost) {
      exBtn.disabled = true;
      exBtn.textContent = "Системная вкладка";
    } else {
      exBtn.disabled = false;
      const excluded = isDomainExcluded(currentHost, state.settings.excludedDomains);
      exBtn.textContent = excluded ? `Включить для ${currentHost}` : `Исключить ${currentHost}`;
    }
  }

  async function refresh() {
    const tabs = await browser.tabs.query({ active: true, currentWindow: true });
    if (tabs[0] && tabs[0].url && /^https?:/i.test(tabs[0].url)) {
      try {
        currentHost = new URL(tabs[0].url).hostname;
      } catch (_) {}
    }
    const state = await browser.runtime.sendMessage({ action: "get_state" });
    paintPopup(state);
  }

  async function patch(data) {
    await browser.runtime.sendMessage({ action: "update_settings", patch: data });
    await refresh();
  }

  document.getElementById("toggle-sync").addEventListener("change", (e) => patch({ syncEnabled: e.target.checked }));
  document.getElementById("toggle-chrome").addEventListener("change", (e) => patch({ syncBrowserChrome: e.target.checked }));
  document.getElementById("toggle-pages").addEventListener("change", (e) => patch({ syncWebPages: e.target.checked }));

  document.getElementById("range-blur").addEventListener("input", (e) => {
    document.getElementById("val-blur").textContent = `${e.target.value}px`;
  });
  document.getElementById("range-blur").addEventListener("change", (e) => {
    patch({ glassBlurPx: Number(e.target.value) });
  });

  document.getElementById("range-chrome").addEventListener("input", (e) => {
    document.getElementById("val-chrome").textContent = `${e.target.value}%`;
  });
  document.getElementById("range-chrome").addEventListener("change", (e) => {
    patch({ chromeVibrancy: Number(e.target.value) / 100 });
  });

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await browser.runtime.sendMessage({ action: "set_preset", preset: btn.dataset.preset });
      await refresh();
    });
  });

  document.getElementById("btn-exclude").addEventListener("click", async () => {
    if (!currentHost) return;
    await browser.runtime.sendMessage({ action: "toggle_domain_exclusion", hostname: currentHost });
    await refresh();
  });

  document.getElementById("btn-force-sync").addEventListener("click", async () => {
    await browser.runtime.sendMessage({ action: "force_sync" });
    setTimeout(refresh, 250);
  });

  document.getElementById("btn-open-options").addEventListener("click", () => {
    browser.runtime.openOptionsPage();
    window.close();
  });

  refresh();
})();
