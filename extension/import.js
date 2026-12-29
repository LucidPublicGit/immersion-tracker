/* global
  loadSettingsIntoCache, applyConfigToForm, updateDashboardLinks,
  runtimeSend, wireNavButtons, setStatus, setServerChip, checkServerHealth,
  storageGet, storageSet, renderStatusWithUndo,
  openHistoryPage, openSettingsPage, openImportPage, cachedSettings,
  grantConfiguredServer, validRuleChannelId, syncChannelRuleToServer,
  patchCachedServerYoutubeRules, addTokensToList, removeTokensFromList, trackerFetch
*/

/** @type {Array<any>} */
let readyCandidates = [];
/** @type {Array<any>} */
let unfinishedCandidates = [];
let activeTab = "ready"; // "ready" | "unfinished"
let searchQuery = "";
const trustedChannelIds = new Set();
let lastViewer = { viewerChannelId: "", viewerHandle: "" };
let lastSettings = {
  minWatchedSeconds: 300,
  threshold: 0.9,
  preferJapanese: true,
};
let lastScanMetaText = "";
let scanning = false;
let logging = false;
let persistTimer = null;
let sectionCollapsed = false;

const SCAN_CACHE_KEY = "historyScanCache";
const SCAN_CACHE_TTL_MS = 7 * 86400000;
/** Drop scans from before the active-session account fix (those labeled the wrong history). */
const SCAN_CACHE_REVISION = 3;
const COLLAPSED_KEY = "historyImportCollapsed";
const HISTORY_REJECTED_KEY = "ytHistoryRejectedIds";
const MAX_HISTORY_REJECTED = 8000;

function importUiPresent() {
  return !!document.getElementById("scanHistory");
}

/** Popup (and any host with data-import-compact) — ready-only compact UI. */
function isCompactImport() {
  if (document.body && document.body.classList.contains("popup")) return true;
  const sec = document.getElementById("secLogHistory");
  return !!(sec && sec.getAttribute("data-import-compact") === "1");
}

function allCandidates() {
  return readyCandidates.concat(unfinishedCandidates);
}

function activeList() {
  // Compact popup only lists ready-to-log videos
  if (isCompactImport()) return readyCandidates;
  return activeTab === "unfinished" ? unfinishedCandidates : readyCandidates;
}

function ruleChannelId(raw) {
  if (typeof validRuleChannelId === "function") return validRuleChannelId(raw);
  let cid = String(raw || "").trim();
  if (!cid) return "";
  if (cid.toLowerCase().startsWith("yt:")) cid = cid.slice(3).trim();
  if (!cid || cid.toLowerCase().startsWith("video:")) return "";
  if (/\s/.test(cid)) return "";
  return cid;
}

function normChannelKey(raw) {
  return ruleChannelId(raw).toLowerCase();
}

function isChannelTrusted(channelId) {
  const key = normChannelKey(channelId);
  return !!key && trustedChannelIds.has(key);
}

function matchesSearch(c, query) {
  const q = String(query || "").trim().toLowerCase();
  if (!q) return true;
  const title = String((c && c.title) || "").toLowerCase();
  const channel = String((c && c.channelTitle) || "").toLowerCase();
  const cid = String((c && c.channelId) || "").toLowerCase();
  return title.includes(q) || channel.includes(q) || cid.includes(q);
}

function visibleList() {
  const list = activeList();
  if (isCompactImport() || !searchQuery.trim()) return list;
  return list.filter((c) => matchesSearch(c, searchQuery));
}

async function loadTrustedChannelsFromStorage() {
  if (typeof storageGet !== "function") return;
  try {
    const stored = await storageGet({
      serverYoutubeRules: null,
      trustedChannels: "",
    });
    const rules = stored && stored.serverYoutubeRules;
    if (rules && Array.isArray(rules.trusted_channels)) {
      for (const item of rules.trusted_channels) {
        const raw = typeof item === "string" ? item : item && item.channel_id;
        const k = normChannelKey(raw);
        if (k) trustedChannelIds.add(k);
      }
    }
    const localRaw = stored && stored.trustedChannels;
    const localList = Array.isArray(localRaw)
      ? localRaw
      : String(localRaw || "")
          .split(/[\n,]+/)
          .map((s) => s.trim())
          .filter(Boolean);
    for (const item of localList) {
      const k = normChannelKey(item);
      if (k) trustedChannelIds.add(k);
    }
  } catch (_) {}
}

async function persistRejectedVideoIds(videoIds) {
  const ids = (Array.isArray(videoIds) ? videoIds : [videoIds])
    .map((v) => String(v || "").trim())
    .filter(Boolean);
  if (!ids.length) return { ok: true, count: 0 };

  if (typeof runtimeSend === "function") {
    try {
      const res = await runtimeSend({ type: "HISTORY_REJECT", videoIds: ids });
      if (res && res.ok) return res;
    } catch (_) {}
  }

  // Fallback: write directly to ytHistoryRejectedIds in storage.local (same format as background.js)
  if (typeof storageGet === "function" && typeof storageSet === "function") {
    try {
      const data = await storageGet({ [HISTORY_REJECTED_KEY]: {} });
      const raw = data && data[HISTORY_REJECTED_KEY];
      const map = raw && typeof raw === "object" && !Array.isArray(raw) ? Object.assign({}, raw) : {};
      const now = new Date().toISOString();
      for (const vid of ids) map[vid] = now;
      const keys = Object.keys(map);
      if (keys.length > MAX_HISTORY_REJECTED) {
        const sorted = keys
          .map((k) => ({ k, t: map[k] || "" }))
          .sort((a, b) => String(a.t).localeCompare(String(b.t)));
        for (const d of sorted.slice(0, keys.length - MAX_HISTORY_REJECTED)) {
          delete map[d.k];
        }
      }
      await storageSet({ [HISTORY_REJECTED_KEY]: map });
      return { ok: true, count: ids.length };
    } catch (_) {}
  }
  return { ok: false, count: 0 };
}

async function unpersistRejectedVideoIds(videoIds) {
  const ids = (Array.isArray(videoIds) ? videoIds : [videoIds])
    .map((v) => String(v || "").trim())
    .filter(Boolean);
  if (!ids.length) return { ok: true, removed: 0 };

  if (typeof runtimeSend === "function") {
    try {
      const res = await runtimeSend({ type: "HISTORY_UNREJECT", videoIds: ids });
      if (res && res.ok) return res;
    } catch (_) {}
  }

  // Fallback: remove directly from ytHistoryRejectedIds in storage.local
  if (typeof storageGet === "function" && typeof storageSet === "function") {
    try {
      const data = await storageGet({ [HISTORY_REJECTED_KEY]: {} });
      const raw = data && data[HISTORY_REJECTED_KEY];
      const map = raw && typeof raw === "object" && !Array.isArray(raw) ? Object.assign({}, raw) : {};
      let removed = 0;
      for (const vid of ids) {
        if (map[vid]) {
          delete map[vid];
          removed++;
        }
      }
      await storageSet({ [HISTORY_REJECTED_KEY]: map });
      return { ok: true, removed };
    } catch (_) {}
  }
  return { ok: false, removed: 0 };
}

function restoreRemovedCandidates(removedReady, removedUnf) {
  const readyIds = new Set(readyCandidates.map((c) => c.videoId));
  for (const entry of removedReady || []) {
    if (!entry || !entry.item || readyIds.has(entry.item.videoId)) continue;
    const idx = Math.min(Math.max(0, entry.index), readyCandidates.length);
    readyCandidates.splice(idx, 0, entry.item);
    readyIds.add(entry.item.videoId);
  }
  const unfIds = new Set(unfinishedCandidates.map((c) => c.videoId));
  for (const entry of removedUnf || []) {
    if (!entry || !entry.item || unfIds.has(entry.item.videoId)) continue;
    const idx = Math.min(Math.max(0, entry.index), unfinishedCandidates.length);
    unfinishedCandidates.splice(idx, 0, entry.item);
    unfIds.add(entry.item.videoId);
  }
}

