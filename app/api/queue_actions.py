"""Inbox queue triage actions router (mounted at /api)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.tadoku import queue as tadoku_queue

router = APIRouter()


@router.post("/tadoku/retry-failed")
def post_tadoku_retry_failed(db: Session = Depends(get_db)):
    """Move all FAILED Tadoku logs back to READY and retry submission."""
    return tadoku_queue.retry_failed(db)
