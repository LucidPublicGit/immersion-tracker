const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const EXT_DIR = path.join(__dirname, "..", "extension");
const langFilter = require(path.join(EXT_DIR, "lang-filter.js"));

function createContentHarness(opts = {}) {
  const store = Object.assign(
    {
      serverUrl: "https://tracker.example",
      webhookSecret: "sec",
      threshold: 0.9,
      enabled: true,
      allowedViewers: "",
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
      showStatusToast: true,
      trustedChannels: [],
      serverYoutubeRules: null,
    },
    opts.storage || {}
  );

  let nowMs = opts.startNowMs || 1_700_000_000_000;
  let nextTimerId = 1;
  const timers = new Map();
  let intervalFn = null;

  function fakeSetTimeout(fn, delay) {
    const id = nextTimerId++;
    timers.set(id, { fn, runAt: nowMs + Math.max(0, Number(delay) || 0) });
    return id;
  }
  function fakeClearTimeout(id) {
    timers.delete(id);
  }
  function advanceTime(ms) {
    const target = nowMs + ms;
    while (true) {
      let nextId = null;
      let nextRunAt = Infinity;
      for (const [id, entry] of timers.entries()) {
        if (entry.runAt <= target && entry.runAt < nextRunAt) {
          nextRunAt = entry.runAt;
          nextId = id;
        }
      }
      if (nextId == null) break;
      const entry = timers.get(nextId);
      timers.delete(nextId);
      nowMs = entry.runAt;
      entry.fn();
    }
    nowMs = target;
  }

  class FakeDate extends Date {
    constructor(...args) {
      if (args.length === 0) super(nowMs);
      else super(...args);
    }
    static now() {
      return nowMs;
    }
  }

  const elementsById = new Map();
  const createdElements = [];
  const docListeners = {};
  const winListeners = {};
  const storageChangeListeners = [];
  let runtimeMessageListener = null;

  function makeElement(tag) {
    const listeners = {};
    const el = {
      tagName: String(tag || "DIV").toUpperCase(),
      id: "",
      type: "",
      tabIndex: 0,
      hidden: false,
      title: "",
      textContent: "",
      style: {},
      attrs: {},
      children: [],
      parentNode: null,
      parentElement: null,
      setAttribute(k, v) {
        this.attrs[k] = String(v);
        if (k === "id") this.id = String(v);
      },
      getAttribute(k) {
        return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : "";
      },
      addEventListener(type, fn) {
        listeners[type] = listeners[type] || [];
        listeners[type].push(fn);
      },
      dispatch(type, evt) {
        const e = Object.assign(
          { target: el, preventDefault() {}, stopPropagation() {} },
          evt || {}
        );
        for (const fn of listeners[type] || []) fn(e);
        return e;
      },
      click() {
        return el.dispatch("click");
      },
      appendChild(child) {
        if (child && child.parentNode && Array.isArray(child.parentNode.children)) {
          const idx = child.parentNode.children.indexOf(child);
          if (idx >= 0) child.parentNode.children.splice(idx, 1);
        }
        if (child) {
          child.parentNode = el;
          child.parentElement = el;
          el.children.push(child);
          if (child.id) elementsById.set(child.id, child);
        }
        return child;
      },
    };
    createdElements.push(el);
    return el;
  }

  const videoEl = opts.video || {
    tagName: "VIDEO",
    currentTime: 0,
    duration: 1200,
    paused: false,
    ended: false,
    playbackRate: 1,
  };

  let currentHref = opts.href || "https://www.youtube.com/watch?v=testVid1234";
  const sentMessages = [];
  const runtimeHandler =
    opts.onSendMessage ||
    ((msg) => {
      if (msg.type === "LOCAL_LOG_STATUS") return Promise.resolve({ ok: true, entry: null });
      if (msg.type === "YOUTUBE_PROGRESS") return Promise.resolve({ ok: true });
      if (msg.type === "YOUTUBE_COMPLETE") {
        return Promise.resolve({
          ok: true,
          body: { accepted: true },
          entry: {
            videoId: msg.payload.video_id,
            status: "accepted",
            key: "k1",
            logId: 42,
          },
        });
      }
      return Promise.resolve({ ok: true });
    });

  const documentElement = makeElement("html");
  const initialFsEl = opts.startFullscreen ? makeElement("div") : opts.fullscreenElement || null;
  let fullscreenEl = initialFsEl;
  let reducedMotion = !!opts.reducedMotion;

  const document = {
    title: (opts.title || "日本語のテスト動画") + " - YouTube",
    documentElement,
    body: documentElement,
    get fullscreenElement() {
      return fullscreenEl;
    },
    createElement: makeElement,
    getElementById(id) {
      return elementsById.get(id) || null;
    },
    querySelector(sel) {
      if (sel === "video") return videoEl;
      if (sel.includes("h1")) return { textContent: opts.title || "日本語のテスト動画" };
      if (sel.includes("ytd-video-owner-renderer")) {
        return {
          textContent: opts.channelTitle || "日本語チャンネル",
          getAttribute: () => opts.channelHref || "/channel/UCjpChannel123456789012",
        };
      }
      return null;
    },
    querySelectorAll() {
      return [];
    },
    addEventListener(type, fn) {
      docListeners[type] = docListeners[type] || [];
      docListeners[type].push(fn);
    },
  };

  const windowObj = {
    matchMedia(query) {
      return {
        matches:
          String(query || "").includes("prefers-reduced-motion: reduce") && reducedMotion,
      };
    },
    addEventListener(type, fn) {
      winListeners[type] = winListeners[type] || [];
      winListeners[type].push(fn);
    },
  };

  const api = {
    storage: {
      local: {
        get(defaults) {
          const out = {};
          for (const k of Object.keys(defaults || {})) {
            out[k] = Object.prototype.hasOwnProperty.call(store, k) ? store[k] : defaults[k];
          }
          return Promise.resolve(out);
        },
      },
      onChanged: {
        addListener(fn) {
          storageChangeListeners.push(fn);
        },
      },
    },
    runtime: {
      sendMessage(msg) {
        sentMessages.push(msg);
        return Promise.resolve(runtimeHandler(msg));
      },
      onMessage: {
        addListener(fn) {
          runtimeMessageListener = fn;
        },
      },
    },
  };

  const ctx = vm.createContext({
    URL,
    Date: FakeDate,
    console: { info: () => {}, warn: () => {}, error: () => {} },
    setTimeout: fakeSetTimeout,
    clearTimeout: fakeClearTimeout,
    setInterval(fn) {
      intervalFn = fn;
      return 1;
    },
    clearInterval: () => {},
    location: {
      get href() {
        return currentHref;
      },
    },
    document,
    window: windowObj,
    browser: api,
    ImmersionLangFilter: langFilter,
  });

  const src = fs.readFileSync(path.join(EXT_DIR, "content.js"), "utf8");
  vm.runInContext(src, ctx);

  async function flushMicrotasks(n = 6) {
    for (let i = 0; i < n; i++) await Promise.resolve();
  }

  function dispatchVideoMeta(payload) {
    for (const fn of winListeners.message || []) {
      fn({
        source: windowObj,
        data: {
          source: "immersion-tracker-page-bridge",
          type: "VIDEO_META",
          payload,
        },
      });
    }
  }

  function emitStorageChange(changes) {
    for (const [k, v] of Object.entries(changes)) {
      store[k] = v.newValue;
    }
    for (const fn of storageChangeListeners) {
      fn(changes, "local");
    }
  }

  function sendRuntimeToContent(msg) {
    return new Promise((resolve) => {
      runtimeMessageListener(msg, {}, resolve);
    });
  }

  function setFullscreenElement(el) {
    fullscreenEl = el || null;
    for (const fn of docListeners.fullscreenchange || []) {
      fn({ target: document });
    }
  }

  return {
    store,
    videoEl,
    sentMessages,
    createdElements,
    documentElement,
    initialFsEl,
    makeElement,
    getBadge: () => elementsById.get("immersion-tracker-badge") || null,
    getBadgeMessage: () => {
      const msg = elementsById.get("immersion-tracker-badge-msg");
      if (msg) return msg.textContent;
      const b = elementsById.get("immersion-tracker-badge");
      return b ? b.textContent : "";
    },
    getBadgeDismiss: () => elementsById.get("immersion-tracker-badge-dismiss") || null,
    setFullscreenElement,
    setReducedMotion: (v) => {
      reducedMotion = !!v;
    },
    tick: () => intervalFn && intervalFn(),
    advanceTime,
    flushMicrotasks,
    dispatchVideoMeta,
    emitStorageChange,
    sendRuntimeToContent,
    setHref: (h) => {
      currentHref = h;
    },
  };
}

