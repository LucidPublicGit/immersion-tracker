from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
from pathlib import Path

from sqlalchemy import text

from app.core.config import reload_settings
from app.db import session as db_session
from app.db.models import LogEntry
from app.workers import scheduler


def test_file_backed_sqlite_pragmas(tmp_path, monkeypatch):
    db_path = tmp_path / "wal_check.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    reload_settings()
    db_session.reset_engine()
    try:
        db_session.init_db()
        engine = db_session.get_engine()
        with engine.connect() as conn:
            foreign_keys = conn.execute(text("PRAGMA foreign_keys")).scalar()
            journal_mode = conn.execute(text("PRAGMA journal_mode")).scalar()
            busy_timeout = conn.execute(text("PRAGMA busy_timeout")).scalar()
            synchronous = conn.execute(text("PRAGMA synchronous")).scalar()

        assert foreign_keys == 1
        assert str(journal_mode).lower() == "wal"
        assert busy_timeout == 5000
        # SQLite PRAGMA synchronous: 0=OFF, 1=NORMAL, 2=FULL, 3=EXTRA
        assert synchronous == 1
    finally:
        db_session.reset_engine()


def test_in_memory_sqlite_pragmas(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    reload_settings()
    db_session.reset_engine()
    try:
        db_session.init_db()
        engine = db_session.get_engine()
        with engine.connect() as conn:
            foreign_keys = conn.execute(text("PRAGMA foreign_keys")).scalar()
            journal_mode = conn.execute(text("PRAGMA journal_mode")).scalar()
            busy_timeout = conn.execute(text("PRAGMA busy_timeout")).scalar()
            synchronous = conn.execute(text("PRAGMA synchronous")).scalar()

        assert foreign_keys == 1
        assert str(journal_mode).lower() == "memory"
        assert busy_timeout == 5000
        assert synchronous == 1
    finally:
        db_session.reset_engine()


def test_scheduler_reuses_session_local_and_handles_engine_reset(tmp_path, monkeypatch):
    db1 = tmp_path / "sched1.db"
    db2 = tmp_path / "sched2.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db1.as_posix()}")
    reload_settings()
    db_session.reset_engine()
    try:
        db_session.init_db()
        s1 = scheduler._db_session()
        factory1 = db_session._SessionLocal
        s1.close()

        s2 = scheduler._db_session()
        factory2 = db_session._SessionLocal
        s2.close()

        assert factory1 is not None
        assert factory1 is factory2

        # Changing engine via reset_engine() re-initializes _SessionLocal cleanly
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db2.as_posix()}")
        reload_settings()
        db_session.reset_engine()
        db_session.init_db()

        s3 = scheduler._db_session()
        factory3 = db_session._SessionLocal
        s3.close()

        assert factory3 is not None
        assert factory3 is not factory1
        assert factory3.kw.get("bind") is db_session.get_engine()
    finally:
        db_session.reset_engine()


def test_config_path_uses_settings_example_yaml():
    cfg_path = Path(os.environ["CONFIG_PATH"])
    assert cfg_path.name == "settings.example.yaml"
    assert cfg_path.exists()


def test_wal_sqlite_multithreaded_read_write_contention(tmp_path, monkeypatch):
    """4 writer threads + 4 reader threads on file-backed WAL SQLite complete with zero lock errors."""
    db_path = tmp_path / "concurrent_wal.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    reload_settings()
    db_session.reset_engine()
    try:
        db_session.init_db()

        num_writers = 4
        rows_per_writer = 20
        num_readers = 4
        reads_per_reader = 25

        def _writer(worker_id: int) -> int:
            base_ts = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)
            for idx in range(rows_per_writer):
                db = db_session.create_session()
                try:
                    db.add(
                        LogEntry(
                            timestamp=base_ts,
                            content_type="anime",
                            title=f"Worker {worker_id} Entry {idx}",
                            source="manual",
                            amount=10.0,
                            unit="minutes",
                            language="ja",
                            activity="listening",
                            tadoku_mode="pending",
                            tadoku_status="pending",
                        )
                    )
                    db.commit()
                finally:
                    db.close()
            return rows_per_writer

        def _reader(_worker_id: int) -> int:
            seen_max = 0
            for _ in range(reads_per_reader):
                db = db_session.create_session()
                try:
                    cnt = db.query(LogEntry).count()
                    if cnt > seen_max:
                        seen_max = cnt
                finally:
                    db.close()
            return seen_max

        with ThreadPoolExecutor(max_workers=num_writers + num_readers) as pool:
            writer_futs = [pool.submit(_writer, i) for i in range(num_writers)]
            reader_futs = [pool.submit(_reader, i) for i in range(num_readers)]
            written = [f.result() for f in writer_futs]
            read_counts = [f.result() for f in reader_futs]

        assert sum(written) == num_writers * rows_per_writer
        assert all(c >= 0 for c in read_counts)

        verify_db = db_session.create_session()
        try:
            assert verify_db.query(LogEntry).count() == num_writers * rows_per_writer
        finally:
            verify_db.close()
    finally:
        db_session.reset_engine()


def test_job_process_auto_tadoku_extracts_errors_from_results(tmp_path, monkeypatch):
    """job_process_auto_tadoku extracts per-item error strings from process_ready()['results']."""
    db_path = tmp_path / "tadoku_job_err.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    reload_settings()
    db_session.reset_engine()
    try:
        db_session.init_db()

        def fake_process_ready(_db):
            return {
                "pushed": 0,
                "failed": 2,
                "promoted_auto": 0,
                "results": [
                    {"log_id": 1, "ok": False, "error": "HTTP 401 session cookie expired"},
                    {"log_id": 2, "ok": False, "error": "upstream timeout"},
                ],
            }

        alerts: list[tuple[str, str, str]] = []

        def fake_alert(_db, source, title, message, **_kwargs):
            alerts.append((source, title, message))

        monkeypatch.setattr(scheduler, "process_ready", fake_process_ready)
        monkeypatch.setattr(scheduler, "_alert_ops_failure", fake_alert)

        scheduler.job_process_auto_tadoku()

        sources = [a[0] for a in alerts]
        assert "tadoku_auth" in sources
        assert "tadoku_submit" in sources
        for _src, _title, msg in alerts:
            assert "401" in msg and "cookie expired" in msg
    finally:
        db_session.reset_engine()
