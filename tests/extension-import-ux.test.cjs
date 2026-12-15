const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const extensionDir = path.join(__dirname, "..", "extension");
const sharedSource = fs.readFileSync(path.join(extensionDir, "shared.js"), "utf8");
const importSource = fs.readFileSync(path.join(extensionDir, "import.js"), "utf8");
const historyHtml = fs.readFileSync(path.join(extensionDir, "history.html"), "utf8");

class MockClassList {
  constructor(initial = "") {
    this._set = new Set(String(initial || "").split(/\s+/).filter(Boolean));
  }
  add(...names) {
    for (const n of names) if (n) this._set.add(n);
  }
  remove(...names) {
    for (const n of names) this._set.delete(n);
  }
  toggle(name, force) {
    if (force === undefined) {
      if (this._set.has(name)) {
        this._set.delete(name);
        return false;
      }
      this._set.add(name);
      return true;
    }
    if (force) {
      this._set.add(name);
      return true;
    }
    this._set.delete(name);
    return false;
  }
  contains(name) {
    return this._set.has(name);
  }
  toString() {
    return Array.from(this._set).join(" ");
  }
}

class MockElement {
  constructor(tag, id = "") {
    this.tagName = String(tag || "div").toUpperCase();
    this.id = id;
    this.children = [];
    this.parentElement = null;
    this.attributes = {};
    this.dataset = {};
    this.style = {};
    this.listeners = {};
    this.hidden = false;
    this.disabled = false;
    this.value = "";
    this.checked = false;
    this.options = [];
    this._textContent = "";
    this._classList = new MockClassList();
  }
  get className() {
    return this._classList.toString();
  }
  set className(v) {
    this._classList = new MockClassList(v);
  }
  get classList() {
    return this._classList;
  }
  get textContent() {
    return this._textContent;
  }
  set textContent(v) {
    this._textContent = String(v == null ? "" : v);
  }
  get firstChild() {
    return this.children[0] || null;
  }
  set innerHTML(_) {
    throw new Error("innerHTML must not be used");
  }
  appendChild(child) {
    if (child && typeof child === "object") {
      child.parentElement = this;
      this.children.push(child);
    }
    return child;
  }
  removeChild(child) {
    const idx = this.children.indexOf(child);
    if (idx >= 0) this.children.splice(idx, 1);
    return child;
  }
  replaceChildren(...nodes) {
    this.children = [];
    for (const n of nodes) this.appendChild(n);
  }
  setAttribute(k, v) {
    this.attributes[k] = String(v);
    if (k.startsWith("data-")) {
      const camel = k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
      this.dataset[camel] = String(v);
    }
  }
  getAttribute(k) {
    if (k in this.attributes) return this.attributes[k];
    if (k.startsWith("data-")) {
      const camel = k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
      if (camel in this.dataset) return this.dataset[camel];
    }
    return null;
  }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  dispatch(type, event = {}) {
    const list = this.listeners[type] || [];
    const ev = Object.assign({ preventDefault() {}, stopPropagation() {} }, event);
    for (const fn of list) fn(ev);
  }
  querySelector(sel) {
    return this.querySelectorAll(sel)[0] || null;
  }
  querySelectorAll(sel) {
    const out = [];
    const visit = (node) => {
      for (const ch of node.children || []) {
        if (matchesSimpleSelector(ch, sel)) out.push(ch);
        visit(ch);
      }
    };
    visit(this);
    return out;
  }
}

function matchesSimpleSelector(el, sel) {
  if (!el || !el.tagName) return false;
  const s = String(sel || "").trim();
  if (s === "button") return el.tagName === "BUTTON";
  if (s.startsWith(".")) return el.classList.contains(s.slice(1));
  const dotIdx = s.indexOf(".");
  if (dotIdx > 0) {
    const tag = s.slice(0, dotIdx).toUpperCase();
    const cls = s.slice(dotIdx + 1);
    return el.tagName === tag && el.classList.contains(cls);
  }
  return el.tagName === s.toUpperCase();
}

