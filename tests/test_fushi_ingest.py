import json
import os
from types import SimpleNamespace
from unittest.mock import Mock

from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.models import LogEntry
from app.db.session import get_engine
from app.ingest.fushi import (choose_position, ingest_position, ingest_segments,
                              fushi_status, publish_mokuro, poll_fushi, DriveState)
from app.ingest.mokuro import poll_mokuro
from app.sheets.state import get_state

ITEM = {"bookKey": "book", "pages": 100, "series": "Example", "volume": "Vol 01"}


def db_session():
    return sessionmaker(bind=get_engine())()


def test_newer_rewind_and_equal_timestamp_conflict():
    rec = {"progress": 4, "lastProgressUpdate": 20}
    assert choose_position(rec, None, {"updatedAtMs": 10, "sectionIndex": 90}, 100) == (20, 4, "mokuro")
    assert choose_position(rec, None, {"updatedAtMs": 20, "sectionIndex": 90}, 100) == (20, 4, "mokuro")
    assert choose_position(rec, [30, 8, 0, "device"], None, 100) == (30, 8, "mokuro")


def test_mirror_replay_completion_and_reread(client):
    with db_session() as db:
        assert ingest_position(db, "uuid", ITEM, (1, 60, "mokuro")) == "baseline"
        ingest_position(db, "uuid", ITEM, (2, 70, "fushi"))
        ingest_position(db, "uuid", ITEM, (2, 70, "mokuro"))
        ingest_position(db, "uuid", ITEM, (3, 100, "fushi"))
        ingest_position(db, "uuid", ITEM, (4, 1, "mokuro"))
        ingest_position(db, "uuid", ITEM, (5, 70, "fushi"))
        ingest_position(db, "uuid", ITEM, (5, 70, "fushi"))
        rows = db.query(LogEntry).all()
        assert [row.amount for row in rows] == [10, 30, 69]
        assert all(row.tadoku_status == "pending" and row.unit == "comic_pages" for row in rows)


def test_crash_after_log_before_cursor_is_idempotent(client, monkeypatch):
    import app.ingest.fushi as module
    with db_session() as db:
        ingest_position(db, "uuid", ITEM, (1, 10, "mokuro"))
        real = module.set_state
        monkeypatch.setattr(module, "set_state", Mock(side_effect=RuntimeError("crash")))
        try:
            ingest_position(db, "uuid", ITEM, (2, 20, "fushi"))
        except RuntimeError:
            pass
        monkeypatch.setattr(module, "set_state", real)
        ingest_position(db, "uuid", ITEM, (2, 20, "fushi"))
        assert db.query(LogEntry).count() == 1
        assert json.loads(get_state(db, "manga:cursor:uuid"))["page"] == 20


def test_segments_are_absolute_filtered_and_deleted(client):
    record = dict(uid="s", mediaKind="book", mediaKey="book", format="manga",
                  durationMs=10, pages=2, chars=3, startAt=1, endAt=2, hour=0, dateKey="2026-01-01", updatedAt=2)
    with db_session() as db:
        ingest_segments(db, {"version": 1, "studySegments": [record, {**record, "uid": "video", "format": "video"}]}, {"uuid": ITEM})
        ingest_segments(db, {"version": 1, "studySegments": [{**record, "durationMs": 20, "updatedAt": 3}]}, {"uuid": ITEM})
        ingest_segments(db, {"version": 1, "studySegments": [{**record, "durationMs": 20, "updatedAt": 3}]}, {"uuid": ITEM})
        assert fushi_status(db)["activity_since_baseline"]["durationMs"] == 10
        assert db.query(LogEntry).count() == 0
        ingest_segments(db, {"version": 1, "studySegmentTombstones": [{"profileName": "", "mediaKind": "book", "mediaKey": "book", "deletedAt": 4}]}, {"uuid": ITEM})
        ingest_segments(db, {"version": 1, "studySegments": [record]}, {"uuid": ITEM})
        assert json.loads(get_state(db, "fushi:segments")) == {}


