"""Tests for item #12: /race upgrade (non-blocking public refresh, race-context, UI logic)."""

from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.race_context import compute_race_context, router as race_context_router
from app.core.config import reload_settings
from app.db.models import CatalogItem, HoshiBookBucket, LogEntry
from app.db.session import get_db, get_engine, init_db, reset_engine
from app.sheets.state import set_state
from app.tadoku import contest_cache
from app.tadoku.client import save_active_contests_state, save_cached_registrations
from app.web.momentum_ui import MOMENTUM_CSS, MOMENTUM_JS


@pytest.fixture()
def isolated_db(tmp_path, monkeypatch):
    db_path = tmp_path / "race_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("IMMERSION_TADOKU_DRY_RUN", "1")
    reload_settings()
    reset_engine()
    init_db()
    from sqlalchemy.orm import sessionmaker

    SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        reset_engine()


@pytest.fixture()
def race_app_client(isolated_db):
    test_app = FastAPI()
    test_app.include_router(race_context_router, prefix="/api")

    def _override_db():
        yield isolated_db

    test_app.dependency_overrides[get_db] = _override_db
    with TestClient(test_app) as c:
        yield c


def _seed_snapshot(
    cache_root: Path,
    contest_id: str,
    *,
    title: str = "Test Contest",
    start: str = "2026-06-01",
    end: str = "2026-06-30",
    fetched_at: datetime,
    score_alpha: float = 100.0,
) -> Path:
    cdir = cache_root / contest_id
    (cdir / "activity").mkdir(parents=True, exist_ok=True)
    fetched_iso = fetched_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    snap = contest_cache.build_snapshot(
        contest_id=contest_id,
        contest_meta={
            "title": title,
            "contest_start": start,
            "contest_end": end,
            "languages": [{"code": "jpn"}],
        },
        summary={"participant_count": 2, "total_score": score_alpha + 50.0},
        leaderboard=[
            {"rank": 1, "score": score_alpha, "user_id": "u-alpha", "user_display_name": "Alpha"},
            {"rank": 2, "score": 50.0, "user_id": "u-beta", "user_display_name": "Beta"},
        ],
        activities={"u-alpha": [], "u-beta": []},
        fetched_at=fetched_iso,
    )
    (cdir / "snapshot.json").write_text(json.dumps(snap), encoding="utf-8")
    (cdir / "meta.json").write_text(
        json.dumps({"contest_id": contest_id, "fetched_at": fetched_iso, "user_count": 2}),
        encoding="utf-8",
    )
    (cdir / "leaderboard.json").write_text(
        json.dumps([
            {"rank": 1, "score": score_alpha, "user_id": "u-alpha", "user_display_name": "Alpha"},
            {"rank": 2, "score": 50.0, "user_id": "u-beta", "user_display_name": "Beta"},
        ]),
        encoding="utf-8",
    )
    return cdir


# ── Part 1: contest_cache.py tests ───────────────────────────────────────────


def test_resolve_active_contest_id_prefers_db_over_yaml(isolated_db, monkeypatch):
    settings = reload_settings()
    settings.yaml_config.tadoku.contest.contest_id = "yaml-contest-1"

    # Without DB override -> YAML fallback
    assert contest_cache.resolve_active_contest_id() == "yaml-contest-1"

    # With DB override -> DB wins
    save_active_contests_state(
        isolated_db,
        registration_ids=["reg-1"],
        race_contest_id="db-contest-2",
        race_contest_name="DB Contest",
    )
    assert contest_cache.resolve_active_contest_id() == "db-contest-2"

    # Explicit arg overrides both
    assert contest_cache.resolve_active_contest_id("explicit-3") == "explicit-3"


