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
    removeAttribute(k) {
      delete attrs[k];
    },
    getAttribute(k) {
      return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null;
    },
    get firstChild() {
      return el.children[0] || null;
    },
    removeChild(child) {
      const idx = el.children.indexOf(child);
      if (idx >= 0) el.children.splice(idx, 1);
      return child;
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
  if (!el || !sel || !el.classList) return false;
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
// 7. Improvement #9: Undo banners, Activity Dismiss, Resilient Settings Auto-Save,
//    Firefox Host Permission Banner, Honest Test server, Armed Destructive
//    Buttons, Server-Rule Visibility & Compact Popup Ergonomics
// ---------------------------------------------------------------------------

function makeControlledTimers() {
  let nextId = 1;
  const scheduled = new Map();
  return {
    scheduled,
    setTimeout(fn, ms) {
      const id = nextId++;
      scheduled.set(id, { fn, ms: Number(ms) || 0 });
      return id;
    },
    clearTimeout(id) {
      scheduled.delete(id);
    },
    flushAll() {
      const entries = Array.from(scheduled.entries());
      scheduled.clear();
      for (const [, item] of entries) item.fn();
    },
    flushDelay(minMs) {
      for (const [id, item] of Array.from(scheduled.entries())) {
        if (item.ms >= minMs) {
          scheduled.delete(id);
          item.fn();
        }
      }
    },
  };
}

function createSharedImportVm(opts = {}) {
  const compact = !!opts.compact;
  const timers = makeControlledTimers();
  const store = Object.assign(
    {
      serverUrl: opts.serverUrl || "https://tracker.example",
      webhookSecret: opts.webhookSecret || "sec-9",
      channelBlocklist: "",
      channelAllowlist: "",
      trustedChannels: "",
      historyLookbackDays: 7,
      historyApplyFilters: true,
      historyImportCollapsed: true,
      historyClearedAt: "",
      historyClearedMaxId: 0,
      serverYoutubeRules: opts.serverYoutubeRules || null,
    },
    opts.storage || {}
  );

  const elements = {};
  const addEl = (tag, id, cls) => {
    const el = makeFakeElement(tag, id);
    if (cls) {
      el.className = cls;
      for (const c of cls.split(/\s+/).filter(Boolean)) el.classList.add(c);
    }
    elements[id] = el;
    return el;
  };

  const body = makeFakeElement("body");
  if (compact) body.classList.add("popup");
  else body.classList.add("page");

  const secLog = addEl("div", "secLogHistory");
  if (compact) secLog.setAttribute("data-import-compact", "1");
  addEl("div", "logHistoryBody");
  addEl("button", "toggleLogHistory");
  addEl("button", "scanHistory");
  addEl("button", "batchLog");
  if (!compact) addEl("button", "saveRejects");
  addEl("button", "approveAll");
  if (!compact) addEl("button", "rejectAll");
  if (!compact) addEl("button", "resetDecisions");
  if (!compact) addEl("button", "tabReady");
  if (!compact) addEl("button", "tabUnfinished");
  if (!compact) addEl("span", "readyCount");
  if (!compact) addEl("span", "unfinishedCount");
  if (!compact) addEl("p", "tabHint");
  if (!compact) addEl("span", "reviewCount");
  if (!compact) addEl("input", "importSearch");
  if (!compact) {
    const sc = addEl("button", "importSearchClear");
    sc.hidden = true;
  }
  const lb = addEl("select", "lookbackDays");
  lb.value = "7";
  lb.options = [{ value: "1" }, { value: "7" }];
  const af = addEl("input", "applyFilters");
  af.checked = true;
  addEl("div", "scanMeta");
  addEl("div", "importStatus");
  addEl("div", "status");
  addEl("button", "serverChip");
  addEl("span", "importSectionHint");
  addEl("span", "decisionSummary");
  const reviewCard = addEl("div", "reviewCard");
  const importList = addEl("ul", "importList");
  reviewCard.appendChild(importList);
  const historyList = addEl("ul", "historyList");
  body.appendChild(secLog);
  body.appendChild(reviewCard);
  body.appendChild(historyList);
  body.appendChild(elements.importStatus);
  body.appendChild(elements.status);

  const runtimeMessages = [];
  const fetchCalls = [];
  const permissionRequests = [];
  let inClickStack = false;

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
    setTimeout: timers.setTimeout,
    clearTimeout: timers.clearTimeout,
    window: { __activityRenderOpts: { limit: 40 } },
    document: {
      body,
      getElementById: (id) => elements[id] || null,
      createElement: (tag) => makeFakeElement(tag),
      createTextNode: (text) => ({ nodeType: 3, textContent: String(text || "") }),
      querySelectorAll: (sel) => body.querySelectorAll(sel),
    },
    browser: {
      storage: {
        local: {
          get: (keys) => {
            if (!keys) return Promise.resolve(Object.assign({}, store));
            if (Array.isArray(keys)) {
              const out = {};
              for (const k of keys) {
                if (Object.prototype.hasOwnProperty.call(store, k)) out[k] = store[k];
              }
              return Promise.resolve(out);
            }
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
      permissions: {
        request(arg) {
          permissionRequests.push({ arg, inClickStack });
          return Promise.resolve(opts.permissionResult !== false);
        },
        contains(arg) {
          return Promise.resolve(opts.permissionContains !== false);
        },
      },
      runtime: {
        sendMessage(msg) {
          runtimeMessages.push(msg);
          if (typeof opts.onRuntimeMessage === "function") {
            return Promise.resolve(opts.onRuntimeMessage(msg));
          }
          return Promise.resolve({ ok: true, entries: [] });
        },
      },
      tabs: { query: () => Promise.resolve([]), create: () => Promise.resolve() },
    },
    fetch(url, init) {
      fetchCalls.push({ url: String(url), init });
      if (typeof opts.onFetch === "function") return opts.onFetch(String(url), init);
      return Promise.resolve({ ok: true, status: 200, json: async () => [] });
    },
  });

  vm.runInContext(readExt("shared.js"), ctx);
  vm.runInContext(readExt("import.js"), ctx);

  return {
    ctx,
    elements,
    store,
    timers,
    runtimeMessages,
    fetchCalls,
    permissionRequests,
    runInClick(fn) {
      inClickStack = true;
      try {
        return fn();
      } finally {
        inClickStack = false;
      }
    },
  };
}

test("AC-1: Reject Undo calls HISTORY_UNREJECT, restores candidate row & scan cache, and auto-dismisses Undo button", async () => {
  const h = createSharedImportVm({
    compact: true,
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "rej1", title: "Vid 1", channelId: "UC1111111111111111111111", durationSeconds: 600, percentWatched: 95 },
          { videoId: "rej2", title: "Vid 2", channelId: "UC2222222222222222222222", durationSeconds: 600, percentWatched: 96 },
        ],
        unfinished: [],
      },
    },
  });

  await h.ctx.window.__immersionImport.load();
  const ul = h.elements.importList;
  assert.equal(ul.children.length, 2);

  // Reject first row immediately
  await h.ctx.rejectCandidateImmediately("rej1");
  assert.equal(ul.children.length, 1);
  assert.equal(ul.children[0].dataset.vid, "rej2");
  assert.ok(h.runtimeMessages.some((m) => m.type === "HISTORY_REJECT" && m.videoIds[0] === "rej1"));

  // Inline Undo button rendered inside #importStatus
  const undoBtn = h.elements.importStatus.querySelector("button.undo-btn");
  assert.ok(undoBtn, "inline Undo button should be rendered in #importStatus");
  assert.equal(undoBtn.textContent, "Undo");

  // Click Undo -> calls HISTORY_UNREJECT and restores row + scan cache
  undoBtn.dispatch("click");
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));

  const unrejectMsg = h.runtimeMessages.find((m) => m.type === "HISTORY_UNREJECT");
  assert.ok(unrejectMsg, "HISTORY_UNREJECT should be sent");
  assert.deepEqual(Array.from(unrejectMsg.videoIds), ["rej1"]);
  assert.equal(ul.children.length, 2);
  assert.equal(ul.children[0].dataset.vid, "rej1");
  assert.equal(h.store.historyScanCache.candidates.length, 2);

  // Also test auto-dismiss timer removes Undo button after 9s
  await h.ctx.rejectCandidateImmediately("rej2");
  assert.ok(h.elements.importStatus.querySelector("button.undo-btn"));
  h.timers.flushDelay(8000);
  assert.equal(h.elements.importStatus.querySelector("button.undo-btn"), null);
});

