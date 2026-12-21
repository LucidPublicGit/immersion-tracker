"""Tests for Dashboard Resilient Consistency & Pace Insights (Item #4)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient

from app.api.goals import compute_dashboard_summary, router as goals_router
from app.api.routes import router as core_router
from app.core.config import reload_settings
from app.db.models import LogEntry
from app.db.session import get_db, init_db, reset_engine
from app.web.pages import home_page


@pytest.fixture()
def insights_env(tmp_path, monkeypatch):
    """Isolated SQLite DB + FastAPI app with goals & core routers plus `/` dashboard."""
    from app.tadoku import contest_cache

    db_path = tmp_path / "insights_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("WEBHOOK_SECRET", "")
    monkeypatch.delenv("TZ", raising=False)
    monkeypatch.setattr(contest_cache, "_cache_root", lambda: tmp_path / "contest_cache")

    settings = reload_settings()
    settings.yaml_config.gsm.timezone = "UTC"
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
    title: str = "Immersion Log",
    content_type: str = "anime",
    source: str = "manual",
    amount: float = 30.0,
    unit: str = "minutes",
    score: float = 15.0,
) -> LogEntry:
    entry = LogEntry(
        timestamp=ts,
        title=title,
        content_type=content_type,
        source=source,
        amount=amount,
        unit=unit,
        tadoku_score_estimate=score,
        activity="listening",
        language="ja",
        tadoku_mode="pending",
        tadoku_status="pending",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def test_consistency_empty_db(insights_env):
    """Empty DB returns clean zeros, None pace_delta_pct, 7 weekday slots, and welcoming note."""
    db = next(get_db())
    try:
        now = datetime(2026, 6, 14, 15, 0, tzinfo=timezone.utc)  # Sunday
        summary = compute_dashboard_summary(db, tz_name="UTC", now=now)
        c = summary.consistency

        assert c.active_days_30d == 0
        assert c.window_days == 30
        assert c.active_rate_30d == 0.0
        assert c.active_days_7d == 0
        assert c.pace_7d_avg == 0.0
        assert c.pace_30d_avg == 0.0
        assert c.pace_delta_pct is None
        assert len(c.day_of_week) == 7
        assert [d.day for d in c.day_of_week] == ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        assert all(d.avg_points == 0.0 and d.active_weeks == 0 and d.total_weeks == 4 for d in c.day_of_week)
        assert c.best_day is None
        assert c.slump_day is None
        assert "10" in c.recovery_note and "baseline" in c.recovery_note.lower()
    finally:
        db.close()


def test_consistency_known_30d_and_28d_pattern(insights_env):
    """Verify exact active_days_30d, active_days_7d, 7d vs 30d pace delta, and 28d day-of-week averages."""
    db = next(get_db())
    try:
        # Fixed Sunday: 2026-06-14 18:00 UTC
        # 30d window: 2026-05-16 .. 2026-06-14 (inclusive)
        # 28d window: 2026-05-18 (Mon) .. 2026-06-14 (Sun) — exact 4 occurrences per weekday
        # 7d window:  2026-06-08 (Mon) .. 2026-06-14 (Sun)
        now = datetime(2026, 6, 14, 18, 0, tzinfo=timezone.utc)
        today = date(2026, 6, 14)

        # Log outside 30d window (31 days ago) — must be excluded from consistency
        _insert_log(
            db,
            ts=datetime(2026, 5, 14, 12, 0, tzinfo=timezone.utc),
            score=999.0,
        )

        # Zero-activity log inside 30d window — must NOT count as active day
        _insert_log(
            db,
            ts=datetime(2026, 5, 16, 12, 0, tzinfo=timezone.utc),
            amount=0.0,
            score=0.0,
        )

        # Day 29 ago (2026-05-17, Sun, inside 30d but outside 28d): 30 pts
        _insert_log(
            db,
            ts=datetime(2026, 5, 17, 12, 0, tzinfo=timezone.utc),
            score=30.0,
        )

        # Over the 28-day window (2026-05-18 .. 2026-06-14):
        # - Every Sunday (4 occurrences): 40 pts in weeks 1-3, 60 pts in week 4 (today)
        #   => Sun 28d avg = (40+40+40+60)/4 = 45.0, active_weeks = 4
        # - Every Monday (4 occurrences): 20 pts in weeks 1-3, 40 pts in week 4 (in 7d)
        #   => Mon 28d avg = (20+20+20+40)/4 = 25.0, active_weeks = 4
        # - Every Wednesday (4 occurrences): 4 pts in weeks 1-2 only, 0 in weeks 3-4
        #   => Wed 28d avg = (4+4)/4 = 2.0, active_weeks = 2
        # - Every Friday (4 occurrences): 20 pts in weeks 1-3, 40 pts in week 4 (in 7d)
        #   => Fri 28d avg = (20+20+20+40)/4 = 25.0, active_weeks = 4
        # - Tue, Thu, Sat: 10 pts in weeks 1-3, 20 pts in week 4 (in 7d)
        #   => Tue/Thu/Sat 28d avg = (10+10+10+20)/4 = 12.5, active_weeks = 4
        for offset in range(28):
            d = today - timedelta(days=offset)
            in_last_7 = offset < 7
            wd = d.weekday()  # Mon=0 .. Sun=6
            if wd == 6:  # Sun
                pts = 60.0 if in_last_7 else 40.0
            elif wd in (0, 4):  # Mon, Fri
                pts = 40.0 if in_last_7 else 20.0
            elif wd == 2:  # Wed
                if offset >= 14:  # only weeks 1-2 (older two Wednesdays)
                    pts = 4.0
                else:
                    continue
            else:  # Tue, Thu, Sat
                pts = 20.0 if in_last_7 else 10.0
            _insert_log(
                db,
                ts=datetime(d.year, d.month, d.day, 12, 0, tzinfo=timezone.utc),
                score=pts,
            )

        summary = compute_dashboard_summary(db, tz_name="UTC", now=now)
        c = summary.consistency

        # Active days in 30d:
        # 2026-05-17 (1) + 28d window with 26 active days (all except 2 recent Wednesdays) = 27
        assert c.active_days_30d == 27
        assert c.window_days == 30
        assert c.active_rate_30d == 90.0
        # Active days in 7d: all 7 except Wednesday => 6
        assert c.active_days_7d == 6

        # 7d points: Sun(60) + Mon(40) + Fri(40) + Tue(20) + Thu(20) + Sat(20) = 200
        # 7d avg: 200 / 7 = 28.5714... -> 28.6
        assert c.pace_7d_avg == 28.6

        # 30d points:
        # 2026-05-17: 30
        # Weeks 1-3 (3 weeks): Sun(120) + Mon(60) + Fri(60) + Tue(30) + Thu(30) + Sat(30) + Wed(8) = 338
        # Week 4 (7d): 200
        # Total 30d = 30 + 338 + 200 = 568
        # 30d avg: 568 / 30 = 18.9333... -> 18.9
        assert c.pace_30d_avg == 18.9

        # Exact delta from raw averages: ((200/7) - (568/30)) / (568/30) * 100 = +50.9%
        expected_delta = round((((200.0 / 7.0) - (568.0 / 30.0)) / (568.0 / 30.0)) * 100.0, 1)
        assert c.pace_delta_pct == expected_delta
        assert c.pace_delta_pct > 0

        # Day-of-week breakdown
        dow_map = {item.day: item for item in c.day_of_week}
        assert len(c.day_of_week) == 7
        assert all(item.total_weeks == 4 for item in c.day_of_week)
        assert dow_map["Sun"].avg_points == 45.0
        assert dow_map["Sun"].active_weeks == 4
        assert dow_map["Mon"].avg_points == 25.0
        assert dow_map["Fri"].avg_points == 25.0
        assert dow_map["Tue"].avg_points == 12.5
        assert dow_map["Thu"].avg_points == 12.5
        assert dow_map["Sat"].avg_points == 12.5
        assert dow_map["Wed"].avg_points == 2.0
        assert dow_map["Wed"].active_weeks == 2

        assert c.best_day == "Sun"
        assert c.slump_day == "Wed"
        assert "+51%" in c.recovery_note or "above your 30-day baseline" in c.recovery_note
    finally:
        db.close()


def test_consistency_missed_yesterday_resilient_recovery_note(insights_env):
    """When streak == 0 (missed yesterday & today) but active_days_30d >= 5, show non-punitive recovery framing."""
    db = next(get_db())
    try:
        now = datetime(2026, 6, 14, 15, 0, tzinfo=timezone.utc)
        today = date(2026, 6, 14)

        # Log 10 days ago through 2 days ago (9 active days), skip yesterday and today
        for offset in range(2, 11):
            d = today - timedelta(days=offset)
            _insert_log(
                db,
                ts=datetime(d.year, d.month, d.day, 14, 0, tzinfo=timezone.utc),
                score=20.0,
            )

        summary = compute_dashboard_summary(db, tz_name="UTC", now=now)
        assert summary.streaks.current_days == 0
        assert summary.streaks.active_today is False

        c = summary.consistency
        assert c.active_days_30d == 9
        assert c.active_rate_30d == 30.0
        assert "9 of the last 30 days" in c.recovery_note
        assert "restarts momentum" in c.recovery_note
    finally:
        db.close()


def test_consistency_flat_daily_pace_has_no_slump_day(insights_env):
    """If every weekday has identical points, best_day is set and slump_day is None."""
    db = next(get_db())
    try:
        now = datetime(2026, 6, 14, 15, 0, tzinfo=timezone.utc)
        today = date(2026, 6, 14)

        for offset in range(28):
            d = today - timedelta(days=offset)
            _insert_log(
                db,
                ts=datetime(d.year, d.month, d.day, 12, 0, tzinfo=timezone.utc),
                score=20.0,
            )

        summary = compute_dashboard_summary(db, tz_name="UTC", now=now)
        c = summary.consistency
        assert c.best_day == "Mon"
        assert c.slump_day is None
        assert c.active_days_30d == 28
        assert c.active_days_7d == 7
    finally:
        db.close()


def test_consistency_respects_user_timezone(insights_env):
    """Logs near UTC midnight are bucketed by the user's configured IANA timezone."""
    db = next(get_db())
    try:
        # 2026-06-15 03:00 UTC is 2026-06-14 20:00 America/Los_Angeles (Sunday)
        now_utc = datetime(2026, 6, 15, 3, 0, tzinfo=timezone.utc)
        _insert_log(
            db,
            ts=datetime(2026, 6, 15, 2, 30, tzinfo=timezone.utc),  # Sun in LA, Mon in UTC
            score=40.0,
        )

        la_summary = compute_dashboard_summary(db, tz_name="America/Los_Angeles", now=now_utc)
        assert la_summary.today_date == "2026-06-14"
        assert la_summary.consistency.active_days_30d == 1
        assert la_summary.consistency.best_day == "Sun"

        utc_summary = compute_dashboard_summary(db, tz_name="UTC", now=now_utc)
        assert utc_summary.today_date == "2026-06-15"
        assert utc_summary.consistency.active_days_30d == 1
        assert utc_summary.consistency.best_day == "Mon"
    finally:
        db.close()