function createMockHarness(opts = {}) {
  const compact = !!opts.compact;
  const storageData = Object.assign(
    {
      serverUrl: opts.serverUrl || "https://tracker.example",
      webhookSecret: opts.webhookSecret || "test-secret-123",
      historyLookbackDays: 7,
      historyApplyFilters: true,
      historyImportCollapsed: true,
      channelBlocklist: "",
      channelAllowlist: "",
      trustedChannels: "",
    },
    opts.storage || {}
  );

  const elements = new Map();
  const makeEl = (tag, id, cls = "") => {
    const el = new MockElement(tag, id);
    if (cls) el.className = cls;
    if (id) elements.set(id, el);
    return el;
  };

  const body = makeEl("body", "", compact ? "popup" : "page");
  const secLogHistory = makeEl("div", "secLogHistory", compact ? "collapsible is-collapsed" : "");
  if (compact) secLogHistory.setAttribute("data-import-compact", "1");
  const toggleLogHistory = makeEl("button", "toggleLogHistory");
  const chevron = makeEl("span", "", "collapse-chevron");
  chevron.textContent = "▸";
  toggleLogHistory.appendChild(chevron);
  const logHistoryBody = makeEl("div", "logHistoryBody");
  logHistoryBody.hidden = compact;

  makeEl("button", "scanHistory");
  makeEl("button", "batchLog");
  if (!compact) makeEl("button", "saveRejects");
  makeEl("button", "approveAll");
  if (!compact) makeEl("button", "rejectAll");
  if (!compact) makeEl("button", "resetDecisions");
  if (!compact) makeEl("button", "tabReady");
  if (!compact) makeEl("button", "tabUnfinished");
  if (!compact) makeEl("span", "readyCount");
  if (!compact) makeEl("span", "unfinishedCount");
  if (!compact) makeEl("p", "tabHint");
  if (!compact) makeEl("span", "reviewCount");
  if (!compact) makeEl("input", "importSearch");
  if (!compact) {
    const clr = makeEl("button", "importSearchClear");
    clr.hidden = true;
  }
  const lookback = makeEl("select", "lookbackDays");
  lookback.value = "7";
  lookback.options = [{ value: "1" }, { value: "3" }, { value: "7" }, { value: "14" }, { value: "30" }];
  const af = makeEl("input", "applyFilters");
  af.checked = true;
  makeEl("div", "scanMeta");
  makeEl("div", "importStatus");
  makeEl("div", "status");
  makeEl("div", "serverChip");
  makeEl("span", "importSectionHint");
  makeEl("span", "decisionSummary");
  const reviewCard = makeEl("div", "reviewCard");
  reviewCard.hidden = true;
  const importList = makeEl("ul", "importList");
  reviewCard.appendChild(importList);
  body.appendChild(secLogHistory);
  body.appendChild(reviewCard);

  const document = {
    body,
    getElementById(id) {
      return elements.get(id) || null;
    },
    createElement(tag) {
      return new MockElement(tag);
    },
    createTextNode(text) {
      return { nodeType: 3, textContent: String(text || "") };
    },
    querySelectorAll(sel) {
      return body.querySelectorAll(sel);
    },
  };

  const fetchCalls = [];
  const runtimeMessages = [];
  const permissionCalls = [];
  let inClickStack = false;

  const browser = {
    storage: {
      local: {
        get(keys) {
          if (keys === null || keys === undefined) return Promise.resolve(Object.assign({}, storageData));
          if (typeof keys === "object" && !Array.isArray(keys)) {
            const out = {};
            for (const k of Object.keys(keys)) {
              out[k] = k in storageData ? storageData[k] : keys[k];
            }
            return Promise.resolve(out);
          }
          return Promise.resolve(Object.assign({}, storageData));
        },
        set(patch) {
          Object.assign(storageData, patch);
          return Promise.resolve();
        },
      },
    },
    permissions: {
      request(arg) {
        permissionCalls.push({ arg, inClickStack });
        if (typeof opts.permissionResult === "function") {
          return Promise.resolve(opts.permissionResult(arg, inClickStack));
        }
        return Promise.resolve(opts.permissionResult !== false);
      },
    },
    runtime: {
      sendMessage(msg) {
        runtimeMessages.push(msg);
        if (typeof opts.onRuntimeMessage === "function") {
          return Promise.resolve(opts.onRuntimeMessage(msg));
        }
        if (msg && msg.type === "HISTORY_REJECT") {
          const map = Object.assign({}, storageData.ytHistoryRejectedIds || {});
          for (const vid of msg.videoIds || []) map[vid] = "2026-12-15T00:00:00Z";
          storageData.ytHistoryRejectedIds = map;
          return Promise.resolve({ ok: true, count: (msg.videoIds || []).length });
        }
        if (msg && msg.type === "HISTORY_BATCH_LOG") {
          return Promise.resolve({
            ok: true,
            logged: (msg.items || []).length,
            duplicates: 0,
            failed: 0,
            results: (msg.items || []).map((it) => ({ videoId: it.videoId, ok: true })),
          });
        }
        return Promise.resolve({ ok: true });
      },
    },
    tabs: {
      query() {
        return Promise.resolve([]);
      },
    },
  };

  const fetchFn = (url, options) => {
    fetchCalls.push({ url, options });
    if (typeof opts.onFetch === "function") return opts.onFetch(url, options);
    return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
  };

  const context = vm.createContext({
    URL,
    console,
    setTimeout,
    clearTimeout,
    Date,
    Number,
    String,
    Array,
    Object,
    Set,
    Map,
    Promise,
    Math,
    JSON,
    document,
    window: {},
    browser,
    fetch: fetchFn,
  });

  vm.runInContext(sharedSource, context);
  vm.runInContext(importSource, context);

  return {
    context,
    document,
    elements,
    storageData,
    fetchCalls,
    runtimeMessages,
    permissionCalls,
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

test("compact popup: clicking X immediately persists rejection and removes row without approving", async () => {
  const h = createMockHarness({
    compact: true,
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        lookbackDays: 7,
        applyFilters: true,
        activeTab: "ready",
        candidates: [
          { videoId: "vidA", title: "Video A", channelId: "UC1111111111111111111111", channelTitle: "Ch A", durationSeconds: 600, percentWatched: 95 },
          { videoId: "vidB", title: "Video B", channelId: "UC2222222222222222222222", channelTitle: "Ch B", durationSeconds: 700, percentWatched: 98 },
        ],
        unfinished: [],
      },
    },
  });

  await h.context.window.__immersionImport.load();
  const ul = h.elements.get("importList");
  assert.equal(ul.children.length, 2);

  // Find the X reject button on the first row and click it
  const rejectBtns = ul.children[0]
    .querySelectorAll("button")
    .filter((b) => b.dataset.decision === "reject");
  assert.equal(rejectBtns.length, 1);
  assert.equal(rejectBtns[0].textContent, "✕");

  rejectBtns[0].dispatch("click");
  await new Promise((r) => setTimeout(r, 20));

  // Row immediately removed
  assert.equal(ul.children.length, 1);
  assert.equal(ul.children[0].dataset.vid, "vidB");

  // Rejection persisted in ytHistoryRejectedIds via HISTORY_REJECT
  const rejectMsg = h.runtimeMessages.find((m) => m.type === "HISTORY_REJECT");
  assert.ok(rejectMsg);
  assert.deepEqual(Array.from(rejectMsg.videoIds), ["vidA"]);
  assert.ok(h.storageData.ytHistoryRejectedIds && h.storageData.ytHistoryRejectedIds.vidA);
});

