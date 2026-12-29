/* global
  loadSettingsIntoCache, applyConfigToForm, updateDashboardLinks,
  refreshServerAndHistory, runtimeSend, retryAllPending, clearHistoryList,
  wireNavButtons
*/

window.__activityRenderOpts = {
  limit: 40,
  emptyMsg: null,
};

let activityRefreshTimer = null;

function pageTabFromHash() {
  const h = String(location.hash || "")
    .replace(/^#/, "")
    .toLowerCase();
  if (
    h === "from-history" ||
    h === "import" ||
    h === "history-import" ||
    h === "log-from-history"
  ) {
    return "import";
  }
  return "activity";
}

function setPageTab(tab, opts) {
  const name = tab === "import" ? "import" : "activity";
  const activityBtn = document.getElementById("pageTabActivity");
  const importBtn = document.getElementById("pageTabImport");
  const panelActivity = document.getElementById("panelActivity");
  const panelImport = document.getElementById("panelImport");
  const brand = document.getElementById("pageBrandSub");

  if (activityBtn) {
    activityBtn.classList.toggle("active", name === "activity");
    activityBtn.setAttribute("aria-selected", name === "activity" ? "true" : "false");
    activityBtn.tabIndex = name === "activity" ? 0 : -1;
  }
  if (importBtn) {
    importBtn.classList.toggle("active", name === "import");
    importBtn.setAttribute("aria-selected", name === "import" ? "true" : "false");
    importBtn.tabIndex = name === "import" ? 0 : -1;
  }
  if (panelActivity) panelActivity.hidden = name !== "activity";
  if (panelImport) panelImport.hidden = name !== "import";
  if (brand) {
    brand.textContent = name === "import" ? "From history" : "Activity";
  }
  document.title =
    name === "import"
      ? "Lucid Immersion — From history"
      : "Lucid Immersion — Activity";

  if (!opts || opts.updateHash !== false) {
    const want = name === "import" ? "#from-history" : "#activity";
    if (location.hash !== want) {
      try {
        history.replaceState(null, "", want);
      } catch (_) {
        location.hash = want;
      }
    }
  }

  // Activity list auto-refresh only while that tab is visible
  if (name === "activity") {
    if (!activityRefreshTimer) {
      activityRefreshTimer = setInterval(() => {
        refreshServerAndHistory();
      }, 8000);
    }
    refreshServerAndHistory();
  } else if (activityRefreshTimer) {
    clearInterval(activityRefreshTimer);
    activityRefreshTimer = null;
  }
}

async function load() {
  const merged = await loadSettingsIntoCache();
  applyConfigToForm(merged);
  updateDashboardLinks();

  if (window.__immersionImport && typeof window.__immersionImport.load === "function") {
    await window.__immersionImport.load();
  }

  setPageTab(pageTabFromHash(), { updateHash: false });
  if (pageTabFromHash() === "activity") {
    await refreshServerAndHistory();
  }
}

const refreshHistoryBtn = document.getElementById("refreshHistory");
if (refreshHistoryBtn) {
  refreshHistoryBtn.addEventListener("click", async () => {
    if (refreshHistoryBtn.disabled) return;
    const origLabel = refreshHistoryBtn.textContent || "Refresh";
    refreshHistoryBtn.disabled = true;
    refreshHistoryBtn.textContent = "Refreshing…";
    try {
      await Promise.resolve(runtimeSend({ type: "LOCAL_LOG_FLUSH" })).catch(() => {});
      await Promise.resolve(refreshServerAndHistory());
    } finally {
      refreshHistoryBtn.disabled = false;
      refreshHistoryBtn.textContent = origLabel;
    }
  });
}
document.getElementById("clearHistory").addEventListener("click", () => clearHistoryList());
document.getElementById("retryAllPending").addEventListener("click", () => retryAllPending());
const queueBannerRetry = document.getElementById("queueBannerRetry");
if (queueBannerRetry) {
  queueBannerRetry.addEventListener("click", () => retryAllPending());
}

const pageTabActivity = document.getElementById("pageTabActivity");
if (pageTabActivity) {
  pageTabActivity.addEventListener("click", () => setPageTab("activity"));
}
const pageTabImport = document.getElementById("pageTabImport");
if (pageTabImport) {
  pageTabImport.addEventListener("click", () => setPageTab("import"));
}

const pageTabs = [pageTabActivity, pageTabImport].filter(Boolean);
for (const tabBtn of pageTabs) {
  tabBtn.addEventListener("keydown", (e) => {
    if (
      e.key !== "ArrowLeft" &&
      e.key !== "ArrowRight" &&
      e.key !== "Home" &&
      e.key !== "End"
    ) {
      return;
    }
    e.preventDefault();
    let idx = pageTabs.indexOf(tabBtn);
    if (e.key === "ArrowRight") idx = (idx + 1) % pageTabs.length;
    else if (e.key === "ArrowLeft") idx = (idx - 1 + pageTabs.length) % pageTabs.length;
    else if (e.key === "Home") idx = 0;
    else if (e.key === "End") idx = pageTabs.length - 1;
    const nextBtn = pageTabs[idx];
    const nextTab = nextBtn === pageTabImport ? "import" : "activity";
    setPageTab(nextTab);
    if (nextBtn && typeof nextBtn.focus === "function") nextBtn.focus();
  });
}

window.addEventListener("hashchange", () => {
  setPageTab(pageTabFromHash(), { updateHash: false });
});

wireNavButtons();
load();