async function rejectCandidateImmediately(videoId) {
  const vid = String(videoId || "").trim();
  if (!vid) return;
  const removedReady = [];
  const removedUnf = [];
  readyCandidates.forEach((c, index) => {
    if (c.videoId === vid) removedReady.push({ index, item: c });
  });
  unfinishedCandidates.forEach((c, index) => {
    if (c.videoId === vid) removedUnf.push({ index, item: c });
  });
  readyCandidates = readyCandidates.filter((c) => c.videoId !== vid);
  unfinishedCandidates = unfinishedCandidates.filter((c) => c.videoId !== vid);
  renderList();
  syncImportBadgeCount();
  await persistRejectedVideoIds([vid]);
  await persistScanCache();
  setImportStatus("Rejected — hidden on future scans.", "ok", {
    label: "Undo",
    timeoutMs: 9000,
    onUndo: async () => {
      await unpersistRejectedVideoIds([vid]);
      restoreRemovedCandidates(removedReady, removedUnf);
      renderList();
      syncImportBadgeCount();
      await persistScanCache();
      setImportStatus("Restored rejected video.", "ok");
    },
  });
}

function addLocalToken(raw, value) {
  if (typeof addTokensToList === "function") return addTokensToList(raw, [value]);
  const items = String(raw || "")
    .split(/[\n,]+/)
    .map((s) => s.trim())
    .filter(Boolean);
  const key = String(value || "").trim().toLowerCase();
  if (key && !items.some((x) => x.toLowerCase() === key)) items.push(String(value).trim());
  return items.join("\n");
}

function removeLocalToken(raw, value) {
  if (typeof removeTokensFromList === "function") return removeTokensFromList(raw, [value]);
  const key = String(value || "").trim().toLowerCase();
  return String(raw || "")
    .split(/[\n,]+/)
    .map((s) => s.trim())
    .filter((s) => s && s.toLowerCase() !== key)
    .join("\n");
}

function updateTrustedButtonsForChannel(channelId, trusted) {
  const isTrusted = trusted !== false;
  const key = normChannelKey(channelId);
  if (!key || typeof document.querySelectorAll !== "function") return;
  const btns = document.querySelectorAll("button.import-ch-trust");
  for (const btn of btns) {
    if (normChannelKey(btn.dataset && btn.dataset.channelId) === key) {
      const chLabel = (btn.dataset && btn.dataset.channelLabel) || channelId;
      if (isTrusted) {
        btn.textContent = "Trusted";
        btn.classList.add("active", "is-trusted");
        btn.disabled = true;
        btn.setAttribute("aria-pressed", "true");
        btn.setAttribute("aria-label", "Trusted channel " + chLabel);
        btn.title = "Trusted Japanese channel: " + chLabel;
      } else {
        btn.textContent = "Trust ch";
        btn.classList.remove("active", "is-trusted");
        btn.disabled = false;
        btn.setAttribute("aria-pressed", "false");
        btn.setAttribute("aria-label", "Trust channel " + chLabel);
        btn.title = "Trust channel " + chLabel + " as Japanese (syncs to server)";
      }
    }
  }
}

function localListHasChannel(raw, targetKey) {
  if (!targetKey) return false;
  const items = Array.isArray(raw)
    ? raw
    : String(raw || "")
        .split(/[\n,]+/)
        .map((s) => s.trim())
        .filter(Boolean);
  return items.some((item) => normChannelKey(item) === targetKey);
}

function serverRulesEntryKey(entry) {
  const raw =
    entry && typeof entry === "object"
      ? entry.channel_id || entry.channelId || entry.id || ""
      : entry;
  return normChannelKey(raw);
}

function serverRulesListHasChannel(list, targetKey) {
  if (!targetKey || !Array.isArray(list)) return false;
  return list.some((entry) => serverRulesEntryKey(entry) === targetKey);
}

async function blockChannelFromImport(channelId, channelTitle) {
  const cid = ruleChannelId(channelId);
  if (!cid) return;

  // Firefox requires host permission requests on the original click stack before any await.
  let permissionPromise = Promise.resolve(true);
  if (typeof grantConfiguredServer === "function") {
    try {
      permissionPromise = grantConfiguredServer();
    } catch (_) {
      permissionPromise = Promise.resolve(false);
    }
  }

  const key = normChannelKey(cid);
  const label = String(channelTitle || "").trim() || cid;
  let restoreTitle = String(channelTitle || "").trim();
  let wasTrusted = trustedChannelIds.has(key);
  let wasAllowlisted = false;
  const removedReady = [];
  const removedUnf = [];
  readyCandidates.forEach((c, index) => {
    if (normChannelKey(c.channelId) === key) removedReady.push({ index, item: c });
  });
  unfinishedCandidates.forEach((c, index) => {
    if (normChannelKey(c.channelId) === key) removedUnf.push({ index, item: c });
  });

  // Local-first immediate UI update: hide all rows from this channel across Ready & Unfinished.
  trustedChannelIds.delete(key);
  readyCandidates = readyCandidates.filter((c) => normChannelKey(c.channelId) !== key);
  unfinishedCandidates = unfinishedCandidates.filter((c) => normChannelKey(c.channelId) !== key);
  renderList();
  syncImportBadgeCount();

  // Persist local channel blocklist immediately (capturing prior local & server rules for Undo).
  let prevStorage = null;
  if (typeof storageGet === "function") {
    try {
      const stored = await storageGet({
        channelBlocklist: "",
        channelAllowlist: "",
        trustedChannels: "",
        serverYoutubeRules: null,
      });
      const rules = stored && stored.serverYoutubeRules;
      const localBlock = Array.isArray(stored.channelBlocklist)
        ? stored.channelBlocklist.join("\n")
        : stored.channelBlocklist || "";
      const localAllow = Array.isArray(stored.channelAllowlist)
        ? stored.channelAllowlist.join("\n")
        : stored.channelAllowlist || "";
      const localTrusted = Array.isArray(stored.trustedChannels)
        ? stored.trustedChannels.join("\n")
        : stored.trustedChannels || "";

      if (
        localListHasChannel(localTrusted, key) ||
        serverRulesListHasChannel(rules && rules.trusted_channels, key)
      ) {
        wasTrusted = true;
      }
      if (
        localListHasChannel(localAllow, key) ||
        serverRulesListHasChannel(rules && rules.channel_allowlist, key)
      ) {
        wasAllowlisted = true;
      }
      if (!restoreTitle && rules && Array.isArray(rules.trusted_channels)) {
        const match = rules.trusted_channels.find((e) => serverRulesEntryKey(e) === key);
        if (match && typeof match === "object" && match.title) {
          restoreTitle = String(match.title).trim();
        }
      }

      prevStorage = {
        channelBlocklist: localBlock,
        channelAllowlist: localAllow,
        trustedChannels: localTrusted,
      };
      if (typeof storageSet === "function") {
        const nextBlock = addLocalToken(prevStorage.channelBlocklist, cid);
        const nextAllow = removeLocalToken(prevStorage.channelAllowlist, cid);
        const nextTrusted = removeLocalToken(prevStorage.trustedChannels, cid);
        await storageSet({
          channelBlocklist: nextBlock,
          channelAllowlist: nextAllow,
          trustedChannels: nextTrusted,
        });
      }
    } catch (_) {}
  }
  if (typeof patchCachedServerYoutubeRules === "function") {
    await patchCachedServerYoutubeRules(cid, restoreTitle, "block");
  }
  await persistScanCache();

  let undone = false;
  const onUndoBlock = () => {
    if (undone) return;
    undone = true;
    // Firefox requires host permission requests synchronously on the Undo click stack BEFORE any await.
    let undoPermPromise = Promise.resolve(true);
    if (typeof grantConfiguredServer === "function") {
      try {
        undoPermPromise = grantConfiguredServer();
      } catch (_) {
        undoPermPromise = Promise.resolve(false);
      }
    }
    return (async () => {
      if (wasTrusted) trustedChannelIds.add(key);
      else trustedChannelIds.delete(key);
      restoreRemovedCandidates(removedReady, removedUnf);
      renderList();
      syncImportBadgeCount();

      if (typeof storageGet === "function" && typeof storageSet === "function") {
        try {
          const cur = await storageGet({
            channelBlocklist: "",
            channelAllowlist: "",
            trustedChannels: "",
          });
          await storageSet({
            channelBlocklist: prevStorage
              ? prevStorage.channelBlocklist
              : removeLocalToken(cur.channelBlocklist || "", cid),
            channelAllowlist: prevStorage
              ? prevStorage.channelAllowlist
              : cur.channelAllowlist || "",
            trustedChannels: prevStorage
              ? prevStorage.trustedChannels
              : Array.isArray(cur.trustedChannels)
                ? cur.trustedChannels.join("\n")
                : cur.trustedChannels || "",
          });
        } catch (_) {}
      }
      if (typeof patchCachedServerYoutubeRules === "function") {
        if (wasTrusted) {
          await patchCachedServerYoutubeRules(cid, restoreTitle, "trust");
          if (wasAllowlisted) {
            await patchCachedServerYoutubeRules(cid, restoreTitle, "allow");
          }
        } else if (wasAllowlisted) {
          await patchCachedServerYoutubeRules(cid, restoreTitle, "allow");
        } else {
          await patchCachedServerYoutubeRules(cid, restoreTitle, "unblock");
        }
      }
      await persistScanCache();

      if (typeof syncChannelRuleToServer === "function") {
        const restoreActions = [];
        if (wasTrusted) {
          restoreActions.push("trust");
          if (wasAllowlisted) restoreActions.push("allow");
        } else if (wasAllowlisted) {
          restoreActions.push("allow");
        } else {
          restoreActions.push("unblock");
        }

        let syncRes = { ok: true };
        for (let i = 0; i < restoreActions.length; i++) {
          const act = restoreActions[i];
          syncRes = await syncChannelRuleToServer({
            channelId: cid,
            channelTitle: restoreTitle,
            action: act,
            skipPending: false,
            permissionPromise: undoPermPromise,
            skipPull: i < restoreActions.length - 1,
          });
          if (act === "unblock" && syncRes && !syncRes.ok && syncRes.status === 422) {
            // Backwards-compatibility fallback for older servers without action="unblock"
            syncRes = await syncChannelRuleToServer({
              channelId: cid,
              channelTitle: restoreTitle,
              action: "clear",
              skipPending: false,
              permissionPromise: undoPermPromise,
              skipPull: false,
            });
          }
          if (!syncRes || !syncRes.ok) break;
        }
        if (syncRes && syncRes.ok) {
          setImportStatus("Undid block for " + label + " (synced to server).", "ok");
        } else {
          const reason = (syncRes && syncRes.shortReason) || "server offline";
          setImportStatus("Undid block for " + label + " locally (" + reason + ").", "");
        }
      } else {
        setImportStatus("Undid block for " + label + ".", "ok");
      }
    })();
  };

  const undoOpts = { label: "Undo", timeoutMs: 9000, onUndo: onUndoBlock };
  setImportStatus("Blocked channel " + label + "…", "", undoOpts);

  if (typeof syncChannelRuleToServer === "function") {
    const syncRes = await syncChannelRuleToServer({
      channelId: cid,
      channelTitle: channelTitle || "",
      action: "block",
      skipPending: true,
      permissionPromise,
    });
    if (undone) return;
    if (syncRes && syncRes.ok) {
      setImportStatus("Blocked channel " + label + " (synced to server).", "ok", undoOpts);
    } else {
      const reason = (syncRes && syncRes.shortReason) || "server offline";
      setImportStatus("Blocked channel " + label + " locally (" + reason + ").", "", undoOpts);
    }
  } else if (!undone) {
    setImportStatus("Blocked channel " + label + " locally.", "ok", undoOpts);
  }
}

