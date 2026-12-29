"""Logs export (CSV/JSON), bulk operations, and duplicate detection/merge."""

from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Iterator, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Query as SAQuery
from sqlalchemy.orm import Session
from sqlalchemy.sql import operators
from sqlalchemy.sql.elements import UnaryExpression

from app.api.schemas import (
    DuplicateListOut,
    DuplicateLogSummary,
    DuplicatePairOut,
    LogBulkActionBody,
    LogBulkActionOut,
    LogMergeBody,
    LogOut,
)
from app.db.models import LogEntry, utcnow
from app.db.session import get_db
from app.ingest.service import VALID_TADOKU_STATUSES
from app.media.catalog_resolve import normalize_title
from app.tadoku.rules import estimate_score

router = APIRouter(tags=["logs-management"])

_DATE_ONLY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")

EXPORT_COLUMNS = [
    "id",
    "timestamp",
    "content_type",
    "title",
    "season",
    "episode",
    "series_key",
    "source",
    "source_ref",
    "amount",
    "unit",
    "language",
    "activity",
    "tadoku_mode",
    "tadoku_status",
    "tadoku_score_estimate",
    "tadoku_remote_id",
    "watch_ratio",
    "notes",
    "tags",
]

_UNIT_GROUPS: dict[str, str] = {
    "minutes": "time",
    "minutes_high_density": "time",
    "pages": "pages",
    "two_column_pages": "pages",
    "comic_pages": "pages",
    "characters": "characters",
    "sentences": "sentences",
}

_CONTENT_TYPE_DEFAULT_ACTIVITY: dict[str, str] = {
    "book": "reading",
    "manga": "reading",
    "comic": "reading",
    "visual_novel": "reading",
    "game": "reading",
    "anime": "listening",
    "show": "listening",
    "movie": "listening",
    "film": "listening",
    "youtube": "listening",
    "podcast": "listening",
    "audiobook": "listening",
    "study": "study",
}


def _default_activity_for_content_type(content_type: str) -> Optional[str]:
    """Resolve canonical default activity for a content_type (matching Queue inline edit)."""
    ct = (content_type or "").strip().lower()
    if not ct:
        return None
    from app.core.config import get_settings

    defaults = get_settings().yaml_config.content_type_defaults or {}
    if ct in defaults and defaults[ct].activity:
        return str(defaults[ct].activity).strip()
    return _CONTENT_TYPE_DEFAULT_ACTIVITY.get(ct)


def _to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _format_utc_iso(dt: Optional[datetime]) -> str:
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat().replace("+00:00", "Z")


def _parse_date_day(raw: str, param_name: str) -> datetime:
    s = (raw or "").strip()
    m = _DATE_ONLY_RE.match(s)
    if not m:
        raise HTTPException(
            status_code=400,
            detail=f"invalid {param_name}: expected YYYY-MM-DD",
        )
    try:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"invalid {param_name}: {exc}",
        ) from exc


def _parse_date_bound(
    raw: str,
    *,
    param_name: str,
    is_end: bool,
    tz_offset_minutes: Optional[int],
) -> tuple[datetime, bool]:
    """
    Parse YYYY-MM-DD or ISO-8601 datetime into a naive UTC bound.

    Returns ``(utc_dt, exclusive)`` where ``exclusive=True`` means use ``<``
    (for date-only upper bounds covering the entire calendar day).
    """
    s = (raw or "").strip()
    offset_min = int(tz_offset_minutes or 0)
    if _DATE_ONLY_RE.match(s):
        day = _parse_date_day(s, param_name)
        utc_start = day + timedelta(minutes=offset_min)
        if is_end:
            return utc_start + timedelta(days=1), True
        return utc_start, False

    try:
        parsed = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"invalid {param_name}: expected YYYY-MM-DD or ISO datetime",
        ) from exc

    if parsed.tzinfo is not None:
        return _to_naive_utc(parsed), False
    return parsed + timedelta(minutes=offset_min), False


