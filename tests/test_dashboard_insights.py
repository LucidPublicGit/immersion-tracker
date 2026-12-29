"""Tests for Dashboard Resilient Consistency & Pace Insights (Item #4)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re
import shutil
import subprocess
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.api.goals import ActiveWorkOut, compute_dashboard_summary, router as goals_router
from app.api.routes import router as core_router
from app.core.config import reload_settings
from app.db.models import CatalogItem, LogEntry, MediaMetadata
from app.db.session import get_db, get_engine, init_db, reset_engine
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
    series_key: str | None = None,
    season: int | None = None,
    episode: int | None = None,
    activity: str = "listening",
    tadoku_status: str = "pending",
) -> LogEntry:
    entry = LogEntry(
        timestamp=ts,
        title=title,
        content_type=content_type,
        series_key=series_key,
        season=season,
        episode=episode,
        source=source,
        amount=amount,
        unit=unit,
        tadoku_score_estimate=score,
        activity=activity,
        language="ja",
        tadoku_mode="pending",
        tadoku_status=tadoku_status,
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


def _find_node() -> str | None:
    node_bin = shutil.which("node") or "/Users/lucid/.local/node/bin/node"
    if node_bin and Path(node_bin).exists():
        return node_bin
    return None


def _extract_dashboard_inline_scripts(html: str) -> list[str]:
    scripts: list[str] = []
    for match in re.finditer(
        r"<script([^>]*)>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE
    ):
        attrs, body = match.group(1), match.group(2)
        if re.search(r"\bsrc\s*=", attrs, flags=re.IGNORECASE):
            continue
        if body.strip():
            scripts.append(body)
    return scripts


def test_active_works_prefill_fields_and_o1_queries(insights_env):
    """ActiveWorkOut exposes last_season, next_episode, last_amount, last_unit with O(1) SQL queries."""
    db = next(get_db())
    try:
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        db.add(
            CatalogItem(
                series_key="anime:frieren",
                display_title="葬送のフリーレン",
                content_type="anime",
                default_unit="minutes",
                progress_status="active",
            )
        )
        db.commit()

        # Older S1E12 and newer S2E1 -> last_season=2, next_episode=2, last_amount=24.0, last_unit='minutes'
        _insert_log(
            db,
            ts=now - timedelta(days=4),
            title="Frieren",
            content_type="anime",
            series_key="anime:frieren",
            season=1,
            episode=12,
            amount=23.0,
            unit="minutes",
            score=9.2,
        )
        _insert_log(
            db,
            ts=now - timedelta(days=1),
            title="Frieren",
            content_type="anime",
            series_key="anime:frieren",
            season=2,
            episode=1,
            amount=24.0,
            unit="minutes",
            score=9.6,
        )
        # Manga with volume number (no season) -> last_season=None, next_episode=4, last_amount=32.5, last_unit='comic_pages'
        _insert_log(
            db,
            ts=now - timedelta(hours=2),
            title="Yotsuba",
            content_type="manga",
            series_key="manga:yotsuba",
            season=None,
            episode=3,
            amount=32.5,
            unit="comic_pages",
            score=6.5,
            activity="reading",
        )
        # Visual novel without season/episode -> last_season=None, next_episode=None, last_amount=8500.0, last_unit='characters'
        _insert_log(
            db,
            ts=now - timedelta(days=2),
            title="Steins;Gate",
            content_type="visual_novel",
            series_key="vn:sg",
            amount=8500.0,
            unit="characters",
            score=21.25,
            activity="reading",
        )
        # Add 20 more logs across extra works to prove query count stays O(1) (no N+1)
        for i in range(20):
            _insert_log(
                db,
                ts=now - timedelta(days=10) + timedelta(hours=i),
                title=f"Show {i % 6}",
                content_type="anime",
                series_key=f"anime:show-{i % 6}",
                season=1,
                episode=(i % 10) + 1,
                amount=24.0,
                unit="minutes",
                score=9.6,
            )

        engine = get_engine()
        stmts: list[str] = []

        def _on_sql(_conn, _cursor, statement, _params, _ctx, _many):
            stmts.append(statement)

        event.listen(engine, "before_cursor_execute", _on_sql)
        try:
            summary = compute_dashboard_summary(db, tz_name="UTC", now=now)
        finally:
            event.remove(engine, "before_cursor_execute", _on_sql)

        assert len(stmts) <= 10, f"Expected O(1) <= 10 SQL queries, got {len(stmts)}"

        by_sk = {w.series_key: w for w in summary.active_works}
        assert isinstance(by_sk["anime:frieren"], ActiveWorkOut)
        assert by_sk["anime:frieren"].last_season == 2
        assert by_sk["anime:frieren"].next_episode == 2
        assert by_sk["anime:frieren"].last_amount == 24.0
        assert by_sk["anime:frieren"].last_unit == "minutes"

        assert by_sk["manga:yotsuba"].last_season is None
        assert by_sk["manga:yotsuba"].next_episode == 4
        assert by_sk["manga:yotsuba"].last_amount == 32.5
        assert by_sk["manga:yotsuba"].last_unit == "comic_pages"

        assert by_sk["vn:sg"].last_season is None
        assert by_sk["vn:sg"].next_episode is None
        assert by_sk["vn:sg"].last_amount == 8500.0
        assert by_sk["vn:sg"].last_unit == "characters"

        # Verify HTTP serialization exposes all prefill fields
        resp = insights_env.get("/api/dashboard/summary?tz=UTC")
        assert resp.status_code == 200
        http_works = {w["series_key"]: w for w in resp.json()["active_works"]}
        assert "anime:frieren" in http_works
        assert http_works["anime:frieren"]["last_season"] == 2
        assert http_works["anime:frieren"]["next_episode"] == 2
        assert http_works["anime:frieren"]["last_amount"] == 24.0
        assert http_works["anime:frieren"]["last_unit"] == "minutes"
    finally:
        db.close()


def test_consistency_tracks_daily_minutes_for_zero_score_speaking_and_study(insights_env):
    """Zero-score speaking/study logs populate avg_minutes and minutes pace without being erased as 0."""
    db = next(get_db())
    try:
        # Fixed Sunday 2026-06-14
        now = datetime(2026, 6, 14, 18, 0, tzinfo=timezone.utc)
        today = date(2026, 6, 14)

        # Log ONLY zero-score speaking & study sessions in the 28-day window:
        # - Every Sunday (4x): 60 min speaking (score=0) -> avg_minutes = 60.0
        # - Every Tuesday (4x): 20 min study (score=0) -> avg_minutes = 20.0
        # - Last 7d: Sun 60m + Tue 20m = 80m -> 7d avg = 80/7 = 11.4 min/day
        # - Last 30d: 4*60 + 4*20 = 320m -> 30d avg = 320/30 = 10.7 min/day
        for offset in range(28):
            d = today - timedelta(days=offset)
            wd = d.weekday()
            if wd == 6:  # Sun
                _insert_log(
                    db,
                    ts=datetime(d.year, d.month, d.day, 12, 0, tzinfo=timezone.utc),
                    title="iTalki Speaking",
                    content_type="study",
                    activity="speaking",
                    amount=60.0,
                    unit="minutes",
                    score=0.0,
                )
            elif wd == 1:  # Tue
                _insert_log(
                    db,
                    ts=datetime(d.year, d.month, d.day, 12, 0, tzinfo=timezone.utc),
                    title="Grammar Study",
                    content_type="study",
                    activity="study",
                    amount=20.0,
                    unit="minutes",
                    score=0.0,
                )

        summary = compute_dashboard_summary(db, tz_name="UTC", now=now)
        c = summary.consistency

        assert c.active_days_30d == 8
        assert c.active_days_7d == 2
        assert c.pace_7d_avg == 0.0
        assert c.pace_30d_avg == 0.0
        assert c.pace_delta_pct is None
        assert c.best_day is None

        # Minutes metrics stay honest and non-zero!
        assert c.pace_7d_minutes_avg == pytest.approx(round(80.0 / 7.0, 1))
        assert c.pace_30d_minutes_avg == pytest.approx(round(320.0 / 30.0, 1))
        assert c.pace_minutes_delta_pct is not None
        assert c.best_day_minutes == "Sun"
        assert c.slump_day_minutes is not None

        dow_map = {item.day: item for item in c.day_of_week}
        assert dow_map["Sun"].avg_points == 0.0
        assert dow_map["Sun"].avg_minutes == 60.0
        assert dow_map["Sun"].active_weeks == 4
        assert dow_map["Tue"].avg_minutes == 20.0
        assert dow_map["Tue"].active_weeks == 4
        assert dow_map["Mon"].avg_minutes == 0.0

        # HTTP endpoint serializes avg_minutes & minutes pace fields cleanly
        r = insights_env.get("/api/dashboard/summary?tz=UTC")
        assert r.status_code == 200
        http_c = r.json()["consistency"]
        assert "pace_7d_minutes_avg" in http_c
        assert "pace_30d_minutes_avg" in http_c
        assert "best_day_minutes" in http_c
        assert all("avg_minutes" in d for d in http_c["day_of_week"])
    finally:
        db.close()


def test_dashboard_html_drilldowns_goals_and_accessible_year_summary(insights_env, tmp_path):
    """Dashboard HTML exposes drill-down links, honest goals UI, touch bar, and accessible Year Progress table."""
    page = insights_env.get("/")
    assert page.status_code == 200
    html = page.text

    # Queue pulse cells are drill-down links & #cell-score is clarified as All-time score
    assert '<a class="ledger-cell priority" id="cell-pending" href="/queue"' in html
    assert '<a class="ledger-cell priority ready-cell" id="cell-ready" href="/queue"' in html
    assert '<a class="ledger-cell ledger-alltime" id="cell-score" href="/logs"' in html
    assert "All-time score" in html
    # Streamlined CTA hidden until work awaits
    assert '<div class="dash-cta" id="dash-cta" hidden>' in html

    # Goals validation, Use 30d avg, and toast
    assert '<form id="goals-form" novalidate>' in html
    assert 'id="btn-goals-use-30d"' in html
    assert "Use 30d avg" in html
    assert "window.showAppToast('Goals saved')" in html
    assert "validateGoalTimezone" in html

    # Touch-safe heatmap inline bar & Year Progress accessible monthly/YTD summary table
    assert 'id="heat-selected-bar"' in html
    assert '<details class="chart-data-summary" id="chart-accessible-summary">' in html
    assert 'id="chart-accessible-table"' in html
    assert "series-chip-ytd" in html
    assert "renderChartAccessibleSummary" in html
    # Stacked endpoint text boxes removed from canvas renderer
    assert "const ly = pad.t + 14 + idx * 17;" not in html

    # Fast active-works prefill fields passed to openQuickLog
    assert "w.last_season" in html
    assert "w.next_episode" in html
    assert "w.last_amount" in html
    assert "w.last_unit" in html

    # Points | Minutes toggle on Consistency chart
    assert 'id="consistency-metric-chips"' in html
    assert 'data-cmetric="points"' in html
    assert 'data-cmetric="minutes"' in html

    # /progress remains hidden from topbar; zero duplicated HTML escaper
    assert 'href="/progress"' not in html
    assert ".replace(/[&<>\"']/g" not in html

    # All Dashboard inline scripts pass node --check
    node_bin = _find_node()
    if node_bin:
        scripts = _extract_dashboard_inline_scripts(html)
        assert scripts
        for idx, body in enumerate(scripts):
            script_path = tmp_path / f"dashboard_script_{idx}.js"
            script_path.write_text(body, encoding="utf-8")
            chk = subprocess.run(
                [node_bin, "--check", str(script_path)],
                capture_output=True,
                text=True,
            )
            assert chk.returncode == 0, f"Dashboard script #{idx} syntax error: {chk.stderr}"


def test_dashboard_js_runtime_goals_validation_poll_guard_touch_heatmap_and_dow_toggle(
    insights_env, tmp_path
):
    """Node VM runtime tests for honest goals validation, 30s poll digest/focus guard, touch heatmap, drill-downs, and Points|Minutes toggle."""
    node_bin = _find_node()
    if not node_bin:
        pytest.skip("node binary not available")

    html = insights_env.get("/").text
    scripts = _extract_dashboard_inline_scripts(html)
    # Dashboard main script is the one defining parseGoalInputValue
    dash_script = next((s for s in scripts if "function parseGoalInputValue" in s), None)
    assert dash_script is not None, "Could not find Dashboard inline script"

    script_file = tmp_path / "dash_inline.js"
    script_file.write_text(dash_script, encoding="utf-8")

    harness = r"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const code = fs.readFileSync(process.argv[1], 'utf8');

function makeClassList(initial = []) {
  const set = new Set(initial);
  return {
    add(...cls) { cls.forEach(c => set.add(c)); },
    remove(...cls) { cls.forEach(c => set.delete(c)); },
    toggle(c, force) {
      if (force === undefined) {
        if (set.has(c)) { set.delete(c); return false; }
        set.add(c); return true;
      }
      if (force) set.add(c); else set.delete(c);
      return Boolean(force);
    },
    contains(c) { return set.has(c); },
    toArray() { return Array.from(set); },
  };
}

function makeEl(id, tag = 'div', extra = {}) {
  const listeners = {};
  const attrs = {};
  let _innerHTML = '';
  const el = {
    id,
    tagName: tag.toUpperCase(),
    value: '',
    textContent: '',
    hidden: false,
    disabled: false,
    open: true,
    isConnected: true,
    dataset: {},
    style: {
      setProperty(k, v) { this[k] = v; },
    },
    classList: makeClassList(),
    _children: [],
    _setHtmlCount: 0,
    get innerHTML() { return _innerHTML; },
    set innerHTML(v) { _innerHTML = String(v); this._setHtmlCount += 1; },
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    removeAttribute(k) { delete attrs[k]; },
    hasAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k); },
    addEventListener(type, fn) {
      if (!listeners[type]) listeners[type] = [];
      listeners[type].push(fn);
    },
    async dispatch(type, ev = {}) {
      const fns = listeners[type] || [];
      for (const fn of fns) {
        await fn(ev);
      }
    },
    focus() { el._focused = true; sandbox.document.activeElement = el; },
    contains(node) { return node === el || el._children.includes(node); },
    closest() { return null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    insertBefore(child) { el._children.push(child); return child; },
    appendChild(child) { el._children.push(child); return child; },
    getBoundingClientRect() { return { left: 0, top: 0, width: 600, height: 260 }; },
    getContext() {
      return {
        setTransform() {}, clearRect() {}, fillRect() {}, beginPath() {},
        moveTo() {}, lineTo() {}, stroke() {}, fillText() {}, arc() {},
        fill() {}, setLineDash() {}, measureText(t) { return { width: String(t).length * 6 }; },
      };
    },
    ...extra,
  };
  el.parentElement = { getBoundingClientRect: () => ({ left: 0, top: 0, width: 600, height: 260 }) };
  return el;
}

const byId = {};
function reg(id, tag = 'div', extra = {}) {
  const el = makeEl(id, tag, extra);
  byId[id] = el;
  return el;
}

// Register key Dashboard DOM elements
reg('s-pending');
reg('s-ready');
reg('s-score');
reg('cell-pending', 'a');
reg('cell-ready', 'a');
reg('cell-score', 'a');
reg('dash-cta', 'div', { hidden: true });
reg('dash-inbox-link', 'a');
reg('dash-cta-hint', 'span');
reg('stats-age', 'span');
reg('dash-tz-badge', 'span');
reg('dash-today-label', 'span');
reg('dash-rollups');
reg('dash-goals-bars');
reg('dash-consistency-section', 'section');
reg('dash-consistency-body');
reg('consistency-rate-pill', 'span');
reg('consistency-pace-pill', 'span');
reg('dash-mix-section', 'section');
reg('mix-bar-stack');
reg('mix-list');
reg('dash-active-works-section', 'section');
reg('active-works-list');
reg('active-works-sub', 'span');
reg('immersion-grid');
reg('immersion-sub', 'span');
reg('timeline-year-switcher');
reg('timeline-tz-hint', 'span');
reg('timeline-error', 'div', { hidden: true });
reg('home-insight-title', 'span');
reg('heat-year-sub', 'span');
reg('chart-year-sub', 'span');
reg('heat-metric-toggles');
reg('immersion-heat-fold', 'details', { open: true });
reg('immersion-heat');
reg('immersion-heat-tip');
reg('immersion-heat-empty');
reg('heat-selected-bar', 'div', { hidden: true });
reg('immersion-chart-fold', 'details', { open: true });
reg('chart-series-toggles');
reg('immersion-canvas', 'canvas');
reg('immersion-chart-tip');
reg('immersion-chart-empty');
reg('chart-accessible-table');
reg('btn-edit-goals', 'button');
reg('goals-modal', 'div', { hidden: true });
reg('goals-modal-close', 'button');
reg('goals-modal-cancel', 'button');
reg('goals-modal-save', 'button');
reg('btn-goals-use-30d', 'button');
reg('goals-modal-msg', 'span');
reg('goals-form', 'form');
reg('goal-daily-minutes', 'input');
reg('goal-daily-characters', 'input');
reg('goal-daily-score', 'input');
reg('goal-monthly-score', 'input');
reg('goal-monthly-minutes', 'input');
reg('goal-monthly-characters', 'input');
reg('goal-timezone', 'input');

// Mix mode chip buttons (so real bindGoalsAndMixUI listeners switch content_type <-> source)
const mixModeTypeBtn = makeEl('mix-mode-ct', 'button');
mixModeTypeBtn.dataset.mode = 'content_type';
const mixModeSourceBtn = makeEl('mix-mode-src', 'button');
mixModeSourceBtn.dataset.mode = 'source';

// Track dynamic buttons inside consistency-body & active-works-list
byId['dash-consistency-body'].querySelectorAll = (sel) => {
  if (sel === '#consistency-metric-chips .mix-chip') {
    return byId['dash-consistency-body']._metricBtns || [];
  }
  return [];
};
const origConsHtmlDesc = Object.getOwnPropertyDescriptor(byId['dash-consistency-body'], 'innerHTML');
Object.defineProperty(byId['dash-consistency-body'], 'innerHTML', {
  get() { return origConsHtmlDesc.get.call(this); },
  set(val) {
    origConsHtmlDesc.set.call(this, val);
    // Parse generated metric buttons so click tests work
    const btns = [];
    const re = /data-cmetric="(points|minutes)"\s+aria-pressed="(true|false)"/g;
    let m;
    while ((m = re.exec(val)) !== null) {
      const b = makeEl('cmetric-' + m[1], 'button');
      b.dataset.cmetric = m[1];
      b.setAttribute('aria-pressed', m[2]);
      btns.push(b);
    }
    this._metricBtns = btns;
  },
});

const origWorksHtmlDesc = Object.getOwnPropertyDescriptor(byId['active-works-list'], 'innerHTML');
Object.defineProperty(byId['active-works-list'], 'innerHTML', {
  get() { return origWorksHtmlDesc.get.call(this); },
  set(val) {
    origWorksHtmlDesc.set.call(this, val);
    const btns = [];
    const re = /data-work-idx="(\d+)"/g;
    let m;
    while ((m = re.exec(val)) !== null) {
      const b = makeEl('work-btn-' + m[1], 'button');
      b.dataset.workIdx = m[1];
      btns.push(b);
    }
    this._workBtns = btns;
  },
});
byId['active-works-list'].querySelectorAll = (sel) => {
  if (sel === '.active-work-log-btn') return byId['active-works-list']._workBtns || [];
  return [];
};

const origHeatHtmlDesc = Object.getOwnPropertyDescriptor(byId['immersion-heat'], 'innerHTML');
Object.defineProperty(byId['immersion-heat'], 'innerHTML', {
  get() { return origHeatHtmlDesc.get.call(this); },
  set(val) {
    origHeatHtmlDesc.set.call(this, val);
    const cells = [];
    const re = /data-date="(\d{4}-\d{2}-\d{2})"/g;
    let m;
    while ((m = re.exec(val)) !== null) {
      const c = makeEl('heat-cell-' + m[1], 'button');
      c.dataset.date = m[1];
      cells.push(c);
    }
    this._heatCells = cells;
    this._children = cells;
  },
});
byId['immersion-heat'].querySelectorAll = (sel) => {
  if (sel === '.heat-cell[data-date]') return byId['immersion-heat']._heatCells || [];
  return [];
};

let coarsePointer = false;
const fetchCalls = [];
const fetchHandlers = {};
const toasts = [];
const quickLogs = [];

const sandbox = {
  console,
  Math,
  Number,
  String,
  Boolean,
  Array,
  Object,
  Date,
  Map,
  Set,
  JSON,
  Intl,
  URLSearchParams,
  encodeURIComponent,
  parseInt,
  setInterval: () => 1,
  setTimeout: (fn) => { fn(); return 1; },
  HTMLElement: function HTMLElement() {},
  localStorage: {
    _store: {},
    getItem(k) { return Object.prototype.hasOwnProperty.call(this._store, k) ? this._store[k] : null; },
    setItem(k, v) { this._store[k] = String(v); },
  },
  location: { href: 'http://localhost/' },
  devicePixelRatio: 1,
  litEsc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  },
  showAppToast(msg, opts) { toasts.push({ msg, opts }); },
  openQuickLog(prefill) { quickLogs.push(prefill); },
  matchMedia(q) {
    return { matches: q.includes('pointer: coarse') ? coarsePointer : false };
  },
  addEventListener() {},
  fetch: async (url, opts) => {
    fetchCalls.push({ url, opts });
    if (fetchHandlers[url]) return fetchHandlers[url](opts);
    return { ok: false, status: 500, json: async () => ({}) };
  },
  document: {
    hidden: false,
    body: makeEl('body', 'body'),
    activeElement: null,
    getElementById(id) { return byId[id] || null; },
    querySelector() { return null; },
    querySelectorAll(sel) {
      if (sel === '#mix-mode-chips .mix-chip') return [mixModeTypeBtn, mixModeSourceBtn];
      return [];
    },
    createElement(tag) { return makeEl('dyn-' + Math.random(), tag); },
    addEventListener() {},
  },
};
sandbox.document.activeElement = sandbox.document.body;
sandbox.window = sandbox;

vm.runInNewContext(code, sandbox);

(async () => {
  // ── 1. parseGoalInputValue() honest validation ──
  byId['goal-daily-minutes'].value = '';
  let rBlank = sandbox.parseGoalInputValue('goal-daily-minutes');
  assert.strictEqual(rBlank.ok, true);
  assert.strictEqual(rBlank.value, null);

  byId['goal-daily-minutes'].value = '60';
  let rPos = sandbox.parseGoalInputValue('goal-daily-minutes');
  assert.strictEqual(rPos.ok, true);
  assert.strictEqual(rPos.value, 60);

  byId['goal-daily-minutes'].value = '0';
  let r0 = sandbox.parseGoalInputValue('goal-daily-minutes');
  assert.strictEqual(r0.ok, false, '0 must be rejected');

  byId['goal-daily-minutes'].value = '-15';
  let rNeg = sandbox.parseGoalInputValue('goal-daily-minutes');
  assert.strictEqual(rNeg.ok, false, 'negative value must be rejected');

  byId['goal-daily-minutes'].value = 'abc';
  let rStr = sandbox.parseGoalInputValue('goal-daily-minutes');
  assert.strictEqual(rStr.ok, false, 'non-numeric string must be rejected');

  // Timezone inline validation
  assert.strictEqual(sandbox.validateGoalTimezone('America/Los_Angeles').ok, true);
  assert.strictEqual(sandbox.validateGoalTimezone('UTC').ok, true);
  assert.strictEqual(sandbox.validateGoalTimezone('').ok, true);
  assert.strictEqual(sandbox.validateGoalTimezone('Mars/Phobos').ok, false);

  // Submitting invalid goal aborts fetch('/api/goals'), marks aria-invalid="true", preserves existing goals!
  fetchCalls.length = 0;
  byId['goals-modal'].hidden = false;
  byId['goal-daily-minutes'].value = '-5';
  byId['goal-daily-characters'].value = '10000';
  byId['goal-daily-score'].value = '';
  byId['goal-monthly-score'].value = '';
  byId['goal-monthly-minutes'].value = '';
  byId['goal-monthly-characters'].value = '';
  byId['goal-timezone'].value = 'UTC';
  await byId['goals-form'].dispatch('submit', { preventDefault() {} });
  assert.strictEqual(
    fetchCalls.filter(c => c.url === '/api/goals').length,
    0,
    'Invalid goal must abort PUT /api/goals instead of silently erasing goals'
  );
  assert.strictEqual(byId['goal-daily-minutes'].getAttribute('aria-invalid'), 'true');
  assert.strictEqual(byId['goals-modal-msg'].classList.contains('err'), true);
  assert.strictEqual(byId['goals-modal'].hidden, false);

  // Submitting invalid IANA timezone aborts save and flags aria-invalid="true"
  byId['goal-daily-minutes'].value = '60';
  byId['goal-timezone'].value = 'Invalid/Timezone_XYZ';
  await byId['goals-form'].dispatch('submit', { preventDefault() {} });
  assert.strictEqual(fetchCalls.filter(c => c.url === '/api/goals').length, 0);
  assert.strictEqual(byId['goal-timezone'].getAttribute('aria-invalid'), 'true');

  // "Use 30d avg" populates realistic positive daily & monthly targets from last_30d
  const sampleSummary = {
    timezone: 'UTC',
    today_date: '2026-06-14',
    today: { minutes: 45, characters: 6000, pages: 0, comic_pages: 0, score: 20, logs: 2 },
    last_7d: { minutes: 210, characters: 21000, pages: 0, comic_pages: 0, score: 120, logs: 7 },
    last_30d: { minutes: 1800, characters: 300000, pages: 0, comic_pages: 0, score: 900, logs: 30 },
    this_month: { minutes: 840, characters: 140000, pages: 0, comic_pages: 0, score: 420, logs: 14 },
    active_contest: {
      contest_id: 'c1', contest_name: 'June Round', start_date: '2026-06-01', end_date: '2026-06-30',
      days_elapsed: 14, days_total: 30, days_remaining: 16, ended: false,
      minutes: 840, characters: 0, pages: 0, comic_pages: 0, score: 420, logs: 14,
    },
    streaks: { current_days: 5, longest_days: 12, active_today: true, last_active_date: '2026-06-14' },
    goals: { targets: { timezone: 'UTC' }, today_progress: {}, month_progress: {} },
    mix: {
      '30d': {
        by_content_type: [{ key: 'anime', minutes: 1200, characters: 0, pages: 0, comic_pages: 0, score: 480, logs: 20, share_pct: 60 }],
        by_source: [{ key: 'plex', minutes: 1200, characters: 0, pages: 0, comic_pages: 0, score: 480, logs: 20, share_pct: 60 }],
        total_score: 800, total_logs: 30,
      },
    },
    active_works: [
      {
        display_title: 'Frieren', content_type: 'anime', series_key: 'anime:frieren',
        hours: 12.0, minutes: 720, characters: 0, pages: 0, comic_pages: 0, score: 288,
        logs: 30, recent_30d_logs: 5, last_logged_date: '2026-06-14',
        last_season: 2, next_episode: 5, last_amount: 24.0, last_unit: 'minutes',
      },
    ],
    consistency: {
      active_days_30d: 20, window_days: 30, active_rate_30d: 66.7, active_days_7d: 5,
      pace_7d_avg: 0.0, pace_30d_avg: 0.0, pace_delta_pct: null,
      pace_7d_minutes_avg: 45.0, pace_30d_minutes_avg: 30.0, pace_minutes_delta_pct: 50.0,
      day_of_week: [
        { day: 'Mon', avg_points: 0, avg_minutes: 30, active_weeks: 3, total_weeks: 4 },
        { day: 'Tue', avg_points: 0, avg_minutes: 20, active_weeks: 2, total_weeks: 4 },
        { day: 'Wed', avg_points: 0, avg_minutes: 10, active_weeks: 1, total_weeks: 4 },
        { day: 'Thu', avg_points: 0, avg_minutes: 25, active_weeks: 2, total_weeks: 4 },
        { day: 'Fri', avg_points: 0, avg_minutes: 30, active_weeks: 3, total_weeks: 4 },
        { day: 'Sat', avg_points: 0, avg_minutes: 45, active_weeks: 4, total_weeks: 4 },
        { day: 'Sun', avg_points: 0, avg_minutes: 60, active_weeks: 4, total_weeks: 4 },
      ],
      best_day: null, slump_day: null,
      best_day_minutes: 'Sun', slump_day_minutes: 'Wed',
      recovery_note: 'Logged today · active 20 of the last 30 days (67%).',
    },
  };
  let summaryPayload = sampleSummary;
  fetchHandlers['/api/dashboard/summary'] = async () => ({
    ok: true, status: 200, json: async () => summaryPayload,
  });
  let timelinePayload = {
    year: 2026, timezone: 'UTC', available_years: [2026],
    days: [
      { date: '2026-06-13', hours: 1.5, characters: 4000, pages: 10, comic_pages: 0, score: 35, logs: 2 },
      { date: '2026-06-14', hours: 0.75, characters: 6000, pages: 0, comic_pages: 0, score: 20, logs: 2 },
    ],
    totals: { hours: 2.25, characters: 10000, pages: 10, comic_pages: 0, score: 55 },
  };
  fetchHandlers['/api/metrics/timeline'] = async () => ({
    ok: true, status: 200, json: async () => timelinePayload,
  });
  fetchHandlers['/api/metrics/timeline?year=2026'] = fetchHandlers['/api/metrics/timeline'];
  fetchHandlers['/api/goals'] = async (opts) => ({
    ok: true, status: 200, json: async () => JSON.parse(opts.body),
  });

  // Close modal so initial refresh renders cleanly
  byId['goals-modal'].hidden = true;
  await sandbox.refreshDashboardSummary({ forceRender: true });

  // Verify Use 30d avg populates positive daily/monthly targets
  byId['goals-modal'].hidden = false;
  assert.strictEqual(sandbox.apply30dAvgGoals(), true);
  assert.strictEqual(byId['goal-daily-minutes'].value, '60');
  assert.strictEqual(byId['goal-monthly-minutes'].value, '1800');
  assert.strictEqual(byId['goal-daily-characters'].value, '10000');
  assert.strictEqual(byId['goal-daily-score'].value, '30');

  // Valid save succeeds, closes modal, and calls window.showAppToast('Goals saved')
  byId['goal-timezone'].value = 'UTC';
  toasts.length = 0;
  await byId['goals-form'].dispatch('submit', { preventDefault() {} });
  assert.strictEqual(byId['goals-modal'].hidden, true);
  assert.ok(toasts.some(t => t.msg === 'Goals saved'), 'Expected Goals saved toast');

  // ── 2. Drill-down links & Active Works fast prefill ──
  assert.ok(byId['dash-rollups'].innerHTML.includes('/logs?date_from=2026-06-08&date_to=2026-06-14'), 'Missing 7d drill-down');
  assert.ok(byId['dash-rollups'].innerHTML.includes('/logs?date_from=2026-05-16&date_to=2026-06-14'), 'Missing 30d drill-down');
  assert.ok(byId['dash-rollups'].innerHTML.includes('/logs?date_from=2026-06-01&date_to=2026-06-30'), 'Missing contest logs drill-down');
  assert.ok(byId['dash-rollups'].innerHTML.includes('href="/race"'), 'Missing /race CTA');

  // Mix links by content_type and by source (via real mix-mode chip click listener)
  assert.ok(byId['mix-list'].innerHTML.includes('/logs?content_type=anime&amp;date_from=2026-05-16&amp;date_to=2026-06-14'));
  await mixModeSourceBtn.dispatch('click', {});
  assert.ok(byId['mix-list'].innerHTML.includes('/logs?source=plex&amp;date_from=2026-05-16&amp;date_to=2026-06-14'));
  assert.strictEqual(mixModeSourceBtn.getAttribute('aria-pressed'), 'true');
  assert.strictEqual(mixModeTypeBtn.getAttribute('aria-pressed'), 'false');

  // Active Works + Log button passes last_season, next_episode, last_amount, last_unit
  quickLogs.length = 0;
  assert.strictEqual(byId['active-works-list']._workBtns.length, 1);
  await byId['active-works-list']._workBtns[0].dispatch('click', { preventDefault() {}, stopPropagation() {} });
  assert.strictEqual(quickLogs.length, 1);
  assert.strictEqual(quickLogs[0].season_number, 2);
  assert.strictEqual(quickLogs[0].episode_number, 5);
  assert.strictEqual(quickLogs[0].amount, 24.0);
  assert.strictEqual(quickLogs[0].unit, 'minutes');

  // All-time immersion cards are clickable links
  sandbox.renderImmersion({
    total_hours: 10, total_logs: 15,
    by_activity: { listening: { minutes: 600 }, reading: { characters: 10000, pages: 20 }, speaking: { minutes: 60 } },
    by_unit: { minutes: 660, characters: 10000, pages: 20, comic_pages: 40 },
  });
  assert.ok(byId['immersion-grid'].innerHTML.includes('href="/logs?activity=listening"'));
  assert.ok(byId['immersion-grid'].innerHTML.includes('href="/logs?content_type=manga"'));
  assert.ok(byId['immersion-grid'].innerHTML.includes('href="/logs?activity=speaking"'));

  // ── 3. Points | Minutes Day-of-Week toggle (auto-defaults to Minutes when points == 0 & minutes > 0) ──
  assert.strictEqual(sandbox.resolveConsistencyMetric(sampleSummary.consistency), 'minutes');
  let btns = byId['dash-consistency-body']._metricBtns;
  assert.strictEqual(btns.length, 2);
  assert.strictEqual(btns.find(b => b.dataset.cmetric === 'minutes').getAttribute('aria-pressed'), 'true');
  assert.strictEqual(btns.find(b => b.dataset.cmetric === 'points').getAttribute('aria-pressed'), 'false');
  assert.ok(byId['dash-consistency-body'].innerHTML.includes('min/day avg'));
  assert.ok(byId['dash-consistency-body'].innerHTML.includes('Best: Sun'));

  // Click Points toggle -> switches aria-pressed & renders pts/day
  await btns.find(b => b.dataset.cmetric === 'points').dispatch('click', {});
  btns = byId['dash-consistency-body']._metricBtns;
  assert.strictEqual(btns.find(b => b.dataset.cmetric === 'points').getAttribute('aria-pressed'), 'true');
  assert.strictEqual(btns.find(b => b.dataset.cmetric === 'minutes').getAttribute('aria-pressed'), 'false');
  assert.ok(byId['dash-consistency-body'].innerHTML.includes('pts/day avg'));

  // ── 4. 30s poll JSON-digest comparison & focus/modal/tooltip defer guard ──
  const rollupsCountBefore = byId['dash-rollups']._setHtmlCount;
  const sameRes = await sandbox.refreshDashboardSummary({ background: true });
  assert.strictEqual(sameRes, false, 'Identical digest must skip DOM rebuild');
  assert.strictEqual(byId['dash-rollups']._setHtmlCount, rollupsCountBefore);

  // Changed payload while goals-modal is open -> deferred without rebuilding DOM
  summaryPayload = JSON.parse(JSON.stringify(sampleSummary));
  summaryPayload.today.score = 99;
  byId['goals-modal'].hidden = false;
  const defModalRes = await sandbox.refreshDashboardSummary({ background: true });
  assert.strictEqual(defModalRes, 'deferred', 'Open goals-modal must defer background rebuild');
  assert.strictEqual(byId['dash-rollups']._setHtmlCount, rollupsCountBefore);

  // Closing modal flushes deferred update!
  byId['goals-modal'].hidden = true;
  sandbox.flushDeferredDashboardUpdates();
  assert.strictEqual(byId['dash-rollups']._setHtmlCount, rollupsCountBefore + 1);

  // Open Year Progress fold and load visuals -> digest skip & accessible table populated
  byId['immersion-chart-fold'].open = true;
  await sandbox.refreshImmersionVisuals(true, { forceRender: true });
  assert.ok(byId['chart-accessible-table'].innerHTML.includes('Jun 2026'));
  assert.ok(byId['chart-accessible-table'].innerHTML.includes('YTD Total'));
  const heatCountBefore = byId['immersion-heat']._setHtmlCount;
  const sameVis = await sandbox.refreshImmersionVisuals(true, { background: true });
  assert.strictEqual(sameVis, false, 'Identical timeline digest must skip heatmap rebuild');
  assert.strictEqual(byId['immersion-heat']._setHtmlCount, heatCountBefore);

  // Open tooltip defers background rebuild even without keyboard focus
  byId['immersion-heat-tip'].style.display = 'block';
  assert.strictEqual(sandbox.isDashboardDomRebuildDeferred('visuals'), true);
  byId['immersion-heat-tip'].style.display = 'none';

  // Focus inside #immersion-heat defers background timeline rebuild
  const cell14 = byId['immersion-heat']._heatCells.find(c => c.dataset.date === '2026-06-14');
  assert.ok(cell14, 'Expected 2026-06-14 heat cell');
  sandbox.document.activeElement = cell14;
  timelinePayload = JSON.parse(JSON.stringify(timelinePayload));
  timelinePayload.days[1].score = 44;
  const defHeatRes = await sandbox.refreshImmersionVisuals(true, { background: true });
  assert.strictEqual(defHeatRes, 'deferred', 'Active focus in heatmap must defer background rebuild');
  assert.strictEqual(byId['immersion-heat']._setHtmlCount, heatCountBefore);

  // Blur out & flush applies the deferred timeline update
  sandbox.document.activeElement = sandbox.document.body;
  sandbox.flushDeferredDashboardUpdates();
  assert.strictEqual(byId['immersion-heat']._setHtmlCount, heatCountBefore + 1);

  // ── 5. Touch-safe heatmap interaction on coarse pointer ──
  coarsePointer = true;
  sandbox.location.href = 'http://localhost/';
  const tapCell = byId['immersion-heat']._heatCells.find(c => c.dataset.date === '2026-06-14');
  await tapCell.dispatch('pointerdown', { pointerType: 'touch' });
  await tapCell.dispatch('click', { detail: 1 });
  assert.strictEqual(sandbox.location.href, 'http://localhost/', 'First tap on coarse pointer must NOT navigate away');
  assert.strictEqual(byId['heat-selected-bar'].hidden, false);
  assert.ok(byId['heat-selected-bar'].innerHTML.includes('2026-06-14'));
  assert.ok(byId['heat-selected-bar'].innerHTML.includes('45 min'));
  assert.ok(byId['heat-selected-bar'].innerHTML.includes('/logs?date=2026-06-14'));

  // Second tap on same cell navigates!
  await tapCell.dispatch('click', { detail: 1 });
  assert.strictEqual(sandbox.location.href, '/logs?date=2026-06-14');

  // Desktop click navigates immediately
  coarsePointer = false;
  sandbox.location.href = 'http://localhost/';
  const cell13 = byId['immersion-heat']._heatCells.find(c => c.dataset.date === '2026-06-13');
  await cell13.dispatch('pointerdown', { pointerType: 'mouse' });
  await cell13.dispatch('click', { detail: 1 });
  assert.strictEqual(sandbox.location.href, '/logs?date=2026-06-13');

  // Canvas click navigates to clicked date
  sandbox.location.href = 'http://localhost/';
  await byId['immersion-canvas'].dispatch('click', { clientX: 550, clientY: 120 });
  assert.ok(sandbox.location.href.startsWith('/logs?date=2026-'), 'Canvas click must drill down to date logs');

  console.log('ALL_OK');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
    res = subprocess.run(
        [node_bin, "-e", harness, str(script_file)],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Dashboard JS VM tests failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "ALL_OK" in res.stdout


def test_active_works_season_boundary_rollover_and_o1_queries(insights_env):
    """Active Works rolls over S01E12 -> S02E01 using season_totals (metadata & franchise) in O(1) SQL."""
    import json

    db = next(get_db())
    try:
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

        # 1. Anime at exact season boundary (S01E12 of 12) via MediaMetadata raw_json.season_totals
        db.add(
            CatalogItem(
                series_key="anime:bocchi",
                display_title="ぼっち・ざ・ろっく！",
                content_type="anime",
                default_unit="minutes",
                progress_status="active",
            )
        )
        db.add(
            MediaMetadata(
                series_key="anime:bocchi",
                content_type="anime",
                title="ぼっち・ざ・ろっく！",
                source="manual",
                raw_json=json.dumps({"season_totals": {"1": 12, "2": 12}, "seasons_locked": True}),
            )
        )
        _insert_log(
            db,
            ts=now - timedelta(hours=1),
            title="Bocchi",
            content_type="anime",
            series_key="anime:bocchi",
            season=1,
            episode=12,
            amount=24.0,
            unit="minutes",
            score=9.6,
        )

        # 2. Anime mid-season (S01E11 of 12) -> must NOT roll over prematurely (stays S01E12)
        db.add(
            MediaMetadata(
                series_key="anime:mid-show",
                content_type="anime",
                title="Mid Show",
                source="manual",
                raw_json=json.dumps({"season_totals": {"1": 12}, "seasons_locked": True}),
            )
        )
        _insert_log(
            db,
            ts=now - timedelta(hours=2),
            title="Mid Show",
            content_type="anime",
            series_key="anime:mid-show",
            season=1,
            episode=11,
            amount=24.0,
            unit="minutes",
            score=9.6,
        )

        # 3. Known franchise (KonoSuba S1=10) with no MediaMetadata row -> S01E10 rolls over to S02E01
        _insert_log(
            db,
            ts=now - timedelta(hours=3),
            title="この素晴らしい世界に祝福を",
            content_type="anime",
            series_key="anime:konosuba",
            season=1,
            episode=10,
            amount=24.0,
            unit="minutes",
            score=9.6,
        )

        # 4. Manga volume (no season rollover even if metadata exists)
        db.add(
            MediaMetadata(
                series_key="manga:yotsuba",
                content_type="manga",
                title="よつばと！",
                source="manual",
                raw_json=json.dumps({"season_totals": {"1": 12}}),
            )
        )
        _insert_log(
            db,
            ts=now - timedelta(hours=4),
            title="Yotsuba",
            content_type="manga",
            series_key="manga:yotsuba",
            season=None,
            episode=12,
            amount=40.0,
            unit="comic_pages",
            score=8.0,
            activity="reading",
        )

        # 5. Add 12 extra episodic works with MediaMetadata rows to verify O(1) batched query budget
        for i in range(12):
            sk = f"anime:batch-show-{i}"
            db.add(
                MediaMetadata(
                    series_key=sk,
                    content_type="anime",
                    title=f"Batch Show {i}",
                    source="manual",
                    raw_json=json.dumps({"season_totals": {"1": 12}}),
                )
            )
            _insert_log(
                db,
                ts=now - timedelta(days=2) + timedelta(minutes=i),
                title=f"Batch Show {i}",
                content_type="anime",
                series_key=sk,
                season=1,
                episode=12,
                amount=24.0,
                unit="minutes",
                score=9.6,
            )
        db.commit()

        engine = get_engine()
        stmts: list[str] = []

        def _on_sql(_conn, _cursor, statement, _params, _ctx, _many):
            stmts.append(statement)

        event.listen(engine, "before_cursor_execute", _on_sql)
        try:
            summary = compute_dashboard_summary(db, tz_name="UTC", now=now)
        finally:
            event.remove(engine, "before_cursor_execute", _on_sql)

        assert len(stmts) <= 10, f"Expected O(1) <= 10 SQL queries, got {len(stmts)}:\n" + "\n".join(stmts)

        by_sk = {w.series_key: w for w in summary.active_works}
        assert by_sk["anime:bocchi"].last_season == 2
        assert by_sk["anime:bocchi"].next_episode == 1

        assert by_sk["anime:mid-show"].last_season == 1
        assert by_sk["anime:mid-show"].next_episode == 12

        assert by_sk["anime:konosuba"].last_season == 2
        assert by_sk["anime:konosuba"].next_episode == 1

        assert by_sk["manga:yotsuba"].last_season is None
        assert by_sk["manga:yotsuba"].next_episode == 13

        # HTTP endpoint matches compute_dashboard_summary
        resp = insights_env.get("/api/dashboard/summary?tz=UTC")
        assert resp.status_code == 200
        http_by_sk = {w["series_key"]: w for w in resp.json()["active_works"]}
        assert http_by_sk["anime:bocchi"]["last_season"] == 2
        assert http_by_sk["anime:bocchi"]["next_episode"] == 1
        assert http_by_sk["anime:konosuba"]["last_season"] == 2
        assert http_by_sk["anime:konosuba"]["next_episode"] == 1
    finally:
        db.close()


def test_dashboard_summary_initial_failure_clears_all_loading_and_recovers_on_retry(
    insights_env, tmp_path
):
    """Initial /api/dashboard/summary failure clears 'loading…' across all summary panels and Retry recovers all of them."""
    node_bin = _find_node()
    if not node_bin:
        pytest.skip("node binary not available")

    html = insights_env.get("/").text
    scripts = _extract_dashboard_inline_scripts(html)
    dash_script = next((s for s in scripts if "async function refreshDashboardSummary" in s), None)
    assert dash_script is not None

    script_file = tmp_path / "dash_summary_retry.js"
    script_file.write_text(dash_script, encoding="utf-8")

    harness = r"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const code = fs.readFileSync(process.argv[1], 'utf8');

function makeEl(id, tag = 'div') {
  const listeners = {};
  const attrs = {};
  let _innerHTML = '';
  return {
    id,
    tagName: tag.toUpperCase(),
    value: '',
    textContent: '',
    hidden: false,
    disabled: false,
    dataset: {},
    style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    get innerHTML() { return _innerHTML; },
    set innerHTML(v) { _innerHTML = String(v); },
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    removeAttribute(k) { delete attrs[k]; },
    addEventListener(type, fn) {
      if (!listeners[type]) listeners[type] = [];
      listeners[type].push(fn);
    },
    async dispatch(type, ev = {}) {
      for (const fn of (listeners[type] || []).slice()) await fn(ev);
    },
    contains() { return false; },
    querySelectorAll() { return []; },
  };
}

const byId = {};
function reg(id, tag = 'div', initialHtml = '') {
  const el = makeEl(id, tag);
  el.innerHTML = initialHtml;
  byId[id] = el;
  return el;
}

reg('dash-rollups', 'div', '<div class="rollup-card"><div class="rk">Today</div><div class="rv">—</div><div class="rs">loading…</div></div>');
reg('dash-goals-bars', 'div', '<div class="dash-empty-note">Loading goals…</div>');
reg('dash-consistency-body', 'div', '<div class="dash-empty-note">Loading consistency insights…</div>');
reg('consistency-rate-pill', 'span');
reg('consistency-pace-pill', 'span');
reg('dash-tz-badge', 'span');
reg('dash-today-label', 'span');
reg('mix-bar-stack', 'div', '<span class="old"></span>');
reg('mix-list', 'div', '<div class="dash-empty-note">Loading immersion mix…</div>');
reg('active-works-list', 'div', '<div class="dash-empty-note">Loading active works…</div>');
reg('active-works-sub', 'span');

// Wire dynamic #btn-summary-retry and .active-work-log-btn inside innerHTML setters
const origConsDesc = Object.getOwnPropertyDescriptor(byId['dash-consistency-body'], 'innerHTML');
Object.defineProperty(byId['dash-consistency-body'], 'innerHTML', {
  get() { return origConsDesc.get.call(this); },
  set(v) {
    origConsDesc.set.call(this, v);
    if (String(v).includes('id="btn-summary-retry"')) {
      byId['btn-summary-retry'] = makeEl('btn-summary-retry', 'button');
    } else {
      delete byId['btn-summary-retry'];
    }
  },
});

const origWorksDesc = Object.getOwnPropertyDescriptor(byId['active-works-list'], 'innerHTML');
Object.defineProperty(byId['active-works-list'], 'innerHTML', {
  get() { return origWorksDesc.get.call(this); },
  set(v) {
    origWorksDesc.set.call(this, v);
    const btns = [];
    const re = /data-work-idx="(\d+)"/g;
    let m;
    while ((m = re.exec(String(v))) !== null) {
      const b = makeEl('aw-' + m[1], 'button');
      b.dataset.workIdx = m[1];
      btns.push(b);
    }
    this._btns = btns;
  },
});
byId['active-works-list'].querySelectorAll = (sel) => (sel === '.active-work-log-btn' ? (byId['active-works-list']._btns || []) : []);

let shouldFail = true;
const quickLogs = [];
const goodSummary = {
  timezone: 'UTC',
  today_date: '2026-06-14',
  today: { minutes: 24, characters: 0, pages: 0, comic_pages: 0, score: 9.6, logs: 1 },
  last_7d: { minutes: 120, characters: 0, pages: 0, comic_pages: 0, score: 48, logs: 5 },
  last_30d: { minutes: 480, characters: 0, pages: 0, comic_pages: 0, score: 192, logs: 20 },
  this_month: { minutes: 240, characters: 0, pages: 0, comic_pages: 0, score: 96, logs: 10 },
  active_contest: null,
  streaks: { current_days: 3, longest_days: 7, active_today: true, last_active_date: '2026-06-14' },
  goals: { targets: { timezone: 'UTC' }, today_progress: {}, month_progress: {} },
  mix: {
    '30d': {
      by_content_type: [{ key: 'anime', minutes: 480, characters: 0, pages: 0, comic_pages: 0, score: 192, logs: 20, share_pct: 100 }],
      by_source: [{ key: 'manual', minutes: 480, characters: 0, pages: 0, comic_pages: 0, score: 192, logs: 20, share_pct: 100 }],
      total_score: 192, total_logs: 20,
    },
  },
  active_works: [
    {
      display_title: 'Bocchi', content_type: 'anime', series_key: 'anime:bocchi',
      hours: 4.8, minutes: 288, characters: 0, pages: 0, comic_pages: 0, score: 115.2,
      logs: 12, recent_30d_logs: 12, last_logged_date: '2026-06-14',
      last_season: 2, next_episode: 1, last_amount: 24, last_unit: 'minutes',
    },
  ],
  consistency: {
    active_days_30d: 15, window_days: 30, active_rate_30d: 50, active_days_7d: 4,
    pace_7d_avg: 6.9, pace_30d_avg: 6.4, pace_delta_pct: 7.8,
    pace_7d_minutes_avg: 17.1, pace_30d_minutes_avg: 16, pace_minutes_delta_pct: 6.9,
    day_of_week: [
      { day: 'Mon', avg_points: 6, avg_minutes: 15, active_weeks: 3, total_weeks: 4 },
      { day: 'Sun', avg_points: 9.6, avg_minutes: 24, active_weeks: 4, total_weeks: 4 },
    ],
    best_day: 'Sun', slump_day: 'Mon', best_day_minutes: 'Sun', slump_day_minutes: 'Mon',
    recovery_note: 'Logged today.',
  },
};

const sandbox = {
  console, Math, Number, String, Boolean, Array, Object, Date, Map, Set, JSON, Intl,
  URLSearchParams, encodeURIComponent, parseInt,
  setInterval: () => 1,
  setTimeout: (fn) => { fn(); return 1; },
  HTMLElement: function HTMLElement() {},
  localStorage: { getItem() { return null; }, setItem() {} },
  location: { href: 'http://localhost/' },
  litEsc: (s) => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])),
  openQuickLog: (prefill) => quickLogs.push(prefill),
  addEventListener() {},
  fetch: async (url) => {
    if (url === '/api/dashboard/summary') {
      if (shouldFail) return { ok: false, status: 503, json: async () => ({}) };
      return { ok: true, status: 200, json: async () => goodSummary };
    }
    return { ok: false, status: 500, json: async () => ({}) };
  },
  document: {
    hidden: false,
    body: makeEl('body', 'body'),
    activeElement: null,
    getElementById(id) { return byId[id] || null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    addEventListener() {},
  },
};
sandbox.document.activeElement = sandbox.document.body;
sandbox.window = sandbox;

vm.runInNewContext(code, sandbox);

(async () => {
  // Initial failure clears "loading…" across ALL 5 summary panels
  const ok1 = await sandbox.refreshDashboardSummary();
  assert.strictEqual(ok1, false);
  for (const id of ['dash-rollups', 'dash-goals-bars', 'dash-consistency-body', 'mix-list', 'active-works-list']) {
    assert.ok(!/loading/i.test(byId[id].innerHTML), `${id} remained stuck on loading: ${byId[id].innerHTML}`);
  }
  assert.ok(byId['dash-rollups'].innerHTML.includes('unavailable'));
  assert.ok(byId['dash-goals-bars'].innerHTML.includes('unavailable'));
  assert.ok(byId['dash-consistency-body'].innerHTML.includes('id="summary-error"'));
  assert.ok(byId['dash-consistency-body'].innerHTML.includes('role="alert"'));
  assert.strictEqual(byId['mix-bar-stack'].innerHTML, '');
  assert.ok(byId['mix-list'].innerHTML.includes('unavailable'));
  assert.ok(byId['active-works-list'].innerHTML.includes('unavailable'));
  assert.ok(byId['btn-summary-retry'], 'Expected #btn-summary-retry button');

  // Retry succeeds -> ALL 5 panels recover cleanly
  shouldFail = false;
  await byId['btn-summary-retry'].dispatch('click', {});
  await new Promise(r => setImmediate(r));
  assert.ok(byId['dash-rollups'].innerHTML.includes('9.6 pts'));
  assert.ok(byId['dash-goals-bars'].innerHTML.includes('No daily or monthly goals'));
  assert.ok(!byId['dash-consistency-body'].innerHTML.includes('summary-error'));
  assert.ok(byId['dash-consistency-body'].innerHTML.includes('15/30d'));
  assert.ok(byId['mix-list'].innerHTML.includes('anime'));
  assert.ok(byId['active-works-list'].innerHTML.includes('Bocchi'));

  // Clicking + Log passes rolled-over S02E01 + auto_next: true
  await byId['active-works-list']._btns[0].dispatch('click', { preventDefault() {}, stopPropagation() {} });
  assert.strictEqual(quickLogs.length, 1);
  assert.strictEqual(quickLogs[0].season_number, 2);
  assert.strictEqual(quickLogs[0].episode_number, 1);
  assert.strictEqual(quickLogs[0].auto_next, true);

  // Later background failure preserves already-loaded panels
  shouldFail = true;
  await sandbox.refreshDashboardSummary({ background: true });
  assert.ok(byId['dash-rollups'].innerHTML.includes('9.6 pts'));
  assert.ok(byId['mix-list'].innerHTML.includes('anime'));
  assert.ok(byId['active-works-list'].innerHTML.includes('Bocchi'));

  console.log('RETRY_OK');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
    res = subprocess.run(
        [node_bin, "-e", harness, str(script_file)],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Summary retry VM test failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "RETRY_OK" in res.stdout


def test_metrics_includes_tadoku_failed_and_dashboard_cta_nav_badge_css(insights_env):
    """GET /api/metrics exposes tadoku_failed; nav badge, Dashboard CTA, and error/banner CSS reflect it."""
    db = next(get_db())
    try:
        _insert_log(
            db,
            ts=datetime(2026, 6, 14, 10, 0, tzinfo=timezone.utc),
            title="Failed Tadoku Ep",
            content_type="anime",
            amount=24.0,
            unit="minutes",
            score=9.6,
            tadoku_status="failed",
        )
    finally:
        db.close()

    r = insights_env.get("/api/metrics")
    assert r.status_code == 200
    body = r.json()
    assert body["tadoku_pending"] == 0
    assert body["tadoku_ready"] == 0
    assert body["tadoku_failed"] == 1

    html = insights_env.get("/").text
    assert "m && m.tadoku_failed" in html
    assert "m.tadoku_failed ?? 0" in html
    assert ".dash-error-banner" in html
    assert ".immersion-grid .dash-error-banner" in html
    assert ".ops-health-banner button" in html
    assert "Retry ${failedN} failed Tadoku submission" in html