test("compact popup: direct ytHistoryRejectedIds fallback persists when runtimeSend fails", async () => {
  const h = createMockHarness({
    compact: true,
    onRuntimeMessage: () => ({ ok: false, error: "no_runtime" }),
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "vidFallback", title: "Fallback Video", channelId: "UC1111111111111111111111", durationSeconds: 500, percentWatched: 92 },
        ],
        unfinished: [],
      },
    },
  });

  await h.context.window.__immersionImport.load();
  const ul = h.elements.get("importList");
  const rejectBtn = ul.children[0]
    .querySelectorAll("button")
    .find((b) => b.dataset.decision === "reject");
  rejectBtn.dispatch("click");
  await new Promise((r) => setTimeout(r, 20));

  assert.ok(h.storageData.ytHistoryRejectedIds && h.storageData.ytHistoryRejectedIds.vidFallback);
});

test("popup auto-expands Log from history when readyCount > 0 and keeps saved state otherwise", async () => {
  // Case 1: saved collapsed=true, readyCount > 0 -> auto-expands
  const h1 = createMockHarness({
    compact: true,
    storage: {
      historyImportCollapsed: true,
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "vid1", title: "Ready Video", channelId: "UC1111111111111111111111", durationSeconds: 600, percentWatched: 95 },
        ],
        unfinished: [],
      },
    },
  });
  await h1.context.window.__immersionImport.load();
  assert.equal(h1.elements.get("logHistoryBody").hidden, false);
  assert.equal(h1.elements.get("secLogHistory").classList.contains("is-collapsed"), false);
  assert.equal(h1.elements.get("toggleLogHistory").getAttribute("aria-expanded"), "true");

  // Case 2: saved collapsed=true, readyCount === 0 -> stays collapsed
  const h2 = createMockHarness({
    compact: true,
    storage: {
      historyImportCollapsed: true,
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [],
        unfinished: [{ videoId: "u1", title: "Unfinished", durationSeconds: 600, percentWatched: 30 }],
      },
    },
  });
  await h2.context.window.__immersionImport.load();
  assert.equal(h2.elements.get("logHistoryBody").hidden, true);
  assert.equal(h2.elements.get("secLogHistory").classList.contains("is-collapsed"), true);

  // Case 3: saved collapsed=false, readyCount === 0 -> stays expanded
  const h3 = createMockHarness({
    compact: true,
    storage: {
      historyImportCollapsed: false,
      historyScanCache: { at: Date.now(), revision: 3, candidates: [], unfinished: [] },
    },
  });
  await h3.context.window.__immersionImport.load();
  assert.equal(h3.elements.get("logHistoryBody").hidden, false);
});

