"""Tests for /logs UTC timestamp fix, pagination (>500), filters, export, bulk actions, and duplicate merge."""

from __future__ import annotations

import csv
import io
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.logs_export import router as logs_export_router
from app.api.routes import router as core_router
from app.db.models import LogEntry
from app.db.session import get_engine, init_db, reset_engine
from app.sheets.state import clear_sheets_dirty, is_sheets_dirty
from app.web.logs_ui import LOGS_JS, logs_page


@pytest.fixture()
def logs_client(tmp_path, monkeypatch):
    """Isolated TestClient with logs_export_router mounted BEFORE core_router under /api."""
    db_path = tmp_path / "logs_mgmt.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("WEBHOOK_SECRET", "")
    monkeypatch.setenv("IMMERSION_TADOKU_DRY_RUN", "1")

    from app.core.config import reload_settings
    from tests.conftest import _isolate_runtime_settings

    settings = reload_settings()
    _isolate_runtime_settings(settings)
    reset_engine()
    init_db()

    test_app = FastAPI()
    # Static /logs/export and /logs/duplicates must precede /logs/{log_id}
    test_app.include_router(logs_export_router, prefix="/api")
    test_app.include_router(core_router, prefix="/api")

    @test_app.get("/logs", response_class=HTMLResponse)
    def _logs_ui():
        return logs_page()

    with TestClient(test_app) as c:
        yield c

    reset_engine()


def _seed_log(
    db: Session,
    *,
    title: str,
    timestamp: datetime,
    content_type: str = "anime",
    source: str = "manual",
    amount: float = 24.0,
    unit: str = "minutes",
    activity: str = "listening",
    language: str = "ja",
    series_key: str | None = None,
    season: int | None = None,
    episode: int | None = None,
    tadoku_status: str = "pending",
    tadoku_mode: str = "pending",
    tadoku_remote_id: str | None = None,
    notes: str | None = None,
    tags: str | None = None,
    source_ref: str | None = None,
) -> LogEntry:
    row = LogEntry(
        timestamp=timestamp,
        content_type=content_type,
        title=title,
        series_key=series_key,
        season=season,
        episode=episode,
        source=source,
        source_ref=source_ref,
        amount=amount,
        unit=unit,
        language=language,
        activity=activity,
        tadoku_mode=tadoku_mode,
        tadoku_status=tadoku_status,
        tadoku_score_estimate=round(amount * 0.4, 2) if unit == "minutes" else amount,
        tadoku_remote_id=tadoku_remote_id,
        notes=notes,
        tags=tags,
    )
    db.add(row)
    db.flush()
    return row


