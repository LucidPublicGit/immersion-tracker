/**
 * Background: local durable watch log + queue to Immersion Tracker server.
 * Survives extension reload; retries pending/error deliveries.
 *
 * Works as Chromium service worker or Firefox background script.
 */
/* global browser, chrome, pickHistoryAccount, authUserIndex, parseAccountSwitcherPayload, accountMatchesAllow, matchedAllowHandle, parseHistoryAccountName, ImmersionLangFilter */

try {
  if (typeof pickHistoryAccount !== "function" && typeof importScripts === "function") {
    importScripts("account-select.js");
  }
  if (typeof ensureDeployedServer !== "function" && typeof importScripts === "function") {
    importScripts("shared.js");
  }
  if (typeof ImmersionLangFilter === "undefined" && typeof importScripts === "function") {
    importScripts("lang-filter.js");
  }
} catch (e) {
  console.error("[immersion-tracker] background helpers load failed", e);
}

(function initBackground() {
  const api =
    typeof browser !== "undefined"
      ? browser
      : typeof chrome !== "undefined"
        ? chrome
        : null;

  if (!api || !api.runtime) {
    console.error("[immersion-tracker] background: no extension runtime");
    return;
  }

  const STORAGE_KEY = "ytLocalLog";
  /** Compact set of videoIds ever accepted/duplicated — survives log trimming. */
  const LOGGED_IDS_KEY = "ytLoggedVideoIds";
  /** videoId -> ISO when user rejected during log-from-history (don't re-offer). */
  const HISTORY_REJECTED_KEY = "ytHistoryRejectedIds";
  const MAX_ENTRIES = 100;
  const MAX_LOGGED_IDS = 5000;
  const MAX_HISTORY_REJECTED = 8000;
  const MAX_ATTEMPTS = 25;
  const RETRY_MS = 45_000;
  const RETRY_ALARM = "it-retry-queue";
  const HISTORY_AUTOSCAN_ALARM = "it-history-autoscan";
  const STARTUP_CATCHUP_ALARM = "it-startup-catchup";
  const STARTUP_CATCHUP_ATTEMPT_KEY = "lastStartupCatchUpAttemptAt";
  const STARTUP_CATCHUP_COOLDOWN_MS = 15 * 60 * 1000;
  const HISTORY_AUTOSCAN_STATE_KEY = "ytHistoryAutoScanState";
  const HISTORY_FORWARDED_KEY = "ytHistoryForwardedIds";
  const MAX_HISTORY_FORWARDED = 5000;
  const HISTORY_AUTOFORWARD_STATE_KEY = "ytHistoryAutoForwardState";
  const SERVER_RULES_KEY = "serverYoutubeRules";
  const HISTORY_SCAN_CACHE_KEY = "historyScanCache";
  const HISTORY_SCAN_CACHE_REVISION = 3;
  const FLUSH_COOLDOWN_MS = 2_000;
  const HISTORY_MAX_PAGES = 12;
  const HISTORY_MAX_VIDEOS = 400;
  /** videoId -> { v: 2, durationSeconds, language, languageConfidence, languageReason, category, ... } */
  const VIDEO_META_CACHE_KEY = "ytVideoMetaCache";
  const VIDEO_META_CACHE_VERSION = 2;
  const VIDEO_META_CACHE_MAX = 2500;
  const VIDEO_META_CACHE_TTL_MS = 30 * 86400000;

  function getLangFilter() {
    return typeof ImmersionLangFilter !== "undefined" && ImmersionLangFilter
      ? ImmersionLangFilter
      : null;
  }

  /** @type {Map<string, number>} videoId -> last progress write ms */
  const progressThrottle = new Map();
  let flushTimer = null;
  let historyScanInFlight = null;
  let startupCatchUpScheduled = false;
  let flushInFlight = false;
  let lastFlushAt = 0;

  // --- storage helpers ---

  /** Settings + queue live in storage.local only (never sync — secrets stay on device). */
  function storageArea() {
    return api.storage && api.storage.local ? api.storage.local : null;
  }

  const storageGet =
    typeof globalThis.storageGet === "function"
      ? globalThis.storageGet
      : function storageGetFallback(keys) {
          const area = storageArea();
          if (!area) {
            return Promise.resolve(typeof keys === "object" && !Array.isArray(keys) ? keys : {});
          }
          try {
            const result = area.get(keys);
            if (result && typeof result.then === "function") return result;
            return new Promise((resolve) => area.get(keys, resolve));
          } catch (_) {
            return new Promise((resolve) => area.get(keys, resolve));
          }
        };

  const storageSet =
    typeof globalThis.storageSet === "function"
      ? globalThis.storageSet
      : function storageSetFallback(data) {
          const area = storageArea();
          if (!area) return Promise.reject(new Error("no storage"));
          try {
            const result = area.set(data);
            if (result && typeof result.then === "function") return result;
            return new Promise((resolve, reject) => {
              area.set(data, () => {
                const err = api.runtime && api.runtime.lastError;
                if (err) reject(new Error(err.message));
                else resolve();
              });
            });
          } catch (e) {
            return Promise.reject(e);
          }
        };

  function dayKey(iso) {
    try {
      const d = iso ? new Date(iso) : new Date();
      if (Number.isNaN(d.getTime())) return new Date().toISOString().slice(0, 10);
      return d.toISOString().slice(0, 10);
    } catch (_) {
      return new Date().toISOString().slice(0, 10);
    }
  }

  /** Once-ever key: videoId only (not videoId:day). */
  function entryKey(videoId) {
    return String(videoId || "").trim();
  }

  function nowIso() {
    return new Date().toISOString();
  }

  async function loadLog() {
    const data = await storageGet({ [STORAGE_KEY]: [] });
    const list = data[STORAGE_KEY];
    return Array.isArray(list) ? list : [];
  }

  async function saveLog(entries) {
    // Newest first; cap size
    const trimmed = entries.slice(0, MAX_ENTRIES);
    await storageSet({ [STORAGE_KEY]: trimmed });
    return trimmed;
  }

  async function loadLoggedIds() {
    const data = await storageGet({ [LOGGED_IDS_KEY]: {} });
    const raw = data[LOGGED_IDS_KEY];
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) return {};
    return raw;
  }

  async function markVideoLogged(videoId) {
    const vid = String(videoId || "").trim();
    if (!vid) return;
    const map = await loadLoggedIds();
    map[vid] = true;
    const keys = Object.keys(map);
    if (keys.length > MAX_LOGGED_IDS) {
      // Drop oldest arbitrary third when over cap (object key order is insert order)
      const drop = keys.slice(0, keys.length - MAX_LOGGED_IDS);
      for (const k of drop) delete map[k];
    }
    await storageSet({ [LOGGED_IDS_KEY]: map });
  }

  async function isVideoEverLogged(videoId) {
    const vid = String(videoId || "").trim();
    if (!vid) return false;
    const map = await loadLoggedIds();
    if (map[vid]) return true;
    // Also trust any terminal entry still in the ring buffer
    const entries = await loadLog();
    return entries.some(
      (e) => e && e.videoId === vid && isTerminalOk(e.status)
    );
  }

  function findIndex(entries, key) {
    return entries.findIndex((e) => e && e.key === key);
  }

  /**
   * Find any local entry for this videoId (once-ever).
   * Prefer terminal/queued rows over stale "watching" if multiple legacy day-keys exist.
   */
  function findByVideo(entries, videoId) {
    const vid = String(videoId || "").trim();
    if (!vid) return -1;
    let best = -1;
    let bestRank = -1;
    const rank = (status) => {
      if (status === "accepted" || status === "duplicate") return 5;
      if (status === "pending" || status === "ready" || status === "error") return 4;
      if (status === "rejected") return 2;
      if (status === "watching") return 1;
      return 0;
    };
    for (let i = 0; i < entries.length; i++) {
      const e = entries[i];
      if (!e || e.videoId !== vid) continue;
      // Also match legacy keys "vid:YYYY-MM-DD"
      const r = rank(e.status);
      if (r > bestRank) {
        bestRank = r;
        best = i;
      }
    }
    return best;
  }

  function isTerminalOk(status) {
    return status === "accepted" || status === "duplicate";
  }

  function isPermanentReject(reason) {
    if (!reason) return false;
    const r = String(reason);
    return (
      r === "duplicate" ||
      r === "channel_blocked" ||
      r === "channel_not_allowlisted" ||
      r === "channel_unknown_with_allowlist" ||
      r === "viewer_not_allowlisted" ||
      r === "viewer_unknown_with_allowlist" ||
      r === "extension_disabled" ||
      r === "music_category" ||
      r.startsWith("non_japanese_language") ||
      r.startsWith("below_threshold") ||
      r.startsWith("below_min_watched")
    );
  }

  /** Human-readable reason for popup / badges */
  function friendlyReason(reason, httpStatus) {
    const r = String(reason || "");
    if (httpStatus === 401 || r === "http_401") {
      return "wrong webhook secret (401) — fix secret in Logging & connection, Save, then Retry";
    }
    if (httpStatus === 403 || r === "http_403") {
      return "forbidden (403) — check webhook secret / server auth";
    }
    if (r === "viewer_not_allowlisted") {
      return "viewer not on server allowlist (signed-in YouTube account)";
    }
    if (r === "viewer_unknown_with_allowlist") {
      return "viewer unknown — Detect account / open youtube.com signed in";
    }
    if (r === "channel_blocked") return "uploader channel blocked on server";
    if (r === "channel_not_allowlisted") return "uploader not on server allowlist";
    if (r === "music_category") return "Music category skipped on server";
    if (r.startsWith("non_japanese_language")) {
      const lang = r.split(":")[1] || "";
      return lang
        ? "non-Japanese language (" + lang + ") rejected on server"
        : "non-Japanese language rejected on server";
    }
    if (r === "duplicate") return "already logged (this video was logged before)";
    if (r.startsWith("below_threshold")) return "below watch threshold on server";
    if (r.startsWith("below_min_watched")) {
      return "need ≥5 min watch progress (and ≥ threshold %) on server";
    }
    if (r === "network_error") return "network error — will retry";
    return r || (httpStatus ? "http_" + httpStatus : "");
  }

  function needsDelivery(entry) {
    if (!entry || !entry.payload) return false;
    if (entry.status === "accepted") return false; // hard success
    // "duplicate" is re-checked on manual retry only (not auto-flush spam)
    if (entry.status === "duplicate") return false;
    if (entry.status === "rejected") return false;
    if (entry.status === "watching") return false;
    if ((entry.attempts || 0) >= MAX_ATTEMPTS) return false;
    return entry.status === "pending" || entry.status === "error" || entry.status === "ready";
  }

  // --- brand icons ---

  function applyBrandIcons() {
    const paths = {
      16: "icons/icon-16.png",
      32: "icons/icon-32.png",
      48: "icons/icon-48.png",
      64: "icons/icon-64.png",
      96: "icons/icon-96.png",
      128: "icons/icon-128.png",
    };
    try {
      const action = api.action || api.browserAction;
      if (action && action.setIcon) {
        const result = action.setIcon({ path: paths });
        if (result && typeof result.then === "function") {
          result.catch((e) => console.warn("[immersion-tracker] setIcon", e));
        }
      }
      if (action && action.setTitle) {
        try {
          action.setTitle({ title: "Lucid Immersion Tracker" });
        } catch (_) {}
      }
    } catch (e) {
      console.warn("[immersion-tracker] setIcon failed", e);
    }
  }

  async function updateActionBadge(count) {
    try {
      const action = api.action || api.browserAction;
      if (!action) return;
      const n = Math.max(0, Math.floor(Number(count) || 0));
      const text = n > 0 ? (n > 99 ? "99+" : String(n)) : "";
      if (action.setBadgeText) {
        const res = action.setBadgeText({ text });
        if (res && typeof res.then === "function") await res.catch(() => {});
      }
      if (n > 0 && action.setBadgeBackgroundColor) {
        const res = action.setBadgeBackgroundColor({ color: "#2563eb" });
        if (res && typeof res.then === "function") await res.catch(() => {});
      }
      if (action.setTitle) {
        const title =
          n > 0
            ? "Lucid Immersion Tracker (" + n + " new in watch history)"
            : "Lucid Immersion Tracker";
        const res = action.setTitle({ title });
        if (res && typeof res.then === "function") await res.catch(() => {});
      }
    } catch (e) {
      console.warn("[immersion-tracker] badge update failed", e);
    }
  }

  function getAlarmSafe(name) {
    if (!api.alarms || typeof api.alarms.get !== "function") {
      return Promise.resolve(null);
    }
    try {
      const res = api.alarms.get(name);
      if (res && typeof res.then === "function") return res.catch(() => null);
      return new Promise((resolve) => {
        try {
          api.alarms.get(name, (alarm) => resolve(alarm || null));
        } catch (_) {
          resolve(null);
        }
      });
    } catch (_) {
      return Promise.resolve(null);
    }
  }

  async function ensureRetryAlarm(forceRecreate = false) {
    if (!api.alarms || typeof api.alarms.create !== "function") return;
    const targetPeriod = 1;
    try {
      if (!forceRecreate) {
        const existing = await getAlarmSafe(RETRY_ALARM);
        if (existing && Number(existing.periodInMinutes) === targetPeriod) {
          return;
        }
      }
      api.alarms.create(RETRY_ALARM, { periodInMinutes: targetPeriod });
    } catch (e) {
      console.warn("[immersion-tracker] failed to create retry alarm", e);
    }
  }

  async function syncHistoryAutoScanAlarm(cfgOverride = null, forceRecreate = false) {
    const cfg = cfgOverride
      ? Object.assign({}, cfgOverride)
      : await storageGet({
          historyAutoScanEnabled: false,
          historyAutoScanHours: 6,
          historyAutoForwardEnabled: false,
        });
    if (cfg.historyAutoForwardEnabled === undefined) {
      try {
        const s = await storageGet({ historyAutoForwardEnabled: false });
        cfg.historyAutoForwardEnabled = s.historyAutoForwardEnabled === true;
      } catch (_) {
        cfg.historyAutoForwardEnabled = false;
      }
    }
    // Auto-forward needs the periodic scan alarm even when the PC badge scan is off
    const enabled =
      cfg.historyAutoScanEnabled === true || cfg.historyAutoForwardEnabled === true;
    const hours = Math.max(1, Math.min(72, Number(cfg.historyAutoScanHours) || 6));
    const targetPeriod = Math.round(hours * 60);
    if (!api.alarms || typeof api.alarms.create !== "function") {
      return { ok: true, enabled, hours, alarmsSupported: false };
    }
    try {
      if (enabled) {
        let shouldCreate = !!forceRecreate;
        if (!shouldCreate) {
          const existing = await getAlarmSafe(HISTORY_AUTOSCAN_ALARM);
          shouldCreate =
            !existing || Number(existing.periodInMinutes) !== targetPeriod;
        }
        if (shouldCreate) {
          api.alarms.create(HISTORY_AUTOSCAN_ALARM, {
            periodInMinutes: targetPeriod,
          });
        }
      } else {
        if (typeof api.alarms.clear === "function") {
          const cleared = api.alarms.clear(HISTORY_AUTOSCAN_ALARM);
          if (cleared && typeof cleared.then === "function") {
            await cleared.catch(() => {});
          }
        }
        await updateActionBadge(0);
      }
    } catch (e) {
      console.warn("[immersion-tracker] failed to sync history autoscan alarm", e);
    }
    return { ok: true, enabled, hours, alarmsSupported: true };
  }

  async function restoreAutoScanBadge() {
    try {
      const stored = await storageGet({
        historyAutoScanEnabled: false,
        [HISTORY_AUTOSCAN_STATE_KEY]: null,
      });
      const state = stored[HISTORY_AUTOSCAN_STATE_KEY];
      if (stored.historyAutoScanEnabled === true && state && Number(state.readyCount) > 0) {
        await updateActionBadge(Number(state.readyCount));
      } else {
        await updateActionBadge(0);
      }
    } catch (_) {}
  }

  applyBrandIcons();
  if (api.runtime.onInstalled) {
    api.runtime.onInstalled.addListener(() => {
      applyBrandIcons();
      ensureRetryAlarm().catch(() => {});
      syncHistoryAutoScanAlarm(null, false).catch(() => {});
      restoreAutoScanBadge().catch(() => {});
      scheduleFlush(500);
    });
  }
  if (api.runtime.onStartup) {
    api.runtime.onStartup.addListener(() => {
      applyBrandIcons();
      ensureRetryAlarm().catch(() => {});
      syncHistoryAutoScanAlarm(null, false).catch(() => {});
      restoreAutoScanBadge().catch(() => {});
      scheduleFlush(1000);
      scheduleStartupCatchUp(20_000);
    });
  }

  // --- progress + complete ---

  /**
   * Upsert in-progress watch so reloads keep maxRatio / metadata.
   */
  async function upsertProgress(patch) {
    const videoId = String((patch && patch.videoId) || "").trim();
    if (!videoId) return { ok: false, error: "no_video_id" };

    // Remember signed-in viewer whenever content script reports it
    if (patch && (patch.viewerChannelId || patch.viewerHandle)) {
      storageGet({ allowedViewers: "" })
        .then((cfg) => {
          const check = viewerAllowedLocal(
            cfg,
            patch.viewerChannelId || "",
            patch.viewerHandle || ""
          );
          if (!check.ok) return null;
          return rememberViewer({
            viewerChannelId: patch.viewerChannelId,
            viewerHandle: patch.viewerHandle,
            source: "progress",
          });
        })
        .catch(() => {});
    }

    const now = Date.now();
    const last = progressThrottle.get(videoId) || 0;
    const force = !!(patch && patch.force);
    const maxRatio = Number(patch.maxRatio) || 0;
    // Throttle routine ticks; always write when force or past 90% or big jump
    if (!force && now - last < 4000 && maxRatio < 0.9) {
      return { ok: true, throttled: true };
    }
    progressThrottle.set(videoId, now);

    // Never create a fresh "watching" row for a video already logged once
    if (await isVideoEverLogged(videoId)) {
      const entries = await loadLog();
      let idx = findByVideo(entries, videoId);
      if (idx >= 0) {
        const prev = entries[idx];
        const mergedRatio = Math.max(Number(prev.maxRatio) || 0, maxRatio);
        if (mergedRatio > (prev.maxRatio || 0)) {
          prev.maxRatio = mergedRatio;
          prev.updatedAt = nowIso();
          entries[idx] = prev;
          await saveLog(entries);
        }
        return { ok: true, entry: prev, already: true };
      }
      // Logged-id set hit but ring buffer trimmed — synthetic terminal entry
      return {
        ok: true,
        already: true,
        entry: {
          key: entryKey(videoId),
          videoId,
          status: "duplicate",
          serverReason: "duplicate",
          maxRatio,
          title: (patch && patch.title) || videoId,
        },
      };
    }

    const entries = await loadLog();
    const finishedAt = patch.finishedAt || null;
    const key = entryKey(videoId);
    let idx = findByVideo(entries, videoId);
    if (idx < 0) idx = findIndex(entries, key);

    const prev = idx >= 0 ? entries[idx] : null;
    // Never downgrade terminal delivery states via progress pings
    if (prev && isTerminalOk(prev.status)) {
      const mergedRatio = Math.max(Number(prev.maxRatio) || 0, maxRatio);
      if (mergedRatio > (prev.maxRatio || 0)) {
        prev.maxRatio = mergedRatio;
        prev.updatedAt = nowIso();
        entries[idx] = prev;
        await saveLog(entries);
      }
      return { ok: true, entry: prev };
    }
    if (prev && (prev.status === "pending" || prev.status === "error" || prev.status === "ready")) {
      // Keep queue entry; only bump progress metadata
      prev.maxRatio = Math.max(Number(prev.maxRatio) || 0, maxRatio);
      if (patch.title) prev.title = patch.title;
      if (patch.channelId) prev.channelId = patch.channelId;
      if (patch.channelTitle) prev.channelTitle = patch.channelTitle;
      if (patch.durationSeconds) prev.durationSeconds = patch.durationSeconds;
      if (patch.watchedSeconds) {
        prev.watchedSeconds = Math.max(
          Number(prev.watchedSeconds) || 0,
          Number(patch.watchedSeconds) || 0
        );
      }
      prev.updatedAt = nowIso();
      // Normalize key to once-ever form
      prev.key = key;
      entries[idx] = prev;
      entries.splice(idx, 1);
      entries.unshift(prev);
      await saveLog(entries);
      return { ok: true, entry: prev };
    }

    const entry = {
      key: key,
      videoId,
      title: (patch.title || (prev && prev.title) || videoId).trim(),
      channelId: patch.channelId || (prev && prev.channelId) || "",
      channelTitle: patch.channelTitle || (prev && prev.channelTitle) || "",
      url: patch.url || (prev && prev.url) || "",
      durationSeconds:
        Number(patch.durationSeconds) ||
        Number(prev && prev.durationSeconds) ||
        0,
      maxRatio: Math.max(Number(prev && prev.maxRatio) || 0, maxRatio),
      watchedSeconds: Math.max(
        Number(patch.watchedSeconds) || 0,
        Number(prev && prev.watchedSeconds) || 0
      ),
      finishedAt: (prev && prev.finishedAt) || null,
      updatedAt: nowIso(),
      day: dayKey(finishedAt || nowIso()),
      status: (prev && prev.status) || "watching",
      serverReason: (prev && prev.serverReason) || "",
      logId: (prev && prev.logId) || null,
      attempts: (prev && prev.attempts) || 0,
      lastAttemptAt: (prev && prev.lastAttemptAt) || null,
      lastError: (prev && prev.lastError) || "",
      payload: (prev && prev.payload) || null,
    };

    if (idx >= 0) entries.splice(idx, 1);
    entries.unshift(entry);
    await saveLog(entries);
    return { ok: true, entry };
  }

  /**
   * Queue a completion for delivery.
   * - accepted / ever-logged: skip re-POST unless force
   * - force re-POST rechecks server (may have deleted the log)
   */
  async function enqueueComplete(payload, cfg) {
    const videoId = String((payload && payload.video_id) || "").trim();
    if (!videoId) return { ok: false, error: "no_video_id" };

    if (cfg && cfg.enabled === false) {
      return { ok: false, error: "extension_disabled" };
    }

    const force = !!(cfg && (cfg.forceRedeliver || cfg.force));
    const finishedAt = (payload && payload.finished_at) || nowIso();
    const key = entryKey(videoId);
    const entries = await loadLog();
    let idx = findByVideo(entries, videoId);
    if (idx < 0) idx = findIndex(entries, key);
    const prev = idx >= 0 ? entries[idx] : null;

    // Once-ever: short-circuit if this video was ever accepted (or compact id set says so)
    if (!force) {
      if (prev && prev.status === "accepted") {
        await markVideoLogged(videoId);
        return {
          ok: true,
          status: 201,
          body: {
            accepted: true,
            reason: prev.serverReason || "accepted",
            log_id: prev.logId,
          },
          entry: prev,
          already: true,
        };
      }
      if (prev && prev.status === "duplicate") {
        await markVideoLogged(videoId);
        return {
          ok: true,
          status: 200,
          body: {
            accepted: false,
            reason: "duplicate",
            log_id: prev.logId,
          },
          entry: prev,
          already: true,
        };
      }
      if (!prev && (await isVideoEverLogged(videoId))) {
        const synthetic = {
          key,
          videoId,
          status: "duplicate",
          serverReason: "duplicate",
          title: (payload && payload.title) || videoId,
          maxRatio: Number(payload && payload.ratio) || 0,
          finishedAt,
          updatedAt: nowIso(),
          day: dayKey(finishedAt),
        };
        return {
          ok: true,
          status: 200,
          body: { accepted: false, reason: "duplicate" },
          entry: synthetic,
          already: true,
        };
      }
    }

    const wasLoggedBefore =
      (prev && isTerminalOk(prev.status)) || (await isVideoEverLogged(videoId));
    const allowRewatch =
      payload.allow_rewatch === true ||
      (force && wasLoggedBefore && payload.allow_rewatch !== false);
    const normalizedPayload = Object.assign({}, payload, {
      finished_at: finishedAt || (prev && prev.finishedAt) || nowIso(),
    });
    if (allowRewatch) {
      normalizedPayload.allow_rewatch = true;
    }

    const entry = {
      key: key,
      videoId,
      title: (payload.title || (prev && prev.title) || videoId).trim(),
      channelId: payload.channel_id || (prev && prev.channelId) || "",
      channelTitle: payload.channel_title || (prev && prev.channelTitle) || "",
      url: payload.url || (prev && prev.url) || "",
      durationSeconds:
        Number(payload.duration_seconds) ||
        Number(prev && prev.durationSeconds) ||
        0,
      maxRatio: Math.max(
        Number(payload.ratio) || 0,
        Number(prev && prev.maxRatio) || 0
      ),
      watchedSeconds: Math.max(
        Number(payload.watched_seconds) || 0,
        Number(prev && prev.watchedSeconds) || 0
      ),
      finishedAt: finishedAt || (prev && prev.finishedAt) || nowIso(),
      updatedAt: nowIso(),
      day: dayKey(finishedAt),
      status: "pending",
      serverReason: "",
      logId: force ? null : (prev && prev.logId) || null,
      attempts: force ? 0 : (prev && prev.attempts) || 0,
      lastAttemptAt: null,
      lastError: "",
      payload: normalizedPayload,
    };

    if (idx >= 0) entries.splice(idx, 1);
    entries.unshift(entry);
    await saveLog(entries);

    const result = await deliverEntry(entry.key);
    return result;
  }

  async function postToServer(payload, cfg) {
    let base = String((cfg && cfg.serverUrl) || "http://127.0.0.1:8000").replace(
      /\/$/,
      ""
    );
    if (
      typeof ensureDeployedServer === "function" &&
      typeof isLoopbackServer === "function" &&
      isLoopbackServer(base)
    ) {
      try {
        base = await ensureDeployedServer();
      } catch (_) {}
    }
    base = validatedServerUrl(base);
    const url = base + "/api/webhooks/youtube";
    const headers = { "Content-Type": "application/json" };
    if (cfg && cfg.webhookSecret) {
      headers["X-Webhook-Secret"] = cfg.webhookSecret;
    }
    const r = await trackerFetch(url, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
    });
    const body = await r.json().catch(() => ({}));
    return { ok: r.ok, status: r.status, body };
  }

  async function deliverEntry(key) {
    const cfg = await storageGet({
      serverUrl: "http://127.0.0.1:8000",
      webhookSecret: "",
      enabled: true,
    });
    if (cfg.enabled === false) {
      return { ok: false, error: "extension_disabled" };
    }

    const entries = await loadLog();
    const idx = findIndex(entries, key);
    if (idx < 0) return { ok: false, error: "not_found" };
    const entry = entries[idx];
    if (!needsDelivery(entry) && !isTerminalOk(entry.status)) {
      // allow forced retry from popup even if attempts high? needsDelivery handles max
      if (!entry.payload) return { ok: false, error: "no_payload", entry };
    }
    if (isTerminalOk(entry.status)) {
      return {
        ok: true,
        status: entry.status === "duplicate" ? 200 : 201,
        body: {
          accepted: entry.status === "accepted",
          reason: entry.serverReason || entry.status,
          log_id: entry.logId,
        },
        entry,
      };
    }
    if (!entry.payload) {
      return { ok: false, error: "no_payload", entry };
    }

    entry.status = "pending";
    entry.attempts = (entry.attempts || 0) + 1;
    entry.lastAttemptAt = nowIso();
    entry.updatedAt = nowIso();
    entries[idx] = entry;
    await saveLog(entries);

    try {
      const res = await postToServer(entry.payload, cfg);
      const body = res.body || {};
      const reason = body.reason || "";

      const fresh = await loadLog();
      const j = findIndex(fresh, key);
      if (j < 0) return { ok: res.ok, status: res.status, body, entry };

      const e = fresh[j];
      if (body.accepted === true || res.status === 201) {
        e.status = "accepted";
        e.serverReason = reason || "logged";
        e.lastError = "";
        e.logId = body.log_id != null ? body.log_id : e.logId;
        await markVideoLogged(e.videoId);
      } else if (reason === "duplicate") {
        e.status = "duplicate";
        e.serverReason = "duplicate";
        e.logId = body.log_id != null ? body.log_id : e.logId;
        e.lastError = "";
        await markVideoLogged(e.videoId);
      } else if (res.status === 401 || res.status === 403) {
        // Auth mistakes are fixable — keep payload, mark rejected with clear text, allow Retry
        e.status = "rejected";
        e.serverReason = "http_" + res.status;
        e.lastError = friendlyReason("", res.status);
      } else if (isPermanentReject(reason)) {
        e.status = "rejected";
        e.serverReason = reason;
        e.lastError = friendlyReason(reason, res.status);
      } else if (!res.ok) {
        e.status = "error";
        e.serverReason = reason || "http_" + res.status;
        e.lastError = friendlyReason(reason, res.status) || "HTTP " + res.status;
      } else {
        // 200 with accepted:false
        if (isPermanentReject(reason)) {
          e.status = "rejected";
          e.serverReason = reason;
          e.lastError = friendlyReason(reason, res.status);
        } else {
          e.status = "error";
          e.serverReason = reason || "not_accepted";
          e.lastError = friendlyReason(reason, res.status) || "not_accepted";
        }
      }
      e.updatedAt = nowIso();
      fresh[j] = e;
      await saveLog(fresh);

      const terminalOk = isTerminalOk(e.status);
      console.info("[immersion-tracker] deliver", e.videoId, e.status, e.serverReason);
      return {
        ok: terminalOk || res.ok,
        status: res.status,
        body,
        entry: e,
      };
    } catch (err) {
      const fresh = await loadLog();
      const j = findIndex(fresh, key);
      if (j >= 0) {
        fresh[j].status = "error";
        fresh[j].lastError = String(err);
        fresh[j].serverReason = "network_error";
        fresh[j].updatedAt = nowIso();
        await saveLog(fresh);
        return { ok: false, error: String(err), entry: fresh[j] };
      }
      return { ok: false, error: String(err) };
    }
  }

  function scheduleFlush(delayMs) {
    if (flushTimer) clearTimeout(flushTimer);
    flushTimer = setTimeout(() => {
      flushTimer = null;
      flushPending().catch((e) =>
        console.warn("[immersion-tracker] flush failed", e)
      );
    }, delayMs == null ? 300 : delayMs);
  }

  async function flushPending() {
    if (flushInFlight) {
      scheduleFlush(FLUSH_COOLDOWN_MS);
      return { skipped: true };
    }
    const now = Date.now();
    if (now - lastFlushAt < FLUSH_COOLDOWN_MS) {
      scheduleFlush(FLUSH_COOLDOWN_MS - (now - lastFlushAt));
      return { skipped: true };
    }
    flushInFlight = true;
    lastFlushAt = now;
    try {
      const entries = await loadLog();
      const todo = entries.filter(needsDelivery);
      const results = [];
      for (const e of todo) {
        // Soft backoff: wait 15s * min(attempts, 8) between tries
        if (e.lastAttemptAt) {
          const wait = 15_000 * Math.min(e.attempts || 1, 8);
          const elapsed = now - new Date(e.lastAttemptAt).getTime();
          if (Number.isFinite(elapsed) && elapsed < wait) continue;
        }
        results.push(await deliverEntry(e.key));
      }
      return { ok: true, attempted: results.length, results };
    } finally {
      flushInFlight = false;
    }
  }

  async function getLocalStatusForVideo(videoId) {
    const vid = String(videoId || "").trim();
    const entries = await loadLog();
    const idx = findByVideo(entries, vid);
    if (idx >= 0) return { ok: true, entry: entries[idx] };
    // Compact id set (ring buffer may have dropped the row)
    if (vid && (await isVideoEverLogged(vid))) {
      return {
        ok: true,
        entry: {
          key: entryKey(vid),
          videoId: vid,
          status: "duplicate",
          serverReason: "duplicate",
          maxRatio: 1,
        },
      };
    }
    return { ok: true, entry: null };
  }

  async function listLocalLog(opts) {
    const entries = await loadLog();
    const limit = (opts && opts.limit) || 40;
    const includeWatching = !!(opts && opts.includeWatching);
    let list = entries;
    if (!includeWatching) {
      // Hide early watches; keep ≥50% progress and anything queued/done
      list = entries.filter((e) => {
        if (!e) return false;
        if (e.status !== "watching") return true;
        return Number(e.maxRatio) >= 0.5;
      });
    }
    const pendingCount = entries.filter(needsDelivery).length;
    const errorCount = entries.filter((e) => e && e.status === "error").length;
    return {
      ok: true,
      entries: list.slice(0, limit),
      pendingCount,
      errorCount,
      total: entries.length,
    };
  }

  async function retryLocal(key) {
    const entries = await loadLog();
    const idx = findIndex(entries, key);
    if (idx < 0) return { ok: false, error: "not_found" };
    const e = entries[idx];
    if (!e.payload) return { ok: false, error: "no_payload", entry: e };
    // Reset attempt gate — also re-check stale duplicate/accepted against server
    e.attempts = 0;
    e.status = "pending";
    e.lastError = "";
    e.serverReason = "";
    e.lastAttemptAt = null;
    e.updatedAt = nowIso();
    entries[idx] = e;
    await saveLog(entries);
    return deliverEntry(key);
  }

  async function retryAllPending() {
    const entries = await loadLog();
    for (const e of entries) {
      if (!e || !e.payload) continue;
      const authReject =
        e.status === "rejected" &&
        (String(e.serverReason || "").includes("401") ||
          String(e.serverReason || "").includes("403") ||
          String(e.lastError || "").includes("webhook secret"));
      const recheckTerminal =
        e.status === "duplicate" || e.status === "accepted";
      if (
        e.status === "error" ||
        e.status === "pending" ||
        e.status === "ready" ||
        authReject ||
        recheckTerminal
      ) {
        e.attempts = 0;
        e.status = "pending";
        e.lastError = "";
        e.serverReason = "";
        e.lastAttemptAt = null;
      }
    }
    await saveLog(entries);
    return flushPending();
  }

  /** Drop a local terminal entry so the video can be queued fresh. */
  async function resetLocalVideo(videoId) {
    const vid = String(videoId || "").trim();
    if (!vid) return { ok: false, error: "no_video_id" };
    const entries = await loadLog();
    const next = entries.filter((e) => !(e && e.videoId === vid));
    await saveLog(next);
    // Also clear compact once-ever set so force-queue can re-attempt
    const map = await loadLoggedIds();
    if (map[vid]) {
      delete map[vid];
      await storageSet({ [LOGGED_IDS_KEY]: map });
    }
    return { ok: true, removed: entries.length - next.length };
  }

  async function clearLocalDone() {
    const entries = await loadLog();
    const kept = entries.filter(
      (e) => e && !isTerminalOk(e.status) && e.status !== "rejected"
    );
    await saveLog(kept);
    return { ok: true, remaining: kept.length };
  }

  async function dismissLocal(key) {
    const entries = await loadLog();
    const next = entries.filter((e) => e && e.key !== key);
    await saveLog(next);
    return { ok: true };
  }

  // --- Log from history (YouTube watch history scan + batch log) ---

  async function loadHistoryRejected() {
    const data = await storageGet({ [HISTORY_REJECTED_KEY]: {} });
    const raw = data[HISTORY_REJECTED_KEY];
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) return {};
    return raw;
  }

  async function markHistoryRejected(videoIds) {
    const map = await loadHistoryRejected();
    const now = nowIso();
    const ids = Array.isArray(videoIds) ? videoIds : [videoIds];
    for (const raw of ids) {
      const vid = String(raw || "").trim();
      if (vid) map[vid] = now;
    }
    const keys = Object.keys(map);
    if (keys.length > MAX_HISTORY_REJECTED) {
      // Drop oldest by timestamp
      const sorted = keys
        .map((k) => ({ k, t: map[k] || "" }))
        .sort((a, b) => String(a.t).localeCompare(String(b.t)));
      const drop = sorted.slice(0, keys.length - MAX_HISTORY_REJECTED);
      for (const d of drop) delete map[d.k];
    }
    await storageSet({ [HISTORY_REJECTED_KEY]: map });
    return { ok: true, count: ids.filter(Boolean).length };
  }

  async function unrejectHistory(videoIds) {
    const map = await loadHistoryRejected();
    const ids = Array.isArray(videoIds) ? videoIds : [videoIds];
    let n = 0;
    for (const raw of ids) {
      const vid = String(raw || "").trim();
      if (vid && map[vid]) {
        delete map[vid];
        n++;
      }
    }
    await storageSet({ [HISTORY_REJECTED_KEY]: map });
    return { ok: true, removed: n };
  }

  function extractBetween(html, re) {
    const m = String(html || "").match(re);
    return m ? m[1] : "";
  }

  function extractJsonAssignment(html, varName) {
    const marker = "var " + varName + " = ";
    let idx = html.indexOf(marker);
    if (idx < 0) {
      const alt = "window[\"" + varName + "\"] = ";
      idx = html.indexOf(alt);
      if (idx < 0) {
        const alt2 = varName + " = ";
        idx = html.indexOf(alt2);
        if (idx < 0) return null;
        idx = idx + alt2.length;
      } else {
        idx = idx + alt.length;
      }
    } else {
      idx = idx + marker.length;
    }
    // Walk balanced braces from first {
    const start = html.indexOf("{", idx);
    if (start < 0) return null;
    let depth = 0;
    let inStr = false;
    let quote = "";
    let esc = false;
    for (let i = start; i < html.length; i++) {
      const ch = html[i];
      if (inStr) {
        if (esc) {
          esc = false;
          continue;
        }
        if (ch === "\\") {
          esc = true;
          continue;
        }
        if (ch === quote) inStr = false;
        continue;
      }
      if (ch === '"' || ch === "'") {
        inStr = true;
        quote = ch;
        continue;
      }
      if (ch === "{") depth++;
      else if (ch === "}") {
        depth--;
        if (depth === 0) {
          try {
            return JSON.parse(html.slice(start, i + 1));
          } catch (_) {
            return null;
          }
        }
      }
    }
    return null;
  }

  function parseDurationText(text) {
    const s = String(text || "").trim();
    if (!s) return 0;
    // Relative times are not media length ("3 days ago", "1時間前", "5分前")
    if (
      (/\bago\b/i.test(s) || /前/.test(s) || /\d+\s*日前/.test(s)) &&
      !/\d+:\d{2}/.test(s)
    ) {
      return 0;
    }
    // "12:34" or "1:02:03" (allow surrounding punctuation)
    const hms = s.match(/(?:^|[^\d])(\d+):(\d{1,2}):(\d{2})(?:[^\d]|$)/);
    if (hms) {
      return (
        parseInt(hms[1], 10) * 3600 +
        parseInt(hms[2], 10) * 60 +
        parseInt(hms[3], 10)
      );
    }
    const ms = s.match(/(?:^|[^\d])(\d+):(\d{2})(?:[^\d]|$)/);
    if (ms) return parseInt(ms[1], 10) * 60 + parseInt(ms[2], 10);
    // Japanese media length: 1時間2分3秒 / 12分34秒 / 45秒
    const jHr = s.match(/(\d+)\s*時間/);
    const jMin = s.match(/(\d+)\s*分(?!前)/);
    const jSec = s.match(/(\d+)\s*秒/);
    if (jHr || jMin || jSec) {
      let jTotal =
        (jHr ? parseInt(jHr[1], 10) * 3600 : 0) +
        (jMin ? parseInt(jMin[1], 10) * 60 : 0) +
        (jSec ? parseInt(jSec[1], 10) : 0);
      if (jTotal > 0) return jTotal;
    }
    // accessibility: "1 hour, 2 minutes, 3 seconds" / "12 minutes, 34 seconds"
    let total = 0;
    let matched = false;
    const hr = s.match(/(\d+)\s*h(?:ou)?rs?/i);
    const min = s.match(/(\d+)\s*m(?:in(?:ute)?s?)?/i);
    const sec = s.match(/(\d+)\s*s(?:ec(?:ond)?s?)?/i);
    // Prefer explicit words over bare "m"/"s" to avoid false positives
    const hrW = s.match(/(\d+)\s*hours?/i);
    const minW = s.match(/(\d+)\s*min(?:ute)?s?/i);
    const secW = s.match(/(\d+)\s*sec(?:ond)?s?/i);
    if (hrW || minW || secW) {
      if (hrW) total += parseInt(hrW[1], 10) * 3600;
      if (minW) total += parseInt(minW[1], 10) * 60;
      if (secW) total += parseInt(secW[1], 10);
      matched = true;
    } else if (hr || (min && /min/i.test(s)) || (sec && /sec/i.test(s))) {
      if (hr) total += parseInt(hr[1], 10) * 3600;
      if (min && /min/i.test(s)) total += parseInt(min[1], 10) * 60;
      if (sec && /sec/i.test(s)) total += parseInt(sec[1], 10);
      matched = true;
    }
    if (matched && total > 0) return total;
    // ISO-ish PT#H#M#S
    const iso = s.match(/PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?/i);
    if (iso && (iso[1] || iso[2] || iso[3])) {
      return (
        (parseInt(iso[1] || "0", 10) || 0) * 3600 +
        (parseInt(iso[2] || "0", 10) || 0) * 60 +
        (parseInt(iso[3] || "0", 10) || 0)
      );
    }
    return 0;
  }

  /**
   * Watch progress from history thumbnails (resume bar / percentDurationWatched).
   * Returns 0–100 or null when YouTube did not expose progress.
   */
  function extractWatchProgress(obj, depth) {
    if (!obj || typeof obj !== "object" || depth > 8) return null;
    if (typeof obj.percentDurationWatched === "number") {
      return Math.min(100, Math.max(0, obj.percentDurationWatched));
    }
    if (obj.thumbnailOverlayResumePlaybackRenderer) {
      const p = obj.thumbnailOverlayResumePlaybackRenderer.percentDurationWatched;
      if (typeof p === "number") return Math.min(100, Math.max(0, p));
    }
    if (obj.progressBar && typeof obj.progressBar === "object") {
      const end =
        obj.progressBar.endPercent != null
          ? obj.progressBar.endPercent
          : obj.progressBar.percent != null
            ? obj.progressBar.percent
            : obj.progressBar.watchedPercent;
      if (typeof end === "number") return Math.min(100, Math.max(0, end));
    }
    if (typeof obj.endPercent === "number" && obj.endPercent >= 0) {
      return Math.min(100, Math.max(0, obj.endPercent));
    }
    if (Array.isArray(obj)) {
      let best = null;
      for (const item of obj) {
        const p = extractWatchProgress(item, depth + 1);
        if (p != null && (best == null || p > best)) best = p;
      }
      return best;
    }
    let best = null;
    for (const k of Object.keys(obj)) {
      if (
        /overlay|progress|resume|playback|bottomPanel|contentImage|thumbnailViewModel|badge/i.test(
          k
        )
      ) {
        const p = extractWatchProgress(obj[k], depth + 1);
        if (p != null && (best == null || p > best)) best = p;
      }
    }
    return best;
  }

  function hasJapaneseScript(text) {
    return /[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]/.test(String(text || ""));
  }

  function thumbnailFromRenderer(vr, videoId) {
    try {
      const thumbs =
        (vr && vr.thumbnail && vr.thumbnail.thumbnails) ||
        (vr &&
          vr.richThumbnail &&
          vr.richThumbnail.movingThumbnailRenderer &&
          vr.richThumbnail.movingThumbnailRenderer.movingThumbnailDetails &&
          vr.richThumbnail.movingThumbnailRenderer.movingThumbnailDetails.thumbnails) ||
        [];
      if (Array.isArray(thumbs) && thumbs.length) {
        // Mid quality if available
        const mid = thumbs[Math.min(thumbs.length - 1, Math.floor(thumbs.length / 2))];
        const url = (mid && mid.url) || (thumbs[0] && thumbs[0].url) || "";
        if (url) return url;
      }
    } catch (_) {}
    return videoId ? "https://i.ytimg.com/vi/" + videoId + "/hqdefault.jpg" : "";
  }

  function durationFromOverlays(overlays) {
    if (!Array.isArray(overlays)) return { text: "", seconds: 0 };
    for (const o of overlays) {
      const r = o && o.thumbnailOverlayTimeStatusRenderer;
      if (!r) continue;
      const text = runsText(r.text);
      const sec = parseDurationText(text);
      if (sec > 0 || text) return { text: text || "", seconds: sec };
    }
    return { text: "", seconds: 0 };
  }

  function digDurationInObject(obj, depth) {
    if (!obj || typeof obj !== "object" || depth > 6) return 0;
    if (typeof obj === "string") return parseDurationText(obj);
    if (Array.isArray(obj)) {
      for (const item of obj) {
        const s = digDurationInObject(item, depth + 1);
        if (s > 0) return s;
      }
      return 0;
    }
    // Common badge / badge text shapes
    for (const k of [
      "lengthText",
      "durationText",
      "thumbnailOverlayTimeStatusRenderer",
      "badgeText",
      "accessibilityText",
      "label",
    ]) {
      if (obj[k] != null) {
        const t = runsText(obj[k]) || (typeof obj[k] === "string" ? obj[k] : "");
        const s = parseDurationText(t);
        if (s > 0) return s;
        if (obj[k] && typeof obj[k] === "object") {
          const nested = digDurationInObject(obj[k], depth + 1);
          if (nested > 0) return nested;
        }
      }
    }
    if (obj.text != null) {
      const s = parseDurationText(runsText(obj) || String(obj.text));
      if (s > 0) return s;
    }
    return 0;
  }

  function runsText(node) {
    if (!node) return "";
    if (typeof node === "string") return node;
    if (node.simpleText) return String(node.simpleText);
    if (Array.isArray(node.runs)) {
      return node.runs.map((r) => (r && r.text) || "").join("");
    }
    if (node.text && typeof node.text === "string") return node.text;
    if (node.content && typeof node.content === "string") return node.content;
    return "";
  }

  function extractChannelIdFromLockupNode(node, depth, out) {
    if (!node || typeof node !== "object" || depth > 8) return;
    if (out.ucId) return;
    if (Array.isArray(node)) {
      for (const item of node) {
        extractChannelIdFromLockupNode(item, depth + 1, out);
        if (out.ucId) return;
      }
      return;
    }
    if (node.browseEndpoint && typeof node.browseEndpoint === "object") {
      const bid = String(node.browseEndpoint.browseId || "").trim();
      if (/^UC[\w-]{22}$/.test(bid)) {
        out.ucId = bid;
        return;
      }
      const canon = String(node.browseEndpoint.canonicalBaseUrl || "").trim();
      if (!out.handle && canon) {
        const cm = canon.match(/\/channel\/(UC[\w-]{22})/);
        if (cm) {
          out.ucId = cm[1];
          return;
        }
        const hm = canon.match(/\/@([^/?#]+)/);
        if (hm) out.handle = "@" + decodeMaybe(hm[1]);
      }
    }
    if (
      node.webCommandMetadata &&
      typeof node.webCommandMetadata === "object" &&
      node.webCommandMetadata.url
    ) {
      const u = String(node.webCommandMetadata.url);
      const cm = u.match(/\/channel\/(UC[\w-]{22})/);
      if (cm) {
        out.ucId = cm[1];
        return;
      }
      if (!out.handle) {
        const hm = u.match(/\/@([^/?#]+)/);
        if (hm) out.handle = "@" + decodeMaybe(hm[1]);
      }
    }
    for (const k of Object.keys(node)) {
      if (out.ucId) return;
      const v = node[k];
      if (v && typeof v === "object") {
        extractChannelIdFromLockupNode(v, depth + 1, out);
      }
    }
  }

  function extractLockupChannelId(lvm, meta) {
    const out = { ucId: "", handle: "" };
    // Inspect metadata / avatar / byline subtrees first (never unrelated thumbnails)
    const roots = [
      meta && meta.image,
      meta && meta.contentMetadata,
      meta && meta.metadata,
      lvm && lvm.metadata,
    ];
    for (const r of roots) {
      if (!r) continue;
      extractChannelIdFromLockupNode(r, 0, out);
      if (out.ucId) return out.ucId;
    }
    return out.handle || "";
  }

  function walkCollect(obj, out, sectionDate) {
    if (!obj || typeof obj !== "object") return;
    if (Array.isArray(obj)) {
      for (const item of obj) walkCollect(item, out, sectionDate);
      return;
    }

    // Date section headers in history feed
    let nextSection = sectionDate;
    if (obj.itemSectionHeaderRenderer) {
      const t = runsText(obj.itemSectionHeaderRenderer.title).trim();
      if (t) nextSection = t;
    }
    if (obj.shelfRenderer && obj.shelfRenderer.title) {
      const t = runsText(obj.shelfRenderer.title).trim();
      if (t && /today|yesterday|watched|月|日|週/i.test(t)) nextSection = t;
    }

    const vr = obj.videoRenderer || obj.compactVideoRenderer || obj.gridVideoRenderer;
    if (vr && vr.videoId) {
      const videoId = String(vr.videoId).trim();
      if (/^[\w-]{11}$/.test(videoId)) {
        const title = runsText(vr.title) || videoId;
        let channelId = "";
        let channelTitle = "";
        try {
          const owner =
            (vr.ownerText && vr.ownerText.runs && vr.ownerText.runs[0]) ||
            (vr.shortBylineText && vr.shortBylineText.runs && vr.shortBylineText.runs[0]) ||
            null;
          if (owner) {
            channelTitle = owner.text || "";
            const ep =
              owner.navigationEndpoint ||
              (vr.ownerText &&
                vr.ownerText.runs &&
                vr.ownerText.runs[0] &&
                vr.ownerText.runs[0].navigationEndpoint);
            const browse =
              (ep && ep.browseEndpoint && ep.browseEndpoint.browseId) ||
              (vr.ownerEndpoint &&
                vr.ownerEndpoint.browseEndpoint &&
                vr.ownerEndpoint.browseEndpoint.browseId) ||
              "";
            if (typeof browse === "string" && browse.startsWith("UC")) channelId = browse;
            const url =
              (ep &&
                ep.commandMetadata &&
                ep.commandMetadata.webCommandMetadata &&
                ep.commandMetadata.webCommandMetadata.url) ||
              "";
            if (!channelId && url) {
              const m = String(url).match(/\/channel\/(UC[\w-]{22})/);
              if (m) channelId = m[1];
            }
          }
        } catch (_) {}

        const overlayDur = durationFromOverlays(vr.thumbnailOverlays);
        const len =
          (vr.lengthText && runsText(vr.lengthText)) ||
          overlayDur.text ||
          "";
        let durationSeconds =
          parseDurationText(len) ||
          overlayDur.seconds ||
          digDurationInObject(vr.lengthText, 0) ||
          0;
        // accessibility label often "12 minutes, 34 seconds"
        if (!durationSeconds && vr.lengthText && vr.lengthText.accessibility) {
          durationSeconds = parseDurationText(
            runsText(vr.lengthText.accessibility.accessibilityData) ||
              (vr.lengthText.accessibility.accessibilityData &&
                vr.lengthText.accessibility.accessibilityData.label) ||
              ""
          );
        }
        if (!durationSeconds && vr.title && vr.title.accessibility) {
          const acc =
            (vr.title.accessibility.accessibilityData &&
              vr.title.accessibility.accessibilityData.label) ||
            "";
          // "... 12 minutes, 34 seconds ..."
          durationSeconds = parseDurationText(acc);
        }

        const percentWatched = extractWatchProgress(vr, 0);

        const isShort =
          !!(vr.navigationEndpoint && vr.navigationEndpoint.reelWatchEndpoint) ||
          /^shorts?$/i.test(String(len || "").trim()) ||
          ((durationSeconds === 0 || durationSeconds <= 180) &&
            /reelWatchEndpoint|\/shorts\//i.test(JSON.stringify(vr.navigationEndpoint || {})));

        const isLive =
          (vr.badges || []).some((b) =>
            /live/i.test(
              runsText(
                (b && b.metadataBadgeRenderer && b.metadataBadgeRenderer.label) || ""
              )
            )
          ) ||
          (vr.thumbnailOverlays || []).some((o) => {
            const style =
              o &&
              o.thumbnailOverlayTimeStatusRenderer &&
              o.thumbnailOverlayTimeStatusRenderer.style;
            return style === "LIVE";
          });

        out.push({
          videoId,
          title: title.trim(),
          channelId,
          channelTitle: (channelTitle || "").trim(),
          durationSeconds,
          durationText: len || "",
          percentWatched: percentWatched,
          thumbnail: thumbnailFromRenderer(vr, videoId),
          sectionLabel: nextSection || sectionDate || "",
          isShort: !!isShort,
          isLive: !!isLive,
          url: "https://www.youtube.com/watch?v=" + videoId,
        });
      }
    }

    // Newer lockup / rich item shapes (history feed often uses these)
    if (obj.lockupViewModel) {
      try {
        const lvm = obj.lockupViewModel;
        const contentId = lvm.contentId || "";
        if (/^[\w-]{11}$/.test(contentId)) {
          const meta =
            (lvm.metadata && lvm.metadata.lockupMetadataViewModel) ||
            lvm.metadata ||
            {};
          let title =
            runsText(meta.title) ||
            runsText(lvm.metadata && lvm.metadata.title) ||
            contentId;
          if (!title || title === contentId) {
            try {
              const rows =
                meta.contentMetadata &&
                meta.contentMetadata.metadataRows;
              // title often separate; keep contentId fallback
            } catch (_) {}
          }
          let channelTitle = "";
          let channelId = "";
          try {
            const rows =
              (meta.contentMetadata && meta.contentMetadata.metadataRows) ||
              (meta.metadata && meta.metadata.metadataRows) ||
              [];
            if (Array.isArray(rows) && rows[0]) {
              const parts =
                rows[0].metadataParts ||
                rows[0].metadataPartGroups ||
                [];
              const first = Array.isArray(parts) ? parts[0] : null;
              const textSrc =
                (first && first.text) ||
                (first && first.avatarViewModel) ||
                first;
              channelTitle = runsText(textSrc) || "";
            }
          } catch (_) {}
          try {
            channelId = extractLockupChannelId(lvm, meta);
          } catch (_) {}

          // Duration badges on lockup image overlays (several YT layout variants)
          let durationSeconds = 0;
          let durationText = "";
          try {
            const img = lvm.contentImage || lvm.image || {};
            const primary =
              (img.collectionThumbnailViewModel &&
                img.collectionThumbnailViewModel.primaryThumbnail) ||
              img;
            const tvm =
              (primary && primary.thumbnailViewModel) ||
              (img && img.thumbnailViewModel) ||
              primary ||
              {};
            const overlays =
              tvm.overlays ||
              (img.thumbnailViewModel && img.thumbnailViewModel.overlays) ||
              img.overlays ||
              [];
            for (const ov of overlays) {
              if (!ov || typeof ov !== "object") continue;
              // Classic time status
              if (ov.thumbnailOverlayTimeStatusRenderer) {
                const t = runsText(ov.thumbnailOverlayTimeStatusRenderer.text);
                const sec = parseDurationText(t);
                if (sec > 0) {
                  durationSeconds = sec;
                  durationText = t;
                  break;
                }
              }
              const badge =
                ov.thumbnailOverlayBadgeViewModel ||
                ov.thumbnailBadgesViewModel ||
                ov.thumbnailBadgeViewModel ||
                null;
              if (!badge) continue;
              const badges =
                badge.thumbnailBadges ||
                badge.badges ||
                (badge.thumbnailBadgeViewModel ? [badge] : [badge]);
              for (const b of Array.isArray(badges) ? badges : [badges]) {
                const tvmBadge =
                  (b && b.thumbnailBadgeViewModel) ||
                  (b && b.badgeViewModel) ||
                  b;
                const t =
                  runsText(
                    tvmBadge &&
                      (tvmBadge.text || tvmBadge.badgeText || tvmBadge.label)
                  ) ||
                  (typeof (tvmBadge && tvmBadge.text) === "string"
                    ? tvmBadge.text
                    : "") ||
                  "";
                const sec = parseDurationText(t) || digDurationInObject(b, 0);
                if (sec > 0) {
                  durationSeconds = sec;
                  durationText = t;
                  break;
                }
              }
              if (durationSeconds) break;
            }
            if (!durationSeconds) {
              // Only dig image/badge subtrees — never whole lockup (avoids "1 minute ago")
              durationSeconds =
                digDurationInObject(img, 0) || digDurationInObject(tvm, 0);
            }
          } catch (_) {}

          const percentWatched = extractWatchProgress(lvm, 0);

          let thumbnail = "";
          try {
            const sources =
              (lvm.contentImage &&
                lvm.contentImage.thumbnailViewModel &&
                lvm.contentImage.thumbnailViewModel.image &&
                lvm.contentImage.thumbnailViewModel.image.sources) ||
              (lvm.contentImage &&
                lvm.contentImage.collectionThumbnailViewModel &&
                lvm.contentImage.collectionThumbnailViewModel.primaryThumbnail &&
                lvm.contentImage.collectionThumbnailViewModel.primaryThumbnail
                  .thumbnailViewModel &&
                lvm.contentImage.collectionThumbnailViewModel.primaryThumbnail
                  .thumbnailViewModel.image &&
                lvm.contentImage.collectionThumbnailViewModel.primaryThumbnail
                  .thumbnailViewModel.image.sources) ||
              (lvm.contentImage && lvm.contentImage.sources) ||
              [];
            if (Array.isArray(sources) && sources[0] && sources[0].url) {
              thumbnail = sources[0].url;
            }
          } catch (_) {}
          if (!thumbnail) {
            thumbnail = "https://i.ytimg.com/vi/" + contentId + "/hqdefault.jpg";
          }

          const lvmSlice = JSON.stringify(lvm).slice(0, 3000);
          const isShort =
            !!(
              lvm.rendererContext &&
              lvm.rendererContext.commandContext &&
              /reelWatchEndpoint|\/shorts\//i.test(
                JSON.stringify(lvm.rendererContext.commandContext)
              )
            ) ||
            /^shorts?$/i.test(String(durationText || "").trim()) ||
            ((durationSeconds === 0 || durationSeconds <= 180) &&
              /shortsLockupViewModel|reelWatchEndpoint|\/shorts\//i.test(lvmSlice));

          out.push({
            videoId: contentId,
            title: String(title || contentId).trim(),
            channelId,
            channelTitle: (channelTitle || "").trim(),
            durationSeconds,
            durationText,
            percentWatched: percentWatched,
            thumbnail,
            sectionLabel: nextSection || sectionDate || "",
            isShort: !!isShort,
            isLive: false,
            isLiveNow: false,
            url: isShort
              ? "https://www.youtube.com/shorts/" + contentId
              : "https://www.youtube.com/watch?v=" + contentId,
          });
        }
      } catch (_) {}
    }

    if (obj.shortsLockupViewModel) {
      try {
        const slvm = obj.shortsLockupViewModel;
        const vid =
          (slvm.onTap &&
            slvm.onTap.innertubeCommand &&
            slvm.onTap.innertubeCommand.reelWatchEndpoint &&
            slvm.onTap.innertubeCommand.reelWatchEndpoint.videoId) ||
          (slvm.entityId && String(slvm.entityId).replace(/^shorts-shelf-item-/, "")) ||
          "";
        if (/^[\w-]{11}$/.test(vid)) {
          const title =
            runsText(slvm.overlayMetadata && slvm.overlayMetadata.primaryText) ||
            slvm.accessibilityText ||
            vid;
          out.push({
            videoId: vid,
            title: String(title || vid).trim(),
            channelId: "",
            channelTitle: "",
            durationSeconds: 0,
            durationText: "SHORTS",
            percentWatched: extractWatchProgress(slvm, 0),
            thumbnail: "https://i.ytimg.com/vi/" + vid + "/hqdefault.jpg",
            sectionLabel: nextSection || sectionDate || "",
            isShort: true,
            isLive: false,
            isLiveNow: false,
            url: "https://www.youtube.com/shorts/" + vid,
          });
        }
      } catch (_) {}
    }

    for (const k of Object.keys(obj)) {
      if (k === "videoRenderer" || k === "compactVideoRenderer" || k === "gridVideoRenderer") {
        continue;
      }
      walkCollect(obj[k], out, nextSection);
    }
  }

  function findContinuationToken(obj, found) {
    if (!obj || typeof obj !== "object" || found.token) return;
    if (Array.isArray(obj)) {
      for (const item of obj) findContinuationToken(item, found);
      return;
    }
    if (obj.continuationItemRenderer) {
      try {
        const c =
          obj.continuationItemRenderer.continuationEndpoint &&
          obj.continuationItemRenderer.continuationEndpoint.continuationCommand &&
          obj.continuationItemRenderer.continuationEndpoint.continuationCommand.token;
        if (c) found.token = c;
      } catch (_) {}
      try {
        const c2 =
          obj.continuationItemRenderer.continuationEndpoint &&
          obj.continuationItemRenderer.continuationEndpoint.command &&
          obj.continuationItemRenderer.continuationEndpoint.command.token;
        if (c2) found.token = c2;
      } catch (_) {}
    }
    if (obj.continuationCommand && obj.continuationCommand.token) {
      found.token = obj.continuationCommand.token;
    }
    for (const k of Object.keys(obj)) {
      if (found.token) return;
      findContinuationToken(obj[k], found);
    }
  }

  /**
   * Map YouTube history section labels to approximate timestamps.
   * Returns ms epoch, or null if unparseable (kept with unknown date).
   */
  function sectionLabelToMs(label, nowMs) {
    const raw = String(label || "").trim();
    if (!raw) return null;
    const lower = raw.toLowerCase();
    const startOfDay = (d) => {
      const x = new Date(d);
      x.setHours(0, 0, 0, 0);
      return x.getTime();
    };
    const now = nowMs || Date.now();

    if (/^today$|^今日$|^本日$/i.test(raw) || lower === "today") {
      return startOfDay(now);
    }
    if (/^yesterday$|^昨日$/i.test(raw) || lower === "yesterday") {
      return startOfDay(now - 86400000);
    }

    // "Monday" / "Mon", "Tuesday" / "Tue", ... (last occurrence)
    const days = [
      "sunday",
      "monday",
      "tuesday",
      "wednesday",
      "thursday",
      "friday",
      "saturday",
    ];
    const dayShort = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
    let di = days.indexOf(lower);
    if (di < 0) di = dayShort.indexOf(lower.slice(0, 3));
    if (di >= 0) {
      const d = new Date(now);
      const cur = d.getDay();
      let diff = (cur - di + 7) % 7;
      if (diff === 0) diff = 7; // previous week if same weekday
      return startOfDay(now - diff * 86400000);
    }

    // Absolute-ish dates: "Mar 15", "March 15, 2026", "15 Mar 2026", "2026/03/15"
    const parsed = Date.parse(raw);
    if (!Number.isNaN(parsed)) return startOfDay(parsed);

    // Japanese: 3月15日 / 2026年3月15日
    const jm = raw.match(/(?:(\d{4})\s*年\s*)?(\d{1,2})\s*月\s*(\d{1,2})\s*日/);
    if (jm) {
      const y = jm[1] ? parseInt(jm[1], 10) : new Date(now).getFullYear();
      const mo = parseInt(jm[2], 10) - 1;
      const day = parseInt(jm[3], 10);
      const d = new Date(y, mo, day);
      if (!Number.isNaN(d.getTime())) {
        // If date is in the future (no year, month not yet this year), assume previous year
        if (!jm[1] && d.getTime() > now + 86400000) {
          d.setFullYear(d.getFullYear() - 1);
        }
        return startOfDay(d.getTime());
      }
    }

    return null;
  }

  function dedupeVideos(list) {
    const seen = new Set();
    const out = [];
    for (const v of list) {
      if (!v || !v.videoId || seen.has(v.videoId)) continue;
      seen.add(v.videoId);
      out.push(v);
    }
    return out;
  }

  /**
   * Ask YouTube for one signed-in account without changing the active tab.
   * authuser is the Google account index (0 is the browser default).
   */
  function historyRequestParts(authUser) {
    const index =
      typeof authUserIndex === "function" ? authUserIndex(authUser) : null;
    const url = new URL("https://www.youtube.com/feed/history");
    const headers = {
      Accept: "text/html,application/xhtml+xml",
      "Accept-Language": "en-US,en;q=0.9,ja;q=0.8",
    };
    if (index != null) {
      url.searchParams.set("authuser", String(index));
      headers["X-Goog-AuthUser"] = String(index);
      headers["X-YouTube-AuthUser"] = String(index);
    }
    return { url: url.toString(), headers, authUser: index };
  }

  async function fetchHistoryHtml(authUser) {
    const parts = historyRequestParts(authUser);
    const r = await fetch(parts.url, {
      credentials: "include",
      headers: parts.headers,
      cache: "no-store",
    });
    if (!r.ok) {
      throw new Error("history_http_" + r.status);
    }
    const html = await r.text();
    return html;
  }

  async function browseHistoryContinuation(apiKey, client, token, authUser) {
    const index =
      typeof authUserIndex === "function" ? authUserIndex(authUser) : null;
    let url =
      "https://www.youtube.com/youtubei/v1/browse?key=" +
      encodeURIComponent(apiKey) +
      "&prettyPrint=false";
    if (index != null) url += "&authuser=" + encodeURIComponent(String(index));
    const body = {
      context: {
        client: {
          clientName: (client && client.clientName) || "WEB",
          clientVersion: (client && client.clientVersion) || "2.20240101.00.00",
          hl: (client && client.hl) || "en",
          gl: (client && client.gl) || "US",
        },
      },
      continuation: token,
    };
    const headers = {
      "Content-Type": "application/json",
      "X-YouTube-Client-Name": "1",
      "X-YouTube-Client-Version": body.context.client.clientVersion,
    };
    if (index != null) {
      headers["X-Goog-AuthUser"] = String(index);
      headers["X-YouTube-AuthUser"] = String(index);
    }
    const r = await fetch(url, {
      method: "POST",
      credentials: "include",
      headers,
      body: JSON.stringify(body),
      cache: "no-store",
    });
    if (!r.ok) throw new Error("innertube_http_" + r.status);
    return r.json();
  }

  function detailsFromPlayerJson(j) {
    if (!j || typeof j !== "object") return null;
    const lf = getLangFilter();
    if (lf && typeof lf.extractSpokenSignalsFromPlayer === "function") {
      const sig = lf.extractSpokenSignalsFromPlayer(j);
      if (!(sig.durationSeconds > 0) && !sig.title && !sig.channelId) return null;
      const cls = lf.classifyVideoLanguage(sig);
      return {
        durationSeconds: sig.durationSeconds,
        title: sig.title,
        channelId: sig.channelId,
        channelTitle: sig.channelTitle,
        description: sig.description,
        category: sig.category,
        originalAudioLanguage: sig.originalAudioLanguage,
        defaultAudioLanguage: sig.defaultAudioLanguage,
        asrLanguage: sig.asrLanguage,
        captionLanguages: sig.captionLanguages,
        isLiveNow: sig.isLiveNow,
        isLive: sig.isLiveNow,
        isLiveContent: sig.isLiveContent,
        isShort: sig.isShort,
        language: cls.language,
        languageConfidence: cls.confidence,
        languageReason: cls.reason,
      };
    }

    // Minimal fallback when ImmersionLangFilter is absent (bare test VMs)
    const details = j.videoDetails || {};
    const micro =
      (j.microformat && j.microformat.playerMicroformatRenderer) || {};
    const length =
      parseInt(details.lengthSeconds, 10) ||
      parseInt(micro.lengthSeconds, 10) ||
      0;
    const isLiveNow =
      details.isLive === true ||
      details.isLive === "true" ||
      Boolean(micro.liveBroadcastDetails && micro.liveBroadcastDetails.isLiveNow === true);
    const defaultAudioLanguage = normalizeLangCode(
      details.defaultAudioLanguage || micro.audioLanguage || ""
    );
    let asrLanguage = "";
    try {
      const tracks =
        (j.captions &&
          j.captions.playerCaptionsTracklistRenderer &&
          j.captions.playerCaptionsTracklistRenderer.captionTracks) ||
        [];
      for (const t of tracks) {
        if (t && (t.kind === "asr" || (t.vssId && String(t.vssId).startsWith("a.")))) {
          const code = normalizeLangCode(t.languageCode || t.vssId);
          if (code) {
            asrLanguage = code;
            break;
          }
        }
      }
    } catch (_) {}
    const spoken = defaultAudioLanguage || asrLanguage || "";
    const language = spoken || (hasJapaneseScript(details.title || "") ? "ja" : "");
    if (!(length > 0) && !details.title && !details.channelId) return null;
    return {
      durationSeconds: length > 0 ? length : 0,
      title: details.title || "",
      channelId: details.channelId || "",
      channelTitle: details.author || "",
      description: String(details.shortDescription || "").slice(0, 1200),
      category: micro.category ? String(micro.category) : "",
      originalAudioLanguage: "",
      defaultAudioLanguage,
      asrLanguage,
      captionLanguages: [],
      isLiveNow,
      isLive: isLiveNow,
      isLiveContent: details.isLiveContent === true || details.isLiveContent === "true",
      isShort: details.isShort === true,
      language,
      languageConfidence: spoken ? (spoken === "ja" ? "high" : "non_ja") : language === "ja" ? "medium" : "unknown",
      languageReason: spoken ? "audio:" + spoken : language === "ja" ? "title:kana" : "unknown",
    };
  }

  /**
   * Resolve true media length via Innertube player (fixes missing history durations
   * that previously fell back to a fake 60s → 1 minute logs).
   */
  async function fetchPlayerDetails(videoId, apiKey, client) {
    const id = String(videoId || "").trim();
    if (!id || !apiKey) return null;
    const url =
      "https://www.youtube.com/youtubei/v1/player?key=" +
      encodeURIComponent(apiKey) +
      "&prettyPrint=false";
    const clientVersion =
      (client && client.clientVersion) || "2.20240101.00.00";
    const body = {
      context: {
        client: {
          clientName: (client && client.clientName) || "WEB",
          clientVersion,
          hl: (client && client.hl) || "en",
          gl: (client && client.gl) || "US",
        },
      },
      videoId: id,
      contentCheckOk: true,
      racyCheckOk: true,
    };
    try {
      const r = await fetch(url, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-YouTube-Client-Name": "1",
          "X-YouTube-Client-Version": clientVersion,
          Origin: "https://www.youtube.com",
          Referer: "https://www.youtube.com/",
        },
        body: JSON.stringify(body),
        cache: "no-store",
      });
      if (!r.ok) return null;
      const j = await r.json();
      return detailsFromPlayerJson(j);
    } catch (_) {
      return null;
    }
  }

  /**
   * Fallback when Innertube player omits lengthSeconds: scrape watch page
   * ytInitialPlayerResponse / lengthSeconds (uses signed-in cookies).
   */
  async function fetchDurationFromWatchPage(videoId) {
    const id = String(videoId || "").trim();
    if (!id) return null;
    try {
      const r = await fetch(
        "https://www.youtube.com/watch?v=" + encodeURIComponent(id) + "&bpctr=9999999999&has_verified=1",
        {
          credentials: "include",
          headers: {
            Accept: "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.9,ja;q=0.8",
          },
          cache: "no-store",
        }
      );
      if (!r.ok) return null;
      const html = await r.text();
      const player = extractJsonAssignment(html, "ytInitialPlayerResponse");
      const fromPlayer = detailsFromPlayerJson(player);
      if (fromPlayer && fromPlayer.durationSeconds > 0) return fromPlayer;

      let length = 0;
      const ls = html.match(/"lengthSeconds":\s*"(\d+)"/);
      if (ls) length = parseInt(ls[1], 10) || 0;
      if (!(length > 0)) {
        const ms = html.match(/"approxDurationMs":\s*"(\d+)"/);
        if (ms) length = Math.round(parseInt(ms[1], 10) / 1000) || 0;
      }
      if (!(length > 0)) return fromPlayer;

      let title = (fromPlayer && fromPlayer.title) || "";
      let channelId = (fromPlayer && fromPlayer.channelId) || "";
      let channelTitle = (fromPlayer && fromPlayer.channelTitle) || "";
      if (!title) {
        const tm = html.match(/"title":\s*"((?:\\.|[^"\\])*)"/);
        if (tm) {
          try {
            title = JSON.parse('"' + tm[1] + '"');
          } catch (_) {
            title = tm[1];
          }
        }
      }
      if (!channelId) {
        const cm = html.match(/"channelId":\s*"(UC[\w-]{22})"/);
        if (cm) channelId = cm[1];
      }
      if (!channelTitle) {
        const am = html.match(/"ownerChannelName":\s*"((?:\\.|[^"\\])*)"/);
        if (am) {
          try {
            channelTitle = JSON.parse('"' + am[1] + '"');
          } catch (_) {
            channelTitle = am[1];
          }
        }
      }
      const base = Object.assign(
        {
          durationSeconds: length,
          title: title || "",
          channelId: channelId || "",
          channelTitle: channelTitle || "",
          description: (fromPlayer && fromPlayer.description) || "",
          category: (fromPlayer && fromPlayer.category) || "",
          originalAudioLanguage: (fromPlayer && fromPlayer.originalAudioLanguage) || "",
          defaultAudioLanguage: (fromPlayer && fromPlayer.defaultAudioLanguage) || "",
          asrLanguage: (fromPlayer && fromPlayer.asrLanguage) || "",
          isLiveNow: !!(fromPlayer && fromPlayer.isLiveNow),
          isLive: !!(fromPlayer && fromPlayer.isLiveNow),
          isLiveContent: !!(fromPlayer && fromPlayer.isLiveContent),
          isShort: !!(fromPlayer && fromPlayer.isShort),
        },
        {}
      );
      const lf = getLangFilter();
      if (lf && typeof lf.classifyVideoLanguage === "function") {
        const cls = lf.classifyVideoLanguage(base);
        base.language = cls.language;
        base.languageConfidence = cls.confidence;
        base.languageReason = cls.reason;
      } else {
        base.language =
          (fromPlayer && fromPlayer.language) || (hasJapaneseScript(title) ? "ja" : "");
        base.languageConfidence = (fromPlayer && fromPlayer.languageConfidence) || "";
        base.languageReason = (fromPlayer && fromPlayer.languageReason) || "";
      }
      return base;
    } catch (_) {
      return null;
    }
  }

  function normalizeLangCode(code) {
    const lf = getLangFilter();
    if (lf && typeof lf.normalizeLang === "function") return lf.normalizeLang(code);
    if (!code) return "";
    let c = String(code).trim().toLowerCase().replace(/_/g, "-");
    if (c === "jp") c = "ja";
    return c.split("-")[0] || "";
  }

  async function loadVideoMetaCache() {
    try {
      const data = await storageGet({ [VIDEO_META_CACHE_KEY]: {} });
      const raw = data[VIDEO_META_CACHE_KEY] || {};
      const now = Date.now();
      const out = {};
      for (const id of Object.keys(raw)) {
        const e = raw[id];
        if (!e || typeof e !== "object") continue;
        // Cache schema migration: invalidate pre-v2 poisoned entries
        if (e.v !== VIDEO_META_CACHE_VERSION) continue;
        if (e.at && now - Number(e.at) > VIDEO_META_CACHE_TTL_MS) continue;
        out[id] = e;
      }
      return out;
    } catch (_) {
      return {};
    }
  }

  async function saveVideoMetaCache(cache) {
    try {
      const keys = Object.keys(cache || {});
      if (keys.length > VIDEO_META_CACHE_MAX) {
        keys
          .sort((a, b) => (Number(cache[a].at) || 0) - (Number(cache[b].at) || 0))
          .slice(0, keys.length - VIDEO_META_CACHE_MAX)
          .forEach((k) => delete cache[k]);
      }
      await storageSet({ [VIDEO_META_CACHE_KEY]: cache });
    } catch (_) {}
  }

  function applyMetaCacheToVideo(v, cache) {
    if (!v || !v.videoId || !cache) return false;
    const e = cache[v.videoId];
    if (!e || e.v !== VIDEO_META_CACHE_VERSION) return false;
    let used = false;
    if (!(Number(v.durationSeconds) > 0) && Number(e.durationSeconds) > 0) {
      v.durationSeconds = Number(e.durationSeconds);
      v.durationEnriched = true;
      used = true;
    }
    if (e.originalAudioLanguage && !v.originalAudioLanguage) {
      v.originalAudioLanguage = normalizeLangCode(e.originalAudioLanguage);
      used = true;
    }
    if (e.defaultAudioLanguage && !v.defaultAudioLanguage) {
      v.defaultAudioLanguage = normalizeLangCode(e.defaultAudioLanguage);
      used = true;
    }
    if (e.asrLanguage && !v.asrLanguage) {
      v.asrLanguage = normalizeLangCode(e.asrLanguage);
      used = true;
    }
    if (e.language && !normalizeLangCode(v.language)) {
      v.language = normalizeLangCode(e.language);
      used = true;
    }
    if (e.languageConfidence && !v.languageConfidence) {
      v.languageConfidence = String(e.languageConfidence);
    }
    if (e.languageReason && !v.languageReason) {
      v.languageReason = String(e.languageReason);
    }
    if (e.category && !v.category) v.category = String(e.category);
    if (e.description && !v.description) v.description = String(e.description);
    if (typeof e.isLiveNow === "boolean") {
      v.isLiveNow = e.isLiveNow;
      v.isLive = e.isLiveNow;
    }
    if (typeof e.isLiveContent === "boolean") v.isLiveContent = e.isLiveContent;
    if (e.isShort === true) v.isShort = true;
    if (e.title && (!v.title || v.title === v.videoId)) v.title = e.title;
    if (
      e.channelId &&
      (!v.channelId ||
        (/^UC[\w-]{22}$/.test(String(e.channelId)) &&
          !/^UC[\w-]{22}$/.test(String(v.channelId))))
    ) {
      v.channelId = e.channelId;
    }
    if (e.channelTitle && !v.channelTitle) v.channelTitle = e.channelTitle;
    v.metaEnriched = true;
    return used || Boolean(e.languageConfidence || e.category || e.channelId);
  }

  function writeMetaCacheEntry(cache, videoId, d) {
    if (!cache || !videoId || !d) return;
    const prev =
      cache[videoId] && cache[videoId].v === VIDEO_META_CACHE_VERSION
        ? cache[videoId]
        : {};
    cache[videoId] = {
      v: VIDEO_META_CACHE_VERSION,
      durationSeconds:
        Number(d.durationSeconds) > 0
          ? Number(d.durationSeconds)
          : Number(prev.durationSeconds) || 0,
      language: normalizeLangCode(d.language) || prev.language || "",
      languageConfidence: d.languageConfidence || prev.languageConfidence || "",
      languageReason: d.languageReason || prev.languageReason || "",
      originalAudioLanguage:
        normalizeLangCode(d.originalAudioLanguage) || prev.originalAudioLanguage || "",
      defaultAudioLanguage:
        normalizeLangCode(d.defaultAudioLanguage) || prev.defaultAudioLanguage || "",
      asrLanguage: normalizeLangCode(d.asrLanguage) || prev.asrLanguage || "",
      category: d.category || prev.category || "",
      description: (d.description || prev.description || "").slice(0, 600),
      isLiveNow: typeof d.isLiveNow === "boolean" ? d.isLiveNow : !!prev.isLiveNow,
      isLiveContent:
        typeof d.isLiveContent === "boolean" ? d.isLiveContent : !!prev.isLiveContent,
      isShort: typeof d.isShort === "boolean" ? d.isShort : !!prev.isShort,
      title: d.title || prev.title || "",
      channelId: d.channelId || prev.channelId || "",
      channelTitle: d.channelTitle || prev.channelTitle || "",
      at: Date.now(),
    };
  }

  /**
   * @param {{ allowWatchPage?: boolean }} opts
   */
  async function resolveVideoDetails(videoId, apiKey, client, opts) {
    const allowWatchPage = !opts || opts.allowWatchPage !== false;
    let d = null;
    if (apiKey) {
      d = await fetchPlayerDetails(videoId, apiKey, client);
      // Player with duration is enough; language may still be empty
      if (d && d.durationSeconds > 0) return d;
    }
    if (!allowWatchPage) return d;
    const page = await fetchDurationFromWatchPage(videoId);
    if (page && page.durationSeconds > 0) {
      if (d) {
        return {
          durationSeconds: page.durationSeconds,
          title: page.title || d.title || "",
          channelId: page.channelId || d.channelId || "",
          channelTitle: page.channelTitle || d.channelTitle || "",
          description: page.description || d.description || "",
          category: page.category || d.category || "",
          originalAudioLanguage: page.originalAudioLanguage || d.originalAudioLanguage || "",
          defaultAudioLanguage: page.defaultAudioLanguage || d.defaultAudioLanguage || "",
          asrLanguage: page.asrLanguage || d.asrLanguage || "",
          isLiveNow: !!(page.isLiveNow || d.isLiveNow),
          isLive: !!(page.isLiveNow || d.isLiveNow),
          isLiveContent: !!(page.isLiveContent || d.isLiveContent),
          isShort: !!(page.isShort || d.isShort),
          language: page.language || d.language || "",
          languageConfidence: page.languageConfidence || d.languageConfidence || "",
          languageReason: page.languageReason || d.languageReason || "",
        };
      }
      return page;
    }
    return d || page;
  }

  function videoNeedsEnrich(v, preferJa, opts) {
    const lf = getLangFilter();
    if (lf && typeof lf.needsLanguageEnrichment === "function") {
      return lf.needsLanguageEnrichment(
        v,
        Object.assign({}, opts || {}, { preferJapanese: preferJa })
      );
    }
    if (!v || !v.videoId) return false;
    if (!(Number(v.durationSeconds) > 0)) return true;
    if (!preferJa) return false;
    if (v.metaEnriched) return false;
    const lang = normalizeLangCode(v.language);
    if (lang === "ja" || lang === "en" || (lang && lang !== "ja")) return false;
    return true;
  }

  function applyDetailsToVideo(v, d) {
    if (!v || !d) return { filled: false, language: false };
    let filled = false;
    let language = false;
    if (d.durationSeconds > 0 && !(Number(v.durationSeconds) > 0)) {
      v.durationSeconds = d.durationSeconds;
      v.durationText = v.durationText || "";
      v.durationEnriched = true;
      filled = true;
    }
    if (d.title && (!v.title || v.title === v.videoId)) v.title = d.title;
    if (d.channelId && (!v.channelId || !/^UC[\w-]{22}$/.test(v.channelId))) {
      v.channelId = d.channelId;
    }
    if (d.channelTitle && !v.channelTitle) v.channelTitle = d.channelTitle;
    if (d.description && !v.description) v.description = d.description;
    if (d.category) v.category = d.category;
    if (d.originalAudioLanguage) {
      v.originalAudioLanguage = normalizeLangCode(d.originalAudioLanguage);
    }
    if (d.defaultAudioLanguage) {
      v.defaultAudioLanguage = normalizeLangCode(d.defaultAudioLanguage);
    }
    if (d.asrLanguage) {
      v.asrLanguage = normalizeLangCode(d.asrLanguage);
    }
    if (d.language) {
      const next = normalizeLangCode(d.language);
      if (next) {
        v.language = next;
        language = true;
      }
    }
    if (d.languageConfidence) v.languageConfidence = d.languageConfidence;
    if (d.languageReason) v.languageReason = d.languageReason;
    if (typeof d.isLiveNow === "boolean") {
      v.isLiveNow = d.isLiveNow;
      v.isLive = d.isLiveNow;
    }
    if (typeof d.isLiveContent === "boolean") v.isLiveContent = d.isLiveContent;
    if (d.isShort === true) v.isShort = true;
    v.metaEnriched = true;
    if (!v.thumbnail) {
      v.thumbnail = "https://i.ytimg.com/vi/" + v.videoId + "/hqdefault.jpg";
    }
    return { filled, language };
  }

  /**
   * Fast enrich: local v2 meta cache → prioritized Innertube player (parallel, up to 100)
   * → optional watch-page only for still-missing duration.
   */
  async function enrichVideosMissingDuration(videos, apiKey, client, maxFetch, opts) {
    const preferJa = !opts || opts.preferJapanese !== false;
    const playerLimit = Math.max(0, Math.min(100, Number(maxFetch) || 40));
    const watchPageLimit = Math.max(
      0,
      Math.min(20, Number(opts && opts.watchPageLimit) || 12)
    );
    const cache = await loadVideoMetaCache();
    let cacheHits = 0;
    for (const v of videos) {
      if (applyMetaCacheToVideo(v, cache)) cacheHits++;
    }

    const need = videos.filter((v) => videoNeedsEnrich(v, preferJa, opts));
    // Prioritize kana, trusted/allowlisted channels, pure-CJK, and known high progress
    // before unknown Latin titles so English history never starves JP enrichment.
    const lf = getLangFilter();
    if (need.length > 1 && lf && typeof lf.enrichmentPriority === "function") {
      const indexed = need.map((v, idx) => ({
        v,
        idx,
        prio: lf.enrichmentPriority(v, opts),
      }));
      indexed.sort((a, b) => (b.prio - a.prio) || (a.idx - b.idx));
      for (let i = 0; i < indexed.length; i++) need[i] = indexed[i].v;
    }

    let attempted = 0;
    let filled = 0;
    let languages = 0;
    let watchPages = 0;

    async function runPool(list, limit, concurrency, allowWatchPage) {
      let i = 0;
      let n = 0;
      async function worker() {
        while (i < list.length && n < limit) {
          const idx = i++;
          const v = list[idx];
          if (!v) continue;
          n++;
          attempted++;
          const d = await resolveVideoDetails(v.videoId, apiKey, client, {
            allowWatchPage,
          });
          if (allowWatchPage) watchPages++;
          if (!d) continue;
          const r = applyDetailsToVideo(v, d);
          if (r.filled) filled++;
          if (r.language) languages++;
          writeMetaCacheEntry(cache, v.videoId, v);
        }
      }
      if (!list.length || limit <= 0) return;
      const workers = [];
      const c = Math.max(1, Math.min(concurrency, list.length));
      for (let w = 0; w < c; w++) workers.push(worker());
      await Promise.all(workers);
    }

    // Phase 1: player only (fast JSON), high concurrency
    if (need.length) {
      await runPool(need, playerLimit, 6, false);
    }

    // Phase 2: watch-page only where duration still missing (expensive HTML)
    const stillNeedDuration = videos.filter(
      (v) => v && v.videoId && !(Number(v.durationSeconds) > 0)
    );
    if (stillNeedDuration.length && watchPageLimit > 0) {
      await runPool(stillNeedDuration, watchPageLimit, 3, true);
    }

    await saveVideoMetaCache(cache);

    return {
      fetched: attempted,
      filled,
      languages,
      cacheHits,
      watchPages,
      remaining: videos.filter((v) => v && !(Number(v.durationSeconds) > 0)).length,
    };
  }

  function looksLoggedOut(html, initialData) {
    const h = String(html || "");
    if (/feed\/history/.test(h) && /Sign in to see your history|履歴を表示するにはログイン/i.test(h)) {
      // still might have partial data
    }
    if (initialData && typeof initialData === "object") {
      const alerts = JSON.stringify(initialData).slice(0, 5000);
      if (/Sign in to see your history|ログインして履歴/i.test(alerts) && !/"videoId"/.test(JSON.stringify(initialData).slice(0, 2000))) {
        return true;
      }
    }
    // No ytInitialData and consent/sign-in wall
    if (!initialData && /ServiceLogin|accounts\.google\.com\/ServiceLogin/i.test(h)) {
      return true;
    }
    return false;
  }

  function parseLinesToTokens(text) {
    return String(text || "")
      .split(/[\n,]+/)
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function normAccountToken(value) {
    let v = String(value || "").trim();
    if (!v) return "";
    try {
      if (/%[0-9A-Fa-f]{2}/.test(v)) v = decodeURIComponent(v);
    } catch (_) {}
    if (/^uc[\w-]{20,}$/i.test(v)) return v.toLowerCase();
    const fold = (s) =>
      s
        .split("")
        .map((ch) => ("A" <= ch && ch <= "Z" ? ch.toLowerCase() : ch))
        .join("");
    if (v.startsWith("@")) return "@" + fold(v.slice(1));
    if (v.indexOf("/") < 0 && v.indexOf(" ") < 0) return "@" + fold(v);
    return v;
  }

  function accountTokenSet() {
    const parts = Array.prototype.slice.call(arguments);
    const out = new Set();
    for (const p of parts) {
      const t = normAccountToken(p);
      if (!t) continue;
      out.add(t);
      if (t.startsWith("@")) out.add(t.slice(1));
    }
    return out;
  }

  function viewerAllowedLocal(cfg, viewerChannelId, viewerHandle, accountName) {
    const allowed = parseLinesToTokens(cfg && cfg.allowedViewers);
    const channelId = String(viewerChannelId || "").trim();
    const handle = String(viewerHandle || "").trim();
    const name = String(accountName || "").trim();
    if (!allowed.length) {
      return { ok: true, reason: "ok", viewerChannelId: channelId, viewerHandle: handle };
    }
    const account = {
      handle,
      viewerHandle: handle,
      channelId,
      viewerChannelId: channelId,
      name,
    };
    const hasIdentity = !!(channelId || handle || name);
    if (typeof accountMatchesAllow !== "function" || typeof matchedAllowHandle !== "function") {
      const present = accountTokenSet(channelId, handle);
      if (!present.size) {
        return { ok: false, reason: "viewer_unknown", viewerChannelId: "", viewerHandle: "" };
      }
      const allowSet = new Set();
      for (const a of allowed) {
        const t = normAccountToken(a);
        if (!t) continue;
        allowSet.add(t);
        if (t.startsWith("@")) allowSet.add(t.slice(1));
      }
      for (const p of present) {
        if (allowSet.has(p)) {
          return { ok: true, reason: "ok", viewerChannelId: channelId, viewerHandle: handle };
        }
      }
      return { ok: false, reason: "viewer_not_allowlisted", viewerChannelId: "", viewerHandle: "" };
    }
    if (!accountMatchesAllow(account, allowed)) {
      return {
        ok: false,
        reason: hasIdentity ? "viewer_not_allowlisted" : "viewer_unknown",
        viewerChannelId: "",
        viewerHandle: "",
      };
    }
    const stamped = matchedAllowHandle(account, allowed);
    return {
      ok: true,
      reason: "ok",
      viewerChannelId: channelId,
      viewerHandle: stamped || "",
    };
  }

  function channelFilterReason(cfg, channelId, channelTitle) {
    const mode = (cfg && cfg.channelMode) || "all";
    const block = parseLinesToTokens(cfg && cfg.channelBlocklist).map(normAccountToken);
    const allow = parseLinesToTokens(cfg && cfg.channelAllowlist).map(normAccountToken);
    const present = accountTokenSet(channelId, channelTitle && channelTitle.startsWith("@") ? channelTitle : "");
    // Also match bare channel title as weak handle
    if (channelTitle && channelTitle.startsWith("@")) {
      present.add(normAccountToken(channelTitle));
    }
    for (const b of block) {
      if (!b) continue;
      if (present.has(b) || (channelId && b === channelId)) {
        return "channel_blocked";
      }
    }
    if (mode === "allowlist") {
      if (!allow.length) return "channel_allowlist_empty";
      const allowSet = new Set(allow);
      for (const a of allow) {
        if (a.startsWith("@")) allowSet.add(a.slice(1));
      }
      let hit = false;
      for (const p of present) {
        if (allowSet.has(p)) {
          hit = true;
          break;
        }
      }
      if (!hit && channelId && allowSet.has(channelId)) hit = true;
      if (!hit) return "channel_not_allowlisted";
    }
    return null;
  }

  function videoBlockReason(cfg, videoId) {
    const block = parseLinesToTokens(cfg && cfg.videoBlocklist);
    if (block.indexOf(videoId) >= 0) return "video_blocked";
    return null;
  }

  /**
   * Ask the server which video IDs already have a log. Never throws.
   * `ok: false` (+ `error`) when any chunk failed (offline / HTTP error); IDs from failed
   * chunks are still reported as `unknown` so the manual review UI keeps working, but
   * automatic forwarding MUST abort when `ok` is false.
   */
  async function checkServerKnownIds(serverUrl, videoIds, webhookSecret) {
    const ids = Array.isArray(videoIds) ? videoIds : [];
    if (!ids.length) return { ok: true, known: {}, unknown: [] };
    let base;
    try {
      base = validatedServerUrl(serverUrl);
    } catch (e) {
      return {
        ok: false,
        error: String(e && e.message ? e.message : e),
        known: {},
        unknown: ids.slice(),
      };
    }
    let secret = typeof webhookSecret === "string" ? webhookSecret : "";
    if (!secret) {
      try {
        const stored = await storageGet({ webhookSecret: "" });
        secret = String((stored && stored.webhookSecret) || "");
      } catch (_) {}
    }
    // Chunk to stay under API max 500
    const known = {};
    const unknown = [];
    let ok = true;
    let error = "";
    const chunkSize = 400;
    for (let i = 0; i < ids.length; i += chunkSize) {
      const chunk = ids.slice(i, i + chunkSize);
      try {
        const headers = { "Content-Type": "application/json" };
        if (secret) headers["X-Webhook-Secret"] = secret;
        const r = await trackerFetch(base + "/api/youtube/check-ids", {
          method: "POST",
          headers,
          body: JSON.stringify({ video_ids: chunk }),
        });
        if (!r || !r.ok) {
          // Fallback: treat as unknown so user can still try logging
          ok = false;
          error = error || "http_" + (r ? r.status : "error");
          for (const id of chunk) unknown.push(id);
          continue;
        }
        const body = await r.json();
        const k = (body && body.known) || {};
        for (const id of Object.keys(k)) known[id] = k[id];
        const u = (body && body.unknown) || [];
        for (const id of u) unknown.push(id);
        // Any missing from response
        for (const id of chunk) {
          if (!(id in known) && unknown.indexOf(id) < 0) unknown.push(id);
        }
      } catch (e) {
        ok = false;
        error = error || String(e && e.message ? e.message : e) || "network_error";
        for (const id of chunk) unknown.push(id);
      }
    }
    return ok ? { ok: true, known, unknown } : { ok: false, error, known, unknown };
  }

  function decodeMaybe(s) {
    let v = String(s || "");
    try {
      if (/%[0-9A-Fa-f]{2}/.test(v)) v = decodeURIComponent(v);
    } catch (_) {}
    return v;
  }

  function normalizeHandle(raw) {
    let h = decodeMaybe(raw).trim();
    if (!h) return "";
    if (h.startsWith("/@")) h = h.slice(1);
    if (!h.startsWith("@")) h = "@" + h.replace(/^\/+/, "");
    // strip path junk
    h = h.split(/[/?#]/)[0];
    return h.length > 1 ? h : "";
  }

  /**
   * Extract signed-in *viewer* identity from a YouTube HTML document.
   *
   * CRITICAL: history/feed HTML is full of uploader handles (canonicalBaseUrl,
   * userUrl on every video). Never take the first @handle match — that is
   * almost always a video channel (e.g. @osho_taigu), not you.
   *
   * Safe sources only:
   *  - ytcfg CHANNEL_ID / DELEGATED_CHANNEL_ID
   *  - account switcher payloads (activeAccountHeaderRenderer / selected accountItem)
   *  - ytcfg USER_ACCOUNT_NAME (display name). 2026 history HTML has no channel id.
   *    Never use SESSION_INDEX as an authuser, and never use uploader /@ handles.
   */
  function detectViewerFromHistoryHtml(html) {
    const h = String(html || "");
    let channelId =
      extractBetween(h, /"CHANNEL_ID"\s*:\s*"(UC[\w-]{22})"/) ||
      extractBetween(h, /'CHANNEL_ID'\s*:\s*'(UC[\w-]{22})'/) ||
      extractBetween(h, /ytcfg\.set\(\s*["']CHANNEL_ID["']\s*,\s*["'](UC[\w-]{22})["']/) ||
      extractBetween(h, /"DELEGATED_CHANNEL_ID"\s*:\s*"(UC[\w-]{22})"/) ||
      "";

    // Account menu only — never generic "channelId" / "pageId" (those are uploaders)
    if (!channelId) {
      const acct = h.match(
        /"activeAccountHeaderRenderer"\s*:\s*\{[\s\S]{0,1200}?"channelId"\s*:\s*"(UC[\w-]{22})"/
      );
      if (acct) channelId = acct[1];
    }
    if (!channelId) {
      const acct2 = h.match(
        /"accountItem"\s*:\s*\{[\s\S]{0,800}?"channelId"\s*:\s*"(UC[\w-]{22})"[\s\S]{0,400}?"isSelected"\s*:\s*true/
      );
      if (acct2) channelId = acct2[1];
    }

    // Handle ONLY from account-switcher structures — never bare userUrl/canonicalBaseUrl
    let handle = "";
    const acctHandle = h.match(
      /"activeAccountHeaderRenderer"\s*:\s*\{[\s\S]{0,1500}?"canonicalBaseUrl"\s*:\s*"\/(@[^"?#]+)"/
    );
    if (acctHandle) handle = normalizeHandle(acctHandle[1]);
    if (!handle) {
      const acctHandle2 = h.match(
        /"accountItem"\s*:\s*\{[\s\S]{0,1000}?"canonicalBaseUrl"\s*:\s*"\/(@[^"?#]+)"[\s\S]{0,400}?"isSelected"\s*:\s*true/
      );
      if (acctHandle2) handle = normalizeHandle(acctHandle2[1]);
    }
    if (!handle) {
      // ytcfg sometimes embeds the signed-in channel URL (not video owners)
      const cfgUrl = extractBetween(h, /"CHANNEL_URL"\s*:\s*"([^"]+)"/);
      if (cfgUrl) {
        const m = String(cfgUrl).match(/\/@([^/?#"]+)/);
        if (m) handle = normalizeHandle(m[1]);
      }
    }

    const accountName =
      typeof parseHistoryAccountName === "function" ? parseHistoryAccountName(h) : "";

    const loggedIn =
      !!(channelId || handle || accountName) ||
      /"LOGGED_IN"\s*:\s*true/.test(h) ||
      /"LOGGED_IN"\s*,\s*true/.test(h) ||
      /ytcfg\.set\(\s*["']LOGGED_IN["']\s*,\s*true/.test(h);

    const confidence = channelId
      ? "high"
      : handle
        ? "medium"
        : accountName
          ? "name"
          : loggedIn
            ? "logged-in-only"
            : "none";

    return {
      viewerChannelId: channelId || "",
      viewerHandle: handle || "",
      accountName: accountName || "",
      loggedIn: !!loggedIn,
      confidence,
      source:
        channelId || handle
          ? "history-html"
          : accountName
            ? "history-html-name"
            : loggedIn
              ? "history-html-logged-in"
              : "",
    };
  }

  function tabsQuery(q) {
    if (!api.tabs || !api.tabs.query) return Promise.resolve([]);
    try {
      const result = api.tabs.query(q);
      if (result && typeof result.then === "function") return result;
      return new Promise((resolve) => api.tabs.query(q, resolve));
    } catch (_) {
      return Promise.resolve([]);
    }
  }

  function tabsSendMessage(tabId, msg) {
    if (!api.tabs || !api.tabs.sendMessage) {
      return Promise.resolve({ _error: "no_tabs" });
    }
    try {
      const result = api.tabs.sendMessage(tabId, msg);
      if (result && typeof result.then === "function") {
        return result.catch((e) => ({ _error: String(e && e.message ? e.message : e) }));
      }
      return new Promise((resolve) => {
        api.tabs.sendMessage(tabId, msg, (res) => {
          const err = api.runtime && api.runtime.lastError;
          if (err) resolve({ _error: err.message });
          else resolve(res);
        });
      });
    } catch (e) {
      return Promise.resolve({ _error: String(e) });
    }
  }

  async function detectViewerFromOpenTabs() {
    let tabs = await tabsQuery({
      url: ["*://*.youtube.com/*", "*://youtube.com/*", "*://m.youtube.com/*"],
    });
    if (!tabs || !tabs.length) return null;
    // Prefer non-history watch/home tabs first (richer ytcfg), but try all
    tabs = tabs.slice().sort((a, b) => {
      const score = (t) => {
        const u = String((t && t.url) || "");
        if (/\/watch/.test(u)) return 0;
        if (/feed\/history/.test(u)) return 2;
        return 1;
      };
      return score(a) - score(b);
    });
    for (const tab of tabs) {
      if (!tab || !tab.id) continue;
      const res = await tabsSendMessage(tab.id, { type: "GET_PAGE_STATUS" });
      if (!res || res._error || !res.ok) continue;
      const channelId = String(res.viewerChannelId || "").trim();
      const handle = normalizeHandle(res.viewerHandle || "");
      if (!channelId && !handle) continue;
      return {
        viewerChannelId: /^UC[\w-]{22}$/.test(channelId) ? channelId : "",
        viewerHandle: handle,
        loggedIn: res.loggedIn !== false,
        source: "open-tab",
      };
    }
    return null;
  }

  async function rememberViewer(viewer) {
    if (!viewer) return;
    const channelId = String(viewer.viewerChannelId || "").trim();
    const handle = normalizeHandle(viewer.viewerHandle || "");
    if (!channelId && !handle) return;
    try {
      await storageSet({
        lastKnownViewer: {
          viewerChannelId: channelId,
          viewerHandle: handle,
          at: Date.now(),
          source: viewer.source || "",
        },
      });
    } catch (_) {}
  }

  async function loadCachedViewer() {
    try {
      const stored = await storageGet({ lastKnownViewer: null });
      const v = stored && stored.lastKnownViewer;
      if (!v || typeof v !== "object") return null;
      const channelId = String(v.viewerChannelId || "").trim();
      const handle = normalizeHandle(v.viewerHandle || "");
      if (!channelId && !handle) return null;
      return {
        viewerChannelId: channelId,
        viewerHandle: handle,
        loggedIn: true,
        source: "cache",
      };
    } catch (_) {
      return null;
    }
  }

  function viewerFromAllowlistTokens(cfg) {
    const tokens = parseLinesToTokens(cfg && cfg.allowedViewers);
    let channelId = "";
    let handle = "";
    for (const raw of tokens) {
      const t = normAccountToken(raw);
      if (!t) continue;
      if (!channelId && t.startsWith("UC") && t.length >= 22) channelId = t;
      else if (!handle && (t.startsWith("@") || !t.startsWith("UC"))) {
        handle = t.startsWith("@") ? t : "@" + t;
      }
    }
    if (!channelId && !handle) return null;
    return {
      viewerChannelId: channelId,
      viewerHandle: handle,
      loggedIn: true,
      source: "allowlist-fallback",
    };
  }

  function listToMultiline(list) {
    if (!Array.isArray(list)) return "";
    return list
      .map((x) => String(x || "").trim())
      .filter(Boolean)
      .join("\n");
  }

  /**
   * Pull non-secret YouTube filters from the tracker server and merge into
   * extension storage when local fields are empty (or force=true).
   */
  async function pullServerYoutubeConfig(opts) {
    const force = !!(opts && opts.force);
    const stored = await storageGet({
      serverUrl: "http://127.0.0.1:8000",
      webhookSecret: "",
      allowedViewers: "",
      channelAllowlist: "",
      channelBlocklist: "",
      threshold: 0.9,
      minWatchedSeconds: 300,
      [SERVER_RULES_KEY]: null,
    });
    const base = validatedServerUrl(stored.serverUrl);
    let body;
    try {
      const headers = {};
      if (stored && stored.webhookSecret) {
        headers["X-Webhook-Secret"] = stored.webhookSecret;
      }
      const r = await trackerFetch(base + "/api/youtube/extension-config", {
        method: "GET",
        headers,
        cache: "no-store",
      });
      if (!r.ok) return { ok: false, error: "http_" + r.status };
      body = await r.json();
    } catch (e) {
      return { ok: false, error: String(e && e.message ? e.message : e) };
    }

    const patch = {};
    const serverViewers = listToMultiline(body.viewer_allowlist);
    const serverAllow = listToMultiline(body.channel_allowlist);
    const serverBlock = listToMultiline(body.channel_blocklist);

    if (serverViewers && (force || !String(stored.allowedViewers || "").trim())) {
      patch.allowedViewers = serverViewers;
    }
    if (serverAllow && (force || !String(stored.channelAllowlist || "").trim())) {
      patch.channelAllowlist = serverAllow;
    }
    if (serverBlock && (force || !String(stored.channelBlocklist || "").trim())) {
      patch.channelBlocklist = serverBlock;
    }
    // Only fill numeric defaults when never customized (keep local overrides)
    if (
      force ||
      stored.threshold == null ||
      stored.threshold === "" ||
      Number(stored.threshold) === 0.9
    ) {
      if (body.completion_threshold != null) {
        const t = Number(body.completion_threshold);
        if (Number.isFinite(t) && t > 0 && t <= 1) patch.threshold = t;
      }
    }
    if (
      force ||
      stored.minWatchedSeconds == null ||
      stored.minWatchedSeconds === "" ||
      Number(stored.minWatchedSeconds) === 300
    ) {
      if (body.min_watched_seconds != null) {
        const m = Number(body.min_watched_seconds);
        if (Number.isFinite(m) && m >= 0) patch.minWatchedSeconds = m;
      }
    }

    // Unblock / un-allowlist semantics: entries that were populated from a previous
    // server snapshot but have since been removed on the server are pruned locally,
    // so removing a channel in /settings takes effect even when local lists are non-empty.
    const prevRules = stored[SERVER_RULES_KEY];
    const newRules = normalizeServerYoutubeRules(body);
    if (prevRules && typeof prevRules === "object") {
      const pruneBlock = pruneRemovedServerEntries(
        patch.channelBlocklist != null ? patch.channelBlocklist : stored.channelBlocklist,
        prevRules.channel_blocklist,
        newRules.channel_blocklist
      );
      if (pruneBlock.changed) patch.channelBlocklist = pruneBlock.text;
      const pruneAllow = pruneRemovedServerEntries(
        patch.channelAllowlist != null ? patch.channelAllowlist : stored.channelAllowlist,
        prevRules.channel_allowlist,
        newRules.channel_allowlist
      );
      if (pruneAllow.changed) patch.channelAllowlist = pruneAllow.text;
    }

    const applied = Object.keys(patch);
    // Dedicated server-rule snapshot (refreshed on EVERY successful pull, merged at eval time)
    await storageSet(Object.assign({}, patch, { [SERVER_RULES_KEY]: newRules }));
    return {
      ok: true,
      patched: patch,
      server: body,
      applied,
      serverRules: newRules,
    };
  }

  function cleanRuleList(list) {
    if (!Array.isArray(list)) return [];
    const out = [];
    const seen = new Set();
    for (const item of list) {
      const raw =
        item && typeof item === "object" ? item.channel_id || item.channelId || "" : item;
      const v = String(raw || "").trim();
      if (!v) continue;
      const key = v.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(v);
    }
    return out;
  }

  /** Normalize /api/youtube/extension-config into the serverYoutubeRules snapshot. */
  function normalizeServerYoutubeRules(body) {
    const b = body && typeof body === "object" ? body : {};
    return {
      channel_blocklist: cleanRuleList(b.channel_blocklist),
      channel_allowlist: cleanRuleList(b.channel_allowlist),
      trusted_channels: cleanRuleList(b.trusted_channels),
      learned_jp_channels: cleanRuleList(b.learned_jp_channels),
      viewer_allowlist: cleanRuleList(b.viewer_allowlist),
      require_japanese: b.require_japanese === true,
      skip_music: b.skip_music === true,
      history_manual_auto_ready: b.history_manual_auto_ready !== false,
      pulledAt: nowIso(),
    };
  }

  function pruneRemovedServerEntries(localText, prevList, nextList) {
    const text = String(localText || "");
    const nextSet = new Set(cleanRuleList(nextList).map((x) => normAccountToken(x)));
    const removed = new Set(
      cleanRuleList(prevList)
        .map((x) => normAccountToken(x))
        .filter((t) => t && !nextSet.has(t))
    );
    if (!removed.size || !text.trim()) return { changed: false, text };
    const kept = parseLinesToTokens(text).filter((tok) => !removed.has(normAccountToken(tok)));
    const nextText = kept.join("\n");
    return { changed: nextText !== parseLinesToTokens(text).join("\n"), text: nextText };
  }

  /**
   * Merge the server rule snapshot with device-local settings at evaluation time.
   * Server blocklist always blocks; trusted + learned JP channels feed the classifier.
   */
  function mergeServerRulesIntoCfg(cfg, serverRules) {
    const out = Object.assign({}, cfg || {});
    const localTrusted = Array.isArray(out.trustedChannels)
      ? cleanRuleList(out.trustedChannels)
      : parseLinesToTokens(out.trustedChannels);
    const rules = serverRules && typeof serverRules === "object" ? serverRules : null;
    if (!rules) {
      out.trustedChannels = localTrusted;
      out.serverTrustedChannels = [];
      out.serverLearnedChannels = [];
      out.serverBlocklist = [];
      return out;
    }
    const serverBlock = cleanRuleList(rules.channel_blocklist);
    const serverAllow = cleanRuleList(rules.channel_allowlist);
    const serverTrusted = cleanRuleList(rules.trusted_channels);
    const serverLearned = cleanRuleList(rules.learned_jp_channels);
    const blockedTokens = new Set(serverBlock.map((x) => normAccountToken(x)));
    const notBlocked = (x) => !blockedTokens.has(normAccountToken(x));

    out.channelBlocklist = cleanRuleList(
      parseLinesToTokens(out.channelBlocklist).concat(serverBlock)
    ).join("\n");
    if (serverAllow.length) {
      out.channelAllowlist = cleanRuleList(
        parseLinesToTokens(out.channelAllowlist).concat(serverAllow)
      )
        .filter(notBlocked)
        .join("\n");
    }
    out.trustedChannels = cleanRuleList(localTrusted.concat(serverTrusted, serverLearned)).filter(
      notBlocked
    );
    out.serverTrustedChannels = serverTrusted.filter(notBlocked);
    out.serverLearnedChannels = serverLearned.filter(notBlocked);
    out.serverBlocklist = serverBlock;
    if (rules.skip_music === true) out.skipMusic = true;
    if (rules.require_japanese === true) out.serverRequireJapanese = true;
    return out;
  }

  function identityAllowed(cfg, viewer) {
    if (!viewer) return false;
    const check = viewerAllowedLocal(
      cfg,
      viewer.viewerChannelId || "",
      viewer.viewerHandle || "",
      viewer.accountName || viewer.name || ""
    );
    return check.ok;
  }

  /**
   * Resolve signed-in YouTube viewer without requiring the active tab to be YouTube.
   *
   * Order: history HTML (safe fields only) → open YT tabs → cache → allowlist
   * (when logged in). If a candidate fails the local viewer allowlist, discard it
   * and try the next source — never treat a history *video* channel as you.
   */
  async function resolveViewerIdentity(opts) {
    const html = (opts && opts.html) || "";
    let cfg = opts && opts.cfg;
    if (!cfg) {
      cfg = await storageGet({ allowedViewers: "" });
    }

    const allowedConfigured = parseLinesToTokens(cfg && cfg.allowedViewers).length > 0;
    const candidates = [];

    if (html) {
      candidates.push(detectViewerFromHistoryHtml(html));
    }

    const fromTab = await detectViewerFromOpenTabs();
    if (fromTab) candidates.push(fromTab);

    const cached = await loadCachedViewer();
    if (cached) candidates.push(cached);

    let loggedInFlag = !!(opts && opts.historyLooksLoggedIn);
    for (const c of candidates) {
      if (c && c.loggedIn) loggedInFlag = true;
      if (c && (c.viewerChannelId || c.viewerHandle)) loggedInFlag = true;
    }
    // History HTML may report LOGGED_IN without identity
    if (html) {
      const htmlViewer = candidates[0];
      if (htmlViewer && htmlViewer.loggedIn) loggedInFlag = true;
    }

    let viewer = {
      viewerChannelId: "",
      viewerHandle: "",
      loggedIn: loggedInFlag,
      source: "",
    };

    for (const c of candidates) {
      if (!c || (!c.viewerChannelId && !c.viewerHandle)) continue;
      // Skip identities that fail allowlist (wrong channel scraped from a video)
      if (allowedConfigured && !identityAllowed(cfg, c)) {
        console.info(
          "[immersion-tracker] ignoring non-allowlisted viewer candidate",
          c.viewerHandle || c.viewerChannelId,
          c.source
        );
        continue;
      }
      viewer = {
        viewerChannelId: c.viewerChannelId || "",
        viewerHandle: c.viewerHandle || "",
        loggedIn: true,
        source: c.source || "",
      };
      break;
    }

    // Logged in but no trusted identity → use configured allowlist for payloads
    if (!(viewer.viewerChannelId || viewer.viewerHandle) && loggedInFlag) {
      const fallback = viewerFromAllowlistTokens(cfg);
      if (fallback) viewer = fallback;
    }

    // Only cache high-trust identities (not allowlist-fallback alone without detection)
    if (
      (viewer.viewerChannelId || viewer.viewerHandle) &&
      viewer.source &&
      viewer.source !== "allowlist-fallback"
    ) {
      await rememberViewer(viewer);
    }

    return {
      viewerChannelId: viewer.viewerChannelId || "",
      viewerHandle: viewer.viewerHandle || "",
      loggedIn: !!loggedInFlag || !!(viewer.viewerChannelId || viewer.viewerHandle),
      source: viewer.source || "",
    };
  }

  function historyAccountLabel(account) {
    if (!account) return "";
    return (
      account.viewerHandle ||
      account.handle ||
      account.viewerChannelId ||
      account.channelId ||
      account.email ||
      account.name ||
      ""
    );
  }

  async function fetchAccountSwitcherText() {
    const r = await fetch("https://www.youtube.com/getAccountSwitcherEndpoint", {
      credentials: "include",
      headers: { Accept: "application/json,text/html" },
      cache: "no-store",
    });
    if (!r.ok) throw new Error("switcher_http_" + r.status);
    return r.text();
  }

  async function loadResolvedHistoryAccount() {
    try {
      const stored = await storageGet({ historyAuthUserResolved: null });
      const row = stored && stored.historyAuthUserResolved;
      if (!row || typeof row !== "object") return null;
      const authUser =
        typeof authUserIndex === "function" ? authUserIndex(row.authUser) : null;
      if (authUser == null) return null;
      return {
        authUser,
        handle: row.handle || "",
        channelId: row.channelId || "",
      };
    } catch (_) {
      return null;
    }
  }

  async function rememberResolvedHistoryAccount(account) {
    if (!account || account.authUser == null) return;
    try {
      await storageSet({
        historyAuthUserResolved: {
          authUser: account.authUser,
          handle: account.handle || account.viewerHandle || "",
          channelId: account.channelId || account.viewerChannelId || "",
          at: Date.now(),
        },
      });
    } catch (_) {}
  }

  /**
   * Choose the Google account index whose YouTube history we should read.
   * A pinned Settings value wins. Otherwise match the viewer allowlist.
   * Never switches the account active in the user's YouTube tab.
   */
  async function resolveHistoryTarget(cfg) {
    const allow = parseLinesToTokens(cfg && cfg.allowedViewers);
    const pinned =
      typeof authUserIndex === "function"
        ? authUserIndex(cfg && cfg.historyAuthUser)
        : null;
    if (pinned != null) {
      return { authUser: pinned, source: "pinned", accounts: [] };
    }

    // The account YouTube is using right now. Forcing authuser=0 snaps back
    // to the first Google account (often English). authuser=1 is also a
    // different history. SESSION_INDEX on the page is not the index to request.
    let activeName = "";
    try {
      const html = await fetchHistoryHtml(null);
      const detected = detectViewerFromHistoryHtml(html);
      activeName = detected.accountName || "";
      const identified = !!(
        detected.viewerChannelId ||
        detected.viewerHandle ||
        detected.accountName
      );
      const allowed =
        !allow.length || (identified && identityAllowed(cfg, detected));
      if (detected.loggedIn && allowed && (identified || !allow.length)) {
        const check = viewerAllowedLocal(
          cfg,
          detected.viewerChannelId,
          detected.viewerHandle,
          detected.accountName
        );
        return {
          authUser: null,
          source: "active-session",
          account: {
            authUser: null,
            handle: (check && check.viewerHandle) || detected.viewerHandle || "",
            channelId: detected.viewerChannelId || "",
            name: detected.accountName || "",
          },
          accounts: [],
          html,
        };
      }
    } catch (_) {}

    let accounts = [];
    try {
      const text = await fetchAccountSwitcherText();
      if (typeof parseAccountSwitcherPayload === "function") {
        accounts = parseAccountSwitcherPayload(text);
      }
    } catch (_) {}

    const candidates = [];
    if (typeof pickHistoryAccount === "function" && accounts.length) {
      const picked = pickHistoryAccount(accounts, allow);
      if (picked && picked.authUser != null) {
        candidates.push({ account: picked, source: "switcher" });
      }
    }
    const cached = await loadResolvedHistoryAccount();
    if (
      cached &&
      (typeof accountMatchesAllow !== "function" ||
        !allow.length ||
        accountMatchesAllow(cached, allow))
    ) {
      candidates.push({ account: cached, source: "cache" });
    }
    for (const candidate of candidates) {
      try {
        const html = await fetchHistoryHtml(candidate.account.authUser);
        const page = viewerFromHistoryPage(html, cfg, candidate.account);
        if (page.ok) {
          return {
            authUser: candidate.account.authUser,
            source: candidate.source,
            account: candidate.account,
            accounts,
            html,
          };
        }
      } catch (_) {}
    }

    const probed = [];
    let baseline = "";
    for (let i = 0; i < 6; i++) {
      let html = "";
      try {
        html = await fetchHistoryHtml(i);
      } catch (_) {
        break;
      }
      const viewer = detectViewerFromHistoryHtml(html);
      const key =
        (viewer.viewerChannelId || "") +
        "|" +
        (viewer.viewerHandle || "") +
        "|" +
        (viewer.accountName || "");
      if (i === 0) baseline = key;
      else if (key && baseline && key === baseline && key !== "||" && i >= 2) break;
      if (key && key !== "||" && probed.some((row) => row.key === key)) break;
      const row = {
        authUser: i,
        handle: viewer.viewerHandle || "",
        channelId: viewer.viewerChannelId || "",
        name: viewer.accountName || "",
        viewerHandle: viewer.viewerHandle || "",
        viewerChannelId: viewer.viewerChannelId || "",
        selected: i === 0,
        key,
        html,
      };
      probed.push(row);
      const matches = !allow.length
        ? i === 0
        : typeof accountMatchesAllow === "function" &&
          accountMatchesAllow(row, allow);
      if (matches && (row.handle || row.channelId || row.name || !allow.length)) {
        if (allow.length && typeof matchedAllowHandle === "function") {
          const stamped = matchedAllowHandle(row, allow);
          if (stamped) {
            row.handle = stamped;
            row.viewerHandle = stamped;
          }
        }
        return {
          authUser: i,
          source: "probe",
          account: row,
          accounts: probed,
          html,
        };
      }
    }

    const found = (accounts.length ? accounts : probed).map((account) => ({
      authUser: account.authUser,
      handle: account.handle || account.viewerHandle || "",
      channelId: account.channelId || account.viewerChannelId || "",
      email: account.email || "",
      name: account.name || "",
      selected: !!account.selected,
    }));
    return {
      authUser: null,
      source: "unresolved",
      accounts: found,
      activeName,
      error: "viewer_account_missing",
    };
  }

  function viewerFromHistoryPage(html, cfg) {
    const detected = detectViewerFromHistoryHtml(html);
    const allow = parseLinesToTokens(cfg && cfg.allowedViewers);
    const name = detected.accountName || "";
    const handle = detected.viewerHandle || "";
    const channelId = detected.viewerChannelId || "";
    if (handle || channelId || name) {
      const check = viewerAllowedLocal(cfg, channelId, handle, name);
      return {
        ok: !!check.ok,
        reason: check.reason,
        viewerChannelId: channelId,
        viewerHandle: check.ok ? check.viewerHandle || "" : "",
        accountName: name,
        loggedIn: !!detected.loggedIn,
        source: detected.source || "history",
      };
    }
    return {
      ok: !allow.length && !!detected.loggedIn,
      reason: allow.length ? "viewer_unknown" : "ok",
      viewerChannelId: "",
      viewerHandle: "",
      accountName: "",
      loggedIn: !!detected.loggedIn,
      source: detected.loggedIn ? "history-html-logged-in" : "",
    };
  }

  /**
   * Scan YouTube account history for untracked videos within lookbackDays.
   */
  async function scanWatchHistory(opts) {
    const lookbackDays = Math.max(
      1,
      Math.min(90, Number(opts && opts.lookbackDays) || 7)
    );
    const applyFilters = opts && opts.applyFilters !== false;
    const includeLogged = !!(opts && opts.includeLogged);

    try {
      if (typeof ensureDeployedServer === "function") await ensureDeployedServer();
    } catch (_) {}

    // Auto-fill empty viewer/channel lists from server config (no YouTube tab needed)
    try {
      await pullServerYoutubeConfig({ force: false });
    } catch (_) {}

    const cfgLocal = await storageGet({
      serverUrl: "http://127.0.0.1:8000",
      webhookSecret: "",
      enabled: true,
      allowedViewers: "",
      historyAuthUser: "",
      channelMode: "all",
      channelAllowlist: "",
      channelBlocklist: "",
      videoBlocklist: "",
      preferJapanese: true,
      languageUnknownPolicy: "log",
      skipMusic: false,
      blockShorts: true,
      blockLive: true,
      minDurationSeconds: 60,
      minWatchedSeconds: 300,
      threshold: 0.9,
      trustedChannels: [],
      [SERVER_RULES_KEY]: null,
    });
    // Server rules are merged at evaluation time (never baked into local lists), so
    // blocking OR unblocking a channel on the server takes effect on the next scan.
    const cfg = mergeServerRulesIntoCfg(cfgLocal, cfgLocal[SERVER_RULES_KEY]);

    // Immersion settings: full-watch history logs use media length as watched time.
    // Ready list requires duration ≥ min watched floor (default 5 min) so amount
    // matches live tracking. Shorter / unknown-duration items go to "unfinished".
    const minWatched = Number(cfg.minWatchedSeconds);
    const minReadyDuration =
      Number.isFinite(minWatched) && minWatched > 0 ? minWatched : 300;
    const minContentDuration = Number(cfg.minDurationSeconds);
    const thr = Number(cfg.threshold);
    const completionThreshold =
      Number.isFinite(thr) && thr > 0 && thr <= 1 ? thr : 0.9;

    const target = await resolveHistoryTarget(cfg);
    if (target.authUser == null && !target.html) {
      const labels = (target.accounts || [])
        .map(historyAccountLabel)
        .filter(Boolean);
      const signedInAs = target.activeName ? " Signed in as " + target.activeName + "." : "";
      return {
        ok: false,
        error: "viewer_account_missing",
        accounts: target.accounts || [],
        hint: labels.length
          ? "The viewer list is not one of the signed-in YouTube accounts (" +
            labels.join(", ") +
            ")." +
            signedInAs +
            " Sign that account into this browser — the other account can stay signed in — then scan again."
          : "Sign the immersion YouTube account into this browser. You can leave another account signed in. Settings → List accounts." +
            signedInAs,
      };
    }

    let html = target.html || "";
    if (!html) {
      try {
        html = await fetchHistoryHtml(target.authUser);
      } catch (e) {
        return {
          ok: false,
          error: String(e && e.message ? e.message : e),
          authUser: target.authUser,
          hint: "Could not open YouTube history for that account. Stay signed into both accounts in this browser.",
        };
      }
    }

    const initialData = extractJsonAssignment(html, "ytInitialData");
    if (looksLoggedOut(html, initialData)) {
      return {
        ok: false,
        error: "not_signed_in",
        authUser: target.authUser,
        hint: "That YouTube account is not signed in. Add it in this browser without making it the active account, then scan again.",
      };
    }
    if (!initialData) {
      return {
        ok: false,
        error: "no_history_data",
        authUser: target.authUser,
        hint: "Could not parse history for the selected account. Open Settings → List accounts and pick the Japanese account.",
      };
    }

    // Identity comes from the history page we actually fetched, not the active tab.
    const pageViewer = viewerFromHistoryPage(html, cfg, target.account);
    if (!pageViewer.ok) {
      return {
        ok: false,
        error: pageViewer.reason || "viewer_not_allowlisted",
        viewer: pageViewer,
        authUser: target.authUser,
        accounts: target.accounts || [],
        hint:
          pageViewer.reason === "viewer_unknown"
            ? "Opened history but could not tell which account it belongs to. Settings → List accounts, then pick the Japanese account."
            : "History account " +
              (historyAccountLabel(pageViewer) || "index " + target.authUser) +
              " is not on the viewer list. Pick the Japanese account in Settings. The YouTube tab can stay on the other account.",
      };
    }
    const viewer = {
      viewerChannelId: pageViewer.viewerChannelId || "",
      viewerHandle: pageViewer.viewerHandle || "",
      loggedIn: true,
      source: pageViewer.source || target.source || "history",
      authUser: target.authUser,
    };
    await rememberResolvedHistoryAccount({
      authUser: target.authUser,
      handle: viewer.viewerHandle,
      channelId: viewer.viewerChannelId,
    });

    const apiKey =
      extractBetween(html, /"INNERTUBE_API_KEY":"([^"]+)"/) ||
      extractBetween(html, /INNERTUBE_API_KEY","([^"]+)"/);
    const clientVersion =
      extractBetween(html, /"INNERTUBE_CLIENT_VERSION":"([^"]+)"/) ||
      extractBetween(html, /INNERTUBE_CLIENT_VERSION","([^"]+)"/) ||
      "2.20240101.00.00";
    const client = {
      clientName: "WEB",
      clientVersion,
      hl: "en",
      gl: "US",
    };

    // Cap browse pages by lookback (fewer pages = much faster)
    const maxPagesForLookback =
      lookbackDays <= 1 ? 3 : lookbackDays <= 3 ? 5 : lookbackDays <= 7 ? 8 : HISTORY_MAX_PAGES;

    const collected = [];
    walkCollect(initialData, collected, "");
    let pages = 1;
    const cont = { token: "" };
    findContinuationToken(initialData, cont);

    while (
      cont.token &&
      pages < maxPagesForLookback &&
      collected.length < HISTORY_MAX_VIDEOS
    ) {
      try {
        if (!apiKey) break;
        const next = await browseHistoryContinuation(
          apiKey,
          client,
          cont.token,
          target.authUser
        );
        walkCollect(next, collected, "");
        cont.token = "";
        findContinuationToken(next, cont);
        pages++;
      } catch (e) {
        console.warn("[immersion-tracker] history continuation failed", e);
        break;
      }
    }

    const videos = dedupeVideos(collected);
    const now = Date.now();
    const cutoff = now - lookbackDays * 86400000;

    // Attach watchedAtMs from section labels; stop when clearly older than window
    // (YouTube lists newest first, so once we pass the window we can soft-stop)
    let pastWindow = false;
    const timed = [];
    for (const v of videos) {
      const ms = sectionLabelToMs(v.sectionLabel, now);
      v.watchedAtMs = ms;
      v.watchedAt = ms ? new Date(ms).toISOString() : null;
      if (ms != null && ms < cutoff) {
        pastWindow = true;
        // Keep only if within window; skip older
        continue;
      }
      // Unknown date: keep only while we haven't gone past the window in order
      if (ms == null && pastWindow) continue;
      if (ms == null) {
        // Assume recent if we haven't left the window yet
        v.watchedAtMs = now;
        v.watchedAt = new Date(now).toISOString();
        v.dateUnknown = true;
      }
      if (!v.thumbnail && v.videoId) {
        v.thumbnail = "https://i.ytimg.com/vi/" + v.videoId + "/hqdefault.jpg";
      }
      timed.push(v);
      if (timed.length >= HISTORY_MAX_VIDEOS) break;
    }

    const loggedMap = await loadLoggedIds();
    const rejectedMap = await loadHistoryRejected();
    const localEntries = await loadLog();
    /** @type {Map<string, any>} */
    const localById = new Map();
    for (const e of localEntries) {
      if (e && e.videoId) localById.set(e.videoId, e);
    }
    // Merge peak progress / duration from live tracking on this browser
    for (const v of timed) {
      const local = localById.get(v.videoId);
      if (!local) continue;
      if (!(Number(v.durationSeconds) > 0) && Number(local.durationSeconds) > 0) {
        v.durationSeconds = Number(local.durationSeconds);
        v.durationEnriched = true;
      }
      let localPct = null;
      if (local.maxRatio != null && Number(local.maxRatio) > 0) {
        localPct = Math.min(100, Math.round(Number(local.maxRatio) * 100));
      } else if (
        Number(local.watchedSeconds) > 0 &&
        Number(local.durationSeconds || v.durationSeconds) > 0
      ) {
        localPct = Math.min(
          100,
          Math.round(
            (Number(local.watchedSeconds) /
              Number(local.durationSeconds || v.durationSeconds)) *
              100
          )
        );
      }
      if (localPct != null) {
        const histPct =
          v.percentWatched != null && Number.isFinite(Number(v.percentWatched))
            ? Number(v.percentWatched)
            : null;
        if (histPct == null || localPct > histPct) {
          v.percentWatched = localPct;
          v.progressSource = "local";
        } else if (histPct != null) {
          v.progressSource = v.progressSource || "history";
        }
      } else if (v.percentWatched != null) {
        v.progressSource = v.progressSource || "history";
      }
    }
    const pendingLocal = new Set(
      localEntries
        .filter(
          (e) =>
            e &&
            e.videoId &&
            (e.status === "pending" ||
              e.status === "error" ||
              e.status === "ready" ||
              e.status === "accepted" ||
              e.status === "duplicate")
        )
        .map((e) => e.videoId)
    );

    const serverCheck = await checkServerKnownIds(
      cfg.serverUrl,
      timed.map((v) => v.videoId),
      cfg.webhookSecret
    );
    const serverKnown = serverCheck.known || {};
    const serverCheckOk = serverCheck.ok !== false;

    // Mark any server-known as logged locally for future scans (batch)
    {
      const toMark = Object.keys(serverKnown).filter((vid) => !loggedMap[vid]);
      if (toMark.length) {
        const map = await loadLoggedIds();
        for (const vid of toMark) map[vid] = true;
        const keys = Object.keys(map);
        if (keys.length > MAX_LOGGED_IDS) {
          const drop = keys.slice(0, keys.length - MAX_LOGGED_IDS);
          for (const k of drop) delete map[k];
        }
        await storageSet({ [LOGGED_IDS_KEY]: map });
        Object.assign(loggedMap, Object.fromEntries(toMark.map((v) => [v, true])));
      }
    }

    const candidates = [];
    const unfinished = [];
    const skipped = {
      alreadyLogged: 0,
      rejected: 0,
      filters: 0,
      language: 0,
      noDuration: 0,
      shortOfMinWatch: 0,
    };

    // Pre-filter (no network) so we only enrich videos that could appear in the list
    /** @type {any[]} */
    const toEnrich = [];
    for (const v of timed) {
      const isAlreadyLogged = !!(
        loggedMap[v.videoId] ||
        serverKnown[v.videoId] ||
        pendingLocal.has(v.videoId)
      );
      if (isAlreadyLogged && !includeLogged) {
        skipped.alreadyLogged++;
        continue;
      }
      v.alreadyLogged = isAlreadyLogged;
      if (rejectedMap[v.videoId]) {
        skipped.rejected++;
        continue;
      }
      if (applyFilters) {
        if (cfg.blockShorts !== false && v.isShort) {
          skipped.filters++;
          continue;
        }
        if (cfg.blockLive !== false && v.isLive) {
          skipped.filters++;
          continue;
        }
        const vb = videoBlockReason(cfg, v.videoId);
        if (vb) {
          skipped.filters++;
          continue;
        }
        const cb = channelFilterReason(cfg, v.channelId, v.channelTitle);
        if (cb) {
          skipped.filters++;
          continue;
        }
      }
      toEnrich.push(v);
    }

    // Enrich only survivors (cache + player; watch-page only if duration still missing)
    const allowlistedChannels = parseLinesToTokens(cfg.channelAllowlist);
    const trustedChannels = Array.isArray(cfg.trustedChannels)
      ? cfg.trustedChannels
      : parseLinesToTokens(cfg.trustedChannels);
    const classifyOpts = {
      trustedChannels,
      allowlistedChannels,
    };

    let enrichInfo = {
      fetched: 0,
      filled: 0,
      languages: 0,
      cacheHits: 0,
      watchPages: 0,
      remaining: 0,
    };
    try {
      const enrichCap = Math.min(100, Math.max(12, toEnrich.length));
      enrichInfo = await enrichVideosMissingDuration(toEnrich, apiKey, client, enrichCap, {
        preferJapanese: cfg.preferJapanese !== false && applyFilters,
        skipMusic: cfg.skipMusic === true && applyFilters,
        threshold: completionThreshold,
        trustedChannels,
        allowlistedChannels,
        watchPageLimit: Math.min(12, enrichCap),
      });
    } catch (e) {
      console.warn("[immersion-tracker] duration enrich failed", e);
    }

    /**
     * History bulk review uses the shared multi-signal Japanese classifier:
     * spoken audio/ASR > kana-vs-hanzi + channel/description fallback.
     * Explicit non-Japanese audio/ASR always rejects; low/unknown without JP evidence is hidden.
     */
    function languageFilterReason(v) {
      const lf = getLangFilter();
      if (lf && typeof lf.classifyVideoLanguage === "function") {
        const res = lf.classifyVideoLanguage(v, classifyOpts);
        v.language = res.language;
        v.languageConfidence = res.confidence;
        v.languageReason = res.reason;
        if (cfg.preferJapanese === false) return null;
        if (res.confidence === "non_ja" || (res.language && res.language !== "ja")) {
          return "language: " + (res.language || "non_ja");
        }
        if (res.language === "ja") return null;
        return "language: " + (res.reason || "unknown");
      }
      if (cfg.preferJapanese === false) return null;
      const lang = normalizeLangCode(v.language);
      const titleJa = hasJapaneseScript(v.title);
      if (lang === "en") return "language: en";
      if (lang && lang !== "ja") return "language: " + lang;
      if (lang === "ja") return null;
      if (titleJa) return null;
      return "language: unknown";
    }

    const lf = getLangFilter();

    // toEnrich already passed pre-filter; re-check enriched channel/live/shorts/music/language
    for (const v of toEnrich) {
      let filterReason = null;
      if (applyFilters) {
        const isShort =
          lf && typeof lf.isShortVideo === "function"
            ? lf.isShortVideo(v)
            : !!v.isShort;
        if (cfg.blockShorts !== false && isShort) {
          filterReason = "shorts";
        }
        const isLiveNow =
          lf && typeof lf.isCurrentlyLive === "function"
            ? lf.isCurrentlyLive(v)
            : typeof v.isLiveNow === "boolean"
              ? v.isLiveNow
              : !!v.isLive;
        if (!filterReason && cfg.blockLive !== false && isLiveNow) {
          filterReason = "live";
        }
        if (!filterReason && cfg.skipMusic === true) {
          const isMusic =
            lf && typeof lf.isMusicCategory === "function"
              ? lf.isMusicCategory(v)
              : String(v.category || "").trim().toLowerCase() === "music";
          if (isMusic) filterReason = "music_category";
        }
        if (!filterReason) {
          const cbPost = channelFilterReason(cfg, v.channelId, v.channelTitle);
          if (cbPost) filterReason = cbPost;
        }
        // Hard min content length (settings minDurationSeconds) — still hide junk
        if (
          !filterReason &&
          Number.isFinite(minContentDuration) &&
          minContentDuration > 0 &&
          v.durationSeconds > 0 &&
          v.durationSeconds < minContentDuration
        ) {
          filterReason = "below_min_duration";
        }
        if (!filterReason) {
          const lr = languageFilterReason(v);
          if (lr) {
            filterReason = lr;
            skipped.language++;
          }
        }
      } else if (lf && typeof lf.classifyVideoLanguage === "function") {
        const res = lf.classifyVideoLanguage(v, classifyOpts);
        v.language = res.language;
        v.languageConfidence = res.confidence;
        v.languageReason = res.reason;
      }

      if (filterReason) {
        skipped.filters++;
        continue;
      }

      const durationSeconds = Number(v.durationSeconds) || 0;
      const percentWatched =
        v.percentWatched != null && Number.isFinite(Number(v.percentWatched))
          ? Math.min(100, Math.max(0, Number(v.percentWatched)))
          : null;
      const progressKnown = percentWatched != null;
      const progressRatio = progressKnown ? percentWatched / 100 : null;
      const estimatedWatched =
        progressKnown && durationSeconds > 0
          ? durationSeconds * progressRatio
          : 0;

      // Ready only when we have completion evidence (history bar or local peak).
      // "Appeared in history" alone is NOT finished — unknown progress → Unfinished.
      let unfinishedReason = "";
      if (!(durationSeconds > 0)) {
        unfinishedReason = "duration_unknown";
        skipped.noDuration++;
      } else if (!progressKnown) {
        unfinishedReason = "progress_unknown";
        skipped.shortOfMinWatch++;
      } else if (progressRatio < completionThreshold) {
        unfinishedReason = "partial_progress";
        skipped.shortOfMinWatch++;
      } else if (estimatedWatched < minReadyDuration) {
        unfinishedReason = "below_min_watched";
        skipped.shortOfMinWatch++;
      }

      const bucket = unfinishedReason ? "unfinished" : "ready";

      const row = {
        videoId: v.videoId,
        title: v.title,
        channelId: v.channelId || "",
        channelTitle: v.channelTitle || "",
        durationSeconds,
        durationText: v.durationText || "",
        percentWatched,
        progressSource: v.progressSource || (progressKnown ? "history" : ""),
        watchedSeconds:
          progressKnown && estimatedWatched > 0
            ? Math.round(estimatedWatched)
            : 0,
        thumbnail:
          v.thumbnail ||
          (v.videoId
            ? "https://i.ytimg.com/vi/" + v.videoId + "/hqdefault.jpg"
            : ""),
        sectionLabel: v.sectionLabel || "",
        watchedAt: v.watchedAt,
        dateUnknown: !!v.dateUnknown,
        url: v.url,
        isShort: !!v.isShort,
        isLive: typeof v.isLiveNow === "boolean" ? v.isLiveNow : !!v.isLive,
        isLiveNow: typeof v.isLiveNow === "boolean" ? v.isLiveNow : !!v.isLive,
        isLiveContent: !!v.isLiveContent,
        category: v.category || "",
        language: normalizeLangCode(v.language) || "",
        languageConfidence: v.languageConfidence || "",
        languageReason: v.languageReason || "",
        alreadyLogged: !!v.alreadyLogged,
        allowRewatch: !!v.alreadyLogged,
        bucket,
        unfinishedReason,
        decision: "pending",
      };

      if (bucket === "ready") candidates.push(row);
      else unfinished.push(row);
    }

    return {
      ok: true,
      lookbackDays,
      pages,
      scanned: timed.length,
      rawFound: videos.length,
      candidates,
      unfinished,
      settings: {
        minWatchedSeconds: minReadyDuration,
        minDurationSeconds: Number.isFinite(minContentDuration)
          ? minContentDuration
          : 60,
        threshold: completionThreshold,
        preferJapanese: cfg.preferJapanese !== false,
      },
      enrich: enrichInfo,
      skipped,
      viewer,
      authUser: target.authUser,
      cutoffIso: new Date(cutoff).toISOString(),
      serverCheckOk,
      serverCheckError: serverCheckOk ? "" : String(serverCheck.error || "check_ids_failed"),
      serverKnownIds: Object.keys(serverKnown),
      trustedChannelIds: trustedChannels.slice(),
      filterCfg: {
        channelMode: cfg.channelMode || "all",
        channelAllowlist: String(cfg.channelAllowlist || ""),
        channelBlocklist: String(cfg.channelBlocklist || ""),
        videoBlocklist: String(cfg.videoBlocklist || ""),
      },
    };
  }

  // --- auto-forward watch history to the /queue Inbox ---

  const MAX_AUTOFORWARD_PER_RUN = 60;

  async function loadForwardedIds() {
    const data = await storageGet({ [HISTORY_FORWARDED_KEY]: [] });
    const raw = data[HISTORY_FORWARDED_KEY];
    if (Array.isArray(raw)) return raw.map((x) => String(x || "")).filter(Boolean);
    if (raw && typeof raw === "object") return Object.keys(raw);
    return [];
  }

  /** Ring buffer (oldest dropped first) of video IDs already auto-forwarded. */
  function pushRingBuffer(list, ids, cap) {
    const out = Array.isArray(list) ? list.slice() : [];
    const present = new Set(out);
    for (const raw of ids || []) {
      const id = String(raw || "").trim();
      if (!id || present.has(id)) continue;
      present.add(id);
      out.push(id);
    }
    const max = Math.max(1, Number(cap) || MAX_HISTORY_FORWARDED);
    return out.length > max ? out.slice(out.length - max) : out;
  }

  async function rememberForwardedIds(ids) {
    if (!ids || !ids.length) return;
    const prev = await loadForwardedIds();
    await storageSet({
      [HISTORY_FORWARDED_KEY]: pushRingBuffer(prev, ids, MAX_HISTORY_FORWARDED),
    });
  }

  function channelInList(channelId, channelTitle, list) {
    if (!Array.isArray(list) || !list.length) return false;
    const present = accountTokenSet(
      channelId,
      channelTitle && String(channelTitle).startsWith("@") ? channelTitle : ""
    );
    if (!present.size) return false;
    for (const item of list) {
      const t = normAccountToken(item);
      if (!t) continue;
      if (present.has(t) || (t.startsWith("@") && present.has(t.slice(1)))) return true;
    }
    return false;
  }

  /**
   * Pure selection of history rows eligible for automatic forwarding.
   * - ready high-confidence JP (duration >= min watched, progress >= threshold)
   * - progress_unknown (duration >= min watched) from trusted/learned channels or
   *   classifier-high JP, when includeUnknownProgress
   * Never: non-JP, blocked channel, Shorts, live-now, too short, or already handled IDs.
   */
  function selectAutoForwardRows(res, o) {
    const opts = o || {};
    const out = [];
    const skipped = {
      handled: 0,
      shorts: 0,
      live: 0,
      blocked: 0,
      noChannel: 0,
      tooShort: 0,
      language: 0,
      progress: 0,
      unknownDisabled: 0,
    };
    if (!res || !res.ok) return { rows: out, skipped };
    const handled = opts.handledIds instanceof Set ? opts.handledIds : new Set(opts.handledIds || []);
    const minWatched = Math.max(0, Number(opts.minWatchedSeconds) || 0);
    const thrRaw = Number(opts.threshold);
    const threshold = Number.isFinite(thrRaw) && thrRaw > 0 && thrRaw <= 1 ? thrRaw : 0.9;
    const trusted = Array.isArray(opts.trustedChannels) ? opts.trustedChannels : [];
    const filterCfg = opts.filterCfg || {};

    const rows = []
      .concat(Array.isArray(res.candidates) ? res.candidates.map((r) => [r, false]) : [])
      .concat(
        Array.isArray(res.unfinished)
          ? res.unfinished
              .filter((r) => r && r.unfinishedReason === "progress_unknown")
              .map((r) => [r, true])
          : []
      );
    const seen = new Set();
    for (const [row, progressUnknown] of rows) {
      if (!row || !row.videoId) continue;
      const vid = String(row.videoId);
      if (seen.has(vid)) continue;
      seen.add(vid);
      if (handled.has(vid) || row.alreadyLogged) {
        skipped.handled++;
        continue;
      }
      if (row.isShort) {
        skipped.shorts++;
        continue;
      }
      if (row.isLiveNow === true || (row.isLiveNow == null && row.isLive === true)) {
        skipped.live++;
        continue;
      }
      if (videoBlockReason(filterCfg, vid) || channelFilterReason(filterCfg, row.channelId, row.channelTitle)) {
        skipped.blocked++;
        continue;
      }
      // Without a channel ID neither the extension nor the server can enforce the
      // channel blocklist, so unattended forwarding requires one (manual review still works).
      if (!String(row.channelId || "").trim()) {
        skipped.noChannel++;
        continue;
      }
      const duration = Number(row.durationSeconds) || 0;
      if (!(duration > 0) || duration < minWatched) {
        skipped.tooShort++;
        continue;
      }
      const lang = normalizeLangCode(row.language) || "";
      const conf = String(row.languageConfidence || "").toLowerCase();
      if (conf === "non_ja" || (lang && lang !== "ja")) {
        skipped.language++;
        continue;
      }
      const isTrusted = channelInList(row.channelId, row.channelTitle, trusted);
      const highJa = lang === "ja" && conf === "high";
      if (progressUnknown) {
        if (!opts.includeUnknownProgress) {
          skipped.unknownDisabled++;
          continue;
        }
        if (!isTrusted && !highJa) {
          skipped.language++;
          continue;
        }
      } else {
        if (!highJa && !(isTrusted && lang === "ja")) {
          skipped.language++;
          continue;
        }
        const pct = Number(row.percentWatched);
        if (!Number.isFinite(pct) || pct / 100 < threshold || (duration * pct) / 100 < minWatched) {
          skipped.progress++;
          continue;
        }
      }
      out.push({ row, progressUnknown, trusted: isTrusted });
    }
    return { rows: out, skipped };
  }

  function buildAutoForwardPayload(sel, viewer, opts) {
    const row = sel.row;
    const duration = Number(row.durationSeconds) || 0;
    const payload = {
      video_id: row.videoId,
      title: String(row.title || row.videoId).trim() || row.videoId,
      channel_id: row.channelId || "",
      channel_title: row.channelTitle || "",
      duration_seconds: duration,
      url: row.url || "https://www.youtube.com/watch?v=" + row.videoId,
      finished_at: (row.watchedAt && String(row.watchedAt)) || nowIso(),
      viewer_channel_id: (viewer && viewer.viewerChannelId) || "",
      viewer_handle: (viewer && viewer.viewerHandle) || "",
      import_source: "history_autoscan",
      user_reviewed: false,
    };
    if (sel.progressUnknown) {
      payload.watched_seconds = 0;
      payload.progress_unknown = true;
    } else {
      const ratio = Math.max(0, Math.min(1, Number(row.percentWatched) / 100));
      payload.ratio = ratio;
      payload.watched_seconds = Math.round(
        Math.max(Number(row.watchedSeconds) || 0, duration * ratio)
      );
      if (opts && opts.trustedAuto && sel.trusted) payload.trusted_auto = true;
    }
    const lang = normalizeLangCode(row.language);
    if (lang) payload.detected_language = lang;
    if (row.languageConfidence) payload.language_confidence = String(row.languageConfidence);
    if (row.languageReason) payload.language_reason = String(row.languageReason);
    if (row.category) payload.category = String(row.category);
    payload.is_short = false;
    return payload;
  }

  async function saveAutoForwardState(patch) {
    const stored = await storageGet({ [HISTORY_AUTOFORWARD_STATE_KEY]: null });
    const prev = stored[HISTORY_AUTOFORWARD_STATE_KEY];
    const base =
      prev && typeof prev === "object"
        ? prev
        : { lastForwardAt: null, forwardedCount: 0, lastError: "" };
    const next = Object.assign({}, base, patch);
    await storageSet({ [HISTORY_AUTOFORWARD_STATE_KEY]: next });
    return next;
  }

  /**
   * POST eligible scan rows straight to /api/webhooks/youtube (lands in /queue).
   * Offline abort guard: if check-ids failed, forward nothing (and never touch ytLocalLog).
   */
  async function autoForwardHistory(res, opts) {
    const runAt = nowIso();
    if (!res || !res.ok) {
      const st = await saveAutoForwardState({
        lastRunAt: runAt,
        lastRunForwarded: 0,
        lastError: "scan_failed: " + String((res && res.error) || "unknown"),
      });
      return { ok: false, aborted: true, error: st.lastError, forwarded: 0, forwardedIds: [] };
    }
    if (res.serverCheckOk === false) {
      const st = await saveAutoForwardState({
        lastRunAt: runAt,
        lastRunForwarded: 0,
        lastError: "server_unreachable: " + String(res.serverCheckError || "check_ids_failed"),
      });
      return { ok: false, aborted: true, error: st.lastError, forwarded: 0, forwardedIds: [] };
    }

    const cfg = await storageGet({
      serverUrl: "http://127.0.0.1:8000",
      webhookSecret: "",
      enabled: true,
      minWatchedSeconds: 300,
      threshold: 0.9,
    });
    if (cfg.enabled === false) {
      return { ok: false, aborted: true, error: "extension_disabled", forwarded: 0, forwardedIds: [] };
    }
    const loggedMap = await loadLoggedIds();
    const rejectedMap = await loadHistoryRejected();
    const forwardedPrev = await loadForwardedIds();
    const handled = new Set(forwardedPrev);
    for (const k of Object.keys(loggedMap)) handled.add(k);
    for (const k of Object.keys(rejectedMap)) handled.add(k);
    for (const k of res.serverKnownIds || []) handled.add(k);

    const settings = res.settings || {};
    const minWatched = Number(settings.minWatchedSeconds);
    const selection = selectAutoForwardRows(res, {
      handledIds: handled,
      minWatchedSeconds: Number.isFinite(minWatched) && minWatched > 0 ? minWatched : Number(cfg.minWatchedSeconds) || 300,
      threshold: Number(settings.threshold) || Number(cfg.threshold) || 0.9,
      trustedChannels: res.trustedChannelIds || [],
      filterCfg: res.filterCfg || {},
      includeUnknownProgress: !!(opts && opts.includeUnknownProgress),
    });

    const forwardedIds = [];
    let accepted = 0;
    let lastError = "";
    const results = [];
    for (const sel of selection.rows.slice(0, MAX_AUTOFORWARD_PER_RUN)) {
      const payload = buildAutoForwardPayload(sel, res.viewer, opts);
      let out;
      try {
        out = await postToServer(payload, cfg);
      } catch (e) {
        lastError = "network: " + String(e && e.message ? e.message : e);
        break;
      }
      const body = (out && out.body) || {};
      const reason = String(body.reason || "");
      if (out.ok && body.accepted) {
        accepted++;
        forwardedIds.push(payload.video_id);
        await markVideoLogged(payload.video_id);
        results.push({ videoId: payload.video_id, accepted: true, progressUnknown: !!payload.progress_unknown });
      } else if (out.ok && (reason === "duplicate" || isPermanentReject(reason))) {
        // Server decided permanently: never re-forward this ID
        forwardedIds.push(payload.video_id);
        if (reason === "duplicate") await markVideoLogged(payload.video_id);
        results.push({ videoId: payload.video_id, accepted: false, reason });
      } else {
        lastError = "http_" + (out && out.status) + (reason ? ": " + reason : "");
        results.push({ videoId: payload.video_id, accepted: false, reason: reason || lastError });
        if (out && (out.status === 401 || out.status === 403 || out.status >= 500)) break;
      }
    }
    await rememberForwardedIds(forwardedIds);

    const stored = await storageGet({ [HISTORY_AUTOFORWARD_STATE_KEY]: null });
    const prevState = stored[HISTORY_AUTOFORWARD_STATE_KEY] || {};
    const patch = {
      lastRunAt: runAt,
      lastRunForwarded: accepted,
      forwardedCount: (Number(prevState.forwardedCount) || 0) + accepted,
      lastError,
    };
    if (accepted > 0) patch.lastForwardAt = runAt;
    await saveAutoForwardState(patch);
    return {
      ok: !lastError,
      aborted: false,
      forwarded: accepted,
      forwardedIds,
      eligible: selection.rows.length,
      skipped: selection.skipped,
      results,
      error: lastError,
    };
  }

  /**
   * Batch-queue approved history videos to the tracker.
   * Each payload uses import_source: "history" (server skips min-watch floor).
   */
  async function batchLogHistory(items, opts) {
    const list = Array.isArray(items) ? items : [];
    if (!list.length) return { ok: false, error: "no_items" };
    // Manual HISTORY_BATCH_LOG = the user approved each row (single-review handoff).
    const userReviewed = !(opts && opts.userReviewed === false);

    const cfg = await storageGet({
      serverUrl: "http://127.0.0.1:8000",
      webhookSecret: "",
      enabled: true,
      threshold: 0.9,
    });
    if (cfg.enabled === false) {
      return { ok: false, error: "extension_disabled" };
    }

    // Resolve viewer for payloads (any tab; allowlist / cache / open YT tabs)
    let viewerChannelId = (opts && opts.viewerChannelId) || "";
    let viewerHandle = (opts && opts.viewerHandle) || "";
    let apiKey = "";
    let client = {
      clientName: "WEB",
      clientVersion: "2.20240101.00.00",
      hl: "en",
      gl: "US",
    };
    try {
      const cfgLocal = await storageGet({
        allowedViewers: "",
        historyAuthUser: "",
      });
      const target = await resolveHistoryTarget(cfgLocal);
      let html = target.html || "";
      if (!html && target.authUser != null) {
        try {
          html = await fetchHistoryHtml(target.authUser);
        } catch (_) {}
      }
      if (html) {
        apiKey =
          extractBetween(html, /"INNERTUBE_API_KEY":"([^"]+)"/) ||
          extractBetween(html, /INNERTUBE_API_KEY","([^"]+)"/) ||
          "";
        const clientVersion =
          extractBetween(html, /"INNERTUBE_CLIENT_VERSION":"([^"]+)"/) ||
          extractBetween(html, /INNERTUBE_CLIENT_VERSION","([^"]+)"/) ||
          client.clientVersion;
        client.clientVersion = clientVersion;
      }
      if (!viewerChannelId && !viewerHandle) {
        const pageViewer = viewerFromHistoryPage(html, cfgLocal);
        if (pageViewer.ok) {
          viewerChannelId = pageViewer.viewerChannelId || "";
          viewerHandle = pageViewer.viewerHandle || "";
        }
      }
      const stamped = viewerAllowedLocal(cfgLocal, viewerChannelId, viewerHandle, "");
      if (stamped.ok && stamped.viewerHandle) viewerHandle = stamped.viewerHandle;
    } catch (_) {}

    const results = [];
    for (const item of list) {
      const videoId = String((item && item.videoId) || "").trim();
      if (!videoId) {
        results.push({ videoId: "", ok: false, error: "no_video_id" });
        continue;
      }
      let duration = Number(item.durationSeconds) || 0;
      let title = (item.title || videoId).trim();
      let channelId = item.channelId || "";
      let channelTitle = item.channelTitle || "";

      const rawPartial =
        item.partialMinutes != null && item.partialMinutes !== ""
          ? Number(item.partialMinutes)
          : null;
      const hasPartial =
        rawPartial != null && Number.isFinite(rawPartial) && rawPartial > 0;

      // Never invent 60s — fetch real length so Tadoku amount is correct
      if (!(duration > 0)) {
        const d = await resolveVideoDetails(videoId, apiKey, client);
        if (d && d.durationSeconds > 0) {
          duration = d.durationSeconds;
          if (d.title) title = d.title;
          if (d.channelId) channelId = d.channelId;
          if (d.channelTitle) channelTitle = d.channelTitle;
        }
      }
      if (!(duration > 0) && !hasPartial) {
        results.push({
          videoId,
          ok: false,
          error: "duration_unknown",
          reason: "duration_unknown",
        });
        continue;
      }

      const finishedAt =
        (item.watchedAt && String(item.watchedAt)) || new Date().toISOString();
      let watchedSeconds = duration;
      let ratio = 1.0;
      let partialMinutes = null;
      if (hasPartial) {
        if (duration > 0) {
          const fullMin = duration / 60;
          if (rawPartial < fullMin - 0.01) {
            partialMinutes = Math.round(rawPartial * 1000) / 1000;
            watchedSeconds = Math.min(duration, Math.round(partialMinutes * 60));
            ratio = Math.max(0.001, Math.min(1.0, (partialMinutes * 60) / duration));
          }
        } else {
          partialMinutes = Math.round(rawPartial * 1000) / 1000;
          watchedSeconds = Math.round(partialMinutes * 60);
          ratio = 1.0;
        }
      }
      const allowRewatch = Boolean(
        item.allowRewatch || item.alreadyLogged || (opts && opts.allowRewatch)
      );
      // Approve = user confirms full watch, or explicit partial_minutes override
      const payload = {
        video_id: videoId,
        title,
        channel_id: channelId,
        channel_title: channelTitle,
        duration_seconds: duration,
        watched_seconds: watchedSeconds,
        ratio,
        url: item.url || "https://www.youtube.com/watch?v=" + videoId,
        finished_at: finishedAt,
        viewer_channel_id: viewerChannelId,
        viewer_handle: viewerHandle,
        import_source: "history",
      };
      if (partialMinutes != null) {
        payload.partial_minutes = partialMinutes;
      }
      if (allowRewatch) {
        payload.allow_rewatch = true;
      }
      if (item.language) payload.detected_language = normalizeLangCode(item.language);
      if (item.languageConfidence) payload.language_confidence = String(item.languageConfidence);
      if (item.languageReason) payload.language_reason = String(item.languageReason);
      if (item.category) payload.category = String(item.category);
      if (item.isShort) payload.is_short = true;
      if (userReviewed) payload.user_reviewed = true;

      try {
        const enqueueCfg = allowRewatch
          ? Object.assign({}, cfg, { forceRedeliver: true })
          : cfg;
        const out = await enqueueComplete(payload, enqueueCfg);
        const accepted =
          !!(out.body && out.body.accepted) ||
          (out.entry && out.entry.status === "accepted");
        const reason =
          (out.body && out.body.reason) ||
          (out.entry && (out.entry.serverReason || out.entry.status)) ||
          out.error ||
          "";
        const terminalOk = !!(
          accepted ||
          reason === "duplicate" ||
          (out.entry && isTerminalOk(out.entry.status))
        );
        const queuedOffline =
          !terminalOk &&
          !!out.entry &&
          (out.entry.serverReason === "network_error" ||
            out.entry.status === "pending" ||
            out.entry.status === "ready");
        if (terminalOk) {
          await markVideoLogged(videoId);
        }
        results.push({
          videoId,
          ok: terminalOk || queuedOffline,
          accepted: !!accepted,
          queued: queuedOffline,
          reason: queuedOffline ? "queued_offline" : reason,
          logId: (out.body && out.body.log_id) || (out.entry && out.entry.logId) || null,
          already: !!out.already,
        });
      } catch (e) {
        results.push({
          videoId,
          ok: false,
          error: String(e && e.message ? e.message : e),
        });
      }
    }

    const logged = results.filter((r) => r.ok && r.accepted).length;
    const dupes = results.filter((r) => r.reason === "duplicate" || r.already).length;
    const queued = results.filter((r) => r.queued).length;
    const failed = results.filter((r) => !r.ok).length;
    return {
      ok: failed === 0,
      logged,
      duplicates: dupes,
      queued,
      failed,
      results,
    };
  }

  async function runScheduledHistoryScan(opts) {
    if (historyScanInFlight) return historyScanInFlight;
    historyScanInFlight = runScheduledHistoryScanInner(opts).finally(() => {
      historyScanInFlight = null;
    });
    return historyScanInFlight;
  }

  async function runScheduledHistoryScanInner(opts) {
    const manual = !!(opts && opts.manual);
    const cfg = await storageGet({
      enabled: true,
      historyAutoScanEnabled: false,
      historyAutoScanHours: 6,
      historyLookbackDays: 7,
      historyApplyFilters: true,
      historyAutoForwardEnabled: false,
      historyAutoForwardUnknownProgress: true,
      historyAutoForwardTrustedAuto: false,
    });
    if (cfg.enabled === false) {
      return { ok: false, skipped: "extension_disabled" };
    }
    const autoForward = cfg.historyAutoForwardEnabled === true;
    if (!manual && cfg.historyAutoScanEnabled !== true && !autoForward) {
      return { ok: false, skipped: "autoscan_disabled" };
    }

    const lookbackDays = Math.max(
      1,
      Math.min(90, Number(cfg.historyLookbackDays) || 7)
    );
    const applyFilters = cfg.historyApplyFilters !== false;

    const res = await scanWatchHistory({ lookbackDays, applyFilters });
    const lastScanAt = nowIso();

    // Auto-forward to the /queue Inbox (direct webhook POSTs; never touches ytLocalLog)
    let forward = null;
    if (autoForward) {
      forward = await autoForwardHistory(res, {
        includeUnknownProgress: cfg.historyAutoForwardUnknownProgress !== false,
        trustedAuto: cfg.historyAutoForwardTrustedAuto === true,
      });
      if (res && res.ok && forward && forward.forwardedIds && forward.forwardedIds.length) {
        const gone = new Set(forward.forwardedIds);
        res.candidates = (res.candidates || []).filter((r) => r && !gone.has(r.videoId));
        res.unfinished = (res.unfinished || []).filter((r) => r && !gone.has(r.videoId));
      }
    }

    const readyCount =
      res && res.ok && Array.isArray(res.candidates) ? res.candidates.length : 0;
    const unfinishedCount =
      res && res.ok && Array.isArray(res.unfinished) ? res.unfinished.length : 0;

    const state = {
      lastScanAt,
      ok: !!(res && res.ok),
      readyCount,
      unfinishedCount,
      error: res && !res.ok ? String(res.error || "scan_failed") : "",
    };
    await storageSet({ [HISTORY_AUTOSCAN_STATE_KEY]: state });

    if (res && res.ok) {
      // Preserve any existing user decisions / partialMinutes from previous cache
      const prevDecisions = new Map();
      try {
        const stored = await storageGet({ [HISTORY_SCAN_CACHE_KEY]: null });
        const prevCache = stored[HISTORY_SCAN_CACHE_KEY];
        if (prevCache && prevCache.revision === HISTORY_SCAN_CACHE_REVISION) {
          const prevAll = []
            .concat(Array.isArray(prevCache.candidates) ? prevCache.candidates : [])
            .concat(Array.isArray(prevCache.unfinished) ? prevCache.unfinished : []);
          for (const item of prevAll) {
            if (item && item.videoId) {
              prevDecisions.set(item.videoId, {
                decision: item.decision || "pending",
                partialMinutes:
                  item.partialMinutes != null ? item.partialMinutes : null,
              });
            }
          }
        }
      } catch (_) {}

      const mergePrev = (arr) =>
        (arr || []).map((row) => {
          const prev = prevDecisions.get(row.videoId);
          if (!prev) return row;
          return Object.assign({}, row, {
            decision: prev.decision,
            partialMinutes: prev.partialMinutes,
          });
        });

      const mergedCandidates = mergePrev(res.candidates);
      const mergedUnfinished = mergePrev(res.unfinished);
      const viewerLabel =
        (res.viewer && (res.viewer.viewerHandle || res.viewer.viewerChannelId)) ||
        "signed-in account";
      const metaText =
        "Auto-scan (" +
        viewerLabel +
        ") · lookback " +
        lookbackDays +
        "d · ready " +
        mergedCandidates.length +
        " · unfinished " +
        mergedUnfinished.length;

      try {
        await storageSet({
          [HISTORY_SCAN_CACHE_KEY]: {
            at: Date.now(),
            revision: HISTORY_SCAN_CACHE_REVISION,
            lookbackDays,
            applyFilters,
            activeTab: mergedCandidates.length
              ? "ready"
              : mergedUnfinished.length
                ? "unfinished"
                : "ready",
            viewer: res.viewer || { viewerChannelId: "", viewerHandle: "" },
            settings: res.settings || {},
            metaText,
            candidates: mergedCandidates,
            unfinished: mergedUnfinished,
          },
        });
      } catch (_) {}

      await updateActionBadge(readyCount);
    }

    return {
      ok: !!(res && res.ok),
      readyCount,
      unfinishedCount,
      lastScanAt,
      error: state.error,
      forward,
    };
  }

  /**
   * Startup catch-up: when auto-scan / auto-forward is enabled and the last scan is
   * older than the configured interval (browser was closed / PC asleep), scan once.
   */
  async function maybeStartupCatchUp() {
    const s = await storageGet({
      enabled: true,
      historyAutoScanEnabled: false,
      historyAutoForwardEnabled: false,
      historyAutoScanHours: 6,
      [HISTORY_AUTOSCAN_STATE_KEY]: null,
      [STARTUP_CATCHUP_ATTEMPT_KEY]: 0,
    });
    if (s.enabled === false) return { ran: false, reason: "extension_disabled" };
    if (s.historyAutoScanEnabled !== true && s.historyAutoForwardEnabled !== true) {
      return { ran: false, reason: "disabled" };
    }
    const lastAttempt = Number(s[STARTUP_CATCHUP_ATTEMPT_KEY]) || 0;
    if (lastAttempt > 0 && Date.now() - lastAttempt < STARTUP_CATCHUP_COOLDOWN_MS) {
      return { ran: false, reason: "attempt_cooldown" };
    }
    const hours = Math.max(1, Math.min(72, Number(s.historyAutoScanHours) || 6));
    const state = s[HISTORY_AUTOSCAN_STATE_KEY];
    const last = state && state.lastScanAt ? Date.parse(state.lastScanAt) : NaN;
    if (Number.isFinite(last) && Date.now() - last < hours * 3600000) {
      return { ran: false, reason: "recent" };
    }
    await storageSet({ [STARTUP_CATCHUP_ATTEMPT_KEY]: Date.now() }).catch(() => {});
    const result = await runScheduledHistoryScan({ manual: false, reason: "startup_catchup" });
    return { ran: true, result };
  }

  function scheduleStartupCatchUp(delayMs) {
    if (startupCatchUpScheduled) return;
    startupCatchUpScheduled = true;
    const delay = Math.max(1000, Number(delayMs) || 20_000);
    (async () => {
      try {
        const s = await storageGet({ [STARTUP_CATCHUP_ATTEMPT_KEY]: 0 });
        const lastAttempt = Number(s[STARTUP_CATCHUP_ATTEMPT_KEY]) || 0;
        if (lastAttempt > 0 && Date.now() - lastAttempt < STARTUP_CATCHUP_COOLDOWN_MS) {
          return;
        }
        if (api.alarms && typeof api.alarms.create === "function") {
          const existing = await getAlarmSafe(STARTUP_CATCHUP_ALARM);
          if (!existing) {
            api.alarms.create(STARTUP_CATCHUP_ALARM, {
              when: Date.now() + delay,
            });
          }
          return;
        }
        setTimeout(() => {
          maybeStartupCatchUp().catch((e) =>
            console.warn("[immersion-tracker] startup history catch-up failed", e)
          );
        }, delay);
      } catch (_) {}
    })();
  }

  // --- messaging ---

  api.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (!msg || !msg.type) return false;

    const run = async () => {
      switch (msg.type) {
        case "YOUTUBE_PROGRESS":
          return upsertProgress(msg.patch || msg.payload || {});

        case "YOUTUBE_COMPLETE": {
          const stored = await storageGet({
            serverUrl: "http://127.0.0.1:8000",
            webhookSecret: "",
            threshold: 0.9,
            enabled: true,
          });
          const cfg = Object.assign({}, stored, msg.config || {}, {
            forceRedeliver: !!(msg.force || msg.forceRedeliver || (msg.config && msg.config.force)),
          });
          const out = await enqueueComplete(msg.payload, cfg);
          // Shape matches previous content-script expectation
          return {
            ok: !!(out.ok || (out.entry && isTerminalOk(out.entry.status))),
            status: out.status,
            body: out.body || {
              accepted: out.entry && out.entry.status === "accepted",
              reason:
                (out.entry && (out.entry.serverReason || out.entry.status)) ||
                out.error,
              log_id: out.entry && out.entry.logId,
            },
            entry: out.entry,
            error: out.error,
            already: out.already,
          };
        }

        case "LOCAL_LOG_LIST":
          return listLocalLog(msg.opts || {});

        case "LOCAL_LOG_STATUS":
          return getLocalStatusForVideo(msg.videoId);

        case "LOCAL_LOG_RETRY":
          return retryLocal(msg.key);

        case "LOCAL_LOG_RETRY_ALL":
          return retryAllPending();

        case "LOCAL_LOG_FLUSH":
          return flushPending();

        case "LOCAL_LOG_CLEAR_DONE":
          return clearLocalDone();

        case "LOCAL_LOG_DISMISS":
          return dismissLocal(msg.key);

        case "LOCAL_LOG_RESET_VIDEO":
          return resetLocalVideo(msg.videoId);

        case "HISTORY_SCAN":
          return scanWatchHistory(msg.opts || {});

        case "HISTORY_REJECT":
          return markHistoryRejected(msg.videoIds || msg.videoId);

        case "HISTORY_UNREJECT":
          return unrejectHistory(msg.videoIds || msg.videoId);

        case "HISTORY_BATCH_LOG":
          return batchLogHistory(msg.items || [], msg.opts || {});

        case "HISTORY_AUTOSCAN_SYNC":
          return syncHistoryAutoScanAlarm(msg.cfg || null, true);

        case "HISTORY_AUTOSCAN_RUN":
          return runScheduledHistoryScan({ manual: true });

        case "HISTORY_AUTOSCAN_STATUS": {
          const stored = await storageGet({
            historyAutoScanEnabled: false,
            historyAutoScanHours: 6,
            historyAutoForwardEnabled: false,
            historyAutoForwardUnknownProgress: true,
            historyAutoForwardTrustedAuto: false,
            [HISTORY_AUTOSCAN_STATE_KEY]: null,
            [HISTORY_AUTOFORWARD_STATE_KEY]: null,
          });
          return {
            ok: true,
            enabled: stored.historyAutoScanEnabled === true,
            hours: Math.max(1, Math.min(72, Number(stored.historyAutoScanHours) || 6)),
            state: stored[HISTORY_AUTOSCAN_STATE_KEY] || null,
            autoForward: {
              enabled: stored.historyAutoForwardEnabled === true,
              unknownProgress: stored.historyAutoForwardUnknownProgress !== false,
              trustedAuto: stored.historyAutoForwardTrustedAuto === true,
              state: stored[HISTORY_AUTOFORWARD_STATE_KEY] || null,
            },
          };
        }

        case "HISTORY_AUTOFORWARD_CATCHUP":
          return maybeStartupCatchUp();

        case "HISTORY_BADGE_UPDATE": {
          const count = Math.max(0, Math.floor(Number(msg.count) || 0));
          await updateActionBadge(count);
          try {
            const stored = await storageGet({ [HISTORY_AUTOSCAN_STATE_KEY]: null });
            const prev = stored[HISTORY_AUTOSCAN_STATE_KEY];
            if (prev && typeof prev === "object") {
              prev.readyCount = count;
              await storageSet({ [HISTORY_AUTOSCAN_STATE_KEY]: prev });
            }
          } catch (_) {}
          return { ok: true, count };
        }

        case "DETECT_VIEWER":
        case "LIST_YOUTUBE_ACCOUNTS":
          return (async () => {
            const cfg = await storageGet({
              allowedViewers: "",
              historyAuthUser: "",
            });
            try {
              await pullServerYoutubeConfig({ force: false });
            } catch (_) {}
            const fresh = await storageGet({
              allowedViewers: "",
              historyAuthUser: "",
            });
            const merged = Object.assign({}, cfg, fresh);
            const target = await resolveHistoryTarget(merged);
            let viewer = {
              viewerChannelId: "",
              viewerHandle: "",
              loggedIn: false,
              source: target.source || "",
            };
            let html = target.html || "";
            if (!html && target.authUser != null) {
              try {
                html = await fetchHistoryHtml(target.authUser);
              } catch (_) {}
            }
            if (html) {
              viewer = viewerFromHistoryPage(html, merged);
            } else if (target.account && target.authUser != null) {
              viewer = {
                viewerChannelId: target.account.channelId || "",
                viewerHandle: target.account.handle || "",
                loggedIn: true,
                source: target.source || "",
                ok: true,
              };
            }
            const accounts = (target.accounts || []).map((account) => ({
              authUser: account.authUser,
              handle: account.handle || account.viewerHandle || "",
              channelId: account.channelId || account.viewerChannelId || "",
              email: account.email || "",
              name: account.name || "",
              selected: !!account.selected,
            }));
            return {
              ok: !!(viewer.viewerChannelId || viewer.viewerHandle),
              viewerChannelId: viewer.viewerChannelId || "",
              viewerHandle: viewer.viewerHandle || "",
              loggedIn: !!viewer.loggedIn,
              source: viewer.source || target.source || "",
              authUser: target.authUser,
              accounts,
              error:
                viewer.viewerChannelId || viewer.viewerHandle
                  ? ""
                  : target.error || "viewer_account_missing",
            };
          })();

        case "PULL_SERVER_YOUTUBE_CONFIG":
          return pullServerYoutubeConfig(msg.opts || {});

        case "CACHE_VIEWER":
          await rememberViewer(msg.viewer || msg);
          return { ok: true };

        default:
          return { ok: false, error: "unknown_type" };
      }
    };

    run()
      .then(sendResponse)
      .catch((e) => sendResponse({ ok: false, error: String(e) }));
    return true;
  });

  // Periodic retry of pending/error & scheduled mobile/TV watch-history catch-up via MV3 alarms
  if (
    api.alarms &&
    typeof api.alarms.create === "function" &&
    api.alarms.onAlarm &&
    typeof api.alarms.onAlarm.addListener === "function"
  ) {
    api.alarms.onAlarm.addListener((alarm) => {
      if (!alarm || !alarm.name) return;
      if (alarm.name === RETRY_ALARM) {
        flushPending().catch((e) =>
          console.warn("[immersion-tracker] alarm flush failed", e)
        );
      } else if (alarm.name === HISTORY_AUTOSCAN_ALARM) {
        runScheduledHistoryScan({ manual: false }).catch((e) =>
          console.warn("[immersion-tracker] alarm history autoscan failed", e)
        );
      } else if (alarm.name === STARTUP_CATCHUP_ALARM) {
        maybeStartupCatchUp().catch((e) =>
          console.warn("[immersion-tracker] startup history catch-up failed", e)
        );
      }
    });
    ensureRetryAlarm().catch(() => {});
    syncHistoryAutoScanAlarm(null, false).catch(() => {});
  } else {
    // Fallback when alarms API is unavailable
    setInterval(() => {
      scheduleFlush(0);
    }, RETRY_MS);
  }

  if (
    api.storage &&
    api.storage.onChanged &&
    typeof api.storage.onChanged.addListener === "function"
  ) {
    api.storage.onChanged.addListener((changes, areaName) => {
      if (areaName && areaName !== "local") return;
      if (
        changes &&
        (changes.historyAutoScanEnabled ||
          changes.historyAutoScanHours ||
          changes.historyAutoForwardEnabled)
      ) {
        syncHistoryAutoScanAlarm().catch(() => {});
      }
    });
  }

  restoreAutoScanBadge().catch(() => {});

  // Catch up on a missed scheduled scan (browser closed / PC asleep) once per boot
  scheduleStartupCatchUp(20_000);

  // Pure helpers exposed for node:test (no side effects, no secrets)
  try {
    globalThis.ImmersionAutoForward = {
      selectAutoForwardRows,
      buildAutoForwardPayload,
      mergeServerRulesIntoCfg,
      normalizeServerYoutubeRules,
      pruneRemovedServerEntries,
      pushRingBuffer,
      MAX_HISTORY_FORWARDED,
    };
  } catch (_) {}

  // Kick once after load
  scheduleFlush(1500);

  console.info("[immersion-tracker] background ready (local queue + alarms)");
})();