test("Import rows render Block ch and Trust ch only when channelId is valid, and Block ch hides all rows across tabs + syncs", async () => {
  const h = createMockHarness({
    compact: false,
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "v1", title: "Ep 1", channelId: "UCaaaaaaaaaaaaaaaaaaaaaa", channelTitle: "Noisy Channel", durationSeconds: 600, percentWatched: 95 },
          { videoId: "v2", title: "Ep 2", channelId: "UCaaaaaaaaaaaaaaaaaaaaaa", channelTitle: "Noisy Channel", durationSeconds: 650, percentWatched: 97 },
          { videoId: "v3", title: "No Channel Video", channelId: "", channelTitle: "", durationSeconds: 600, percentWatched: 95 },
          { videoId: "v4", title: "Good JP Video", channelId: "UCbbbbbbbbbbbbbbbbbbbbbb", channelTitle: "JP Channel", durationSeconds: 800, percentWatched: 99 },
        ],
        unfinished: [
          { videoId: "u1", title: "Noisy Unfinished", channelId: "UCaaaaaaaaaaaaaaaaaaaaaa", channelTitle: "Noisy Channel", durationSeconds: 900, percentWatched: 20 },
          { videoId: "u2", title: "Other Unfinished", channelId: "UCcccccccccccccccccccccc", channelTitle: "Other", durationSeconds: 900, percentWatched: 20 },
        ],
      },
    },
  });

  await h.context.window.__immersionImport.load();
  const ul = h.elements.get("importList");
  assert.equal(ul.children.length, 4);

  // Row without channelId has no Block ch / Trust ch buttons
  const noChRow = ul.children.find((li) => li.dataset.vid === "v3");
  assert.equal(noChRow.querySelectorAll("button.import-ch-block").length, 0);
  assert.equal(noChRow.querySelectorAll("button.import-ch-trust").length, 0);

  // Click Block ch on v1 inside a click stack
  const blockBtn = ul.children[0].querySelector("button.import-ch-block");
  assert.ok(blockBtn);
  assert.equal(blockBtn.textContent, "Block ch");

  h.runInClick(() => blockBtn.dispatch("click"));
  await new Promise((r) => setTimeout(r, 25));

  // Permission was requested synchronously before leaving the click stack!
  assert.equal(h.permissionCalls.length, 1);
  assert.equal(h.permissionCalls[0].inClickStack, true);

  // All rows from UCaaa... removed from BOTH ready and unfinished
  assert.equal(ul.children.length, 2);
  assert.deepEqual(
    ul.children.map((li) => li.dataset.vid),
    ["v3", "v4"]
  );
  assert.equal(h.elements.get("unfinishedCount").textContent, "1");

  // Local channelBlocklist updated
  assert.ok(String(h.storageData.channelBlocklist || "").includes("UCaaaaaaaaaaaaaaaaaaaaaa"));

  // Server webhook POST sent with X-Webhook-Secret
  const ruleCall = h.fetchCalls.find((c) => c.url.endsWith("/api/webhooks/youtube-channel-rule"));
  assert.ok(ruleCall);
  assert.equal(ruleCall.options.method, "POST");
  assert.equal(ruleCall.options.headers["X-Webhook-Secret"], "test-secret-123");
  const body = JSON.parse(ruleCall.options.body);
  assert.deepEqual(body, {
    channel_id: "UCaaaaaaaaaaaaaaaaaaaaaa",
    channel_title: "Noisy Channel",
    action: "block",
    skip_pending: true,
  });
});

