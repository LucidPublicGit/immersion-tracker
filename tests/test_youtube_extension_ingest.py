from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.db.models import LogEntry
from app.db.session import get_db

ROOT = Path(__file__).resolve().parent.parent
EXT_DIR = ROOT / "extension"


def _find_node() -> str | None:
    for candidate in ("/Users/lucid/.local/node/bin/node", shutil.which("node")):
        if candidate and Path(candidate).exists():
            return candidate
    return None


def _base_payload(**overrides):
    base = {
        "video_id": "vid_ext_1",
        "title": "Japanese Livestream VOD",
        "channel_id": "UCjpstream",
        "channel_title": "JP Streamer",
        "duration_seconds": 10800,  # 180 min
        "watched_seconds": 9720,
        "ratio": 0.9,
    }
    base.update(overrides)
    return base


# --- Server-side: partial VOD / livestream history imports ---


def test_partial_history_import_bypasses_threshold_and_logs_partial_minutes(client):
    r = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="vod_partial_1",
            duration_seconds=10800,  # 180 min livestream
            watched_seconds=2700,
            ratio=0.25,
            import_source="history",
            partial_minutes=45.0,
            finished_at="2026-07-15T12:00:00+00:00",
        ),
    )
    assert r.status_code == 201
    body = r.json()
    assert body["accepted"] is True
    assert body["log"]["amount"] == 45.0

    db = next(get_db())
    try:
        entry = db.query(LogEntry).filter(LogEntry.id == body["log_id"]).one()
        assert entry.amount == 45.0
        assert entry.source_ref == "vod_partial_1"
        assert "import=history" in (entry.notes or "")
        assert "partial_min=45.0" in (entry.notes or "")
    finally:
        db.close()


def test_partial_history_import_clamps_to_full_duration(client):
    r = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="vod_partial_clamp",
            duration_seconds=3600,  # 60 min
            watched_seconds=3600,
            ratio=1.0,
            import_source="history",
            partial_minutes=95.0,  # exceeds 60 min
        ),
    )
    assert r.status_code == 201
    body = r.json()
    assert body["accepted"] is True
    assert body["log"]["amount"] == 60.0


def test_partial_history_import_allows_unknown_duration(client):
    r = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="vod_unknown_dur",
            duration_seconds=0,
            watched_seconds=1950,
            ratio=1.0,
            import_source="history",
            partial_minutes=32.5,
        ),
    )
    assert r.status_code == 201
    body = r.json()
    assert body["accepted"] is True
    assert body["log"]["amount"] == 32.5


def test_partial_history_import_still_enforces_channel_and_viewer_filters(client):
    cfg = get_settings().yaml_config
    cfg.youtube.channel_blocklist = ["UCblocked_vod"]
    cfg.youtube.viewer_allowlist = ["@jp_viewer"]

    r_blocked = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="vod_blocked_ch",
            channel_id="UCblocked_vod",
            watched_seconds=1800,
            ratio=0.16,
            import_source="history",
            partial_minutes=30.0,
            viewer_handle="@jp_viewer",
        ),
    )
    assert r_blocked.status_code == 200
    assert r_blocked.json()["accepted"] is False
    assert r_blocked.json()["reason"] == "channel_blocked"

    r_viewer = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="vod_wrong_viewer",
            channel_id="UCjpstream",
            watched_seconds=1800,
            ratio=0.16,
            import_source="history",
            partial_minutes=30.0,
            viewer_handle="@english_viewer",
        ),
    )
    assert r_viewer.status_code == 200
    assert r_viewer.json()["accepted"] is False
    assert r_viewer.json()["reason"] == "viewer_not_allowlisted"


def test_non_history_watch_cannot_use_partial_minutes_to_bypass_threshold(client):
    r = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="auto_partial_reject",
            duration_seconds=10800,
            watched_seconds=2700,
            ratio=0.25,
            partial_minutes=45.0,
            import_source=None,
        ),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] is False
    assert "below_threshold" in body["reason"]