test("AC-1: Block ch Undo preserves prior server trust/allowlist (trust, trust+allow, allow, unblock + 422 clear fallback) with synchronous click-stack permission", async () => {
  // Helper simulating real app/api/youtube_rules.py Literal["block","unblock","trust","allow","clear"] state
  function makeServerRulesHarness(initialRules, opts = {}) {
    const serverState = {
      channel_blocklist: (initialRules.channel_blocklist || []).slice(),
      channel_allowlist: (initialRules.channel_allowlist || []).slice(),
      trusted_channels: (initialRules.trusted_channels || []).map((t) => Object.assign({}, t)),
    };
    const removeCi = (arr, cid) => arr.filter((x) => String(x || "").toLowerCase() !== cid.toLowerCase());
    const removeTrustedCi = (arr, cid) =>
      arr.filter((t) => String((t && t.channel_id) || "").toLowerCase() !== cid.toLowerCase());
    return {
      serverState,
      applyWebhook(body) {
        const cid = body.channel_id;
        const title = body.channel_title || "";
        if (body.action === "block") {
          serverState.channel_blocklist = removeCi(serverState.channel_blocklist, cid).concat([cid]);
          serverState.channel_allowlist = removeCi(serverState.channel_allowlist, cid);
          serverState.trusted_channels = removeTrustedCi(serverState.trusted_channels, cid);
        } else if (body.action === "unblock" && !opts.rejectUnblock) {
          serverState.channel_blocklist = removeCi(serverState.channel_blocklist, cid);
        } else if (body.action === "trust") {
          serverState.channel_blocklist = removeCi(serverState.channel_blocklist, cid);
          serverState.trusted_channels = removeTrustedCi(serverState.trusted_channels, cid).concat([
            { channel_id: cid, title },
          ]);
        } else if (body.action === "allow") {
          serverState.channel_blocklist = removeCi(serverState.channel_blocklist, cid);
          serverState.channel_allowlist = removeCi(serverState.channel_allowlist, cid).concat([cid]);
        } else if (body.action === "clear") {
          serverState.channel_blocklist = removeCi(serverState.channel_blocklist, cid);
          serverState.channel_allowlist = removeCi(serverState.channel_allowlist, cid);
          serverState.trusted_channels = removeTrustedCi(serverState.trusted_channels, cid);
        } else {
          return { ok: false, status: 422, json: async () => ({ detail: "invalid action" }) };
        }
        return { ok: true, status: 200, json: async () => ({ ok: true, rules: serverState }) };
      },
      snapshot() {
        return {
          channel_blocklist: serverState.channel_blocklist.slice(),
          channel_allowlist: serverState.channel_allowlist.slice(),
          trusted_channels: serverState.trusted_channels.map((t) => Object.assign({}, t)),
        };
      },
    };
  }

  // Case 1: Previously server-trusted channel (NOT allowlisted) -> Undo sends ONLY action: "trust" (NOT "clear")
  // and retains trust in cached serverYoutubeRules even after simulated server config refresh!
  {
    const srv = makeServerRulesHarness({
      channel_blocklist: [],
      channel_allowlist: [],
      trusted_channels: [{ channel_id: "UCservertrusted0000000001", title: "Trusted JP" }],
    });
    let h;
    h = createSharedImportVm({
      compact: false,
      storage: {
        channelBlocklist: "UCexistingblock0000000001",
        channelAllowlist: "",
        trustedChannels: "",
        serverYoutubeRules: srv.snapshot(),
        historyScanCache: {
          at: Date.now(),
          revision: 3,
          candidates: [
            { videoId: "b1", title: "T1", channelId: "UCservertrusted0000000001", channelTitle: "Trusted JP", durationSeconds: 600, percentWatched: 95 },
            { videoId: "b2", title: "Keep", channelId: "UCkeepchannel000000000002", channelTitle: "Keep Ch", durationSeconds: 600, percentWatched: 95 },
          ],
          unfinished: [
            { videoId: "u1", title: "T Unf", channelId: "UCservertrusted0000000001", channelTitle: "Trusted JP", durationSeconds: 600, percentWatched: 25 },
          ],
        },
      },
      onFetch: (url, init) => {
        if (url.endsWith("/api/webhooks/youtube-channel-rule")) {
          return Promise.resolve(srv.applyWebhook(JSON.parse(init.body)));
        }
        return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
      },
      onRuntimeMessage: (msg) => {
        if (msg.type === "PULL_SERVER_YOUTUBE_CONFIG") {
          h.store.serverYoutubeRules = srv.snapshot();
        }
        return { ok: true };
      },
    });

    await h.ctx.window.__immersionImport.load();
    const ul = h.elements.importList;
    assert.equal(ul.children.length, 2);

    const blockBtn = ul.children[0].querySelector("button.import-ch-block");
    h.runInClick(() => blockBtn.dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    assert.equal(ul.children.length, 1);
    assert.ok(h.store.channelBlocklist.includes("UCservertrusted0000000001"));
    assert.equal(h.elements.unfinishedCount.textContent, "0");
    assert.equal(h.store.serverYoutubeRules.trusted_channels.length, 0);

    const undoBtn = h.elements.importStatus.querySelector("button.undo-btn");
    assert.ok(undoBtn, "Block ch should render inline Undo button");
    h.permissionRequests.length = 0;
    h.fetchCalls.length = 0;

    h.runInClick(() => undoBtn.dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    assert.equal(h.permissionRequests.length, 1);
    assert.equal(h.permissionRequests[0].inClickStack, true, "Undo Block ch must call grantConfiguredServer synchronously before any await");

    // Local lists reverted & hidden rows restored across both tabs
    assert.equal(h.store.channelBlocklist, "UCexistingblock0000000001");
    assert.equal(h.store.channelAllowlist, "");
    assert.equal(h.store.trustedChannels, "");
    assert.equal(ul.children.length, 2);
    assert.equal(h.elements.unfinishedCount.textContent, "1");
    assert.equal(ul.children[0].querySelector("button.import-ch-trust").textContent, "Trusted");

    // Server sync sent ONLY action: "trust" (NOT "clear") and trust survives PULL_SERVER_YOUTUBE_CONFIG!
    const ruleActions = h.fetchCalls
      .filter((c) => c.url.endsWith("/api/webhooks/youtube-channel-rule"))
      .map((c) => JSON.parse(c.init.body).action);
    assert.deepEqual(ruleActions, ["trust"]);
    assert.equal(h.store.serverYoutubeRules.channel_blocklist.length, 0);
    assert.equal(h.store.serverYoutubeRules.trusted_channels.length, 1);
    assert.equal(h.store.serverYoutubeRules.trusted_channels[0].channel_id, "UCservertrusted0000000001");
  }

  // Case 2: Previously BOTH trusted AND allowlisted -> Undo sends ["trust", "allow"] (NOT "clear")
  {
    const srv = makeServerRulesHarness({
      channel_blocklist: [],
      channel_allowlist: ["UCboth0000000000000000001"],
      trusted_channels: [{ channel_id: "UCboth0000000000000000001", title: "Both Ch" }],
    });
    let h;
    h = createSharedImportVm({
      compact: false,
      storage: {
        channelBlocklist: "",
        channelAllowlist: "UCboth0000000000000000001",
        trustedChannels: "UCboth0000000000000000001",
        serverYoutubeRules: srv.snapshot(),
        historyScanCache: {
          at: Date.now(),
          revision: 3,
          candidates: [
            { videoId: "both1", title: "Both Vid", channelId: "UCboth0000000000000000001", channelTitle: "Both Ch", durationSeconds: 600, percentWatched: 95 },
          ],
          unfinished: [],
        },
      },
      onFetch: (url, init) => {
        if (url.endsWith("/api/webhooks/youtube-channel-rule")) {
          return Promise.resolve(srv.applyWebhook(JSON.parse(init.body)));
        }
        return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
      },
      onRuntimeMessage: (msg) => {
        if (msg.type === "PULL_SERVER_YOUTUBE_CONFIG") {
          h.store.serverYoutubeRules = srv.snapshot();
        }
        return { ok: true };
      },
    });

    await h.ctx.window.__immersionImport.load();
    h.runInClick(() => h.elements.importList.children[0].querySelector("button.import-ch-block").dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    const undoBtn = h.elements.importStatus.querySelector("button.undo-btn");
    h.permissionRequests.length = 0;
    h.fetchCalls.length = 0;

    h.runInClick(() => undoBtn.dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    assert.equal(h.permissionRequests.length, 1);
    assert.equal(h.permissionRequests[0].inClickStack, true);
    const ruleActions = h.fetchCalls
      .filter((c) => c.url.endsWith("/api/webhooks/youtube-channel-rule"))
      .map((c) => JSON.parse(c.init.body).action);
    assert.deepEqual(ruleActions, ["trust", "allow"]);
    assert.equal(h.store.channelAllowlist, "UCboth0000000000000000001");
    assert.equal(h.store.trustedChannels, "UCboth0000000000000000001");
    assert.deepEqual(h.store.serverYoutubeRules.channel_allowlist, ["UCboth0000000000000000001"]);
    assert.equal(h.store.serverYoutubeRules.trusted_channels[0].channel_id, "UCboth0000000000000000001");
  }

  // Case 3: Previously allowlisted ONLY (server-side allowlist) -> Undo sends ONLY action: "allow" (NOT "clear")
  {
    const srv = makeServerRulesHarness({
      channel_blocklist: [],
      channel_allowlist: ["UCallowonly00000000000001"],
      trusted_channels: [],
    });
    let h;
    h = createSharedImportVm({
      compact: false,
      storage: {
        channelBlocklist: "",
        channelAllowlist: "",
        trustedChannels: "",
        serverYoutubeRules: srv.snapshot(),
        historyScanCache: {
          at: Date.now(),
          revision: 3,
          candidates: [
            { videoId: "al1", title: "Allow Vid", channelId: "UCallowonly00000000000001", channelTitle: "Allow Ch", durationSeconds: 600, percentWatched: 95 },
          ],
          unfinished: [],
        },
      },
      onFetch: (url, init) => {
        if (url.endsWith("/api/webhooks/youtube-channel-rule")) {
          return Promise.resolve(srv.applyWebhook(JSON.parse(init.body)));
        }
        return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
      },
      onRuntimeMessage: (msg) => {
        if (msg.type === "PULL_SERVER_YOUTUBE_CONFIG") {
          h.store.serverYoutubeRules = srv.snapshot();
        }
        return { ok: true };
      },
    });

    await h.ctx.window.__immersionImport.load();
    h.runInClick(() => h.elements.importList.children[0].querySelector("button.import-ch-block").dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    const undoBtn = h.elements.importStatus.querySelector("button.undo-btn");
    h.permissionRequests.length = 0;
    h.fetchCalls.length = 0;

    h.runInClick(() => undoBtn.dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    assert.equal(h.permissionRequests.length, 1);
    assert.equal(h.permissionRequests[0].inClickStack, true);
    const ruleActions = h.fetchCalls
      .filter((c) => c.url.endsWith("/api/webhooks/youtube-channel-rule"))
      .map((c) => JSON.parse(c.init.body).action);
    assert.deepEqual(ruleActions, ["allow"]);
    assert.equal(h.store.serverYoutubeRules.channel_blocklist.length, 0);
    assert.deepEqual(h.store.serverYoutubeRules.channel_allowlist, ["UCallowonly00000000000001"]);
  }

  // Case 4: Plain uncategorized channel (neither trusted nor allowlisted) -> Undo sends ONLY action: "unblock"
  {
    const srv = makeServerRulesHarness({
      channel_blocklist: [],
      channel_allowlist: [],
      trusted_channels: [],
    });
    let h;
    h = createSharedImportVm({
      compact: false,
      storage: {
        channelBlocklist: "UCexistingblock0000000001",
        channelAllowlist: "",
        trustedChannels: "",
        serverYoutubeRules: srv.snapshot(),
        historyScanCache: {
          at: Date.now(),
          revision: 3,
          candidates: [
            { videoId: "pl1", title: "Plain Vid", channelId: "UCplainchannel00000000001", channelTitle: "Plain Ch", durationSeconds: 600, percentWatched: 95 },
          ],
          unfinished: [],
        },
      },
      onFetch: (url, init) => {
        if (url.endsWith("/api/webhooks/youtube-channel-rule")) {
          return Promise.resolve(srv.applyWebhook(JSON.parse(init.body)));
        }
        return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
      },
      onRuntimeMessage: (msg) => {
        if (msg.type === "PULL_SERVER_YOUTUBE_CONFIG") {
          h.store.serverYoutubeRules = srv.snapshot();
        }
        return { ok: true };
      },
    });

    await h.ctx.window.__immersionImport.load();
    h.runInClick(() => h.elements.importList.children[0].querySelector("button.import-ch-block").dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    const undoBtn = h.elements.importStatus.querySelector("button.undo-btn");
    h.permissionRequests.length = 0;
    h.fetchCalls.length = 0;

    h.runInClick(() => undoBtn.dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    assert.equal(h.permissionRequests.length, 1);
    assert.equal(h.permissionRequests[0].inClickStack, true);
    const ruleActions = h.fetchCalls
      .filter((c) => c.url.endsWith("/api/webhooks/youtube-channel-rule"))
      .map((c) => JSON.parse(c.init.body).action);
    assert.deepEqual(ruleActions, ["unblock"]);
    assert.equal(h.store.channelBlocklist, "UCexistingblock0000000001");
    assert.equal(h.store.serverYoutubeRules.channel_blocklist.length, 0);
    assert.equal(h.elements.importList.children.length, 1);
  }

  // Case 5: Legacy server rejecting "unblock" with HTTP 422 -> falls back cleanly to "clear"
  {
    const srv = makeServerRulesHarness(
      { channel_blocklist: [], channel_allowlist: [], trusted_channels: [] },
      { rejectUnblock: true }
    );
    let h;
    h = createSharedImportVm({
      compact: false,
      storage: {
        channelBlocklist: "",
        channelAllowlist: "",
        trustedChannels: "",
        serverYoutubeRules: srv.snapshot(),
        historyScanCache: {
          at: Date.now(),
          revision: 3,
          candidates: [
            { videoId: "lg1", title: "Legacy Vid", channelId: "UClegacychannel0000000001", channelTitle: "Legacy Ch", durationSeconds: 600, percentWatched: 95 },
          ],
          unfinished: [],
        },
      },
      onFetch: (url, init) => {
        if (url.endsWith("/api/webhooks/youtube-channel-rule")) {
          return Promise.resolve(srv.applyWebhook(JSON.parse(init.body)));
        }
        return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
      },
      onRuntimeMessage: (msg) => {
        if (msg.type === "PULL_SERVER_YOUTUBE_CONFIG") {
          h.store.serverYoutubeRules = srv.snapshot();
        }
        return { ok: true };
      },
    });

    await h.ctx.window.__immersionImport.load();
    h.runInClick(() => h.elements.importList.children[0].querySelector("button.import-ch-block").dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    const undoBtn = h.elements.importStatus.querySelector("button.undo-btn");
    h.fetchCalls.length = 0;
    h.runInClick(() => undoBtn.dispatch("click"));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    const ruleActions = h.fetchCalls
      .filter((c) => c.url.endsWith("/api/webhooks/youtube-channel-rule"))
      .map((c) => JSON.parse(c.init.body).action);
    assert.deepEqual(ruleActions, ["unblock", "clear"]);
    assert.equal(h.store.serverYoutubeRules.channel_blocklist.length, 0);
  }
});

test("AC-1: Trust ch Undo requests host permission synchronously, re-enables Trust ch button, reverts local lists, and sends action=clear", async () => {
  const h = createSharedImportVm({
    compact: false,
    storage: {
      trustedChannels: "",
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "tr1", title: "JP 1", channelId: "UCtrustundo0000000000001", channelTitle: "JP Tutor", durationSeconds: 600, percentWatched: 95 },
        ],
        unfinished: [],
      },
    },
  });

  await h.ctx.window.__immersionImport.load();
  const ul = h.elements.importList;
  const trustBtn = ul.children[0].querySelector("button.import-ch-trust");
  assert.equal(trustBtn.textContent, "Trust ch");

  h.runInClick(() => trustBtn.dispatch("click"));
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  assert.equal(trustBtn.textContent, "Trusted");
  assert.equal(trustBtn.disabled, true);
  assert.ok(h.store.trustedChannels.includes("UCtrustundo0000000000001"));

  const undoBtn = h.elements.importStatus.querySelector("button.undo-btn");
  assert.ok(undoBtn, "Trust ch should render inline Undo button");
  h.permissionRequests.length = 0;
  h.fetchCalls.length = 0;

  h.runInClick(() => undoBtn.dispatch("click"));
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));

  assert.equal(h.permissionRequests.length, 1);
  assert.equal(h.permissionRequests[0].inClickStack, true);
  assert.equal(trustBtn.textContent, "Trust ch");
  assert.equal(trustBtn.disabled, false);
  assert.equal(h.store.trustedChannels, "");
  const clearCall = h.fetchCalls.find((c) => c.url.endsWith("/api/webhooks/youtube-channel-rule"));
  assert.ok(clearCall);
  assert.equal(JSON.parse(clearCall.init.body).action, "clear");
});

test("AC-4: #refreshHistory shows brief Refreshing… disabled state in popup.js and history.js", async () => {
  let resolveFlush;
  const refreshBtn = makeFakeElement("button", "refreshHistory");
  refreshBtn.textContent = "Refresh";
  const fakeDoc = {
    hidden: false,
    getElementById: (id) => (id === "refreshHistory" ? refreshBtn : makeFakeElement("button", id)),
  };
  const ctx = vm.createContext({
    window: { addEventListener() {} },
    document: fakeDoc,
    setInterval: () => 1,
    clearInterval() {},
    loadSettingsIntoCache: async () => ({ threshold: 0.9 }),
    applyConfigToForm() {},
    syncThresholdUi() {},
    thresholdFromStorage: (v) => v,
    updateDashboardLinks() {},
    refreshServerAndHistory: async () => {},
    refreshPageStatus: async () => {},
    wireNavButtons() {},
    onToggleChannel() {},
    onToggleVideo() {},
    forceQueueThisTab() {},
    retryAllPending() {},
    runtimeSend: () =>
      new Promise((resolve) => {
        resolveFlush = () => resolve({ ok: true });
      }),
  });
  vm.runInContext(readExt("popup.js"), ctx);
  await new Promise((r) => setImmediate(r));

  refreshBtn.dispatch("click");
  assert.equal(refreshBtn.disabled, true);
  assert.equal(refreshBtn.textContent, "Refreshing…");
  resolveFlush();
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  assert.equal(refreshBtn.disabled, false);
  assert.equal(refreshBtn.textContent, "Refresh");
  assert.match(readExt("history.js"), /Refreshing…/);
});

test("AC-1: Clear list Undo restores historyClearedAt/MaxId and local rejected/accepted/duplicate ytLocalLog rows offline & on HTTP 401 without dropping new live entries", async () => {
  // Part A: Online server rows restore
  const serverLogs = [
    { id: 101, title: "Server Vid 1", timestamp: "2026-12-20T10:00:00Z", amount: 15 },
    { id: 102, title: "Server Vid 2", timestamp: "2026-12-20T11:00:00Z", amount: 20 },
  ];
  const h = createSharedImportVm({
    compact: false,
    storage: {
      historyClearedAt: "2026-12-10T00:00:00Z",
      historyClearedMaxId: 50,
    },
    onFetch: (url) => {
      if (url.includes("/api/logs")) {
        return Promise.resolve({ ok: true, status: 200, json: async () => serverLogs });
      }
      return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
    },
  });

  await h.ctx.loadSettingsIntoCache();
  await h.ctx.refreshServerAndHistory();
  assert.equal(h.elements.historyList.children.length, 2);

  await h.ctx.clearHistoryList();
  assert.equal(h.store.historyClearedMaxId, 102);
  assert.equal(h.elements.historyList.children[0].className, "empty");

  const undoBtn = h.elements.status.querySelector("button.undo-btn");
  assert.ok(undoBtn, "Clear list should show inline Undo button");

  undoBtn.dispatch("click");
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));

  assert.equal(h.store.historyClearedAt, "2026-12-10T00:00:00Z");
  assert.equal(h.store.historyClearedMaxId, 50);
  assert.equal(h.elements.historyList.children.length, 2);

  // Shared background.js LOCAL_LOG_CLEAR_DONE + LOCAL_LOG_LIST behavior helper
  function makeLocalLogRuntime(storeRef) {
    return (msg) => {
      const list = Array.isArray(storeRef.ytLocalLog) ? storeRef.ytLocalLog : [];
      if (msg.type === "LOCAL_LOG_CLEAR_DONE") {
        storeRef.ytLocalLog = list.filter(
          (e) => e && e.status !== "accepted" && e.status !== "duplicate" && e.status !== "rejected"
        );
        return { ok: true, remaining: storeRef.ytLocalLog.length };
      }
      if (msg.type === "LOCAL_LOG_LIST") {
        const pendingCount = list.filter((e) => e && (e.status === "pending" || e.status === "ready")).length;
        const errorCount = list.filter((e) => e && e.status === "error").length;
        return { ok: true, entries: list.slice(), pendingCount, errorCount };
      }
      return { ok: true };
    };
  }

  // Part B: Offline server — Undo genuinely restores accepted, duplicate & rejected rows while keeping newly added live entries
  {
    let off;
    off = createSharedImportVm({
      compact: false,
      storage: {
        historyClearedAt: "",
        historyClearedMaxId: 0,
        ytLocalLog: [
          { key: "v-pend", videoId: "v-pend", title: "Pending Vid", status: "pending", payload: { video_id: "v-pend" }, updatedAt: "2026-12-20T12:00:00Z" },
          { key: "v-acc", videoId: "v-acc", title: "Accepted Vid", status: "accepted", payload: { video_id: "v-acc" }, updatedAt: "2026-12-20T11:00:00Z" },
          { key: "v-dup", videoId: "v-dup", title: "Duplicate Vid", status: "duplicate", payload: { video_id: "v-dup" }, updatedAt: "2026-12-20T10:00:00Z" },
          { key: "v-rej", videoId: "v-rej", title: "Rejected Vid", status: "rejected", serverReason: "music_category", updatedAt: "2026-12-20T09:00:00Z" },
        ],
      },
      onRuntimeMessage: (msg) => makeLocalLogRuntime(off.store)(msg),
      onFetch: () => Promise.reject(new Error("ECONNREFUSED")),
    });

    await off.ctx.loadSettingsIntoCache();
    await off.ctx.refreshServerAndHistory();
    assert.equal(off.elements.historyList.children.length, 4);

    await off.ctx.clearHistoryList();
    assert.deepEqual(off.store.ytLocalLog.map((e) => e.videoId), ["v-pend"]);
    assert.equal(off.elements.historyList.children.length, 1);

    // Simulate a new live watch arriving after Clear list and before Undo
    off.store.ytLocalLog.unshift({
      key: "v-live",
      videoId: "v-live",
      title: "New Live Vid",
      status: "pending",
      payload: { video_id: "v-live" },
      updatedAt: "2026-12-20T12:05:00Z",
    });

    const offUndo = off.elements.status.querySelector("button.undo-btn");
    assert.ok(offUndo, "Offline Clear list should show inline Undo button");
    offUndo.dispatch("click");
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    const ids = off.store.ytLocalLog.map((e) => e.videoId);
    assert.equal(ids.length, 5, "should restore accepted/duplicate/rejected without duplicating pending and keep v-live");
    assert.equal(new Set(ids).size, 5, "no duplicate videoIds after merge");
    for (const vid of ["v-live", "v-pend", "v-acc", "v-dup", "v-rej"]) {
      assert.ok(ids.includes(vid), `expected ${vid} to be present after offline Undo`);
    }
    assert.equal(off.elements.historyList.children.length, 5, "offline UI should render all 5 local rows");
    assert.equal(
      Object.prototype.hasOwnProperty.call(off.ctx.cachedSettings, "ytLocalLog"),
      false,
      "storageSet({ ytLocalLog }) must not pollute cachedSettings"
    );
  }

  // Part C: HTTP 401 on /api/logs — Undo restores cleared local rows & deduplicates against a re-queued live entry
  {
    let auth401;
    auth401 = createSharedImportVm({
      compact: false,
      storage: {
        historyClearedAt: "",
        historyClearedMaxId: 0,
        ytLocalLog: [
          { key: "a-acc", videoId: "a-acc", title: "401 Accepted", status: "accepted", payload: { video_id: "a-acc" }, updatedAt: "2026-12-20T11:00:00Z" },
          { key: "a-dup", videoId: "a-dup", title: "401 Duplicate", status: "duplicate", payload: { video_id: "a-dup" }, updatedAt: "2026-12-20T10:00:00Z" },
          { key: "a-rej", videoId: "a-rej", title: "401 Rejected", status: "rejected", serverReason: "non_japanese_language:en", updatedAt: "2026-12-20T09:00:00Z" },
        ],
      },
      onRuntimeMessage: (msg) => makeLocalLogRuntime(auth401.store)(msg),
      onFetch: (url) => {
        if (url.includes("/api/health")) {
          return Promise.resolve({ ok: true, status: 200, json: async () => ({ status: "ok" }) });
        }
        if (url.includes("/api/logs")) {
          return Promise.resolve({ ok: false, status: 401, json: async () => ({ detail: "Unauthorized" }) });
        }
        return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
      },
    });

    await auth401.ctx.loadSettingsIntoCache();
    await auth401.ctx.refreshServerAndHistory();
    assert.equal(auth401.elements.historyList.children.length, 3);

    await auth401.ctx.clearHistoryList();
    assert.equal(auth401.store.ytLocalLog.length, 0);

    // Add both a brand-new live entry AND a newer live entry for a-rej (must not be duplicated on Undo)
    auth401.store.ytLocalLog.push(
      { key: "a-live", videoId: "a-live", title: "Live Watch", status: "watching", maxRatio: 0.65, updatedAt: "2026-12-20T12:10:00Z" },
      { key: "a-rej", videoId: "a-rej", title: "401 Rejected (retried)", status: "pending", payload: { video_id: "a-rej" }, updatedAt: "2026-12-20T12:11:00Z" }
    );

    const undo401 = auth401.elements.status.querySelector("button.undo-btn");
    assert.ok(undo401, "HTTP 401 Clear list should show inline Undo button");
    undo401.dispatch("click");
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));
    await new Promise((r) => setImmediate(r));

    const ids401 = auth401.store.ytLocalLog.map((e) => e.videoId);
    assert.equal(ids401.length, 4, "restores a-acc & a-dup, preserves a-live, deduplicates a-rej");
    assert.equal(new Set(ids401).size, 4);
    const liveRej = auth401.store.ytLocalLog.find((e) => e.videoId === "a-rej");
    assert.equal(liveRej.status, "pending", "newer live entry wins over older snapshot copy");
    assert.equal(auth401.elements.historyList.children.length, 4, "HTTP 401 UI still renders all 4 restored+live local rows");
  }
});

