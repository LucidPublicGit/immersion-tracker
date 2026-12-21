/* eslint-disable no-console */
// #Y2: auto-forward watch history to the /queue Inbox (node --test).
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const ROOT = path.join(__dirname, "..");
const EXT_DIR = path.join(ROOT, "extension");
const read = (f) => fs.readFileSync(path.join(EXT_DIR, f), "utf8");

const TRUSTED_CH = "UCtrustedJp1234567890123";
const BLOCKED_CH = "UCblockedCh1234567890123";

function lockup(id, title, channelId, channelName, durationText, percent) {
  const overlays = [{ thumbnailOverlayTimeStatusRenderer: { text: { simpleText: durationText } } }];
  if (percent != null) {
    overlays.push({ thumbnailOverlayResumePlaybackRenderer: { percentDurationWatched: percent } });
  }
  const meta = {
    title: { content: title },
    contentMetadata: { metadataRows: [{ metadataParts: [{ text: { content: channelName } }] }] },
  };
  if (channelId) {
    meta.image = {
      decoratedAvatarViewModel: {
        rendererContext: {
          commandContext: {
            onTap: { innertubeCommand: { browseEndpoint: { browseId: channelId } } },
          },
        },
      },
    };
  }
  return {
    lockupViewModel: {
      contentId: id,
      metadata: { lockupMetadataViewModel: meta },
      contentImage: { thumbnailViewModel: { overlays } },
    },
  };
}

function player(id, title, channelId, author, seconds, extra) {
  return {
    videoDetails: Object.assign(
      { videoId: id, title, channelId, author, lengthSeconds: String(seconds) },
      (extra && extra.details) || {}
    ),
    microformat: { playerMicroformatRenderer: { category: (extra && extra.category) || "Entertainment" } },
    captions: (extra && extra.captions) || undefined,
  };
}

const JA_ASR = {
  playerCaptionsTracklistRenderer: {
    captionTracks: [{ languageCode: "ja", vssId: "a.ja", kind: "asr" }],
  },
};

const HISTORY = {
  contents: {
    itemSectionRenderer: {
      header: { itemSectionHeaderRenderer: { title: { simpleText: "Today" } } },
      contents: [
        lockup("jpReady0001", "日本語のゆっくり雑談だよ", "UCjpReady123456789012345", "JP Ready", "15:00", 96),
        lockup("jpUnknown01", "今日のおしゃべり配信アーカイブです", TRUSTED_CH, "Trusted JP", "20:00", null),
        lockup("jpShort0001", "ちょっとだけのおはなし", "UCjpShort123456789012345", "JP Short", "3:00", 100),
        lockup("enVideo0001", "How I learned to cook pasta", "UCenglish123456789012345", "EN Chef", "12:00", 100),
        lockup("blocked0001", "ブロックされたチャンネルのはなし", BLOCKED_CH, "Blocked JP", "14:00", 100),
      ],
    },
  },
};

const HISTORY_HTML =
  '<html><script>ytcfg.set({"LOGGED_IN":true,"INNERTUBE_API_KEY":"TESTKEY","INNERTUBE_CLIENT_VERSION":"2.20260101.00.00"});' +
  "var ytInitialData = " +
  JSON.stringify(HISTORY) +
  ";</script></html>";

const PLAYERS = {
  jpReady0001: player("jpReady0001", "日本語のゆっくり雑談だよ", "UCjpReady123456789012345", "JP Ready", 900, {
    details: { defaultAudioLanguage: "ja" },
    captions: JA_ASR,
  }),
  jpUnknown01: player("jpUnknown01", "今日のおしゃべり配信アーカイブです", TRUSTED_CH, "Trusted JP", 1200, {
    details: { defaultAudioLanguage: "ja" },
    captions: JA_ASR,
  }),
  jpShort0001: player("jpShort0001", "ちょっとだけのおはなし", "UCjpShort123456789012345", "JP Short", 180, {
    details: { defaultAudioLanguage: "ja" },
    captions: JA_ASR,
  }),
  enVideo0001: player("enVideo0001", "How I learned to cook pasta", "UCenglish123456789012345", "EN Chef", 720, {
    details: { defaultAudioLanguage: "en" },
  }),
  blocked0001: player("blocked0001", "ブロックされたチャンネルのはなし", BLOCKED_CH, "Blocked JP", 840, {
    details: { defaultAudioLanguage: "ja" },
    captions: JA_ASR,
  }),
};

