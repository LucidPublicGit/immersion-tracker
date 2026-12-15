"""Shared app-wide IANA timezone resolution and UTC→local date conversion."""

from __future__ import annotations

import os
from datetime import date, datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from app.core.config import get_settings

TIMEZONE_STATE_KEY = "app:timezone"


def _valid_zoneinfo(tz_name: Optional[str]) -> Optional[ZoneInfo]:
    cleaned = (tz_name or "").strip()
    if not cleaned:
        return None
    try:
        return ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return None


def _read_db_timezone(db: Optional[Session] = None) -> str:
    from app.sheets.state import get_state

    if db is not None:
        try:
            return (get_state(db, TIMEZONE_STATE_KEY) or "").strip()
        except Exception:  # noqa: BLE001
            return ""
    try:
        from sqlalchemy.orm import sessionmaker

        from app.db.session import get_engine

        SessionLocal = sessionmaker(
            bind=get_engine(), autoflush=False, autocommit=False
        )
        sess = SessionLocal()
        try:
            return (get_state(sess, TIMEZONE_STATE_KEY) or "").strip()
        finally:
            sess.close()
    except Exception:  # noqa: BLE001
        return ""


def get_app_timezone_name(db: Optional[Session] = None) -> str:
    """
    Resolve active IANA timezone name in priority order:
      1. DB SheetSyncState key ``app:timezone`` (if non-empty & valid ZoneInfo)
      2. ``os.environ.get("TZ")`` (if valid ZoneInfo)
      3. ``get_settings().yaml_config.gsm.timezone`` (if valid ZoneInfo)
      4. ``"UTC"``
    """
    db_tz = _read_db_timezone(db)
    if _valid_zoneinfo(db_tz) is not None:
        return db_tz

    env_tz = (os.environ.get("TZ") or "").strip()
    if _valid_zoneinfo(env_tz) is not None:
        return env_tz

    try:
        gsm_tz = (get_settings().yaml_config.gsm.timezone or "").strip()
    except Exception:  # noqa: BLE001
        gsm_tz = ""
    if _valid_zoneinfo(gsm_tz) is not None:
        return gsm_tz

    return "UTC"


def set_app_timezone_name(db: Session, tz_name: str) -> str:
    """Validate an IANA timezone name and persist it in SheetSyncState."""
    cleaned = (tz_name or "").strip()
    if not cleaned or _valid_zoneinfo(cleaned) is None:
        raise ValueError(f"Invalid IANA timezone: {tz_name!r}")
    from app.sheets.state import set_state

    set_state(db, TIMEZONE_STATE_KEY, cleaned)
    return cleaned


def get_app_zoneinfo(db: Optional[Session] = None) -> ZoneInfo:
    """Return the resolved app-wide ZoneInfo object."""
    return ZoneInfo(get_app_timezone_name(db))


def resolve_timezone(
    tz_name: Optional[str] = None,
    db: Optional[Session] = None,
) -> tuple[str, ZoneInfo]:
    """Resolve an optional override timezone (validating if provided) or app default."""
    cleaned = (tz_name or "").strip()
    if cleaned:
        zi = _valid_zoneinfo(cleaned)
        if zi is None:
            raise ValueError(f"Invalid IANA timezone: {tz_name!r}")
        return cleaned, zi
    resolved = get_app_timezone_name(db)
    return resolved, ZoneInfo(resolved)


def to_local_date(dt: datetime, tz: ZoneInfo) -> date:
    """Convert a UTC (or naive SQLite UTC) datetime into a local calendar date."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz).date()


def local_today(tz: ZoneInfo, now: Optional[datetime] = None) -> date:
    """Return today's local date in ``tz`` (defaulting to current UTC instant)."""
    ref = now if now is not None else datetime.now(timezone.utc)
    return to_local_date(ref, tz)
