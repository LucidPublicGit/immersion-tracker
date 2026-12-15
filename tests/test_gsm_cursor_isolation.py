"""Tests for GSM per-game cursor isolation and resilient daily auto-dump."""

from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings, reload_settings
from app.db.models import LogEntry, TadokuStatus
from app.db.session import get_engine, init_db
from app.ingest import gsm as gsm_mod
from app.ingest.gsm import (
    GAME_CURSORS_KEY,
    LOCAL_CURSOR_KEY,
    PENDING_EXPORT_STATE_KEY,
    STATE_LAST_DAILY_LOG,
    TADOKU_CURSOR_KEY,
    build_preview,
    mark_game_synced,
    process_auto_export,
    process_daily_time_export,
    queue_from_preview,
    set_prefs,
    try_complete_pending_export,
    try_sync_cursor_to_gsm,
)
from app.main import app
from app.sheets.state import get_state, set_state


def _db():
    init_db()
    SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    return SessionLocal()


def _read_gsm_cursor(path: Path) -> float | None:
    con = sqlite3.connect(str(path))
    try:
        row = con.execute(
            "SELECT last_successful_export_at FROM stats_export_state WHERE format_key=?",
            (TADOKU_CURSOR_KEY,),
        ).fetchone()
        if not row or row[0] is None:
            return None
        return float(row[0])
    finally:
        con.close()


def _read_game_cursors(db) -> dict[str, float]:
    raw = (get_state(db, GAME_CURSORS_KEY) or "").strip()
    return json.loads(raw) if raw else {}