def test_js_utc_timestamp_roundtrip_non_utc_timezones():
    """UTC ISO <-> local datetime-local helpers preserve exact instant in non-UTC timezones."""
    start = LOGS_JS.index("function pad2(n){")
    end = LOGS_JS.index("function statusBadge(st){", start)
    helpers_js = LOGS_JS[start:end]

    script = (
        helpers_js
        + r"""
const assert = require('node:assert/strict');
const tz = process.env.TZ;

// Naive SQLite UTC string (no Z) -> treated as UTC
const naiveUtc = '2026-12-15T05:30:45';
const localVal = utcIsoToLocalInput(naiveUtc);
if (tz === 'America/Los_Angeles') {
  assert.equal(localVal, '2026-12-14T21:30:45');
  assert.equal(fmtWhen(naiveUtc), '2026-12-14 21:30:45');
  // Editing timestamp to 22:15:30 PST -> 2026-12-15T06:15:30.000Z
  assert.equal(localInputToUtcIso('2026-12-14T22:15:30'), '2026-12-15T06:15:30.000Z');
  // Browser stripping :00 seconds must resolve to the same UTC instant
  assert.equal(
    localInputToUtcIso('2026-12-14T21:30'),
    localInputToUtcIso('2026-12-14T21:30:00')
  );
} else if (tz === 'Asia/Tokyo') {
  assert.equal(localVal, '2026-12-15T14:30:45');
  assert.equal(fmtWhen(naiveUtc), '2026-12-15 14:30:45');
}

// Round-trip back to explicit UTC ISO matches exact second
assert.equal(localInputToUtcIso(localVal), '2026-12-15T05:30:45.000Z');

// Explicit Z and space-separated SQLite format also work
assert.equal(localInputToUtcIso(utcIsoToLocalInput('2026-12-15 05:30:45')), '2026-12-15T05:30:45.000Z');
assert.equal(localInputToUtcIso(utcIsoToLocalInput('2026-12-15T05:30:45Z')), '2026-12-15T05:30:45.000Z');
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


def test_patch_without_timestamp_preserves_exact_utc_second(logs_client):
    """Editing non-timestamp fields keeps the exact stored UTC timestamp; explicit UTC edit updates it."""
    r = logs_client.post(
        "/api/logs",
        json={
            "content_type": "anime",
            "title": "Frieren",
            "amount": 24,
            "timestamp": "2026-12-15T05:30:45Z",
        },
    )
    assert r.status_code == 201
    log_id = r.json()["id"]

    # Edit title/notes without timestamp -> timestamp unchanged to the second
    up = logs_client.patch(
        f"/api/logs/{log_id}",
        json={"title": "Sousou no Frieren", "notes": "ep 1"},
    )
    assert up.status_code == 200
    assert up.json()["timestamp"].startswith("2026-12-15T05:30:45")

    # Edit with explicit UTC ISO (from localInputToUtcIso)
    up2 = logs_client.patch(
        f"/api/logs/{log_id}",
        json={"timestamp": "2026-12-15T06:15:30.000Z"},
    )
    assert up2.status_code == 200
    assert up2.json()["timestamp"].startswith("2026-12-15T06:15:30")


def test_list_logs_pagination_past_500_and_total_header(client):
    """GET /api/logs sets X-Total-Count and paginates cleanly past row 500."""
    base = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    with Session(get_engine()) as db:
        rows = [
            LogEntry(
                timestamp=base + timedelta(minutes=i),
                content_type="anime",
                title=f"Episode {i}",
                source="manual",
                source_ref=f"page-test:{i}",
                amount=24.0,
                unit="minutes",
                language="ja",
                activity="listening",
                tadoku_mode="pending",
                tadoku_status="pending",
                tadoku_score_estimate=9.6,
            )
            for i in range(525)
        ]
        db.add_all(rows)
        db.commit()

    p1 = client.get("/api/logs", params={"limit": 200, "offset": 0})
    assert p1.status_code == 200
    assert p1.headers.get("X-Total-Count") == "525"
    assert len(p1.json()) == 200

    p3 = client.get("/api/logs", params={"limit": 200, "offset": 400})
    assert p3.status_code == 200
    assert p3.headers.get("X-Total-Count") == "525"
    assert len(p3.json()) == 125

    past_500 = client.get("/api/logs", params={"limit": 50, "offset": 500})
    assert past_500.status_code == 200
    assert past_500.headers.get("X-Total-Count") == "525"
    assert len(past_500.json()) == 25
    # Verify non-overlapping IDs with first page
    p1_ids = {row["id"] for row in p1.json()}
    past_ids = {row["id"] for row in past_500.json()}
    assert p1_ids.isdisjoint(past_ids)


def test_list_logs_date_activity_language_filters(logs_client):
    """GET /api/logs supports date (+tz_offset_minutes), date_from/date_to, activity, language."""
    with Session(get_engine()) as db:
        # 2026-12-14 21:30 PST == 2026-12-15 05:30 UTC
        _seed_log(
            db,
            title="Late PST Listening",
            timestamp=datetime(2026, 12, 15, 5, 30, 0, tzinfo=timezone.utc),
            activity="listening",
            language="ja",
            source_ref="f:1",
        )
        # 2026-12-14 18:00 UTC == 2026-12-14 10:00 PST
        _seed_log(
            db,
            title="Midday Reading",
            timestamp=datetime(2026, 12, 14, 18, 0, 0, tzinfo=timezone.utc),
            content_type="book",
            unit="pages",
            activity="reading",
            language="ja",
            source_ref="f:2",
        )
        # 2026-12-12 12:00 UTC
        _seed_log(
            db,
            title="English Speaking",
            timestamp=datetime(2026, 12, 12, 12, 0, 0, tzinfo=timezone.utc),
            activity="speaking",
            language="en",
            source_ref="f:3",
        )
        db.commit()

    # UTC day 2026-12-14 only gets Midday Reading
    r_utc = logs_client.get("/api/logs", params={"date": "2026-12-14"})
    assert r_utc.status_code == 200
    assert r_utc.headers["X-Total-Count"] == "1"
    assert [x["title"] for x in r_utc.json()] == ["Midday Reading"]

    # PST day 2026-12-14 (tz_offset_minutes=480) gets both Midday Reading and Late PST Listening
    r_pst = logs_client.get(
        "/api/logs", params={"date": "2026-12-14", "tz_offset_minutes": 480}
    )
    assert r_pst.status_code == 200
    assert r_pst.headers["X-Total-Count"] == "2"
    assert {x["title"] for x in r_pst.json()} == {"Midday Reading", "Late PST Listening"}

    # Date range filter
    r_range = logs_client.get(
        "/api/logs", params={"date_from": "2026-12-12", "date_to": "2026-12-14"}
    )
    assert r_range.status_code == 200
    assert r_range.headers["X-Total-Count"] == "2"
    assert {x["title"] for x in r_range.json()} == {"Midday Reading", "English Speaking"}

    # Activity filter
    r_act = logs_client.get("/api/logs", params={"activity": "speaking"})
    assert r_act.status_code == 200
    assert r_act.headers["X-Total-Count"] == "1"
    assert r_act.json()[0]["title"] == "English Speaking"

    # Language filter (case-insensitive)
    r_lang = logs_client.get("/api/logs", params={"language": "EN"})
    assert r_lang.status_code == 200
    assert r_lang.headers["X-Total-Count"] == "1"
    assert r_lang.json()[0]["title"] == "English Speaking"

    # Invalid date -> 400
    assert logs_client.get("/api/logs", params={"date": "2026-02-30"}).status_code == 400
    assert logs_client.get("/api/logs", params={"date_from": "not-a-date"}).status_code == 400


def test_export_csv_and_json_no_500_cap_and_filtered(logs_client):
    """GET /api/logs/export streams ALL matching rows (>500) in CSV or JSON with attachment header."""
    base = datetime(2026, 6, 1, 0, 0, 0, tzinfo=timezone.utc)
    with Session(get_engine()) as db:
        rows = [
            LogEntry(
                timestamp=base + timedelta(minutes=i),
                content_type="anime" if i < 510 else "book",
                title=f"Work {i}",
                source="plex" if i < 510 else "hoshi",
                source_ref=f"exp:{i}",
                amount=24.0 if i < 510 else 1500.0,
                unit="minutes" if i < 510 else "characters",
                language="ja",
                activity="listening" if i < 510 else "reading",
                tadoku_mode="pending",
                tadoku_status="pending",
                tadoku_score_estimate=9.6 if i < 510 else 1.5,
            )
            for i in range(520)
        ]
        db.add_all(rows)
        db.commit()

    # Full CSV export: must exceed 500 rows
    r_csv = logs_client.get("/api/logs/export", params={"format": "csv"})
    assert r_csv.status_code == 200
    assert "attachment" in r_csv.headers.get("content-disposition", "")
    assert ".csv" in r_csv.headers.get("content-disposition", "")
    parsed_csv = list(csv.DictReader(io.StringIO(r_csv.text)))
    assert len(parsed_csv) == 520
    assert parsed_csv[0]["timestamp"].endswith("Z")

    # Filtered JSON export
    r_json = logs_client.get(
        "/api/logs/export",
        params={"format": "json", "content_type": "book", "activity": "reading"},
    )
    assert r_json.status_code == 200
    assert "attachment" in r_json.headers.get("content-disposition", "")
    assert ".json" in r_json.headers.get("content-disposition", "")
    parsed_json = json.loads(r_json.text)
    assert len(parsed_json) == 10
    assert all(row["content_type"] == "book" and row["source"] == "hoshi" for row in parsed_json)

    # Invalid format -> 400
    assert logs_client.get("/api/logs/export", params={"format": "xml"}).status_code == 400


def test_bulk_actions_relink_type_status_delete(logs_client):
    """POST /api/logs/bulk supports relink, set_type, set_status, delete and marks sheets dirty."""
    now = datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc)
    with Session(get_engine()) as db:
        a = _seed_log(
            db,
            title="Show A",
            timestamp=now,
            series_key="anime:old",
            tadoku_status="pushed",
            tadoku_mode="auto",
            tadoku_remote_id="rem-1",
            source_ref="bulk:a",
        )
        b = _seed_log(
            db,
            title="Show B",
            timestamp=now + timedelta(minutes=30),
            series_key="anime:old",
            tadoku_status="pending",
            tadoku_mode="pending",
            source_ref="bulk:b",
        )
        db.commit()
        id_a, id_b = a.id, b.id
        clear_sheets_dirty(db)
        assert not is_sheets_dirty(db)

    # 1. Relink series_key
    r1 = logs_client.post(
        "/api/logs/bulk",
        json={"ids": [id_a, id_b, 999999], "action": "relink", "series_key": "anime:unified"},
    )
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["matched"] == 2
    assert body1["updated"] == 2
    assert body1["missing_ids"] == [999999]
    assert logs_client.get(f"/api/logs/{id_a}").json()["series_key"] == "anime:unified"
    with Session(get_engine()) as db:
        assert is_sheets_dirty(db)
        clear_sheets_dirty(db)

    # 2. Set content_type
    r2 = logs_client.post(
        "/api/logs/bulk",
        json={"ids": [id_a, id_b], "action": "set_type", "content_type": "show"},
    )
    assert r2.status_code == 200
    assert r2.json()["updated"] == 2
    assert logs_client.get(f"/api/logs/{id_b}").json()["content_type"] == "show"

    # 3. Set status -> demoting pushed clears remote_id; skipped forces mode=never
    r3 = logs_client.post(
        "/api/logs/bulk",
        json={"ids": [id_a, id_b], "action": "set_status", "tadoku_status": "skipped"},
    )
    assert r3.status_code == 200
    log_a = logs_client.get(f"/api/logs/{id_a}").json()
    assert log_a["tadoku_status"] == "skipped"
    assert log_a["tadoku_mode"] == "never"
    assert log_a["tadoku_remote_id"] is None

    # 4. Validation errors
    assert logs_client.post("/api/logs/bulk", json={"ids": [id_a], "action": "relink"}).status_code == 400
    assert (
        logs_client.post(
            "/api/logs/bulk", json={"ids": [id_a], "action": "set_status", "tadoku_status": "bogus"}
        ).status_code
        == 400
    )
    assert logs_client.post("/api/logs/bulk", json={"ids": [id_a], "action": "nope"}).status_code == 400

    # 5. Bulk delete
    r4 = logs_client.post(
        "/api/logs/bulk",
        json={"ids": [id_a, id_b], "action": "delete"},
    )
    assert r4.status_code == 200
    assert r4.json()["deleted"] == 2
    assert logs_client.get(f"/api/logs/{id_a}").status_code == 404
    assert logs_client.get(f"/api/logs/{id_b}").status_code == 404


def test_duplicates_detection_cross_source_and_no_false_positives(logs_client):
    """GET /api/logs/duplicates flags cross-source same-day overlaps and avoids distinct-episode false positives."""
    day1 = datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc)
    with Session(get_engine()) as db:
        # Pair 1: Plex + mpv same show S01E01 within 15 min (Plex already pushed)
        plex_ep1 = _seed_log(
            db,
            title="Frieren",
            series_key="anime:frieren",
            season=1,
            episode=1,
            source="plex",
            amount=24.0,
            tadoku_status="pushed",
            tadoku_remote_id="tadoku-uuid-1",
            timestamp=day1,
            source_ref="dup:plex1",
        )
        mpv_ep1 = _seed_log(
            db,
            title="Frieren",
            series_key="anime:frieren",
            season=1,
            episode=1,
            source="mpv",
            amount=23.5,
            tadoku_status="pending",
            timestamp=day1 + timedelta(minutes=15),
            source_ref="dup:mpv1",
        )
        # Non-duplicate: same show S01E02 on same day (different episode!)
        _seed_log(
            db,
            title="Frieren",
            series_key="anime:frieren",
            season=1,
            episode=2,
            source="plex",
            amount=24.0,
            timestamp=day1 + timedelta(minutes=30),
            source_ref="dup:plex2",
        )
        # Non-duplicate: same show S01E01 3 days later (outside 24h window)
        _seed_log(
            db,
            title="Frieren",
            series_key="anime:frieren",
            season=1,
            episode=1,
            source="mpv",
            amount=24.0,
            timestamp=day1 + timedelta(days=3),
            source_ref="dup:mpv_old",
        )
        # Pair 2: Manual + Tadoku pull same book same day with similar page count (30 vs 32)
        man_book = _seed_log(
            db,
            title="Yotsubato",
            content_type="book",
            source="manual",
            amount=30.0,
            unit="pages",
            activity="reading",
            timestamp=day1 + timedelta(hours=2),
            source_ref="dup:man_book",
        )
        tad_book = _seed_log(
            db,
            title="yotsubato",
            content_type="book",
            source="tadoku",
            amount=32.0,
            unit="pages",
            activity="reading",
            tadoku_status="pushed",
            tadoku_remote_id="tadoku-uuid-2",
            timestamp=day1 + timedelta(hours=3),
            source_ref="dup:tad_book",
        )
        db.commit()
        plex_id, mpv_id = plex_ep1.id, mpv_ep1.id
        man_id, tad_id = man_book.id, tad_book.id

    r = logs_client.get("/api/logs/duplicates")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 2
    pair_sets = [{p["log_a"]["id"], p["log_b"]["id"]} for p in data["pairs"]]
    assert {plex_id, mpv_id} in pair_sets
    assert {man_id, tad_id} in pair_sets

    # Suggested keep prefers pushed log in both pairs
    p_anime = next(p for p in data["pairs"] if {p["log_a"]["id"], p["log_b"]["id"]} == {plex_id, mpv_id})
    assert p_anime["suggested_keep_id"] == plex_id
    assert p_anime["suggested_drop_id"] == mpv_id
    assert p_anime["cross_source"] is True

    p_book = next(p for p in data["pairs"] if {p["log_a"]["id"], p["log_b"]["id"]} == {man_id, tad_id})
    assert p_book["suggested_keep_id"] == tad_id
    assert p_book["suggested_drop_id"] == man_id


def test_merge_logs_preserves_pushed_remote_id_and_dedupes_notes_tags(logs_client):
    """POST /api/logs/merge preserves tadoku_remote_id/pushed, deduplicates notes/tags, and deletes drop_id."""
    now = datetime(2026, 12, 14, 15, 0, 0, tzinfo=timezone.utc)
    with Session(get_engine()) as db:
        # Case A: keep is pending, drop is pushed with remote_id
        keep_a = _seed_log(
            db,
            title="Frieren",
            source="mpv",
            amount=24.0,
            tadoku_status="pending",
            tadoku_remote_id=None,
            notes="great ep | watched with jp subs",
            tags="anime, immersion",
            timestamp=now,
            source_ref="m:keep_a",
        )
        drop_a = _seed_log(
            db,
            title="Frieren",
            series_key="anime:frieren",
            season=1,
            episode=5,
            source="plex",
            amount=24.0,
            tadoku_status="pushed",
            tadoku_remote_id="tadoku-remote-abc",
            notes="Watched with JP subs | plex auto",
            tags="IMMERSION, night",
            timestamp=now + timedelta(minutes=5),
            source_ref="m:drop_a",
        )
        db.commit()
        keep_id, drop_id = keep_a.id, drop_a.id
        clear_sheets_dirty(db)

    res = logs_client.post("/api/logs/merge", json={"keep_id": keep_id, "drop_id": drop_id})
    assert res.status_code == 200
    merged = res.json()
    assert merged["id"] == keep_id
    assert merged["tadoku_status"] == "pushed"
    assert merged["tadoku_remote_id"] == "tadoku-remote-abc"
    assert merged["series_key"] == "anime:frieren"
    assert merged["season"] == 1
    assert merged["episode"] == 5
    # Deduplicated notes (no duplicate 'watched with jp subs')
    assert merged["notes"] == "great ep | watched with jp subs | plex auto"
    # Deduplicated tags (case-insensitive)
    assert merged["tags"] == "anime, immersion, night"

    # Dropped log is deleted
    assert logs_client.get(f"/api/logs/{drop_id}").status_code == 404
    with Session(get_engine()) as db:
        assert is_sheets_dirty(db)

    # Error cases
    assert logs_client.post("/api/logs/merge", json={"keep_id": keep_id, "drop_id": keep_id}).status_code == 400
    assert logs_client.post("/api/logs/merge", json={"keep_id": keep_id, "drop_id": 999999}).status_code == 404


def test_logs_page_ui_contains_new_controls(logs_client):
    """GET /logs renders date/activity/language filters, pagination, export, bulk toolbar, duplicates drawer, and UTC helpers."""
    r = logs_client.get("/logs")
    assert r.status_code == 200
    html = r.text
    for token in (
        "parseUtcIso",
        "utcIsoToLocalInput",
        "localInputToUtcIso",
        "f-activity",
        "f-language",
        "f-date-from",
        "f-date-to",
        "date-filter-banner",
        "logs-pagination",
        "btn-prev-page",
        "btn-next-page",
        "X-Total-Count",
        "btn-export-csv",
        "btn-export-json",
        "/api/logs/export",
        "bulk-toolbar",
        "/api/logs/bulk",
        "btn-find-duplicates",
        "dup-overlay",
        "/api/logs/duplicates",
        "/api/logs/merge",
    ):
        assert token in html, f"missing UI token: {token}"