test("AC-1: appendActivityRow renders per-row Dismiss button for error/rejected/watching local entries calling LOCAL_LOG_DISMISS", async () => {
  const entries = [
    { key: "k-err", videoId: "v1", title: "Err Video", status: "error", lastError: "net", payload: { video_id: "v1" }, updatedAt: "2026-12-20T12:00:00Z" },
    { key: "k-rej", videoId: "v2", title: "Rej Video", status: "rejected", serverReason: "music_category", updatedAt: "2026-12-20T11:00:00Z" },
    { key: "k-wat", videoId: "v3", title: "Watching Video", status: "watching", maxRatio: 0.4, updatedAt: "2026-12-20T10:00:00Z" },
    { key: "k-pen", videoId: "v4", title: "Pending Video", status: "pending", payload: { video_id: "v4" }, updatedAt: "2026-12-20T09:00:00Z" },
    { key: "k-acc", videoId: "v5", title: "Synced Video", status: "accepted", payload: { video_id: "v5" }, updatedAt: "2026-12-20T08:00:00Z" },
  ];
  const dismissedKeys = [];
  const h = createSharedImportVm({
    onRuntimeMessage: (msg) => {
      if (msg.type === "LOCAL_LOG_DISMISS") {
        dismissedKeys.push(msg.key);
        const idx = entries.findIndex((e) => e.key === msg.key);
        if (idx >= 0) entries.splice(idx, 1);
        return { ok: true };
      }
      if (msg.type === "LOCAL_LOG_LIST") {
        return { ok: true, entries: entries.slice(), pendingCount: 1, errorCount: 0 };
      }
      return { ok: true };
    },
  });

  await h.ctx.loadLocalActivity();
  h.ctx.renderActivity({ limit: 20 });

  const items = h.elements.historyList.children;
  assert.equal(items.length, 5);

  const dismissFor = (title) => {
    const li = items.find((row) => row.querySelector(".t").textContent === title);
    return li ? li.querySelector("button.dismiss-btn") : null;
  };

  assert.ok(dismissFor("Err Video"), "error item has Dismiss button");
  assert.ok(dismissFor("Rej Video"), "rejected item has Dismiss button");
  assert.ok(dismissFor("Watching Video"), "watching item has Dismiss button");
  assert.equal(dismissFor("Pending Video"), null, "pending item does NOT have Dismiss button");
  assert.equal(dismissFor("Synced Video"), null, "accepted item does NOT have Dismiss button");

  dismissFor("Err Video").dispatch("click");
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));

  assert.deepEqual(dismissedKeys, ["k-err"]);
  assert.equal(h.elements.historyList.children.length, 4);
});