def _create_gsm_db(
    path: Path,
    *,
    cursor: float | None = 1000.0,
    games: list[tuple[str, str, str]] | None = None,
    lines: list[tuple[str, str, str, float, str, float]] | None = None,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    con.executescript(
        """
        CREATE TABLE game_lines (
            id TEXT PRIMARY KEY,
            game_name TEXT,
            line_text TEXT,
            timestamp REAL,
            game_id TEXT,
            created_at TEXT
        );
        CREATE TABLE games (
            id TEXT PRIMARY KEY,
            title_original TEXT,
            type TEXT
        );
        CREATE TABLE stats_export_state (
            format_key TEXT PRIMARY KEY,
            last_successful_export_at TEXT,
            created_at TEXT,
            updated_at TEXT
        );
        """
    )
    for gid, title, gtype in games or []:
        con.execute(
            "INSERT INTO games (id, title_original, type) VALUES (?,?,?)",
            (gid, title, gtype),
        )
    for lid, gname, text, ts, gid, ca in lines or []:
        con.execute(
            "INSERT INTO game_lines (id, game_name, line_text, timestamp, game_id, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (lid, gname, text, ts, gid, str(ca)),
        )
    if cursor is not None:
        con.execute(
            "INSERT INTO stats_export_state "
            "(format_key, last_successful_export_at, created_at, updated_at) "
            "VALUES (?,?,?,?)",
            (TADOKU_CURSOR_KEY, str(cursor), "1", "1"),
        )
    con.commit()
    con.close()
    return path


def _configure_gsm_env(tmp_path: Path, monkeypatch, *, cursor: float | None = 1000.0, games=None, lines=None) -> Path:
    path = _create_gsm_db(
        tmp_path / "gsm.db",
        cursor=cursor,
        games=games,
        lines=lines,
    )
    monkeypatch.setenv("GSM_DB_PATH", str(path))
    reload_settings()
    s = get_settings()
    s.yaml_config.gsm.enabled = True
    s.yaml_config.gsm.advance_cursor = True
    s.yaml_config.gsm.db_path = str(path)
    db = _db()
    try:
        set_state(db, LOCAL_CURSOR_KEY, "")
        set_state(db, GAME_CURSORS_KEY, "")
        set_state(db, PENDING_EXPORT_STATE_KEY, "")
        set_state(db, STATE_LAST_DAILY_LOG, "")
    finally:
        db.close()
    return path


@pytest.fixture(autouse=True)
def _cleanup_settings():
    yield
    reload_settings()


def test_auto_export_isolates_per_game_cursor_and_holds_global_watermark(tmp_path, monkeypatch):
    """
    Auto-exporting idle Game A (>= min_chars) while Game B is still active must:
      1. Advance Game A's per-game cursor to Game A's max timestamp.
      2. Keep Game B's older lines intact in /api/gsm/preview.
      3. Hold gsm.db's tadoku_incremental behind Game B's earliest line.
      4. Populate preview["detail"] with the plain-English watermark note.
      5. Advance gsm.db's tadoku_incremental cleanly once Game B is exported.
    """
    now = time.time()
    base_cursor = now - 7200.0
    ga_t1 = now - 5000.0
    ga_t2 = now - 4000.0  # idle > 30m
    gb_early = now - 6000.0  # OLDER than Game A!
    gb_recent = now - 60.0   # active (< 30m idle)

    # Generate realistic non-repeating Japanese lines so collapse_repeated_blocks does not collapse them
    jp_chars = [chr(0x3042 + (i % 70)) for i in range(70)]

    def _jp_text(length: int, seed: int) -> str:
        # Build unique chunks so no block >= 40 chars repeats
        out = []
        idx = 0
        while len(out) < length:
            tag = f"{seed:02d}{idx:04d}"
            chunk = "".join(jp_chars[(seed + idx * 7 + j * 3) % len(jp_chars)] for j in range(20))
            out.extend(tag + chunk)
            idx += 1
        return "".join(out[:length])

    path = _configure_gsm_env(
        tmp_path,
        monkeypatch,
        cursor=base_cursor,
        games=[
            ("gA", "Idle VN", "Visual Novel"),
            ("gB", "Active VN", "Visual Novel"),
        ],
        lines=[
            ("a1", "Idle VN", _jp_text(6000, 1), ga_t1, "gA", ga_t1),
            ("a2", "Idle VN", _jp_text(5000, 2), ga_t2, "gA", ga_t2),
            ("b1", "Active VN", _jp_text(7000, 3), gb_early, "gB", gb_early),
            ("b2", "Active VN", _jp_text(4000, 4), gb_recent, "gB", gb_recent),
        ],
    )

    db = _db()
    try:
        set_prefs(
            db,
            log_mode="auto",
            min_submit_characters=10000,
            auto_submit_idle_minutes=30.0,
            deduplicate=False,
            strip_punctuation=True,
            require_japanese=True,
        )

        res = process_auto_export(db)
        assert res["ok"] is True
        assert len(res["created"]) == 1
        assert res["created"][0]["title"] == "Idle VN"
        assert res["created"][0]["amount"] == 11000.0
        assert res["cursor_advanced"] is True
        assert res["cursor_result"]["global_watermark_held"] is True

        # Per-game cursor updated for gA only
        gcursors = _read_game_cursors(db)
        assert gcursors["gA"] == pytest.approx(ga_t2)
        assert "gB" not in gcursors

        # Host gsm.db watermark held strictly behind Game B's earliest line
        gsm_cur = _read_gsm_cursor(path)
        assert gsm_cur is not None
        assert gsm_cur == pytest.approx(gb_early - 1e-6)
        assert gsm_cur < gb_early

        # Preview hides Game A, retains ALL of Game B (both old and recent lines),
        # and surfaces the plain-English watermark note.
        preview = build_preview(db=db)
        assert preview["total_entries"] == 1
        assert preview["entries"][0]["game_key"] == "gB"
        assert preview["entries"][0]["characters"] == 11000
        assert (
            preview["detail"]
            == "Other games still have unlogged characters; GSM watermark will advance once they're logged or skipped"
        )

        # Also verify via /api/gsm/preview HTTP endpoint
        client = TestClient(app)
        resp = client.get("/api/gsm/preview")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_entries"] == 1
        assert body["entries"][0]["game_key"] == "gB"
        assert (
            body["detail"]
            == "Other games still have unlogged characters; GSM watermark will advance once they're logged or skipped"
        )

        # Once Game B is exported, gsm.db watermark advances cleanly to upper_bound
        res2 = queue_from_preview(db, submit=True)
        assert res2["ok"] is True
        assert len(res2["created"]) == 1
        assert res2["created"][0]["title"] == "Active VN"
        assert res2["created"][0]["amount"] == 11000.0
        assert res2["cursor_advanced"] is True
        assert res2["cursor_result"]["global_watermark_held"] is False

        gsm_cur_after = _read_gsm_cursor(path)
        assert gsm_cur_after is not None
        assert gsm_cur_after >= gb_recent
        assert gsm_cur_after == pytest.approx(res2["cursor_result"]["batch_upper_bound"])

        preview2 = build_preview(db=db)
        assert preview2["total_entries"] == 0
        assert preview2["total_characters"] == 0
        assert preview2["detail"] == ""
    finally:
        db.close()


def test_manual_subset_export_and_skip_completion_then_clear_remaining(tmp_path, monkeypatch):
    """
    Manual game_keys subset export records game_keys/game_upper_bounds/partial,
    waits until terminal (pushed or skipped), preserves unchecked Game B, and
    advances host watermark cleanly once Game B is skipped via mark_game_synced.
    """
    path = _configure_gsm_env(
        tmp_path,
        monkeypatch,
        cursor=1000.0,
        games=[
            ("g1", "VN One", "Visual Novel"),
            ("g2", "VN Two", "Visual Novel"),
        ],
        lines=[
            ("l1", "VN One", "あいうえお", 1200.0, "g1", 1200.0),
            ("l2", "VN One", "かきくけこ", 1300.0, "g1", 1300.0),
            ("l3", "VN Two", "さしすせそ", 1100.0, "g2", 1100.0),
            ("l4", "VN Two", "たちつてと", 1400.0, "g2", 1400.0),
        ],
    )

    db = _db()
    try:
        res = queue_from_preview(db, submit=False, game_keys=["g1"], deduplicate=False)
        assert res["ok"] is True
        assert len(res["created"]) == 1

        pending = json.loads(get_state(db, PENDING_EXPORT_STATE_KEY))
        assert pending["game_keys"] == ["g1"]
        assert pending["game_upper_bounds"] == {"g1": 1300.0}
        assert pending["partial"] is True

        # Before terminal status, neither cursor moves
        still_waiting = try_complete_pending_export(db)
        assert still_waiting["advanced"] is False
        assert _read_game_cursors(db) == {}
        assert _read_gsm_cursor(path) == 1000.0

        # Mark g1 log as SKIPPED (terminal)
        log = db.get(LogEntry, res["created"][0]["id"])
        log.tadoku_status = TadokuStatus.SKIPPED.value
        db.commit()

        done = try_complete_pending_export(db)
        assert done["ok"] is True
        assert done["advanced"] is True
        assert done["advanced_games"] is True
        assert done["global_watermark_held"] is True
        assert _read_game_cursors(db)["g1"] == 1300.0
        assert _read_gsm_cursor(path) == pytest.approx(1100.0 - 1e-6)

        # g2 still completely intact in preview with watermark note
        prev = build_preview(db=db, deduplicate=False)
        assert [e["game_key"] for e in prev["entries"]] == ["g2"]
        assert prev["entries"][0]["characters"] == 10
        assert (
            prev["detail"]
            == "Other games still have unlogged characters; GSM watermark will advance once they're logged or skipped"
        )

        # Clearing g2 now advances gsm.db's watermark cleanly
        cleared = mark_game_synced(db, "g2")
        assert cleared["ok"] is True
        assert cleared["other_games_pending"] is False
        assert cleared["advanced_gsm_watermark"] is True
        assert _read_gsm_cursor(path) > 1400.0

        prev_after = build_preview(db=db, deduplicate=False)
        assert prev_after["total_entries"] == 0
        assert prev_after["detail"] == ""
    finally:
        db.close()


def test_safe_global_never_regresses_when_unexported_line_is_just_after_cursor(tmp_path, monkeypatch):
    """
    If min(earliest_unexported_line_ts) - 1e-6 <= current_global_cursor,
    the global watermark must NOT regress while exported games still clear via per-game cursors.
    """
    path = _configure_gsm_env(
        tmp_path,
        monkeypatch,
        cursor=1000.0,
        games=[
            ("g1", "VN One", "Visual Novel"),
            ("g2", "VN Two", "Visual Novel"),
        ],
        lines=[
            ("l1", "VN One", "あいうえお", 1200.0, "g1", 1200.0),
            # Only 5e-7 after current global cursor -> safe_global = 999.9999995 < 1000.0
            ("l2", "VN Two", "さしすせそ", 1000.0000005, "g2", 1000.0000005),
        ],
    )

    db = _db()
    try:
        res = queue_from_preview(db, submit=True, game_keys=["g1"], deduplicate=False)
        assert res["ok"] is True
        assert res["cursor_advanced"] is True
        assert res["cursor_result"]["global_watermark_held"] is True
        assert res["cursor_result"]["advanced_gsm"] is False
        assert _read_game_cursors(db)["g1"] == 1200.0
        # Global cursor unchanged (never regressed below 1000.0)
        assert _read_gsm_cursor(path) == 1000.0

        prev = build_preview(db=db, deduplicate=False)
        assert [e["game_key"] for e in prev["entries"]] == ["g2"]
        assert prev["entries"][0]["characters"] == 5
        assert (
            prev["detail"]
            == "Other games still have unlogged characters; GSM watermark will advance once they're logged or skipped"
        )
    finally:
        db.close()


def test_non_jp_noise_in_other_window_does_not_freeze_global_watermark(tmp_path, monkeypatch):
    """Non-Japanese clipboard lines (0 countable chars) must not hold back global watermark."""
    path = _configure_gsm_env(
        tmp_path,
        monkeypatch,
        cursor=1000.0,
        games=[("g1", "VN One", "Visual Novel")],
        lines=[
            ("l1", "VN One", "あいうえお", 1200.0, "g1", 1200.0),
            ("noise", "Chrome", "https://example.com/english-url", 1050.0, "", 1050.0),
        ],
    )

    db = _db()
    try:
        set_prefs(db, require_japanese=True)
        res = queue_from_preview(db, submit=True, deduplicate=False)
        assert res["ok"] is True
        assert res["cursor_result"]["global_watermark_held"] is False
        assert _read_gsm_cursor(path) == pytest.approx(res["cursor_result"]["batch_upper_bound"])
    finally:
        db.close()


def test_new_lines_after_partial_queue_are_preserved_across_chained_exports(tmp_path, monkeypatch):
    """
    If Game A gets a new line after being queued (before push completes), neither
    Game A's completion nor a subsequent Game B export may wipe Game A's new line.
    """
    path = _configure_gsm_env(
        tmp_path,
        monkeypatch,
        cursor=1000.0,
        games=[
            ("gA", "VN A", "Visual Novel"),
            ("gB", "VN B", "Visual Novel"),
        ],
        lines=[
            ("a1", "VN A", "あいうえお", 1100.0, "gA", 1100.0),
            ("b1", "VN B", "さしすせそ", 1050.0, "gB", 1050.0),
        ],
    )

    db = _db()
    try:
        res_a = queue_from_preview(db, submit=False, game_keys=["gA"], deduplicate=False)
        assert res_a["ok"] is True
        upper_a = float(res_a["preview"]["upper_bound"])

        # New line arrives for gA after batch A snapshot, before push completes
        new_a_ts = upper_a + 10.0
        con = sqlite3.connect(str(path))
        con.execute(
            "INSERT INTO game_lines (id, game_name, line_text, timestamp, game_id, created_at) "
            "VALUES (?,?,?,?,?,?)",
            ("a2", "VN A", "なにぬねの", new_a_ts, "gA", str(new_a_ts)),
        )
        con.commit()
        con.close()

        # Finish batch A
        log_a = db.get(LogEntry, res_a["created"][0]["id"])
        log_a.tadoku_status = TadokuStatus.PUSHED.value
        db.commit()
        done_a = try_complete_pending_export(db)
        assert done_a["advanced"] is True
        assert _read_game_cursors(db)["gA"] == 1100.0
        assert _read_gsm_cursor(path) == pytest.approx(1050.0 - 1e-6)

        # Preview at time > new_a_ts sees BOTH gB (1050) and gA's new line (new_a_ts)
        prev = build_preview(db=db, upper_bound=new_a_ts + 5.0, deduplicate=False)
        by_key = {e["game_key"]: e["characters"] for e in prev["entries"]}
        assert by_key == {"gA": 5, "gB": 5}

        # Now export ONLY gB at time > new_a_ts
        monkeypatch.setattr(gsm_mod.time, "time", lambda: new_a_ts + 20.0)
        res_b = queue_from_preview(db, submit=True, game_keys=["gB"], deduplicate=False)
        assert res_b["ok"] is True
        assert res_b["cursor_result"]["global_watermark_held"] is True
        # Global watermark jumps past both old lines (1050, 1100) right up to before new_a_ts!
        assert _read_gsm_cursor(path) == pytest.approx(new_a_ts - 1e-6)

        prev2 = build_preview(db=db, upper_bound=new_a_ts + 30.0, deduplicate=False)
        assert [(e["game_key"], e["characters"]) for e in prev2["entries"]] == [("gA", 5)]
    finally:
        db.close()


def test_locked_gsm_db_partial_export_holds_local_cursor_at_safe_global(tmp_path, monkeypatch):
    """
    When gsm.db write fails on a partial export, local_cursor advances only to
    safe_global (not upper_bound) so unexported Game B stays visible and later
    try_sync_cursor_to_gsm writes only safe_global.
    """
    path = _configure_gsm_env(
        tmp_path,
        monkeypatch,
        cursor=1000.0,
        games=[
            ("g1", "VN One", "Visual Novel"),
            ("g2", "VN Two", "Visual Novel"),
        ],
        lines=[
            ("l1", "VN One", "あいうえお", 1300.0, "g1", 1300.0),
            ("l2", "VN Two", "さしすせそ", 1150.0, "g2", 1150.0),
        ],
    )

    db = _db()
    try:
        res = queue_from_preview(db, submit=False, game_keys=["g1"], deduplicate=False)
        log = db.get(LogEntry, res["created"][0]["id"])
        log.tadoku_status = TadokuStatus.PUSHED.value
        db.commit()

        real_write = gsm_mod._write_tadoku_cursor
        monkeypatch.setattr(
            gsm_mod,
            "_write_tadoku_cursor",
            lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("locked")),
        )

        done = try_complete_pending_export(db)
        assert done["ok"] is True
        assert done["advanced"] is True
        assert done["advanced_local"] is True
        assert done["advanced_gsm"] is False
        assert done["global_watermark_held"] is True
        assert float(get_state(db, LOCAL_CURSOR_KEY)) == pytest.approx(1150.0 - 1e-6)
        assert _read_gsm_cursor(path) == 1000.0

        # Game B still visible in preview
        prev = build_preview(db=db, deduplicate=False)
        assert [(e["game_key"], e["characters"]) for e in prev["entries"]] == [("g2", 5)]

        # Once gsm.db unlocks, sync writes only safe_global (still < 1150.0)
        monkeypatch.setattr(gsm_mod, "_write_tadoku_cursor", real_write)
        sync = try_sync_cursor_to_gsm(db)
        assert sync["synced"] is True
        assert _read_gsm_cursor(path) == pytest.approx(1150.0 - 1e-6)
        assert [(e["game_key"], e["characters"]) for e in build_preview(db=db, deduplicate=False)["entries"]] == [("g2", 5)]
    finally:
        db.close()