def test_non_partial_zero_duration_rejected(client):
    r = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="zero_dur_auto",
            duration_seconds=0,
            watched_seconds=600,
            ratio=1.0,
        ),
    )
    assert r.status_code == 200
    assert r.json()["accepted"] is False
    assert r.json()["reason"] == "invalid_duration"


# --- Server-side: explicit rewatch support ---


def test_explicit_rewatch_on_new_day_creates_day_scoped_log(client):
    # Original auto-watch on Day 1
    r1 = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="rewatch_vid_1",
            duration_seconds=1200,
            watched_seconds=1150,
            ratio=0.96,
            finished_at="2026-07-10T10:00:00+00:00",
        ),
    )
    assert r1.status_code == 201
    assert r1.json()["accepted"] is True
    first_id = r1.json()["log_id"]

    # Normal replay (allow_rewatch=False) on Day 2 is still deduped
    r_auto_day2 = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="rewatch_vid_1",
            duration_seconds=1200,
            watched_seconds=1150,
            ratio=0.96,
            finished_at="2026-07-11T10:00:00+00:00",
            allow_rewatch=False,
        ),
    )
    assert r_auto_day2.status_code == 200
    assert r_auto_day2.json()["accepted"] is False
    assert r_auto_day2.json()["reason"] == "duplicate"

    # Explicit Force-Queue rewatch on Day 2 succeeds with video_id:YYYY-MM-DD
    r_rewatch_day2 = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="rewatch_vid_1",
            duration_seconds=1200,
            watched_seconds=1150,
            ratio=0.96,
            finished_at="2026-07-11T14:00:00+00:00",
            allow_rewatch=True,
        ),
    )
    assert r_rewatch_day2.status_code == 201
    body2 = r_rewatch_day2.json()
    assert body2["accepted"] is True
    assert body2["log_id"] != first_id

    # Second rewatch attempt on the SAME UTC day (Day 2) is rejected (no same-day spam)
    r_rewatch_day2_again = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="rewatch_vid_1",
            duration_seconds=1200,
            watched_seconds=1150,
            ratio=0.96,
            finished_at="2026-07-11T22:30:00+00:00",
            allow_rewatch=True,
        ),
    )
    assert r_rewatch_day2_again.status_code == 200
    assert r_rewatch_day2_again.json()["accepted"] is False
    assert r_rewatch_day2_again.json()["reason"] == "duplicate"

    # Rewatch attempt on the SAME UTC day as the original Day 1 log is also rejected
    r_rewatch_day1_spam = client.post(
        "/api/webhooks/youtube",
        json=_base_payload(
            video_id="rewatch_vid_1",
            duration_seconds=1200,
            watched_seconds=1150,
            ratio=0.96,
            finished_at="2026-07-10T18:00:00+00:00",
            allow_rewatch=True,
        ),
    )
    assert r_rewatch_day1_spam.status_code == 200
    assert r_rewatch_day1_spam.json()["accepted"] is False
    assert r_rewatch_day1_spam.json()["reason"] == "duplicate"

    db = next(get_db())
    try:
        rows = (
            db.query(LogEntry)
            .filter(LogEntry.source == "youtube")
            .order_by(LogEntry.id.asc())
            .all()
        )
        refs = [row.source_ref for row in rows]
        assert "rewatch_vid_1" in refs
        assert "rewatch_vid_1:2026-07-11" in refs
        rewatch_row = [r for r in rows if r.source_ref == "rewatch_vid_1:2026-07-11"][0]
        assert "rewatch=1" in (rewatch_row.notes or "")
    finally:
        db.close()


# --- Extension manifest & JS unit verification ---