// ---------------------------------------------------------------------------
// 1. Auto-fading toast (4s normal, 8s error, click-to-dismiss, timer reset, toggle)
// ---------------------------------------------------------------------------

test("toast auto-fades after 4s for normal status, resets cleanly on new status, and supports click-to-dismiss", async () => {
  let resolveComplete;
  const h = createContentHarness({
    storage: { minWatchedSeconds: 10, showStatusToast: true },
    onSendMessage(msg) {
      if (msg.type === "YOUTUBE_COMPLETE") {
        return new Promise((resolve) => {
          resolveComplete = resolve;
        });
      }
      return Promise.resolve({ ok: true, entry: null });
    },
  });
  await h.flushMicrotasks();

  // Trigger a manual Force Queue -> shows "LiT · Queued…"
  const fqPromise = h.sendRuntimeToContent({
    type: "FORCE_QUEUE",
    opts: { forceComplete: true },
  });
  await h.flushMicrotasks();

  const badge = h.getBadge();
  assert.ok(badge, "toast element should be created when showStatusToast is true");
  assert.equal(badge.getAttribute("role"), "status");
  assert.equal(badge.getAttribute("aria-live"), "polite");
  assert.equal(badge.getAttribute("aria-atomic"), "true");
  assert.equal(badge.hidden, false);
  assert.equal(badge.style.opacity, "1");
  assert.equal(h.getBadgeMessage(), "LiT · Queued…");
  assert.equal(badge.style.pointerEvents, "auto");

  // At 3000ms (still visible), completion arrives -> resets timer for "LiT · Logged 20 min"
  h.advanceTime(3000);
  assert.equal(badge.hidden, false);

  resolveComplete({
    ok: true,
    body: { accepted: true },
    entry: { videoId: "testVid1234", status: "accepted", key: "k1", logId: 99 },
  });
  await fqPromise;
  await h.flushMicrotasks();

  assert.equal(h.getBadgeMessage(), "LiT · Logged 20 min");
  assert.equal(badge.hidden, false);
  assert.equal(badge.style.opacity, "1");

  // At +1500ms (4500ms since first toast, 1500ms since second): MUST still be visible (no stale timer!)
  h.advanceTime(1500);
  assert.equal(badge.hidden, false);
  assert.equal(badge.style.opacity, "1");

  // At +2500ms more (4000ms since "Logged"): faded & hidden
  h.advanceTime(2500);
  assert.equal(badge.style.opacity, "0");
  assert.equal(badge.hidden, true);

  // Trigger again and test immediate click-to-dismiss
  const fq2 = h.sendRuntimeToContent({
    type: "FORCE_QUEUE",
    opts: { forceComplete: true },
  });
  await h.flushMicrotasks();
  assert.equal(badge.hidden, false);
  badge.click();
  assert.equal(badge.hidden, true);
  assert.equal(badge.style.opacity, "0");
  resolveComplete({ ok: true, entry: { videoId: "testVid1234", status: "accepted" } });
  await fq2;
});

