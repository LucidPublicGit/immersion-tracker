"""Tests for Dashboard goals, timezone-accurate rollups, streaks, mix, active works, and timeline."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient

from app.api.goals import compute_dashboard_summary, router as goals_router
from app.api.routes import router as core_router
from app.core.config import reload_settings
from app.core.timezone import (
    TIMEZONE_STATE_KEY,
    get_app_timezone_name,
    get_app_zoneinfo,
    set_app_timezone_name,
    to_local_date,
)
from app.db.models import CatalogItem, HoshiBookBucket, LogEntry
from app.db.session import get_db, init_db, reset_engine
from app.sheets.state import set_state
from app.tadoku.client import ACTIVE_CONTESTS_STATE_KEY
from app.web.pages import home_page


@pytest.fixture()
def goals_env(tmp_path, monkeypatch):
    """Isolated SQLite DB + FastAPI app with both core routes and goals router mounted at /api."""
    from app.tadoku import contest_cache

    db_path = tmp_path / "goals_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("WEBHOOK_SECRET", "")
    monkeypatch.delenv("TZ", raising=False)
    monkeypatch.setattr(contest_cache, "_cache_root", lambda: tmp_path / "contest_cache")

    settings = reload_settings()
    settings.yaml_config.gsm.timezone = "America/Los_Angeles"
    settings.yaml_config.tadoku.contest.contest_id = ""
    settings.yaml_config.tadoku.contest.registration_id = ""
    settings.yaml_config.tadoku.contest.name = ""
    reset_engine()
    init_db()

    test_app = FastAPI()
    test_app.include_router(core_router, prefix="/api")
    test_app.include_router(goals_router, prefix="/api")

    @test_app.get("/", response_class=HTMLResponse)
    def _index():
        return home_page()

    with TestClient(test_app) as tc:
        yield tc

    reset_engine()


def _insert_log(
    db,
    *,
    ts: datetime,
    title: str = "Test Work",
    content_type: str = "anime",
    source: str = "manual",
    amount: float = 30.0,
    unit: str = "minutes",
    score: float = 12.0,
    series_key: str | None = None,
    activity: str = "listening",
) -> LogEntry:
    entry = LogEntry(
        timestamp=ts,
        title=title,
        content_type=content_type,
        source=source,
        amount=amount,
        unit=unit,
        tadoku_score_estimate=score,
        series_key=series_key,
        activity=activity,
        language="ja",
        tadoku_mode="pending",
        tadoku_status="pending",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


# ── 1. Timezone helper tests ─────────────────────────────────────────────────


def test_timezone_priority_and_validation(goals_env, monkeypatch):
    db = next(get_db())
    try:
        settings = reload_settings()
        # Fallback to UTC when everything is invalid/empty
        monkeypatch.delenv("TZ", raising=False)
        settings.yaml_config.gsm.timezone = "Invalid/Zone"
        assert get_app_timezone_name(db) == "UTC"

        # gsm.timezone wins over UTC fallback
        settings.yaml_config.gsm.timezone = "America/Los_Angeles"
        assert get_app_timezone_name(db) == "America/Los_Angeles"

        # TZ env wins over gsm.timezone
        monkeypatch.setenv("TZ", "America/New_York")
        assert get_app_timezone_name(db) == "America/New_York"

        # Invalid TZ falls back to gsm.timezone
        monkeypatch.setenv("TZ", "Not/AZone")
        assert get_app_timezone_name(db) == "America/Los_Angeles"

        # DB SheetSyncState key app:timezone wins over TZ & gsm.timezone
        monkeypatch.setenv("TZ", "America/New_York")
        saved = set_app_timezone_name(db, "Asia/Tokyo")
        assert saved == "Asia/Tokyo"
        assert get_app_timezone_name(db) == "Asia/Tokyo"
        assert get_app_zoneinfo(db) == ZoneInfo("Asia/Tokyo")

        # Invalid DB value falls through to TZ
        set_state(db, TIMEZONE_STATE_KEY, "Mars/Phobos")
        assert get_app_timezone_name(db) == "America/New_York"

        # Invalid input to set_app_timezone_name raises ValueError
        with pytest.raises(ValueError):
            set_app_timezone_name(db, "Mars/Olympus")
        with pytest.raises(ValueError):
            set_app_timezone_name(db, "   ")
    finally:
        db.close()


def test_to_local_date_handles_naive_and_aware_utc():
    la = ZoneInfo("America/Los_Angeles")
    tokyo = ZoneInfo("Asia/Tokyo")

    # 2026-12-15 05:30 UTC == 2026-12-14 21:30 America/Los_Angeles == 2026-12-15 14:30 Asia/Tokyo
    naive_utc = datetime(2026, 12, 15, 5, 30, 0)
    aware_utc = datetime(2026, 12, 15, 5, 30, 0, tzinfo=timezone.utc)

    assert to_local_date(naive_utc, la) == date(2026, 12, 14)
    assert to_local_date(aware_utc, la) == date(2026, 12, 14)
    assert to_local_date(naive_utc, tokyo) == date(2026, 12, 15)


# ── 2. Timezone-accurate timeline, Today, and streaks (late-evening Pacific) ─


def test_pacific_late_evening_log_buckets_to_local_day_across_timeline_today_and_streaks(
    goals_env,
):
    """
    A log at 2026-12-14 21:30 America/Los_Angeles (2026-12-15 05:30 UTC) must count
    toward 2026-12-14 in Today, streaks, and the heatmap/timeline.
    """
    db = next(get_db())
    try:
        set_app_timezone_name(db, "America/Los_Angeles")
        # Stored as naive UTC (typical SQLite round-trip)
        _insert_log(
            db,
            ts=datetime(2026, 12, 15, 5, 30, 0),
            title="Late Night Anime",
            content_type="anime",
            source="plex",
            amount=45.0,
            unit="minutes",
            score=18.0,
            series_key="anime:late-night",
        )
        # Year boundary: 2026-12-31 22:00 America/Los_Angeles == 2027-01-01 06:00 UTC
        _insert_log(
            db,
            ts=datetime(2027, 1, 1, 6, 0, 0),
            title="New Years Eve VN",
            content_type="visual_novel",
            source="gsm",
            amount=6000.0,
            unit="characters",
            score=10.0,
            series_key="vn:nye",
            activity="reading",
        )

        # 1) Heatmap / timeline API in America/Los_Angeles
        r_la = goals_env.get("/api/metrics/timeline?year=2026&tz=America/Los_Angeles")
        assert r_la.status_code == 200
        t_la = r_la.json()
        assert t_la["timezone"] == "America/Los_Angeles"
        assert 2026 in t_la["available_years"]
        dates_la = {d["date"]: d for d in t_la["days"]}
        assert "2026-12-14" in dates_la
        assert "2026-12-15" not in dates_la
        assert dates_la["2026-12-14"]["hours"] == pytest.approx(0.75, abs=1e-3)
        # Dec 31 Pacific log stays in 2026!
        assert "2026-12-31" in dates_la
        assert dates_la["2026-12-31"]["characters"] == 6000.0

        # Same log in UTC buckets into 2026-12-15 (and NYE log spills into 2027)
        r_utc = goals_env.get("/api/metrics/timeline?year=2026&tz=UTC")
        assert r_utc.status_code == 200
        dates_utc = {d["date"]: d for d in r_utc.json()["days"]}
        assert "2026-12-15" in dates_utc
        assert "2026-12-14" not in dates_utc
        assert "2026-12-31" not in dates_utc
        assert 2027 in r_utc.json()["available_years"]

        # 2) Today + streaks evaluated at 2026-12-14 22:00 America/Los_Angeles (2026-12-15 06:00 UTC)
        now_utc = datetime(2026, 12, 15, 6, 0, 0, tzinfo=timezone.utc)
        summary = compute_dashboard_summary(db, tz_name="America/Los_Angeles", now=now_utc)
        assert summary.timezone == "America/Los_Angeles"
        assert summary.today_date == "2026-12-14"
        assert summary.today.minutes == 45.0
        assert summary.today.score == 18.0
        assert summary.today.logs == 1
        assert summary.streaks.active_today is True
        assert summary.streaks.current_days == 1
        assert summary.streaks.longest_days == 1
        assert summary.streaks.last_active_date == "2026-12-14"
    finally:
        db.close()


def test_invalid_timezone_param_returns_400(goals_env):
    assert goals_env.get("/api/metrics/timeline?tz=Not/Valid").status_code == 400
    assert goals_env.get("/api/dashboard/summary?tz=Not/Valid").status_code == 400


# ── 3. Goals CRUD & validation ───────────────────────────────────────────────


def test_goals_get_put_and_validation(goals_env):
    # Initial state: all targets null, timezone resolved
    r0 = goals_env.get("/api/goals")
    assert r0.status_code == 200
    g0 = r0.json()
    assert g0["daily_minutes"] is None
    assert g0["monthly_score"] is None
    assert g0["timezone"] == "America/Los_Angeles"

    # Persist targets + timezone
    payload = {
        "daily_minutes": 90,
        "daily_characters": 12000,
        "daily_score": 40.5,
        "monthly_score": 1200,
        "monthly_minutes": 2400,
        "monthly_characters": 350000,
        "timezone": "Asia/Tokyo",
    }
    r1 = goals_env.put("/api/goals", json=payload)
    assert r1.status_code == 200
    g1 = r1.json()
    for k, v in payload.items():
        assert g1[k] == v

    # Persists across GET
    r2 = goals_env.get("/api/goals")
    assert r2.status_code == 200
    assert r2.json() == g1

    # Negative value rejected (422)
    r_neg = goals_env.put("/api/goals", json={"daily_minutes": -10})
    assert r_neg.status_code == 422

    # Invalid timezone rejected (400)
    r_bad_tz = goals_env.put("/api/goals", json={"daily_minutes": 60, "timezone": "Bogus/TZ"})
    assert r_bad_tz.status_code == 400


# ── 4. Streaks, rollups, contest, goal progress, mix, active works + Hoshi ──


def test_dashboard_summary_rollups_streaks_goals_mix_contest_and_hoshi_eta(goals_env):
    db = next(get_db())
    try:
        set_app_timezone_name(db, "America/Los_Angeles")
        # Fixed reference instant: 2026-12-15 12:00 America/Los_Angeles == 2026-12-15 20:00 UTC
        now_utc = datetime(2026, 12, 15, 20, 0, 0, tzinfo=timezone.utc)

        # Save goals
        goals_env.put(
            "/api/goals",
            json={
                "daily_minutes": 60,
                "daily_characters": 10000,
                "daily_score": 30,
                "monthly_score": 600,
                "monthly_minutes": 1500,
                "monthly_characters": 200000,
            },
        )

        # Configure cached active contest covering Dec 1..Dec 31 2026
        set_state(
            db,
            ACTIVE_CONTESTS_STATE_KEY,
            json.dumps(
                {
                    "registration_ids": ["reg-dec-2026"],
                    "race_contest_id": "contest-dec-2026",
                    "race_contest_name": "December Round 2026",
                    "contests_meta": {
                        "reg-dec-2026": {
                            "registration_id": "reg-dec-2026",
                            "contest_id": "contest-dec-2026",
                            "contest_name": "December Round 2026",
                            "contest_start": "2026-12-01T00:00:00Z",
                            "contest_end": "2026-12-31T23:59:59Z",
                        }
                    },
                }
            ),
        )

        # Catalog items (one active book, one finished anime to verify exclusion from active_works)
        db.add(
            CatalogItem(
                series_key="book:kiki",
                display_title="魔女の宅急便",
                content_type="book",
                progress_status="active",
            )
        )
        db.add(
            CatalogItem(
                series_key="anime:finished-show",
                display_title="Finished Show",
                content_type="anime",
                progress_status="finished",
            )
        )
        db.commit()

        # Hoshi bucket for book:kiki with reading speed = 10,000 chars / 1 hour = 10,000 chars/h
        # Remaining = 60,000 - 20,000 = 40,000 chars → 4.0 h estimated remaining
        db.add(
            HoshiBookBucket(
                folder_id="folder-kiki",
                title="魔女の宅急便",
                series_key="book:kiki",
                position_chars=20000,
                book_total_chars=60000,
                total_logged_chars=10000.0,
                total_logged_seconds=3600.0,
                pending_chars=0.0,
                pending_seconds=0.0,
            )
        )
        db.commit()

        # Logs:
        # Today (Dec 15): 45m anime (18 pts) + 12,000 chars book (20 pts)
        _insert_log(
            db,
            ts=datetime(2026, 12, 15, 18, 0, 0, tzinfo=timezone.utc),
            title="Frieren",
            content_type="anime",
            source="plex",
            amount=45.0,
            unit="minutes",
            score=18.0,
            series_key="anime:frieren",
        )
        _insert_log(
            db,
            ts=datetime(2026, 12, 15, 19, 0, 0, tzinfo=timezone.utc),
            title="Kiki raw",
            content_type="book",
            source="hoshi",
            amount=12000.0,
            unit="characters",
            score=20.0,
            series_key="book:kiki",
            activity="reading",
        )
        # Yesterday (Dec 14): finished show + manga
        _insert_log(
            db,
            ts=datetime(2026, 12, 14, 19, 0, 0, tzinfo=timezone.utc),
            title="Finished Show",
            content_type="anime",
            source="plex",
            amount=24.0,
            unit="minutes",
            score=9.6,
            series_key="anime:finished-show",
        )
        _insert_log(
            db,
            ts=datetime(2026, 12, 14, 20, 0, 0, tzinfo=timezone.utc),
            title="Yotsuba",
            content_type="manga",
            source="mokuro",
            amount=40.0,
            unit="comic_pages",
            score=8.0,
            series_key="manga:yotsuba",
            activity="reading",
        )
        # Dec 13 (3-day active streak: Dec 13, 14, 15)
        _insert_log(
            db,
            ts=datetime(2026, 12, 13, 19, 0, 0, tzinfo=timezone.utc),
            title="Frieren",
            content_type="anime",
            source="plex",
            amount=24.0,
            unit="minutes",
            score=9.6,
            series_key="anime:frieren",
        )
        # Earlier 4-day streak in Nov (Nov 20, 21, 22, 23 → within last_30d, outside last_7d & Dec contest)
        for day_num in (20, 21, 22, 23):
            _insert_log(
                db,
                ts=datetime(2026, 11, day_num, 19, 0, 0, tzinfo=timezone.utc),
                title="Kiki old",
                content_type="book",
                source="hoshi",
                amount=5000.0,
                unit="characters",
                score=8.0,
                series_key="book:kiki",
                activity="reading",
            )
        # Very old log in 2024 (outside 30d & year, inside all-time mix & cumulative work totals)
        _insert_log(
            db,
            ts=datetime(2024, 5, 10, 19, 0, 0, tzinfo=timezone.utc),
            title="Frieren S1",
            content_type="anime",
            source="youtube",
            amount=60.0,
            unit="minutes",
            score=24.0,
            series_key="anime:frieren",
        )

        summary = compute_dashboard_summary(db, tz_name="America/Los_Angeles", now=now_utc)

        # Rollups
        assert summary.today.minutes == 45.0
        assert summary.today.characters == 12000.0
        assert summary.today.score == pytest.approx(38.0)
        assert summary.today.logs == 2

        assert summary.last_7d.minutes == pytest.approx(45.0 + 24.0 + 24.0)
        assert summary.last_7d.characters == 12000.0
        assert summary.last_7d.comic_pages == 40.0
        assert summary.last_7d.logs == 5

        # last_30d includes Nov 20-23 (4 logs × 5000 chars) + 5 Dec logs = 9 logs
        assert summary.last_30d.characters == 32000.0
        assert summary.last_30d.logs == 9

        # this_month (Dec 2026): only the 5 Dec logs
        assert summary.this_month.logs == 5
        assert summary.this_month.score == pytest.approx(18.0 + 20.0 + 9.6 + 8.0 + 9.6)

        # Active contest (Dec 1..31 2026)
        assert summary.active_contest is not None
        assert summary.active_contest.contest_name == "December Round 2026"
        assert summary.active_contest.start_date == "2026-12-01"
        assert summary.active_contest.end_date == "2026-12-31"
        assert summary.active_contest.days_elapsed == 15
        assert summary.active_contest.days_total == 31
        assert summary.active_contest.days_remaining == 16
        assert summary.active_contest.ended is False
        assert summary.active_contest.logs == 5
        assert summary.active_contest.score == pytest.approx(65.2)

        # Streaks: current=3 (Dec 13-15), longest=4 (Nov 20-23)
        assert summary.streaks.current_days == 3
        assert summary.streaks.longest_days == 4
        assert summary.streaks.active_today is True
        assert summary.streaks.last_active_date == "2026-12-15"

        # Goals progress
        dp = summary.goals.today_progress
        assert dp["minutes"].pct == 75.0
        assert dp["minutes"].remaining == 15.0
        assert dp["minutes"].met is False
        assert dp["characters"].pct == 120.0
        assert dp["characters"].remaining == 0.0
        assert dp["characters"].met is True
        assert dp["score"].met is True

        mp = summary.goals.month_progress
        assert mp["score"].days_elapsed == 15
        assert mp["score"].days_in_month == 31
        assert mp["score"].projected == pytest.approx((65.2 / 15.0) * 31.0, abs=0.05)
        assert mp["score"].on_pace is False

        # Mix across windows
        assert set(summary.mix.keys()) == {"7d", "30d", "year", "all"}
        ct_7d = {s.key: s for s in summary.mix["7d"].by_content_type}
        assert {"anime", "book", "manga"} <= set(ct_7d.keys())
        assert sum(s.share_pct for s in summary.mix["7d"].by_content_type) == pytest.approx(100.0, abs=0.3)
        src_all = {s.key: s for s in summary.mix["all"].by_source}
        assert "youtube" in src_all
        assert "youtube" not in {s.key for s in summary.mix["year"].by_source}

        # Active works: finished show excluded; kiki uses Catalog display_title + cumulative chars + Hoshi ETA
        work_by_sk = {w.series_key: w for w in summary.active_works}
        assert "anime:finished-show" not in work_by_sk
        assert "book:kiki" in work_by_sk
        kiki = work_by_sk["book:kiki"]
        assert kiki.display_title == "魔女の宅急便"
        assert kiki.characters == 32000.0  # cumulative: 12k + 4×5k
        assert kiki.chars_per_hour == pytest.approx(10000.0)
        assert kiki.estimated_remaining_hours == pytest.approx(4.0)
        assert kiki.percent_complete == pytest.approx(33.3, abs=0.1)

        # Frieren cumulative hours includes 2024 log (45 + 24 + 60 = 129m = 2.15h)
        frieren = work_by_sk["anime:frieren"]
        assert frieren.hours == pytest.approx(2.15, abs=0.01)
        assert frieren.last_logged_date == "2026-12-15"
    finally:
        db.close()


def test_streak_grace_period_when_active_yesterday_but_not_today(goals_env):
    db = next(get_db())
    try:
        set_app_timezone_name(db, "UTC")
        # Logged Dec 13 & Dec 14, not yet on Dec 15
        _insert_log(db, ts=datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc))
        _insert_log(db, ts=datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc))

        now_dec15 = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)
        s1 = compute_dashboard_summary(db, tz_name="UTC", now=now_dec15)
        assert s1.streaks.active_today is False
        assert s1.streaks.current_days == 2
        assert s1.streaks.longest_days == 2
        assert s1.streaks.last_active_date == "2026-12-14"

        # By Dec 16 with no new logs, streak breaks to 0 while longest remains 2
        now_dec16 = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        s2 = compute_dashboard_summary(db, tz_name="UTC", now=now_dec16)
        assert s2.streaks.active_today is False
        assert s2.streaks.current_days == 0
        assert s2.streaks.longest_days == 2
    finally:
        db.close()


def test_dashboard_summary_http_endpoint_and_no_contest_null(goals_env):
    r = goals_env.get("/api/dashboard/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["active_contest"] is None
    assert body["streaks"]["current_days"] == 0
    assert body["active_works"] == []
    assert set(body["mix"].keys()) == {"7d", "30d", "year", "all"}


def test_active_contest_resolves_from_disk_snapshot_when_meta_lacks_dates(
    goals_env, tmp_path, monkeypatch
):
    """
    Regression test: contest_cache.py writes only cache bookkeeping to meta.json
    while contest start/end/title live under snapshot['contest'] in snapshot.json.
    """
    from app.tadoku import contest_cache

    cache_root = tmp_path / "contest_cache"
    monkeypatch.setattr(contest_cache, "_cache_root", lambda: cache_root)

    contest_id = "disk-contest-2026-12"
    cdir = cache_root / contest_id
    cdir.mkdir(parents=True, exist_ok=True)
    # Realistic meta.json written by contest_cache.py (no start/end/title)
    (cdir / "meta.json").write_text(
        json.dumps(
            {
                "contest_id": contest_id,
                "fetched_at": "2026-12-10T12:00:00+00:00",
                "user_count": 25,
                "activity_refreshed": 25,
                "activity_reused": 0,
            }
        ),
        encoding="utf-8",
    )
    # Realistic snapshot.json written by contest_cache.py (nested under "contest")
    (cdir / "snapshot.json").write_text(
        json.dumps(
            {
                "contest": {
                    "id": contest_id,
                    "title": "Winter Club Round 2026",
                    "start": "2026-12-01",
                    "end": "2026-12-20",
                    "official": True,
                    "languages": ["jpn"],
                },
                "summary": {"participant_count": 25, "total_score": 500.0},
                "users": [],
            }
        ),
        encoding="utf-8",
    )

    db = next(get_db())
    try:
        set_app_timezone_name(db, "UTC")
        # Save only race_contest_id with NO contests_meta dates so Step 3 disk fallback runs
        set_state(
            db,
            ACTIVE_CONTESTS_STATE_KEY,
            json.dumps(
                {
                    "registration_ids": ["reg-disk-1"],
                    "race_contest_id": contest_id,
                    "race_contest_name": "",
                }
            ),
        )
        # One log inside Dec 1..Dec 20, one log outside (Nov 30)
        _insert_log(
            db,
            ts=datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc),
            title="Inside Contest Book",
            content_type="book",
            amount=10000.0,
            unit="characters",
            score=16.5,
            activity="reading",
        )
        _insert_log(
            db,
            ts=datetime(2026, 11, 30, 15, 0, tzinfo=timezone.utc),
            title="Before Contest",
            content_type="book",
            amount=5000.0,
            unit="characters",
            score=8.0,
            activity="reading",
        )

        now_utc = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
        summary = compute_dashboard_summary(db, tz_name="UTC", now=now_utc)
        assert summary.active_contest is not None
        assert summary.active_contest.contest_id == contest_id
        assert summary.active_contest.contest_name == "Winter Club Round 2026"
        assert summary.active_contest.start_date == "2026-12-01"
        assert summary.active_contest.end_date == "2026-12-20"
        assert summary.active_contest.days_total == 20
        assert summary.active_contest.days_elapsed == 12
        assert summary.active_contest.days_remaining == 8
        assert summary.active_contest.ended is False
        assert summary.active_contest.logs == 1
        assert summary.active_contest.characters == 10000.0
        assert summary.active_contest.score == pytest.approx(16.5)
    finally:
        db.close()


# ── 5. Dashboard HTML checks (UI elements & AGENTS.md topbar rule) ──────────


def test_dashboard_html_contains_new_sections_and_keeps_progress_hidden_from_topbar(goals_env):
    r = goals_env.get("/")
    assert r.status_code == 200
    html = r.text

    # New Dashboard widgets & controls
    assert 'id="dash-rollups"' in html
    assert 'id="dash-goals-bars"' in html
    assert 'id="btn-edit-goals"' in html
    assert 'id="goals-modal"' in html
    assert "/api/goals" in html
    assert "/api/dashboard/summary" in html
    assert 'id="mix-window-chips"' in html
    assert 'id="mix-mode-chips"' in html
    assert 'id="active-works-list"' in html
    assert 'id="timeline-year-switcher"' in html
    assert "/logs?date=" in html
    assert "/logs?series_key=" in html

    # AGENTS.md invariant: /progress must remain hidden from topbar navigation
    nav_match = re.search(r"<header\b.*?</header>", html, re.S)
    assert nav_match is not None
    assert "/progress" not in nav_match.group(0)


def test_metrics_timeline_on_main_app_client_backwards_compat(client):
    r_log = client.post(
        "/api/logs",
        json={
            "content_type": "anime",
            "title": "Compat Show",
            "amount": 30,
            "unit": "minutes",
            "source": "manual",
            "timestamp": "2026-12-15T05:30:00Z",
        },
    )
    assert r_log.status_code == 201

    r_tl = client.get("/api/metrics/timeline?year=2026&tz=America/Los_Angeles")
    assert r_tl.status_code == 200
    tl = r_tl.json()
    assert tl["year"] == 2026
    assert tl["timezone"] == "America/Los_Angeles"
    assert 2026 in tl["available_years"]
    assert any(d["date"] == "2026-12-14" for d in tl["days"])

    # /api/metrics remains 100% backwards-compatible
    r_m = client.get("/api/metrics")
    assert r_m.status_code == 200
    m = r_m.json()
    assert m["total_logs"] >= 1
    assert m["total_minutes"] >= 30.0