/** Boot background.js in a vm with mocked browser APIs. */
function bootBackground(opts) {
  const o = opts || {};
  const store = Object.assign(
    {
      serverUrl: "http://127.0.0.1:8000",
      webhookSecret: "sec-test",
      enabled: true,
      preferJapanese: true,
      blockLive: true,
      blockShorts: true,
      threshold: 0.9,
      minWatchedSeconds: 300,
      historyAutoForwardEnabled: true,
      historyAutoForwardUnknownProgress: true,
      historyAutoForwardTrustedAuto: false,
    },
    o.store || {}
  );
  const state = {
    store,
    onMessage: null,
    posted: [],
    postedHeaders: [],
    historyUrls: [],
    checkIdsFail: !!o.checkIdsFail,
    serverConfig: o.serverConfig || {
      viewer_allowlist: [],
      channel_allowlist: [],
      channel_blocklist: [BLOCKED_CH],
      trusted_channels: [],
      learned_jp_channels: [TRUSTED_CH],
      completion_threshold: 0.9,
      min_watched_seconds: 300,
      require_japanese: true,
      skip_music: false,
      history_manual_auto_ready: true,
    },
    timeouts: [],
    alarmsCreated: [],
  };
  const chromeMock = {
    runtime: {
      onInstalled: { addListener() {} },
      onStartup: { addListener() {} },
      onMessage: { addListener(fn) { state.onMessage = fn; } },
    },
    action: {
      setIcon: () => Promise.resolve(),
      setTitle: () => Promise.resolve(),
      setBadgeText: () => Promise.resolve(),
      setBadgeBackgroundColor: () => Promise.resolve(),
    },
    alarms: {
      create(name, info) { state.alarmsCreated.push({ name, info }); },
      get: (name) => Promise.resolve(state.alarmsCreated.find((a) => a.name === name) || null),
      clear: () => Promise.resolve(true),
      onAlarm: { addListener() {} },
    },
    storage: {
      local: {
        get: (keys) => {
          if (keys == null) return Promise.resolve(Object.assign({}, store));
          if (typeof keys === "object" && !Array.isArray(keys)) {
            const out = Object.assign({}, keys);
            for (const k of Object.keys(keys)) {
              if (Object.prototype.hasOwnProperty.call(store, k)) {
                out[k] = JSON.parse(JSON.stringify(store[k]));
              }
            }
            return Promise.resolve(out);
          }
          return Promise.resolve(Object.assign({}, store));
        },
        set: (patch) => {
          Object.assign(store, JSON.parse(JSON.stringify(patch)));
          return Promise.resolve();
        },
      },
      onChanged: { addListener() {} },
    },
  };
  const ok = (body) =>
    Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body), text: () => Promise.resolve("") });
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
    setTimeout: (fn, ms) => {
      state.timeouts.push({ fn, ms });
      return state.timeouts.length;
    },
    clearTimeout() {},
    chrome: chromeMock,
    fetch: (url, init) => {
      const s = String(url);
      if (s.includes("/feed/history")) {
        state.historyUrls.push(s);
        return Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve(HISTORY_HTML) });
      }
      if (s.includes("/youtubei/v1/player")) {
        const body = JSON.parse(init.body);
        return ok(PLAYERS[body.videoId] || {});
      }
      if (s.includes("/api/youtube/extension-config")) {
        return ok(state.serverConfig);
      }
      if (s.includes("/api/youtube/check-ids")) {
        if (state.checkIdsFail) return Promise.reject(new Error("Failed to fetch"));
        const body = JSON.parse(init.body);
        return ok({ known: {}, unknown: body.video_ids || [] });
      }
      if (s.includes("/api/webhooks/youtube")) {
        const body = JSON.parse(init.body);
        state.posted.push(body);
        state.postedHeaders.push(init.headers || {});
        return Promise.resolve({
          ok: true,
          status: 201,
          json: () => Promise.resolve({ accepted: true, reason: "logged", log_id: state.posted.length }),
        });
      }
      return ok({});
    },
  });
  vm.runInContext(read("account-select.js"), ctx);
  vm.runInContext(read("lang-filter.js"), ctx);
  vm.runInContext(read("shared.js"), ctx);
  vm.runInContext(read("background.js"), ctx);
  state.ctx = ctx;
  state.send = (msg) => new Promise((resolve) => state.onMessage(msg, null, resolve));
  return state;
}

// ---------------------------------------------------------------------------
// Pure helpers
// ---------------------------------------------------------------------------