test("error and rejected toasts linger 8s with actionable LiT copy", async () => {
  // 1) HTTP 401 log error
  const hErr = createContentHarness({
    storage: { showStatusToast: true },
    onSendMessage(msg) {
      if (msg.type === "YOUTUBE_COMPLETE") {
        return Promise.resolve({
          ok: false,
          error: "http_401",
          entry: {
            videoId: "testVid1234",
            status: "error",
            serverReason: "http_401",
            key: "k1",
          },
        });
      }
      return Promise.resolve({ ok: true, entry: null });
    },
  });
  await hErr.flushMicrotasks();

  await hErr.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await hErr.flushMicrotasks();

  const errBadge = hErr.getBadge();
  assert.ok(errBadge);
  assert.equal(hErr.getBadgeMessage(), "LiT · Log error (401) — open popup");
  assert.equal(errBadge.hidden, false);

  // Still visible at 5000ms (> 4s normal duration)
  hErr.advanceTime(5000);
  assert.equal(errBadge.hidden, false);
  assert.equal(errBadge.style.opacity, "1");

  // Hidden at 8000ms
  hErr.advanceTime(3000);
  assert.equal(errBadge.style.opacity, "0");
  assert.equal(errBadge.hidden, true);

  // 2) Rejected: non-Japanese also lingers 8s
  const hRej = createContentHarness({
    storage: { showStatusToast: true },
    onSendMessage(msg) {
      if (msg.type === "YOUTUBE_COMPLETE") {
        return Promise.resolve({
          ok: false,
          body: { reason: "non_japanese_language:en" },
          entry: {
            videoId: "testVid1234",
            status: "rejected",
            serverReason: "non_japanese_language:en",
            key: "k2",
          },
        });
      }
      return Promise.resolve({ ok: true, entry: null });
    },
  });
  await hRej.flushMicrotasks();
  await hRej.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await hRej.flushMicrotasks();

  const rejBadge = hRej.getBadge();
  assert.ok(rejBadge);
  assert.equal(hRej.getBadgeMessage(), "LiT · Rejected: non-Japanese");
  assert.equal(rejBadge.hidden, false);

  hRej.advanceTime(5000);
  assert.equal(rejBadge.hidden, false);
  assert.equal(rejBadge.style.opacity, "1");

  hRej.advanceTime(3000);
  assert.equal(rejBadge.style.opacity, "0");
  assert.equal(rejBadge.hidden, true);

  // 3) Queued offline & Logged 18 min copy
  const hCopy = createContentHarness({
    video: { tagName: "VIDEO", currentTime: 1080, duration: 1080, paused: false, ended: true, playbackRate: 1 },
    storage: { showStatusToast: true },
    onSendMessage(msg) {
      if (msg.type === "YOUTUBE_COMPLETE") {
        return Promise.resolve({
          ok: true,
          entry: {
            videoId: "testVid1234",
            status: "pending",
            serverReason: "queued_offline",
            key: "k3",
          },
        });
      }
      return Promise.resolve({ ok: true, entry: null });
    },
  });
  await hCopy.flushMicrotasks();
  await hCopy.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await hCopy.flushMicrotasks();
  assert.equal(hCopy.getBadgeMessage(), "LiT · Queued offline");

  // Complete with 18 min (1080s) duration
  const h18 = createContentHarness({
    video: { tagName: "VIDEO", currentTime: 1080, duration: 1080, paused: false, ended: true, playbackRate: 1 },
    storage: { showStatusToast: true },
  });
  await h18.flushMicrotasks();
  await h18.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await h18.flushMicrotasks();
  assert.equal(h18.getBadgeMessage(), "LiT · Logged 18 min");
});

