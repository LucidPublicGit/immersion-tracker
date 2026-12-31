"""Tests for multi-contest Tadoku picker, rule precedence, unit/score fixes, user_id discovery, and Inbox warnings."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.tadoku_contests import router as tadoku_contests_router
from app.core.config import AppYamlConfig, ContentTypeDefault, get_settings, reload_settings
from app.db.models import CatalogItem, LogEntry
from app.db.session import get_engine, init_db, reset_engine
from app.ingest.service import create_log
from app.tadoku.client import (
    TadokuClient,
    load_active_contests_state,
    save_active_contests_state,
    save_cached_registrations,
)
from app.tadoku.rules import effective_source_modes, estimate_score, resolve_tadoku_mode


@pytest.fixture()
def contest_api(tmp_path, monkeypatch):
    """Isolated DB + FastAPI app mounting tadoku_contests_router at /api."""
    db_path = tmp_path / "contests.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("TADOKU_COOKIE", "")
    monkeypatch.setenv("TADOKU_SESSION_COOKIE", "")
    monkeypatch.setenv("IMMERSION_TADOKU_DRY_RUN", "1")

    settings = reload_settings()
    settings.yaml_config.tadoku.live_submit = False
    settings.yaml_config.tadoku.contest.name = "YAML Default Contest"
    settings.yaml_config.tadoku.contest.contest_id = "yaml-contest-uuid"
    settings.yaml_config.tadoku.contest.registration_id = "yaml-reg-uuid"

    reset_engine()
    init_db()

    test_app = FastAPI()
    test_app.include_router(tadoku_contests_router, prefix="/api")

    with TestClient(test_app) as tc:
        yield tc

    reset_engine()


def _db_session():
    SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    return SessionLocal()


# ---------------------------------------------------------------------------
# 1. Multi-contest API & TadokuClient._api_body()
# ---------------------------------------------------------------------------


def test_get_contests_falls_back_to_yaml_and_exposes_effective_modes(contest_api):
    r = contest_api.get("/api/tadoku/contests")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["source"] == "yaml"
    assert body["registration_ids"] == ["yaml-reg-uuid"]
    assert body["active_registration_ids"] == ["yaml-reg-uuid"]
    assert body["race_contest_id"] == "yaml-contest-uuid"
    assert body["race_contest_name"] == "YAML Default Contest"
    modes = body["effective_source_modes"]
    assert "youtube" in modes
    assert "audiobookshelf" in modes
    assert "fushi" in modes
    assert "steam" in modes


def test_patch_contests_multi_selection_and_client_body(contest_api, tmp_path):
    future_end = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    r = contest_api.patch(
        "/api/tadoku/contests",
        json={
            "registration_ids": ["reg-monthly-1", "reg-club-2", "reg-monthly-1"],
            "race_contest_id": "contest-club-2",
            "race_contest_name": "Year Club 2026",
            "contests_meta": {
                "reg-monthly-1": {
                    "contest_id": "contest-monthly-1",
                    "contest_name": "Monthly Round",
                    "contest_end": future_end,
                },
                "reg-club-2": {
                    "contest_id": "contest-club-2",
                    "contest_name": "Year Club 2026",
                    "contest_end": future_end,
                },
            },
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "db"
    assert body["registration_ids"] == ["reg-monthly-1", "reg-club-2"]
    assert body["active_registration_ids"] == ["reg-monthly-1", "reg-club-2"]
    assert body["ended_registration_ids"] == []
    assert body["race_contest_id"] == "contest-club-2"
    assert body["race_contest_name"] == "Year Club 2026"

    # TadokuClient._api_body sends BOTH active UUIDs
    client = TadokuClient(export_dir=str(tmp_path), dry_run=True)
    entry = LogEntry(
        content_type="book",
        title="Test Book",
        amount=10,
        unit="pages",
        activity="reading",
        language="ja",
        source="manual",
    )
    req_body = client._api_body(entry)
    assert req_body["registration_ids"] == ["reg-monthly-1", "reg-club-2"]


def test_ended_contest_annotated_and_excluded_from_submit(contest_api, tmp_path):
    past_end = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    future_end = (datetime.now(timezone.utc) + timedelta(days=45)).isoformat()

    r = contest_api.patch(
        "/api/tadoku/contests",
        json={
            "registration_ids": ["reg-ended", "reg-ongoing"],
            "race_contest_id": "contest-ongoing",
            "contests_meta": {
                "reg-ended": {
                    "contest_id": "contest-ended",
                    "contest_name": "Old Monthly Round",
                    "contest_end": past_end,
                },
                "reg-ongoing": {
                    "contest_id": "contest-ongoing",
                    "contest_name": "Active Club",
                    "contest_end": future_end,
                },
            },
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ended_registration_ids"] == ["reg-ended"]
    assert body["active_registration_ids"] == ["reg-ongoing"]
    assert any("Old Monthly Round" in w for w in body["warnings"])

    # TadokuClient._api_body excludes the ended registration automatically
    client = TadokuClient(export_dir=str(tmp_path), dry_run=True)
    entry = LogEntry(
        content_type="anime",
        title="Episode 1",
        amount=24,
        unit="minutes",
        activity="listening",
        language="ja",
        source="plex",
    )
    req_body = client._api_body(entry)
    assert req_body["registration_ids"] == ["reg-ongoing"]
    local = client.to_local_payload(entry)
    assert local["contest"]["registration_ids"] == ["reg-ongoing"]
    assert local["contest"]["skipped_ended_registration_ids"] == ["reg-ended"]


def test_registrations_dry_run_graceful_fallback_with_cache(contest_api):
    past_end = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    future_end = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    db = _db_session()
    try:
        save_cached_registrations(
            db,
            [
                {
                    "registration_id": "reg-1",
                    "contest_id": "c-1",
                    "contest_name": "Past Round",
                    "contest_end": past_end,
                },
                {
                    "registration_id": "reg-2",
                    "contest_id": "c-2",
                    "contest_name": "Ongoing Club",
                    "contest_end": future_end,
                },
            ],
        )
    finally:
        db.close()

    r = contest_api.get("/api/tadoku/registrations")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False
    assert body["reason"] == "dry_run"
    assert body["cached"] is True
    assert "Dry-run" in body["message"]
    by_id = {x["registration_id"]: x for x in body["registrations"]}
    assert by_id["reg-1"]["ended"] is True
    assert by_id["reg-2"]["ended"] is False
    assert "effective_source_modes" in body


def test_registrations_live_mocked_fetch_annotates_ended_and_caches(contest_api, monkeypatch):
    from app.api import tadoku_contests as mod

    past_end = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    future_end = (datetime.now(timezone.utc) + timedelta(days=20)).isoformat()

    monkeypatch.setattr(mod, "live_submit_blocked", lambda: False)
    monkeypatch.setattr(mod, "resolve_cookie", lambda: "tadoku_session=valid-tok")
    real_client = httpx.Client

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/contests/ongoing-registrations")
        return httpx.Response(
            200,
            json={
                "registrations": [
                    {
                        "id": "reg-live-ended",
                        "contest": {
                            "id": "c-ended",
                            "title": "Ended Round",
                            "contest_start": "2026-01-01T00:00:00Z",
                            "contest_end": past_end,
                            "official": True,
                        },
                    },
                    {
                        "id": "reg-live-active",
                        "contest": {
                            "id": "c-active",
                            "title": "Active Club",
                            "contest_start": "2026-01-01T00:00:00Z",
                            "contest_end": future_end,
                            "official": False,
                        },
                    },
                ]
            },
        )

    monkeypatch.setattr(
        mod.httpx,
        "Client",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )

    # Pre-select the ended one so we verify warnings update from fresh cache
    contest_api.patch(
        "/api/tadoku/contests",
        json={"registration_ids": ["reg-live-ended", "reg-live-active"]},
    )

    r = contest_api.get("/api/tadoku/registrations")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["cached"] is False
    by_id = {x["registration_id"]: x for x in body["registrations"]}
    assert by_id["reg-live-ended"]["ended"] is True
    assert by_id["reg-live-ended"]["selected"] is True
    assert by_id["reg-live-active"]["ended"] is False
    assert by_id["reg-live-active"]["selected"] is True
    assert body["ended_registration_ids"] == ["reg-live-ended"]
    assert body["active_registration_ids"] == ["reg-live-active"]


def test_post_tadoku_pull_endpoint_imports_logs(contest_api, monkeypatch):
    from app.tadoku import pull as pull_mod

    monkeypatch.setattr(pull_mod, "discover_user_id", lambda: "user-uuid-123")
    monkeypatch.setattr(
        pull_mod,
        "fetch_remote_logs",
        lambda uid: [
            {
                "id": "11111111-1111-1111-1111-111111111111",
                "description": "Pulled Novel",
                "tags": ["book"],
                "activity": {"id": 1, "name": "Reading"},
                "unit_key": "pages",
                "amount": 25,
                "score": 25.0,
                "language": {"code": "jpn"},
                "created_at": "2026-12-10T10:00:00Z",
            }
        ],
    )

    r = contest_api.post("/api/tadoku/pull")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["imported"] == 1
    assert body["remote_total"] == 1
    assert body["user_id"] == "user-uuid-123"

    # Second pull sees it already_local
    r2 = contest_api.post("/api/tadoku/pull")
    assert r2.status_code == 200
    assert r2.json()["imported"] == 0
    assert r2.json()["already_local"] == 1


# ---------------------------------------------------------------------------
# 2. Rule precedence & catalog override protection
# ---------------------------------------------------------------------------


def test_rule_precedence_per_source_not_shadowed_by_content_type_defaults(contest_api):
    cfg = AppYamlConfig()
    cfg.content_type_defaults = {
        "youtube": ContentTypeDefault(activity="listening", unit="minutes", tadoku_mode="pending"),
        "game": ContentTypeDefault(activity="reading", unit="minutes", tadoku_mode="pending"),
        "audiobook": ContentTypeDefault(activity="listening", unit="minutes_high_density", tadoku_mode="pending"),
        "book": ContentTypeDefault(activity="reading", unit="characters", tadoku_mode="auto"),
    }
    cfg.youtube.tadoku_default = "auto"
    cfg.steam.tadoku_default = "never"
    cfg.audiobookshelf.tadoku_default = "auto"
    cfg.hoshi.tadoku_default = ""  # empty → falls back to content_type_defaults["book"]

    db = _db_session()
    try:
        # Per-source defaults beat content_type_defaults
        assert resolve_tadoku_mode(db, "youtube", None, "youtube", cfg) == "auto"
        assert resolve_tadoku_mode(db, "game", None, "steam", cfg) == "never"
        assert resolve_tadoku_mode(db, "audiobook", None, "audiobookshelf", cfg) == "auto"

        # Empty per-source default falls back to content_type_defaults
        assert resolve_tadoku_mode(db, "book", None, "hoshi", cfg) == "auto"

        # Unknown/manual source uses content_type_defaults, then "pending"
        assert resolve_tadoku_mode(db, "book", None, "manual", cfg) == "auto"
        assert resolve_tadoku_mode(db, "unknown_type", None, "manual", cfg) == "pending"

        # CatalogItem.tadoku_override beats per-source default
        db.add(
            CatalogItem(
                series_key="yt:@blocked",
                display_title="Blocked Channel",
                content_type="youtube",
                tadoku_override="never",
            )
        )
        db.commit()
        assert resolve_tadoku_mode(db, "youtube", "yt:@blocked", "youtube", cfg) == "never"

        # effective_source_modes reports exact active mode & origin
        eff = effective_source_modes(cfg)
        assert eff["youtube"]["mode"] == "auto"
        assert eff["youtube"]["origin"] == "source_default"
        assert eff["steam"]["mode"] == "never"
        assert eff["audiobookshelf"]["mode"] == "auto"
        assert eff["hoshi"]["mode"] == "auto"
        assert eff["hoshi"]["origin"] == "content_type_default"
    finally:
        db.close()


def test_create_log_catalog_override_not_bypassed_by_ingest_sources(contest_api):
    db = _db_session()
    try:
        db.add(
            CatalogItem(
                series_key="vn:skip-me",
                display_title="Skip VN",
                content_type="visual_novel",
                tadoku_override="never",
            )
        )
        db.commit()

        # Ingest sources passing tadoku_mode_override must NOT bypass CatalogItem.tadoku_override
        for src in ("gsm", "audiobookshelf", "hoshi", "mokuro", "fushi"):
            entry = create_log(
                db,
                content_type="visual_novel",
                title="Skip VN",
                source=src,
                amount=1000,
                unit="characters",
                series_key="vn:skip-me",
                tadoku_mode_override="auto",
            )
            assert entry.tadoku_mode == "never", f"{src} bypassed catalog override"
            assert entry.tadoku_status == "skipped"

        # Manual Quick Log explicit override STILL wins (treated as force_mode=True)
        manual_entry = create_log(
            db,
            content_type="visual_novel",
            title="Skip VN",
            source="manual",
            amount=500,
            unit="characters",
            series_key="vn:skip-me",
            tadoku_mode_override="auto",
        )
        assert manual_entry.tadoku_mode == "auto"
        assert manual_entry.tadoku_status == "ready"

        # Explicit force_mode=True on non-manual source also wins
        forced_entry = create_log(
            db,
            content_type="visual_novel",
            title="Skip VN",
            source="gsm",
            amount=500,
            unit="characters",
            series_key="vn:skip-me",
            tadoku_mode_override="pending",
            force_mode=True,
        )
        assert forced_entry.tadoku_mode == "pending"
        assert forced_entry.tadoku_status == "pending"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 3. Deterministic unit/scoring fixes & session account.id discovery
# ---------------------------------------------------------------------------


def test_two_column_pages_converts_cleanly_to_pages_1_6x(contest_api, tmp_path):
    client = TadokuClient(export_dir=str(tmp_path), dry_run=True)
    entry = LogEntry(
        content_type="book",
        title="新聞記事",
        amount=10,
        unit="two_column_pages",
        activity="reading",
        language="ja",
        source="manual",
    )
    body = client._api_body(entry)
    assert body["unit_key"] == "pages"
    assert body["amount"] == 16.0
    assert "(10 two-col pages)" in body["description"]
    assert "duration_seconds" not in body

    local = client.to_local_payload(entry)
    assert local["two_column_conversion"]["converted_unit"] == "pages"
    assert local["two_column_conversion"]["converted_amount"] == 16.0
    assert local["two_column_conversion"]["note"] == "(10 two-col pages)"

    # Non-reading two_column_pages still rejected
    bad = LogEntry(
        content_type="anime",
        title="Bad",
        amount=10,
        unit="two_column_pages",
        activity="listening",
        language="ja",
        source="manual",
    )
    with pytest.raises(ValueError, match="does not support"):
        client._api_body(bad)


def test_minutes_high_density_estimate_matches_tadoku_duration_rate():
    cfg = AppYamlConfig()
    # Even if legacy YAML specifies 0.6, Tadoku API submits duration_seconds only (0.4/min)
    cfg.tadoku_scores = {
        "listening": {"minutes": 0.4, "minutes_high_density": 0.6},
        "speaking": {"minutes": 0.5, "minutes_high_density": 0.7},
    }
    assert estimate_score("listening", 10, "minutes_high_density", cfg) == 4.0
    assert estimate_score("listening", 10, "minutes", cfg) == 4.0
    assert estimate_score("speaking", 10, "minutes_high_density", cfg) == 5.0
    assert estimate_score("reading", 10, "two_column_pages", cfg) == 16.0


def test_discover_user_id_uses_identity_session_before_exports(tmp_path, monkeypatch):
    from app.tadoku import pull as pull_mod
    from app.tadoku import session as sess_mod

    settings = SimpleNamespace(yaml_config=AppYamlConfig())
    settings.yaml_config.tadoku.user_id = ""
    settings.yaml_config.tadoku.live_submit = True
    monkeypatch.setattr(pull_mod, "get_settings", lambda: settings)
    monkeypatch.setattr(sess_mod, "get_settings", lambda: settings)
    monkeypatch.setattr(sess_mod, "_live_submit_blocked", lambda: False)
    monkeypatch.setattr(sess_mod, "cookie_file_path", lambda: tmp_path / "missing.cookie")
    monkeypatch.setenv("TADOKU_COOKIE", "tadoku_session=tok-abc")
    sess_mod.invalidate_session_cache()

    real_client = httpx.Client

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/identity/session")
        return httpx.Response(
            200,
            json={"account": {"id": "acct-uuid-from-session", "email": "secret@example.com"}},
        )

    monkeypatch.setattr(
        sess_mod.httpx,
        "Client",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )

    uid = pull_mod.discover_user_id()
    assert uid == "acct-uuid-from-session"

    # Also verify check_session() caches account_id on SessionHealth
    sess_mod.invalidate_session_cache()
    health = sess_mod.check_session(force=True)
    assert health.status == "ok"
    assert health.account_id == "acct-uuid-from-session"
    assert sess_mod.get_session_account_id(probe_if_missing=False) == "acct-uuid-from-session"


# ---------------------------------------------------------------------------
# 4. Inbox UI controls & safety warnings
# ---------------------------------------------------------------------------


def test_queue_ui_controls_and_safety_warnings():
    from app.web.queue_ui import QUEUE_JS

    # Always-visible Tadoku account & contests drawer (even when ok)
    assert "tadoku-account-panel" in QUEUE_JS
    assert "Tadoku account &amp; contests" in QUEUE_JS
    assert "/api/tadoku/registrations" in QUEUE_JS
    assert "/api/tadoku/contests" in QUEUE_JS
    assert "/api/tadoku/pull" in QUEUE_JS
    assert "Pull from Tadoku" in QUEUE_JS
    assert "effective_source_modes" in QUEUE_JS
    assert "ENDED" in QUEUE_JS

    # Pre-approve >24h backdate warning
    assert "isLogOlderThan24h" in QUEUE_JS
    assert "Tadoku stamps submitted logs with the current time, not the original log date" in QUEUE_JS

    # Pushed log delete warning + direct tadoku.app link
    assert (
        "Deleting here removes only the local log; delete it on tadoku.app too or it may re-import on pull"
        in QUEUE_JS
    )
    assert "https://tadoku.app/logs/" in QUEUE_JS

    # High-density listening duration-only note
    assert "minutes_high_density" in QUEUE_JS
    assert "0.4/min" in QUEUE_JS


def test_is_log_older_than_24h_utc_accurate_across_timezones():
    """Naive UTC timestamps from SQLite must evaluate identically under LA and Tokyo TZs."""
    import os
    import re
    import subprocess

    from app.web.queue_ui import QUEUE_JS

    m_parse = re.search(r"function parseUtcIsoMs\([^)]*\)\{[\s\S]*?\n\}", QUEUE_JS)
    m_old = re.search(r"function isLogOlderThan24h\([^)]*\)\{[\s\S]*?\n\}", QUEUE_JS)
    assert m_parse and m_old, "Could not extract parseUtcIsoMs / isLogOlderThan24h from QUEUE_JS"

    script = (
        m_parse.group(0)
        + "\n"
        + m_old.group(0)
        + """