test("AC-2 & AC-3: Settings partial auto-save on invalid #serverUrl, require_japanese mirror, Active server rules, allowlist warning & minute equivalents", async () => {
  const timers = makeControlledTimers();
  const elements = {};
  const ids = [
    "serverUrl",
    "serverUrlError",
    "settingsSaveState",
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
    "allowlistEmptyWarn",
    "channelBlocklist",
    "videoBlocklist",
    "serverRulesBody",
    "preferJapanese",
    "preferJapaneseHint",
    "languageUnknownPolicy",
    "skipMusic",
    "skipMusicHint",
    "blockShorts",
    "blockLive",
    "minDurationSeconds",
    "minDurationEquiv",
    "minWatchedSeconds",
    "minWatchedEquiv",
    "status",
    "serverChip",
  ];
  for (const id of ids) elements[id] = makeFakeElement("input", id);
  elements.serverUrlError.hidden = true;
  elements.allowlistEmptyWarn.hidden = true;

  const store = {
    serverUrl: "https://mac-mini.tail.ts.net",
    webhookSecret: "keep-me",
    minWatchedSeconds: 300,
    minDurationSeconds: 60,
    preferJapanese: false,
    skipMusic: false,
    channelMode: "allowlist",
    channelAllowlist: "",
    serverYoutubeRules: {
      channel_blocklist: ["UCblk111111111111111111"],
      trusted_channels: [{ channel_id: "UCtr1111111111111111111", title: "Trusted JP" }],
      learned_jp_channels: ["UClrn111111111111111111"],
      require_japanese: true,
      skip_music: true,
    },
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
    setTimeout: timers.setTimeout,
    clearTimeout: timers.clearTimeout,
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
    fetch: () => Promise.resolve({ ok: true, status: 200, json: async () => ({}) }),
  });

  vm.runInContext(readExt("shared.js"), ctx);
  const merged = await ctx.loadSettingsIntoCache();
  ctx.applyConfigToForm(merged);
  timers.flushAll(); // releases applyingForm=false

  // AC-3 checks: require_japanese mirrored, server rules summary rendered, allowlist warning shown, minute equivalents shown
  assert.equal(elements.preferJapanese.checked, true);
  assert.equal(elements.preferJapanese.disabled, true);
  assert.match(elements.preferJapaneseHint.textContent, /Enforced by server/);
  assert.equal(elements.minDurationEquiv.textContent, "1 min");
  assert.equal(elements.minWatchedEquiv.textContent, "5 min");
  assert.equal(elements.allowlistEmptyWarn.hidden, false);
  assert.ok(elements.serverRulesBody.children.length >= 4);
  assert.match(elements.serverRulesBody.children[0].textContent, /Blocked: 1 · Trusted: 1 · Learned JP: 1/);

  // AC-2: User enters invalid plaintext remote server URL AND changes minWatchedSeconds to 420
  elements.serverUrl.value = "http://192.168.1.99:8000";
  elements.minWatchedSeconds.value = "420";
  elements.channelAllowlist.value = "@ComprehensibleJapanese";
  ctx.schedulePersistSettings();
  timers.flushAll();
  await new Promise((r) => setImmediate(r));

  // Inline validation error shown with ARIA attributes
  assert.equal(elements.serverUrlError.hidden, false);
  assert.match(elements.serverUrlError.textContent, /HTTPS/i);
  assert.equal(elements.serverUrl.getAttribute("aria-invalid"), "true");
  assert.equal(elements.serverUrl.getAttribute("aria-describedby"), "serverUrlError");

  // Other valid settings persisted cleanly WITHOUT overwriting stored valid serverUrl!
  assert.equal(store.serverUrl, "https://mac-mini.tail.ts.net");
  assert.equal(store.minWatchedSeconds, 420);
  assert.equal(store.channelAllowlist, "@ComprehensibleJapanese");
  assert.equal(elements.minWatchedEquiv.textContent, "7 min");
  assert.equal(elements.allowlistEmptyWarn.hidden, true);
  assert.equal(elements.settingsSaveState.hidden, false);
  assert.match(elements.settingsSaveState.textContent, /Invalid URL/i);
});