def test_extension_manifest_includes_alarms_permission():
    manifest = json.loads((EXT_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert "alarms" in manifest["permissions"]
    assert "storage" in manifest["permissions"]
    assert "tabs" in manifest["permissions"]


def test_extension_speed_playback_sampling_and_seek_rejection():
    node = _find_node()
    if not node:
        pytest.skip("node binary not available")

    script = r"""
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const contentPath = path.join(process.argv[1], "content.js");
const src = fs.readFileSync(contentPath, "utf8");

let fakeNow = 100000;
let intervalFn = null;
const sent = [];

const video = {
  currentTime: 0,
  duration: 600,
  playbackRate: 1.5,
  paused: false,
  ended: false,
};

const elStub = () => ({
  style: {},
  textContent: "",
  hidden: true,
  setAttribute() {},
  appendChild() {},
  querySelectorAll: () => [],
  closest: () => null,
});

const ctx = vm.createContext({
  console: { info() {}, warn() {}, error() {} },
  URL,
  Date: { now: () => fakeNow },
  isFinite,
  Number,
  Math,
  String,
  Array,
  Set,
  Boolean,
  Promise,
  setInterval(fn) { intervalFn = fn; return 1; },
  clearInterval() {},
  setTimeout: () => 1,
  clearTimeout() {},
  location: { href: "https://www.youtube.com/watch?v=speedvid123" },
  window: { addEventListener() {} },
  document: {
    title: "日本語テスト - YouTube",
    documentElement: elStub(),
    body: elStub(),
    getElementById: () => null,
    createElement: () => elStub(),
    querySelector: (sel) => (sel === "video" ? video : null),
    querySelectorAll: () => [],
    addEventListener() {},
  },
  chrome: {
    storage: {
      local: {
        get: (defaults) => Promise.resolve(Object.assign({}, defaults, { enabled: true })),
      },
    },
    runtime: {
      onMessage: { addListener() {} },
      sendMessage: (msg) => {
        sent.push(msg);
        return Promise.resolve({ ok: true, entry: null });
      },
    },
  },
});

vm.runInContext(src, ctx);
if (!intervalFn) throw new Error("interval not registered");

// Simulate 2.0x playback for 10 ticks (2s wall time, +4s content time per tick = 40s)
video.playbackRate = 2.0;
video.currentTime = 0;
intervalFn(); // init sample
for (let i = 1; i <= 10; i++) {
  fakeNow += 2000;
  video.currentTime = i * 4.0;
  intervalFn();
}

// Simulate 1.25x playback for 4 ticks (2s wall time, +2.5s content time per tick = 10s)
video.playbackRate = 1.25;
for (let i = 1; i <= 4; i++) {
  fakeNow += 2000;
  video.currentTime += 2.5;
  intervalFn();
}

// Simulate 1.5x playback for 4 ticks (2s wall time, +3.0s content time per tick = 12s)
video.playbackRate = 1.5;
for (let i = 1; i <= 4; i++) {
  fakeNow += 2000;
  video.currentTime += 3.0;
  intervalFn();
}

// Simulate large forward seek (+120s in 2s wall time) — MUST be rejected
fakeNow += 2000;
video.currentTime += 120;
intervalFn();

// Trigger a GET_PAGE_STATUS message to read watchedSeconds cleanly
// Capture message listener by re-running or checking YOUTUBE_PROGRESS messages
const progressMsgs = sent.filter((m) => m && m.type === "YOUTUBE_PROGRESS");
if (!progressMsgs.length) throw new Error("no progress messages sent");
const lastWatched = progressMsgs[progressMsgs.length - 1].patch.watchedSeconds;
// Peak ratio was capped against big jump (120/600 = 0.2 <= 0.35), so check watched directly via a fresh test without peak interference
console.log(JSON.stringify({ lastWatched, progressCount: progressMsgs.length }));
"""
    # Also run a clean direct check on watchedContentSeconds (without maxRatio peak masking)
    direct_script = r"""
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const src = fs.readFileSync(path.join(process.argv[1], "content.js"), "utf8");
// Extract sampleWatchTime & STATE behavior via controlled playback where currentTime stays low or check exact delta
let fakeNow = 100000;
let intervalFn = null;
let onMessageFn = null;

const video = {
  currentTime: 0,
  duration: 3600,
  playbackRate: 2.0,
  paused: false,
  ended: false,
};

const elStub = () => ({
  style: {},
  textContent: "",
  hidden: true,
  setAttribute() {},
  appendChild() {},
  querySelectorAll: () => [],
  closest: () => null,
});

const ctx = vm.createContext({
  console: { info() {}, warn() {}, error() {} },
  URL,
  Date: { now: () => fakeNow },
  isFinite,
  Number,
  Math,
  String,
  Array,
  Set,
  Boolean,
  Promise,
  setInterval(fn) { intervalFn = fn; return 1; },
  clearInterval() {},
  setTimeout: () => 1,
  clearTimeout() {},
  location: { href: "https://www.youtube.com/watch?v=speedvid456" },
  window: { addEventListener() {} },
  document: {
    title: "日本語テスト - YouTube",
    documentElement: elStub(),
    body: elStub(),
    getElementById: () => null,
    createElement: () => elStub(),
    querySelector: (sel) => (sel === "video" ? video : null),
    querySelectorAll: () => [],
    addEventListener() {},
  },
  chrome: {
    storage: {
      local: {
        get: (defaults) => Promise.resolve(Object.assign({}, defaults, { enabled: true })),
      },
    },
    runtime: {
      onMessage: { addListener(fn) { onMessageFn = fn; } },
      sendMessage: () => Promise.resolve({ ok: true, entry: null }),
    },
  },
});

vm.runInContext(src, ctx);

// Start at 10s, play at 2.0x (10 ticks x 4s = 40s), then 1.5x (4 ticks x 3s = 12s), then 1.25x (4 ticks x 2.5s = 10s) => total 62s watched
// Seek backwards to 5s before querying so peak maxRatio (72/3600) doesn't exceed watchedContentSeconds if we also test a huge forward seek rejected
video.currentTime = 0;
intervalFn();
for (let i = 1; i <= 10; i++) {
  fakeNow += 2000;
  video.currentTime += 4.0; // 2.0x
  intervalFn();
}
video.playbackRate = 1.5;
for (let i = 1; i <= 4; i++) {
  fakeNow += 2000;
  video.currentTime += 3.0; // 1.5x
  intervalFn();
}
video.playbackRate = 1.25;
for (let i = 1; i <= 4; i++) {
  fakeNow += 2000;
  video.currentTime += 2.5; // 1.25x
  intervalFn();
}

// Now jump forward by +2000s (> 0.35 ratio AND > maxDelta) so BOTH maxRatio jump guard and sampleWatchTime seek guard reject it
fakeNow += 2000;
video.currentTime = 2062;
intervalFn();

// Return currentTime to 62 so snapshot's currentTime/duration doesn't override maxRatio
video.currentTime = 62;
onMessageFn({ type: "GET_PAGE_STATUS" }, null, (res) => {
  const w = res.watch.watchedSeconds;
  if (Math.abs(w - 62) > 0.1) {
    throw new Error("Expected ~62s watched across 2x/1.5x/1.25x with seek rejected, got " + w);
  }
  console.log("OK:" + w);
});
"""
    proc = subprocess.run(
        [node, "-e", direct_script, str(EXT_DIR)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"node failed: {proc.stderr}\n{proc.stdout}"
    assert "OK:62" in proc.stdout


def test_extension_background_alarms_and_batch_partial_rewatch():
    node = _find_node()
    if not node:
        pytest.skip("node binary not available")

    script = r"""
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const extDir = process.argv[1];
const store = {
  serverUrl: "http://127.0.0.1:8000",
  webhookSecret: "sec",
  enabled: true,
  historyAutoScanEnabled: true,
  historyAutoScanHours: 6,
  ytLocalLog: [
    {
      key: "offline1",
      videoId: "offline1",
      title: "Offline queued video",
      status: "error",
      attempts: 1,
      lastAttemptAt: new Date(Date.now() - 120000).toISOString(),
      payload: {
        video_id: "offline1",
        title: "Offline queued video",
        duration_seconds: 600,
        watched_seconds: 600,
        ratio: 1.0,
      },
    },
  ],
  ytLoggedVideoIds: { rewatch_existing: true },
};

const createdAlarms = [];
let onAlarmListener = null;
let onMessageListener = null;
let badgeText = "";
const posted = [];

const chromeMock = {
  runtime: {
    onInstalled: { addListener() {} },
    onStartup: { addListener() {} },
    onMessage: { addListener(fn) { onMessageListener = fn; } },
  },
  action: {
    setIcon: () => Promise.resolve(),
    setTitle: () => Promise.resolve(),
    setBadgeText: ({ text }) => { badgeText = text; return Promise.resolve(); },
    setBadgeBackgroundColor: () => Promise.resolve(),
  },
  alarms: {
    create: (name, info) => { createdAlarms.push({ name, info }); },
    clear: () => Promise.resolve(true),
    onAlarm: { addListener(fn) { onAlarmListener = fn; } },
  },
  storage: {
    local: {
      get: (keys) => {
        if (keys == null) return Promise.resolve(Object.assign({}, store));
        if (typeof keys === "object" && !Array.isArray(keys)) {
          const out = Object.assign({}, keys);
          for (const k of Object.keys(keys)) {
            if (Object.prototype.hasOwnProperty.call(store, k)) out[k] = store[k];
          }
          return Promise.resolve(out);
        }
        return Promise.resolve(Object.assign({}, store));
      },
      set: (patch) => {
        Object.assign(store, patch);
        return Promise.resolve();
      },
    },
    onChanged: { addListener() {} },
  },
};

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
  setInterval: () => { throw new Error("setInterval should not be used when alarms API is present"); },
  clearInterval() {},
  chrome: chromeMock,
  fetch: (url, opts) => {
    if (String(url).includes("/api/webhooks/youtube")) {
      const body = JSON.parse(opts.body);
      posted.push(body);
      return Promise.resolve({
        ok: true,
        status: 201,
        json: () => Promise.resolve({ accepted: true, reason: "logged", log_id: posted.length }),
      });
    }
    return Promise.resolve({
      ok: true,
      status: 200,
      json: () => Promise.resolve({}),
    });
  },
});

vm.runInContext(fs.readFileSync(path.join(extDir, "shared.js"), "utf8"), ctx);
vm.runInContext(fs.readFileSync(path.join(extDir, "background.js"), "utf8"), ctx);

(async () => {
  // Give startup syncHistoryAutoScanAlarm promise a tick
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));

  const retryAlarm = createdAlarms.find((a) => a.name === "it-retry-queue");
  const autoAlarm = createdAlarms.find((a) => a.name === "it-history-autoscan");
  if (!retryAlarm || retryAlarm.info.periodInMinutes !== 1) {
    throw new Error("Missing it-retry-queue alarm: " + JSON.stringify(createdAlarms));
  }
  if (!autoAlarm || autoAlarm.info.periodInMinutes !== 360) {
    throw new Error("Missing it-history-autoscan alarm (6h=360m): " + JSON.stringify(createdAlarms));
  }

  // Trigger retry alarm — should flush offline1
  onAlarmListener({ name: "it-retry-queue" });
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  if (!posted.some((p) => p.video_id === "offline1")) {
    throw new Error("Retry alarm did not flush offline1: " + JSON.stringify(posted));
  }

  // Test HISTORY_BATCH_LOG with partialMinutes and allowRewatch
  const batchRes = await new Promise((resolve) => {
    onMessageListener(
      {
        type: "HISTORY_BATCH_LOG",
        items: [
          {
            videoId: "partial_vod_1",
            title: "3h Livestream",
            durationSeconds: 10800,
            partialMinutes: 45,
            watchedAt: "2026-07-15T12:00:00.000Z",
          },
          {
            videoId: "rewatch_existing",
            title: "Rewatch Video",
            durationSeconds: 1200,
            allowRewatch: true,
            watchedAt: "2026-07-16T12:00:00.000Z",
          },
        ],
        opts: { viewerHandle: "@jp" },
      },
      null,
      resolve
    );
  });

  if (!batchRes || batchRes.logged !== 2) {
    throw new Error("Unexpected batchLog result: " + JSON.stringify(batchRes));
  }
  const partialPost = posted.find((p) => p.video_id === "partial_vod_1");
  if (!partialPost || partialPost.partial_minutes !== 45 || partialPost.import_source !== "history") {
    throw new Error("Partial payload mismatch: " + JSON.stringify(partialPost));
  }
  const rewatchPost = posted.find((p) => p.video_id === "rewatch_existing");
  if (!rewatchPost || rewatchPost.allow_rewatch !== true) {
    throw new Error("Rewatch payload mismatch: " + JSON.stringify(rewatchPost));
  }

  // Test badge update message
  await new Promise((resolve) => {
    onMessageListener({ type: "HISTORY_BADGE_UPDATE", count: 3 }, null, resolve);
  });
  if (badgeText !== "3") {
    throw new Error("Expected badge '3', got '" + badgeText + "'");
  }

  console.log("BG_OK");
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
"""
    proc = subprocess.run(
        [node, "-e", script, str(EXT_DIR)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"node failed: {proc.stderr}\n{proc.stdout}"
    assert "BG_OK" in proc.stdout


def test_extension_force_queue_sets_allow_rewatch_only_when_already_logged():
    node = _find_node()
    if not node:
        pytest.skip("node binary not available")

    script = r"""
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const src = fs.readFileSync(path.join(process.argv[1], "content.js"), "utf8");
let onMessageFn = null;
let intervalFn = null;
const sent = [];
let localStatusEntry = null;

const video = {
  currentTime: 580,
  duration: 600,
  playbackRate: 1.0,
  paused: false,
  ended: false,
};

const elStub = () => ({
  style: {},
  textContent: "",
  hidden: true,
  setAttribute() {},
  appendChild() {},
  querySelectorAll: () => [],
  closest: () => null,
});

const ctx = vm.createContext({
  console: { info() {}, warn() {}, error() {} },
  URL,
  Date,
  isFinite,
  Number,
  Math,
  String,
  Array,
  Set,
  Boolean,
  Promise,
  setInterval(fn) { intervalFn = fn; return 1; },
  clearInterval() {},
  setTimeout: () => 1,
  clearTimeout() {},
  location: { href: "https://www.youtube.com/watch?v=fqvid123456" },
  window: { addEventListener() {} },
  document: {
    title: "日本語ビデオ - YouTube",
    documentElement: elStub(),
    body: elStub(),
    getElementById: () => null,
    createElement: () => elStub(),
    querySelector: (sel) => (sel === "video" ? video : null),
    querySelectorAll: () => [],
    addEventListener() {},
  },
  chrome: {
    storage: {
      local: {
        get: (defaults) => Promise.resolve(Object.assign({}, defaults, { enabled: true })),
      },
    },
    runtime: {
      onMessage: { addListener(fn) { onMessageFn = fn; } },
      sendMessage: (msg) => {
        sent.push(msg);
        if (msg.type === "LOCAL_LOG_STATUS") {
          return Promise.resolve({ ok: true, entry: localStatusEntry });
        }
        return Promise.resolve({ ok: true, entry: { status: "accepted", videoId: "fqvid123456" } });
      },
    },
  },
});

vm.runInContext(src, ctx);

(async () => {
  // First-time force queue: not logged before => allow_rewatch should be false
  intervalFn();
  await new Promise((r) => setImmediate(r));
  await new Promise((resolve) => {
    onMessageFn({ type: "FORCE_QUEUE", opts: { forceComplete: true } }, null, resolve);
  });
  const firstComplete = sent.filter((m) => m.type === "YOUTUBE_COMPLETE")[0];
  if (!firstComplete || firstComplete.payload.allow_rewatch !== undefined) {
    throw new Error("Expected allow_rewatch omitted on first force queue: " + JSON.stringify(firstComplete));
  }

  // Now STATE.localStatus is "accepted"; clicking Force-Queue again => allow_rewatch should be true
  await new Promise((resolve) => {
    onMessageFn({ type: "FORCE_QUEUE", opts: { forceComplete: true } }, null, resolve);
  });
  const secondComplete = sent.filter((m) => m.type === "YOUTUBE_COMPLETE")[1];
  if (!secondComplete || secondComplete.payload.allow_rewatch !== true) {
    throw new Error("Expected allow_rewatch=true on rewatch force queue: " + JSON.stringify(secondComplete));
  }
  console.log("FQ_OK");
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
"""
    proc = subprocess.run(
        [node, "-e", script, str(EXT_DIR)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"node failed: {proc.stderr}\n{proc.stdout}"
    assert "FQ_OK" in proc.stdout


def test_extension_background_wakeup_preserves_existing_alarms():
    """MV3 wake-up (e.g. from 1m retry alarm) must not reset matching alarms' scheduledTime."""
    node = _find_node()
    if not node:
        pytest.skip("node binary not available")

    script = r"""
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const extDir = process.argv[1];
const store = {
  serverUrl: "http://127.0.0.1:8000",
  webhookSecret: "sec",
  enabled: true,
  historyAutoScanEnabled: true,
  historyAutoScanHours: 6,
  ytLocalLog: [],
};

const activeAlarms = new Map();
const createCalls = [];
let onMessageListener = null;

function makeChromeMock() {
  return {
    runtime: {
      onInstalled: { addListener() {} },
      onStartup: { addListener() {} },
      onMessage: { addListener(fn) { onMessageListener = fn; } },
    },
    action: {
      setIcon: () => Promise.resolve(),
      setTitle: () => Promise.resolve(),
      setBadgeText: () => Promise.resolve(),
      setBadgeBackgroundColor: () => Promise.resolve(),
    },
    alarms: {
      get: (name) => Promise.resolve(activeAlarms.get(name) || null),
      create: (name, info) => {
        createCalls.push({ name, info });
        activeAlarms.set(name, {
          name,
          periodInMinutes: info.periodInMinutes,
          scheduledTime: Date.now() + info.periodInMinutes * 60000,
        });
      },
      clear: (name) => {
        activeAlarms.delete(name);
        return Promise.resolve(true);
      },
      onAlarm: { addListener() {} },
    },
    storage: {
      local: {
        get: (keys) => {
          const out = Object.assign({}, keys || {});
          for (const k of Object.keys(out)) {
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
  };
}

function bootWorker() {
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
    setInterval: () => { throw new Error("unexpected setInterval"); },
    clearInterval() {},
    chrome: makeChromeMock(),
    fetch: () => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({}) }),
  });
  vm.runInContext(fs.readFileSync(path.join(extDir, "shared.js"), "utf8"), ctx);
  vm.runInContext(fs.readFileSync(path.join(extDir, "background.js"), "utf8"), ctx);
}

(async () => {
  // First boot: creates periodic alarms + one-shot startup catch-up alarm
  bootWorker();
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));

  if (createCalls.length !== 3) {
    throw new Error("Expected 3 alarm creations on first boot, got " + JSON.stringify(createCalls));
  }
  const origAutoScheduled = activeAlarms.get("it-history-autoscan").scheduledTime;

  // Second boot (simulated MV3 wake-up 1 minute later): MUST NOT recreate matching alarms
  bootWorker();
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));

  if (createCalls.length !== 3) {
    throw new Error("Second boot recreated matching alarms: " + JSON.stringify(createCalls));
  }
  if (activeAlarms.get("it-history-autoscan").scheduledTime !== origAutoScheduled) {
    throw new Error("it-history-autoscan scheduledTime was reset on wake-up");
  }

  // Explicit settings update (interval changed to 3h via HISTORY_AUTOSCAN_SYNC): MUST recreate
  await new Promise((resolve) => {
    onMessageListener(
      {
        type: "HISTORY_AUTOSCAN_SYNC",
        cfg: { historyAutoScanEnabled: true, historyAutoScanHours: 3 },
      },
      null,
      resolve
    );
  });
  if (createCalls.length !== 4 || activeAlarms.get("it-history-autoscan").periodInMinutes !== 180) {
    throw new Error("Expected autoscan alarm recreated with 180m: " + JSON.stringify(createCalls));
  }

  console.log("WAKEUP_OK");
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
"""
    proc = subprocess.run(
        [node, "-e", script, str(EXT_DIR)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"node failed: {proc.stderr}\n{proc.stdout}"
    assert "WAKEUP_OK" in proc.stdout