async function trustChannelFromImport(channelId, channelTitle) {
  const cid = ruleChannelId(channelId);
  if (!cid) return;

  // Firefox requires host permission requests on the original click stack before any await.
  let permissionPromise = Promise.resolve(true);
  if (typeof grantConfiguredServer === "function") {
    try {
      permissionPromise = grantConfiguredServer();
    } catch (_) {
      permissionPromise = Promise.resolve(false);
    }
  }

  const key = normChannelKey(cid);
  const label = String(channelTitle || "").trim() || cid;
  const wasTrusted = trustedChannelIds.has(key);

  // Local-first immediate UI update: mark all rows from this channel as Trusted.
  trustedChannelIds.add(key);
  updateTrustedButtonsForChannel(cid, true);

  let prevStorage = null;
  if (typeof storageGet === "function" && typeof storageSet === "function") {
    try {
      const stored = await storageGet({
        channelBlocklist: "",
        channelAllowlist: "",
        channelMode: "all",
        trustedChannels: "",
      });
      prevStorage = {
        channelBlocklist: stored.channelBlocklist || "",
        channelAllowlist: stored.channelAllowlist || "",
        trustedChannels: Array.isArray(stored.trustedChannels)
          ? stored.trustedChannels.join("\n")
          : stored.trustedChannels || "",
      };
      const patch = {
        channelBlocklist: removeLocalToken(prevStorage.channelBlocklist, cid),
        trustedChannels: addLocalToken(prevStorage.trustedChannels, cid),
      };
      if (stored.channelMode === "allowlist") {
        patch.channelAllowlist = addLocalToken(prevStorage.channelAllowlist, cid);
      }
      await storageSet(patch);
    } catch (_) {}
  }
  if (typeof patchCachedServerYoutubeRules === "function") {
    await patchCachedServerYoutubeRules(cid, channelTitle || "", "trust");
  }

  let undone = false;
  const onUndoTrust = () => {
    if (undone) return;
    undone = true;
    // Firefox requires host permission requests synchronously on the Undo click stack BEFORE any await.
    let undoPermPromise = Promise.resolve(true);
    if (typeof grantConfiguredServer === "function") {
      try {
        undoPermPromise = grantConfiguredServer();
      } catch (_) {
        undoPermPromise = Promise.resolve(false);
      }
    }
    return (async () => {
      if (!wasTrusted) {
        trustedChannelIds.delete(key);
        updateTrustedButtonsForChannel(cid, false);
      }
      if (typeof storageGet === "function" && typeof storageSet === "function") {
        try {
          const cur = await storageGet({
            channelBlocklist: "",
            channelAllowlist: "",
            trustedChannels: "",
          });
          await storageSet({
            channelBlocklist: prevStorage ? prevStorage.channelBlocklist : cur.channelBlocklist || "",
            channelAllowlist: prevStorage ? prevStorage.channelAllowlist : cur.channelAllowlist || "",
            trustedChannels: prevStorage
              ? prevStorage.trustedChannels
              : removeLocalToken(
                  Array.isArray(cur.trustedChannels)
                    ? cur.trustedChannels.join("\n")
                    : cur.trustedChannels || "",
                  cid
                ),
          });
        } catch (_) {}
      }
      if (typeof patchCachedServerYoutubeRules === "function") {
        await patchCachedServerYoutubeRules(cid, channelTitle || "", "clear");
      }
      if (typeof syncChannelRuleToServer === "function") {
        const syncRes = await syncChannelRuleToServer({
          channelId: cid,
          channelTitle: channelTitle || "",
          action: "clear",
          skipPending: false,
          permissionPromise: undoPermPromise,
        });
        if (syncRes && syncRes.ok) {
          setImportStatus("Undid trust for " + label + " (synced to server).", "ok");
        } else {
          const reason = (syncRes && syncRes.shortReason) || "server offline";
          setImportStatus("Undid trust for " + label + " locally (" + reason + ").", "");
        }
      } else {
        setImportStatus("Undid trust for " + label + ".", "ok");
      }
    })();
  };

  const undoOpts = { label: "Undo", timeoutMs: 9000, onUndo: onUndoTrust };
  setImportStatus("Trusted channel " + label + "…", "", undoOpts);

  if (typeof syncChannelRuleToServer === "function") {
    const syncRes = await syncChannelRuleToServer({
      channelId: cid,
      channelTitle: channelTitle || "",
      action: "trust",
      skipPending: false,
      permissionPromise,
    });
    if (undone) return;
    if (syncRes && syncRes.ok) {
      setImportStatus("Trusted channel " + label + " (synced to server).", "ok", undoOpts);
    } else {
      const reason = (syncRes && syncRes.shortReason) || "server offline";
      setImportStatus("Trusted channel " + label + " locally (" + reason + ").", "", undoOpts);
    }
  } else if (!undone) {
    setImportStatus("Trusted channel " + label + " locally.", "ok", undoOpts);
  }
}

function updateSectionHint() {
  const hint = document.getElementById("importSectionHint");
  if (!hint) return;
  if (isCompactImport()) {
    const n = readyCandidates.length;
    const u = unfinishedCandidates.length;
    if (n || u) {
      hint.textContent =
        n + " ready" + (u ? " · " + u + " unfinished" : "") + (sectionCollapsed ? " · collapsed" : "");
    } else {
      hint.textContent = sectionCollapsed ? "collapsed" : "ready only";
    }
  }
}