def test_dashboard_summary_http_and_home_page_html(insights_env):
    """/api/dashboard/summary exposes consistency; / renders Consistency & Pace UI cleanly."""
    r = insights_env.get("/api/dashboard/summary")
    assert r.status_code == 200
    payload = r.json()
    assert "consistency" in payload
    assert "streaks" in payload
    assert "goals" in payload
    c = payload["consistency"]
    assert c["window_days"] == 30
    assert len(c["day_of_week"]) == 7

    page = insights_env.get("/")
    assert page.status_code == 200
    html = page.text
    assert 'id="dash-consistency-section"' in html
    assert "Consistency &amp; Pace" in html
    assert 'id="consistency-rate-pill"' in html
    assert 'id="consistency-pace-pill"' in html
    assert 'id="dash-consistency-body"' in html
    assert "renderConsistencyInsights" in html
    # WCAG 1.4.1 non-color-only pace indicators present in renderer
    assert "▲" in html and "▼" in html and "●" in html
    # /progress remains hidden from topbar
    assert 'href="/progress"' not in html


def test_zero_activity_rows_excluded_from_streaks_and_active_days(insights_env):
    """Zero-activity rows (amount=0, score=0) must never inflate streaks or active_days_30d."""
    db = next(get_db())
    try:
        now = datetime(2026, 6, 14, 18, 0, tzinfo=timezone.utc)
        today = date(2026, 6, 14)

        # Insert zero-activity rows on today, yesterday, and 2 days ago
        for offset in range(3):
            d = today - timedelta(days=offset)
            _insert_log(
                db,
                ts=datetime(d.year, d.month, d.day, 12, 0, tzinfo=timezone.utc),
                amount=0.0,
                score=0.0,
            )

        summary = compute_dashboard_summary(db, tz_name="UTC", now=now)
        assert summary.streaks.current_days == 0
        assert summary.streaks.longest_days == 0
        assert summary.streaks.active_today is False
        assert summary.consistency.active_days_30d == 0
        assert summary.consistency.active_days_7d == 0
        assert summary.consistency.pace_delta_pct is None

        # Tiny baseline (< 0.05 pts/day over 30d => total < 1.5 pts) keeps pace_delta_pct=None
        _insert_log(
            db,
            ts=datetime(today.year, today.month, today.day, 14, 0, tzinfo=timezone.utc),
            amount=1.0,
            score=1.0,  # raw_pace_30d = 1/30 = 0.0333 < 0.05
        )
        summary2 = compute_dashboard_summary(db, tz_name="UTC", now=now)
        assert summary2.streaks.current_days == 1
        assert summary2.streaks.active_today is True
        assert summary2.consistency.active_days_30d == 1
        assert summary2.consistency.pace_delta_pct is None
    finally:
        db.close()