def apply_log_filters(
    query: SAQuery,
    *,
    status: Optional[str] = None,
    content_type: Optional[str] = None,
    source: Optional[str] = None,
    series_key: Optional[str] = None,
    q: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    tz_offset_minutes: Optional[int] = None,
    activity: Optional[str] = None,
    language: Optional[str] = None,
) -> SAQuery:
    """Apply shared filter predicates used by GET /api/logs and GET /api/logs/export."""
    if status and status.strip():
        query = query.filter(LogEntry.tadoku_status == status.strip())
    if content_type and content_type.strip():
        query = query.filter(LogEntry.content_type == content_type.strip())
    if source and source.strip():
        query = query.filter(LogEntry.source == source.strip())
    if series_key and series_key.strip():
        query = query.filter(LogEntry.series_key == series_key.strip())
    if activity and activity.strip():
        query = query.filter(LogEntry.activity == activity.strip())
    if language and language.strip():
        query = query.filter(
            func.lower(LogEntry.language) == language.strip().lower()
        )
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                LogEntry.title.ilike(like),
                LogEntry.series_key.ilike(like),
                LogEntry.notes.ilike(like),
                LogEntry.tags.ilike(like),
            )
        )
    if date and date.strip():
        day = _parse_date_day(date, "date")
        offset_min = int(tz_offset_minutes or 0)
        start_utc = day + timedelta(minutes=offset_min)
        end_utc = start_utc + timedelta(days=1)
        query = query.filter(
            LogEntry.timestamp >= start_utc,
            LogEntry.timestamp < end_utc,
        )
    else:
        if date_from and date_from.strip():
            start_utc, _ = _parse_date_bound(
                date_from,
                param_name="date_from",
                is_end=False,
                tz_offset_minutes=tz_offset_minutes,
            )
            query = query.filter(LogEntry.timestamp >= start_utc)
        if date_to and date_to.strip():
            end_utc, exclusive = _parse_date_bound(
                date_to,
                param_name="date_to",
                is_end=True,
                tz_offset_minutes=tz_offset_minutes,
            )
            if exclusive:
                query = query.filter(LogEntry.timestamp < end_utc)
            else:
                query = query.filter(LogEntry.timestamp <= end_utc)
    return query


def _mark_sheets_dirty_safe(db: Session) -> None:
    try:
        from app.sheets.state import mark_sheets_dirty

        mark_sheets_dirty(db)
    except Exception:  # noqa: BLE001
        pass


def _export_row_dict(entry: LogEntry) -> dict:
    return {
        "id": entry.id,
        "timestamp": _format_utc_iso(entry.timestamp),
        "content_type": entry.content_type,
        "title": entry.title,
        "season": entry.season,
        "episode": entry.episode,
        "series_key": entry.series_key,
        "source": entry.source,
        "source_ref": entry.source_ref,
        "amount": entry.amount,
        "unit": entry.unit,
        "language": entry.language,
        "activity": entry.activity,
        "tadoku_mode": entry.tadoku_mode,
        "tadoku_status": entry.tadoku_status,
        "tadoku_score_estimate": entry.tadoku_score_estimate,
        "tadoku_remote_id": entry.tadoku_remote_id,
        "watch_ratio": entry.watch_ratio,
        "notes": entry.notes,
        "tags": entry.tags,
    }


EXPORT_BATCH_SIZE = 500


def _is_descending_query(ordered_query: SAQuery) -> bool:
    clauses = getattr(ordered_query, "_order_by_clauses", ()) or ()
    if not clauses:
        return True
    first = clauses[0]
    if isinstance(first, UnaryExpression):
        return first.modifier is operators.desc_op
    return False


def _iter_rows_batched(
    ordered_query: SAQuery,
    batch_size: Optional[int] = None,
    *,
    descending: Optional[bool] = None,
) -> Iterator[LogEntry]:
    """Keyset-paginate an ordered LogEntry query on (timestamp, id) without OFFSET."""
    size = max(1, int(EXPORT_BATCH_SIZE if batch_size is None else batch_size))
    is_desc = _is_descending_query(ordered_query) if descending is None else bool(descending)
    cursor: Optional[tuple[datetime, int]] = None

    while True:
        page_query = ordered_query
        if cursor is not None:
            last_ts, last_id = cursor
            if is_desc:
                page_query = page_query.filter(
                    or_(
                        LogEntry.timestamp < last_ts,
                        and_(LogEntry.timestamp == last_ts, LogEntry.id < last_id),
                    )
                )
            else:
                page_query = page_query.filter(
                    or_(
                        LogEntry.timestamp > last_ts,
                        and_(LogEntry.timestamp == last_ts, LogEntry.id > last_id),
                    )
                )
        batch = page_query.limit(size).all()
        if not batch:
            break
        yield from batch
        if len(batch) < size:
            break
        last = batch[-1]
        cursor = (last.timestamp, last.id)