function helpers() {
  return bootBackground().ctx.ImmersionAutoForward;
}

function row(over) {
  return Object.assign(
    {
      videoId: "vid00000001",
      title: "日本語",
      channelId: "UCsome12345678901234567",
      channelTitle: "Some",
      durationSeconds: 900,
      percentWatched: 95,
      watchedSeconds: 855,
      isShort: false,
      isLive: false,
      isLiveNow: false,
      language: "ja",
      languageConfidence: "high",
      languageReason: "audio",
      category: "Education",
      watchedAt: "2026-12-14T10:00:00.000Z",
      bucket: "ready",
      unfinishedReason: "",
    },
    over || {}
  );
}

test("selectAutoForwardRows forwards only eligible high-confidence JP rows", () => {
  const AF = helpers();
  const res = {
    ok: true,
    candidates: [
      row({ videoId: "ready000001" }),
      row({ videoId: "medium00001", languageConfidence: "medium" }),
      row({ videoId: "nonja000001", language: "en", languageConfidence: "non_ja" }),
      row({ videoId: "short000001", isShort: true }),
      row({ videoId: "live0000001", isLiveNow: true, isLive: true }),
      row({ videoId: "blocked0001", channelId: "UCblocked1234567890123" }),
      row({ videoId: "tooshort001", durationSeconds: 200, watchedSeconds: 200, percentWatched: 100 }),
      row({ videoId: "handled0001" }),
      row({ videoId: "partial0001", percentWatched: 50 }),
      row({ videoId: "trustmed001", channelId: "UCtrusted1234567890123", languageConfidence: "medium" }),
      row({ videoId: "nochan00001", channelId: "" }),
    ],
    unfinished: [
      row({ videoId: "unkTrust001", channelId: "UCtrusted1234567890123", percentWatched: null, languageConfidence: "low", bucket: "unfinished", unfinishedReason: "progress_unknown" }),
      row({ videoId: "unkHigh0001", percentWatched: null, bucket: "unfinished", unfinishedReason: "progress_unknown" }),
      row({ videoId: "unkLow00001", percentWatched: null, languageConfidence: "low", bucket: "unfinished", unfinishedReason: "progress_unknown" }),
      row({ videoId: "unkNonJa001", channelId: "UCtrusted1234567890123", percentWatched: null, language: "zh", languageConfidence: "non_ja", bucket: "unfinished", unfinishedReason: "progress_unknown" }),
      row({ videoId: "unkShort001", percentWatched: null, durationSeconds: 100, bucket: "unfinished", unfinishedReason: "progress_unknown" }),
      row({ videoId: "partialUnf1", percentWatched: 40, bucket: "unfinished", unfinishedReason: "partial_progress" }),
    ],
  };
  const sel = AF.selectAutoForwardRows(res, {
    handledIds: new Set(["handled0001"]),
    minWatchedSeconds: 300,
    threshold: 0.9,
    trustedChannels: ["uctrusted1234567890123"],
    filterCfg: { channelMode: "all", channelBlocklist: "UCblocked1234567890123", channelAllowlist: "", videoBlocklist: "" },
    includeUnknownProgress: true,
  });
  const ids = Array.from(sel.rows, (r) => r.row.videoId).sort();
  assert.deepEqual(ids, ["ready000001", "trustmed001", "unkHigh0001", "unkTrust001"].sort());
  const unk = Array.from(sel.rows.filter((r) => r.progressUnknown), (r) => r.row.videoId).sort();
  assert.deepEqual(unk, ["unkHigh0001", "unkTrust001"]);
  assert.equal(sel.skipped.noChannel, 1);

  const noUnknown = AF.selectAutoForwardRows(res, {
    handledIds: new Set(),
    minWatchedSeconds: 300,
    threshold: 0.9,
    trustedChannels: [],
    filterCfg: {},
    includeUnknownProgress: false,
  });
  assert.ok(noUnknown.rows.every((r) => !r.progressUnknown));
  assert.ok(noUnknown.skipped.unknownDisabled >= 2);

  // Failed scan → nothing
  assert.equal(AF.selectAutoForwardRows({ ok: false }, {}).rows.length, 0);
});