function applySectionCollapsed(collapsed) {
  sectionCollapsed = !!collapsed;
  const sec = document.getElementById("secLogHistory");
  const body = document.getElementById("logHistoryBody");
  const btn = document.getElementById("toggleLogHistory");
  if (sec) sec.classList.toggle("is-collapsed", sectionCollapsed);
  if (body) body.hidden = sectionCollapsed;
  if (btn) {
    btn.setAttribute("aria-expanded", sectionCollapsed ? "false" : "true");
    const chev = btn.querySelector(".collapse-chevron");
    if (chev) chev.textContent = sectionCollapsed ? "▸" : "▾";
  }
  updateSectionHint();
}

async function persistSectionCollapsed() {
  try {
    await storageSet({ [COLLAPSED_KEY]: sectionCollapsed });
  } catch (_) {}
}

let _importUndoTimer = null;

function setImportStatus(text, kind, undoOpts) {
  const el =
    document.getElementById("importStatus") || document.getElementById("status");
  if (!el) {
    setStatus(text, kind, undoOpts);
    return;
  }
  if (typeof renderStatusWithUndo === "function") {
    renderStatusWithUndo(el, text, kind, undoOpts);
    return;
  }
  // Standalone pure-DOM fallback when import.js is loaded without shared.js.
  if (_importUndoTimer != null) {
    try {
      clearTimeout(_importUndoTimer);
    } catch (_) {}
    _importUndoTimer = null;
  }
  if (typeof el.replaceChildren === "function") el.replaceChildren();
  el.textContent = text || "";
  if (el.classList) {
    el.classList.remove("ok", "err", "has-undo");
    if (kind === "ok" || kind === "err") el.classList.add(kind);
  }
  if (
    undoOpts &&
    typeof undoOpts.onUndo === "function" &&
    typeof document !== "undefined" &&
    typeof document.createElement === "function" &&
    typeof el.appendChild === "function"
  ) {
    if (el.classList) el.classList.add("has-undo");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "secondary mini undo-btn";
    if (btn.dataset) btn.dataset.action = "undo";
    btn.textContent = undoOpts.label || "Undo";
    let clicked = false;
    btn.addEventListener("click", (ev) => {
      if (clicked) return;
      clicked = true;
      btn.disabled = true;
      if (_importUndoTimer != null) {
        try {
          clearTimeout(_importUndoTimer);
        } catch (_) {}
        _importUndoTimer = null;
      }
      undoOpts.onUndo(ev);
    });
    el.appendChild(btn);
    if (typeof setTimeout === "function") {
      const t = setTimeout(() => {
        _importUndoTimer = null;
        if (typeof el.replaceChildren === "function") el.replaceChildren();
        el.textContent = text || "";
        if (el.classList) el.classList.remove("has-undo");
      }, Number(undoOpts.timeoutMs) > 0 ? Number(undoOpts.timeoutMs) : 9000);
      if (t && typeof t.unref === "function") t.unref();
      _importUndoTimer = t;
    }
  }
}

function fmtDuration(sec) {
  const s = Math.max(0, Math.floor(Number(sec) || 0));
  if (!s) return "?—?";
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  if (h > 0) {
    return h + ":" + String(m).padStart(2, "0") + ":" + String(r).padStart(2, "0");
  }
  return m + ":" + String(r).padStart(2, "0");
}

function fmtWhen(iso, sectionLabel, dateUnknown) {
  if (sectionLabel) {
    if (dateUnknown) return sectionLabel + " (date approx.)";
    return sectionLabel;
  }
  if (!iso) return "recent";
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "recent";
    return d.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
  } catch (_) {
    return "recent";
  }
}

function decisionCounts(list) {
  let approve = 0;
  let reject = 0;
  let pending = 0;
  for (const c of list) {
    if (c.decision === "approve") approve++;
    else if (c.decision === "reject") reject++;
    else pending++;
  }
  return { approve, reject, pending };
}

function updateTabChrome() {
  const readyBtn = document.getElementById("tabReady");
  const unfinishedBtn = document.getElementById("tabUnfinished");
  if (readyBtn) {
    readyBtn.classList.toggle("active", activeTab === "ready");
    readyBtn.setAttribute("aria-selected", activeTab === "ready" ? "true" : "false");
    readyBtn.tabIndex = activeTab === "ready" ? 0 : -1;
  }
  if (unfinishedBtn) {
    unfinishedBtn.classList.toggle("active", activeTab === "unfinished");
    unfinishedBtn.setAttribute(
      "aria-selected",
      activeTab === "unfinished" ? "true" : "false"
    );
    unfinishedBtn.tabIndex = activeTab === "unfinished" ? 0 : -1;
  }
  const importPanel = document.getElementById("importPanel");
  if (importPanel && typeof importPanel.setAttribute === "function") {
    importPanel.setAttribute(
      "aria-labelledby",
      activeTab === "unfinished" ? "tabUnfinished" : "tabReady"
    );
  }
  const rc = document.getElementById("readyCount");
  if (rc) rc.textContent = String(readyCandidates.length);
  const uc = document.getElementById("unfinishedCount");
  if (uc) uc.textContent = String(unfinishedCandidates.length);

  const minW = lastSettings.minWatchedSeconds || 300;
  const thrPct = Math.round((lastSettings.threshold || 0.9) * 100);
  const hint = document.getElementById("tabHint");
  if (hint) {
    if (isCompactImport()) {
      hint.textContent = "";
      hint.hidden = true;
    } else if (activeTab === "ready") {
      hint.hidden = false;
      hint.textContent =
        "Only videos with known progress ≥ " +
        thrPct +
        "% and ≥ " +
        Math.round(minW / 60) +
        " min watched (history bar or live tracking). Edit 'Log min' on any row to import partial minutes.";
    } else {
      hint.hidden = false;
      hint.textContent =
        "Partial progress, no progress data, shorter than " +
        Math.round(minW / 60) +
        " min, or duration unknown. Edit 'Log min' to log partial VODs/livestreams, or leave blank to log full duration.";
    }
  }

  const reviewCount = document.getElementById("reviewCount");
  if (reviewCount) {
    const n = allCandidates().length;
    reviewCount.textContent =
      n +
      " total · " +
      readyCandidates.length +
      " ready · " +
      unfinishedCandidates.length +
      " unfinished";
  }
  updateSectionHint();
}

function updateSummary() {
  updateTabChrome();
  const list = activeList();
  const visible = visibleList();
  const readyCounts = decisionCounts(readyCandidates);
  const unfinishedCounts = decisionCounts(unfinishedCandidates);
  const { approve, reject, pending } = decisionCounts(list);
  const compact = isCompactImport();

  // Compact: only log ready approvals; full page can log both buckets
  const approvePool = compact
    ? readyCounts.approve
    : readyCounts.approve + unfinishedCounts.approve;
  const rejectPool = compact
    ? 0
    : readyCounts.reject + unfinishedCounts.reject;

  const sum = document.getElementById("decisionSummary");
  if (sum) {
    if (compact) {
      sum.textContent =
        readyCandidates.length +
        " ready" +
        (approve ? " · " + approve + "✓" : "") +
        (unfinishedCandidates.length
          ? " · " + unfinishedCandidates.length + " unfinished on full page"
          : "");
    } else {
      const filterNote =
        searchQuery.trim() && visible.length !== list.length
          ? " · showing " + visible.length + " of " + list.length
          : "";
      const otherName = activeTab === "unfinished" ? "Ready" : "Unfinished";
      const otherCounts = activeTab === "unfinished" ? readyCounts : unfinishedCounts;
      const otherBits = [];
      if (otherCounts.approve > 0) otherBits.push(otherCounts.approve + " approve");
      if (otherCounts.reject > 0) otherBits.push(otherCounts.reject + " reject");
      const otherNote = otherBits.length
        ? " · +" + otherBits.join(", ") + " in " + otherName + " (included in batch)"
        : "";
      sum.textContent =
        approve +
        " approve · " +
        reject +
        " reject · " +
        pending +
        " undecided (this tab)" +
        filterNote +
        otherNote;
    }
  }
  const batch = document.getElementById("batchLog");
  if (batch) {
    batch.disabled = logging || approvePool === 0;
    if (compact) {
      batch.textContent = approvePool > 0 ? "Log (" + approvePool + ")" : "Log";
    } else {
      batch.textContent =
        approvePool > 0 ? "Log approved (" + approvePool + ")" : "Log approved";
    }
  }
  const rej = document.getElementById("saveRejects");
  if (rej) {
    rej.disabled = logging || rejectPool === 0;
    rej.textContent =
      rejectPool > 0 ? "Save rejects (" + rejectPool + ")" : "Save rejects";
  }
}

function findCandidate(videoId) {
  return (
    readyCandidates.find((x) => x.videoId === videoId) ||
    unfinishedCandidates.find((x) => x.videoId === videoId)
  );
}

