"""Tests for Inbox triage: retry_failed, POST /api/tadoku/retry-failed, poll-safe inline edit, filters, and guarded Approve all finished."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.queue_actions import router as queue_actions_router
from app.api.routes import router as main_router
from app.core.config import reload_settings
from app.db.models import LogEntry, TadokuStatus
from app.db.session import get_engine, init_db, reset_engine
from app.tadoku import queue as tadoku_queue
from app.tadoku.client import TadokuClient


@pytest.fixture()
def triage_api(tmp_path, monkeypatch):
    """Isolated SQLite DB + FastAPI app mounting both main_router and queue_actions_router at /api."""
    db_path = tmp_path / "triage.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("TADOKU_COOKIE", "")
    monkeypatch.setenv("TADOKU_SESSION_COOKIE", "")
    monkeypatch.setenv("IMMERSION_TADOKU_DRY_RUN", "1")

    reload_settings()
    reset_engine()
    init_db()

    # Avoid touching host GSM state in queue unit tests
    monkeypatch.setattr(tadoku_queue, "_maybe_complete_gsm_export", lambda db: None)

    test_app = FastAPI()
    test_app.include_router(queue_actions_router, prefix="/api")
    test_app.include_router(main_router, prefix="/api")

    with TestClient(test_app) as tc:
        yield tc

    reset_engine()


def _db_session():
    SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    return SessionLocal()


class _FakeTadokuClient:
    """Deterministic TadokuClient stand-in for retry_failed tests."""

    def __init__(self, *, fail_ids: Optional[set[int]] = None, error: str = "HTTP 503 upstream down"):
        self.fail_ids = set(fail_ids or set())
        self.error = error
        self.submitted_ids: list[int] = []

    def submit(self, entry: LogEntry):
        self.submitted_ids.append(entry.id)
        if entry.id in self.fail_ids:
            return False, None, self.error
        return True, f"remote-ok-{entry.id}", None


# ---------------------------------------------------------------------------
# 1. retry_failed() & POST /api/tadoku/retry-failed
# ---------------------------------------------------------------------------


def test_retry_failed_empty_leaves_other_statuses_untouched(triage_api):
    db = _db_session()
    try:
        pending = LogEntry(
            content_type="anime",
            title="Pending Ep",
            amount=24,
            unit="minutes",
            activity="listening",
            language="ja",
            source="plex",
            tadoku_mode="pending",
            tadoku_status=TadokuStatus.PENDING.value,
        )
        ready = LogEntry(
            content_type="manga",
            title="Held Manga",
            amount=40,
            unit="comic_pages",
            activity="reading",
            language="ja",
            source="mokuro",
            notes="pages 0→40 (+40); total=196",
            tadoku_mode="auto",
            tadoku_status=TadokuStatus.READY.value,
        )
        skipped = LogEntry(
            content_type="youtube",
            title="Skipped Clip",
            amount=5,
            unit="minutes",
            activity="listening",
            language="ja",
            source="youtube",
            tadoku_mode="never",
            tadoku_status=TadokuStatus.SKIPPED.value,
        )
        db.add_all([pending, ready, skipped])
        db.commit()

        fake = _FakeTadokuClient()
        res = tadoku_queue.retry_failed(db, client=fake)
        assert res == {"retried": 0, "pushed": 0, "failed": 0, "results": []}
        assert fake.submitted_ids == []

        db.refresh(pending)
        db.refresh(ready)
        db.refresh(skipped)
        assert pending.tadoku_status == TadokuStatus.PENDING.value
        assert ready.tadoku_status == TadokuStatus.READY.value
        assert skipped.tadoku_status == TadokuStatus.SKIPPED.value
    finally:
        db.close()


def test_retry_failed_clears_stale_notes_and_claims_and_reports_mixed_results(triage_api):
    db = _db_session()
    try:
        ok_entry = LogEntry(
            content_type="book",
            title="Recoverable Novel",
            amount=25,
            unit="pages",
            activity="reading",
            language="ja",
            source="manual",
            notes="Chapter 3\n[tadoku] HTTP 401 session expired",
            tadoku_mode="pending",
            tadoku_status=TadokuStatus.FAILED.value,
            tadoku_remote_id="submitting:staleclaim1234",
        )
        still_bad = LogEntry(
            content_type="anime",
            title="Still Failing Show",
            amount=24,
            unit="minutes",
            activity="listening",
            language="ja",
            source="plex",
            notes="Original user note\n[tadoku] HTTP 500 old error",
            tadoku_mode="pending",
            tadoku_status=TadokuStatus.FAILED.value,
            tadoku_remote_id=None,
        )
        # Previously-approved unfinished Mokuro log that failed transiently should still retry
        mokuro_failed = LogEntry(
            content_type="manga",
            title="Vagabond",
            amount=50,
            unit="comic_pages",
            activity="reading",
            language="ja",
            source="mokuro",
            notes="pages 0→50 (+50); total=196\n[tadoku] timeout",
            tadoku_mode="pending",
            tadoku_status=TadokuStatus.FAILED.value,
        )
        # Unrelated pending log must NOT be submitted by retry_failed
        unrelated_pending = LogEntry(
            content_type="youtube",
            title="Untouched Pending",
            amount=10,
            unit="minutes",
            activity="listening",
            language="ja",
            source="youtube",
            tadoku_mode="pending",
            tadoku_status=TadokuStatus.PENDING.value,
        )
        # Drifted failed log with a real remote_id must be restored without re-POSTing
        already_remote = LogEntry(
            content_type="book",
            title="Already Pushed Remotely",
            amount=10,
            unit="pages",
            activity="reading",
            language="ja",
            source="manual",
            tadoku_mode="pending",
            tadoku_status=TadokuStatus.FAILED.value,
            tadoku_remote_id="11111111-2222-4333-8444-555555555555",
        )
        db.add_all([ok_entry, still_bad, mokuro_failed, unrelated_pending, already_remote])
        db.commit()
        for row in (ok_entry, still_bad, mokuro_failed, unrelated_pending, already_remote):
            db.refresh(row)

        fake = _FakeTadokuClient(fail_ids={still_bad.id}, error="HTTP 503 temporary")
        res = tadoku_queue.retry_failed(db, client=fake)

        assert res["retried"] == 3
        assert res["pushed"] == 2
        assert res["failed"] == 1
        assert set(fake.submitted_ids) == {ok_entry.id, still_bad.id, mokuro_failed.id}
        assert already_remote.id not in fake.submitted_ids
        assert unrelated_pending.id not in fake.submitted_ids

        db.refresh(ok_entry)
        db.refresh(still_bad)
        db.refresh(mokuro_failed)
        db.refresh(unrelated_pending)
        db.refresh(already_remote)

        assert ok_entry.tadoku_status == TadokuStatus.PUSHED.value
        assert ok_entry.tadoku_remote_id == f"remote-ok-{ok_entry.id}"
        assert ok_entry.notes == "Chapter 3"  # stale [tadoku] line cleared, user note preserved

        assert mokuro_failed.tadoku_status == TadokuStatus.PUSHED.value
        assert mokuro_failed.notes == "pages 0→50 (+50); total=196"

        assert still_bad.tadoku_status == TadokuStatus.FAILED.value
        assert still_bad.tadoku_remote_id is None
        assert "Original user note" in (still_bad.notes or "")
        assert "HTTP 500 old error" not in (still_bad.notes or "")
        assert "[tadoku] HTTP 503 temporary" in (still_bad.notes or "")

        assert unrelated_pending.tadoku_status == TadokuStatus.PENDING.value
        assert already_remote.tadoku_status == TadokuStatus.PUSHED.value
        assert already_remote.tadoku_remote_id == "11111111-2222-4333-8444-555555555555"
    finally:
        db.close()


def test_post_tadoku_retry_failed_endpoint(triage_api, tmp_path, monkeypatch):
    export = tmp_path / "retry_export"
    export.mkdir()
    monkeypatch.setattr(
        "app.tadoku.queue.TadokuClient",
        lambda: TadokuClient(export_dir=str(export), dry_run=True),
    )

    # Create two logs and mark them failed
    r1 = triage_api.post(
        "/api/logs",
        json={"content_type": "anime", "title": "Failed Ep 1", "amount": 24, "source": "plex"},
    )
    r2 = triage_api.post(
        "/api/logs",
        json={"content_type": "book", "title": "Failed Book", "amount": 15, "unit": "pages"},
    )
    assert r1.status_code == 201 and r2.status_code == 201
    id1, id2 = r1.json()["id"], r2.json()["id"]

    db = _db_session()
    try:
        for lid in (id1, id2):
            e = db.get(LogEntry, lid)
            e.tadoku_status = TadokuStatus.FAILED.value
            e.notes = "[tadoku] HTTP 401 expired"
        db.commit()
    finally:
        db.close()

    resp = triage_api.post("/api/tadoku/retry-failed")
    assert resp.status_code == 200
    body = resp.json()
    assert body["retried"] == 2
    assert body["pushed"] == 2
    assert body["failed"] == 0
    assert len(body["results"]) == 2
    assert {x["id"] for x in body["results"]} == {id1, id2}
    assert all(x["status"] == "pushed" and x["remote_id"] for x in body["results"])
    assert len(list(export.glob("*.json"))) == 2

    # Second call with no failed rows left is a clean no-op
    resp2 = triage_api.post("/api/tadoku/retry-failed")
    assert resp2.status_code == 200
    assert resp2.json() == {"retried": 0, "pushed": 0, "failed": 0, "results": []}


def test_inline_edit_patch_updates_fields_and_score_estimate(triage_api):
    created = triage_api.post(
        "/api/logs",
        json={
            "content_type": "anime",
            "title": "Noisy Title [1080p]",
            "season": 1,
            "episode": 2,
            "amount": 24,
            "unit": "minutes",
            "source": "plex",
            "notes": "raw",
        },
    )
    assert created.status_code == 201
    log_id = created.json()["id"]
    orig_score = created.json()["tadoku_score_estimate"]

    patched = triage_api.patch(
        f"/api/logs/{log_id}",
        json={
            "title": "Clean Title",
            "season": 2,
            "episode": 5,
            "amount": 48,
            "unit": "minutes",
            "content_type": "show",
            "notes": "fixed duration",
        },
    )
    assert patched.status_code == 200
    data = patched.json()
    assert data["title"] == "Clean Title"
    assert data["season"] == 2
    assert data["episode"] == 5
    assert data["amount"] == 48.0
    assert data["unit"] == "minutes"
    assert data["content_type"] == "show"
    assert data["notes"] == "fixed duration"
    assert data["tadoku_score_estimate"] == pytest.approx(orig_score * 2)

    # Switching content_type from listening (show) -> reading (book) with activity="reading"
    # recalculates tadoku_score_estimate accurately (non-zero).
    to_book = triage_api.patch(
        f"/api/logs/{log_id}",
        json={
            "content_type": "book",
            "activity": "reading",
            "amount": 15,
            "unit": "pages",
        },
    )
    assert to_book.status_code == 200
    book_data = to_book.json()
    assert book_data["content_type"] == "book"
    assert book_data["activity"] == "reading"
    assert book_data["tadoku_score_estimate"] == pytest.approx(15.0)


# ---------------------------------------------------------------------------
# 2. Frontend JS verification (node --check + behavioral tests in Node.js)
# ---------------------------------------------------------------------------


def test_queue_js_syntax_and_wave1_preservation():
    from app.web.queue_ui import QUEUE_JS

    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
        fh.write(QUEUE_JS)
        tmp_js = Path(fh.name)
    try:
        res = subprocess.run(["node", "--check", str(tmp_js)], capture_output=True, text=True)
        assert res.returncode == 0, f"QUEUE_JS syntax error:\n{res.stderr}"
    finally:
        tmp_js.unlink(missing_ok=True)

    # Wave 1 (#4) controls preserved
    assert "tadoku-account-panel" in QUEUE_JS
    assert "Pull from Tadoku" in QUEUE_JS
    assert "isLogOlderThan24h" in QUEUE_JS
    assert "https://tadoku.app/logs/" in QUEUE_JS

    # Wave 2 (#5) triage controls present
    assert "/api/tadoku/retry-failed" in QUEUE_JS
    assert "Retry all failed" in QUEUE_JS
    assert "Approve all finished" in QUEUE_JS
    assert "inline-edit-form" in QUEUE_JS
    assert "toggleInlineEdit" in QUEUE_JS
    assert "saveInlineEdit" in QUEUE_JS
    assert "queue-filter-bar" in QUEUE_JS


def test_queue_js_poll_safety_filters_and_approve_all_finished_guards():
    """Execute QUEUE_JS helpers in Node.js to verify poll-safe inline edit, filters, and guarded bulk approve."""
    from app.web.queue_ui import QUEUE_JS

    harness = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

const queueJs = fs.readFileSync(process.argv[2], 'utf8');

// Minimal mock DOM environment for QUEUE_JS
let activeEl = null;
let openDialog = null;
let inlineFormPresent = false;
let groupsRenderCount = 0;
let fetchedUrls = [];
let patchCalls = [];

const fakeGroups = {
  id: 'groups',
  parentNode: {
    insertBefore() {},
  },
  _innerHTML: '',
  set innerHTML(v) { this._innerHTML = v; groupsRenderCount += 1; },
  get innerHTML() { return this._innerHTML; },
  appendChild() {},
  contains(node) { return node === activeEl && node && node._insideRoot; },
  querySelector(sel) {
    if (sel.includes('.inline-edit-form') && inlineFormPresent) return { className: 'inline-edit-form' };
    return null;
  },
  querySelectorAll() { return []; },
};

const fakeDocument = {
  head: { appendChild() {} },
  body: { appendChild() {} },
  get activeElement() { return activeEl; },
  getElementById(id) {
    if (id === 'groups') return fakeGroups;
    return null;
  },
  querySelector(sel) {
    if (sel === 'dialog[open]') return openDialog;
    if (sel === '.inline-edit-form' && inlineFormPresent) return { className: 'inline-edit-form' };
    return null;
  },
  querySelectorAll() { return []; },
  createElement(tag) {
    return {
      tagName: tag.toUpperCase(),
      style: {},
      dataset: {},
      classList: { add() {}, remove() {}, toggle() {} },
      setAttribute() {},
      addEventListener() {},
      querySelector() { return { appendChild() {}, addEventListener() {}, textContent: '', value: '' }; },
      querySelectorAll() { return []; },
      insertAdjacentElement() {},
      appendChild() {},
      remove() {},
    };
  },
};

let nextQueuePayload = [];
let onQueueFetch = null;

async function fakeFetch(url, opts) {
  fetchedUrls.push({ url, method: (opts && opts.method) || 'GET', body: opts && opts.body });
  if (url.startsWith('/api/queue')) {
    if (onQueueFetch) onQueueFetch();
    return { ok: true, status: 200, json: async () => nextQueuePayload };
  }
  if (url.startsWith('/api/logs/') && opts && opts.method === 'PATCH') {
    const body = JSON.parse(opts.body);
    patchCalls.push({ url, body });
    const id = Number(url.split('/').pop());
    return {
      ok: true,
      status: 200,
      json: async () => ({
        id,
        timestamp: '2026-12-15T04:00:00Z',
        source: 'plex',
        series_key: 'anime:test',
        tadoku_mode: 'pending',
        tadoku_status: 'pending',
        tadoku_score_estimate: Number(body.amount) * 0.4,
        ...body,
      }),
    };
  }
  return { ok: true, status: 200, json: async () => ({}) };
}

const sandbox = {
  console,
  document: fakeDocument,
  window: { open() {} },
  localStorage: { getItem: () => null, setItem() {} },
  fetch: fakeFetch,
  setInterval: () => 1,
  clearInterval() {},
  setTimeout: (fn) => { return 1; },
  clearTimeout() {},
  URLSearchParams,
  Date,
  Math,
  Number,
  String,
  Array,
  Object,
  Set,
  Map,
  JSON,
  RegExp,
  Promise,
  encodeURIComponent,
  isNaN,
  parseInt,
  parseFloat,
};

const ctx = vm.createContext(sandbox);
vm.runInContext(queueJs, ctx);
const api = vm.runInContext(
  '({ _queueUiState, getEntriesById: () => _queueEntriesById, queueInteractionActive, loadQueue, saveInlineEdit, retryAllFailed, getFilteredQueueEntries, getApprovableFinishedEntries })',
  ctx
);

// Helper fixtures covering finished, partial video, incomplete/complete Mokuro, failed, pushed
const entries = [
  {
    id: 1, title: 'Finished Anime Ep 1', series_key: 'anime:one', source: 'plex',
    content_type: 'anime', amount: 24, unit: 'minutes', watch_ratio: 0.96,
    tadoku_status: 'pending', tadoku_score_estimate: 9.6, notes: 'clean ep',
  },
  {
    id: 2, title: 'Partial YouTube Stream', series_key: 'yt:chan1', source: 'youtube',
    content_type: 'youtube', amount: 15, unit: 'minutes', watch_ratio: 0.42,
    tadoku_status: 'pending', tadoku_score_estimate: 6.0, notes: 'watched partway',
  },
  {
    id: 3, title: 'Edge Partial Video 84%', series_key: 'anime:two', source: 'jellyfin',
    content_type: 'anime', amount: 20, unit: 'minutes', watch_ratio: 0.84,
    tadoku_status: 'ready', tadoku_score_estimate: 8.0, notes: '',
  },
  {
    id: 4, title: 'Vagabond Vol 17 (incomplete)', series_key: 'manga:vagabond', source: 'mokuro',
    content_type: 'manga', amount: 69, unit: 'comic_pages', mokuro_logged_pages: 38,
    notes: 'pages 38→107 (+69); total=196', tadoku_status: 'pending', tadoku_score_estimate: 13.8,
  },
  {
    id: 5, title: 'Vagabond Vol 18 (complete)', series_key: 'manga:vagabond', source: 'mokuro',
    content_type: 'manga', amount: 127, unit: 'comic_pages', mokuro_logged_pages: 69,
    notes: 'pages 69→196 (+127); total=196; completed', tadoku_status: 'pending', tadoku_score_estimate: 25.4,
  },
  {
    id: 6, title: 'Mokuro No Total Not Completed', series_key: 'manga:nototal', source: 'mokuro',
    content_type: 'manga', amount: 12, unit: 'comic_pages', mokuro_logged_pages: 0,
    notes: 'pages 0→12 (+12); volume=nt_01', tadoku_status: 'ready', tadoku_score_estimate: 2.4,
  },
  {
    id: 7, title: 'Failed Book Submit', series_key: 'book:kokoro', source: 'hoshi',
    content_type: 'book', amount: 5000, unit: 'characters',
    notes: '[tadoku] HTTP 401 expired', tadoku_status: 'failed', tadoku_score_estimate: 12.5,
  },
  {
    id: 8, title: 'Ready Finished YouTube', series_key: 'yt:podcast', source: 'youtube',
    content_type: 'youtube', amount: 30, unit: 'minutes', watch_ratio: 0.90,
    tadoku_status: 'ready', tadoku_score_estimate: 12.0, notes: 'great podcast',
  },
];

// --- 1. queueInteractionActive() poll safety ---
assert.equal(api.queueInteractionActive(fakeGroups), false, 'idle queue should not be active');

// Editing row id set (even with no focused element and no DOM form) -> true!
api._queueUiState.editingRowId = 1;
activeEl = null;
inlineFormPresent = false;
assert.equal(api.queueInteractionActive(fakeGroups), true, 'editingRowId != null must block background poll');

// Reset editingRowId, set .inline-edit-form present -> true!
api._queueUiState.editingRowId = null;
inlineFormPresent = true;
assert.equal(api.queueInteractionActive(fakeGroups), true, '.inline-edit-form present must block background poll');

// Reset both -> false!
inlineFormPresent = false;
assert.equal(api.queueInteractionActive(fakeGroups), false, 'after closing editor, polling resumes');

// --- 2. loadQueue({background:true}) skips re-render while inline editor is open ---
(async () => {
  nextQueuePayload = entries;
  groupsRenderCount = 0;
  await api.loadQueue({ background: false });
  assert.equal(groupsRenderCount, 1, 'initial loadQueue renders once');

  // Open inline editor (simulate editingRowId = 1), change payload, fire 3 background ticks
  api._queueUiState.editingRowId = 1;
  nextQueuePayload = [...entries, { ...entries[0], id: 99, title: 'New Arrived Item' }];
  await api.loadQueue({ background: true });
  await api.loadQueue({ background: true });
  await api.loadQueue({ background: true });
  assert.equal(groupsRenderCount, 1, 'background polls must NEVER clobber DOM while editingRowId is open');

  // Race condition guard: editor opens WHILE background fetch is in flight
  api._queueUiState.editingRowId = null;
  onQueueFetch = () => { api._queueUiState.editingRowId = 5; };
  await api.loadQueue({ background: true });
  assert.equal(groupsRenderCount, 1, 'in-flight background poll must abort render if editor opened mid-fetch');
  onQueueFetch = null;

  // Regression: non-background loadQueue() rebuilds #groups and MUST clear editingRowId
  // even when the edited row is still present in the queue, so polling does not freeze forever.
  api._queueUiState.editingRowId = 1;
  assert.equal(api.queueInteractionActive(fakeGroups), true);
  await api.loadQueue({ background: false });
  assert.equal(api._queueUiState.editingRowId, null, 'non-background loadQueue must reset editingRowId');
  assert.equal(api.queueInteractionActive(fakeGroups), false, 'queueInteractionActive must return false after rebuild');

  // --- 3. saveInlineEdit() PATCHes and updates row + score estimate in place ---
  const mockForm = {
    tagName: 'FORM',
    elements: {
      title: { value: 'Renamed Anime Ep 1' },
      content_type: { value: 'anime' },
      unit: { value: 'minutes' },
      amount: { value: '30' },
      season: { value: '1' },
      episode: { value: '4' },
      notes: { value: 'trimmed opening' },
    },
    querySelector() { return { textContent: '', disabled: false, isConnected: true }; },
  };
  await api.saveInlineEdit({ preventDefault() {}, target: mockForm }, 1);
  assert.equal(patchCalls.length, 1);
  assert.equal(patchCalls[0].url, '/api/logs/1');
  assert.deepEqual(patchCalls[0].body, {
    title: 'Renamed Anime Ep 1',
    season: 1,
    episode: 4,
    amount: 30,
    unit: 'minutes',
    content_type: 'anime',
    notes: 'trimmed opening',
  });
  assert.equal(api._queueUiState.editingRowId, null, 'editingRowId cleared on save');
  const updated1 = api.getEntriesById().get(1);
  assert.equal(updated1.title, 'Renamed Anime Ep 1');
  assert.equal(updated1.amount, 30);
  assert.equal(updated1.tadoku_score_estimate, 12.0, 'score estimate updated immediately in place');

  // Changing content_type (anime -> book) sends matching default activity ('reading')
  const mockBookForm = {
    tagName: 'FORM',
    elements: {
      title: { value: 'Converted To Book' },
      content_type: { value: 'book' },
      unit: { value: 'pages' },
      amount: { value: '20' },
      season: { value: '' },
      episode: { value: '1' },
      notes: { value: '' },
    },
    querySelector() { return { textContent: '', disabled: false, isConnected: true }; },
  };
  await api.saveInlineEdit({ preventDefault() {}, target: mockBookForm }, 1);
  assert.equal(patchCalls.length, 2);
  assert.equal(patchCalls[1].body.content_type, 'book');
  assert.equal(patchCalls[1].body.activity, 'reading');

  // Changing content_type (manga -> podcast) sends matching default activity ('listening')
  const mockPodcastForm = {
    tagName: 'FORM',
    elements: {
      title: { value: 'Converted To Podcast' },
      content_type: { value: 'podcast' },
      unit: { value: 'minutes' },
      amount: { value: '15' },
      season: { value: '' },
      episode: { value: '' },
      notes: { value: '' },
    },
    querySelector() { return { textContent: '', disabled: false, isConnected: true }; },
  };
  await api.saveInlineEdit({ preventDefault() {}, target: mockPodcastForm }, 4);
  assert.equal(patchCalls.length, 3);
  assert.equal(patchCalls[2].body.content_type, 'podcast');
  assert.equal(patchCalls[2].body.activity, 'listening');

  // retryAllFailed() awaits loadQueue() before resolving and leaves refreshed state intact
  let queueReloadedDuringRetry = false;
  onQueueFetch = () => { queueReloadedDuringRetry = true; };
  const fakeRetryBtn = { textContent: 'Retry all failed (1)', disabled: false, isConnected: true };
  await api.retryAllFailed(fakeRetryBtn);
  onQueueFetch = null;
  assert.equal(queueReloadedDuringRetry, true, 'retryAllFailed must await loadQueue() before returning');

  // --- 4. Filters (All / Finished / Unfinished / Failed / source / search) ---
  assert.equal(api.getFilteredQueueEntries(entries, { statusFilter: 'all', sourceFilter: '', searchQuery: '' }).length, 8);
  assert.deepEqual(
    api.getFilteredQueueEntries(entries, { statusFilter: 'finished', sourceFilter: '', searchQuery: '' }).map(e => e.id),
    [1, 5, 7, 8]
  );
  assert.deepEqual(
    api.getFilteredQueueEntries(entries, { statusFilter: 'unfinished', sourceFilter: '', searchQuery: '' }).map(e => e.id),
    [2, 3, 4, 6]
  );
  assert.deepEqual(
    api.getFilteredQueueEntries(entries, { statusFilter: 'failed', sourceFilter: '', searchQuery: '' }).map(e => e.id),
    [7]
  );
  assert.deepEqual(
    api.getFilteredQueueEntries(entries, { statusFilter: 'all', sourceFilter: 'youtube', searchQuery: '' }).map(e => e.id),
    [2, 8]
  );
  // Search matches title, series_key, and notes
  assert.deepEqual(
    api.getFilteredQueueEntries(entries, { statusFilter: 'all', sourceFilter: '', searchQuery: 'kokoro' }).map(e => e.id),
    [7]
  );
  assert.deepEqual(
    api.getFilteredQueueEntries(entries, { statusFilter: 'all', sourceFilter: '', searchQuery: 'great podcast' }).map(e => e.id),
    [8]
  );

  // --- 5. Approve all finished eligibility guard ---
  // All filter: ONLY completed pending/ready items (1, 5, 8).
  // Excludes partial videos (2: 42%, 3: 84%), incomplete Mokuro (4: 107/196, 6: no total/no completed), and failed (7).
  assert.deepEqual(
    api.getApprovableFinishedEntries(entries, { statusFilter: 'all', sourceFilter: '', searchQuery: '' }).map(e => e.id),
    [1, 5, 8]
  );
  // With source=youtube filter: ONLY #8 (excludes #2 partial 42%)
  assert.deepEqual(
    api.getApprovableFinishedEntries(entries, { statusFilter: 'all', sourceFilter: 'youtube', searchQuery: '' }).map(e => e.id),
    [8]
  );
  // With source=mokuro filter: ONLY #5 (excludes #4 incomplete 107/196 and #6 no total/not completed)
  assert.deepEqual(
    api.getApprovableFinishedEntries(entries, { statusFilter: 'all', sourceFilter: 'mokuro', searchQuery: '' }).map(e => e.id),
    [5]
  );
  // With Unfinished filter: ALWAYS empty!
  assert.deepEqual(
    api.getApprovableFinishedEntries(entries, { statusFilter: 'unfinished', sourceFilter: '', searchQuery: '' }).map(e => e.id),
    []
  );
  // With Failed filter: ALWAYS empty! (Failed uses Retry all failed)
  assert.deepEqual(
    api.getApprovableFinishedEntries(entries, { statusFilter: 'failed', sourceFilter: '', searchQuery: '' }).map(e => e.id),
    []
  );

  console.log('ALL_QUEUE_TRIAGE_JS_CHECKS_PASSED');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""

    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as qf:
        qf.write(QUEUE_JS)
        queue_path = Path(qf.name)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as hf:
        hf.write(harness)
        harness_path = Path(hf.name)
    try:
        res = subprocess.run(
            ["node", str(harness_path), str(queue_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Node triage harness failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        assert "ALL_QUEUE_TRIAGE_JS_CHECKS_PASSED" in res.stdout
    finally:
        queue_path.unlink(missing_ok=True)
        harness_path.unlink(missing_ok=True)