test("Trust ch acts local-first, marks Trusted across matching rows, and warns quietly when offline", async () => {
  const h = createMockHarness({
    compact: false,
    onFetch: (url) => {
      if (url.endsWith("/api/webhooks/youtube-channel-rule")) {
        return Promise.reject(new Error("ECONNREFUSED"));
      }
      return Promise.resolve({ ok: true, status: 200, json: async () => ({}) });
    },
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "t1", title: "JP 1", channelId: "UCdddddddddddddddddddddd", channelTitle: "Comprehensible JP", durationSeconds: 600, percentWatched: 95 },
          { videoId: "t2", title: "JP 2", channelId: "UCdddddddddddddddddddddd", channelTitle: "Comprehensible JP", durationSeconds: 600, percentWatched: 95 },
        ],
        unfinished: [],
      },
    },
  });

  await h.context.window.__immersionImport.load();
  const ul = h.elements.get("importList");
  const trustBtn1 = ul.children[0].querySelector("button.import-ch-trust");
  const trustBtn2 = ul.children[1].querySelector("button.import-ch-trust");
  assert.equal(trustBtn1.textContent, "Trust ch");
  assert.equal(trustBtn2.textContent, "Trust ch");

  h.runInClick(() => trustBtn1.dispatch("click"));
  await new Promise((r) => setTimeout(r, 25));

  assert.equal(h.permissionCalls.length, 1);
  assert.equal(h.permissionCalls[0].inClickStack, true);

  // Both rows from the same channel show Trusted state immediately
  assert.equal(trustBtn1.textContent, "Trusted");
  assert.equal(trustBtn1.disabled, true);
  assert.equal(trustBtn2.textContent, "Trusted");
  assert.equal(trustBtn2.disabled, true);

  // Persisted locally
  assert.ok(String(h.storageData.trustedChannels || "").includes("UCdddddddddddddddddddddd"));

  // Quiet non-blocking warning (not hard error)
  const statusEl = h.elements.get("importStatus");
  assert.match(statusEl.textContent, /offline/i);
  assert.equal(statusEl.classList.contains("err"), false);
});

test("full-page search filter filters by title and channel name while preserving #approveAll", async () => {
  assert.match(historyHtml, /id="importSearch"/);
  assert.match(historyHtml, /id="approveAll"/);

  const h = createMockHarness({
    compact: false,
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "s1", title: "日本語ポッドキャスト #1", channelId: "UC1111111111111111111111", channelTitle: "Yuyu Nihongo", durationSeconds: 600, percentWatched: 95 },
          { videoId: "s2", title: "Tokyo Vlog", channelId: "UC2222222222222222222222", channelTitle: "Kenshin", durationSeconds: 600, percentWatched: 95 },
          { videoId: "s3", title: "Grammar Lesson", channelId: "UC1111111111111111111111", channelTitle: "Yuyu Nihongo", durationSeconds: 600, percentWatched: 95 },
        ],
        unfinished: [],
      },
    },
  });

  await h.context.window.__immersionImport.load();
  const ul = h.elements.get("importList");
  const searchInput = h.elements.get("importSearch");
  const searchClear = h.elements.get("importSearchClear");
  const approveAllBtn = h.elements.get("approveAll");

  // Filter by channel name
  searchInput.value = "yuyu";
  searchInput.dispatch("input");
  assert.equal(searchClear.hidden, false);
  assert.equal(ul.children.length, 2);
  assert.deepEqual(
    ul.children.map((li) => li.dataset.vid),
    ["s1", "s3"]
  );

  // Approve all approves only the visible filtered rows
  approveAllBtn.dispatch("click");
  assert.equal(ul.children[0].dataset.decision, "approve");
  assert.equal(ul.children[1].dataset.decision, "approve");

  // Clear search restores all 3 rows, with s2 still pending
  searchClear.dispatch("click");
  assert.equal(searchInput.value, "");
  assert.equal(ul.children.length, 3);
  const rowS2 = ul.children.find((li) => li.dataset.vid === "s2");
  assert.equal(rowS2.dataset.decision, "pending");

  // Filter by title with no match shows friendly empty state
  searchInput.value = "nonexistent-xyz";
  searchInput.dispatch("input");
  assert.equal(ul.children.length, 1);
  assert.equal(ul.children[0].className, "empty");
  assert.match(ul.children[0].textContent, /nonexistent-xyz/);
});