test("toast reparents into document.fullscreenElement on fullscreenchange and back on exit", async () => {
  const h = createContentHarness({ storage: { showStatusToast: true } });
  await h.flushMicrotasks();

  await h.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await h.flushMicrotasks();

  const badge = h.getBadge();
  assert.ok(badge);
  assert.equal(badge.parentNode, h.documentElement, "initially mounted in documentElement");

  const playerFs = h.makeElement("div");
  h.setFullscreenElement(playerFs);
  assert.equal(
    badge.parentNode,
    playerFs,
    "fullscreenchange must reparent toast into document.fullscreenElement"
  );

  h.setFullscreenElement(null);
  assert.equal(
    badge.parentNode,
    h.documentElement,
    "exiting fullscreen must reparent toast back into document.documentElement"
  );

  // Also test creation directly while already fullscreen
  const hFsInit = createContentHarness({
    storage: { showStatusToast: true },
    startFullscreen: true,
  });
  await hFsInit.flushMicrotasks();
  await hFsInit.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await hFsInit.flushMicrotasks();
  assert.equal(
    hFsInit.getBadge().parentNode,
    hFsInit.initialFsEl,
    "toast created during fullscreen mounts directly inside fullscreenElement"
  );
});

test("toast respects prefers-reduced-motion with 0ms transition and instant hide", async () => {
  const h = createContentHarness({
    storage: { showStatusToast: true },
    reducedMotion: true,
  });
  await h.flushMicrotasks();

  await h.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await h.flushMicrotasks();

  const badge = h.getBadge();
  assert.ok(badge);
  assert.equal(badge.style.transition, "opacity 0ms");
  assert.equal(badge.hidden, false);

  // Still fully opaque just before 4000ms (no 250ms fade-out ramp)
  h.advanceTime(3900);
  assert.equal(badge.style.opacity, "1");
  assert.equal(badge.hidden, false);

  // Instant hide at 4000ms
  h.advanceTime(100);
  assert.equal(badge.style.opacity, "0");
  assert.equal(badge.hidden, true);
});

