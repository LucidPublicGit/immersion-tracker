const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { execFileSync } = require("node:child_process");

const ROOT = path.resolve(__dirname, "..");
const EXT_DIR = path.join(ROOT, "extension");

function readExt(name) {
  return fs.readFileSync(path.join(EXT_DIR, name), "utf8");
}

function makeFakeElement(tag, id) {
  const listeners = {};
  const attrs = {};
  const classes = new Set();
  const el = {
    tagName: String(tag || "div").toUpperCase(),
    id: id || "",
    type: "",
    value: "",
    checked: false,
    disabled: false,
    hidden: false,
    tabIndex: 0,
    textContent: "",
    innerHTML: "",
    placeholder: "",
    title: "",
    htmlFor: "",
    href: "",
    className: "",
    dataset: {},
    style: {},
    children: [],
    parentElement: null,
    options: [],
    focused: false,
    classList: {
      add: (...c) => c.forEach((x) => classes.add(x)),
      remove: (...c) => c.forEach((x) => classes.delete(x)),
      toggle: (c, force) => {
        const on = force === undefined ? !classes.has(c) : !!force;
        if (on) classes.add(c);
        else classes.delete(c);
        return on;
      },
      contains: (c) => classes.has(c),
    },
    setAttribute(k, v) {
      attrs[k] = String(v);
      if (k === "id") el.id = String(v);
    },
    getAttribute(k) {
      return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null;
    },
    addEventListener(type, fn) {
      if (!listeners[type]) listeners[type] = [];
      listeners[type].push(fn);
    },
    dispatch(type, evt) {
      const e = Object.assign({ target: el, preventDefault() {}, stopPropagation() {} }, evt || {});
      for (const fn of listeners[type] || []) fn(e);
      return e;
    },
    appendChild(child) {
      child.parentElement = el;
      el.children.push(child);
      return child;
    },
    replaceChildren(...nodes) {
      el.children = [];
      for (const n of nodes) el.appendChild(n);
    },
    querySelector(sel) {
      return el.querySelectorAll(sel)[0] || null;
    },
    querySelectorAll(sel) {
      const out = [];
      const walk = (node) => {
        for (const ch of node.children || []) {
          if (matchesSelector(ch, sel)) out.push(ch);
          walk(ch);
        }
      };
      walk(el);
      return out;
    },
    focus() {
      el.focused = true;
    },
  };
  return el;
}

function matchesSelector(el, sel) {
  if (!el || !sel) return false;
  if (sel.startsWith(".")) {
    const cls = sel.slice(1);
    return el.classList.contains(cls) || String(el.className || "").split(/\s+/).includes(cls);
  }
  if (sel.includes(".")) {
    const [tag, cls] = sel.split(".");
    return (
      (!tag || el.tagName === tag.toUpperCase()) &&
      (el.classList.contains(cls) || String(el.className || "").split(/\s+/).includes(cls))
    );
  }
  return el.tagName === sel.toUpperCase();
}

// ---------------------------------------------------------------------------
// 1. Webhook secret preservation & blur race guard
// ---------------------------------------------------------------------------