def test_managed_mokuro_cannot_fall_back_or_expand_completed(client, tmp_path):
    cfg = get_settings().yaml_config
    cfg.fushi.enabled = cfg.mokuro.enabled = True
    path = tmp_path / "mapping.json"
    path.write_text(json.dumps({"uuid": ITEM}))
    cfg.fushi.mapping_file = str(path)
    with db_session() as db:
        result = poll_mokuro(db, snapshot={"uuid": {"progress": 100, "completed": True}})
        assert result.ok and db.query(LogEntry).count() == 0
        path.unlink()
        result = poll_mokuro(db, snapshot={"uuid": {"progress": 100, "completed": True}})
        assert not result.ok and db.query(LogEntry).count() == 0


def test_dry_run_no_baseline_no_log(client):
    with db_session() as db:
        ingest_position(db, "uuid", ITEM, (1, 80, "fushi"), dry_run=True)
        ingest_segments(db, {"version": 1, "studySegments": []}, {"uuid": ITEM}, dry_run=True)
        assert not get_state(db, "manga:cursor:uuid")
        assert not get_state(db, "fushi:segment_baseline")


def test_publish_preserves_settings_stats_newer_and_deleted(monkeypatch):
    monkeypatch.setattr("app.ingest.fushi.time.time", lambda: 0)
    cfg = get_settings().yaml_config.fushi
    cfg.volume_data_file_id, cfg.positions_file_id = "volumes", "positions"
    volumes = {"a": {"progress": 2, "lastProgressUpdate": 1, "chars": 99, "settings": {"x": 1}},
               "b": {"progress": 50, "lastProgressUpdate": 9},
               "finished": {"progress": 100, "lastProgressUpdate": 1, "completed": True, "completedAt": "2025-01-01T00:00:00Z"},
               "gone": {"deletedOn": "date"}}
    positions = {"version": 1, "positions": {"a": [1, 2, 99, "device"]}}
    store = Mock()
    store.merge.side_effect = lambda fid, change: change(volumes if fid == "volumes" else positions)
    publish_mokuro(store, cfg, {k: (5, 10, "fushi", 100) for k in ["a", "b", "gone"]})
    publish_mokuro(store, cfg, {"finished": (6, 100, "fushi", 100)})
    assert volumes["a"]["progress"] == 10 and volumes["a"]["chars"] == 99
    assert volumes["a"]["settings"] == {"x": 1}
    assert volumes["b"]["progress"] == 50
    assert volumes["finished"]["completedAt"] == "2025-01-01T00:00:00Z"
    assert positions["positions"]["a"] == [5, 10, 99, "fushi-bridge"]


def test_conditional_drive_write_retries_and_remerges(monkeypatch):
    import httpx
    import app.ingest.fushi as module
    real_client = httpx.Client
    value = {"progress": 1, "setting": "preserve"}
    writes = []
    version = [1]

    def respond(request):
        if request.method == "GET" and "/v2/" in request.url.path:
            return httpx.Response(200, json={"etag": f'"{version[0]}"'})
        if request.method == "GET":
            return httpx.Response(200, json=value.copy())
        writes.append(json.loads(request.content))
        if len(writes) == 1:
            version[0] += 1
            value["setting"] = "concurrent reader setting"
            return httpx.Response(412)
        assert request.headers["If-Match"] == '"2"'
        value.update(json.loads(request.content))
        return httpx.Response(200, json={})

    monkeypatch.setattr(module.httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(respond)))
    store = DriveState(Mock(_headers=lambda: {}))
    def change(data):
        data["progress"] = 20
        return True
    store.merge("file", change)
    assert len(writes) == 2 and value == {"progress": 20, "setting": "concurrent reader setting"}