function schedulePersistScan() {
  if (persistTimer) clearTimeout(persistTimer);
  persistTimer = setTimeout(() => {
    persistTimer = null;
    persistScanCache().catch(() => {});
  }, 400);
}

function setDecision(videoId, decision) {
  const c = findCandidate(videoId);
  if (!c) return;
  c.decision = decision;
  const items = document.querySelectorAll("li.import-item");
  let li = null;
  for (const el of items) {
    if (el.getAttribute("data-vid") === videoId) {
      li = el;
      break;
    }
  }
  if (li) {
    li.dataset.decision = decision;
    li.classList.remove("dec-approve", "dec-reject", "dec-pending");
    li.classList.add(
      decision === "approve"
        ? "dec-approve"
        : decision === "reject"
          ? "dec-reject"
          : "dec-pending"
    );
    const group = li.querySelector(".import-decision");
    if (group) {
      group.querySelectorAll("button").forEach((btn) => {
        const isActive = btn.dataset.decision === decision;
        btn.classList.toggle("active", isActive);
        btn.setAttribute("aria-pressed", isActive ? "true" : "false");
      });
    }
  }
  updateSummary();
  schedulePersistScan();
}

function setActiveTab(tab) {
  activeTab = tab === "unfinished" ? "unfinished" : "ready";
  renderList();
  schedulePersistScan();
}

function renderList() {
  const ul = document.getElementById("importList");
  const card = document.getElementById("reviewCard");
  if (!ul) return;
  const compact = isCompactImport();
  // Compact: show card whenever we have a scan (even 0 ready) so empty state is clear
  const total = compact ? readyCandidates.length : allCandidates().length;
  const hasScan =
    readyCandidates.length > 0 ||
    unfinishedCandidates.length > 0 ||
    !!lastScanMetaText;
  if (card) {
    if (compact) card.hidden = !hasScan && !scanning && total === 0;
    else card.hidden = total === 0 && !scanning && !hasScan;
  }

  updateTabChrome();
  const list = activeList();
  const visible = visibleList();

  if (!list.length) {
    if (compact) {
      const empty = document.createElement("li");
      empty.className = "empty";
      empty.textContent = unfinishedCandidates.length > 0
        ? "No ready videos. " + unfinishedCandidates.length + " unfinished — use Full page."
        : "No ready videos. Scan history or open Full page.";
      ul.replaceChildren(empty);
    } else {
      const empty = document.createElement("li");
      empty.className = "empty";
      empty.textContent = activeTab === "unfinished"
        ? "No unfinished / short videos in this window."
        : "No ready videos. Check the Unfinished tab, lengthen lookback, or relax filters.";
      ul.replaceChildren(empty);
    }
    updateSummary();
    return;
  }

  if (!visible.length) {
    const empty = document.createElement("li");
    empty.className = "empty";
    empty.textContent = 'No videos match "' + searchQuery.trim() + '".';
    ul.replaceChildren(empty);
    updateSummary();
    return;
  }

  if (card) card.hidden = false;
  if (typeof ul.replaceChildren === "function") {
    ul.replaceChildren();
  } else {
    while (ul.firstChild) ul.removeChild(ul.firstChild);
  }
  for (const c of visible) {
    const li = document.createElement("li");
    li.className = "import-item dec-" + (c.decision || "pending");
    li.dataset.vid = c.videoId;
    li.dataset.decision = c.decision || "pending";

    const thumbWrap = document.createElement("a");
    thumbWrap.className = "import-thumb-link";
    thumbWrap.href = c.url || "https://www.youtube.com/watch?v=" + c.videoId;
    thumbWrap.target = "_blank";
    thumbWrap.rel = "noopener";
    thumbWrap.title = "Open on YouTube";
    thumbWrap.tabIndex = -1;
    thumbWrap.setAttribute("tabindex", "-1");
    thumbWrap.setAttribute("aria-hidden", "true");
    const img = document.createElement("img");
    img.className = "import-thumb";
    img.alt = "";
    img.loading = "lazy";
    img.src =
      c.thumbnail ||
      "https://i.ytimg.com/vi/" + c.videoId + "/hqdefault.jpg";
    img.addEventListener("error", () => {
      if (img.dataset.fallback) return;
      img.dataset.fallback = "1";
      img.src = "https://i.ytimg.com/vi/" + c.videoId + "/mqdefault.jpg";
    });
    thumbWrap.appendChild(img);

    const main = document.createElement("div");
    main.className = "import-main";

    const title = document.createElement("a");
    title.className = "import-title";
    title.href = c.url || "https://www.youtube.com/watch?v=" + c.videoId;
    title.target = "_blank";
    title.rel = "noopener";
    title.textContent = c.title || c.videoId;

    const meta = document.createElement("div");
    meta.className = "import-meta-line";
    const bits = [];
    if (c.channelTitle) bits.push(c.channelTitle);
    bits.push(c.durationSeconds ? fmtDuration(c.durationSeconds) : "duration unknown");
    const pct =
      c.percentWatched != null && Number.isFinite(Number(c.percentWatched))
        ? Math.round(Number(c.percentWatched))
        : null;
    if (pct != null && Number.isFinite(pct)) {
      bits.push(pct + "% watched");
    }
    bits.push(fmtWhen(c.watchedAt, c.sectionLabel, c.dateUnknown));
    if (c.language) bits.push(c.language);
    if (c.alreadyLogged) bits.push("logged before · rewatch");
    if (c.unfinishedReason === "below_min_watched") {
      bits.push("< " + Math.round((lastSettings.minWatchedSeconds || 300) / 60) + " min");
    } else if (c.unfinishedReason === "duration_unknown") {
      bits.push("needs duration lookup");
    } else if (c.unfinishedReason === "partial_progress") {
      bits.push("under threshold");
    } else if (c.unfinishedReason === "progress_unknown") {
      bits.push("progress unknown");
    }
    meta.textContent = bits.join(" · ");

    main.appendChild(title);
    main.appendChild(meta);

    if (pct != null && Number.isFinite(pct)) {
      const bar = document.createElement("div");
      bar.className = "import-progress";
      bar.title = pct + "% watched";
      const fill = document.createElement("div");
      fill.className = "import-progress-fill";
      fill.style.width = Math.min(100, Math.max(0, pct)) + "%";
      if (pct >= Math.round((lastSettings.threshold || 0.9) * 100)) {
        fill.classList.add("met");
      }
      bar.appendChild(fill);
      main.appendChild(bar);
    }

    const videoLabel = String(c.title || c.videoId || "video").trim();

    // Inline partial-minutes override on full history.html page (kept off compact popup so more rows fit in 400px)
    if (!compact) {
      const fullMin =
        c.durationSeconds > 0
          ? Math.round((Number(c.durationSeconds) / 60) * 10) / 10
          : 0;
      const minRow = document.createElement("div");
      minRow.className = "import-partial-row";

      const partialInputId =
        "partialMin-" + String(c.videoId || "").replace(/[^A-Za-z0-9_-]/g, "");
      const minLabel = document.createElement("label");
      minLabel.className = "import-partial-label";
      minLabel.textContent = "Log min:";
      minLabel.htmlFor = partialInputId;
      minLabel.setAttribute("for", partialInputId);

      const minInput = document.createElement("input");
      minInput.id = partialInputId;
      minInput.type = "number";
      minInput.className = "import-partial-input";
      minInput.min = "0.5";
      minInput.step = "0.5";
      if (fullMin > 0) minInput.max = String(fullMin);
      minInput.placeholder = fullMin > 0 ? String(fullMin) : "min";
      minInput.title =
        fullMin > 0
          ? "Leave blank for full duration (" + fullMin + " min), or enter partial minutes"
          : "Enter watched minutes to log a partial VOD / livestream";
      if (c.partialMinutes != null && Number(c.partialMinutes) > 0) {
        minInput.value = String(c.partialMinutes);
      }

      const minUnit = document.createElement("span");
      minUnit.className = "import-partial-unit";
      const updateMinNote = () => {
        if (c.partialMinutes != null && Number(c.partialMinutes) > 0) {
          minUnit.textContent =
            fullMin > 0
              ? "/ " + fullMin + " min (partial)"
              : "min (partial)";
        } else {
          minUnit.textContent = fullMin > 0 ? "min (full)" : "min";
        }
      };
      updateMinNote();

      minInput.addEventListener("input", () => {
        const raw = minInput.value.trim();
        if (!raw) {
          c.partialMinutes = null;
        } else {
          const parsed = parseFloat(raw);
          if (Number.isFinite(parsed) && parsed > 0) {
            if (fullMin > 0 && parsed >= fullMin - 0.05) {
              c.partialMinutes = null;
            } else {
              c.partialMinutes = Math.round(parsed * 100) / 100;
            }
          } else {
            c.partialMinutes = null;
          }
        }
        updateMinNote();
        schedulePersistScan();
      });

      minRow.appendChild(minLabel);
      minRow.appendChild(minInput);
      minRow.appendChild(minUnit);

      const estMin =
        c.watchedSeconds >= 60 && c.durationSeconds > 0
          ? Math.round((Number(c.watchedSeconds) / 60) * 10) / 10
          : 0;
      if (estMin > 0 && fullMin > 0 && estMin < fullMin - 0.5) {
        const useEstBtn = document.createElement("button");
        useEstBtn.type = "button";
        useEstBtn.className = "mini secondary";
        useEstBtn.textContent = "Use ~" + estMin + "m";
        useEstBtn.title = "Fill estimated watched minutes from history bar";
        useEstBtn.setAttribute(
          "aria-label",
          "Use estimated " + estMin + " minutes for " + videoLabel
        );
        useEstBtn.addEventListener("click", () => {
          c.partialMinutes = estMin;
          minInput.value = String(estMin);
          updateMinNote();
          schedulePersistScan();
        });
        minRow.appendChild(useEstBtn);
      }
      main.appendChild(minRow);
    }

    const rowChannelId = ruleChannelId(c.channelId);
    if (rowChannelId) {
      const chRow = document.createElement("div");
      chRow.className = "import-channel-actions";

      const chLabel = String(c.channelTitle || rowChannelId).trim();

      const blockBtn = document.createElement("button");
      blockBtn.type = "button";
      blockBtn.className = "mini secondary import-ch-block";
      blockBtn.dataset.channelAction = "block";
      blockBtn.dataset.channelId = rowChannelId;
      blockBtn.dataset.channelLabel = chLabel;
      blockBtn.textContent = "Block ch";
      blockBtn.setAttribute("aria-label", "Block channel " + chLabel);
      blockBtn.title =
        "Block channel " + chLabel + " (hides all videos from this channel and syncs to server)";
      blockBtn.addEventListener("click", () =>
        blockChannelFromImport(rowChannelId, c.channelTitle || "")
      );

      const trustBtn = document.createElement("button");
      trustBtn.type = "button";
      trustBtn.dataset.channelAction = "trust";
      trustBtn.dataset.channelId = rowChannelId;
      trustBtn.dataset.channelLabel = chLabel;
      if (isChannelTrusted(rowChannelId)) {
        trustBtn.className = "mini secondary active import-ch-trust is-trusted";
        trustBtn.textContent = "Trusted";
        trustBtn.disabled = true;
        trustBtn.setAttribute("aria-pressed", "true");
        trustBtn.setAttribute("aria-label", "Trusted channel " + chLabel);
        trustBtn.title = "Trusted Japanese channel: " + chLabel;
      } else {
        trustBtn.className = "mini secondary import-ch-trust";
        trustBtn.textContent = "Trust ch";
        trustBtn.setAttribute("aria-pressed", "false");
        trustBtn.setAttribute("aria-label", "Trust channel " + chLabel);
        trustBtn.title = "Trust channel " + chLabel + " as Japanese (syncs to server)";
      }
      trustBtn.addEventListener("click", () =>
        trustChannelFromImport(rowChannelId, c.channelTitle || "")
      );

      chRow.appendChild(blockBtn);
      chRow.appendChild(trustBtn);
      main.appendChild(chRow);
    }

    const actions = document.createElement("div");
    actions.className = "import-decision";
    const decisions = compact
      ? [
          ["approve", "✓"],
          ["pending", "·"],
          ["reject", "✕"],
        ]
      : [
          ["approve", "Approve"],
          ["reject", "Reject"],
          ["pending", "Skip"],
        ];
    for (const [dec, label] of decisions) {
      const btn = document.createElement("button");
      btn.type = "button";
      const isSelected = c.decision === dec;
      btn.className =
        "mini secondary" + (isSelected ? " active" : "");
      btn.dataset.decision = dec;
      const ariaName =
        dec === "approve"
          ? "Approve " + videoLabel
          : dec === "reject"
            ? compact
              ? "Reject and hide permanently " + videoLabel
              : "Reject " + videoLabel
            : "Skip " + videoLabel;
      btn.title = ariaName;
      btn.setAttribute("aria-label", ariaName);
      btn.setAttribute("aria-pressed", isSelected ? "true" : "false");
      btn.textContent = label;
      btn.addEventListener("click", () => {
        if (compact && dec === "reject") {
          rejectCandidateImmediately(c.videoId);
        } else {
          setDecision(c.videoId, dec);
        }
      });
      actions.appendChild(btn);
    }

    li.appendChild(thumbWrap);
    li.appendChild(main);
    li.appendChild(actions);
    ul.appendChild(li);
  }
  updateSummary();
}