test("buildAutoForwardPayload marks history_autoscan, user_reviewed=false, language meta, progress_unknown", () => {
  const AF = helpers();
  const viewer = { viewerChannelId: "UCviewer", viewerHandle: "@me" };
  const ready = JSON.parse(JSON.stringify(
    AF.buildAutoForwardPayload({ row: row(), progressUnknown: false, trusted: true }, viewer, { trustedAuto: true })
  ));
  assert.equal(ready.import_source, "history_autoscan");
  assert.equal(ready.user_reviewed, false);
  assert.equal(ready.ratio, 0.95);
  assert.equal(ready.trusted_auto, true);
  assert.equal(ready.detected_language, "ja");
  assert.equal(ready.language_confidence, "high");
  assert.equal(ready.category, "Education");
  assert.equal(ready.viewer_handle, "@me");
  assert.ok(!("progress_unknown" in ready));

  const unknown = JSON.parse(JSON.stringify(
    AF.buildAutoForwardPayload(
      { row: row({ percentWatched: null }), progressUnknown: true, trusted: true },
      viewer,
      { trustedAuto: true }
    )
  ));
  assert.equal(unknown.progress_unknown, true);
  assert.equal(unknown.watched_seconds, 0);
  assert.ok(!("ratio" in unknown));
  assert.ok(!("trusted_auto" in unknown), "progress_unknown rows never request trusted auto");
});

test("server rules merge at evaluation time; unblock prunes previously server-populated entries", () => {
  const AF = helpers();
  const merged = AF.mergeServerRulesIntoCfg(
    { channelBlocklist: "UClocal000000000000001", trustedChannels: ["UClocalTrust00000000001"], skipMusic: false },
    AF.normalizeServerYoutubeRules({
      channel_blocklist: ["UCserverBlock0000000001"],
      trusted_channels: [{ channel_id: "UCserverTrust0000000001", title: "T" }, { channel_id: "UCserverBlock0000000001" }],
      learned_jp_channels: ["UClearned00000000000001"],
      skip_music: true,
    })
  );
  const blockLines = merged.channelBlocklist.split("\n");
  assert.ok(blockLines.includes("UClocal000000000000001"));
  assert.ok(blockLines.includes("UCserverBlock0000000001"));
  const trusted = Array.from(merged.trustedChannels);
  assert.ok(trusted.includes("UClocalTrust00000000001"));
  assert.ok(trusted.includes("UCserverTrust0000000001"));
  assert.ok(trusted.includes("UClearned00000000000001"));
  assert.ok(!trusted.includes("UCserverBlock0000000001"), "server blocklist beats trust");
  assert.equal(merged.skipMusic, true);

  const pruned = AF.pruneRemovedServerEntries(
    "UClocal000000000000001\nUCserverBlock0000000001",
    ["UCserverBlock0000000001"],
    []
  );
  assert.equal(pruned.changed, true);
  assert.equal(pruned.text, "UClocal000000000000001");
  const untouched = AF.pruneRemovedServerEntries("UClocal000000000000001", ["UCx0000000000000000001"], ["UCx0000000000000000001"]);
  assert.equal(untouched.changed, false);
});

test("pushRingBuffer dedupes and caps forwarded IDs at 5000", () => {
  const AF = helpers();
  assert.equal(AF.MAX_HISTORY_FORWARDED, 5000);
  const big = Array.from({ length: 4999 }, (_, i) => "v" + i);
  const out = AF.pushRingBuffer(big, ["v1", "new1", "new2"], 5000);
  assert.equal(out.length, 5000);
  assert.equal(out[0], "v1");
  assert.equal(out[out.length - 1], "new2");
});

// ---------------------------------------------------------------------------
// End-to-end background flows
// ---------------------------------------------------------------------------

test("auto-forward aborts with zero forwards and untouched ytLocalLog when check-ids fails", async () => {
  const bg = bootBackground({ checkIdsFail: true, store: { ytLocalLog: [] } });
  const res = await bg.send({ type: "HISTORY_AUTOSCAN_RUN" });
  assert.equal(res.ok, true, JSON.stringify(res));
  assert.ok(res.forward && res.forward.aborted, "forward must abort");
  assert.equal(res.forward.forwarded, 0);
  assert.equal(bg.posted.length, 0, "nothing may be POSTed to the webhook");
  assert.deepEqual(bg.store.ytLocalLog, []);
  assert.ok(!bg.store.ytHistoryForwardedIds || bg.store.ytHistoryForwardedIds.length === 0);
  const st = bg.store.ytHistoryAutoForwardState;
  assert.ok(st && /server_unreachable/.test(st.lastError));
  assert.equal(st.forwardedCount, 0);
});

