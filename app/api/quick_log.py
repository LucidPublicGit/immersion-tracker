"""Quick Log presets and mobile quick-capture webhook."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import verify_webhook_secret
from app.api.schemas import LogOut
from app.core.config import get_settings
from app.db.session import get_db
from app.ingest.service import DuplicateLogError, create_log
from app.sheets.state import get_state, set_state
from app.tadoku.queue import approve
from app.tadoku.rules import resolve_activity_unit

router = APIRouter()

PRESETS_STATE_KEY = "quick_log:presets"
MAX_PRESETS = 50

VALID_UNITS = frozenset(
    {
        "minutes",
        "minutes_high_density",
        "characters",
        "pages",
        "comic_pages",
        "two_column_pages",
        "sentences",
    }
)
VALID_ACTIVITIES = frozenset({"reading", "listening", "speaking", "writing", "study"})
VALID_MODES = frozenset({"auto", "pending", "never"})


class QuickLogPresetIn(BaseModel):
    id: Optional[str] = Field(default=None, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    title: str = Field(..., min_length=1, max_length=512)
    content_type: str = Field(default="anime", min_length=1, max_length=64)
    amount: float = Field(..., gt=0)
    unit: Optional[str] = None
    activity: Optional[str] = None
    language: Optional[str] = None
    tadoku_mode: Optional[str] = None
    notes: Optional[str] = None
    series_key: Optional[str] = None


class QuickLogPresetOut(BaseModel):
    id: str
    name: str
    title: str
    content_type: str
    amount: float
    unit: str
    activity: str
    language: str = "ja"
    tadoku_mode: Optional[str] = None
    notes: Optional[str] = None
    series_key: Optional[str] = None


class QuickLogWebhookIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=512)
    amount: float = Field(..., gt=0)
    content_type: str = "anime"
    unit: Optional[str] = None
    activity: Optional[str] = None
    language: Optional[str] = None
    series_key: Optional[str] = None
    season: Optional[int] = None
    episode: Optional[int] = None
    notes: Optional[str] = None
    tags: Optional[str] = None
    timestamp: Optional[datetime] = None
    mode: str = "pending"
    tadoku_mode: Optional[str] = None
    source_ref: Optional[str] = None


def _normalize_unit(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    u = raw.strip().lower().replace(" ", "_")
    if not u:
        return None
    if u == "comic_page":
        u = "comic_pages"
    if u not in VALID_UNITS:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid unit '{raw}'. Allowed: {', '.join(sorted(VALID_UNITS))}",
        )
    return u


def _normalize_activity(raw: Optional[str]) -> Optional[str]:
    if raw is None:
        return None
    act = raw.strip().lower()
    if not act:
        return None
    if act not in VALID_ACTIVITIES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid activity '{raw}'. Allowed: {', '.join(sorted(VALID_ACTIVITIES))}",
        )
    return act


def _normalize_mode(raw: Optional[str], *, default: Optional[str] = None) -> Optional[str]:
    if raw is None or not raw.strip():
        return default
    mode = raw.strip().lower()
    if mode not in VALID_MODES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid mode '{raw}'. Allowed: auto, pending, never",
        )
    return mode


def _load_presets(db: Session) -> list[dict[str, Any]]:
    raw = get_state(db, PRESETS_STATE_KEY)
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return []
    if not isinstance(parsed, list):
        return []
    return [p for p in parsed if isinstance(p, dict) and str(p.get("id") or "").strip()]


def _save_presets(db: Session, presets: list[dict[str, Any]]) -> None:
    set_state(db, PRESETS_STATE_KEY, json.dumps(presets, ensure_ascii=False))


@router.get("/quick-log/presets", response_model=list[QuickLogPresetOut])
def list_quick_log_presets(db: Session = Depends(get_db)):
    """Return saved Quick Log presets persisted in SheetSyncState."""
    return _load_presets(db)


@router.post("/quick-log/presets", response_model=QuickLogPresetOut)
def upsert_quick_log_preset(
    body: QuickLogPresetIn,
    response: Response,
    db: Session = Depends(get_db),
):
    """Create a new Quick Log preset or update an existing one by id."""
    name = body.name.strip()
    title = body.title.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Preset name cannot be empty")
    if not title:
        raise HTTPException(status_code=422, detail="Preset title cannot be empty")

    content_type = (body.content_type or "anime").strip().lower() or "anime"
    default_activity, default_unit = resolve_activity_unit(content_type)
    unit = _normalize_unit(body.unit) or default_unit
    activity = _normalize_activity(body.activity) or default_activity
    tadoku_mode = _normalize_mode(body.tadoku_mode)
    language = (body.language or "").strip().lower() or (
        get_settings().yaml_config.language_default or "ja"
    )
    notes = (body.notes or "").strip() or None
    series_key = (body.series_key or "").strip() or None

    presets = _load_presets(db)
    preset_id = (body.id or "").strip()
    existing_idx = (
        next((i for i, p in enumerate(presets) if p.get("id") == preset_id), None)
        if preset_id
        else None
    )
    if existing_idx is None:
        if len(presets) >= MAX_PRESETS:
            raise HTTPException(
                status_code=400,
                detail=f"Preset limit reached ({MAX_PRESETS}). Delete an old preset first.",
            )
        if not preset_id:
            preset_id = uuid.uuid4().hex[:12]

    record: dict[str, Any] = {
        "id": preset_id,
        "name": name,
        "title": title,
        "content_type": content_type,
        "amount": float(body.amount),
        "unit": unit,
        "activity": activity,
        "language": language,
        "tadoku_mode": tadoku_mode,
        "notes": notes,
        "series_key": series_key,
    }

    if existing_idx is not None:
        presets[existing_idx] = record
        response.status_code = 200
    else:
        presets.append(record)
        response.status_code = 201

    _save_presets(db, presets)
    return record


@router.delete("/quick-log/presets/{preset_id}")
def delete_quick_log_preset(preset_id: str, db: Session = Depends(get_db)):
    """Delete a saved Quick Log preset by id."""
    presets = _load_presets(db)
    kept = [p for p in presets if p.get("id") != preset_id]
    if len(kept) == len(presets):
        raise HTTPException(status_code=404, detail="Preset not found")
    _save_presets(db, kept)
    return {"ok": True, "deleted_id": preset_id}


@router.post(
    "/webhooks/quick-log",
    response_model=LogOut,
    status_code=201,
    dependencies=[Depends(verify_webhook_secret)],
)
def quick_log_webhook(body: QuickLogWebhookIn, db: Session = Depends(get_db)):
    """
    Mobile quick-capture webhook (iOS Shortcuts / Android tiles).

    Auth: X-Webhook-Secret header or ?secret= query param (exempt from UI Basic Auth).
    """
    title = body.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Title cannot be empty")

    content_type = (body.content_type or "anime").strip().lower() or "anime"
    unit = _normalize_unit(body.unit)
    activity = _normalize_activity(body.activity)
    mode = _normalize_mode(body.tadoku_mode if body.tadoku_mode is not None else body.mode, default="pending")

    ts = body.timestamp
    if ts is not None:
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        else:
            ts = ts.astimezone(timezone.utc)

    try:
        entry = create_log(
            db,
            content_type=content_type,
            title=title,
            source="manual",
            amount=body.amount,
            unit=unit,
            activity=activity,
            series_key=(body.series_key or "").strip() or None,
            source_ref=(body.source_ref or "").strip() or None,
            language=(body.language or "").strip() or None,
            notes=(body.notes or "").strip() or None,
            tags=(body.tags or "").strip() or None,
            timestamp=ts,
            tadoku_mode_override=mode,
            force_mode=True,
            season=body.season,
            episode=body.episode,
        )
    except DuplicateLogError as exc:
        raise HTTPException(
            status_code=409,
            detail={"message": "duplicate", "id": exc.existing.id},
        )

    if mode == "auto" and get_settings().yaml_config.tadoku.auto_submit_on_approve:
        approved = approve(db, entry.id)
        if approved is not None:
            entry = approved

    from app.api.routes import _log_out

    return _log_out(entry)