test("AC-2 & AC-3: Settings host permission banner, honest Test server on pull failure, 2-step arming & sync permissions on #pullServerConfig / #runHistoryAutoScanNow", async () => {
  const timers = makeControlledTimers();
  const elements = {};
  const ids = [
    "serverUrl",
    "serverUrlError",
    "hostPermissionBanner",
    "hostPermissionText",
    "grantHostPermission",
    "settingsSaveState",
    "webhookSecret",
    "webhookSecretHint",
    "secretChip",
    "clearSecret",
    "thresholdPct",
    "thresholdRange",
    "thresholdLive",
    "enabled",
    "allowedViewers",
    "historyAuthUser",
    "channelModeAll",
    "channelModeAllowlist",
    "channelAllowlist",
    "allowlistEmptyWarn",
    "channelBlocklist",
    "videoBlocklist",
    "serverRulesBody",
    "preferJapanese",
    "preferJapaneseHint",
    "languageUnknownPolicy",
    "skipMusic",
    "skipMusicHint",
    "blockShorts",
    "blockLive",
    "minDurationSeconds",
    "minDurationEquiv",
    "minWatchedSeconds",
    "minWatchedEquiv",
    "historyAutoScanEnabled",
    "historyAutoScanHours",
    "historyAutoScanMeta",
    "historyAutoForwardEnabled",
    "historyAutoForwardUnknownProgress",
    "historyAutoForwardTrustedAuto",
    "historyAutoForwardMeta",
    "runHistoryAutoScanNow",
    "showStatusToast",
    "save",
    "test",
    "detect",
    "useDetected",
    "pullServerConfig",
    "status",
    "serverChip",
    "openHistory",
    "linkHistory",
    "linkHome",
    "linkQueue",
    "linkLogs",
  ];
  for (const id of ids) elements[id] = makeFakeElement("button", id);
  elements.hostPermissionBanner.hidden = true;
  elements.serverUrlError.hidden = true;
  elements.clearSecret.textContent = "Clear saved secret";
  elements.pullServerConfig.textContent = "Pull from server";
  elements.historyAutoScanHours.value = "6";
  // Give child auto-forward toggles parent containers so indent/opacity can be checked
  const rowUnknown = makeFakeElement("label", "rowAutoForwardUnknown");
  rowUnknown.appendChild(elements.historyAutoForwardUnknownProgress);
  const rowTrusted = makeFakeElement("label", "rowAutoForwardTrusted");
  rowTrusted.appendChild(elements.historyAutoForwardTrustedAuto);

  const store = {
    serverUrl: "https://mac-mini.tail.ts.net",
    webhookSecret: "secret-abc",
    historyAutoScanEnabled: false,
    historyAutoForwardEnabled: false,
    historyAutoForwardUnknownProgress: true,
    historyAutoForwardTrustedAuto: false,
    historyAutoScanHours: 6,
  };

  let permHas = false;
  let inClickStack = false;
  const permRequestCalls = [];
  const runtimeMessages = [];
  let pullResponse = { ok: false, error: "http_401" };
  let fetchMode = "health_ok";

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
    setTimeout: timers.setTimeout,
    clearTimeout: timers.clearTimeout,
    window: { addEventListener() {} },
    document: {
      getElementById: (id) => elements[id] || null,
      createElement: (tag) => makeFakeElement(tag),
      createTextNode: (text) => ({ nodeType: 3, textContent: String(text || "") }),
    },
    browser: {
      permissions: {
        contains: async () => permHas,
        request(arg) {
          permRequestCalls.push({ arg, inClickStack });
          permHas = true;
          return Promise.resolve(true);
        },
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
      },
      runtime: {
        sendMessage(msg) {
          runtimeMessages.push(msg);
          if (msg.type === "PULL_SERVER_YOUTUBE_CONFIG") return Promise.resolve(pullResponse);
          if (msg.type === "HISTORY_AUTOSCAN_RUN") return Promise.resolve({ ok: true, readyCount: 2, unfinishedCount: 1 });
          return Promise.resolve({ ok: true });
        },
      },
      tabs: { query: () => Promise.resolve([]), create: () => Promise.resolve() },
    },
    fetch: () => {
      if (fetchMode === "offline") return Promise.reject(new Error("ECONNREFUSED"));
      return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
    },
  });

  vm.runInContext(readExt("shared.js"), ctx);
  vm.runInContext(readExt("settings.js"), ctx);
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  timers.flushAll();

  // 1. Host permission banner shown on load for remote origin missing permission
  assert.equal(elements.hostPermissionBanner.hidden, false);
  assert.match(elements.hostPermissionText.textContent, /Host permission required for https:\/\/mac-mini\.tail\.ts\.net/);

  // Clicking Grant access requests permission synchronously before any await and hides banner
  inClickStack = true;
  elements.grantHostPermission.dispatch("click");
  inClickStack = false;
  assert.equal(permRequestCalls.length, 1);
  assert.equal(permRequestCalls[0].inClickStack, true);
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  assert.equal(elements.hostPermissionBanner.hidden, true);

  // 2. Child auto-forward toggles disabled & indented when historyAutoForwardEnabled is unchecked;
  //    enabling auto-forward enables children & unifies schedule status text!
  assert.equal(elements.historyAutoForwardUnknownProgress.disabled, true);
  assert.equal(elements.historyAutoForwardTrustedAuto.disabled, true);
  assert.equal(rowUnknown.style.marginLeft, "1.35rem");

  elements.historyAutoForwardEnabled.checked = true;
  elements.historyAutoForwardEnabled.dispatch("change");
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  assert.equal(elements.historyAutoForwardUnknownProgress.disabled, false);
  assert.equal(elements.historyAutoForwardTrustedAuto.disabled, false);
  assert.match(elements.historyAutoScanMeta.textContent, /Scheduled every 6h.*auto-forward/i);

  // 3. Honest Test server on HTTP 401 pull failure (NEVER says "Server OK")
  pullResponse = { ok: false, error: "http_401" };
  inClickStack = true;
  elements.test.dispatch("click");
  inClickStack = false;
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  assert.match(elements.status.textContent, /HTTP 401 — check WEBHOOK_SECRET/);
  assert.doesNotMatch(elements.status.textContent, /Server OK/i);
  assert.equal(elements.status.classList.contains("err"), true);

  // Honest Test server when offline
  fetchMode = "offline";
  elements.test.dispatch("click");
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  assert.match(elements.status.textContent, /Offline — check server URL \/ HTTPS \/ Tailscale/);
  fetchMode = "health_ok";

  // 4. 2-step arming on #clearSecret (1st click arms; 4s resets; 2nd click clears)
  elements.clearSecret.dispatch("click");
  assert.equal(elements.clearSecret.textContent, "Click again to clear secret");
  assert.equal(store.webhookSecret, "secret-abc", "first click must NOT clear secret");
  timers.flushDelay(4000);
  assert.equal(elements.clearSecret.textContent, "Clear saved secret", "4s timer disarms button");

  elements.clearSecret.dispatch("click");
  elements.clearSecret.dispatch("click");
  await new Promise((r) => setImmediate(r));
  assert.equal(store.webhookSecret, "", "second armed click clears secret");

  // 5. 2-step arming + synchronous permission request on #pullServerConfig
  runtimeMessages.length = 0;
  permRequestCalls.length = 0;
  pullResponse = { ok: true, applied: ["channelBlocklist"] };
  elements.pullServerConfig.dispatch("click");
  assert.equal(elements.pullServerConfig.textContent, "Click again to overwrite local lists");
  assert.equal(runtimeMessages.length, 0, "first click only arms");

  inClickStack = true;
  elements.pullServerConfig.dispatch("click");
  inClickStack = false;
  assert.equal(permRequestCalls.length, 1);
  assert.equal(permRequestCalls[0].inClickStack, true, "#pullServerConfig confirming click must request permission synchronously");
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  assert.ok(runtimeMessages.some((m) => m.type === "PULL_SERVER_YOUTUBE_CONFIG" && m.opts && m.opts.force === true));

  // 6. Synchronous permission request on #runHistoryAutoScanNow
  permRequestCalls.length = 0;
  runtimeMessages.length = 0;
  inClickStack = true;
  elements.runHistoryAutoScanNow.dispatch("click");
  inClickStack = false;
  assert.equal(permRequestCalls.length, 1);
  assert.equal(permRequestCalls[0].inClickStack, true, "#runHistoryAutoScanNow must request permission synchronously");
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  assert.ok(runtimeMessages.some((m) => m.type === "HISTORY_AUTOSCAN_RUN"));
});