_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


def _sanitize_csv_cell(value: object) -> object:
    """Neutralize spreadsheet formula injection on exported CSV string cells."""
    if value is None:
        return ""
    if isinstance(value, str) and value:
        stripped = value.lstrip(" \t\r\n")
        if value[0] in _CSV_FORMULA_PREFIXES or (
            stripped and stripped[0] in _CSV_FORMULA_PREFIXES
        ):
            return "'" + value
    return value


def _stream_csv(ordered_query: SAQuery, *, descending: bool = True) -> Iterator[str]:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(EXPORT_COLUMNS)
    yield buf.getvalue()
    buf.seek(0)
    buf.truncate(0)

    for entry in _iter_rows_batched(ordered_query, descending=descending):
        row = _export_row_dict(entry)
        writer.writerow([_sanitize_csv_cell(row[col]) for col in EXPORT_COLUMNS])
        yield buf.getvalue()
        buf.seek(0)
        buf.truncate(0)


def _stream_json(ordered_query: SAQuery, *, descending: bool = True) -> Iterator[str]:
    yield "["
    first = True
    for entry in _iter_rows_batched(ordered_query, descending=descending):
        prefix = "" if first else ",\n"
        first = False
        yield prefix + json.dumps(_export_row_dict(entry), ensure_ascii=False)
    yield "]"


@router.get("/logs/export")
def export_logs(
    db: Session = Depends(get_db),
    format: str = Query("csv", description="Export format: csv or json"),
    status: Optional[str] = Query(None, alias="tadoku_status"),
    content_type: Optional[str] = None,
    source: Optional[str] = None,
    series_key: Optional[str] = None,
    q: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    tz_offset_minutes: Optional[int] = Query(None, ge=-840, le=840),
    activity: Optional[str] = None,
    language: Optional[str] = None,
):
    """Stream all logs matching active filters as CSV or JSON (no 500-row cap)."""
    fmt = (format or "csv").strip().lower()
    if fmt not in ("csv", "json"):
        raise HTTPException(
            status_code=400,
            detail="invalid format: expected 'csv' or 'json'",
        )

    query = apply_log_filters(
        db.query(LogEntry),
        status=status,
        content_type=content_type,
        source=source,
        series_key=series_key,
        q=q,
        date=date,
        date_from=date_from,
        date_to=date_to,
        tz_offset_minutes=tz_offset_minutes,
        activity=activity,
        language=language,
    )
    ordered = query.order_by(LogEntry.timestamp.desc(), LogEntry.id.desc())

    stamp = utcnow().strftime("%Y%m%d")
    suffix = ""
    if date and date.strip():
        suffix = f"-{re.sub(r'[^0-9-]', '', date.strip())}"
    elif content_type and content_type.strip():
        suffix = f"-{re.sub(r'[^a-z0-9_-]', '', content_type.strip().lower())}"
    filename = f"immersion-logs{suffix}-{stamp}.{fmt}"

    if fmt == "csv":
        return StreamingResponse(
            _stream_csv(ordered, descending=True),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
            },
        )
    return StreamingResponse(
        _stream_json(ordered, descending=True),
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.post("/logs/bulk", response_model=LogBulkActionOut)
def bulk_logs_action(body: LogBulkActionBody, db: Session = Depends(get_db)):
    """Bulk relink series_key, change content_type/tadoku_status, or delete selected logs."""
    action = (body.action or "").strip().lower()
    if action not in ("relink", "set_type", "set_status", "delete"):
        raise HTTPException(
            status_code=400,
            detail=f"invalid bulk action: {action}",
        )

    target_series_key: Optional[str] = None
    target_content_type: Optional[str] = None
    target_status: Optional[str] = None

    if action == "relink":
        target_series_key = (body.series_key or "").strip()
        if not target_series_key:
            raise HTTPException(
                status_code=400,
                detail="series_key is required for relink action",
            )
    elif action == "set_type":
        target_content_type = (body.content_type or "").strip()
        if not target_content_type:
            raise HTTPException(
                status_code=400,
                detail="content_type is required for set_type action",
            )
    elif action == "set_status":
        target_status = (body.tadoku_status or "").strip().lower()
        if target_status not in VALID_TADOKU_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=f"invalid tadoku_status: {target_status}",
            )

    unique_ids = list(dict.fromkeys(body.ids))
    entries = db.query(LogEntry).filter(LogEntry.id.in_(unique_ids)).all()
    found_ids = {e.id for e in entries}
    missing_ids = [i for i in unique_ids if i not in found_ids]

    updated = 0
    deleted = 0
    now = utcnow()

    if action == "delete":
        for entry in entries:
            db.delete(entry)
            deleted += 1
    elif action == "relink":
        for entry in entries:
            if (entry.series_key or "") != target_series_key:
                entry.series_key = target_series_key
                entry.updated_at = now
                updated += 1
    elif action == "set_type":
        target_type_key = target_content_type.lower()
        mapped_activity = _default_activity_for_content_type(target_type_key)
        for entry in entries:
            changed = False
            type_changed = (entry.content_type or "").strip().lower() != target_type_key
            if entry.content_type != target_content_type:
                entry.content_type = target_content_type
                changed = True
            if type_changed and mapped_activity and entry.activity != mapped_activity:
                entry.activity = mapped_activity
                changed = True
            new_score = estimate_score(entry.activity, entry.amount, entry.unit)
            if entry.tadoku_score_estimate != new_score:
                entry.tadoku_score_estimate = new_score
                changed = True
            if changed:
                entry.updated_at = now
                updated += 1
    elif action == "set_status":
        for entry in entries:
            status_before = entry.tadoku_status
            changed = False
            if entry.tadoku_status != target_status:
                entry.tadoku_status = target_status
                changed = True
            if target_status == "skipped" and entry.tadoku_mode != "never":
                entry.tadoku_mode = "never"
                changed = True
            elif target_status == "ready" and entry.tadoku_mode == "never":
                entry.tadoku_mode = "auto"
                changed = True
            elif target_status == "pending" and entry.tadoku_mode == "never":
                entry.tadoku_mode = "pending"
                changed = True
            if status_before == "pushed" and target_status != "pushed" and entry.tadoku_remote_id:
                entry.tadoku_remote_id = None
                changed = True
            if changed:
                entry.updated_at = now
                updated += 1

    if updated or deleted:
        db.commit()
        _mark_sheets_dirty_safe(db)

    return LogBulkActionOut(
        ok=True,
        action=action,
        matched=len(entries),
        updated=updated,
        deleted=deleted,
        missing_ids=missing_ids,
    )