test("shared.js + settings.js: saved webhook secret is never prefilled and empty input does not wipe it", async () => {
  const elements = {};
  const ids = [
    "serverUrl",
    "webhookSecret",
    "webhookSecretHint",
    "secretChip",
    "thresholdPct",
    "thresholdRange",
    "thresholdLive",
    "watchThrLabel",
    "enabled",
    "allowedViewers",
    "historyAuthUser",
    "channelModeAll",
    "channelModeAllowlist",
    "channelAllowlist",
    "channelBlocklist",
    "videoBlocklist",
    "preferJapanese",
    "languageUnknownPolicy",
    "skipMusic",
    "skipMusicHint",
    "blockShorts",
    "blockLive",
    "minDurationSeconds",
    "minWatchedSeconds",
    "status",
    "serverChip",
  ];
  for (const id of ids) elements[id] = makeFakeElement("input", id);
  elements.serverUrl.value = "http://127.0.0.1:8000";

  const store = {
    serverUrl: "http://127.0.0.1:8000",
    webhookSecret: "super-secret-value",
    skipMusic: false,
    serverYoutubeRules: { skip_music: true },
  };

  const ctx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    Set,
    Map,
    Math,
    Number,
    String,
    Array,
    Object,
    Boolean,
    JSON,
    Promise,
    setTimeout: (fn) => { fn(); return 1; },
    clearTimeout() {},
    document: {
      getElementById: (id) => elements[id] || null,
      createElement: (tag) => makeFakeElement(tag),
      createTextNode: (text) => ({ nodeType: 3, textContent: String(text || "") }),
    },
    chrome: {
      runtime: { sendMessage: () => Promise.resolve({ ok: true }) },
      storage: {
        local: {
          get: (keys) => {
            const out = Object.assign({}, keys);
            for (const k of Object.keys(keys)) {
              if (Object.prototype.hasOwnProperty.call(store, k)) out[k] = store[k];
            }
            return Promise.resolve(out);
          },
          set: (patch) => {
            Object.assign(store, patch);
            return Promise.resolve();
          },
        },
      },
    },
    fetch: () => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({}) }),
  });

  vm.runInContext(readExt("shared.js"), ctx);
  const merged = await ctx.loadSettingsIntoCache();
  ctx.applyConfigToForm(merged);

  // Input must remain empty and show saved placeholder
  assert.equal(elements.webhookSecret.value, "");
  assert.equal(elements.webhookSecret.placeholder, "•••• saved — type only to change");
  assert.equal(elements.secretChip.textContent, "secret saved");
  assert.equal(elements.webhookSecretHint.innerHTML, "");
  assert.equal(elements.webhookSecretHint.children.length, 3);
  assert.equal(elements.webhookSecretHint.children[1].tagName, "STRONG");
  assert.equal(elements.webhookSecretHint.children[1].textContent, "this browser");

  // Server override for skip_music locks checkbox checked + disabled
  assert.equal(elements.skipMusic.checked, true);
  assert.equal(elements.skipMusic.disabled, true);
  assert.match(elements.skipMusicHint.textContent, /Enforced by server/);

  // Saving with empty input (even if secretDirty was flipped) must NOT wipe saved secret
  ctx.secretDirty = true;
  elements.webhookSecret.value = "";
  const kept = await ctx.persistSettings();
  assert.equal(kept.webhookSecret, "super-secret-value");
  assert.equal(store.webhookSecret, "super-secret-value");

  // Typing a new secret updates it
  ctx.secretDirty = true;
  elements.webhookSecret.value = "new-secret-2026";
  const updated = await ctx.persistSettings();
  assert.equal(updated.webhookSecret, "new-secret-2026");
  assert.equal(store.webhookSecret, "new-secret-2026");

  // Explicit clearSecret wipes it
  elements.webhookSecret.value = "";
  const cleared = await ctx.persistSettings({ clearSecret: true });
  assert.equal(cleared.webhookSecret, "");
  assert.equal(store.webhookSecret, "");
});