async function refreshServerChip() {
  const base = (cachedSettings.serverUrl || "http://127.0.0.1:8000").replace(/\/$/, "");
  if (typeof checkServerHealth === "function") {
    await checkServerHealth(base);
    return;
  }
  try {
    const r = await trackerFetch(base + "/api/health");
    if (r.ok) setServerChip("ok", "Online");
    else setServerChip("err", "HTTP " + r.status);
  } catch (_) {
    setServerChip("err", "Offline");
  }
}

function readLookbackDays() {
  return parseInt(
    (document.getElementById("lookbackDays") || {}).value || "7",
    10
  );
}

function readApplyFilters() {
  return !!(document.getElementById("applyFilters") || {}).checked;
}

function readIncludeLogged() {
  return !!(document.getElementById("includeLoggedRewatch") || {}).checked;
}

function ensureRewatchScanToggle() {
  if (isCompactImport()) return;
  if (document.getElementById("includeLoggedRewatch")) return;
  const applyEl = document.getElementById("applyFilters");
  if (!applyEl || !applyEl.parentElement || !applyEl.parentElement.parentElement) return;
  const label = document.createElement("label");
  label.className = "row-check import-filters";
  label.title = "Include already-logged videos so you can explicitly log a rewatch on a new day";
  const cb = document.createElement("input");
  cb.type = "checkbox";
  cb.id = "includeLoggedRewatch";
  cb.addEventListener("change", () => {
    persistImportSettings();
  });
  label.appendChild(cb);
  label.appendChild(document.createTextNode(" Include already-logged (rewatch)"));
  applyEl.parentElement.parentElement.appendChild(label);
}

function syncImportBadgeCount() {
  if (typeof runtimeSend !== "function") return;
  runtimeSend({
    type: "HISTORY_BADGE_UPDATE",
    count: readyCandidates.length,
  }).catch(() => {});
}

async function persistImportSettings() {
  try {
    await storageSet({
      historyLookbackDays: readLookbackDays(),
      historyApplyFilters: readApplyFilters(),
      historyIncludeLoggedRewatch: readIncludeLogged(),
    });
  } catch (_) {}
}

async function persistScanCache() {
  const payload = {
    at: Date.now(),
    revision: SCAN_CACHE_REVISION,
    lookbackDays: readLookbackDays(),
    applyFilters: readApplyFilters(),
    activeTab,
    viewer: lastViewer,
    settings: lastSettings,
    metaText: lastScanMetaText,
    candidates: readyCandidates,
    unfinished: unfinishedCandidates,
  };
  try {
    await storageSet({ [SCAN_CACHE_KEY]: payload });
  } catch (_) {}
}