test("auto-forward posts eligible videos to /queue, honors pinned historyAuthUser, never re-forwards", async () => {
  const bg = bootBackground({ store: { historyAuthUser: "1" } });
  const res = await bg.send({ type: "HISTORY_AUTOSCAN_RUN" });
  assert.equal(res.ok, true, JSON.stringify(res));
  assert.ok(bg.historyUrls.length > 0);
  assert.ok(
    bg.historyUrls.every((u) => /[?&]authuser=1\b/.test(u)),
    "pinned historyAuthUser must be used: " + bg.historyUrls.join(", ")
  );

  const ids = bg.posted.map((p) => p.video_id).sort();
  assert.deepEqual(ids, ["jpReady0001", "jpUnknown01"]);
  for (const p of bg.posted) {
    assert.equal(p.import_source, "history_autoscan");
    assert.equal(p.user_reviewed, false);
    assert.equal(p.detected_language, "ja");
  }
  const unknown = bg.posted.find((p) => p.video_id === "jpUnknown01");
  assert.equal(unknown.progress_unknown, true);
  const ready = bg.posted.find((p) => p.video_id === "jpReady0001");
  assert.ok(!ready.progress_unknown);
  assert.ok(ready.ratio >= 0.9);
  assert.ok(bg.postedHeaders.every((h) => h["X-Webhook-Secret"] === "sec-test"));

  // Server rules snapshot is stored separately from local lists
  assert.ok(bg.store.serverYoutubeRules);
  assert.deepEqual(Array.from(bg.store.serverYoutubeRules.learned_jp_channels), [TRUSTED_CH]);

  const fwd = Array.from(bg.store.ytHistoryForwardedIds || []).sort();
  assert.deepEqual(fwd, ["jpReady0001", "jpUnknown01"]);
  const st = bg.store.ytHistoryAutoForwardState;
  assert.equal(st.forwardedCount, 2);
  assert.ok(st.lastForwardAt);
  assert.equal(st.lastError, "");
  assert.ok(!bg.store.ytLocalLog || bg.store.ytLocalLog.length === 0, "direct POSTs never touch ytLocalLog");

  // Second run (even if the server forgot them, e.g. user deleted the log) → no re-forward
  const before = bg.posted.length;
  await bg.send({ type: "HISTORY_AUTOSCAN_RUN" });
  assert.equal(bg.posted.length, before);
});

test("server unblock takes effect immediately even with non-empty local blocklist", async () => {
  const bg = bootBackground({ store: { channelBlocklist: "UClocalOnly000000000001" } });
  await bg.send({ type: "HISTORY_AUTOSCAN_RUN" });
  assert.ok(!bg.posted.some((p) => p.video_id === "blocked0001"));

  // Unblock on the server
  bg.serverConfig = Object.assign({}, bg.serverConfig, { channel_blocklist: [] });
  await bg.send({ type: "HISTORY_AUTOSCAN_RUN" });
  assert.ok(bg.posted.some((p) => p.video_id === "blocked0001"), "unblocked channel must forward");
  assert.equal(bg.store.channelBlocklist, "UClocalOnly000000000001");
});

test("pull prunes server-removed entries from previously populated local list; applied excludes snapshot", async () => {
  const bg = bootBackground({ store: { channelBlocklist: "" } });
  const first = await bg.send({ type: "PULL_SERVER_YOUTUBE_CONFIG", opts: { force: false } });
  assert.equal(first.ok, true);
  assert.ok(Array.from(first.applied).includes("channelBlocklist"));
  assert.ok(!Array.from(first.applied).includes("serverYoutubeRules"));
  assert.equal(bg.store.channelBlocklist, BLOCKED_CH);

  bg.store.channelBlocklist = BLOCKED_CH + "\nUCmyLocalAdd00000000001";
  bg.serverConfig = Object.assign({}, bg.serverConfig, { channel_blocklist: [] });
  await bg.send({ type: "PULL_SERVER_YOUTUBE_CONFIG", opts: { force: false } });
  assert.equal(bg.store.channelBlocklist, "UCmyLocalAdd00000000001");
  assert.deepEqual(Array.from(bg.store.serverYoutubeRules.channel_blocklist), []);
});