test("toast pauses auto-fade on hover/focus, resumes on leave/blur, and dismisses via button or Escape", async () => {
  const h = createContentHarness({ storage: { showStatusToast: true } });
  await h.flushMicrotasks();

  await h.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await h.flushMicrotasks();

  const badge = h.getBadge();
  const dismissBtn = h.getBadgeDismiss();
  assert.ok(badge && dismissBtn);
  assert.equal(dismissBtn.tagName, "BUTTON");
  assert.equal(dismissBtn.type, "button");
  assert.equal(dismissBtn.getAttribute("aria-label"), "Dismiss notification");
  assert.equal(dismissBtn.textContent, "×");

  // Hover at 2000ms -> pauses auto-fade indefinitely while hovered
  h.advanceTime(2000);
  badge.dispatch("mouseenter");
  h.advanceTime(10_000);
  assert.equal(badge.hidden, false, "toast must stay visible while hovered");
  assert.equal(badge.style.opacity, "1");

  // Mouse leaves -> resumes remaining ~2000ms fade
  badge.dispatch("mouseleave");
  h.advanceTime(1000);
  assert.equal(badge.hidden, false, "still visible midway through resumed timer");
  h.advanceTime(1500);
  assert.equal(badge.hidden, true, "hides after resumed remaining duration");

  // Focus pause + dedicated dismiss button
  await h.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await h.flushMicrotasks();
  assert.equal(badge.hidden, false);
  badge.dispatch("focusin");
  h.advanceTime(10_000);
  assert.equal(badge.hidden, false, "toast must stay visible while focused");
  dismissBtn.click();
  assert.equal(badge.hidden, true, "dedicated dismiss button hides toast immediately");

  // Escape key dismiss when focused
  await h.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await h.flushMicrotasks();
  assert.equal(badge.hidden, false);
  badge.dispatch("keydown", { key: "Escape" });
  assert.equal(badge.hidden, true, "Escape key hides toast immediately");
});

test("showStatusToast=false never creates or shows the on-page badge; live storage toggle hides active toast", async () => {
  const hOff = createContentHarness({
    storage: { showStatusToast: false },
  });
  await hOff.flushMicrotasks();

  await hOff.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await hOff.flushMicrotasks();

  assert.equal(hOff.getBadge(), null, "badge must never be rendered when showStatusToast is false");
  assert.equal(
    hOff.createdElements.filter((el) => el.id === "immersion-tracker-badge").length,
    0
  );

  // Live toggle from true -> false hides an active toast immediately
  const hOn = createContentHarness({ storage: { showStatusToast: true } });
  await hOn.flushMicrotasks();
  await hOn.sendRuntimeToContent({ type: "FORCE_QUEUE", opts: { forceComplete: true } });
  await hOn.flushMicrotasks();
  const badge = hOn.getBadge();
  assert.ok(badge && badge.hidden === false);

  hOn.emitStorageChange({ showStatusToast: { oldValue: true, newValue: false } });
  assert.equal(badge.hidden, true);
});

// ---------------------------------------------------------------------------
// 2. serverYoutubeRules live read in content.js
// ---------------------------------------------------------------------------