function applyScanResult(res, opts) {
  const fromCache = !!(opts && opts.fromCache);
  lastViewer = res.viewer || lastViewer;
  if (res.settings) {
    lastSettings = Object.assign({}, lastSettings, res.settings);
  }

  readyCandidates = (res.candidates || []).map((c) =>
    Object.assign({}, c, {
      decision: c.decision || "pending",
      bucket: "ready",
    })
  );
  unfinishedCandidates = (res.unfinished || []).map((c) =>
    Object.assign({}, c, {
      decision: c.decision || "pending",
      bucket: "unfinished",
    })
  );

  if (opts && opts.activeTab) {
    activeTab = opts.activeTab === "unfinished" ? "unfinished" : "ready";
  } else {
    activeTab = readyCandidates.length
      ? "ready"
      : unfinishedCandidates.length
        ? "unfinished"
        : "ready";
  }

  const sk = res.skipped || {};
  const viewerLabel =
    (res.viewer && (res.viewer.viewerHandle || res.viewer.viewerChannelId)) ||
    "signed-in account";
  const minW = (res.settings && res.settings.minWatchedSeconds) || 300;
  const meta = document.getElementById("scanMeta");
  if (meta) {
    meta.hidden = false;
    if (fromCache && res.metaText) {
      meta.textContent = res.metaText;
      lastScanMetaText = res.metaText;
    } else {
      const sessionNote =
        res.authUser != null && res.authUser !== ""
          ? " · session " + String(res.authUser)
          : "";
      lastScanMetaText =
        "Account: " +
        viewerLabel +
        sessionNote +
        " · lookback " +
        (res.lookbackDays != null ? res.lookbackDays : readLookbackDays()) +
        "d · scanned " +
        (res.scanned != null ? res.scanned : "?") +
        " (" +
        (res.rawFound != null ? res.rawFound : "?") +
        " raw / " +
        (res.pages != null ? res.pages : "?") +
        " page" +
        (res.pages === 1 ? "" : "s") +
        ") · ready " +
        readyCandidates.length +
        " · unfinished " +
        unfinishedCandidates.length +
        " · min-watch " +
        Math.round(minW / 60) +
        "m · skipped logged " +
        (sk.alreadyLogged || 0) +
        ", rejected " +
        (sk.rejected || 0) +
        ", filtered " +
        (sk.filters || 0) +
        (sk.language ? " (lang " + sk.language + ")" : "") +
        (res.enrich
          ? " · durations filled " +
            (res.enrich.filled != null ? res.enrich.filled : res.enrich.fetched || 0) +
            (res.enrich.cacheHits ? ", cache " + res.enrich.cacheHits : "") +
            (res.enrich.languages ? ", lang " + res.enrich.languages : "") +
            (res.enrich.watchPages ? ", pages " + res.enrich.watchPages : "") +
            (res.enrich.remaining
              ? " (" + res.enrich.remaining + " still unknown)"
              : "")
          : "") +
        (fromCache ? " · restored from last scan" : "");
      meta.textContent = lastScanMetaText;
    }
  }

  const total = readyCandidates.length + unfinishedCandidates.length;
  if (isCompactImport()) {
    setImportStatus(
      fromCache
        ? readyCandidates.length
          ? readyCandidates.length +
            " ready restored" +
            (unfinishedCandidates.length
              ? " · " + unfinishedCandidates.length + " unfinished on Full page"
              : "")
          : unfinishedCandidates.length
            ? "0 ready · " + unfinishedCandidates.length + " unfinished on Full page"
            : "Last scan empty — re-scan if needed"
        : readyCandidates.length
          ? readyCandidates.length +
            " ready to log" +
            (unfinishedCandidates.length
              ? " · " + unfinishedCandidates.length + " unfinished on Full page"
              : "")
          : unfinishedCandidates.length
            ? "0 ready · open Full page for " + unfinishedCandidates.length + " unfinished"
            : "No new videos in this window",
      readyCandidates.length && !fromCache ? "ok" : ""
    );
  } else {
    setImportStatus(
      fromCache
        ? total
          ? "Restored last scan (" +
            readyCandidates.length +
            " ready · " +
            unfinishedCandidates.length +
            " unfinished). Re-scan to refresh."
          : "Restored last scan — no candidates. Re-scan if needed."
        : total
          ? "Found " +
            readyCandidates.length +
            " ready · " +
            unfinishedCandidates.length +
            " unfinished. Review and log."
          : "No new videos to log in this window.",
      total && !fromCache ? "ok" : ""
    );
  }
  renderList();
  if (!fromCache && isCompactImport() && readyCandidates.length > 0) {
    applySectionCollapsed(false);
  }
}

async function scan() {
  if (scanning) return;
  scanning = true;
  const btn = document.getElementById("scanHistory");
  if (btn) btn.disabled = true;
  setImportStatus("Scanning YouTube history…", "");
  const meta = document.getElementById("scanMeta");
  if (meta) {
    meta.hidden = false;
    meta.textContent = "Fetching history for the viewer-list account…";
  }

  const lookbackDays = readLookbackDays();
  const applyFilters = readApplyFilters();
  const includeLogged = readIncludeLogged();
  if (typeof grantConfiguredServer === "function") {
    const granted = await grantConfiguredServer();
    if (!granted) {
      setImportStatus("Allow the tracker server when Firefox asks, then scan again.", "err");
      scanning = false;
      if (btn) btn.disabled = false;
      return;
    }
  }

  try {
    await persistImportSettings();
    const res = await runtimeSend({
      type: "HISTORY_SCAN",
      opts: { lookbackDays, applyFilters, includeLogged },
    });

    if (!res || !res.ok) {
      const err = (res && res.error) || "scan_failed";
      const hint = (res && res.hint) || "";
      setImportStatus((hint || err) + (hint ? " (" + err + ")" : ""), "err");
      if (meta) {
        meta.textContent = hint || String(err);
      }
      readyCandidates = [];
      unfinishedCandidates = [];
      renderList();
      return;
    }

    applyScanResult(res, { fromCache: false });
    await persistScanCache();
    syncImportBadgeCount();
  } catch (e) {
    setImportStatus(String(e), "err");
  } finally {
    scanning = false;
    if (btn) btn.disabled = false;
  }
}

async function batchLog() {
  if (logging) return;
  // Compact popup only logs from the ready list
  const pool = isCompactImport() ? readyCandidates : allCandidates();
  const approved = pool.filter((c) => c.decision === "approve");
  if (!approved.length) {
    setImportStatus("Approve at least one video first.", "err");
    return;
  }

  logging = true;
  updateSummary();
  setImportStatus("Logging " + approved.length + " video(s)…", "");
  if (typeof grantConfiguredServer === "function") {
    const granted = await grantConfiguredServer();
    if (!granted) {
      setImportStatus("Allow the tracker server when Firefox asks, then log again.", "err");
      logging = false;
      updateSummary();
      return;
    }
  }

  const rejected = isCompactImport()
    ? readyCandidates.filter((c) => c.decision === "reject")
    : allCandidates().filter((c) => c.decision === "reject");
  if (rejected.length) {
    await runtimeSend({
      type: "HISTORY_REJECT",
      videoIds: rejected.map((c) => c.videoId),
    });
  }

  try {
    const res = await runtimeSend({
      type: "HISTORY_BATCH_LOG",
      items: approved,
      opts: {
        viewerChannelId: lastViewer.viewerChannelId || "",
        viewerHandle: lastViewer.viewerHandle || "",
        userReviewed: true,
      },
    });

    if (!res) {
      setImportStatus("No response from extension background.", "err");
      return;
    }

    const logged = res.logged || 0;
    const dupes = res.duplicates || 0;
    const queued =
      res.queued ||
      (res.results || []).filter((r) => r.queued || r.reason === "queued_offline").length;
    const failed = res.failed || 0;
    const parts = [];
    if (logged) parts.push(logged + " logged");
    if (queued) parts.push(queued + " queued offline for auto-retry");
    if (dupes) parts.push(dupes + " already known");
    if (failed) parts.push(failed + " failed");
    if (rejected.length) parts.push(rejected.length + " rejected saved");

    setImportStatus(parts.join(" · ") || "Done", failed ? "err" : "ok");

    const doneIds = new Set(
      (res.results || [])
        .filter((r) => r.ok || r.queued || r.reason === "duplicate" || r.reason === "queued_offline")
        .map((r) => r.videoId)
    );
    for (const r of rejected) doneIds.add(r.videoId);
    readyCandidates = readyCandidates.filter((c) => !doneIds.has(c.videoId));
    unfinishedCandidates = unfinishedCandidates.filter((c) => !doneIds.has(c.videoId));
    renderList();
    await persistScanCache();
    syncImportBadgeCount();

    if (failed && res.results) {
      const firstFail = res.results.find((r) => !r.ok);
      if (firstFail) {
        console.warn("[immersion-tracker] import failures", res.results);
        setImportStatus(
          (parts.join(" · ") || "Partial") +
            " — e.g. " +
            (firstFail.videoId || "") +
            ": " +
            (firstFail.reason || firstFail.error || "error"),
          "err"
        );
      }
    }
  } catch (e) {
    setImportStatus(String(e), "err");
  } finally {
    logging = false;
    updateSummary();
  }
}