test("settings.js guards flushSettingsOnHide during host-permission prompt & save", () => {
  const src = readExt("settings.js");
  assert.match(src, /permissionPromptInFlight/);
  assert.match(src, /savingInFlight/);
  assert.match(src, /function flushSettingsOnHide\(\)\s*\{\s*if \(permissionPromptInFlight \|\| savingInFlight\) return;/);
  assert.match(readExt("settings.html"), /id="skipMusic"/);
});

// ---------------------------------------------------------------------------
// 2. content.js: watched_seconds <= duration_seconds clamp on short video force-queue
// ---------------------------------------------------------------------------

test("content.js: forceQueueCurrent clamps watched_seconds to duration_seconds on short videos", async () => {
  const lfSrc = readExt("lang-filter.js");
  const contentSrc = readExt("content.js");

  let onRuntimeMessage = null;
  const sentMessages = [];
  const video = {
    currentTime: 60,
    duration: 120, // 2 min video, shorter than 300s minWatchedSeconds
    paused: false,
    ended: false,
    playbackRate: 1,
  };

  const ctx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    Set,
    Map,
    Math,
    Number,
    String,
    Array,
    Object,
    Boolean,
    JSON,
    Promise,
    isFinite,
    setTimeout: () => 1,
    clearTimeout() {},
    setInterval: () => 1,
    location: { href: "https://www.youtube.com/watch?v=shortVid123" },
    window: { addEventListener() {} },
    document: {
      title: "短い日本語動画 - YouTube",
      documentElement: makeFakeElement("html"),
      body: makeFakeElement("body"),
      getElementById: () => null,
      createElement: (tag) => makeFakeElement(tag),
      addEventListener() {},
      querySelector: (sel) => (sel === "video" ? video : null),
      querySelectorAll: () => [],
    },
    chrome: {
      storage: {
        local: {
          get: (defaults) =>
            Promise.resolve(
              Object.assign({}, defaults, {
                enabled: true,
                threshold: 0.9,
                minDurationSeconds: 60,
                minWatchedSeconds: 300,
                preferJapanese: true,
              })
            ),
        },
        onChanged: { addListener() {} },
      },
      runtime: {
        onMessage: { addListener: (fn) => { onRuntimeMessage = fn; } },
        sendMessage: (msg) => {
          sentMessages.push(msg);
          if (msg.type === "YOUTUBE_COMPLETE") {
            return Promise.resolve({
              ok: true,
              entry: { status: "accepted", videoId: msg.payload.video_id },
            });
          }
          return Promise.resolve({ ok: true });
        },
      },
    },
  });

  vm.runInContext(lfSrc, ctx);
  vm.runInContext(contentSrc, ctx);

  const res = await new Promise((resolve) => {
    onRuntimeMessage({ type: "FORCE_QUEUE", opts: { forceComplete: true } }, null, resolve);
  });
  assert.equal(res.ok, true);
  const complete = sentMessages.find((m) => m.type === "YOUTUBE_COMPLETE");
  assert.ok(complete, "YOUTUBE_COMPLETE sent");
  assert.equal(complete.payload.duration_seconds, 120);
  assert.ok(
    complete.payload.watched_seconds <= complete.payload.duration_seconds,
    `watched_seconds (${complete.payload.watched_seconds}) must not exceed duration_seconds (${complete.payload.duration_seconds})`
  );
  assert.equal(complete.payload.watched_seconds, 120);
});

// ---------------------------------------------------------------------------
// 3. Consistent UC... channel ID normalization across lang-filter, account-select, shared
// ---------------------------------------------------------------------------

test("UC... channel ID normalization is consistent across lang-filter.js, account-select.js, and shared.js", () => {
  const langFilter = require(path.join(EXT_DIR, "lang-filter.js"));
  const accountSelect = require(path.join(EXT_DIR, "account-select.js"));

  const sharedCtx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Set,
    Map,
    Array,
    Object,
    String,
    Number,
    Boolean,
    document: { getElementById: () => null },
  });
  vm.runInContext(readExt("shared.js"), sharedCtx);

  const mixed = "UCAbCdEf1234567890123456";
  const lower = "ucabcdef1234567890123456";

  assert.equal(langFilter.normChannelToken(mixed), lower);
  assert.equal(langFilter.normChannelToken(lower), lower);
  assert.equal(accountSelect.normAccountToken(mixed), lower);
  assert.equal(accountSelect.normAccountToken(lower), lower);
  assert.equal(sharedCtx.normToken(mixed), lower);
  assert.equal(sharedCtx.normToken(lower), lower);

  // accountMatchesAllow matches mixed-case UC against lowercased uc
  assert.equal(accountSelect.accountMatchesAllow({ channelId: mixed }, [lower]), true);
  assert.equal(accountSelect.accountMatchesAllow({ channelId: lower }, [mixed]), true);

  // shared.addTokensToList deduplicates UC/uc while preserving canonical UC case
  const added = sharedCtx.addTokensToList(lower, [mixed]);
  assert.equal(added, mixed);
  const removed = sharedCtx.removeTokensFromList(mixed, [lower]);
  assert.equal(removed, "");
});