test("content.js reads serverYoutubeRules live: blocklist, unblock, trusted channels, skip_music, require_japanese", async () => {
  const h = createContentHarness({
    title: "東京散歩", // pure Kanji, zero kana
    channelTitle: "Tokyo Walk",
    channelHref: "/channel/UCserverRuleTest1234567",
    storage: {
      preferJapanese: false,
      skipMusic: false,
      channelBlocklist: "",
      serverYoutubeRules: {
        channel_blocklist: ["UCserverRuleTest1234567"],
        channel_allowlist: [],
        trusted_channels: [],
        learned_jp_channels: [],
        require_japanese: true,
        skip_music: true,
      },
    },
  });
  await h.flushMicrotasks();
  h.tick();
  h.dispatchVideoMeta({
    videoId: "testVid1234",
    channelId: "UCserverRuleTest1234567",
    channelTitle: "Tokyo Walk",
    title: "東京散歩",
    category: "Entertainment",
    durationSeconds: 1200,
  });
  await h.flushMicrotasks();

  // 1) Blocked by serverYoutubeRules.channel_blocklist
  let status = await h.sendRuntimeToContent({ type: "GET_PAGE_STATUS" });
  assert.equal(status.watch.skipReason, "channel blocked");
  assert.equal(status.watch.channelOnBlocklist, true);

  // 2) Unblocked on server AND added to server trusted_channels -> rescues pure-Kanji title!
  h.store.serverYoutubeRules = {
    channel_blocklist: [],
    channel_allowlist: [],
    trusted_channels: [{ channel_id: "UCserverRuleTest1234567", title: "Tokyo Walk" }],
    learned_jp_channels: [],
    require_japanese: true,
    skip_music: true,
  };
  status = await h.sendRuntimeToContent({ type: "GET_PAGE_STATUS" });
  assert.equal(status.watch.channelOnBlocklist, false);
  assert.equal(status.watch.skipReason, null);
  assert.equal(status.watch.language, "ja");
  assert.equal(status.watch.languageReason, "trusted_channel");

  // 3) Server skip_music=true skips Music category even when local skipMusic=false
  h.dispatchVideoMeta({
    videoId: "testVid1234",
    channelId: "UCserverRuleTest1234567",
    channelTitle: "Tokyo Walk",
    title: "東京散歩",
    category: "Music",
    durationSeconds: 1200,
  });
  status = await h.sendRuntimeToContent({ type: "GET_PAGE_STATUS" });
  assert.equal(status.watch.skipReason, "music category");
  assert.equal(status.watch.filters.skipMusic, true);

  // 4) Server require_japanese=true rejects English audio even when local preferJapanese=false
  h.dispatchVideoMeta({
    videoId: "testVid1234",
    channelId: "UCserverRuleTest1234567",
    channelTitle: "Tokyo Walk",
    title: "English Vlog",
    category: "Entertainment",
    defaultAudioLanguage: "en",
    durationSeconds: 1200,
  });
  status = await h.sendRuntimeToContent({ type: "GET_PAGE_STATUS" });
  assert.equal(status.watch.skipReason, "language: en");
  assert.equal(status.watch.filters.preferJapanese, true);
});

// ---------------------------------------------------------------------------
// 3. True anti-scrub watch-time floor (10s seek-to-95% blocked; 1.5x >= 5m logs)
// ---------------------------------------------------------------------------

