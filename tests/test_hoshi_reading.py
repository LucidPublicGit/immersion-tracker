"""Tests for Hoshi reading workflows: speed, discard, thresholds, daily dump, ADB parity & webhook auth."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.deps import UiBasicAuthMiddleware
from app.api.hoshi_ext import router as hoshi_ext_router
from app.api.routes import router as main_api_router
from app.db.models import HoshiBookBucket, LogEntry, utcnow
from app.db.session import get_engine
from app.ingest.hoshi import ingest_stats_payload, poll_hoshi_adb
from app.ingest.hoshi_adb import (
    AdbDeviceBook,
    HoshiAdbClient,
    parse_bookmark_progress_json,
)
from app.ingest.hoshi_buckets import (
    add_session_fragment,
    get_daily_settings,
    process_hoshi_daily_time_export,
    reading_dashboard,
    set_daily_settings,
)
from app.ingest.hoshi_drive import ReadingStatDay


def _db():
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)()


def _make_ext_client() -> TestClient:
    """Test app mounting both main router and new hoshi_ext router + UI Basic Auth."""
    test_app = FastAPI()
    test_app.add_middleware(UiBasicAuthMiddleware)
    test_app.include_router(main_api_router, prefix="/api")
    test_app.include_router(hoshi_ext_router, prefix="/api")
    return TestClient(test_app)


def test_webhook_hoshi_stats_bypasses_ui_password_and_enforces_secret(client, monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    settings.ui_username = "admin"
    settings.ui_password = "super-ui-password"
    settings.webhook_secret = "hoshi-secret-123"
    settings.yaml_config.hoshi.enabled = True
    settings.yaml_config.hoshi.log_mode = "manual"
    settings.yaml_config.hoshi.bootstrap = True
    settings.yaml_config.hoshi.min_submit_characters = 99999

    ext = _make_ext_client()
    payload = {
        "books": [
            {
                "folder_id": "MacMiniBook",
                "title": "Mac Mini Novel",
                "position_chars": 1500,
                "book_total_chars": 30000,
                "statistics": [
                    {
                        "title": "Mac Mini Novel",
                        "dateKey": "2026-12-10",
                        "charactersRead": 1500,
                        "readingTime": 450.0,
                        "lastStatisticModified": 100,
                    }
                ],
            }
        ]
    }

    # Legacy route requires UI Basic Auth when UI_PASSWORD is set
    r_legacy = ext.post("/api/hoshi/ingest-stats", json=payload)
    assert r_legacy.status_code == 401

    # Webhook route bypasses UI Basic Auth, but requires X-Webhook-Secret
    r_no_secret = ext.post("/api/webhooks/hoshi-stats", json=payload)
    assert r_no_secret.status_code == 401

    r_bad_secret = ext.post(
        "/api/webhooks/hoshi-stats",
        json=payload,
        headers={"X-Webhook-Secret": "wrong"},
    )
    assert r_bad_secret.status_code == 401

    # Valid secret works with zero Basic Auth header
    r_ok = ext.post(
        "/api/webhooks/hoshi-stats",
        json=payload,
        headers={"X-Webhook-Secret": "hoshi-secret-123"},
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["ok"] is True
    assert body["chars_bucketed"] == 1500.0

    # Verify reading time + bookmark position persisted and speed computed
    db = _db()
    try:
        dash = reading_dashboard(db)
        row = next(b for b in dash["buckets"] if b["folder_id"] == "adb:MacMiniBook")
        assert row["position_chars"] == 1500
        assert row["book_total_chars"] == 30000
        assert row["pending_seconds"] == 450.0
        assert row["pending_chars_per_hour"] == 12000.0
        assert row["total_chars_per_hour"] == 12000.0
    finally:
        db.close()

    # Invalid payload shape returns 400
    r_bad_body = ext.post(
        "/api/webhooks/hoshi-stats",
        json={"books": "not-a-list"},
        headers={"X-Webhook-Secret": "hoshi-secret-123"},
    )
    assert r_bad_body.status_code == 400


def test_daily_settings_api_endpoints(client):
    ext = _make_ext_client()

    r0 = ext.get("/api/hoshi/daily-settings")
    assert r0.status_code == 200
    d0 = r0.json()
    assert d0["ok"] is True
    assert d0["auto_log_at_time_enabled"] is False
    assert d0["auto_log_at_hour"] == 4
    assert d0["timezone"]

    r1 = ext.patch(
        "/api/hoshi/daily-settings",
        json={"auto_log_at_time_enabled": True, "auto_log_at_hour": 23},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["auto_log_at_time_enabled"] is True
    assert d1["auto_log_at_hour"] == 23

    r2 = ext.get("/api/hoshi/daily-settings")
    assert r2.status_code == 200
    assert r2.json()["auto_log_at_time_enabled"] is True
    assert r2.json()["auto_log_at_hour"] == 23

    # Out-of-range hour rejected
    r_bad = ext.patch("/api/hoshi/daily-settings", json={"auto_log_at_hour": 24})
    assert r_bad.status_code == 400
    r_bad2 = ext.patch("/api/hoshi/daily-settings", json={"auto_log_at_hour": -1})
    assert r_bad2.status_code == 400


def test_parse_bookmark_progress_json_variants():
    # Direct exploredCharCount (including 0)
    assert parse_bookmark_progress_json('{"exploredCharCount": 0}') == (0, None)
    assert parse_bookmark_progress_json(
        '{"exploredCharCount": 4200, "characterCount": 80000}'
    ) == (4200, 80000)

    # Fractional progress + metadata characterCount
    assert parse_bookmark_progress_json(
        '{"progress": 0.25}',
        metadata={"characterCount": 40000},
    ) == (10000, 40000)

    # Alternative keys
    assert parse_bookmark_progress_json(
        {"positionChars": 333, "bookTotalChars": 10000}
    ) == (333, 10000)


def test_adb_client_reads_bookmark_and_versioned_progress():
    class FakeAdb(HoshiAdbClient):
        def __init__(self, files: dict[str, str], dirs: dict[str, list[str]]):
            self.binary = "adb"
            self.serial = ""
            self.package = "moe.antimony.hoshi"
            self.connect = ""
            self.books_path_override = ""
            self.timeout = 5.0
            self.access_mode = "run-as"
            self.books_root = "files/Books"
            self._files = files
            self._dirs = dirs

        def _read_file(self, remote_path: str, *, via_run_as: bool):
            return self._files.get(remote_path)

        def _list_dir_names(self, remote_dir: str, *, via_run_as: bool):
            return list(self._dirs.get(remote_dir, []))

    adb = FakeAdb(
        files={
            "files/Books/BookA/metadata.json": json.dumps(
                {"title": "Book A", "characterCount": 50000}
            ),
            "files/Books/BookA/bookmark.json": json.dumps({"exploredCharCount": 1234}),
            "files/Books/BookB/metadata.json": json.dumps({"title": "Book B"}),
            "files/Books/BookB/progress_1_6_100_0.1.json": json.dumps(
                {"exploredCharCount": 500}
            ),
            "files/Books/BookB/progress_1_6_900_0.5.json": json.dumps(
                {"exploredCharCount": 2500}
            ),
        },
        dirs={
            "files/Books/BookA": ["metadata.json", "bookmark.json", "statistics.json"],
            "files/Books/BookB": [
                "metadata.json",
                "progress_1_6_100_0.1.json",
                "progress_1_6_900_0.5.json",
                "bookdata_1_6_20000_999.zip",
            ],
        },
    )

    meta_a = adb.read_metadata("BookA")
    assert adb.read_progress("BookA", metadata=meta_a) == (1234, 50000)

    meta_b = adb.read_metadata("BookB")
    assert adb.read_progress("BookB", metadata=meta_b) == (2500, 20000)


def test_poll_hoshi_adb_clamps_rereads_with_bookmark_position(client):
    from app.core.config import get_settings

    get_settings().yaml_config.hoshi.enabled = True
    get_settings().yaml_config.hoshi.log_mode = "manual"
    get_settings().yaml_config.hoshi.bootstrap = True
    get_settings().yaml_config.hoshi.min_submit_characters = 99999

    class StubAdb:
        def __init__(self, books):
            self._books = books

        def fetch_all_books(self):
            return self._books

    db = _db()
    try:
        # Poll 1: initial read to position 2000 (600s)
        b1 = AdbDeviceBook(
            folder="RereadBook",
            title="Reread Book",
            days=[
                ReadingStatDay(
                    title="Reread Book",
                    date_key="2026-12-10",
                    characters_read=2000,
                    reading_time=600.0,
                    last_statistic_modified=1,
                )
            ],
            access_mode="run-as",
            position_chars=2000,
            book_total_chars=60000,
        )
        r1 = poll_hoshi_adb(db, client=StubAdb([b1]))
        assert r1.ok is True
        assert r1.chars_bucketed == 2000.0

        # Poll 2: user re-reads earlier chapter — day charactersRead jumps to 3500,
        # but bookmark position stays at 2000 → MUST clamp (no new pending!)
        b2 = AdbDeviceBook(
            folder="RereadBook",
            title="Reread Book",
            days=[
                ReadingStatDay(
                    title="Reread Book",
                    date_key="2026-12-10",
                    characters_read=3500,
                    reading_time=1000.0,
                    last_statistic_modified=2,
                )
            ],
            access_mode="run-as",
            position_chars=2000,
            book_total_chars=60000,
        )
        r2 = poll_hoshi_adb(db, client=StubAdb([b2]))
        assert r2.ok is True
        assert r2.chars_bucketed == 0.0
        assert r2.skipped_reread >= 1

        bucket = db.query(HoshiBookBucket).filter_by(folder_id="adb:RereadBook").one()
        assert bucket.pending_chars == 2000.0
        assert bucket.position_chars == 2000
        assert bucket.book_total_chars == 60000

        # Poll 3: forward progress to 2600 → credits only +600
        b3 = AdbDeviceBook(
            folder="RereadBook",
            title="Reread Book",
            days=[
                ReadingStatDay(
                    title="Reread Book",
                    date_key="2026-12-10",
                    characters_read=4100,
                    reading_time=1180.0,
                    last_statistic_modified=3,
                )
            ],
            access_mode="run-as",
            position_chars=2600,
            book_total_chars=60000,
        )
        r3 = poll_hoshi_adb(db, client=StubAdb([b3]))
        assert r3.ok is True
        assert r3.chars_bucketed == 600.0
        db.refresh(bucket)
        assert bucket.pending_chars == 2600.0
        assert bucket.pending_seconds == 780.0
    finally:
        db.close()


def test_hoshi_adb_poll_script_helpers():
    from scripts.hoshi_adb_poll import build_books_payload, post_books_payload

    book = AdbDeviceBook(
        folder="MyBook",
        title="My Book",
        days=[
            ReadingStatDay(
                title="My Book",
                date_key="2026-12-10",
                characters_read=500,
                reading_time=120.0,
                last_statistic_modified=42,
            )
        ],
        access_mode="run-as",
        position_chars=500,
        book_total_chars=12000,
    )
    payload = build_books_payload([book])
    assert len(payload) == 1
    assert payload[0]["position_chars"] == 500
    assert payload[0]["book_total_chars"] == 12000
    assert payload[0]["statistics"][0]["charactersRead"] == 500

    calls = []

    class FakeResp:
        def __init__(self, status_code: int):
            self.status_code = status_code
            self.is_success = 200 <= status_code < 300

    def fake_post(url, *, json=None, headers=None, timeout=None):
        calls.append((url, json, headers))
        return FakeResp(200)

    url, resp = post_books_payload(
        "https://macmini.ts.net:8000/",
        payload,
        secret="topsecret",
        dry_run=True,
        post_fn=fake_post,
    )
    assert url == "https://macmini.ts.net:8000/api/webhooks/hoshi-stats?dry_run=true"
    assert resp.is_success
    assert calls[0][2]["X-Webhook-Secret"] == "topsecret"

    # Without secret, 404 on webhook path falls back to legacy ingest-stats
    fallback_calls = []

    def fallback_post(url, *, json=None, headers=None, timeout=None):
        fallback_calls.append(url)
        return FakeResp(404 if "/webhooks/" in url else 200)

    url2, resp2 = post_books_payload(
        "http://127.0.0.1:8000",
        payload,
        secret="",
        post_fn=fallback_post,
    )
    assert fallback_calls == [
        "http://127.0.0.1:8000/api/webhooks/hoshi-stats",
        "http://127.0.0.1:8000/api/hoshi/ingest-stats",
    ]
    assert url2.endswith("/api/hoshi/ingest-stats")
    assert resp2.is_success


def test_hoshi_daily_dump_resilient_catchup_and_once_per_day(client):
    from app.core.config import get_settings

    cfg = get_settings().yaml_config.hoshi
    cfg.enabled = True
    cfg.log_mode = "manual"
    cfg.min_submit_characters = 5000  # High threshold — daily dump must still log light days!
    get_settings().yaml_config.gsm.timezone = "America/Los_Angeles"

    tz = ZoneInfo("America/Los_Angeles")
    db = _db()
    try:
        add_session_fragment(
            db,
            folder_id="dailyBook",
            title="Light Reading Book",
            date_key="2026-12-10",
            chars=180,
            seconds=60.0,
            remote_total_for_day=180,
        )

        # Disabled by default → skips
        r_off = process_hoshi_daily_time_export(
            db, now=datetime(2026, 12, 11, 5, 0, tzinfo=tz)
        )
        assert r_off["skipped"] is True
        assert r_off["reason"] == "auto_log_at_time_off"

        # Enable daily dump at 04:00 local
        set_daily_settings(db, auto_log_at_time_enabled=True, auto_log_at_hour=4)

        # Before target hour (03:55) → skips
        r_early = process_hoshi_daily_time_export(
            db, now=datetime(2026, 12, 11, 3, 55, tzinfo=tz)
        )
        assert r_early["skipped"] is True
        assert r_early["reason"] == "before_target_hour"

        # Catch-up well past :05 (e.g., 06:37 after Mac mini sleep/restart) → dumps!
        r_run = process_hoshi_daily_time_export(
            db, now=datetime(2026, 12, 11, 6, 37, tzinfo=tz)
        )
        assert r_run["skipped"] is False
        assert r_run["books"] == 1
        assert r_run["chars_logged"] == 180.0
        assert get_daily_settings(db)["last_daily_log"] == "2026-12-11"

        bucket = db.query(HoshiBookBucket).filter_by(folder_id="dailyBook").one()
        assert bucket.pending_chars == 0.0
        assert bucket.total_logged_chars == 180.0
        assert bucket.total_logged_seconds == 60.0

        # Add more reading later same day — must NOT fire twice on same local day
        add_session_fragment(
            db,
            folder_id="dailyBook",
            title="Light Reading Book",
            date_key="2026-12-11",
            chars=220,
            seconds=80.0,
            remote_total_for_day=220,
        )
        r_again = process_hoshi_daily_time_export(
            db, now=datetime(2026, 12, 11, 21, 0, tzinfo=tz)
        )
        assert r_again["skipped"] is True
        assert r_again["reason"] == "already_ran_today"

        # Next local day at 04:15 → dumps the new 220 chars
        r_next = process_hoshi_daily_time_export(
            db, now=datetime(2026, 12, 12, 4, 15, tzinfo=tz)
        )
        assert r_next["skipped"] is False
        assert r_next["books"] == 1
        assert r_next["chars_logged"] == 220.0
        assert get_daily_settings(db)["last_daily_log"] == "2026-12-12"
    finally:
        db.close()


def test_scheduler_registers_hoshi_daily_job(tmp_path, monkeypatch):
    from app.core.config import reload_settings
    from app.db.session import init_db, reset_engine
    from app.workers import scheduler as sched_mod

    db_path = tmp_path / "sched.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    settings = reload_settings()
    settings.yaml_config.scheduler.enabled = True
    settings.yaml_config.hoshi.enabled = True
    settings.yaml_config.sheets.enabled = False
    settings.yaml_config.scheduler.tadoku_upstream_check = False
    reset_engine()
    init_db()

    sched_mod.stop_scheduler()
    try:
        s = sched_mod.start_scheduler()
        assert s is not None
        job = s.get_job("hoshi_daily_time_export")
        assert job is not None
        assert job.func is sched_mod.job_hoshi_daily_time_export
    finally:
        sched_mod.stop_scheduler()
        reset_engine()


def test_reading_ui_and_bucket_workflows(client):
    from app.core.config import get_settings

    cfg = get_settings().yaml_config.hoshi
    cfg.log_mode = "auto"
    cfg.min_submit_characters = 500
    cfg.auto_submit_idle_minutes = 30

    db = _db()
    try:
        add_session_fragment(
            db,
            folder_id="uiBook",
            title="UI Workflow Book",
            date_key="2026-12-10",
            chars=600,
            seconds=180.0,
            remote_total_for_day=600,
            position_chars=600,
            book_total_chars=12000,
        )
        bucket = db.query(HoshiBookBucket).filter_by(folder_id="uiBook").one()
        # Recent fragment → waiting_idle should be True with positive idle_remaining_seconds
        bucket.last_session_at = utcnow() - timedelta(minutes=5)
        db.commit()
        bucket_id = bucket.id
    finally:
        db.close()

    # Verify /api/hoshi/reading returns speed, idle countdown, sessions
    r_dash = client.get("/api/hoshi/reading")
    assert r_dash.status_code == 200
    dash = r_dash.json()
    row = next(b for b in dash["buckets"] if b["folder_id"] == "uiBook")
    assert row["waiting_idle"] is True
    assert row["idle_remaining_seconds"] > 0
    assert row["pending_chars_per_hour"] == 12000.0
    assert len(row["sessions"]) == 1

    # Rename & set per-book min chars override via PATCH
    r_patch = client.patch(
        f"/api/hoshi/buckets/{bucket_id}",
        json={"title": "Renamed Novel", "min_submit_characters": 1200},
    )
    assert r_patch.status_code == 200
    patched = r_patch.json()["bucket"]
    assert patched["title"] == "Renamed Novel"
    assert patched["min_submit_characters"] == 1200
    assert patched["min_submit_characters_override"] == 1200

    # Clear per-book min override
    r_clear = client.patch(
        f"/api/hoshi/buckets/{bucket_id}",
        json={"clear_min_submit": True},
    )
    assert r_clear.status_code == 200
    assert r_clear.json()["bucket"]["min_submit_characters_override"] is None

    # Discard pending clears bad spikes
    r_disc = client.post(f"/api/hoshi/buckets/{bucket_id}/discard")
    assert r_disc.status_code == 200
    assert r_disc.json()["bucket"]["pending_chars"] == 0.0

    # Add fresh fragment & log locally (without Tadoku push)
    db = _db()
    try:
        add_session_fragment(
            db,
            folder_id="uiBook",
            title="Renamed Novel",
            date_key="2026-12-11",
            chars=450,
            seconds=150.0,
            remote_total_for_day=450,
        )
    finally:
        db.close()

    r_sub = client.post(f"/api/hoshi/buckets/{bucket_id}/submit")
    assert r_sub.status_code == 200
    assert r_sub.json()["amount"] == 450.0

    # Check /reading HTML surfaces all new workflows
    page = client.get("/reading")
    assert page.status_code == 200
    html = page.text
    assert "Reading speed" in html
    assert "chars/hr" in html
    assert "data-idle-until" in html
    assert "Sessions &amp; history" in html
    assert 'data-act="discard-pending"' in html
    assert 'data-act="log-local"' in html
    assert 'data-act="save-book"' in html
    assert "/api/hoshi/daily-settings" in html
    assert 'id="pref-daily-enabled"' in html
    assert 'id="pref-daily-hour"' in html
    assert 'id="btn-save-daily"' in html


def test_ingest_stats_payload_preserves_zero_position(client):
    from app.core.config import get_settings

    cfg = get_settings().yaml_config.hoshi
    cfg.enabled = True
    cfg.log_mode = "manual"
    cfg.bootstrap = True

    db = _db()
    try:
        res = ingest_stats_payload(
            db,
            [
                {
                    "folder_id": "ZeroPos",
                    "title": "Zero Pos Book",
                    "position_chars": 0,
                    "book_total_chars": 10000,
                    "statistics": [
                        {
                            "title": "Zero Pos Book",
                            "dateKey": "2026-12-10",
                            "charactersRead": 500,
                            "readingTime": 60.0,
                            "lastStatisticModified": 1,
                        }
                    ],
                }
            ],
        )
        assert res.ok is True
        # Bookmark is at 0 while stats say 500 → clamped as re-read/noise!
        assert res.chars_bucketed == 0.0
        assert res.skipped_reread >= 1
        bucket = db.query(HoshiBookBucket).filter_by(folder_id="adb:ZeroPos").one()
        assert bucket.position_chars == 0
        assert bucket.book_total_chars == 10000
    finally:
        db.close()