test("AC-4: Live batch counts, cross-tab staged summary, compact minRow omission, Escape clears #importSearch", async () => {
  // Full page test
  const full = createSharedImportVm({
    compact: false,
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "r1", title: "Ready One", channelId: "UC1111111111111111111111", durationSeconds: 600, percentWatched: 95, decision: "approve" },
          { videoId: "r2", title: "Ready Two", channelId: "UC1111111111111111111111", durationSeconds: 600, percentWatched: 95, decision: "reject" },
        ],
        unfinished: [
          { videoId: "u1", title: "Unf One", channelId: "UC2222222222222222222222", durationSeconds: 900, percentWatched: 40, decision: "approve" },
          { videoId: "u2", title: "Unf Two", channelId: "UC2222222222222222222222", durationSeconds: 900, percentWatched: 40, decision: "reject" },
        ],
      },
    },
  });
  await full.ctx.window.__immersionImport.load();

  // Live total counts across both tabs & explicit other-tab staged indicator
  assert.equal(full.elements.batchLog.textContent, "Log approved (2)");
  assert.equal(full.elements.saveRejects.textContent, "Save rejects (2)");
  assert.match(full.elements.decisionSummary.textContent, /\+1 approve, 1 reject in Unfinished \(included in batch\)/);
  // Full page keeps partial-minute editor (minRow)
  assert.ok(full.elements.importList.querySelector(".import-partial-row"), "full page renders partial-minute row");

  // Escape key clears #importSearch
  full.elements.importSearch.value = "Ready One";
  full.elements.importSearch.dispatch("input");
  assert.equal(full.elements.importList.children.length, 1);
  full.elements.importSearch.dispatch("keydown", { key: "Escape" });
  assert.equal(full.elements.importSearch.value, "");
  assert.equal(full.elements.importSearchClear.hidden, true);
  assert.equal(full.elements.importList.children.length, 2);

  // Compact popup omits partial-minute editor (minRow) & shows compact count on #batchLog
  const compact = createSharedImportVm({
    compact: true,
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "c1", title: "Compact 1", channelId: "UC1111111111111111111111", durationSeconds: 600, percentWatched: 95, decision: "approve" },
          { videoId: "c2", title: "Compact 2", channelId: "UC2222222222222222222222", durationSeconds: 600, percentWatched: 95, decision: "approve" },
        ],
        unfinished: [],
      },
    },
  });
  await compact.ctx.window.__immersionImport.load();
  assert.equal(compact.elements.importList.querySelector(".import-partial-row"), null, "compact popup omits minRow");
  assert.equal(compact.elements.batchLog.textContent, "Log (2)");
});

test("AC-4: #forceQueueTab disabled/rewatch states, watched/minWatched progress-meta, interactive #serverChip, real HTML links & unified auto option", async () => {
  const elements = {
    watchTabHeading: makeFakeElement("span", "watchTabHeading"),
    forceQueueTab: makeFakeElement("button", "forceQueueTab"),
    watchBar: makeFakeElement("i", "watchBar"),
    watchPct: makeFakeElement("span", "watchPct"),
    watchChips: makeFakeElement("div", "watchChips"),
    logStatus: makeFakeElement("span", "logStatus"),
    logStatusGlyph: makeFakeElement("span", "logStatusGlyph"),
    logStatusLabel: makeFakeElement("span", "logStatusLabel"),
    serverChip: makeFakeElement("button", "serverChip"),
    topbarInbox: makeFakeElement("a", "topbarInbox"),
    status: makeFakeElement("div", "status"),
  };
  let openedOptions = 0;
  let healthCalls = 0;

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
    browser: {
      runtime: {
        openOptionsPage: () => { openedOptions++; return Promise.resolve(); },
        sendMessage: () => Promise.resolve({ ok: true }),
      },
      storage: { local: { get: (d) => Promise.resolve(d), set: () => Promise.resolve() } },
    },
    fetch: (url) => {
      if (String(url).includes("/api/health")) healthCalls++;
      return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
    },
  });

  vm.runInContext(readExt("shared.js"), ctx);
  ctx.cachedSettings.serverUrl = "https://tracker.example";
  ctx.cachedSettings.minWatchedSeconds = 300;
  ctx.updateDashboardLinks();
  assert.equal(elements.topbarInbox.href, "https://tracker.example/queue");

  // 1. No active watch -> #forceQueueTab disabled
  ctx.renderWatch(null, 90);
  assert.equal(elements.forceQueueTab.disabled, true);

  // 2. Active watch -> enabled + inline watched / minWatched progress-meta
  ctx.renderWatch({ videoId: "v123", title: "JP", maxRatio: 0.42, watchedSeconds: 190, minWatchedSeconds: 300 }, 90);
  assert.equal(elements.forceQueueTab.disabled, false);
  assert.equal(elements.forceQueueTab.textContent, "Queue this tab now");
  assert.equal(elements.watchPct.textContent, "42% · 3:10 / 5:00 min");

  // 3. Already synced / duplicate -> relabeled "Log rewatch now"
  ctx.renderWatch({ videoId: "v123", title: "JP", maxRatio: 0.95, watchedSeconds: 320, minWatchedSeconds: 300, localStatus: "accepted" }, 90);
  assert.equal(elements.forceQueueTab.disabled, false);
  assert.equal(elements.forceQueueTab.textContent, "Log rewatch now");
  ctx.renderWatch({ videoId: "v123", title: "JP", maxRatio: 0.95, watchedSeconds: 320, minWatchedSeconds: 300, localStatus: "duplicate" }, 90);
  assert.equal(elements.forceQueueTab.textContent, "Log rewatch now");

  // 4. Interactive #serverChip: re-checks health when Online, opens Settings when Offline
  ctx.wireNavButtons();
  ctx.setServerChip("ok", "Online");
  elements.serverChip.dispatch("click");
  await new Promise((r) => setImmediate(r));
  assert.equal(healthCalls, 1);
  assert.equal(openedOptions, 0);

  ctx.setServerChip("err", "Offline");
  elements.serverChip.dispatch("click");
  assert.equal(openedOptions, 1);

  // 5. Static HTML assertions across popup.html, history.html, settings.html
  const popupHtml = readExt("popup.html");
  const historyHtml = readExt("history.html");
  const settingsHtml = readExt("settings.html");

  for (const [name, html] of [["popup.html", popupHtml], ["history.html", historyHtml], ["settings.html", settingsHtml]]) {
    assert.ok(!html.includes('href="#"'), `${name} must not contain dead href="#" links`);
    assert.match(html, /<button[^>]*id="serverChip"/, `${name} must render #serverChip as an interactive button`);
  }
  assert.match(popupHtml, /id="topbarInbox"/);
  assert.match(popupHtml, /href="settings\.html"\s+id="linkSettings"/);
  assert.match(popupHtml, /href="history\.html#activity"\s+id="linkHistory"/);
  assert.match(historyHtml, /href="settings\.html"\s+id="linkSettings"/);
  assert.match(settingsHtml, /href="history\.html#activity"\s+id="linkHistory"/);
  assert.match(settingsHtml, /id="secHistoryAutoScan"/);
  assert.match(settingsHtml, /id="settingsSaveState"/);
  assert.match(settingsHtml, /Auto — match the viewer list/);
});

