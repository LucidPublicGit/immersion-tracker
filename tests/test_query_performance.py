"""Regression tests for N+1 query elimination and keyset-paginated exports."""

from __future__ import annotations

import csv
import io
import json
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.api import logs_export
from app.api.logs_export import _iter_rows_batched, router as logs_export_router
from app.api.routes import _log_out, router as core_router
from app.db.models import LogEntry, MediaMetadata, TitleIdentity
from app.db.session import get_engine, init_db, reset_engine
from app.ingest.youtube import find_existing_youtube_log
from app.media.title_identity import source_key


@contextmanager
def capture_sql(engine):
    """Record every (statement, parameters) executed against the given SQLAlchemy engine."""
    statements: list[tuple[str, object]] = []

    def _before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        statements.append((statement, parameters))

    event.listen(engine, "before_cursor_execute", _before_cursor_execute)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", _before_cursor_execute)


@pytest.fixture()
def perf_client(tmp_path, monkeypatch):
    """Isolated TestClient with logs_export_router + core_router under /api."""
    db_path = tmp_path / "query_perf.db"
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
    test_app.include_router(logs_export_router, prefix="/api")
    test_app.include_router(core_router, prefix="/api")

    with TestClient(test_app) as client:
        yield client

    reset_engine()


def _seed_mixed_logs(db: Session, count: int = 50) -> list[LogEntry]:
    """Seed Mokuro, YouTube, and Anime logs with TitleIdentity and MediaMetadata."""
    base_ts = datetime(2026, 4, 1, 12, 0, 0, tzinfo=timezone.utc)
    entries: list[LogEntry] = []

    for i in range(count):
        ts = base_ts + timedelta(minutes=i)
        kind = i % 3
        if kind == 0:
            # Mokuro manga across 5 shared volumes, mix of pushed and pending
            vol_num = (i // 3) % 5 + 1
            vol_id = f"vol-{vol_num}"
            status = "pushed" if (i // 3) % 2 == 0 else "pending"
            entry = LogEntry(
                timestamp=ts,
                content_type="manga",
                title=f"Manga Work {vol_num}",
                series_key=f"manga:manga-work-{vol_num}",
                episode=vol_num,
                source="mokuro",
                source_ref=f"mokuro:{vol_id}:{20 + i}",
                amount=15.0 + (i % 5),
                unit="pages",
                language="ja",
                activity="reading",
                tadoku_mode="pending",
                tadoku_status=status,
                tadoku_score_estimate=15.0,
            )
        elif kind == 1:
            # YouTube video (11-char ID)
            vid = f"ytVid{i:06d}"
            entry = LogEntry(
                timestamp=ts,
                content_type="youtube",
                title=f"Japanese Vlog #{i}",
                series_key=f"youtube:channel-{i % 4}",
                source="youtube",
                source_ref=vid if i % 2 == 0 else f"{vid}:2026-04-01",
                amount=12.0,
                unit="minutes",
                language="ja",
                activity="listening",
                tadoku_mode="pending",
                tadoku_status="pending",
                tadoku_score_estimate=4.8,
            )
        else:
            # Anime with release tag so cleaned-title cover fallback is exercised
            show_idx = (i // 3) % 6
            entry = LogEntry(
                timestamp=ts,
                content_type="anime",
                title=f"[SubsPlease] Show {show_idx} (1080p)",
                series_key=f"anime:raw-show-{show_idx}",
                season=1,
                episode=(i % 12) + 1,
                source="jellyfin",
                source_ref=f"jf:item-{i}",
                amount=24.0,
                unit="minutes",
                language="ja",
                activity="listening",
                tadoku_mode="pending",
                tadoku_status="pushed" if i % 6 == 2 else "pending",
                tadoku_score_estimate=9.6,
            )
        db.add(entry)
        entries.append(entry)

    db.flush()

    # Add TitleIdentity mappings for several anime & manga entries
    seen_skeys: set[str] = set()
    for idx, e in enumerate(entries):
        if e.source in ("jellyfin", "mokuro") and idx % 2 == 0:
            sk = source_key(e)
            if sk not in seen_skeys:
                seen_skeys.add(sk)
                db.add(
                    TitleIdentity(
                        source_key=sk,
                        source=e.source,
                        content_type=e.content_type,
                        original_title=e.title,
                        canonical_title=f"Canonical {e.title}",
                        provider="anilist",
                        provider_id=str(1000 + idx),
                        provider_url=f"https://anilist.co/{e.content_type}/{1000 + idx}",
                    )
                )

    # Add MediaMetadata covers: direct series_key for manga, cleaned slug for anime
    for vol_num in range(1, 6):
        db.add(
            MediaMetadata(
                series_key=f"manga:manga-work-{vol_num}",
                content_type="manga",
                title=f"Manga Work {vol_num}",
                source="anilist",
                cover_local_path=f"covers/manga_{vol_num}.jpg",
            )
        )
    for show_idx in range(6):
        db.add(
            MediaMetadata(
                series_key=f"anime:show-{show_idx}",
                content_type="anime",
                title=f"Show {show_idx}",
                source="jiten",
                cover_url=f"https://covers.example/anime_{show_idx}.jpg",
            )
        )

    db.commit()
    return entries


def test_list_logs_batches_queries_and_matches_single_log_out(perf_client):
    engine = get_engine()
    with Session(engine) as db:
        _seed_mixed_logs(db, count=50)

    with capture_sql(engine) as stmts:
        resp = perf_client.get("/api/logs?limit=50")

    assert resp.status_code == 200
    payload = resp.json()
    assert len(payload) == 50
    assert int(resp.headers["X-Total-Count"]) == 50
    # Expect O(1) queries: COUNT + SELECT logs + TitleIdentity + MediaMetadata + Mokuro GROUP BY
    assert len(stmts) <= 10, f"Expected <= 10 SQL queries, got {len(stmts)}:\n" + "\n".join(
        s for s, _ in stmts
    )

    # Verify exact parity with single-item _log_out for every returned row
    with Session(engine) as db:
        by_id = {row.id: row for row in db.query(LogEntry).all()}
        for item in payload:
            expected = _log_out(by_id[item["id"]]).model_dump(mode="json")
            assert item == expected

    # Spot-check that enriched fields were actually populated
    assert any(item["title_identity"] is not None for item in payload)
    assert any(
        (item["cover_url"] or "").startswith("/media-cache/covers/")
        for item in payload
    )
    assert any(
        (item["cover_url"] or "").startswith("https://covers.example/")
        for item in payload
    )
    assert any(
        (item["cover_url"] or "").startswith("https://i.ytimg.com/vi/")
        for item in payload
    )
    mokuro_items = [item for item in payload if item["source"] == "mokuro"]
    assert mokuro_items
    assert all(item["mokuro_logged_pages"] is not None for item in mokuro_items)
    assert any(item["mokuro_logged_pages"] > 0 for item in mokuro_items)


def test_queue_and_tadoku_recent_batch_queries(perf_client):
    engine = get_engine()
    with Session(engine) as db:
        _seed_mixed_logs(db, count=50)

    with capture_sql(engine) as queue_stmts:
        r_queue = perf_client.get("/api/queue?limit=50")
    assert r_queue.status_code == 200
    assert len(r_queue.json()) >= 20
    assert len(queue_stmts) <= 10, f"Expected <= 10 SQL queries for /queue, got {len(queue_stmts)}"

    with capture_sql(engine) as recent_stmts:
        r_recent = perf_client.get("/api/tadoku/recent?limit=30")
    assert r_recent.status_code == 200
    assert len(r_recent.json()) >= 10
    assert len(recent_stmts) <= 10, f"Expected <= 10 SQL queries for /tadoku/recent, got {len(recent_stmts)}"


def test_youtube_check_ids_batched_queries_and_exact_semantics(perf_client):
    engine = get_engine()
    base_ts = datetime(2026, 4, 2, 10, 0, 0, tzinfo=timezone.utc)

    exact_vids = [f"exactVid{i:03d}" for i in range(15)]
    legacy_vids = [f"legacyVd{i:03d}" for i in range(10)]
    both_vids = [f"bothVid0{i:03d}" for i in range(5)]
    unknown_vids = [f"unkVid00{i:03d}" for i in range(10)]

    with Session(engine) as db:
        # Non-youtube log with same source_ref must NOT match
        db.add(
            LogEntry(
                timestamp=base_ts,
                content_type="anime",
                title="Not YouTube",
                source="manual",
                source_ref=unknown_vids[0],
                amount=24.0,
                unit="minutes",
                language="ja",
                activity="listening",
            )
        )
        for idx, vid in enumerate(exact_vids):
            db.add(
                LogEntry(
                    timestamp=base_ts + timedelta(minutes=idx),
                    content_type="youtube",
                    title=f"Exact {idx}",
                    source="youtube",
                    source_ref=vid,
                    amount=10.0,
                    unit="minutes",
                    language="ja",
                    activity="listening",
                )
            )
        for idx, vid in enumerate(legacy_vids):
            # Insert two legacy rows for the same video_id to verify lowest id wins
            db.add(
                LogEntry(
                    timestamp=base_ts + timedelta(minutes=100 + idx * 2),
                    content_type="youtube",
                    title=f"Legacy First {idx}",
                    source="youtube",
                    source_ref=f"{vid}:2026-04-01",
                    amount=10.0,
                    unit="minutes",
                    language="ja",
                    activity="listening",
                )
            )
            db.add(
                LogEntry(
                    timestamp=base_ts + timedelta(minutes=101 + idx * 2),
                    content_type="youtube",
                    title=f"Legacy Second {idx}",
                    source="youtube",
                    source_ref=f"{vid}:2026-04-02",
                    amount=10.0,
                    unit="minutes",
                    language="ja",
                    activity="listening",
                )
            )
        for idx, vid in enumerate(both_vids):
            # Legacy inserted first (lower id), exact inserted second — exact must still win!
            db.add(
                LogEntry(
                    timestamp=base_ts + timedelta(minutes=200 + idx * 2),
                    content_type="youtube",
                    title=f"Both Legacy {idx}",
                    source="youtube",
                    source_ref=f"{vid}:2026-03-31",
                    amount=10.0,
                    unit="minutes",
                    language="ja",
                    activity="listening",
                )
            )
            db.add(
                LogEntry(
                    timestamp=base_ts + timedelta(minutes=201 + idx * 2),
                    content_type="youtube",
                    title=f"Both Exact {idx}",
                    source="youtube",
                    source_ref=vid,
                    amount=10.0,
                    unit="minutes",
                    language="ja",
                    activity="listening",
                )
            )
        db.commit()

    all_vids = exact_vids + legacy_vids + both_vids + unknown_vids
    assert len(all_vids) == 40
    # Include duplicates and whitespace to verify deduplication & stripping
    request_vids = [f"  {exact_vids[0]}  ", "", "   "] + all_vids + [unknown_vids[-1]]

    with capture_sql(engine) as stmts:
        resp = perf_client.post("/api/youtube/check-ids", json={"video_ids": request_vids})

    assert resp.status_code == 200
    body = resp.json()
    assert len(stmts) <= 4, f"Expected <= 4 SQL queries, got {len(stmts)}:\n" + "\n".join(
        s for s, _ in stmts
    )
    assert body["checked"] == 40
    assert body["unknown"] == unknown_vids

    # Verify 100% parity with find_existing_youtube_log
    with Session(engine) as db:
        expected_known = {}
        for vid in all_vids:
            existing = find_existing_youtube_log(db, vid)
            if existing is not None:
                expected_known[vid] = existing.id
    assert body["known"] == expected_known

    # Empty input executes 0 SQL queries
    with capture_sql(engine) as empty_stmts:
        r_empty = perf_client.post("/api/youtube/check-ids", json={"video_ids": ["", "   "]})
    assert r_empty.status_code == 200
    assert r_empty.json() == {"known": {}, "unknown": [], "checked": 0}
    assert len(empty_stmts) == 0


def test_export_keyset_pagination_with_timestamp_ties(perf_client, monkeypatch):
    engine = get_engine()
    tie_ts_1 = datetime(2026, 4, 5, 12, 0, 0, tzinfo=timezone.utc)
    tie_ts_2 = datetime(2026, 4, 4, 12, 0, 0, tzinfo=timezone.utc)

    with Session(engine) as db:
        for i in range(120):
            if 10 <= i < 45:
                # 35-row timestamp tie spanning multiple 25-row batches
                ts = tie_ts_1
            elif 70 <= i < 100:
                # 30-row timestamp tie spanning another batch boundary
                ts = tie_ts_2
            else:
                ts = datetime(2026, 4, 1, 0, 0, 0, tzinfo=timezone.utc) + timedelta(hours=i)
            title = f"=FORMULA_ROW_{i}" if i == 0 else f"Log Entry #{i:03d}"
            db.add(
                LogEntry(
                    timestamp=ts,
                    content_type="anime",
                    title=title,
                    source="manual",
                    amount=24.0,
                    unit="minutes",
                    language="ja",
                    activity="listening",
                )
            )
        db.commit()

        expected_desc_ids = [
            row.id
            for row in db.query(LogEntry)
            .order_by(LogEntry.timestamp.desc(), LogEntry.id.desc())
            .all()
        ]
        expected_asc_ids = [
            row.id
            for row in db.query(LogEntry)
            .order_by(LogEntry.timestamp.asc(), LogEntry.id.asc())
            .all()
        ]

    monkeypatch.setattr(logs_export, "EXPORT_BATCH_SIZE", 25)

    def _assert_keyset_queries(stmts: list[tuple[str, object]], *, desc: bool):
        assert len(stmts) == 5  # 120 / 25 = 4 full batches + 1 partial (20 rows)
        op = "<" if desc else ">"
        for idx, (sql, params) in enumerate(stmts):
            # SQLAlchemy's SQLite dialect emits "LIMIT ? OFFSET ?" with offset=0 for .limit()
            if "OFFSET ?" in sql.upper():
                assert params[-1] == 0, f"Expected zero OFFSET for keyset batch {idx}, got params={params}"
            if idx > 0:
                assert f"log_entries.timestamp {op} ?" in sql
                assert f"log_entries.id {op} ?" in sql

    # 1. CSV export across 5 keyset batches — keyset WHERE, zero OFFSET, CSV sanitization intact
    with capture_sql(engine) as csv_stmts:
        r_csv = perf_client.get("/api/logs/export?format=csv")
    assert r_csv.status_code == 200
    _assert_keyset_queries(csv_stmts, desc=True)

    rows = list(csv.DictReader(io.StringIO(r_csv.text)))
    csv_ids = [int(r["id"]) for r in rows]
    assert len(csv_ids) == 120
    assert len(set(csv_ids)) == 120
    assert csv_ids == expected_desc_ids
    # Formula sanitization from Wave 1 must remain intact
    formula_row = next(r for r in rows if "FORMULA_ROW_0" in r["title"])
    assert formula_row["title"] == "'=FORMULA_ROW_0"

    # 2. JSON export across 5 keyset batches — keyset WHERE, zero OFFSET, exact order
    with capture_sql(engine) as json_stmts:
        r_json = perf_client.get("/api/logs/export?format=json")
    assert r_json.status_code == 200
    _assert_keyset_queries(json_stmts, desc=True)

    json_rows = json.loads(r_json.text)
    json_ids = [r["id"] for r in json_rows]
    assert len(json_ids) == 120
    assert len(set(json_ids)) == 120
    assert json_ids == expected_desc_ids

    # 3. Direct ASC keyset pagination including timestamp ties
    with Session(engine) as db:
        asc_query = db.query(LogEntry).order_by(LogEntry.timestamp.asc(), LogEntry.id.asc())
        with capture_sql(engine) as asc_stmts:
            asc_ids = [row.id for row in _iter_rows_batched(asc_query, batch_size=25)]
    assert asc_ids == expected_asc_ids
    _assert_keyset_queries(asc_stmts, desc=False)

    # 4. Concurrent mutation resilience: deleting a row already yielded in batch 1
    #    must NOT skip the next row (which OFFSET pagination would skip).
    with Session(engine) as db:
        desc_query = db.query(LogEntry).order_by(LogEntry.timestamp.desc(), LogEntry.id.desc())
        yielded_ids: list[int] = []
        mutated = False
        for row in _iter_rows_batched(desc_query, batch_size=25):
            yielded_ids.append(row.id)
            if len(yielded_ids) == 25 and not mutated:
                # Delete an already-yielded row from batch 1 in a separate session
                with Session(engine) as db2:
                    db2.query(LogEntry).filter(LogEntry.id == yielded_ids[0]).delete()
                    db2.commit()
                mutated = True
    assert len(yielded_ids) == 120
    assert yielded_ids == expected_desc_ids


def test_youtube_check_ids_orders_exact_by_id_and_mokuro_fractional_sum_and_export_explicit_desc(
    perf_client, monkeypatch
):
    """Exact YouTube query orders by id ASC; Mokuro sums fractional amounts; export passes explicit descending=True."""
    engine = get_engine()
    base_ts = datetime(2026, 4, 6, 10, 0, 0, tzinfo=timezone.utc)

    with Session(engine) as db:
        yt1 = LogEntry(
            timestamp=base_ts,
            content_type="youtube",
            title="Exact YT",
            source="youtube",
            source_ref="exactOrd001",
            amount=10.0,
            unit="minutes",
            language="ja",
            activity="listening",
        )
        # Two pushed Mokuro rows with fractional page amounts + one pending row
        m1 = LogEntry(
            timestamp=base_ts,
            content_type="manga",
            title="Fractional Manga",
            source="mokuro",
            source_ref="mokuro:frac-vol:10",
            amount=12.5,
            unit="pages",
            language="ja",
            activity="reading",
            tadoku_status="pushed",
        )
        m2 = LogEntry(
            timestamp=base_ts + timedelta(minutes=1),
            content_type="manga",
            title="Fractional Manga",
            source="mokuro",
            source_ref="mokuro:frac-vol:20",
            amount=7.5,
            unit="pages",
            language="ja",
            activity="reading",
            tadoku_status="pushed",
        )
        m3 = LogEntry(
            timestamp=base_ts + timedelta(minutes=2),
            content_type="manga",
            title="Fractional Manga",
            source="mokuro",
            source_ref="mokuro:frac-vol:30",
            amount=5.0,
            unit="pages",
            language="ja",
            activity="reading",
            tadoku_status="pending",
        )
        db.add_all([yt1, m1, m2, m3])
        db.commit()
        yt1_id = yt1.id
        m3_id = m3.id

    with capture_sql(engine) as stmts:
        r_ids = perf_client.post("/api/youtube/check-ids", json={"video_ids": ["exactOrd001"]})
    assert r_ids.status_code == 200
    assert r_ids.json()["known"] == {"exactOrd001": yt1_id}
    assert any("ORDER BY log_entries.id ASC" in sql for sql, _ in stmts)

    r_logs = perf_client.get("/api/logs?source=mokuro&limit=10")
    assert r_logs.status_code == 200
    by_id = {row["id"]: row for row in r_logs.json()}
    # 12.5 + 7.5 = 20.0 (would have been 19 if truncated to int before summing)
    assert by_id[m3_id]["mokuro_logged_pages"] == 20.0

    # Production export_logs passes descending=True explicitly and never inspects _order_by_clauses
    def _fail_inspect(_query):
        raise AssertionError("_is_descending_query should not be called by export_logs")

    monkeypatch.setattr(logs_export, "_is_descending_query", _fail_inspect)
    assert perf_client.get("/api/logs/export?format=csv").status_code == 200
    assert perf_client.get("/api/logs/export?format=json").status_code == 200