// ---------------------------------------------------------------------------
// 4. Offline-queued batch item handling in background.js & import.js
// ---------------------------------------------------------------------------

test("background.js batchLogHistory returns queued_offline on network error and import.js removes item from readyCandidates", async () => {
  const store = {
    serverUrl: "http://127.0.0.1:8000",
    webhookSecret: "sec",
    enabled: true,
    threshold: 0.9,
    ytLocalLog: [],
  };
  let onMessage = null;
  const bgCtx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    Map,
    Set,
    Math,
    Number,
    String,
    Array,
    Object,
    Boolean,
    JSON,
    Promise,
    setTimeout: () => 1,
    clearTimeout() {},
    chrome: {
      runtime: {
        onInstalled: { addListener() {} },
        onStartup: { addListener() {} },
        onMessage: { addListener: (fn) => { onMessage = fn; } },
      },
      action: {
        setIcon: () => Promise.resolve(),
        setTitle: () => Promise.resolve(),
        setBadgeText: () => Promise.resolve(),
        setBadgeBackgroundColor: () => Promise.resolve(),
      },
      alarms: {
        create() {},
        get: () => Promise.resolve(null),
        clear: () => Promise.resolve(true),
        onAlarm: { addListener() {} },
      },
      storage: {
        local: {
          get: (keys) => {
            if (keys == null) return Promise.resolve(Object.assign({}, store));
            const out = Object.assign({}, keys);
            for (const k of Object.keys(keys)) {
              if (Object.prototype.hasOwnProperty.call(store, k)) {
                out[k] = JSON.parse(JSON.stringify(store[k]));
              }
            }
            return Promise.resolve(out);
          },
          set: (patch) => {
            Object.assign(store, JSON.parse(JSON.stringify(patch)));
            return Promise.resolve();
          },
        },
        onChanged: { addListener() {} },
      },
    },
    fetch: (url) => {
      if (String(url).includes("/api/webhooks/youtube")) {
        return Promise.reject(new Error("NetworkError: server offline"));
      }
      return Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve(""), json: () => Promise.resolve({}) });
    },
  });

  vm.runInContext(readExt("account-select.js"), bgCtx);
  vm.runInContext(readExt("lang-filter.js"), bgCtx);
  vm.runInContext(readExt("shared.js"), bgCtx);
  vm.runInContext(readExt("background.js"), bgCtx);

  const batchRes = await new Promise((resolve) => {
    onMessage(
      {
        type: "HISTORY_BATCH_LOG",
        items: [
          {
            videoId: "offlineVid01",
            title: "オフライン動画",
            channelId: "UCoffline123456789012345",
            durationSeconds: 600,
          },
        ],
        opts: { userReviewed: true },
      },
      null,
      resolve
    );
  });

  assert.equal(batchRes.ok, true);
  assert.equal(batchRes.queued, 1);
  assert.equal(batchRes.failed, 0);
  assert.equal(batchRes.results[0].ok, true);
  assert.equal(batchRes.results[0].queued, true);
  assert.equal(batchRes.results[0].reason, "queued_offline");
  assert.equal(store.ytLocalLog.length, 1);
  assert.equal(store.ytLocalLog[0].videoId, "offlineVid01");

  // Verify import.js removes queued_offline candidates and shows clear status
  const elements = {};
  for (const id of [
    "scanHistory",
    "batchLog",
    "importList",
    "reviewCard",
    "importStatus",
    "decisionSummary",
    "lookbackDays",
    "applyFilters",
    "serverChip",
  ]) {
    elements[id] = makeFakeElement("div", id);
  }
  elements.lookbackDays.value = "7";
  elements.applyFilters.checked = true;

  const impCtx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    Set,
    Map,
    Math,
    Number,
    String,
    Array,
    Object,
    Boolean,
    JSON,
    Promise,
    setTimeout: () => 1,
    clearTimeout() {},
    window: {},
    document: {
      body: makeFakeElement("body"),
      getElementById: (id) => elements[id] || null,
      createElement: (tag) => makeFakeElement(tag),
      querySelectorAll: () => [],
    },
    cachedSettings: { serverUrl: "http://127.0.0.1:8000" },
    loadSettingsIntoCache: async () => ({}),
    applyConfigToForm() {},
    updateDashboardLinks() {},
    setStatus() {},
    setServerChip() {},
    checkServerHealth: async () => ({ ok: true }),
    storageGet: async (d) => d,
    storageSet: async () => {},
    grantConfiguredServer: async () => true,
    runtimeSend: async (msg) => {
      if (msg.type === "HISTORY_BATCH_LOG") return batchRes;
      return { ok: true };
    },
    trackerFetch: async () => ({ ok: true, status: 200 }),
  });

  vm.runInContext(readExt("import.js"), impCtx);
  impCtx.applyScanResult({
    ok: true,
    candidates: [
      {
        videoId: "offlineVid01",
        title: "オフライン動画",
        channelId: "UCoffline123456789012345",
        durationSeconds: 600,
        decision: "approve",
      },
    ],
    unfinished: [],
  });
  assert.equal(impCtx.allCandidates().length, 1);

  await impCtx.batchLog();
  assert.equal(impCtx.allCandidates().length, 0);
  assert.match(elements.importStatus.textContent, /queued offline for auto-retry/i);
});