test("AC-5: zero innerHTML across all extension JS files", () => {
  const jsFiles = fs.readdirSync(EXT_DIR).filter((f) => f.endsWith(".js"));
  assert.ok(jsFiles.length >= 9, "expected all extension .js files to be scanned");
  for (const file of jsFiles) {
    const src = readExt(file);
    assert.equal(/\.innerHTML\b/.test(src), false, `${file} must contain zero .innerHTML`);
  }
});

// ---------------------------------------------------------------------------
// 8. Improvement #10: Yoru Studio Dark Theme, WCAG 2.2 Contrast & Target Sizes,
//    WAI-ARIA APG, Semantic Headings & Tab-Stop Deduplication
// ---------------------------------------------------------------------------

test("#10 AC-1: styles.css uses Yoru Studio dark tokens, WCAG 2.2 AA >= 4.5:1 contrast, search styling, solid focus-visible, Wave 1 #9 components & >= 24px targets", () => {
  const css = readExt("styles.css");

  // 1) Exact Yoru Studio tokens matching app/web/static/app.css
  const expectedTokens = {
    "--paper": "#0b0e14",
    "--paper-2": "#101520",
    "--panel": "#141a26",
    "--panel-2": "#1b2333",
    "--ink": "#eef2f7",
    "--ink-soft": "#cbd5e1",
    "--muted": "#a0b2cb",
    "--faint": "#899bb7",
    "--line": "#232d40",
    "--line-strong": "#313f59",
    "--accent": "#2dd4bf",
    "--accent-hover": "#14b8a6",
    "--accent-ink": "#042f2e",
    "--green": "#34d399",
    "--amber": "#fbbf24",
    "--red": "#fb7185",
    "--blue": "#38bdf8",
  };
  for (const [token, hex] of Object.entries(expectedTokens)) {
    const re = new RegExp(`${token}\\s*:\\s*${hex}\\s*;`, "i");
    assert.match(css, re, `styles.css must define ${token}: ${hex}`);
  }
  assert.doesNotMatch(css, /#f3efe4|#ebe4d4|#fffdf8|#c45c26/i, "retired light paper-desk hex tokens must be removed");
  assert.match(css, /color-scheme\s*:\s*dark/, "styles.css must declare color-scheme: dark");

  // 2) Programmatic WCAG 2.2 AA (>= 4.5:1) contrast verification
  const hexToRgb = (h) => {
    const clean = h.replace("#", "");
    return [
      parseInt(clean.slice(0, 2), 16),
      parseInt(clean.slice(2, 4), 16),
      parseInt(clean.slice(4, 6), 16),
    ];
  };
  const blend = (fg, alpha, bg) => fg.map((c, i) => c * alpha + bg[i] * (1 - alpha));
  const lum = (rgb) => {
    const s = rgb.map((v) => {
      const x = v / 255;
      return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * s[0] + 0.7152 * s[1] + 0.0722 * s[2];
  };
  const contrast = (a, b) => {
    const l1 = lum(a);
    const l2 = lum(b);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  };

  const panel2 = hexToRgb(expectedTokens["--panel-2"]);
  const paper = hexToRgb(expectedTokens["--paper"]);
  const contrastPairs = [
    ["--ink on --panel-2", hexToRgb(expectedTokens["--ink"]), panel2],
    ["--ink-soft on --panel-2", hexToRgb(expectedTokens["--ink-soft"]), panel2],
    ["--muted on --panel-2", hexToRgb(expectedTokens["--muted"]), panel2],
    ["--faint on --panel-2", hexToRgb(expectedTokens["--faint"]), panel2],
    ["--accent on --panel-2", hexToRgb(expectedTokens["--accent"]), panel2],
    ["--accent-ink on --accent", hexToRgb(expectedTokens["--accent-ink"]), hexToRgb(expectedTokens["--accent"])],
    ["--accent-ink on --accent-hover", hexToRgb(expectedTokens["--accent-ink"]), hexToRgb(expectedTokens["--accent-hover"])],
    ["--green on --green-bg", hexToRgb(expectedTokens["--green"]), blend([16, 185, 129], 0.14, panel2)],
    ["--amber on --amber-bg", hexToRgb(expectedTokens["--amber"]), blend([245, 158, 11], 0.14, panel2)],
    ["--red on --red-bg", hexToRgb(expectedTokens["--red"]), blend([244, 63, 94], 0.16, panel2)],
    ["--blue on --blue-bg", hexToRgb(expectedTokens["--blue"]), blend([56, 189, 248], 0.14, panel2)],
    ["--paper on --green (filled)", paper, hexToRgb(expectedTokens["--green"])],
    ["--paper on --amber (filled)", paper, hexToRgb(expectedTokens["--amber"])],
    ["--paper on --red (filled)", paper, hexToRgb(expectedTokens["--red"])],
    ["--paper on --blue (filled)", paper, hexToRgb(expectedTokens["--blue"])],
  ];
  for (const [label, fg, bg] of contrastPairs) {
    const ratio = contrast(fg, bg);
    assert.ok(ratio >= 4.5, `${label} contrast ${ratio.toFixed(2)} must be >= 4.5:1`);
  }

  // 3) Search input styled & high-contrast solid :focus-visible outline on form fields
  assert.match(css, /input\[type="search"\]/, "styles.css must style input[type=\"search\"]");
  assert.match(
    css,
    /input:focus-visible,\s*textarea:focus-visible,\s*select:focus-visible\s*\{[^}]*outline:\s*2px solid var\(--accent\)/,
    "form controls must have solid 2px var(--accent) :focus-visible outline"
  );
  assert.doesNotMatch(
    css,
    /input:focus[^{]*\{[^}]*outline:\s*[^;]*rgba\(/,
    "input:focus must not drown focus ring with faint rgba outline"
  );

  // 4) All Wave 1 #9 components styled
  for (const selector of [
    "#settingsSaveState",
    "#serverUrlError",
    "#hostPermissionBanner",
    "#allowlistEmptyWarn",
    "#serverRulesSummary",
    "#topbarInbox",
    "button#serverChip.server-chip",
    ".undo-btn",
    ".dismiss-btn",
    ".status-line.has-undo",
    "#rowAutoForwardUnknown",
    "#rowAutoForwardTrusted",
  ]) {
    assert.ok(css.includes(selector), `styles.css must style ${selector}`);
  }

  // 5) WCAG 2.2 SC 2.5.8 minimum target sizes (>= 24px x 24px) on compact controls
  const targetSelectors = [
    "body.popup .import-decision button",
    ".history-list .row-actions button",
    ".queue-banner button",
    ".header-actions button",
    ".import-partial-input",
    ".undo-btn",
    ".dismiss-btn",
  ];
  for (const sel of targetSelectors) {
    const escaped = sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const blockMatch = css.match(new RegExp(escaped + "\\s*\\{([^}]*)\\}"));
    assert.ok(blockMatch, `expected CSS rule block for ${sel}`);
    const body = blockMatch[1];
    assert.match(body, /min-height:\s*24px/, `${sel} must set min-height: 24px`);
    assert.match(body, /min-width:\s*24px/, `${sel} must set min-width: 24px`);
  }
});

test("#10 AC-1 & AC-2: dark color-scheme meta, privacy.html .page-shell, headings, status live regions, range aria-label, progressbar & tabpanel ARIA", () => {
  const popupHtml = readExt("popup.html");
  const settingsHtml = readExt("settings.html");
  const historyHtml = readExt("history.html");
  const privacyHtml = readExt("privacy.html");

  for (const [name, html] of [
    ["popup.html", popupHtml],
    ["settings.html", settingsHtml],
    ["history.html", historyHtml],
    ["privacy.html", privacyHtml],
  ]) {
    assert.match(
      html,
      /<meta\s+name="color-scheme"\s+content="dark"\s*\/>/,
      `${name} must declare dark color-scheme meta`
    );
    assert.match(html, /<h1[\s>]/, `${name} must contain a semantic <h1>`);
    assert.match(html, /<h2[\s>]/, `${name} must contain semantic <h2> headings`);
  }

  // privacy.html wrapped in .page-shell
  assert.match(privacyHtml, /class="page-shell"/, "privacy.html must wrap content in .page-shell");

  // Status live regions
  assert.match(popupHtml, /id="status"[^>]*role="status"[^>]*aria-live="polite"/);
  assert.match(popupHtml, /id="importStatus"[^>]*role="status"[^>]*aria-live="polite"/);
  assert.match(settingsHtml, /id="status"[^>]*role="status"[^>]*aria-live="polite"/);
  assert.match(historyHtml, /id="status"[^>]*role="status"[^>]*aria-live="polite"/);
  assert.match(historyHtml, /id="importStatus"[^>]*role="status"[^>]*aria-live="polite"/);

  // Settings #thresholdRange aria-label
  assert.match(
    settingsHtml,
    /id="thresholdRange"[^>]*aria-label="Minimum watch threshold percentage"/
  );

  // Popup .progress progressbar ARIA
  assert.match(
    popupHtml,
    /class="progress"[^>]*role="progressbar"[^>]*aria-valuemin="0"[^>]*aria-valuemax="100"[^>]*aria-valuenow="0"[^>]*aria-label="Video watch progress"/
  );

  // History page & candidate tabs static roving tabindex + aria-controls="importPanel" + tabpanel wrapper
  assert.match(historyHtml, /id="pageTabActivity"[^>]*tabindex="0"/);
  assert.match(historyHtml, /id="pageTabImport"[^>]*tabindex="-1"/);
  assert.match(historyHtml, /id="tabReady"[^>]*aria-controls="importPanel"[^>]*tabindex="0"/);
  assert.match(historyHtml, /id="tabUnfinished"[^>]*aria-controls="importPanel"[^>]*tabindex="-1"/);
  assert.match(historyHtml, /id="importPanel"[^>]*role="tabpanel"/);

  // No inline style hacks left in history.html search row or topbar serverChip
  assert.doesNotMatch(historyHtml, /id="importSearch"[^>]*style=/);
  assert.doesNotMatch(popupHtml, /id="topbarInbox"[^>]*style=/);
  assert.doesNotMatch(popupHtml, /id="serverChip"[^>]*style=/);
  assert.doesNotMatch(settingsHtml, /id="serverChip"[^>]*style=/);
  assert.doesNotMatch(historyHtml, /id="serverChip"[^>]*style=/);
});

test("#10 AC-2 runtime: shared.js updates progressbar aria-valuenow & #serverChip aria-label; import.js deduplicates thumbWrap focus & sets descriptive full-page button aria-labels", async () => {
  // Part A: shared.js progressbar aria-valuenow + #serverChip aria-label
  const progress = makeFakeElement("div", "watchProgress");
  progress.setAttribute("role", "progressbar");
  progress.setAttribute("aria-valuenow", "0");
  const bar = makeFakeElement("i", "watchBar");
  progress.appendChild(bar);

  const elements = {
    watchProgress: progress,
    watchBar: bar,
    watchPct: makeFakeElement("span", "watchPct"),
    watchChips: makeFakeElement("div", "watchChips"),
    logStatus: makeFakeElement("span", "logStatus"),
    logStatusGlyph: makeFakeElement("span", "logStatusGlyph"),
    logStatusLabel: makeFakeElement("span", "logStatusLabel"),
    forceQueueTab: makeFakeElement("button", "forceQueueTab"),
    serverChip: makeFakeElement("button", "serverChip"),
  };

  const sharedCtx = vm.createContext({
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
    browser: {
      storage: { local: { get: (d) => Promise.resolve(d), set: () => Promise.resolve() } },
      runtime: { sendMessage: () => Promise.resolve({ ok: true }) },
    },
  });

  vm.runInContext(readExt("shared.js"), sharedCtx);

  sharedCtx.renderWatch({ videoId: "vidA", title: "JP Video", maxRatio: 0.67, watchedSeconds: 400, minWatchedSeconds: 300 }, 90);
  assert.equal(progress.getAttribute("aria-valuenow"), "67");

  sharedCtx.renderWatch(null, 90);
  assert.equal(progress.getAttribute("aria-valuenow"), "0");

  sharedCtx.setServerChip("ok", "Online");
  assert.match(elements.serverChip.getAttribute("aria-label"), /Tracker server status: Online — click to refresh/);

  sharedCtx.setServerChip("err", "Offline");
  assert.match(elements.serverChip.getAttribute("aria-label"), /Tracker server status: Offline — click to open Settings/);

  // Part B: import.js thumbWrap tabindex="-1" aria-hidden="true", tabpanel aria-labelledby, full-page button aria-labels
  const h = createSharedImportVm({
    compact: false,
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          {
            videoId: "a11y1",
            title: "日本語ポッドキャスト Ep 12",
            channelId: "UCa11y000000000000000001",
            channelTitle: "Nihongo Podcast",
            durationSeconds: 900,
            percentWatched: 95,
          },
        ],
        unfinished: [
          {
            videoId: "a11y2",
            title: "途中までの動画",
            channelId: "UCa11y000000000000000002",
            channelTitle: "Kana Vlog",
            durationSeconds: 1200,
            percentWatched: 40,
          },
        ],
      },
    },
  });
  // Register #importPanel so updateTabChrome syncs aria-labelledby
  const importPanel = makeFakeElement("div", "importPanel");
  h.elements.importPanel = importPanel;

  await h.ctx.window.__immersionImport.load();
  assert.equal(importPanel.getAttribute("aria-labelledby"), "tabReady");

  const row = h.elements.importList.children[0];
  const thumb = row.querySelector("a.import-thumb-link");
  assert.ok(thumb, "thumbnail link rendered");
  assert.equal(thumb.getAttribute("tabindex"), "-1", "thumbWrap must be removed from Tab order");
  assert.equal(thumb.getAttribute("aria-hidden"), "true", "thumbWrap must be aria-hidden");

  const decisionGroup = row.querySelector(".import-decision");
  assert.ok(decisionGroup, "decision group rendered");
  const decisionBtns = decisionGroup.querySelectorAll("button");
  const labels = decisionBtns.map((b) => b.getAttribute("aria-label"));
  assert.ok(
    labels.some((l) => l === "Approve 日本語ポッドキャスト Ep 12"),
    "Approve button must include video title in aria-label"
  );
  assert.ok(
    labels.some((l) => l === "Reject 日本語ポッドキャスト Ep 12"),
    "Reject button must include video title in aria-label"
  );
  assert.ok(
    labels.some((l) => l === "Skip 日本語ポッドキャスト Ep 12"),
    "Skip button must include video title in aria-label"
  );

  const blockBtn = row.querySelector("button.import-ch-block");
  const trustBtn = row.querySelector("button.import-ch-trust");
  assert.equal(blockBtn.getAttribute("aria-label"), "Block channel Nihongo Podcast");
  assert.equal(trustBtn.getAttribute("aria-label"), "Trust channel Nihongo Podcast");

  // Switching to Unfinished tab updates #importPanel aria-labelledby
  h.ctx.setActiveTab("unfinished");
  assert.equal(importPanel.getAttribute("aria-labelledby"), "tabUnfinished");
});

// ---------------------------------------------------------------------------
// 8b. Final polish: dismissLocalEntry Undo restores dismissed entry to ytLocalLog
// ---------------------------------------------------------------------------

test("dismissLocalEntry offers Undo that restores dismissed entry into ytLocalLog without innerHTML", async () => {
  const errEntry = {
    key: "vidErr1:1700000000000",
    videoId: "vidErr1",
    title: "日本語ニュースエラー",
    status: "error",
    lastError: "http_502",
    finishedAt: "2026-12-28T10:00:00.000Z",
    durationSeconds: 600,
    maxRatio: 0.95,
  };
  let localLog = [errEntry];
  const elements = {
    status: makeFakeElement("div", "status"),
    historyList: makeFakeElement("ul", "historyList"),
    queueBanner: makeFakeElement("div", "queueBanner"),
    queueBannerText: makeFakeElement("span", "queueBannerText"),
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
    setTimeout: () => 1,
    clearTimeout() {},
    window: { __activityRenderOpts: { limit: 10 } },
    document: {
      getElementById: (id) => elements[id] || null,
      createElement: (tag) => makeFakeElement(tag),
      createTextNode: (text) => ({ nodeType: 3, textContent: String(text || "") }),
    },
    chrome: {
      runtime: {
        sendMessage: (msg) => {
          if (msg.type === "LOCAL_LOG_DISMISS") {
            localLog = localLog.filter((e) => e.key !== msg.key);
            return Promise.resolve({ ok: true });
          }
          if (msg.type === "LOCAL_LOG_LIST") {
            return Promise.resolve({
              ok: true,
              entries: localLog.slice(),
              pendingCount: 0,
              errorCount: localLog.filter((e) => e.status === "error").length,
            });
          }
          return Promise.resolve({ ok: true });
        },
      },
      storage: {
        local: {
          get: (req) => {
            const out = Object.assign({}, req);
            if (Object.prototype.hasOwnProperty.call(out, "ytLocalLog")) {
              out.ytLocalLog = localLog.slice();
            }
            return Promise.resolve(out);
          },
          set: (patch) => {
            if (patch && Array.isArray(patch.ytLocalLog)) {
              localLog = patch.ytLocalLog.slice();
            }
            return Promise.resolve();
          },
        },
      },
    },
    fetch: () => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve([]) }),
  });

  vm.runInContext(readExt("shared.js"), ctx);
  await ctx.loadLocalActivity();
  assert.equal(ctx.lastLocalEntries.length, 1);

  const triggerBtn = makeFakeElement("button");
  triggerBtn.textContent = "Dismiss";
  await ctx.dismissLocalEntry(errEntry.key, triggerBtn);

  assert.equal(localLog.length, 0, "dismiss removes entry from ytLocalLog");
  assert.equal(triggerBtn.disabled, false, "trigger button restored after dismiss");
  assert.equal(triggerBtn.getAttribute("aria-busy"), null);

  const undoBtn = elements.status.querySelector("button");
  assert.ok(undoBtn, "Undo button rendered in #status after dismissLocalEntry");
  assert.equal(undoBtn.textContent, "Undo");

  // Click Undo -> restores exact entry back into ytLocalLog
  await undoBtn.dispatch("click");
  await new Promise((r) => setImmediate(r));
  assert.equal(localLog.length, 1, "Undo restores dismissed entry into ytLocalLog");
  assert.equal(localLog[0].key, errEntry.key);
  assert.equal(localLog[0].title, errEntry.title);
  assert.match(elements.status.textContent, /Restored dismissed local item/);
});

// ---------------------------------------------------------------------------
// 9. Syntax check (node --check) on every .js file under extension/
// ---------------------------------------------------------------------------

test("node --check passes on every extension .js file", () => {
  const files = fs.readdirSync(EXT_DIR).filter((f) => f.endsWith(".js"));
  assert.ok(files.length >= 9);
  for (const file of files) {
    const full = path.join(EXT_DIR, file);
    execFileSync(process.execPath, ["--check", full], { stdio: "pipe" });
  }
});