def _units_compatible(unit_a: str, unit_b: str) -> bool:
    ua = (unit_a or "").strip().lower()
    ub = (unit_b or "").strip().lower()
    if ua == ub:
        return True
    ga = _UNIT_GROUPS.get(ua)
    gb = _UNIT_GROUPS.get(ub)
    return bool(ga and gb and ga == gb)


def _keep_rank(entry: LogEntry) -> tuple:
    """Higher tuple = better candidate to keep during duplicate merge."""
    pushed = 1 if (entry.tadoku_status == "pushed" or bool(entry.tadoku_remote_id)) else 0
    ready = 1 if entry.tadoku_status == "ready" else 0
    has_remote = 1 if entry.tadoku_remote_id else 0
    has_series = 1 if (entry.series_key or "").strip() else 0
    has_ep = 1 if (entry.episode is not None or entry.season is not None) else 0
    has_notes = 1 if (entry.notes or "").strip() else 0
    return (pushed, has_remote, ready, has_series, has_ep, has_notes, float(entry.amount or 0), -entry.id)


def _classify_duplicate_pair(
    a: LogEntry,
    b: LogEntry,
    *,
    window_hours: float,
    tolerance: float,
    cross_source_only: bool,
) -> Optional[tuple[str, float]]:
    """Return ``(reason, time_diff_minutes)`` if (a, b) is a candidate duplicate pair."""
    src_a = (a.source or "").strip().lower()
    src_b = (b.source or "").strip().lower()
    cross_source = src_a != src_b
    if cross_source_only and not cross_source:
        return None

    # Must match content_type unless they share an exact series_key
    sk_a = (a.series_key or "").strip().lower()
    sk_b = (b.series_key or "").strip().lower()
    same_series = bool(sk_a and sk_b and sk_a == sk_b)
    if (a.content_type or "").lower() != (b.content_type or "").lower() and not same_series:
        return None

    # Time proximity: within window_hours OR same UTC calendar day
    ts_a = _to_naive_utc(a.timestamp)
    ts_b = _to_naive_utc(b.timestamp)
    diff_sec = abs((ts_a - ts_b).total_seconds())
    same_day = ts_a.date() == ts_b.date()
    if diff_sec > window_hours * 3600.0 and not same_day:
        return None

    # Season/episode guard: distinct episodes of the same show are NOT duplicates
    if a.season is not None and b.season is not None and a.season != b.season:
        return None
    if a.episode is not None and b.episode is not None and a.episode != b.episode:
        return None

    same_episode = (
        a.episode is not None
        and b.episode is not None
        and a.episode == b.episode
        and (a.season is None or b.season is None or a.season == b.season)
    )

    amt_a = float(a.amount or 0.0)
    amt_b = float(b.amount or 0.0)
    max_amt = max(amt_a, amt_b, 1e-9)
    rel_diff = abs(amt_a - amt_b) / max_amt
    units_ok = _units_compatible(a.unit, b.unit)

    reasons: list[str] = []
    if cross_source:
        reasons.append(f"cross-source ({a.source} vs {b.source})")
    else:
        reasons.append(f"same-source ({a.source})")

    if same_episode:
        if a.season is not None:
            reasons.append(f"same S{a.season:02d}E{a.episode:02d}")
        else:
            reasons.append(f"same ep/vol {a.episode}")
        return ", ".join(reasons), round(diff_sec / 60.0, 1)

    if not units_ok:
        return None

    # For same-source pairs without matching episode, require tight amount match to avoid
    # false-flagging distinct same-day sessions of the same book/game.
    eff_tol = tolerance if cross_source else min(tolerance, 0.05)
    near_abs = cross_source and _UNIT_GROUPS.get((a.unit or "").lower()) in ("time", "pages") and abs(amt_a - amt_b) <= 2.0
    if rel_diff <= eff_tol or near_abs:
        if abs(amt_a - amt_b) < 1e-6:
            reasons.append(f"identical amount ({amt_a:g} {a.unit})")
        else:
            reasons.append(f"similar amount ({amt_a:g} vs {amt_b:g} {a.unit})")
        return ", ".join(reasons), round(diff_sec / 60.0, 1)

    return None