// ---------------------------------------------------------------------------
// 5. MV3 startup catch-up alarm cooldown prevents repeated wake-up scans
// ---------------------------------------------------------------------------

test("background.js: startup catch-up respects lastStartupCatchUpAttemptAt cooldown", async () => {
  const alarmsCreated = [];
  const store = {
    historyAutoScanEnabled: true,
    historyAutoForwardEnabled: true,
    historyAutoScanHours: 6,
    lastStartupCatchUpAttemptAt: Date.now() - 60_000, // 1 min ago
    ytHistoryAutoScanState: { lastScanAt: new Date(Date.now() - 10 * 3600000).toISOString(), ok: true },
  };
  let onMessage = null;
  const ctx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    Map,
    Set,
    Math,
    Number,
    String,
    Array,
    Object,
    Boolean,
    JSON,
    Promise,
    setTimeout: () => 1,
    clearTimeout() {},
    chrome: {
      runtime: {
        onInstalled: { addListener() {} },
        onStartup: { addListener() {} },
        onMessage: { addListener: (fn) => { onMessage = fn; } },
      },
      action: {
        setIcon: () => Promise.resolve(),
        setTitle: () => Promise.resolve(),
        setBadgeText: () => Promise.resolve(),
        setBadgeBackgroundColor: () => Promise.resolve(),
      },
      alarms: {
        create(name, info) { alarmsCreated.push({ name, info }); },
        get: () => Promise.resolve(null),
        clear: () => Promise.resolve(true),
        onAlarm: { addListener() {} },
      },
      storage: {
        local: {
          get: (keys) => {
            const out = Object.assign({}, keys);
            for (const k of Object.keys(keys)) {
              if (Object.prototype.hasOwnProperty.call(store, k)) out[k] = store[k];
            }
            return Promise.resolve(out);
          },
          set: (patch) => {
            Object.assign(store, patch);
            return Promise.resolve();
          },
        },
        onChanged: { addListener() {} },
      },
    },
    fetch: () => Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve(""), json: () => Promise.resolve({}) }),
  });

  vm.runInContext(readExt("account-select.js"), ctx);
  vm.runInContext(readExt("lang-filter.js"), ctx);
  vm.runInContext(readExt("shared.js"), ctx);
  vm.runInContext(readExt("background.js"), ctx);
  await new Promise((r) => setImmediate(r));

  assert.equal(
    alarmsCreated.some((a) => a.name === "it-startup-catchup"),
    false,
    "should not schedule startup catchup alarm during cooldown"
  );
  const res = await new Promise((resolve) => {
    onMessage({ type: "HISTORY_AUTOFORWARD_CATCHUP" }, null, resolve);
  });
  assert.equal(res.ran, false);
  assert.equal(res.reason, "attempt_cooldown");
});

// ---------------------------------------------------------------------------
// 6. Popup background-tab clarity, forceQueueThisTab permission, dead code removal, & ARIA
// ---------------------------------------------------------------------------