def test_public_refresh_succeeds_without_cookie_when_not_blocked(tmp_path, monkeypatch):
    monkeypatch.setattr(contest_cache, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(contest_cache, "live_submit_blocked", lambda: False)
    monkeypatch.setattr(contest_cache, "_cookie", lambda: "")

    seen_headers: list[dict[str, str]] = []

    class FakeResp:
        def __init__(self, payload: Any):
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> Any:
            return self._payload

    class FakeClient:
        def __init__(self, *, headers=None, **_kw):
            seen_headers.append(dict(headers or {}))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url: str, params=None):
            if url.endswith("/summary"):
                return FakeResp({"participant_count": 1, "total_score": 120.0})
            if url.endswith("/leaderboard"):
                return FakeResp(
                    {
                        "entries": [
                            {
                                "rank": 1,
                                "score": 120.0,
                                "user_id": "u-pub",
                                "user_display_name": "PublicRunner",
                            }
                        ],
                        "next_page_token": "",
                    }
                )
            if "/activity" in url:
                return FakeResp({"rows": [{"date": "2026-06-10", "score": 120.0}]})
            return FakeResp(
                {
                    "title": "Public June Round",
                    "contest_start": "2026-06-01",
                    "contest_end": "2026-06-30",
                    "official": True,
                }
            )

    monkeypatch.setattr(contest_cache.httpx, "Client", FakeClient)

    snap = contest_cache.refresh_contest_cache("pub-contest-1", force=True)
    assert snap["contest"]["title"] == "Public June Round"
    assert snap["users"][0]["display_name"] == "PublicRunner"
    assert snap["cache"]["hit"] is False
    assert snap["cache"]["authenticated"] is False
    assert seen_headers, "Expected FakeClient to be constructed"
    assert "Cookie" not in seen_headers[0], "Must not send empty Cookie header on public fetch"