def test_daily_auto_dump_catchup_window_and_once_per_day(tmp_path, monkeypatch):
    """
    Daily auto-dump:
      - Skips before auto_log_at_hour.
      - Fires cleanly at auto_log_at_hour + 25m (and hours later) as catch-up.
      - Never fires twice on the same local day.
      - Isolates below-threshold games instead of wiping them.
      - Fires again on the next local day.
    """
    path = _configure_gsm_env(
        tmp_path,
        monkeypatch,
        cursor=1000.0,
        games=[
            ("gBig", "Big VN", "Visual Novel"),
            ("gSmall", "Small VN", "Visual Novel"),
        ],
        lines=[
            ("big1", "Big VN", "あ" * 100, 1200.0, "gBig", 1200.0),
            ("sm1", "Small VN", "い" * 20, 1100.0, "gSmall", 1100.0),
        ],
    )

    tz = ZoneInfo("America/Los_Angeles")
    fake_now = [datetime(2026, 12, 15, 3, 55, tzinfo=tz)]

    class _FakeDatetime(datetime):
        @classmethod
        def now(cls, tz_arg=None):
            return fake_now[0].astimezone(tz_arg) if tz_arg else fake_now[0]

    monkeypatch.setenv("TZ", "America/Los_Angeles")
    monkeypatch.setattr(gsm_mod, "datetime", _FakeDatetime)

    db = _db()
    try:
        set_prefs(
            db,
            auto_log_at_time_enabled=True,
            auto_log_at_hour=4,
            min_submit_characters=50,
            deduplicate=False,
            strip_punctuation=True,
        )

        # 03:55 -> before target hour 4
        r_early = process_daily_time_export(db)
        assert r_early["skipped"] is True
        assert r_early["reason"] == "before_hour"
        assert (get_state(db, STATE_LAST_DAILY_LOG) or "") == ""

        # 04:25 (auto_log_at_hour + 25m — previously missed past :05!) -> fires once
        fake_now[0] = datetime(2026, 12, 15, 4, 25, tzinfo=tz)
        r_catchup = process_daily_time_export(db)
        assert r_catchup.get("skipped") is not True
        assert r_catchup["daily"] is True
        assert r_catchup["local_date"] == "2026-12-15"
        assert len(r_catchup["created"]) == 1
        assert r_catchup["created"][0]["title"] == "Big VN"
        assert get_state(db, STATE_LAST_DAILY_LOG) == "2026-12-15"

        # Below-threshold Small VN must NOT be wiped by daily dump
        assert _read_game_cursors(db)["gBig"] == 1200.0
        assert _read_gsm_cursor(path) == pytest.approx(1100.0 - 1e-6)
        prev = build_preview(db=db, deduplicate=False)
        assert [(e["game_key"], e["characters"]) for e in prev["entries"]] == [("gSmall", 20)]

        # Second poll on same local day (04:26 and 11:30) -> never fires twice
        fake_now[0] = datetime(2026, 12, 15, 4, 26, tzinfo=tz)
        r_dup1 = process_daily_time_export(db)
        assert r_dup1["skipped"] is True
        assert r_dup1["reason"] == "already_ran_today"

        fake_now[0] = datetime(2026, 12, 15, 11, 30, tzinfo=tz)
        r_dup2 = process_daily_time_export(db)
        assert r_dup2["skipped"] is True
        assert r_dup2["reason"] == "already_ran_today"

        # Next local day at 08:40 (hours after target hour 4) -> fires cleanly
        con = sqlite3.connect(str(path))
        con.execute(
            "INSERT INTO game_lines (id, game_name, line_text, timestamp, game_id, created_at) "
            "VALUES (?,?,?,?,?,?)",
            ("sm2", "Small VN", "う" * 50, 1500.0, "gSmall", "1500.0"),
        )
        con.commit()
        con.close()

        fake_now[0] = datetime(2026, 12, 16, 8, 40, tzinfo=tz)
        r_next = process_daily_time_export(db)
        assert r_next.get("skipped") is not True
        assert r_next["daily"] is True
        assert r_next["local_date"] == "2026-12-16"
        assert len(r_next["created"]) == 1
        assert r_next["created"][0]["title"] == "Small VN"
        # Both yesterday's 20 chars + today's 50 chars preserved!
        assert r_next["created"][0]["amount"] == 70.0
        assert get_state(db, STATE_LAST_DAILY_LOG) == "2026-12-16"
        # All games now exported -> gsm.db watermark advances cleanly
        assert _read_gsm_cursor(path) >= 1500.0
    finally:
        db.close()