test("auto-forward disabled → scheduled scan never POSTs; trusted auto flag only when enabled", async () => {
  const off = bootBackground({ store: { historyAutoForwardEnabled: false, historyAutoScanEnabled: true } });
  const res = await off.send({ type: "HISTORY_AUTOSCAN_RUN" });
  assert.equal(res.ok, true);
  assert.equal(res.forward, null);
  assert.equal(off.posted.length, 0);

  const trusted = bootBackground({
    store: { historyAutoForwardTrustedAuto: true },
    serverConfig: {
      channel_blocklist: [],
      trusted_channels: [{ channel_id: "UCjpReady123456789012345", title: "JP Ready" }],
      learned_jp_channels: [],
    },
  });
  await trusted.send({ type: "HISTORY_AUTOSCAN_RUN" });
  const ready = trusted.posted.find((p) => p.video_id === "jpReady0001");
  assert.ok(ready);
  assert.equal(ready.trusted_auto, true);
});

test("manual HISTORY_BATCH_LOG sends user_reviewed=true by default and honors opts.userReviewed=false", async () => {
  const bg = bootBackground();
  const item = {
    videoId: "batch000001",
    title: "手動で承認",
    channelId: "UCbatch12345678901234567",
    durationSeconds: 900,
  };
  await bg.send({ type: "HISTORY_BATCH_LOG", items: [item], opts: {} });
  const reviewed = bg.posted.find((p) => p.video_id === "batch000001");
  assert.ok(reviewed, "batch payload posted");
  assert.equal(reviewed.import_source, "history");
  assert.equal(reviewed.user_reviewed, true);

  const bg2 = bootBackground();
  await bg2.send({
    type: "HISTORY_BATCH_LOG",
    items: [Object.assign({}, item, { videoId: "batch000002" })],
    opts: { userReviewed: false },
  });
  const notReviewed = bg2.posted.find((p) => p.video_id === "batch000002");
  assert.ok(notReviewed);
  assert.ok(!("user_reviewed" in notReviewed));
});

test("startup catch-up runs only when enabled and the last scan is older than the interval", async () => {
  const recent = bootBackground({
    store: {
      historyAutoScanHours: 6,
      ytHistoryAutoScanState: { lastScanAt: new Date(Date.now() - 3600000).toISOString(), ok: true },
    },
  });
  await new Promise((r) => setImmediate(r));
  assert.ok(
    recent.alarmsCreated.some((a) => a.name === "it-startup-catchup"),
    "catch-up is scheduled via one-shot alarm at boot"
  );
  assert.ok(
    !recent.timeouts.some((t) => t.ms === 20000),
    "no top-level 20s setTimeout wake-up storm"
  );
  const r1 = await recent.send({ type: "HISTORY_AUTOFORWARD_CATCHUP" });
  assert.equal(r1.ran, false);
  assert.equal(r1.reason, "recent");

  const stale = bootBackground({
    store: {
      historyAutoScanHours: 6,
      ytHistoryAutoScanState: { lastScanAt: new Date(Date.now() - 7 * 3600000).toISOString(), ok: true },
    },
  });
  const r2 = await stale.send({ type: "HISTORY_AUTOFORWARD_CATCHUP" });
  assert.equal(r2.ran, true);
  assert.ok(stale.posted.length >= 1);

  const disabled = bootBackground({ store: { historyAutoForwardEnabled: false, historyAutoScanEnabled: false } });
  const r3 = await disabled.send({ type: "HISTORY_AUTOFORWARD_CATCHUP" });
  assert.equal(r3.ran, false);
  assert.equal(disabled.posted.length, 0);
});

test("checkServerKnownIds failure is detectable while manual scans still list videos", async () => {
  const bg = bootBackground({ checkIdsFail: true });
  const scan = await bg.send({ type: "HISTORY_SCAN", opts: { lookbackDays: 7, applyFilters: true } });
  assert.equal(scan.ok, true);
  assert.equal(scan.serverCheckOk, false);
  assert.ok(scan.candidates.some((c) => c.videoId === "jpReady0001"));
});

test("extension settings expose auto-forward toggles via pure DOM; no innerHTML in background/settings", () => {
  const settingsSrc = read("settings.js");
  const bgSrc = read("background.js");
  for (const id of [
    "historyAutoForwardEnabled",
    "historyAutoForwardUnknownProgress",
    "historyAutoForwardTrustedAuto",
    "historyAutoForwardMeta",
  ]) {
    assert.ok(settingsSrc.includes('"' + id + '"'), "settings.js must render #" + id);
  }
  assert.ok(settingsSrc.includes("ytHistoryAutoForwardState"));
  assert.doesNotMatch(settingsSrc, /innerHTML/);
  assert.doesNotMatch(bgSrc, /innerHTML/);
  assert.match(bgSrc, /historyAuthUser: ""/);
});