test("seeking straight to 95% after 10s does NOT auto-log; watching at 1.5x for >=5 content-min DOES log; Force Queue still works", async () => {
  // Part A: 20-minute video, watch 10s, seek to 95% -> MUST NOT auto-log
  const hScrub = createContentHarness({
    storage: { minWatchedSeconds: 300, threshold: 0.9 },
  });
  await hScrub.flushMicrotasks();
  hScrub.dispatchVideoMeta({
    videoId: "testVid1234",
    channelId: "UCjpChannel123456789012",
    channelTitle: "日本語チャンネル",
    title: "日本語のテスト動画",
    defaultAudioLanguage: "ja",
    durationSeconds: 1200,
  });

  // 5 ticks of 2s at 1x = 10s real watch time
  for (let i = 0; i <= 5; i++) {
    hScrub.videoEl.currentTime = i * 2;
    hScrub.tick();
    await hScrub.flushMicrotasks();
    hScrub.advanceTime(2000);
  }
  // Seek straight to 95% (1140s) and mark ended
  hScrub.videoEl.currentTime = 1140;
  hScrub.videoEl.ended = true;
  hScrub.tick();
  await hScrub.flushMicrotasks();

  const scrubCompletes = hScrub.sentMessages.filter((m) => m.type === "YOUTUBE_COMPLETE");
  assert.equal(scrubCompletes.length, 0, "seeking to 95% after 10s must not trigger auto-log");

  const snap = await hScrub.sendRuntimeToContent({ type: "GET_PAGE_STATUS" });
  assert.ok(snap.watch.watchedSeconds <= 15, "watchedSeconds should reflect true playback (~10s)");
  assert.equal(snap.watch.willLog, false);

  // Manual Force Queue still works despite low watchedContentSeconds
  const forced = await hScrub.sendRuntimeToContent({
    type: "FORCE_QUEUE",
    opts: { forceComplete: true },
  });
  assert.equal(forced.ok, true);
  assert.equal(
    hScrub.sentMessages.filter((m) => m.type === "YOUTUBE_COMPLETE").length,
    1
  );

  // Part B: 20-minute video, watch at 1.5x for 210s wall-clock (= 315s content >= 300s)
  // and reach >= 90% -> MUST auto-log!
  const hSpeed = createContentHarness({
    storage: { minWatchedSeconds: 300, threshold: 0.9 },
  });
  await hSpeed.flushMicrotasks();
  hSpeed.videoEl.playbackRate = 1.5;
  hSpeed.dispatchVideoMeta({
    videoId: "testVid1234",
    channelId: "UCjpChannel123456789012",
    channelTitle: "日本語チャンネル",
    title: "日本語のテスト動画",
    defaultAudioLanguage: "ja",
    durationSeconds: 1200,
  });

  // 106 ticks of 2s wall time at 1.5x = 3s content per tick -> 318s content watched
  for (let i = 0; i <= 106; i++) {
    hSpeed.videoEl.currentTime = i * 3;
    hSpeed.tick();
    hSpeed.advanceTime(2000);
  }
  await hSpeed.flushMicrotasks();
  // Still below 90% ratio -> not logged yet
  assert.equal(hSpeed.sentMessages.filter((m) => m.type === "YOUTUBE_COMPLETE").length, 0);

  // Reach >= 90% (e.g. finished watching to 1085s via natural progression)
  for (let t = 321; t <= 1086; t += 3) {
    hSpeed.videoEl.currentTime = t;
    hSpeed.tick();
    hSpeed.advanceTime(2000);
  }
  await hSpeed.flushMicrotasks();

  const speedCompletes = hSpeed.sentMessages.filter((m) => m.type === "YOUTUBE_COMPLETE");
  assert.equal(speedCompletes.length, 1, "1.5x watching >= 5 content-min should auto-log");
  assert.ok(speedCompletes[0].payload.watched_seconds >= 300);
});

// ---------------------------------------------------------------------------
// 4. Firefox Test server host-permission timing + settings.js showStatusToast
// ---------------------------------------------------------------------------