@router.get("/logs/duplicates", response_model=DuplicateListOut)
def find_duplicate_logs(
    db: Session = Depends(get_db),
    window_hours: float = Query(24.0, ge=1.0, le=168.0),
    tolerance: float = Query(0.25, ge=0.0, le=1.0),
    cross_source_only: bool = Query(False),
    limit: int = Query(100, ge=1, le=500),
):
    """Detect candidate cross-source / same-day duplicate log pairs."""
    entries = (
        db.query(LogEntry)
        .order_by(LogEntry.timestamp.desc(), LogEntry.id.desc())
        .all()
    )
    buckets: dict[str, list[LogEntry]] = defaultdict(list)
    for entry in entries:
        sk = (entry.series_key or "").strip().lower()
        if sk:
            buckets[f"sk:{sk}"].append(entry)
        nt = normalize_title(entry.title or "")
        if nt:
            buckets[f"t:{nt}"].append(entry)

    # Max possible gap when same_day holds is 24h; otherwise window_hours
    scan_max_sec = max(window_hours, 24.0) * 3600.0
    seen_pairs: set[tuple[int, int]] = set()
    pairs: list[DuplicatePairOut] = []

    for group in buckets.values():
        if len(group) < 2:
            continue
        # group is sorted by timestamp desc
        for i in range(len(group)):
            a = group[i]
            ts_a = _to_naive_utc(a.timestamp)
            for j in range(i + 1, len(group)):
                b = group[j]
                ts_b = _to_naive_utc(b.timestamp)
                if (ts_a - ts_b).total_seconds() > scan_max_sec:
                    break
                pair_key = (min(a.id, b.id), max(a.id, b.id))
                if pair_key in seen_pairs:
                    continue
                res = _classify_duplicate_pair(
                    a,
                    b,
                    window_hours=window_hours,
                    tolerance=tolerance,
                    cross_source_only=cross_source_only,
                )
                if res is None:
                    continue
                seen_pairs.add(pair_key)
                reason, diff_min = res
                keep_entry, drop_entry = (a, b) if _keep_rank(a) >= _keep_rank(b) else (b, a)
                pairs.append(
                    DuplicatePairOut(
                        log_a=DuplicateLogSummary.model_validate(a),
                        log_b=DuplicateLogSummary.model_validate(b),
                        suggested_keep_id=keep_entry.id,
                        suggested_drop_id=drop_entry.id,
                        cross_source=(a.source or "").lower() != (b.source or "").lower(),
                        reason=reason,
                        time_diff_minutes=diff_min,
                    )
                )

    # Sort cross-source first, then most recent timestamp
    pairs.sort(
        key=lambda p: (
            0 if p.cross_source else 1,
            -_to_naive_utc(p.log_a.timestamp).timestamp(),
            -p.log_a.id,
        )
    )
    total = len(pairs)
    return DuplicateListOut(pairs=pairs[:limit], total=total)