async function saveRejectsOnly() {
  const rejected = allCandidates().filter((c) => c.decision === "reject");
  if (!rejected.length) return;
  const videoIds = rejected.map((c) => c.videoId);
  const removedReady = [];
  const removedUnf = [];
  readyCandidates.forEach((c, index) => {
    if (c.decision === "reject") removedReady.push({ index, item: Object.assign({}, c, { decision: "pending" }) });
  });
  unfinishedCandidates.forEach((c, index) => {
    if (c.decision === "reject") removedUnf.push({ index, item: Object.assign({}, c, { decision: "pending" }) });
  });
  await persistRejectedVideoIds(videoIds);
  const ids = new Set(videoIds);
  readyCandidates = readyCandidates.filter((c) => !ids.has(c.videoId));
  unfinishedCandidates = unfinishedCandidates.filter((c) => !ids.has(c.videoId));
  renderList();
  await persistScanCache();
  syncImportBadgeCount();
  setImportStatus("Saved " + rejected.length + " reject(s). Hidden on future scans.", "ok", {
    label: "Undo",
    timeoutMs: 9000,
    onUndo: async () => {
      await unpersistRejectedVideoIds(videoIds);
      restoreRemovedCandidates(removedReady, removedUnf);
      renderList();
      await persistScanCache();
      syncImportBadgeCount();
      setImportStatus("Restored " + rejected.length + " rejected video(s).", "ok");
    },
  });
}

async function restoreScanCache() {
  try {
    const stored = await storageGet({ [SCAN_CACHE_KEY]: null });
    const cache = stored[SCAN_CACHE_KEY];
    if (!cache || typeof cache !== "object") return false;
    if (cache.revision !== SCAN_CACHE_REVISION) return false;
    if (cache.at && Date.now() - Number(cache.at) > SCAN_CACHE_TTL_MS) return false;
    const hasRows =
      (Array.isArray(cache.candidates) && cache.candidates.length) ||
      (Array.isArray(cache.unfinished) && cache.unfinished.length) ||
      cache.metaText;
    if (!hasRows) return false;
    applyScanResult(
      {
        ok: true,
        viewer: cache.viewer,
        settings: cache.settings,
        candidates: cache.candidates || [],
        unfinished: cache.unfinished || [],
        skipped: {},
        lookbackDays: cache.lookbackDays,
        metaText: cache.metaText,
      },
      { fromCache: true, activeTab: cache.activeTab }
    );
    return true;
  } catch (_) {
    return false;
  }
}

async function loadImportUi() {
  if (!importUiPresent()) return;

  const merged = await loadSettingsIntoCache();
  // Don't wipe activity status when both panels share the page
  if (document.getElementById("importStatus")) {
    /* settings already in cache */
  } else {
    applyConfigToForm(merged);
    updateDashboardLinks();
  }
  lastSettings.minWatchedSeconds = Number(merged.minWatchedSeconds) || 300;
  lastSettings.threshold = Number(merged.threshold) || 0.9;
  lastSettings.preferJapanese = merged.preferJapanese !== false;
  await refreshServerChip();

  let savedCollapsed = true;
  try {
    const stored = await storageGet({
      historyLookbackDays: 7,
      historyApplyFilters: true,
      historyIncludeLoggedRewatch: false,
      [COLLAPSED_KEY]: true,
    });
    const days = Number(stored.historyLookbackDays) || 7;
    const sel = document.getElementById("lookbackDays");
    if (sel) {
      const opt = Array.from(sel.options).find((o) => Number(o.value) === days);
      if (opt) sel.value = String(days);
    }
    const af = document.getElementById("applyFilters");
    if (af) {
      af.checked = stored.historyApplyFilters !== false;
    }
    const il = document.getElementById("includeLoggedRewatch");
    if (il) {
      il.checked = stored.historyIncludeLoggedRewatch === true;
    }
    savedCollapsed = stored[COLLAPSED_KEY] === true;
  } catch (_) {}

  await loadTrustedChannelsFromStorage();
  await restoreScanCache();
  if (isCompactImport()) {
    if (readyCandidates.length > 0) {
      applySectionCollapsed(false);
    } else {
      applySectionCollapsed(savedCollapsed);
    }
  }
  updateSectionHint();
}

function wireImportUi() {
  if (!importUiPresent()) return;

  ensureRewatchScanToggle();

  const scanBtn = document.getElementById("scanHistory");
  if (scanBtn) scanBtn.addEventListener("click", () => scan());
  const batchBtn = document.getElementById("batchLog");
  if (batchBtn) batchBtn.addEventListener("click", () => batchLog());
  const saveRej = document.getElementById("saveRejects");
  if (saveRej) saveRej.addEventListener("click", () => saveRejectsOnly());
  const approveAll = document.getElementById("approveAll");
  if (approveAll) {
    approveAll.addEventListener("click", () => {
      for (const c of visibleList()) c.decision = "approve";
      renderList();
      schedulePersistScan();
    });
  }
  const rejectAll = document.getElementById("rejectAll");
  if (rejectAll) {
    rejectAll.addEventListener("click", () => {
      for (const c of visibleList()) c.decision = "reject";
      renderList();
      schedulePersistScan();
    });
  }
  const reset = document.getElementById("resetDecisions");
  if (reset) {
    reset.addEventListener("click", () => {
      for (const c of visibleList()) c.decision = "pending";
      renderList();
      schedulePersistScan();
    });
  }
  const searchInput = document.getElementById("importSearch");
  const searchClear = document.getElementById("importSearchClear");
  if (searchInput) {
    searchInput.addEventListener("input", () => {
      searchQuery = searchInput.value || "";
      if (searchClear) searchClear.hidden = !searchQuery.trim();
      renderList();
    });
    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && (searchInput.value || searchQuery)) {
        e.preventDefault();
        searchQuery = "";
        searchInput.value = "";
        if (searchClear) searchClear.hidden = true;
        renderList();
      }
    });
  }
  if (searchClear) {
    searchClear.addEventListener("click", () => {
      searchQuery = "";
      if (searchInput) searchInput.value = "";
      searchClear.hidden = true;
      renderList();
    });
  }
  const tabReady = document.getElementById("tabReady");
  if (tabReady) tabReady.addEventListener("click", () => setActiveTab("ready"));
  const tabUnf = document.getElementById("tabUnfinished");
  if (tabUnf) tabUnf.addEventListener("click", () => setActiveTab("unfinished"));
  const importTabs = [tabReady, tabUnf].filter(Boolean);
  for (const tabBtn of importTabs) {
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
      let idx = importTabs.indexOf(tabBtn);
      if (e.key === "ArrowRight") idx = (idx + 1) % importTabs.length;
      else if (e.key === "ArrowLeft") idx = (idx - 1 + importTabs.length) % importTabs.length;
      else if (e.key === "Home") idx = 0;
      else if (e.key === "End") idx = importTabs.length - 1;
      const nextBtn = importTabs[idx];
      const nextTab = nextBtn === tabUnf ? "unfinished" : "ready";
      setActiveTab(nextTab);
      if (nextBtn && typeof nextBtn.focus === "function") nextBtn.focus();
    });
  }
  const openYt = document.getElementById("openYtHistory");
  if (openYt) {
    openYt.addEventListener("click", () => {
      const url = "https://www.youtube.com/feed/history";
      if (typeof browser !== "undefined" && browser.tabs && browser.tabs.create) {
        browser.tabs.create({ url });
      } else if (typeof chrome !== "undefined" && chrome.tabs && chrome.tabs.create) {
        chrome.tabs.create({ url });
      } else {
        window.open(url, "_blank");
      }
    });
  }

  const lookback = document.getElementById("lookbackDays");
  if (lookback) {
    lookback.addEventListener("change", () => {
      persistImportSettings();
    });
  }
  const applyFilters = document.getElementById("applyFilters");
  if (applyFilters) {
    applyFilters.addEventListener("change", () => {
      persistImportSettings();
    });
  }

  const toggle = document.getElementById("toggleLogHistory");
  if (toggle) {
    toggle.addEventListener("click", (e) => {
      e.preventDefault();
      applySectionCollapsed(!sectionCollapsed);
      persistSectionCollapsed();
    });
  }
  const openFull = document.getElementById("openImportFull");
  if (openFull) {
    openFull.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (typeof openImportPage === "function") openImportPage();
      else if (typeof openHistoryPage === "function") openHistoryPage();
    });
  }
}

// Wire controls when present. Host pages (popup.js / history.js) call load().
wireImportUi();
window.__immersionImport = {
  load: loadImportUi,
  isPresent: importUiPresent,
};