const assert = require('node:assert/strict');
const nowMs = Date.parse('2026-12-15T05:30:00Z');
// 23h 59m ago (naive UTC ISO, space-separated SQLite, and explicit Z) → NOT older than 24h
assert.equal(isLogOlderThan24h({timestamp: '2026-12-14T05:31:00'}, nowMs), false);
assert.equal(isLogOlderThan24h({timestamp: '2026-12-14 05:31:00'}, nowMs), false);
assert.equal(isLogOlderThan24h({timestamp: '2026-12-14T05:31:00Z'}, nowMs), false);
// 24h 01m ago (naive UTC ISO, space-separated SQLite, fractional seconds, explicit Z) → older than 24h
assert.equal(isLogOlderThan24h({timestamp: '2026-12-14T05:29:00'}, nowMs), true);
assert.equal(isLogOlderThan24h({timestamp: '2026-12-14 05:29:00'}, nowMs), true);
assert.equal(isLogOlderThan24h({timestamp: '2026-12-14T05:29:00.123456'}, nowMs), true);
assert.equal(isLogOlderThan24h({timestamp: '2026-12-14T05:29:00Z'}, nowMs), true);
// Explicit non-UTC offset: 2026-12-13T21:31:00-08:00 == 2026-12-14T05:31:00Z (23h59m ago)
assert.equal(isLogOlderThan24h({timestamp: '2026-12-13T21:31:00-08:00'}, nowMs), false);
// Explicit non-UTC offset: 2026-12-13T21:29:00-08:00 == 2026-12-14T05:29:00Z (24h01m ago)
assert.equal(isLogOlderThan24h({timestamp: '2026-12-13T21:29:00-08:00'}, nowMs), true);
console.log('OK');
"""
    )

    for tz in ("America/Los_Angeles", "Asia/Tokyo"):
        env = dict(os.environ, TZ=tz)
        res = subprocess.run(
            ["node", "-e", script],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"TZ={tz} failed: {res.stderr}"
        assert res.stdout.strip() == "OK"


def test_update_log_normalizes_offset_aware_timestamp_to_utc(contest_api):
    from app.ingest.service import update_log

    db = _db_session()
    try:
        entry = create_log(
            db,
            content_type="anime",
            title="TZ Test Show",
            source="manual",
            amount=24,
            unit="minutes",
        )
        # 2026-12-14 21:30:00-08:00 == 2026-12-15 05:30:00 UTC
        updated = update_log(db, entry, {"timestamp": "2026-12-14T21:30:00-08:00"})
        db.expire_all()
        reloaded = db.get(LogEntry, updated.id)
        assert reloaded is not None
        assert reloaded.timestamp.year == 2026
        assert reloaded.timestamp.month == 12
        assert reloaded.timestamp.day == 15
        assert reloaded.timestamp.hour == 5
        assert reloaded.timestamp.minute == 30
        assert reloaded.timestamp.second == 0
    finally:
        db.close()


def test_upcoming_contest_deferred_and_auto_switches_at_start_boundary(contest_api, tmp_path):
    """2026 stays active before 2027-01-01T00:00:00Z; 2027 activates automatically at boundary."""
    db = _db_session()
    try:
        save_active_contests_state(
            db,
            registration_ids=["reg-2026", "reg-2027"],
            race_contest_id="contest-2027",
            race_contest_name="Deep Weeb Club 2027",
            contests_meta={
                "reg-2026": {
                    "registration_id": "reg-2026",
                    "contest_id": "contest-2026",
                    "contest_name": "Deep Weeb Club 2026",
                    "contest_start": "2026-01-01",
                    "contest_end": "2026-12-31",
                },
                "reg-2027": {
                    "registration_id": "reg-2027",
                    "contest_id": "contest-2027",
                    "contest_name": "Deep Weeb Club 2027",
                    "contest_start": "2027-01-01",
                    "contest_end": "2027-12-31",
                },
            },
        )

        # Just before midnight UTC (Dec 31, 2026 23:59:00Z): 2026 active, 2027 upcoming
        before = datetime(2026, 12, 31, 23, 59, 0, tzinfo=timezone.utc)
        st_before = load_active_contests_state(db, now=before)
        assert st_before["active_registration_ids"] == ["reg-2026"]
        assert st_before["upcoming_registration_ids"] == ["reg-2027"]
        assert st_before["ended_registration_ids"] == []
        assert st_before["race_contest_id"] == "contest-2026"
        assert st_before["race_contest_name"] == "Deep Weeb Club 2026"

        # Exactly at midnight UTC (Jan 1, 2027 00:00:00Z): 2026 ended, 2027 active
        at_cutover = datetime(2027, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        st_after = load_active_contests_state(db, now=at_cutover)
        assert st_after["active_registration_ids"] == ["reg-2027"]
        assert st_after["upcoming_registration_ids"] == []
        assert st_after["ended_registration_ids"] == ["reg-2026"]
        assert st_after["race_contest_id"] == "contest-2027"
        assert st_after["race_contest_name"] == "Deep Weeb Club 2027"
    finally:
        db.close()


def test_tadoku_rollover_script_helpers(tmp_path):
    from scripts.tadoku_rollover import (
        build_rollover_payload,
        format_contest_display_name,
        parse_contest_id,
        update_settings_yaml,
    )

    cid = parse_contest_id(
        "https://tadoku.app/contests/3ca5e00a-f51f-4238-b2f4-bb630ce76019/leaderboard/1"
    )
    assert cid == "3ca5e00a-f51f-4238-b2f4-bb630ce76019"
    assert format_contest_display_name(
        "KanjiEater's Deep Weeb Club 2027年", "2027-01-01", "2027-12-31"
    ) == "KanjiEater's Deep Weeb Club 2027年 (Jan 1, 2027 ~ Dec 31, 2027)"

    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text(
        "tadoku:\n  contest:\n    name: Old\n    contest_id: old-cid\n    registration_id: old-reg\n",
        encoding="utf-8",
    )
    prev = update_settings_yaml(
        settings_file,
        contest_id=cid,
        registration_id="new-reg",
        display_name="New 2027",
    )
    assert prev["contest_id"] == "old-cid"
    assert cid in settings_file.read_text(encoding="utf-8")

    payload = build_rollover_payload(
        new_meta={
            "contest_id": cid,
            "title": "Deep Weeb Club 2027",
            "contest_start": "2027-01-01",
            "contest_end": "2027-12-31",
            "official": False,
            "languages": ["jpn"],
        },
        new_registration_id="new-reg",
        existing_state={
            "active_registration_ids": ["old-reg"],
            "contests_meta": {
                "old-reg": {
                    "registration_id": "old-reg",
                    "contest_id": "old-cid",
                    "contest_name": "Deep Weeb Club 2026",
                    "contest_start": "2026-01-01",
                    "contest_end": "2026-12-31",
                }
            },
        },
    )
    assert payload["registration_ids"] == ["old-reg", "new-reg"]
    assert payload["race_contest_id"] == cid
    assert set(payload["contests_meta"]) == {"old-reg", "new-reg"}