def test_live_submit_blocked_still_blocks_public_http(tmp_path, monkeypatch):
    monkeypatch.setattr(contest_cache, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(contest_cache, "live_submit_blocked", lambda: True)

    # Cold cache raises RuntimeError
    with pytest.raises(RuntimeError, match="blocked"):
        contest_cache.refresh_contest_cache("blocked-contest", force=False)

    # Stale cache is served without HTTP
    old_ts = datetime.now(timezone.utc) - timedelta(hours=3)
    _seed_snapshot(tmp_path, "blocked-contest", fetched_at=old_ts)
    snap = contest_cache.refresh_contest_cache("blocked-contest", force=False, ttl_seconds=60)
    assert snap["cache"]["hit"] is True
    assert snap["cache"]["stale"] is True
    assert snap["cache"]["refreshing"] is False
    assert snap["cache"]["reason"] == "dry_run"


def test_stale_cache_returns_immediately_and_deduplicates_background_refresh(tmp_path, monkeypatch):
    monkeypatch.setattr(contest_cache, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(contest_cache, "live_submit_blocked", lambda: False)
    monkeypatch.setattr(contest_cache, "_cookie", lambda: "")

    contest_id = "stale-async-contest"
    old_ts = datetime.now(timezone.utc) - timedelta(hours=2)
    _seed_snapshot(tmp_path, contest_id, fetched_at=old_ts, score_alpha=100.0)

    started = threading.Event()
    release = threading.Event()
    fetch_calls = 0
    fetch_lock = threading.Lock()

    def fake_fetch_meta(_client, _cid):
        nonlocal fetch_calls
        with fetch_lock:
            fetch_calls += 1
        started.set()
        release.wait(timeout=5.0)
        return {
            "title": "Updated Contest",
            "contest_start": "2026-06-01",
            "contest_end": "2026-06-30",
        }

    def fake_fetch_summary(_client, _cid):
        return {"participant_count": 2, "total_score": 250.0}

    def fake_fetch_lb(_client, _cid):
        return [
            {"rank": 1, "score": 200.0, "user_id": "u-alpha", "user_display_name": "Alpha"},
            {"rank": 2, "score": 50.0, "user_id": "u-beta", "user_display_name": "Beta"},
        ]

    def fake_fetch_act(_client, _cid, _uid):
        return [{"date": "2026-06-15", "score": 100.0}]

    monkeypatch.setattr(contest_cache, "fetch_contest_meta", fake_fetch_meta)
    monkeypatch.setattr(contest_cache, "fetch_contest_summary", fake_fetch_summary)
    monkeypatch.setattr(contest_cache, "fetch_leaderboard", fake_fetch_lb)
    monkeypatch.setattr(contest_cache, "fetch_user_activity", fake_fetch_act)

    t0 = time.monotonic()
    snap1 = contest_cache.refresh_contest_cache(contest_id, force=False, ttl_seconds=60)
    elapsed = time.monotonic() - t0

    # Returned immediately without waiting for release!
    assert elapsed < 0.5
    assert snap1["cache"]["hit"] is True
    assert snap1["cache"]["stale"] is True
    assert snap1["cache"]["refreshing"] is True
    assert snap1["users"][0]["score"] == 100.0

    assert started.wait(timeout=2.0), "Background refresh thread did not start"

    # Concurrent calls while in flight MUST NOT spawn duplicate threads
    snap2 = contest_cache.refresh_contest_cache(contest_id, force=False, ttl_seconds=60)
    snap3 = contest_cache.refresh_contest_cache(contest_id, force=False, ttl_seconds=60)
    assert snap2["cache"]["refreshing"] is True
    assert snap3["cache"]["refreshing"] is True
    assert fetch_calls == 1

    # Release background thread and verify fresh snapshot is written
    release.set()
    deadline = time.monotonic() + 3.0
    while contest_cache.is_contest_refreshing(contest_id) and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not contest_cache.is_contest_refreshing(contest_id)

    fresh = contest_cache.refresh_contest_cache(contest_id, force=False, ttl_seconds=60)
    assert fresh["cache"]["hit"] is True
    assert fresh["cache"]["refreshing"] is False
    assert fresh["contest"]["title"] == "Updated Contest"
    assert fresh["users"][0]["score"] == 200.0
    assert fetch_calls == 1


# ── Part 2: /api/contest/race-context tests ──────────────────────────────────


def test_race_context_filters_queue_strictly_and_includes_buffers_when_active(
    isolated_db, race_app_client, tmp_path, monkeypatch
):
    monkeypatch.setattr(contest_cache, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr("app.tadoku.pull.discover_user_id", lambda: "uuid-me-123")

    contest_id = "june-2026"
    save_active_contests_state(
        isolated_db,
        registration_ids=["reg-june"],
        race_contest_id=contest_id,
        race_contest_name="June 2026 Round",
    )
    save_cached_registrations(
        isolated_db,
        [
            {
                "registration_id": "reg-june",
                "contest_id": contest_id,
                "contest_name": "June 2026 Round",
                "contest_start": "2026-06-01",
                "contest_end": "2026-06-30",
                "languages": ["jpn"],
            }
        ],
    )

    # Seed LogEntry rows covering every inclusion and exclusion rule
    logs = [
        # INCLUDED: pending, ja, inside window (10.0 pts)
        LogEntry(
            timestamp=datetime(2026, 6, 10, 12, 0, tzinfo=timezone.utc),
            content_type="anime",
            title="Show A",
            source="plex",
            amount=25.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode="pending",
            tadoku_status="pending",
            tadoku_score_estimate=10.0,
        ),
        # INCLUDED: ready, jpn, inside window (5.0 pts)
        LogEntry(
            timestamp=datetime(2026, 6, 15, 8, 0, tzinfo=timezone.utc),
            content_type="book",
            title="Book B",
            source="hoshi",
            amount=2000.0,
            unit="characters",
            language="jpn",
            activity="reading",
            tadoku_mode="auto",
            tadoku_status="ready",
            tadoku_score_estimate=5.0,
        ),
        # INCLUDED: failed, ja, inside window (4.0 pts)
        LogEntry(
            timestamp=datetime(2026, 6, 20, 18, 0, tzinfo=timezone.utc),
            content_type="youtube",
            title="Video C",
            source="youtube",
            amount=10.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode="pending",
            tadoku_status="failed",
            tadoku_score_estimate=4.0,
        ),
        # EXCLUDED: tadoku_mode == "never" even if status is pending
        LogEntry(
            timestamp=datetime(2026, 6, 12, 12, 0, tzinfo=timezone.utc),
            content_type="anime",
            title="Never Mode",
            source="manual",
            amount=60.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode="never",
            tadoku_status="pending",
            tadoku_score_estimate=24.0,
        ),
        # EXCLUDED: status == "skipped"
        LogEntry(
            timestamp=datetime(2026, 6, 12, 13, 0, tzinfo=timezone.utc),
            content_type="anime",
            title="Skipped",
            source="plex",
            amount=60.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode="pending",
            tadoku_status="skipped",
            tadoku_score_estimate=24.0,
        ),
        # EXCLUDED: status == "pushed"
        LogEntry(
            timestamp=datetime(2026, 6, 12, 14, 0, tzinfo=timezone.utc),
            content_type="anime",
            title="Pushed",
            source="plex",
            amount=60.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode="auto",
            tadoku_status="pushed",
            tadoku_score_estimate=24.0,
        ),
        # EXCLUDED: status == "n/a"
        LogEntry(
            timestamp=datetime(2026, 6, 12, 15, 0, tzinfo=timezone.utc),
            content_type="anime",
            title="NA Status",
            source="plex",
            amount=60.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode="pending",
            tadoku_status="n/a",
            tadoku_score_estimate=24.0,
        ),
        # EXCLUDED: non-Japanese language ("en")
        LogEntry(
            timestamp=datetime(2026, 6, 12, 16, 0, tzinfo=timezone.utc),
            content_type="book",
            title="English Book",
            source="manual",
            amount=50.0,
            unit="pages",
            language="en",
            activity="reading",
            tadoku_mode="pending",
            tadoku_status="pending",
            tadoku_score_estimate=50.0,
        ),
        # EXCLUDED: before contest_start
        LogEntry(
            timestamp=datetime(2026, 5, 31, 23, 59, tzinfo=timezone.utc),
            content_type="anime",
            title="Too Early",
            source="plex",
            amount=30.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode="pending",
            tadoku_status="pending",
            tadoku_score_estimate=12.0,
        ),
        # EXCLUDED: after contest_end
        LogEntry(
            timestamp=datetime(2026, 7, 1, 0, 1, tzinfo=timezone.utc),
            content_type="anime",
            title="Too Late",
            source="plex",
            amount=30.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode="pending",
            tadoku_status="pending",
            tadoku_score_estimate=12.0,
        ),
    ]
    isolated_db.add_all(logs)

    # Seed Hoshi pending bucket: 4,000 chars = 10.0 pts + a "never"-override book excluded
    isolated_db.add(
        HoshiBookBucket(
            folder_id="f1",
            title="JP Novel",
            series_key="book:jp-novel",
            pending_chars=4000.0,
        )
    )
    isolated_db.add(
        CatalogItem(
            series_key="book:ignored-novel",
            display_title="Ignored Novel",
            content_type="book",
            tadoku_override="never",
        )
    )
    isolated_db.add(
        HoshiBookBucket(
            folder_id="f2",
            title="Ignored Novel",
            series_key="book:ignored-novel",
            pending_chars=8000.0,
        )
    )

    # Seed ABS pending bucket: 15 minutes (900s) = 6.0 pts
    set_state(
        isolated_db,
        "abs:pending_buckets",
        json.dumps(
            {
                "item-1": {
                    "pending_seconds": 900.0,
                    "title": "JP Audiobook",
                    "series_key": "audiobook:jp-ab",
                    "content_type": "audiobook",
                }
            }
        ),
    )
    isolated_db.commit()

    # Enable GSM and mock gsm.build_preview -> 2,000 chars = 5.0 pts
    settings = reload_settings()
    settings.yaml_config.gsm.enabled = True
    monkeypatch.setattr(
        "app.ingest.gsm.build_preview",
        lambda db=None: {
            "ok": True,
            "total_characters": 2000,
            "entries": [{"characters": 2000, "content_type": "visual_novel", "series_key": "vn:demo"}],
        },
    )

    # 1. Active day inside contest window (June 15, 2026)
    ctx_active = compute_race_context(
        isolated_db,
        now=datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc),
    )
    assert ctx_active["contest_id"] == "june-2026"
    assert ctx_active["contest_name"] == "June 2026 Round"
    assert ctx_active["contest_start"] == "2026-06-01"
    assert ctx_active["contest_end"] == "2026-06-30"
    assert ctx_active["contest_language"] == "jpn"
    assert ctx_active["contest_active_today"] is True
    assert ctx_active["me_user_id"] == "uuid-me-123"

    unsub = ctx_active["unsubmitted"]
    assert unsub["queue_count"] == 3
    assert unsub["queue_score"] == pytest.approx(19.0)  # 10 + 5 + 4
    buf = unsub["buffers"]
    assert buf["included"] is True
    assert buf["gsm_score"] == pytest.approx(5.0)       # 2000 * 0.0025
    assert buf["hoshi_score"] == pytest.approx(10.0)    # 4000 * 0.0025 (ignored book excluded)
    assert buf["abs_score"] == pytest.approx(6.0)       # 15 * 0.4
    assert buf["total_buffer_score"] == pytest.approx(21.0)
    assert unsub["total_unsubmitted_score"] == pytest.approx(40.0)

    # 2. Ended contest (July 10, 2026) -> buffers MUST be excluded!
    ctx_ended = compute_race_context(
        isolated_db,
        now=datetime(2026, 7, 10, 12, 0, tzinfo=timezone.utc),
    )
    assert ctx_ended["contest_active_today"] is False
    assert ctx_ended["unsubmitted"]["queue_score"] == pytest.approx(19.0)
    assert ctx_ended["unsubmitted"]["buffers"]["included"] is False
    assert ctx_ended["unsubmitted"]["buffers"]["gsm_score"] == 0.0
    assert ctx_ended["unsubmitted"]["buffers"]["hoshi_score"] == 0.0
    assert ctx_ended["unsubmitted"]["buffers"]["abs_score"] == 0.0
    assert ctx_ended["unsubmitted"]["buffers"]["total_buffer_score"] == 0.0
    assert ctx_ended["unsubmitted"]["total_unsubmitted_score"] == pytest.approx(19.0)

    # 3. Verify HTTP route GET /api/contest/race-context
    resp = race_app_client.get("/api/contest/race-context")
    assert resp.status_code == 200
    body = resp.json()
    assert body["contest_id"] == "june-2026"
    assert body["me_user_id"] == "uuid-me-123"
    assert body["contest_language"] == "jpn"
    assert body["unsubmitted"]["queue_score"] == pytest.approx(19.0)
    assert "buffers" in body["unsubmitted"]
    assert "total_unsubmitted_score" in body["unsubmitted"]


# ── Part 3: momentum_ui.py syntax & behavior tests ───────────────────────────


def test_momentum_ui_assets_and_js_syntax():
    assert "race-local-bar" in MOMENTUM_CSS
    assert "race-target-calc" in MOMENTUM_CSS
    assert "btn-pin-me" in MOMENTUM_CSS

    for expected in (
        "/api/contest/race-context",
        "race.meUserId",
        "Pin as me",
        "Unpin",
        "Include my unsubmitted local points",
        "Target Rank Calculator",
        "min/day anime (0.4/min)",
        "chars/day reading (0.0025/char)",
        "cache.refreshing",
    ):
        assert expected in MOMENTUM_JS, f"Missing expected JS token: {expected}"

    node_bin = Path("/Users/lucid/.local/node/bin/node")
    if node_bin.is_file():
        with tempfile.NamedTemporaryFile(suffix=".js", mode="w", delete=False) as f:
            f.write(MOMENTUM_JS)
            js_path = f.name
        try:
            proc = subprocess.run(
                [str(node_bin), "--check", js_path],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"node --check failed: {proc.stderr}"
        finally:
            Path(js_path).unlink(missing_ok=True)


def test_momentum_js_pin_unsubmitted_overlay_and_target_math_via_node():
    """Execute MOMENTUM_JS core behaviors in Node with a minimal DOM stub."""
    node_bin = Path("/Users/lucid/.local/node/bin/node")
    if not node_bin.is_file():
        pytest.skip("node binary not available")

    harness = r"""
const fs = require('fs');
const jsPath = process.argv[2];
const src = fs.readFileSync(jsPath, 'utf8');

// Minimal DOM + localStorage + fetch harness
const store = new Map();
global.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
};
global.CSS = { escape: (s) => String(s) };
global.requestAnimationFrame = (fn) => fn();

const elems = new Map();
function makeEl(id, tag = 'div') {
  const el = {
    id,
    tagName: tag.toUpperCase(),
    innerHTML: '',
    textContent: '',
    value: '',
    checked: false,
    disabled: false,
    hidden: false,
    title: '',
    style: {},
    children: [],
    parentNode: null,
    nextSibling: null,
    _attrs: new Map(),
    _classes: new Set(),
    _listeners: new Map(),
    classList: {
      toggle: (c, on) => (on ? el._classes.add(c) : el._classes.delete(c)),
      add: (c) => el._classes.add(c),
      remove: (c) => el._classes.delete(c),
      contains: (c) => el._classes.has(c),
    },
    setAttribute(k, v) { this._attrs.set(k, String(v)); },
    getAttribute(k) { return this._attrs.get(k) ?? null; },
    addEventListener(ev, fn) {
      if (!this._listeners.has(ev)) this._listeners.set(ev, []);
      this._listeners.get(ev).push(fn);
    },
    querySelectorAll() { return []; },
    querySelector() { return null; },
    appendChild(child) {
      child.parentNode = this;
      if (this.children.length) this.children[this.children.length - 1].nextSibling = child;
      this.children.push(child);
      if (child.id) elems.set(child.id, child);
      // Register nested IDs mentioned in innerHTML for test assertions
      const ids = String(child.innerHTML || '').match(/id="([^"]+)"/g) || [];
      ids.forEach(m => {
        const cid = m.slice(4, -1);
        if (!elems.has(cid)) elems.set(cid, makeEl(cid));
      });
      return child;
    },
    insertBefore(child, ref) {
      return this.appendChild(child);
    },
    getBoundingClientRect() { return { width: 0, height: 0 }; },
    parentElement: { getBoundingClientRect() { return { width: 0, height: 0 }; } },
  };
  if (id) elems.set(id, el);
  return el;
}

const sbSection = makeEl('', 'section');
sbSection.className = 'race-scoreboard';
const raceMain = makeEl('race-main', 'div');
raceMain.appendChild(sbSection);
[
  'race-error', 'race-loading', 'btn-refresh', 'race-title', 'race-sub',
  'stat-days', 'stat-runners', 'stat-asof', 'race-pulse-line',
  'race-scoreboard', 'race-you-line', 'cache-meta',
  'band-heating', 'band-cooling', 'band-catching',
  'proj-summary', 'proj-podium', 'proj-movers',
  'chart-legend', 'race-tbody', 'race-canvas', 'chart-tip', 'race-chart-fold',
].forEach(id => makeEl(id));
elems.get('race-chart-fold').open = false;

global.document = {
  getElementById: (id) => elems.get(id) || null,
  createElement: (tag) => makeEl('', tag),
  querySelector: (sel) => (sel === '.race-scoreboard' ? sbSection : null),
  querySelectorAll: () => [],
  addEventListener: () => {},
  activeElement: null,
};
global.window = {
  RACE_ME: { username: 'email@example.com' },
  addEventListener: () => {},
  devicePixelRatio: 1,
};

// Fix Date.now() to 10 days before contest end (2026-06-20T23:59:59Z -> 10d left until 2026-06-30T23:59:59Z)
Date.now = () => Date.parse('2026-06-20T23:59:59Z');

const momentumPayload = {
  contest: { id: 'c1', title: 'June', start: '2026-06-01', end: '2026-06-30' },
  summary: { participant_count: 7, total_score: 2000, as_of: '2026-06-20' },
  cache: { hit: true, age_seconds: 12, refreshing: false },
  users: [
    { user_id: 'u1', display_name: 'One', rank: 1, score: 500, velocity_7d: 20, velocity_30d: 18, acceleration: 2, momentum: 'steady', sparkline: [1] },
    { user_id: 'u2', display_name: 'Two', rank: 2, score: 450, velocity_7d: 15, velocity_30d: 15, acceleration: 0, momentum: 'steady', sparkline: [1] },
    { user_id: 'u3', display_name: 'Three', rank: 3, score: 400, velocity_7d: 12, velocity_30d: 12, acceleration: 0, momentum: 'steady', sparkline: [1] },
    { user_id: 'u4', display_name: 'Four', rank: 4, score: 350, velocity_7d: 10, velocity_30d: 10, acceleration: 0, momentum: 'steady', sparkline: [1] },
    { user_id: 'u5', display_name: 'Five', rank: 5, score: 300, velocity_7d: 10, velocity_30d: 10, acceleration: 0, momentum: 'steady', sparkline: [1] },
    { user_id: 'u6', display_name: 'Six', rank: 6, score: 260, velocity_7d: 8, velocity_30d: 8, acceleration: 0, momentum: 'steady', sparkline: [1] },
    { user_id: 'u-me', display_name: 'Lucid', rank: 7, score: 240, velocity_7d: 12, velocity_30d: 10, acceleration: 2, momentum: 'steady', sparkline: [1] },
  ],
  chart: [],
  highlights: { heating: [], cooling: [], catching_up: [] },
};

const raceContextPayload = {
  contest_id: 'c1',
  contest_name: 'June',
  contest_start: '2026-06-01',
  contest_end: '2026-06-30',
  contest_language: 'jpn',
  contest_active_today: true,
  me_user_id: 'u-me',
  unsubmitted: {
    queue_score: 50,
    queue_count: 2,
    buffers: {
      included: true,
      label: "Today's unlogged buffers (GSM / Hoshi / ABS)",
      gsm_score: 10,
      hoshi_score: 10,
      abs_score: 10,
      total_buffer_score: 30,
    },
    total_unsubmitted_score: 80,
  },
};

global.fetch = async (url) => ({
  ok: true,
  status: 200,
  json: async () => (url.includes('race-context') ? raceContextPayload : momentumPayload),
  text: async () => '',
});

eval(src);

setTimeout(() => {
  try {
    // 1. Auto-pinned YOU via raceContext.me_user_id even though RACE_ME.username is an email
    const youLine = elems.get('race-you-line').innerHTML;
    if (!youLine.includes('#7') || !youLine.includes('240')) {
      throw new Error('Expected auto-pinned #7 (240 pts), got: ' + youLine);
    }

    // 2. Standings table has Unpin on u-me and Pin as me on others — with ZERO inline onclick
    const tbody = elems.get('race-tbody').innerHTML;
    if (tbody.includes('onclick=')) {
      throw new Error('Standings tbody should use delegated listener, not inline onclick');
    }
    if (!tbody.includes('data-pin-action="unpin" data-unpin="1" data-pin-uid="u-me"')) {
      throw new Error('Missing Unpin button on auto-pinned row');
    }
    if (!tbody.includes('data-pin-action="pin" data-pin-uid="u3"')) {
      throw new Error('Missing Pin as me button on other rows');
    }

    // 3. Target Rank Calculator defaults to 1 rank above YOU (#6, score 260, gap 20 over 10 days = 2.0 pts/day = 5 min anime or 0.8k chars)
    const calcBefore = elems.get('target-calc-result').innerHTML;
    if (!calcBefore.includes('2 pts/day needed') && !calcBefore.includes('2.0 pts/day needed')) {
      throw new Error('Unexpected target calc headline: ' + calcBefore);
    }
    if (!calcBefore.includes('5 min/day anime (0.4/min)') || !calcBefore.includes('0.8k chars/day reading (0.0025/char)')) {
      throw new Error('Unexpected anime/reading conversion: ' + calcBefore);
    }

    // 4. Toggle Include unsubmitted (+80 pts): 240 + 80 = 320 -> jumps from #7 to #5 (ahead of Five=300 and Six=260)!
    window.Race.setIncludeUnsubmitted(true);
    const youLineAfter = elems.get('race-you-line').innerHTML;
    if (!youLineAfter.includes('#7 → #5') || !youLineAfter.includes('320')) {
      throw new Error('Expected #7 -> #5 jump and 320 pts, got: ' + youLineAfter);
    }
    // Target calc now defaults to 1 rank above #5 -> #4 (350 pts, gap 30 over 10 days = 3 pts/day = 8 min anime or 1.2k chars)
    const calcAfter = elems.get('target-calc-result').innerHTML;
    if (!calcAfter.includes('Gap to #4') || !calcAfter.includes('1.2k chars/day reading (0.0025/char)')) {
      throw new Error('Expected updated target #4 after overlay, got: ' + calcAfter);
    }

    // 5. Delegated click on Pin as me (u3) -> persists to localStorage['race.meUserId']
    const tbodyEl = elems.get('race-tbody');
    const clickHandlers = tbodyEl._listeners.get('click') || [];
    if (!clickHandlers.length) {
      throw new Error('Expected delegated click listener on race-tbody');
    }
    const fakePinBtn = {
      getAttribute: (k) => (k === 'data-pin-uid' ? 'u3' : k === 'data-pin-action' ? 'pin' : null),
      closest: (sel) => (sel === 'button.btn-pin-me' ? fakePinBtn : null),
    };
    clickHandlers.forEach(fn => fn({ target: fakePinBtn, stopPropagation: () => {} }));
    if (localStorage.getItem('race.meUserId') !== 'u3') {
      throw new Error('Delegated Pin as me click did not persist to localStorage');
    }
    const tbodyPinned = elems.get('race-tbody').innerHTML;
    if (!tbodyPinned.includes('data-pin-action="unpin" data-unpin="1" data-pin-uid="u3"')) {
      throw new Error('Expected u3 row to now have Unpin');
    }

    // 6. Delegated click on Unpin -> clears active YOU
    const fakeUnpinBtn = {
      getAttribute: (k) => (k === 'data-unpin' ? '1' : k === 'data-pin-action' ? 'unpin' : null),
      closest: (sel) => (sel === 'button.btn-pin-me' ? fakeUnpinBtn : null),
    };
    clickHandlers.forEach(fn => fn({ target: fakeUnpinBtn, stopPropagation: () => {} }));
    if (!elems.get('race-you-line').hidden) {
      throw new Error('Expected race-you-line hidden after delegated unpin');
    }

    console.log('ALL_JS_ASSERTIONS_PASSED');
  } catch (err) {
    console.error(err);
    process.exit(1);
  }
}, 50);
"""
    with tempfile.NamedTemporaryFile(suffix=".js", mode="w", delete=False) as js_f:
        js_f.write(MOMENTUM_JS)
        js_path = js_f.name
    with tempfile.NamedTemporaryFile(suffix=".js", mode="w", delete=False) as h_f:
        h_f.write(harness)
        harness_path = h_f.name
    try:
        proc = subprocess.run(
            [str(node_bin), harness_path, js_path],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"JS harness failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
        assert "ALL_JS_ASSERTIONS_PASSED" in proc.stdout
    finally:
        Path(js_path).unlink(missing_ok=True)
        Path(harness_path).unlink(missing_ok=True)


def test_snapshot_written_before_meta_and_thread_start_failure_cleans_up(tmp_path, monkeypatch):
    monkeypatch.setattr(contest_cache, "_cache_root", lambda: tmp_path)
    monkeypatch.setattr(contest_cache, "live_submit_blocked", lambda: False)
    monkeypatch.setattr(contest_cache, "_cookie", lambda: "")

    write_order: list[str] = []
    real_write = contest_cache._write_json

    def spy_write(path: Path, data: Any) -> None:
        write_order.append(path.name)
        real_write(path, data)

    monkeypatch.setattr(contest_cache, "_write_json", spy_write)
    monkeypatch.setattr(
        contest_cache,
        "fetch_contest_meta",
        lambda _c, _cid: {"title": "Order Test", "contest_start": "2026-06-01", "contest_end": "2026-06-30"},
    )
    monkeypatch.setattr(contest_cache, "fetch_contest_summary", lambda _c, _cid: {"participant_count": 0, "total_score": 0})
    monkeypatch.setattr(contest_cache, "fetch_leaderboard", lambda _c, _cid: [])

    contest_cache.refresh_contest_cache("order-contest", force=True)
    assert "snapshot.json" in write_order and "meta.json" in write_order
    assert write_order.index("snapshot.json") < write_order.index("meta.json")

    # Simulate thread.start() failure -> must discard from _refreshing_contests
    class BrokenThread:
        def __init__(self, **_kw):
            pass

        def start(self):
            raise RuntimeError("cannot start thread")

    monkeypatch.setattr(contest_cache.threading, "Thread", BrokenThread)
    started = contest_cache._trigger_background_refresh("broken-thread-contest")
    assert started is False
    assert not contest_cache.is_contest_refreshing("broken-thread-contest")