def test_daily_auto_dump_pending_export_does_not_burn_todays_slot(tmp_path, monkeypatch):
    """If a pending export is open at target hour, daily dump skips without marking today done."""
    _configure_gsm_env(
        tmp_path,
        monkeypatch,
        cursor=1000.0,
        games=[
            ("g1", "VN One", "Visual Novel"),
            ("g2", "VN Two", "Visual Novel"),
        ],
        lines=[
            ("l1", "VN One", "あ" * 100, 1100.0, "g1", 1100.0),
            ("l2", "VN Two", "い" * 100, 1200.0, "g2", 1200.0),
        ],
    )

    tz = ZoneInfo("America/Los_Angeles")
    fake_now = [datetime(2026, 12, 15, 4, 30, tzinfo=tz)]

    class _FakeDatetime(datetime):
        @classmethod
        def now(cls, tz_arg=None):
            return fake_now[0].astimezone(tz_arg) if tz_arg else fake_now[0]

    monkeypatch.setenv("TZ", "America/Los_Angeles")
    monkeypatch.setattr(gsm_mod, "datetime", _FakeDatetime)

    db = _db()
    try:
        set_prefs(
            db,
            auto_log_at_time_enabled=True,
            auto_log_at_hour=4,
            min_submit_characters=50,
            deduplicate=False,
        )

        # Open an unfinished manual pending export for g1
        q = queue_from_preview(db, submit=False, game_keys=["g1"], deduplicate=False)
        assert q["ok"] is True

        # Daily dump sees open pending export -> skips without setting STATE_LAST_DAILY_LOG
        r1 = process_daily_time_export(db)
        assert r1["skipped"] is True
        assert r1["reason"] == "pending_export_incomplete"
        assert (get_state(db, STATE_LAST_DAILY_LOG) or "") == ""

        # Finish g1; next poll catches up and exports g2
        log = db.get(LogEntry, q["created"][0]["id"])
        log.tadoku_status = TadokuStatus.PUSHED.value
        db.commit()

        fake_now[0] = datetime(2026, 12, 15, 5, 10, tzinfo=tz)
        r2 = process_daily_time_export(db)
        assert r2.get("skipped") is not True
        assert len(r2["created"]) == 1
        assert r2["created"][0]["title"] == "VN Two"
        assert get_state(db, STATE_LAST_DAILY_LOG) == "2026-12-15"
    finally:
        db.close()
