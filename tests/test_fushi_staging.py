"""Focused G1 tests: temp DB only, no scheduler or integration service runs."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session

from app.db.models import Base, FushiStageSegment, FushiStageState, FushiStageTombstone, LogEntry
from app.ingest import fushi_staging as stage
from app.ingest.fushi_preview import PreviewError


def segment(**changes):
    return dict(uid="ipad:1", deviceId="ipad", mediaKind="book", mediaKey="book-key",
                format="manga", title="Example", startAt=1000, endAt=2000,
                dateKey="2026-05-01", hour=12, durationMs=1000, chars=42, pages=2,
                updatedAt=2000) | changes


def snapshot(*rows, tombs=None):
    return {"version": 1, "studySegments": list(rows), "studySegmentTombstones": tombs or []}


def payload(*rows, tombs=None, **extra):
    return {"source": "ipad", "snapshots": [snapshot(*rows, tombs=tombs)]} | extra


@pytest.fixture
def engine(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'stage.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def apply(engine, data):
    with Session(engine) as db:
        result = stage.stage_import(db, data)
        db.commit()
        return result


def read(engine):
    with Session(engine) as db:
        return stage.status(db)


def confirm(engine, revision):
    with Session(engine) as db:
        result = stage.confirm_baseline(db, {"revision": revision, "confirmation": stage.CONFIRMATION})
        db.commit()
        return result


def test_explicit_baseline_corrections_replay_and_ancient_history(engine):
    first = apply(engine, payload(segment()))
    assert first["added"] == 1
    assert read(engine)["segments"][0]["classification"] == "awaiting_baseline"
    assert apply(engine, payload(segment()))["replay"]
    confirmed = confirm(engine, first["revision"])
    assert confirmed["baselineSegments"] == 1
    result = apply(engine, payload(segment(pages=5, updatedAt=3000), segment(uid="late-history")))
    assert result["corrected"] == 1 and result["added"] == 1
    rows = {r["uid"]: r for r in read(engine)["segments"]}
    assert rows["ipad:1"]["classification"] == "baseline"
    assert rows["late-history"]["classification"] == "history_review"
    assert all(r["historyCaution"] for r in rows.values())
    # An old replay cannot roll back a correction, and missing rows are retained.
    assert apply(engine, payload(segment()))["replay"]
    assert apply(engine, payload())["replay"]
    assert read(engine)["segments"][0]["pages"] == 5
    future = int(datetime.now(timezone.utc).timestamp() * 1000) + 100000
    apply(engine, payload(segment(uid="future", startAt=future, endAt=future)))
    assert {r["uid"]: r for r in read(engine)["segments"]}["future"]["classification"] == "pending_review"
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(LogEntry)) == 0


def test_tombstone_scope_boundary_lww_and_reactivation(engine):
    tomb = {"mediaKind": "book", "mediaKey": "book-key", "deletedAt": 1500}
    apply(engine, payload(segment(updatedAt=9999), segment(uid="boundary", startAt=1500),
                          segment(uid="profile", profileName="other"),
                          segment(uid="media", mediaKey="other"), tombs=[tomb]))
    rows = {r["uid"]: r for r in read(engine)["segments"]}
    assert rows["ipad:1"]["suppressed"]
    assert not any(rows[k]["suppressed"] for k in ("boundary", "profile", "media"))
    assert apply(engine, payload(tombs=[tomb | {"deletedAt": 1200}]))["replay"]
    # Tombstone persists when absent; corrected start equal to boundary survives.
    apply(engine, payload(segment(startAt=1500, updatedAt=10000)))
    rows = {r["uid"]: r for r in read(engine)["segments"]}
    assert not rows["ipad:1"]["suppressed"]
    assert read(engine)["tombstones"][0]["deletedAt"] == 1500


def test_baseline_stale_revision_and_explicit_confirmation(engine):
    with pytest.raises(stage.StageConflict):
        confirm(engine, 0)
    rev = apply(engine, payload(segment()))["revision"]
    apply(engine, payload(segment(uid="other")))
    with pytest.raises(stage.StageConflict):
        confirm(engine, rev)
    with Session(engine) as db, pytest.raises(PreviewError):
        stage.confirm_baseline(db, {"revision": rev, "confirmation": "yes"})
    rev = read(engine)["revision"]
    confirmed = confirm(engine, rev)
    assert confirmed["baselineSegments"] == 2
    assert confirm(engine, confirmed["revision"])["alreadyConfirmed"]
    assert read(engine)["summary"]["baseline"] == 2


def test_equal_stamp_conflict_is_atomic_and_provenance_not_snapshot(engine):
    data = payload(segment(anki="not retained", favorite="secret"))
    data["snapshots"][0].update(anki={"secret": "not retained"}, favorites=["secret"], readingStats=[1])
    apply(engine, data)
    with pytest.raises(stage.StageConflict):
        apply(engine, payload(segment(uid="must-not-persist"), segment(pages=99)))
    result = read(engine)
    assert len(result["segments"]) == 1 and result["legacyReadingPresent"]
    with Session(engine) as db:
        row = db.get(FushiStageSegment, "ipad:1")
        assert "secret" not in row.facts_json and "anki" not in row.facts_json
        assert row.first_source == row.facts_source == "ipad"
    apply(engine, payload(segment(updatedAt=3000), source="windows"))
    row = read(engine)["segments"][0]
    assert row["firstSource"] == "ipad" and row["factsSource"] == "windows"


@pytest.mark.parametrize("data", [[], {}, {"source": []}, payload(source="cloud"),
    payload(segment(pages=True)), payload(segment(dateKey="2026-02-30")),
    payload(segment(), mappings=[]), {"source": "ipad", "snapshots": [snapshot()] * 9},
    payload(*([segment()] * 10001))])
def test_validation(engine, data):
    with pytest.raises(PreviewError):
        apply(engine, data)
    assert read(engine)["revision"] == 0


def test_ledger_capacity_no_eviction(engine, monkeypatch):
    apply(engine, payload(segment()))
    monkeypatch.setattr(stage, "MAX_LEDGER_ROWS", 1)
    with pytest.raises(PreviewError, match="capacity"):
        apply(engine, payload(segment(uid="overflow")))
    assert len(read(engine)["segments"]) == 1
    assert apply(engine, payload(segment()))["replay"]


def test_concurrent_first_import_and_lww(engine):
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda n: apply(engine, payload(segment(updatedAt=n, pages=n))), [2001, 2004, 2003, 2002]))
    assert all(r["creditsWritten"] == 0 for r in results)
    assert read(engine)["segments"][0]["updatedAt"] == 2004
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(FushiStageState)) == 1


def test_status_pagination_and_explicit_read_snapshot(engine):
    apply(engine, payload(segment(uid="a"), segment(uid="b"), tombs=[
        {"mediaKind": "book", "mediaKey": "book-key", "deletedAt": 1500}]))
    statements = []
    def track(_conn, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)
    event.listen(engine, "before_cursor_execute", track)
    try:
        with Session(engine) as db:
            result = stage.status(db, offset=1, limit=1)
    finally:
        event.remove(engine, "before_cursor_execute", track)
    assert statements[0] == "BEGIN"
    assert result["summary"]["awaiting_baseline"] == 2
    assert result["summary"]["suppressed"] == 2
    assert [r["uid"] for r in result["segments"]] == ["b"]
    assert result["tombstones"] == []


@pytest.fixture
def staging_client(tmp_path, monkeypatch):
    # Disable scheduler BEFORE main import, then patch its bound names as well.
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'api-stage.db'}")
    monkeypatch.setenv("CONFIG_PATH", str(tmp_path / "nonexistent.yaml"))
    monkeypatch.chdir(tmp_path)
    from app.core.config import reload_settings
    from app.db.session import reset_engine
    settings = reload_settings()
    monkeypatch.setattr(settings, "ui_username", "stage-user")
    monkeypatch.setattr(settings, "ui_password", "stage-password")
    reset_engine()
    import app.workers.scheduler as scheduler
    monkeypatch.setattr(scheduler, "start_scheduler", lambda: None)
    monkeypatch.setattr(scheduler, "stop_scheduler", lambda: None)
    import app.main as main
    monkeypatch.setattr(main, "start_scheduler", lambda: None)
    monkeypatch.setattr(main, "stop_scheduler", lambda: None)
    with TestClient(main.app) as client:
        yield client
    reset_engine()
    reload_settings()


AUTH = ("stage-user", "stage-password")


def csrf(client):
    response = client.get("/api/fushi/staging", auth=AUTH)
    assert response.status_code == 200
    return {"X-Fushi-CSRF": response.json()["csrfToken"]}


def test_api_auth_fail_closed(staging_client, monkeypatch):
    client = staging_client
    assert client.get("/fushi-staging").status_code == 401
    assert client.post("/api/fushi/staging/import", json={}).status_code == 401
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "ui_password", "")
    for path in ("/fushi-staging", "/api/fushi/staging"):
        assert client.get(path).status_code == 503
    assert client.post("/api/fushi/staging/import", json={}).status_code == 503


def test_api_csrf_origin_limits_and_persistence(staging_client):
    client = staging_client
    assert client.get("/fushi-staging", auth=AUTH).status_code == 200
    assert client.post("/api/fushi/staging/import", json=payload(segment()), auth=AUTH).status_code == 403
    headers = csrf(client)
    for origin in ("https://evil.example", "null", "http://testserver.evil", "http://testserver/path"):
        assert client.get("/api/fushi/staging", auth=AUTH, headers={"Origin": origin}).status_code == 403
        assert client.post("/api/fushi/staging/import", json=payload(segment()), auth=AUTH,
                           headers=headers | {"Origin": origin}).status_code == 403
    assert client.post("/api/fushi/staging/import", json=payload(segment()), auth=AUTH,
                       headers=headers | {"Sec-Fetch-Site": "cross-site"}).status_code == 403
    for _ in range(2):
        response = client.post("/api/fushi/staging/import", json=payload(segment(title="<script>")),
                               auth=AUTH, headers=headers | {"Origin": "http://testserver"})
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
    data = client.get("/api/fushi/staging", auth=AUTH).json()
    assert data["summary"]["awaiting_baseline"] == 1
    result = client.post("/api/fushi/staging/confirm-baseline", auth=AUTH, headers=headers,
                         json={"revision": data["revision"], "confirmation": stage.CONFIRMATION})
    assert result.status_code == 200
    assert client.get("/api/fushi/staging", auth=AUTH).json()["summary"]["baseline"] == 1
    assert client.get("/api/fushi/staging?limit=201", auth=AUTH).status_code == 422
    assert client.post("/api/fushi/staging/import", content="{}", auth=AUTH, headers=headers).status_code == 415
    for content in ('{"snapshots":NaN}', '{"source":"ipad","source":"windows"}', '[', '[' * 2000):
        assert client.post("/api/fushi/staging/import", auth=AUTH, content=content,
                           headers=headers | {"Content-Type": "application/json"}).status_code == 422
    assert client.post("/api/fushi/staging/import", auth=AUTH, content=b" " * (4 * 1024 * 1024 + 1),
                       headers=headers | {"Content-Type": "application/json"}).status_code == 413
    from app.db.session import get_engine
    with Session(get_engine()) as db:
        assert db.scalar(select(func.count()).select_from(LogEntry)) == 0
        assert db.scalar(select(func.count()).select_from(FushiStageSegment)) == 1
