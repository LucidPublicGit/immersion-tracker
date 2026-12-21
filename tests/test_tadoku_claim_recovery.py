from __future__ import annotations

import time
from datetime import timedelta

from app.db import session as db_session
from app.db.models import LogEntry, TadokuStatus, utcnow
from app.tadoku import queue as tadoku_queue


def _make_entry(
    db,
    *,
    title: str = "Test Work",
    status: str = TadokuStatus.READY.value,
    remote_id: str | None = None,
    updated_at=None,
) -> LogEntry:
    entry = LogEntry(
        content_type="anime",
        title=title,
        series_key="anime:test-work",
        source="manual",
        amount=24.0,
        unit="minutes",
        language="ja",
        activity="listening",
        tadoku_mode="auto",
        tadoku_status=status,
        tadoku_score_estimate=9.6,
        tadoku_remote_id=remote_id,
    )
    if updated_at is not None:
        entry.updated_at = updated_at
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


class _BoomClient:
    def __init__(self, exc: Exception):
        self.exc = exc
        self.calls = 0

    def submit(self, entry: LogEntry):
        self.calls += 1
        raise self.exc


class _SuccessClient:
    def __init__(self, remote_id: str = "remote-12345"):
        self.remote_id = remote_id
        self.calls = 0

    def submit(self, entry: LogEntry):
        self.calls += 1
        return True, self.remote_id, None


def test_submit_exception_clears_claim_and_allows_retry(client):
    db = db_session._SessionLocal()
    try:
        entry = _make_entry(db, title="Crash Episode")
        boom = _BoomClient(RuntimeError("network reset"))

        ok, remote_id, err = tadoku_queue._submit_entry(db, entry, boom)
        assert ok is False
        assert remote_id is None
        assert "RuntimeError: network reset" in (err or "")
        assert boom.calls == 1

        db.refresh(entry)
        assert entry.tadoku_status == TadokuStatus.FAILED.value
        assert entry.tadoku_remote_id is None
        assert "[tadoku] RuntimeError: network reset" in (entry.notes or "")

        # Row is not wedged: retry_failed can cleanly submit it now.
        ok_client = _SuccessClient("remote-after-retry")
        res = tadoku_queue.retry_failed(db, client=ok_client)
        assert res["retried"] == 1
        assert res["pushed"] == 1
        assert res["failed"] == 0
        assert ok_client.calls == 1

        db.refresh(entry)
        assert entry.tadoku_status == TadokuStatus.PUSHED.value
        assert entry.tadoku_remote_id == "remote-after-retry"
    finally:
        db.close()


def test_fresh_active_claim_is_not_double_submitted(client):
    db = db_session._SessionLocal()
    try:
        fresh_claim = tadoku_queue._make_claim_token(int(time.time()) - 5)
        entry = _make_entry(
            db,
            title="In-Flight Episode",
            status=TadokuStatus.READY.value,
            remote_id=fresh_claim,
        )
        ok_client = _SuccessClient("should-not-be-used")

        # process_ready must skip active claim without calling client.submit
        summary = tadoku_queue.process_ready(db, client=ok_client)
        assert summary["pushed"] == 0
        assert summary["skipped"] == 1
        assert summary["results"][0]["status"] == "claim_held"
        assert ok_client.calls == 0

        # Direct _submit_entry must also refuse to steal a fresh claim
        ok, remote_id, err = tadoku_queue._submit_entry(db, entry, ok_client)
        assert ok is False
        assert remote_id == fresh_claim
        assert err == "claim_failed"
        assert ok_client.calls == 0

        db.refresh(entry)
        assert entry.tadoku_remote_id == fresh_claim
        assert entry.tadoku_status == TadokuStatus.READY.value
    finally:
        db.close()


def test_stale_timestamped_claim_is_reclaimed_and_submitted(client):
    db = db_session._SessionLocal()
    try:
        stale_ts = int(time.time()) - (tadoku_queue.STALE_CLAIM_TTL_SECONDS + 30)
        stale_claim = tadoku_queue._make_claim_token(stale_ts)
        entry = _make_entry(
            db,
            title="Crashed Worker Episode",
            status=TadokuStatus.READY.value,
            remote_id=stale_claim,
        )
        ok_client = _SuccessClient("remote-reclaimed-1")

        summary = tadoku_queue.process_ready(db, client=ok_client)
        assert summary["pushed"] == 1
        assert summary["failed"] == 0
        assert summary["skipped"] == 0
        assert ok_client.calls == 1

        db.refresh(entry)
        assert entry.tadoku_status == TadokuStatus.PUSHED.value
        assert entry.tadoku_remote_id == "remote-reclaimed-1"
    finally:
        db.close()


def test_legacy_claim_format_respects_ttl_via_updated_at(client):
    db = db_session._SessionLocal()
    try:
        # Fresh legacy claim (no embedded timestamp): must NOT be reclaimed
        fresh_legacy = _make_entry(
            db,
            title="Fresh Legacy Claim",
            status=TadokuStatus.READY.value,
            remote_id="submitting:legacyfresh12345",
            updated_at=utcnow() - timedelta(seconds=10),
        )
        # Stale legacy claim: updated_at past TTL -> MUST be reclaimed
        stale_legacy = _make_entry(
            db,
            title="Stale Legacy Claim",
            status=TadokuStatus.READY.value,
            remote_id="submitting:legacystale67890",
            updated_at=utcnow()
            - timedelta(seconds=tadoku_queue.STALE_CLAIM_TTL_SECONDS + 60),
        )

        ok_client = _SuccessClient("remote-legacy-reclaimed")
        summary = tadoku_queue.process_ready(db, client=ok_client)

        assert summary["pushed"] == 1
        assert summary["skipped"] == 1
        assert ok_client.calls == 1

        db.refresh(fresh_legacy)
        db.refresh(stale_legacy)
        assert fresh_legacy.tadoku_status == TadokuStatus.READY.value
        assert fresh_legacy.tadoku_remote_id == "submitting:legacyfresh12345"
        assert stale_legacy.tadoku_status == TadokuStatus.PUSHED.value
        assert stale_legacy.tadoku_remote_id == "remote-legacy-reclaimed"
    finally:
        db.close()


def test_stale_claim_reclaim_respects_custom_ttl(client):
    db = db_session._SessionLocal()
    try:
        claim_20s_ago = tadoku_queue._make_claim_token(int(time.time()) - 20)
        entry = _make_entry(
            db,
            title="Custom TTL Check",
            status=TadokuStatus.READY.value,
            remote_id=claim_20s_ago,
        )

        # With default 300s TTL, not stale -> cannot claim
        assert tadoku_queue._try_claim_for_submit(db, entry.id, ttl_seconds=300) is None

        # With 10s TTL, stale -> atomically reclaimed with a new token
        claimed = tadoku_queue._try_claim_for_submit(db, entry.id, ttl_seconds=10)
        assert claimed is not None
        assert claimed.tadoku_remote_id is not None
        assert claimed.tadoku_remote_id.startswith(tadoku_queue._CLAIM_PREFIX)
        assert claimed.tadoku_remote_id != claim_20s_ago
    finally:
        db.close()