def _combine_notes(keep_notes: Optional[str], drop_notes: Optional[str]) -> Optional[str]:
    a = (keep_notes or "").strip()
    b = (drop_notes or "").strip()
    if not a and not b:
        return None
    if not a:
        return b
    if not b:
        return a
    if a.casefold() == b.casefold():
        return a
    # Check segment-level deduplication (split on ' | ' or newlines)
    a_parts = [p.strip() for p in re.split(r"\s*\|\s*|\r?\n", a) if p.strip()]
    b_parts = [p.strip() for p in re.split(r"\s*\|\s*|\r?\n", b) if p.strip()]
    seen = {p.casefold() for p in a_parts}
    merged = list(a_parts)
    for part in b_parts:
        if part.casefold() not in seen:
            seen.add(part.casefold())
            merged.append(part)
    return " | ".join(merged) if merged else None


def _combine_tags(keep_tags: Optional[str], drop_tags: Optional[str]) -> Optional[str]:
    parts: list[str] = []
    seen: set[str] = set()
    for raw in (keep_tags, drop_tags):
        if not raw:
            continue
        for token in re.split(r"[,;]+", raw):
            t = token.strip()
            if not t:
                continue
            key = t.casefold()
            if key not in seen:
                seen.add(key)
                parts.append(t)
    return ", ".join(parts) if parts else None


@router.post("/logs/merge", response_model=LogOut)
def merge_logs(body: LogMergeBody, db: Session = Depends(get_db)):
    """
    Merge two duplicate logs: retain keep_id, delete drop_id.

    - Preserves tadoku_remote_id and tadoku_status='pushed' if either log was pushed.
    - Combines non-empty notes and tags without duplicating identical text.
    - Copies missing series_key/season/episode/watch_ratio from drop_id if absent on keep_id.
    - Marks Google Sheets dirty.
    """
    if body.keep_id == body.drop_id:
        raise HTTPException(
            status_code=400,
            detail="keep_id and drop_id must be different",
        )
    keep = db.get(LogEntry, body.keep_id)
    if not keep:
        raise HTTPException(status_code=404, detail=f"keep_id {body.keep_id} not found")
    drop = db.get(LogEntry, body.drop_id)
    if not drop:
        raise HTTPException(status_code=404, detail=f"drop_id {body.drop_id} not found")

    # Preserve Tadoku pushed state & remote ID if either log was pushed
    if drop.tadoku_remote_id and not keep.tadoku_remote_id:
        keep.tadoku_remote_id = drop.tadoku_remote_id
    if drop.tadoku_status == "pushed" and keep.tadoku_status != "pushed":
        keep.tadoku_status = "pushed"

    # Preserve structural metadata if missing on keep
    if not (keep.series_key or "").strip() and (drop.series_key or "").strip():
        keep.series_key = drop.series_key
    if keep.season is None and drop.season is not None:
        keep.season = drop.season
    if keep.episode is None and drop.episode is not None:
        keep.episode = drop.episode
    if keep.watch_ratio is None and drop.watch_ratio is not None:
        keep.watch_ratio = drop.watch_ratio

    # Combine non-empty notes & tags without duplicating identical text
    keep.notes = _combine_notes(keep.notes, drop.notes)
    keep.tags = _combine_tags(keep.tags, drop.tags)
    keep.updated_at = utcnow()

    db.delete(drop)
    db.commit()
    db.refresh(keep)
    _mark_sheets_dirty_safe(db)

    from app.api.routes import _log_out

    return _log_out(keep)