test("shared.js: background YouTube tab fallback updates heading & forceQueueThisTab requests permission synchronously", async () => {
  const heading = makeFakeElement("span", "watchTabHeading");
  heading.textContent = "This tab";
  const forceBtn = makeFakeElement("button", "forceQueueTab");
  forceBtn.textContent = "Queue this tab now";
  const statusEl = makeFakeElement("div", "status");
  const serverChip = makeFakeElement("div", "serverChip");

  const elements = {
    watchTabHeading: heading,
    forceQueueTab: forceBtn,
    status: statusEl,
    serverChip,
    watchBar: makeFakeElement("i", "watchBar"),
    watchPct: makeFakeElement("span", "watchPct"),
    watchChips: makeFakeElement("div", "watchChips"),
  };

  let permRequestedSync = false;
  let inSyncCall = false;

  const ctx = vm.createContext({
    console: { info() {}, warn() {}, error() {} },
    URL,
    Date,
    Set,
    Map,
    Math,
    Number,
    String,
    Array,
    Object,
    Boolean,
    JSON,
    Promise,
    setTimeout: (fn) => { fn(); return 1; },
    clearTimeout() {},
    window: {},
    document: {
      getElementById: (id) => elements[id] || null,
      createElement: (tag) => makeFakeElement(tag),
      createTextNode: (text) => ({ nodeType: 3, textContent: String(text || "") }),
    },
    chrome: {
      permissions: {
        request: () => {
          if (inSyncCall) permRequestedSync = true;
          return Promise.resolve(true);
        },
      },
      tabs: {
        query: (q) => {
          if (q.active) return Promise.resolve([{ id: 1, url: "https://example.com/" }]);
          return Promise.resolve([{ id: 42, url: "https://www.youtube.com/watch?v=bgVid123" }]);
        },
        sendMessage: (_id, msg) => {
          if (msg.type === "GET_PAGE_STATUS") {
            return Promise.resolve({
              ok: true,
              watch: { videoId: "bgVid123", title: "BG", maxRatio: 0.5 },
            });
          }
          return Promise.resolve({ ok: true, entry: { status: "accepted", title: "BG" } });
        },
      },
      runtime: { sendMessage: () => Promise.resolve({ ok: true, entries: [] }) },
      storage: { local: { get: (d) => Promise.resolve(d), set: () => Promise.resolve() } },
    },
    fetch: () => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve([]) }),
  });

  vm.runInContext(readExt("shared.js"), ctx);
  ctx.cachedSettings.serverUrl = "https://tracker.example";

  await ctx.refreshPageStatus();
  assert.equal(heading.textContent, "Background YouTube tab");
  assert.equal(forceBtn.textContent, "Queue background tab now");

  inSyncCall = true;
  const p = ctx.forceQueueThisTab();
  inSyncCall = false;
  await p;
  assert.equal(permRequestedSync, true, "forceQueueThisTab requests host permission synchronously");
});