test("shared.js onToggleChannel syncs block/allow to server local-first with click-stack permission", async () => {
  const h = createMockHarness({
    compact: true,
    storage: {
      serverUrl: "https://tracker.example",
      webhookSecret: "sec-xyz",
    },
  });

  await h.context.loadSettingsIntoCache();
  h.context.lastWatch = {
    videoId: "w1",
    channelId: "UCeeeeeeeeeeeeeeeeeeeeee",
    channelTitle: "Sample Channel",
    channelOnBlocklist: false,
    channelMode: "all",
    channelOnAllowlist: false,
  };

  let p;
  h.runInClick(() => {
    p = h.context.onToggleChannel();
  });
  await p;

  assert.equal(h.permissionCalls.length, 1);
  assert.equal(h.permissionCalls[0].inClickStack, true);
  assert.ok(String(h.storageData.channelBlocklist || "").includes("UCeeeeeeeeeeeeeeeeeeeeee"));

  const blockCall = h.fetchCalls.find((c) => c.url.endsWith("/api/webhooks/youtube-channel-rule"));
  assert.ok(blockCall);
  assert.equal(blockCall.options.headers["X-Webhook-Secret"], "sec-xyz");
  assert.deepEqual(JSON.parse(blockCall.options.body), {
    channel_id: "UCeeeeeeeeeeeeeeeeeeeeee",
    channel_title: "Sample Channel",
    action: "block",
    skip_pending: true,
  });

  // Now toggle back to allow while server is offline -> local succeeds + quiet warning
  h.context.lastWatch.channelOnBlocklist = true;
  const origFetch = h.context.fetch;
  h.context.fetch = () => Promise.reject(new Error("offline"));
  let p2;
  h.runInClick(() => {
    p2 = h.context.onToggleChannel();
  });
  await p2;
  h.context.fetch = origFetch;

  assert.equal(String(h.storageData.channelBlocklist || "").includes("UCeeeeeeeeeeeeeeeeeeeeee"), false);
  assert.ok(String(h.storageData.channelAllowlist || "").includes("UCeeeeeeeeeeeeeeeeeeeeee"));
  const st = h.elements.get("status");
  assert.match(st.textContent, /saved locally/i);
  assert.equal(st.classList.contains("err"), false);
});

test("manual batchLog passes userReviewed: true in HISTORY_BATCH_LOG opts", async () => {
  const h = createMockHarness({
    compact: false,
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          { videoId: "b1", title: "Ready 1", channelId: "UC1111111111111111111111", durationSeconds: 600, percentWatched: 95, decision: "approve" },
        ],
        unfinished: [],
      },
    },
  });

  await h.context.window.__immersionImport.load();
  let p;
  h.runInClick(() => {
    p = h.context.batchLog();
  });
  await p;

  const batchMsg = h.runtimeMessages.find((m) => m.type === "HISTORY_BATCH_LOG");
  assert.ok(batchMsg);
  assert.equal(batchMsg.opts.userReviewed, true);
});

test("import.js has zero innerHTML and renders hostile channel/title as plain text", async () => {
  assert.equal(importSource.includes("innerHTML"), false);

  const h = createMockHarness({
    compact: false,
    storage: {
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          {
            videoId: "xss1",
            title: '<img src=x onerror="alert(1)">',
            channelId: "UC1111111111111111111111",
            channelTitle: "<script>evil()</script>",
            durationSeconds: 600,
            percentWatched: 95,
          },
        ],
        unfinished: [],
      },
    },
  });

  await h.context.window.__immersionImport.load();
  const ul = h.elements.get("importList");
  assert.equal(ul.children.length, 1);
  const titleEl = ul.children[0].querySelector("a.import-title");
  assert.equal(titleEl.textContent, '<img src=x onerror="alert(1)">');
});

