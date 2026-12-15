"""Extended Hoshi endpoints: webhook stats ingest & daily dump settings."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import verify_webhook_secret
from app.db.session import get_db

router = APIRouter(tags=["hoshi"])


@router.post("/webhooks/hoshi-stats", dependencies=[Depends(verify_webhook_secret)])
def webhook_hoshi_stats(
    body: dict[str, Any],
    dry_run: bool = Query(False),
    db: Session = Depends(get_db),
):
    """
    Webhook-authenticated Hoshi statistics ingest (host ADB script → API).

    Mounted under ``/api/webhooks/`` so ``UiBasicAuthMiddleware`` bypasses UI Basic
    Auth while ``verify_webhook_secret`` enforces ``X-Webhook-Secret`` / ``?secret=``.
    """
    from app.ingest.hoshi import ingest_stats_payload

    books = body.get("books") if isinstance(body, dict) else None
    if not isinstance(books, list):
        raise HTTPException(400, "body.books must be a list")
    result = ingest_stats_payload(db, books, dry_run=dry_run)
    status = 200 if result.ok else 503
    return JSONResponse(status_code=status, content=result.to_dict())


@router.get("/hoshi/daily-settings")
def get_hoshi_daily_settings(db: Session = Depends(get_db)):
    """Read Hoshi daily fixed-time dump settings."""
    from app.ingest.hoshi_buckets import get_daily_settings

    return {"ok": True, **get_daily_settings(db)}


@router.patch("/hoshi/daily-settings")
def patch_hoshi_daily_settings(
    body: dict[str, Any],
    db: Session = Depends(get_db),
):
    """Update Hoshi daily dump toggle and/or local hour (0-23)."""
    from app.ingest.hoshi_buckets import set_daily_settings

    if not isinstance(body, dict):
        raise HTTPException(400, "request body must be a JSON object")
    try:
        updated = set_daily_settings(
            db,
            auto_log_at_time_enabled=body.get("auto_log_at_time_enabled"),
            auto_log_at_hour=body.get("auto_log_at_hour"),
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True, **updated}