test("hygiene & ARIA: dead code removed, compact buttons have aria-label/aria-pressed, partial label associated, tablist keyboard nav", () => {
  const popupJs = readExt("popup.js");
  assert.ok(!popupJs.includes("openSettingsBottom"), "dead openSettingsBottom listener removed");
  assert.ok(!popupJs.includes("openHistoryBottom"), "dead openHistoryBottom listener removed");

  const importJs = readExt("import.js");
  assert.ok(!importJs.includes("function escapeHtml"), "unused escapeHtml removed");
  assert.match(importJs, /historyIncludeLoggedRewatch/);
  assert.match(importJs, /minLabel\.setAttribute\("for", partialInputId\)/);
  assert.match(importJs, /btn\.setAttribute\("aria-label", ariaName\)/);
  assert.match(importJs, /btn\.setAttribute\("aria-pressed"/);
  assert.match(importJs, /ArrowRight/);
  assert.match(importJs, /ArrowLeft/);

  const historyJs = readExt("history.js");
  assert.match(historyJs, /ArrowRight/);
  assert.match(historyJs, /ArrowLeft/);
});

// ---------------------------------------------------------------------------
// 6b. Round 2 polish: zero innerHTML in shared.js, background.js boot/storage
//     deduplication, and popup.js watchPollTimer visibility + pagehide guard
// ---------------------------------------------------------------------------

test("shared.js has zero .innerHTML usage (including updateSecretUi)", () => {
  const sharedJs = readExt("shared.js");
  assert.ok(!/\.innerHTML\b/.test(sharedJs), "shared.js must not use .innerHTML");
  assert.match(sharedJs, /function updateSecretUi\(\)/);
  assert.match(sharedJs, /document\.createElement\("strong"\)/);
  assert.match(sharedJs, /document\.createTextNode\(/);
});

test("background.js removes top-level setTimeout(applyBrandIcons) and reuses shared storageGet/storageSet", () => {
  const bgJs = readExt("background.js");
  assert.ok(
    !/setTimeout\s*\(\s*applyBrandIcons/.test(bgJs),
    "background.js must not schedule top-level setTimeout(applyBrandIcons, ...)"
  );
  assert.match(bgJs, /typeof globalThis\.storageGet === "function"/);
  assert.match(bgJs, /typeof globalThis\.storageSet === "function"/);
});

test("popup.js guards watchPollTimer with document.hidden and clears it on pagehide", async () => {
  const popupJs = readExt("popup.js");
  assert.match(popupJs, /if \(document\.hidden\) return;/);
  assert.match(popupJs, /window\.addEventListener\("pagehide"/);

  let intervalCb = null;
  let clearedId = null;
  let refreshCount = 0;
  const windowListeners = {};
  const fakeDoc = {
    hidden: false,
    getElementById: (id) => makeFakeElement("button", id),
  };
  const fakeWindow = {
    addEventListener(type, fn) {
      if (!windowListeners[type]) windowListeners[type] = [];
      windowListeners[type].push(fn);
    },
  };

  const ctx = vm.createContext({
    window: fakeWindow,
    document: fakeDoc,
    setInterval(fn) {
      intervalCb = fn;
      return 42;
    },
    clearInterval(id) {
      clearedId = id;
    },
    loadSettingsIntoCache: async () => ({ threshold: 0.5 }),
    applyConfigToForm() {},
    syncThresholdUi() {},
    thresholdFromStorage: (v) => v,
    updateDashboardLinks() {},
    refreshServerAndHistory() {},
    refreshPageStatus() {
      refreshCount += 1;
    },
    wireNavButtons() {},
    onToggleChannel() {},
    onToggleVideo() {},
    forceQueueThisTab() {},
    retryAllPending() {},
    runtimeSend: () => Promise.resolve({ ok: true }),
  });

  vm.runInContext(popupJs, ctx);
  await new Promise((r) => setImmediate(r));

  assert.equal(refreshCount, 1, "initial load calls refreshPageStatus once");
  assert.equal(typeof intervalCb, "function", "watchPollTimer interval registered");

  // Tick while hidden should be skipped
  fakeDoc.hidden = true;
  intervalCb();
  assert.equal(refreshCount, 1, "poll tick skipped when document.hidden is true");

  // Tick while visible should run
  fakeDoc.hidden = false;
  intervalCb();
  assert.equal(refreshCount, 2, "poll tick runs when document.hidden is false");

  // pagehide clears the interval
  for (const fn of windowListeners.pagehide || []) fn();
  assert.equal(clearedId, 42, "pagehide clears watchPollTimer");
});

// ---------------------------------------------------------------------------
// 7. Syntax check (node --check) on every modified .js file under extension/
// ---------------------------------------------------------------------------

test("node --check passes on every modified extension .js file", () => {
  const files = [
    "shared.js",
    "settings.js",
    "background.js",
    "import.js",
    "content.js",
    "popup.js",
    "lang-filter.js",
    "account-select.js",
    "history.js",
  ];
  for (const file of files) {
    const full = path.join(EXT_DIR, file);
    execFileSync(process.execPath, ["--check", full], { stdio: "pipe" });
  }
});