test("cached serverYoutubeRules is patched local-first on popup unblock and Import block/trust, and refreshes on server ok", async () => {
  const h = createMockHarness({
    compact: false,
    storage: {
      serverUrl: "https://tracker.example",
      webhookSecret: "sec-sync",
      serverYoutubeRules: {
        channel_blocklist: ["UCserverblocked0000000001", "UCserverblocked0000000002"],
        channel_allowlist: [],
        trusted_channels: [
          { channel_id: "UCservertrusted0000000001", title: "Was Trusted" },
          "UCkeepstrusted00000000002",
        ],
      },
      historyScanCache: {
        at: Date.now(),
        revision: 3,
        candidates: [
          {
            videoId: "m1",
            title: "Trusted turned noisy",
            channelId: "UCservertrusted0000000001",
            channelTitle: "Was Trusted",
            durationSeconds: 600,
            percentWatched: 95,
          },
          {
            videoId: "m2",
            title: "Blocked turned trusted",
            channelId: "UCserverblocked0000000002",
            channelTitle: "Now Good JP",
            durationSeconds: 600,
            percentWatched: 95,
          },
        ],
        unfinished: [],
      },
    },
  });

  await h.context.window.__immersionImport.load();

  // 1) Popup onToggleChannel: unblock server-blocked channel -> immediately removed from serverYoutubeRules.channel_blocklist
  h.context.lastWatch = {
    videoId: "w-unblock",
    channelId: "UCserverblocked0000000001",
    channelTitle: "Unblocked Ch",
    channelOnBlocklist: true,
    channelMode: "all",
    channelOnAllowlist: false,
  };
  let p1;
  h.runInClick(() => {
    p1 = h.context.onToggleChannel();
  });
  await p1;

  assert.equal(
    h.storageData.serverYoutubeRules.channel_blocklist.includes("UCserverblocked0000000001"),
    false
  );
  assert.equal(
    h.storageData.serverYoutubeRules.channel_allowlist.includes("UCserverblocked0000000001"),
    true
  );
  const pullMsg = h.runtimeMessages.find((m) => m.type === "PULL_SERVER_YOUTUBE_CONFIG");
  assert.ok(pullMsg, "successful sync should trigger PULL_SERVER_YOUTUBE_CONFIG");

  // 2) Import Block ch on a server-trusted channel -> immediately removed from serverYoutubeRules.trusted_channels and added to channel_blocklist
  const ul = h.elements.get("importList");
  const blockBtn = ul.children[0].querySelector("button.import-ch-block");
  h.runInClick(() => blockBtn.dispatch("click"));
  await new Promise((r) => setTimeout(r, 25));

  assert.equal(
    h.storageData.serverYoutubeRules.channel_blocklist.includes("UCservertrusted0000000001"),
    true
  );
  const remainingTrustedIds = h.storageData.serverYoutubeRules.trusted_channels.map((x) =>
    typeof x === "string" ? x : x.channel_id
  );
  assert.equal(remainingTrustedIds.includes("UCservertrusted0000000001"), false);
  assert.equal(remainingTrustedIds.includes("UCkeepstrusted00000000002"), true);

  // 3) Import Trust ch on a server-blocked channel -> removed from channel_blocklist and added to trusted_channels
  const trustBtn = ul.children[0].querySelector("button.import-ch-trust");
  h.runInClick(() => trustBtn.dispatch("click"));
  await new Promise((r) => setTimeout(r, 25));

  assert.equal(
    h.storageData.serverYoutubeRules.channel_blocklist.includes("UCserverblocked0000000002"),
    false
  );
  const trustedEntry = h.storageData.serverYoutubeRules.trusted_channels.find(
    (x) => typeof x === "object" && x.channel_id === "UCserverblocked0000000002"
  );
  assert.ok(trustedEntry);
  assert.equal(trustedEntry.title, "Now Good JP");
});