def test_no_fallback_when_nas_unavailable(client, tmp_path):
    cfg = get_settings().yaml_config.fushi
    cfg.enabled = True
    path = tmp_path / "mapping.json"
    path.write_text(json.dumps({"uuid": ITEM}))
    cfg.mapping_file = str(path)
    with db_session() as db:
        result = poll_fushi(db, client=Mock(), drive=Mock(_headers=Mock(side_effect=RuntimeError("offline"))))
        assert not result.ok
        assert db.query(LogEntry).count() == 0
        assert not get_state(db, "manga:cursor:uuid")


def test_profile_scoped_tombstone_uses_start_not_update_time(client):
    base = dict(uid="s", mediaKind="book", mediaKey="book", profileName="one", format="manga",
                durationMs=10, pages=2, chars=3, startAt=10, endAt=20,
                hour=0, dateKey="2026-01-01", updatedAt=100)
    other = {**base, "uid": "other", "profileName": "two"}
    with db_session() as db:
        ingest_segments(db, {"version": 1, "studySegments": [base, other]}, {"uuid": ITEM})
        # Even a newly corrected old session is deleted; another profile survives.
        ingest_segments(db, {"version": 1, "studySegmentTombstones": [
            {"profileName": "one", "mediaKind": "book", "mediaKey": "book", "deletedAt": 50}
        ]}, {"uuid": ITEM})
        ingest_segments(db, {"version": 1, "studySegments": [{**base, "updatedAt": 200}]}, {"uuid": ITEM})
        assert set(json.loads(get_state(db, "fushi:segments"))) == {"other"}


def test_certificate_mismatch_never_opens_token_file(monkeypatch):
    from app.ingest.fushi import FushiClient
    connection = Mock()
    connection.sock.getpeercert.return_value = b"wrong-certificate"
    monkeypatch.setattr("app.ingest.fushi.http.client.HTTPSConnection", Mock(return_value=connection))
    token = Mock(side_effect=AssertionError("credential must not be read"))
    monkeypatch.setattr("app.ingest.fushi.read_token", token)
    import pytest
    with pytest.raises(ValueError, match="pin mismatch"):
        FushiClient(SimpleNamespace(url="https://example.test", certificate_sha256="0" * 64,
                                    token_file="/private/token")).progress()
    token.assert_not_called()
    connection.request.assert_not_called()


def test_oversized_host_response_is_rejected(monkeypatch):
    import hashlib
    import pytest
    from app.ingest.fushi import FushiClient, MAX_RESPONSE
    connection = Mock()
    connection.sock.getpeercert.return_value = b"certificate"
    response = connection.getresponse.return_value
    response.status = 200
    response.read.return_value = b"x" * (MAX_RESPONSE + 1)
    monkeypatch.setattr("app.ingest.fushi.http.client.HTTPSConnection", Mock(return_value=connection))
    monkeypatch.setattr("app.ingest.fushi.read_token", lambda _: "test-token")
    with pytest.raises(ValueError, match="Oversized"):
        FushiClient(SimpleNamespace(url="https://example.test", token_file="/private/token",
                                    certificate_sha256=hashlib.sha256(b"certificate").hexdigest())).progress()
    response.read.assert_called_once_with(MAX_RESPONSE + 1)


def test_token_file_checks_permissions_links_and_type(tmp_path):
    import pytest
    from app.ingest.fushi import read_token
    if os.name != "posix":
        pytest.skip("POSIX credential protection runs on the Mac/Linux host")
    # Use a private /tmp child: host pytest ancestors may be group-writable.
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory(prefix="fushi-token-check-") as directory:
        token = Path(directory) / "token"
        token.write_text("test-token")
        token.chmod(0o600)
        assert read_token(token) == "test-token"
        token.chmod(0o644)
        with pytest.raises(ValueError):
            read_token(token)
        token.chmod(0o600)
        link = Path(directory) / "link"
        link.symlink_to(token)
        with pytest.raises(OSError):
            read_token(link)
        link.unlink()
        os.link(token, link)
        with pytest.raises(ValueError):
            read_token(token)