test("Test server requests host permission synchronously before any await (Firefox gesture)", async () => {
  const source = fs.readFileSync(path.join(EXT_DIR, "settings.js"), "utf8");
  const start = source.indexOf('document.getElementById("test").addEventListener');
  const end = source.indexOf('document.getElementById("detect").addEventListener', start);
  assert.ok(start >= 0 && end > start, "Test server listener slice must exist");

  // Case 1: permission granted synchronously inside click stack -> health check succeeds
  let handler;
  let clicked = true;
  let grantCalls = 0;
  let fetchCalls = 0;
  let chip = null;
  let statusKind = null;
  const ctx1 = vm.createContext({
    document: {
      getElementById: (id) =>
        id === "test" ? { addEventListener: (_, fn) => { handler = fn; } } : null,
    },
    grantConfiguredServer: () => {
      assert.equal(clicked, true, "grantConfiguredServer must run synchronously in click stack");
      grantCalls++;
      return Promise.resolve(true);
    },
    baseUrlFromForm: () => "https://tracker.example",
    setStatus: (_msg, kind) => {
      statusKind = kind || statusKind;
    },
    setServerChip: (kind, text) => {
      chip = { kind, text };
    },
    trackerFetch: async (url) => {
      fetchCalls++;
      assert.equal(url, "https://tracker.example/api/health");
      return { ok: true, status: 200 };
    },
    pullServerAllowlists: async () => true,
  });
  vm.runInContext(source.slice(start, end), ctx1);
  const p1 = handler();
  clicked = false;
  await p1;
  assert.equal(grantCalls, 1);
  assert.equal(fetchCalls, 1);
  assert.deepEqual(chip, { kind: "ok", text: "Online" });
  assert.equal(statusKind, "ok");

  // Case 2: host permission denied -> does not fetch, reports denied
  fetchCalls = 0;
  chip = null;
  const ctx2 = vm.createContext({
    document: {
      getElementById: (id) =>
        id === "test" ? { addEventListener: (_, fn) => { handler = fn; } } : null,
    },
    grantConfiguredServer: () => Promise.resolve(false),
    baseUrlFromForm: () => "https://tracker.example",
    setStatus: (_msg, kind) => {
      statusKind = kind;
    },
    setServerChip: (kind, text) => {
      chip = { kind, text };
    },
    trackerFetch: async () => {
      fetchCalls++;
      return { ok: true };
    },
    pullServerAllowlists: async () => true,
  });
  vm.runInContext(source.slice(start, end), ctx2);
  await handler();
  assert.equal(fetchCalls, 0);
  assert.deepEqual(chip, { kind: "err", text: "denied" });
  assert.equal(statusKind, "err");

  // Case 3: synchronous URL validation throw -> caught cleanly, no fetch
  fetchCalls = 0;
  chip = null;
  const ctx3 = vm.createContext({
    document: {
      getElementById: (id) =>
        id === "test" ? { addEventListener: (_, fn) => { handler = fn; } } : null,
    },
    grantConfiguredServer: () => {
      throw new Error("Use HTTPS for a remote tracker.");
    },
    baseUrlFromForm: () => "http://192.168.1.50:8000",
    setStatus: (_msg, kind) => {
      statusKind = kind;
    },
    setServerChip: (kind, text) => {
      chip = { kind, text };
    },
    trackerFetch: async () => {
      fetchCalls++;
      return { ok: true };
    },
    pullServerAllowlists: async () => true,
  });
  vm.runInContext(source.slice(start, end), ctx3);
  await handler();
  assert.equal(fetchCalls, 0);
  assert.deepEqual(chip, { kind: "err", text: "invalid" });
  assert.equal(statusKind, "err");
});

test("settings.html and settings.js wire showStatusToast directly via storageGet/storageSet with zero innerHTML", async () => {
  const html = fs.readFileSync(path.join(EXT_DIR, "settings.html"), "utf8");
  const settingsJs = fs.readFileSync(path.join(EXT_DIR, "settings.js"), "utf8");
  const contentJs = fs.readFileSync(path.join(EXT_DIR, "content.js"), "utf8");

  assert.ok(html.includes('id="showStatusToast"'), "settings.html should include #showStatusToast");
  assert.equal(/innerHTML/.test(settingsJs), false, "settings.js must not use innerHTML");
  assert.equal(/innerHTML/.test(contentJs), false, "content.js must not use innerHTML");

  // Exercise loadToastSetting in isolation
  const fnStart = settingsJs.indexOf("let toastToggleWired = false;");
  const fnEnd = settingsJs.indexOf("async function load()", fnStart);
  assert.ok(fnStart >= 0 && fnEnd > fnStart);

  const saved = [];
  let changeHandler = null;
  const inputEl = {
    checked: true,
    addEventListener(ev, fn) {
      if (ev === "change") changeHandler = fn;
    },
  };
  const ctx = vm.createContext({
    document: { getElementById: (id) => (id === "showStatusToast" ? inputEl : null) },
    storageGet: async () => ({ showStatusToast: false }),
    storageSet: async (patch) => {
      saved.push(patch);
    },
    setStatus: () => {},
  });
  vm.runInContext(settingsJs.slice(fnStart, fnEnd), ctx);
  await ctx.loadToastSetting();
  assert.equal(inputEl.checked, false, "should load stored false value");

  inputEl.checked = true;
  await changeHandler();
  assert.equal(saved.length, 1);
  assert.equal(saved[0].showStatusToast, true);
});
