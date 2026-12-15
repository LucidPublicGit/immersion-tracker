"""Tests for Audiobookshelf reconciliation, pending discard, Tadoku mode, and daily dump."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.integrations import router as integrations_router
from app.core.config import get_settings, reload_settings
from app.db.models import CatalogItem, LogEntry
from app.db.session import get_db, get_engine, init_db
from app.ingest import audiobookshelf as abs_mod
from app.ingest.audiobookshelf import (
    PREF_DAILY,
    PREF_HOUR,
    PREF_IDLE,
    PREF_LOG_MODE,
    PREF_MIN_SUBMIT,
    STATE_BOOTSTRAPPED,
    STATE_CATCHUP,
    STATE_ITEM_CREDITED,
    STATE_LAST_DAILY,
    STATE_LAST_POLL,
    STATE_LAST_RESULT,
    STATE_LAST_SUBMIT,
    STATE_PENDING,
    STATE_PROGRESS_WM,
    STATE_SEEDED,
    STATE_STATS_WM,
    STATE_WATERMARKS,
    _absorb_listening_stats,
    _absorb_progress,
    _absorb_sessions,
    _series_key_for,
    build_preview,
    discard_pending,
    poll_sessions,
    process_daily_time_export,
    set_prefs,
    submit_pending,
)
from app.sheets.state import get_state, set_state
from app.web.queue_ui import QUEUE_JS


def _db():
    init_db()
    SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    return SessionLocal()


_ALL_ABS_STATE_KEYS = (
    STATE_WATERMARKS,
    STATE_PROGRESS_WM,
    STATE_STATS_WM,
    STATE_ITEM_CREDITED,
    STATE_PENDING,
    STATE_BOOTSTRAPPED,
    STATE_SEEDED,
    STATE_CATCHUP,
    STATE_LAST_POLL,
    STATE_LAST_RESULT,
    STATE_LAST_DAILY,
    STATE_LAST_SUBMIT,
    PREF_LOG_MODE,
    PREF_MIN_SUBMIT,
    PREF_IDLE,
    PREF_DAILY,
    PREF_HOUR,
)


@pytest.fixture()
def db():
    reload_settings()
    settings = get_settings()
    cfg = settings.yaml_config.audiobookshelf
    cfg.enabled = True
    cfg.base_url = "http://abs.local:13378"
    cfg.api_token = "test-token"
    cfg.bootstrap = True
    cfg.use_position = True
    cfg.use_listening_stats = True
    cfg.max_play_speed = 2.5
    cfg.min_session_seconds = 0.0
    cfg.min_submit_minutes = 1.0
    cfg.auto_submit_idle_minutes = 0.0
    cfg.log_mode = "manual"
    cfg.tadoku_default = "pending"
    cfg.timezone = "America/Los_Angeles"
    settings.yaml_config.tadoku.live_submit = False
    settings.yaml_config.tadoku.auto_submit_on_approve = True

    session = _db()
    for key in _ALL_ABS_STATE_KEYS:
        set_state(session, key, "")
    session.query(LogEntry).filter(LogEntry.source == "audiobookshelf").delete()
    session.query(CatalogItem).filter(CatalogItem.series_key.like("abs:%")).delete()
    session.commit()
    yield session
    session.close()


def _mock_abs_api(monkeypatch, *, sessions=None, progress=None, stats=None):
    """Replace ABS HTTP fetchers with mutable in-memory snapshots."""
    state = {
        "sessions": list(sessions or []),
        "progress": list(progress or []),
        "stats": dict(stats or {}),
    }
    monkeypatch.setattr(abs_mod, "fetch_listening_sessions", lambda **kw: list(state["sessions"]))
    monkeypatch.setattr(abs_mod, "fetch_media_progress", lambda **kw: list(state["progress"]))
    monkeypatch.setattr(abs_mod, "fetch_listening_stats", lambda **kw: dict(state["stats"]))
    return state


def _prog(
    item_id: str,
    current_time: float,
    last_update_ms: float,
    *,
    episode_id: str | None = None,
    duration: float = 7200.0,
    media_type: str | None = None,
) -> dict:
    row = {
        "libraryItemId": item_id,
        "currentTime": current_time,
        "lastUpdate": last_update_ms,
        "duration": duration,
    }
    if episode_id is not None:
        row["episodeId"] = episode_id
    if media_type is not None:
        row["mediaType"] = media_type
    return row


def _sess(
    sid: str,
    item_id: str,
    time_listening: float,
    *,
    episode_id: str | None = None,
    title: str = "Book One",
    media_type: str = "book",
    updated_at_ms: float | None = None,
) -> dict:
    row = {
        "id": sid,
        "libraryItemId": item_id,
        "libraryId": "lib1",
        "displayTitle": title,
        "displayAuthor": "Author A",
        "mediaType": media_type,
        "timeListening": time_listening,
        "updatedAt": updated_at_ms or int(datetime.now(timezone.utc).timestamp() * 1000),
    }
    if episode_id is not None:
        row["episodeId"] = episode_id
    return row


def _stats_item(title: str, time_listening: float) -> dict:
    return {
        "timeListening": time_listening,
        "mediaMetadata": {"title": title, "authors": [{"name": "Author A"}]},
    }


# ── 1. Item-vs-episode reconciliation (no double-counting) ───────────────────


def test_single_audiobook_no_double_count_when_stats_and_progress_advance(db, monkeypatch):
    t0 = 1_700_000_000_000.0
    api = _mock_abs_api(
        monkeypatch,
        sessions=[_sess("s1", "book1", 1000.0, title="Kino no Tabi", updated_at_ms=t0)],
        progress=[_prog("book1", 1000.0, t0)],
        stats={"items": {"book1": _stats_item("Kino no Tabi", 1000.0)}},
    )

    # Poll 1: bootstrap baselines watermarks with zero pending.
    r1 = poll_sessions(db)
    assert r1["ok"] is True
    assert r1["bootstrapped"] is True
    assert r1["absorbed_seconds"] == pytest.approx(0.0)
    assert r1["pending_seconds"] == pytest.approx(0.0)
    stats_wm = json.loads(get_state(db, STATE_STATS_WM))
    assert stats_wm["book1"] == pytest.approx(1000.0)

    # Poll 2: both timeListening (+10m = 600s) and currentTime (+10m = 600s) advance.
    t1 = t0 + 600_000.0
    api["sessions"] = [_sess("s1", "book1", 1600.0, title="Kino no Tabi", updated_at_ms=t1)]
    api["progress"] = [_prog("book1", 1600.0, t1)]
    api["stats"] = {"items": {"book1": _stats_item("Kino no Tabi", 1600.0)}}

    r2 = poll_sessions(db)
    assert r2["ok"] is True
    assert r2["progress_absorbed_seconds"] == pytest.approx(600.0)
    assert r2["stats_absorbed_seconds"] == pytest.approx(0.0)
    assert r2["absorbed_seconds"] == pytest.approx(600.0)
    assert r2["pending_seconds"] == pytest.approx(600.0)
    # Stats watermark still advanced cleanly to 1600.
    stats_wm = json.loads(get_state(db, STATE_STATS_WM))
    assert stats_wm["book1"] == pytest.approx(1600.0)

    # Poll 3: unchanged poll credits zero.
    r3 = poll_sessions(db)
    assert r3["absorbed_seconds"] == pytest.approx(0.0)
    assert r3["pending_seconds"] == pytest.approx(600.0)


def test_multi_episode_podcast_reconciles_against_item_stats(db, monkeypatch):
    t0 = 1_700_000_000_000.0
    api = _mock_abs_api(
        monkeypatch,
        sessions=[
            _sess("sp1", "pod1", 500.0, episode_id="ep1", title="JP Pod Ep 1", media_type="podcast", updated_at_ms=t0),
            _sess("sp2", "pod1", 500.0, episode_id="ep2", title="JP Pod Ep 2", media_type="podcast", updated_at_ms=t0),
        ],
        progress=[
            _prog("pod1", 500.0, t0, episode_id="ep1", media_type="podcast"),
            _prog("pod1", 0.0, t0, episode_id="ep2", media_type="podcast"),
        ],
        stats={"items": {"pod1": _stats_item("JP Pod", 1000.0)}},
    )
    poll_sessions(db)

    # Advance ep1 by +6m (360s) and ep2 by +4m (240s), and item-level stats by +10m (600s).
    t1 = t0 + 600_000.0
    api["sessions"] = [
        _sess("sp1", "pod1", 860.0, episode_id="ep1", title="JP Pod Ep 1", media_type="podcast", updated_at_ms=t1),
        _sess("sp2", "pod1", 740.0, episode_id="ep2", title="JP Pod Ep 2", media_type="podcast", updated_at_ms=t1),
    ]
    api["progress"] = [
        _prog("pod1", 860.0, t1, episode_id="ep1", media_type="podcast"),
        _prog("pod1", 240.0, t1, episode_id="ep2", media_type="podcast"),
    ]
    api["stats"] = {"items": {"pod1": _stats_item("JP Pod", 1600.0)}}

    r2 = poll_sessions(db)
    assert r2["progress_absorbed_seconds"] == pytest.approx(600.0)
    assert r2["stats_absorbed_seconds"] == pytest.approx(0.0)
    assert r2["absorbed_seconds"] == pytest.approx(600.0)
    assert r2["pending_seconds"] == pytest.approx(600.0)
    preview = build_preview(db, refresh=False)
    by_key = {e["key"]: e["pending_seconds"] for e in preview["entries"]}
    assert by_key == {"pod1:ep1": pytest.approx(360.0), "pod1:ep2": pytest.approx(240.0)}


def test_stats_only_advance_and_partial_residual(db, monkeypatch):
    t0 = 1_700_000_000_000.0
    api = _mock_abs_api(
        monkeypatch,
        sessions=[_sess("s1", "book1", 1000.0, title="Book One", updated_at_ms=t0)],
        progress=[_prog("book1", 1000.0, t0)],
        stats={"items": {"book1": _stats_item("Book One", 1000.0)}},
    )
    poll_sessions(db)

    # Playhead unchanged, timeListening advances +8m (480s) → credits full 8m.
    t1 = t0 + 480_000.0
    api["stats"] = {"items": {"book1": _stats_item("Book One", 1480.0)}}
    r2 = poll_sessions(db)
    assert r2["progress_absorbed_seconds"] == pytest.approx(0.0)
    assert r2["stats_absorbed_seconds"] == pytest.approx(480.0)
    assert r2["pending_seconds"] == pytest.approx(480.0)

    # Next poll: playhead moves +4m (240s), stats moves +10m (600s) (e.g. re-listen)
    # → progress credits 240s, stats credits positive residual 360s = 600s total.
    t2 = t1 + 600_000.0
    api["progress"] = [_prog("book1", 1240.0, t2)]
    api["stats"] = {"items": {"book1": _stats_item("Book One", 2080.0)}}
    r3 = poll_sessions(db)
    assert r3["progress_absorbed_seconds"] == pytest.approx(240.0)
    assert r3["stats_absorbed_seconds"] == pytest.approx(360.0)
    assert r3["absorbed_seconds"] == pytest.approx(600.0)
    assert r3["pending_seconds"] == pytest.approx(1080.0)


def test_use_position_false_credits_full_stats_delta(db, monkeypatch):
    get_settings().yaml_config.audiobookshelf.use_position = False
    get_settings().yaml_config.audiobookshelf.use_listening_stats = True
    t0 = 1_700_000_000_000.0
    api = _mock_abs_api(
        monkeypatch,
        sessions=[],
        progress=[_prog("book1", 1000.0, t0)],
        stats={"items": {"book1": _stats_item("Book One", 1000.0)}},
    )
    poll_sessions(db)

    t1 = t0 + 600_000.0
    api["progress"] = [_prog("book1", 1600.0, t1)]
    api["stats"] = {"items": {"book1": _stats_item("Book One", 1600.0)}}
    r2 = poll_sessions(db)
    assert r2["progress_absorbed_seconds"] == pytest.approx(0.0)
    assert r2["stats_absorbed_seconds"] == pytest.approx(600.0)
    assert r2["pending_seconds"] == pytest.approx(600.0)


def test_use_listening_stats_false_credits_progress_deltas(db, monkeypatch):
    get_settings().yaml_config.audiobookshelf.use_position = True
    get_settings().yaml_config.audiobookshelf.use_listening_stats = False
    t0 = 1_700_000_000_000.0
    api = _mock_abs_api(
        monkeypatch,
        sessions=[],
        progress=[_prog("book1", 1000.0, t0)],
        stats={"items": {"book1": _stats_item("Book One", 1000.0)}},
    )
    poll_sessions(db)

    t1 = t0 + 600_000.0
    api["progress"] = [_prog("book1", 1600.0, t1)]
    api["stats"] = {"items": {"book1": _stats_item("Book One", 1600.0)}}
    r2 = poll_sessions(db)
    assert r2["progress_absorbed_seconds"] == pytest.approx(600.0)
    assert r2["stats_absorbed_seconds"] == pytest.approx(0.0)
    assert r2["pending_seconds"] == pytest.approx(600.0)


def test_legacy_state_upgrade_without_stats_wm_no_replay(db):
    """Upgrading from pre-STATE_STATS_WM state uses item_credited minus poll progress."""
    set_state(db, STATE_ITEM_CREDITED, json.dumps({"book1": 3000.0}))
    set_state(db, STATE_PROGRESS_WM, json.dumps({"book1": {"currentTime": 3000.0, "lastUpdate": 1_700_000_000_000.0}}))

    prog = _absorb_progress(
        db,
        [_prog("book1", 3600.0, 1_700_000_600_000.0)],
        bootstrap=False,
        persist=True,
    )
    assert prog["progress_credited_by_item"]["book1"] == pytest.approx(600.0)

    stats = _absorb_listening_stats(
        db,
        {"items": {"book1": _stats_item("Book One", 3600.0)}},
        item_credited=prog["item_credited"],
        progress_credited_by_item=prog["progress_credited_by_item"],
        bootstrap=False,
        persist=True,
    )
    assert stats["absorbed_seconds"] == pytest.approx(0.0)
    assert json.loads(get_state(db, STATE_STATS_WM))["book1"] == pytest.approx(3600.0)


# ── 2. Pending bucket discard + POST /api/abs/discard ────────────────────────


def test_discard_pending_single_and_watermark_persistence(db, monkeypatch):
    t0 = 1_700_000_000_000.0
    api = _mock_abs_api(
        monkeypatch,
        sessions=[
            _sess("s1", "book1", 100.0, title="Book One", updated_at_ms=t0),
            _sess("s2", "book2", 200.0, title="Book Two", updated_at_ms=t0),
        ],
        progress=[
            _prog("book1", 100.0, t0),
            _prog("book2", 200.0, t0),
        ],
        stats={
            "items": {
                "book1": _stats_item("Book One", 100.0),
                "book2": _stats_item("Book Two", 200.0),
            }
        },
    )
    poll_sessions(db)

    # Both books advance +15m (900s) and +10m (600s).
    t1 = t0 + 900_000.0
    api["sessions"] = [
        _sess("s1", "book1", 1000.0, title="Book One", updated_at_ms=t1),
        _sess("s2", "book2", 800.0, title="Book Two", updated_at_ms=t1),
    ]
    api["progress"] = [
        _prog("book1", 1000.0, t1),
        _prog("book2", 800.0, t1),
    ]
    api["stats"] = {
        "items": {
            "book1": _stats_item("Book One", 1000.0),
            "book2": _stats_item("Book Two", 800.0),
        }
    }
    poll_sessions(db)
    assert build_preview(db, refresh=False)["total_pending_minutes"] == pytest.approx(25.0)

    # Discard only book1.
    res = discard_pending(db, keys=["book1"])
    assert res["ok"] is True
    assert res["discarded_count"] == 1
    assert res["discarded"][0]["key"] == "book1"
    assert res["discarded"][0]["discarded_minutes"] == pytest.approx(15.0)

    # book2 remains untouched.
    prev = build_preview(db, refresh=False)
    assert [e["key"] for e in prev["entries"]] == ["book2"]
    assert prev["total_pending_minutes"] == pytest.approx(10.0)

    # Subsequent poll with SAME ABS data must NOT re-credit book1.
    r_same = poll_sessions(db)
    assert r_same["absorbed_seconds"] == pytest.approx(0.0)
    prev_after = build_preview(db, refresh=False)
    assert [e["key"] for e in prev_after["entries"]] == ["book2"]

    # New listening on book1 (+5m = 300s) credits ONLY the new 5m, not the discarded 15m.
    t2 = t1 + 300_000.0
    api["sessions"][0] = _sess("s1", "book1", 1300.0, title="Book One", updated_at_ms=t2)
    api["progress"][0] = _prog("book1", 1300.0, t2)
    api["stats"]["items"]["book1"] = _stats_item("Book One", 1300.0)
    r_new = poll_sessions(db)
    assert r_new["absorbed_seconds"] == pytest.approx(300.0)
    by_key = {e["key"]: e["pending_minutes"] for e in build_preview(db, refresh=False)["entries"]}
    assert by_key["book1"] == pytest.approx(5.0)
    assert by_key["book2"] == pytest.approx(10.0)

    # Discard all (keys=None).
    res_all = discard_pending(db, keys=None)
    assert res_all["discarded_count"] == 2
    assert build_preview(db, refresh=False)["entries"] == []
    assert poll_sessions(db)["absorbed_seconds"] == pytest.approx(0.0)


def test_api_abs_discard_endpoint(db):
    set_state(db, STATE_BOOTSTRAPPED, "true")
    _absorb_sessions(db, [_sess("s1", "book1", 0.0, title="Book One")], bootstrap=True)
    _absorb_sessions(db, [_sess("s2", "book2", 0.0, title="Book Two")], bootstrap=True)
    _absorb_sessions(
        db,
        [
            _sess("s1", "book1", 600.0, title="Book One"),
            _sess("s2", "book2", 300.0, title="Book Two"),
        ],
        bootstrap=False,
    )

    test_app = FastAPI()
    test_app.include_router(integrations_router, prefix="/api")

    def _override_db():
        yield db

    test_app.dependency_overrides[get_db] = _override_db
    client = TestClient(test_app)

    # Invalid keys type → 400
    bad = client.post("/api/abs/discard", json={"keys": "book1"})
    assert bad.status_code == 400

    # Single key via {key: "..."}
    r1 = client.post("/api/abs/discard", json={"key": "book1"})
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["ok"] is True
    assert len(body1["discarded"]) == 1
    assert body1["discarded"][0]["key"] == "book1"
    assert [e["key"] for e in body1["preview"]["entries"]] == ["book2"]

    # Discard remaining via {} (all)
    r2 = client.post("/api/abs/discard", json={})
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["ok"] is True
    assert len(body2["discarded"]) == 1
    assert body2["discarded"][0]["key"] == "book2"
    assert body2["preview"]["entries"] == []


# ── 3. Honor tadoku_default / resolve_tadoku_mode() on submit ────────────────


def _seed_pending_book(db, item_id: str = "li1", title: str = "Hon A", seconds: float = 600.0) -> None:
    set_state(db, STATE_BOOTSTRAPPED, "true")
    _absorb_sessions(db, [_sess(f"s-{item_id}", item_id, 0.0, title=title)], bootstrap=True)
    _absorb_sessions(db, [_sess(f"s-{item_id}", item_id, seconds, title=title)], bootstrap=False)


def test_submit_pending_honors_tadoku_default_pending(db):
    get_settings().yaml_config.audiobookshelf.tadoku_default = "pending"
    _seed_pending_book(db, "li_pend", "Pending Book", 600.0)

    res = submit_pending(db)
    assert res["created_count"] == 1
    assert res["submitted"] is None
    log = db.query(LogEntry).filter(LogEntry.source == "audiobookshelf").one()
    assert log.tadoku_mode == "pending"
    assert log.tadoku_status == "pending"


def test_submit_pending_honors_tadoku_default_never(db):
    get_settings().yaml_config.audiobookshelf.tadoku_default = "never"
    _seed_pending_book(db, "li_never", "Never Book", 600.0)

    res = submit_pending(db)
    assert res["created_count"] == 1
    assert res["submitted"] is None
    log = db.query(LogEntry).filter(LogEntry.source == "audiobookshelf").one()
    assert log.tadoku_mode == "never"
    assert log.tadoku_status == "skipped"

    # Even explicit submit_to_tadoku=True must NEVER push a mode=never log.
    _seed_pending_book(db, "li_never2", "Never Book Beta", 600.0)
    res2 = submit_pending(db, submit_to_tadoku=True)
    assert res2["created_count"] == 1
    assert res2["submitted"] is None
    log2 = db.get(LogEntry, res2["created"][0]["id"])
    assert log2 is not None
    assert log2.tadoku_mode == "never"
    assert log2.tadoku_status == "skipped"


def test_submit_pending_honors_tadoku_default_auto_and_auto_submit_flag(db):
    settings = get_settings()
    settings.yaml_config.audiobookshelf.tadoku_default = "auto"
    settings.yaml_config.tadoku.auto_submit_on_approve = True
    _seed_pending_book(db, "li_auto1", "Auto Book Alpha", 600.0)

    res1 = submit_pending(db)
    assert res1["created_count"] == 1
    assert res1["submitted"] is not None
    assert res1["submitted"]["pushed"] == 1
    log1 = db.get(LogEntry, res1["created"][0]["id"])
    assert log1 is not None
    assert log1.tadoku_mode == "auto"
    assert log1.tadoku_status == "pushed"

    # When auto_submit_on_approve=False, auto logs stay ready for scheduler.
    settings.yaml_config.tadoku.auto_submit_on_approve = False
    _seed_pending_book(db, "li_auto2", "Auto Book Beta", 600.0)
    res2 = submit_pending(db)
    assert res2["created_count"] == 1
    assert res2["submitted"] is None
    log2 = db.get(LogEntry, res2["created"][0]["id"])
    assert log2 is not None
    assert log2.tadoku_mode == "auto"
    assert log2.tadoku_status == "ready"


def test_submit_pending_honors_catalog_override_over_tadoku_default(db):
    settings = get_settings()
    settings.yaml_config.audiobookshelf.tadoku_default = "auto"
    settings.yaml_config.tadoku.auto_submit_on_approve = True

    sk_never = _series_key_for("Catalog Never Book", "li_cat1")
    db.add(
        CatalogItem(
            series_key=sk_never,
            display_title="Catalog Never Book",
            content_type="audiobook",
            tadoku_override="never",
        )
    )
    db.commit()
    _seed_pending_book(db, "li_cat1", "Catalog Never Book", 600.0)

    res1 = submit_pending(db)
    assert res1["created_count"] == 1
    assert res1["submitted"] is None
    log1 = db.query(LogEntry).filter(LogEntry.series_key == sk_never).one()
    assert log1.tadoku_mode == "never"
    assert log1.tadoku_status == "skipped"

    # Reverse: tadoku_default=pending overridden by CatalogItem.tadoku_override=auto.
    settings.yaml_config.audiobookshelf.tadoku_default = "pending"
    sk_auto = _series_key_for("Catalog Auto Book", "li_cat2")
    db.add(
        CatalogItem(
            series_key=sk_auto,
            display_title="Catalog Auto Book",
            content_type="audiobook",
            tadoku_override="auto",
        )
    )
    db.commit()
    _seed_pending_book(db, "li_cat2", "Catalog Auto Book", 600.0)

    res2 = submit_pending(db)
    assert res2["created_count"] == 1
    assert res2["submitted"] is not None
    assert res2["submitted"]["pushed"] == 1
    log2 = db.query(LogEntry).filter(LogEntry.series_key == sk_auto).one()
    assert log2.tadoku_mode == "auto"
    assert log2.tadoku_status == "pushed"


def test_submit_pending_explicit_submit_to_tadoku_pushes_pending(db):
    get_settings().yaml_config.audiobookshelf.tadoku_default = "pending"
    get_settings().yaml_config.tadoku.auto_submit_on_approve = True
    _seed_pending_book(db, "li_exp", "Explicit Push Book", 600.0)

    res = submit_pending(db, submit_to_tadoku=True)
    assert res["created_count"] == 1
    assert res["submitted"] is not None
    assert res["submitted"]["pushed"] == 1
    log = db.query(LogEntry).filter(LogEntry.title == "Explicit Push Book").one()
    assert log.tadoku_status == "pushed"


# ── 4. Resilient daily dump window ───────────────────────────────────────────


def test_daily_dump_recovers_after_05_and_runs_once_per_local_day(db, monkeypatch):
    monkeypatch.setattr(abs_mod, "poll_sessions", lambda _db: {"ok": True, "skipped": True})
    set_prefs(db, min_submit_minutes=1.0, auto_log_at_time_enabled=True, auto_log_at_hour=4)
    _seed_pending_book(db, "li_d1", "Daily Book 1", 600.0)

    tz = ZoneInfo("America/Los_Angeles")
    fake_now = {"dt": datetime(2026, 12, 14, 3, 55, tzinfo=tz)}

    class _FakeDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            dt = fake_now["dt"]
            return dt.astimezone(tz) if tz is not None else dt.replace(tzinfo=None)

    monkeypatch.setattr(abs_mod, "datetime", _FakeDateTime)

    # Before target hour (03:55 < 04:00) → skipped.
    r_before = process_daily_time_export(db)
    assert r_before["skipped"] is True
    assert r_before["reason"] == "before_hour"
    assert db.query(LogEntry).filter(LogEntry.source == "audiobookshelf").count() == 0

    # Past old :05 window (04:25) → runs and submits!
    fake_now["dt"] = datetime(2026, 12, 14, 4, 25, tzinfo=tz)
    r_catchup = process_daily_time_export(db)
    assert r_catchup.get("skipped") is not True
    assert r_catchup["daily"] is True
    assert r_catchup["created_count"] == 1
    assert get_state(db, STATE_LAST_DAILY) == "2026-12-14"

    # Same local day later (11:40) → skipped (already_ran_today), even with new pending.
    _seed_pending_book(db, "li_d2", "Daily Book 2", 600.0)
    fake_now["dt"] = datetime(2026, 12, 14, 11, 40, tzinfo=tz)
    r_again = process_daily_time_export(db)
    assert r_again["skipped"] is True
    assert r_again["reason"] == "already_ran_today"

    # Next local day at 09:30 (well past 04:05) → runs once for the new day!
    fake_now["dt"] = datetime(2026, 12, 15, 9, 30, tzinfo=tz)
    r_next = process_daily_time_export(db)
    assert r_next.get("skipped") is not True
    assert r_next["daily"] is True
    assert r_next["created_count"] == 1
    assert get_state(db, STATE_LAST_DAILY) == "2026-12-15"


# ── 5. Queue UI ABS Discard button wiring ────────────────────────────────────


def test_daily_dump_does_not_mark_done_when_poll_fails_and_pending_empty(db, monkeypatch):
    set_prefs(db, min_submit_minutes=1.0, auto_log_at_time_enabled=True, auto_log_at_hour=4)
    tz = ZoneInfo("America/Los_Angeles")
    fake_now = {"dt": datetime(2026, 12, 14, 5, 10, tzinfo=tz)}

    class _FakeDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            dt = fake_now["dt"]
            return dt.astimezone(tz) if tz is not None else dt.replace(tzinfo=None)

    monkeypatch.setattr(abs_mod, "datetime", _FakeDateTime)

    # ABS unreachable while pending is empty → must NOT set STATE_LAST_DAILY.
    monkeypatch.setattr(
        abs_mod,
        "poll_sessions",
        lambda _db: {"ok": False, "error": "ABS connection refused"},
    )
    r_fail = process_daily_time_export(db)
    assert r_fail["ok"] is False
    assert r_fail["skipped"] is True
    assert r_fail["reason"] == "poll_failed"
    assert (get_state(db, STATE_LAST_DAILY) or "") == ""

    # ABS comes back online later the same day with pending listening → catch-up succeeds.
    def _recover_poll(_db):
        _seed_pending_book(_db, "li_rec", "Recovered Book", 600.0)
        return {"ok": True, "absorbed_seconds": 600.0}

    monkeypatch.setattr(abs_mod, "poll_sessions", _recover_poll)
    fake_now["dt"] = datetime(2026, 12, 14, 7, 30, tzinfo=tz)
    r_ok = process_daily_time_export(db)
    assert r_ok.get("skipped") is not True
    assert r_ok["created_count"] == 1
    assert get_state(db, STATE_LAST_DAILY) == "2026-12-14"


def test_queue_ui_wires_abs_discard_button():
    assert "abs-row-discard" in QUEUE_JS
    assert "data-discard-key" in QUEUE_JS
    assert "absDiscardPending" in QUEUE_JS
    assert "/api/abs/discard" in QUEUE_JS
    assert "armButtonConfirm(btn, 'Confirm?')" in QUEUE_JS
    # loadAbsPanel re-checks queueInteractionActive(fold) after async fetch
    abs_fn_start = QUEUE_JS.index("async function loadAbsPanel(")
    abs_fn_end = QUEUE_JS.index("async function absLogToTadoku(")
    abs_fn = QUEUE_JS[abs_fn_start:abs_fn_end]
    preview_fetch_idx = abs_fn.index("/api/abs/preview?refresh=true")
    assert "if(bg && queueInteractionActive(fold)) return;" in abs_fn[preview_fetch_idx:]
