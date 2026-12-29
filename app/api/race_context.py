"""Race context endpoint — active contest metadata, auto-detected user ID,
and strictly contest-scoped local unsubmitted points (queue + today's buffers).
"""

from __future__ import annotations

import inspect
import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import AppYamlConfig, get_settings
from app.db.models import HoshiBookBucket, LogEntry
from app.db.session import get_db
from app.sheets.state import get_state
from app.tadoku.client import (
    load_active_contests_state,
    load_cached_registrations,
    normalize_tadoku_language,
    parse_contest_end,
)
from app.tadoku.contest_cache import load_cached_snapshot, resolve_active_contest_id
from app.tadoku.rules import estimate_score, resolve_tadoku_mode

logger = logging.getLogger(__name__)

router = APIRouter()

_UNSUBMITTED_STATUSES = ("pending", "ready", "failed")
_EXCLUDED_STATUSES = frozenset({"skipped", "pushed", "n/a"})


def _parse_contest_start(value: Any) -> Optional[datetime]:
    """Parse a Tadoku contest start date/timestamp into timezone-aware UTC."""
    if not value:
        return None
    if isinstance(value, datetime):
        return (
            value.astimezone(timezone.utc)
            if value.tzinfo
            else value.replace(tzinfo=timezone.utc)
        )
    raw = str(value).strip()
    if not raw:
        return None
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        try:
            return datetime.fromisoformat(raw + "T00:00:00+00:00").astimezone(
                timezone.utc
            )
        except ValueError:
            return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _parse_contest_end_inclusive(value: Any) -> Optional[datetime]:
    """Parse contest end into UTC; bare YYYY-MM-DD covers through 23:59:59.999999Z."""
    end_dt = parse_contest_end(value)
    if end_dt is None:
        return None
    if isinstance(value, str):
        raw = value.strip()
        if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
            return end_dt.replace(microsecond=999999)
    return end_dt


def _to_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _resolve_contest_metadata(
    db: Session,
    *,
    contest_id: Optional[str] = None,
    cfg: Optional[AppYamlConfig] = None,
) -> dict[str, Any]:
    yaml_cfg = cfg or get_settings().yaml_config
    tcfg = yaml_cfg.tadoku
    default_lang = normalize_tadoku_language(tcfg.language_code, default="jpn")

    active_state = load_active_contests_state(db, cfg=tcfg)
    resolved_id = (contest_id or "").strip()
    if not resolved_id:
        resolved_id = str(active_state.get("race_contest_id") or "").strip()
    if not resolved_id:
        resolved_id = resolve_active_contest_id()

    contest_name = ""
    contest_start: Optional[str] = None
    contest_end: Optional[str] = None
    contest_langs: list[str] = []

    # 1. Cached contest snapshot (most accurate start/end/title when cached)
    if resolved_id:
        snap = load_cached_snapshot(resolved_id)
        if isinstance(snap, dict):
            c = snap.get("contest") or {}
            if isinstance(c, dict):
                contest_name = str(c.get("title") or c.get("name") or "").strip()
                if c.get("start"):
                    contest_start = str(c["start"]).strip()
                if c.get("end"):
                    contest_end = str(c["end"]).strip()
                if isinstance(c.get("languages"), list):
                    contest_langs = [
                        str(x).strip() for x in c["languages"] if str(x).strip()
                    ]

    # 2. DB active contests metadata + cached registrations matching contest_id
    candidate_metas: list[dict[str, Any]] = []
    for info in (active_state.get("contests_meta") or {}).values():
        if isinstance(info, dict):
            candidate_metas.append(info)
    for reg in load_cached_registrations(db):
        if isinstance(reg, dict):
            candidate_metas.append(reg)

    if resolved_id:
        for info in candidate_metas:
            if str(info.get("contest_id") or "").strip() != resolved_id:
                continue
            if not contest_name:
                contest_name = str(
                    info.get("contest_name") or info.get("title") or ""
                ).strip()
            if not contest_start and info.get("contest_start"):
                contest_start = str(info["contest_start"]).strip()
            if not contest_end and info.get("contest_end"):
                contest_end = str(info["contest_end"]).strip()
            if not contest_langs and isinstance(info.get("languages"), list):
                contest_langs = [
                    str(x).strip() for x in info["languages"] if str(x).strip()
                ]

    # 3. DB active state race_contest_name / YAML fallback
    if not contest_name:
        if resolved_id and resolved_id == str(active_state.get("race_contest_id") or "").strip():
            contest_name = str(active_state.get("race_contest_name") or "").strip()
    if not contest_name and tcfg.contest:
        yaml_cid = str(tcfg.contest.contest_id or "").strip()
        if not resolved_id or resolved_id == yaml_cid:
            contest_name = str(tcfg.contest.name or "").strip()

    # Language: if contest explicitly specifies a single language, use it; else default (jpn)
    if len(contest_langs) == 1:
        contest_language = normalize_tadoku_language(contest_langs[0], default="jpn")
    else:
        contest_language = default_lang

    return {
        "contest_id": resolved_id or None,
        "contest_name": contest_name or None,
        "contest_start": contest_start,
        "contest_end": contest_end,
        "contest_language": contest_language,
    }


def _resolve_me_user_id(db: Session) -> Optional[str]:
    try:
        from app.tadoku import pull as tadoku_pull

        fn = tadoku_pull.discover_user_id
        try:
            sig = inspect.signature(fn)
            positional = [
                p
                for p in sig.parameters.values()
                if p.kind
                in (
                    inspect.Parameter.POSITIONAL_ONLY,
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                )
            ]
            uid = fn(db) if len(positional) >= 1 else fn()
        except TypeError:
            uid = fn()
        cleaned = str(uid or "").strip()
        return cleaned or None
    except Exception:  # noqa: BLE001
        logger.debug("race_context discover_user_id failed", exc_info=True)
        return None


def _estimate_gsm_buffer(
    db: Session,
    yaml_cfg: AppYamlConfig,
    contest_language: str,
) -> tuple[float, int]:
    """Read-only estimate of unlogged GSM characters in points."""
    gsm_cfg = getattr(yaml_cfg, "gsm", None)
    gsm_lang = normalize_tadoku_language(
        getattr(gsm_cfg, "language", None) or "jpn", default="jpn"
    )
    if gsm_lang != contest_language:
        return 0.0, 0
    if not getattr(gsm_cfg, "enabled", False):
        return 0.0, 0
    try:
        from app.ingest.gsm import build_preview as gsm_build_preview

        preview = gsm_build_preview(db=db)
    except Exception:  # noqa: BLE001
        logger.debug("race_context GSM buffer preview failed", exc_info=True)
        return 0.0, 0

    if not isinstance(preview, dict) or not preview.get("ok"):
        return 0.0, 0

    default_ct = (getattr(gsm_cfg, "content_type", None) or "visual_novel").strip() or "visual_novel"
    entries = preview.get("entries")
    total_chars = 0.0
    if isinstance(entries, list) and entries:
        for item in entries:
            if not isinstance(item, dict):
                continue
            chars = float(item.get("characters") or 0.0)
            if chars <= 0:
                continue
            ct = str(item.get("content_type") or default_ct).strip() or default_ct
            sk = str(item.get("series_key") or "").strip() or None
            mode = resolve_tadoku_mode(db, ct, sk, "gsm", cfg=yaml_cfg)
            if mode == "never":
                continue
            total_chars += chars
    else:
        raw_chars = float(preview.get("total_characters") or 0.0)
        if raw_chars > 0:
            mode = resolve_tadoku_mode(db, default_ct, None, "gsm", cfg=yaml_cfg)
            if mode != "never":
                total_chars = raw_chars

    if total_chars <= 0:
        return 0.0, 0
    score = estimate_score("reading", total_chars, "characters", cfg=yaml_cfg)
    return round(score, 2), int(round(total_chars))


def _estimate_hoshi_buffer(
    db: Session,
    yaml_cfg: AppYamlConfig,
    contest_language: str,
) -> tuple[float, int]:
    """Read-only estimate of unlogged Hoshi reading buckets in points."""
    hoshi_cfg = getattr(yaml_cfg, "hoshi", None)
    hoshi_lang = normalize_tadoku_language(
        getattr(hoshi_cfg, "language", None) or "jpn", default="jpn"
    )
    if hoshi_lang != contest_language:
        return 0.0, 0

    try:
        buckets = (
            db.query(HoshiBookBucket)
            .filter(HoshiBookBucket.pending_chars > 0)
            .all()
        )
    except Exception:  # noqa: BLE001
        logger.debug("race_context Hoshi buffer query failed", exc_info=True)
        return 0.0, 0

    total_chars = 0.0
    for bucket in buckets:
        chars = float(bucket.pending_chars or 0.0)
        if chars <= 0:
            continue
        sk = (bucket.series_key or "").strip() or None
        mode = resolve_tadoku_mode(db, "book", sk, "hoshi", cfg=yaml_cfg)
        if mode == "never":
            continue
        total_chars += chars

    if total_chars <= 0:
        return 0.0, 0
    score = estimate_score("reading", total_chars, "characters", cfg=yaml_cfg)
    return round(score, 2), int(round(total_chars))


def _estimate_abs_buffer(
    db: Session,
    yaml_cfg: AppYamlConfig,
    contest_language: str,
) -> tuple[float, float]:
    """Read-only estimate of unlogged Audiobookshelf pending buckets in points."""
    abs_cfg = getattr(yaml_cfg, "audiobookshelf", None)
    abs_lang = normalize_tadoku_language(
        getattr(abs_cfg, "language", None) or "jpn", default="jpn"
    )
    if abs_lang != contest_language:
        return 0.0, 0.0

    raw_json = get_state(db, "abs:pending_buckets")
    if not raw_json:
        return 0.0, 0.0
    try:
        pending = json.loads(raw_json)
    except (TypeError, ValueError):
        return 0.0, 0.0
    if not isinstance(pending, dict):
        return 0.0, 0.0

    default_ct = (getattr(abs_cfg, "content_type", None) or "audiobook").strip() or "audiobook"
    total_minutes = 0.0
    for item in pending.values():
        if not isinstance(item, dict):
            continue
        secs = float(item.get("pending_seconds") or 0.0)
        if secs <= 0:
            continue
        ct = str(item.get("content_type") or default_ct).strip() or default_ct
        sk = str(item.get("series_key") or "").strip() or None
        mode = resolve_tadoku_mode(db, ct, sk, "audiobookshelf", cfg=yaml_cfg)
        if mode == "never":
            continue
        total_minutes += secs / 60.0

    if total_minutes <= 0:
        return 0.0, 0.0
    score = estimate_score("listening", total_minutes, "minutes", cfg=yaml_cfg)
    return round(score, 2), round(total_minutes, 1)


def _build_scoring_rates(yaml_cfg: AppYamlConfig) -> dict[str, float]:
    """Return effective Tadoku points-per-unit multipliers derived from rules.py & tadoku_scores."""
    return {
        "listening_minutes": estimate_score("listening", 1.0, "minutes", cfg=yaml_cfg),
        "reading_characters": estimate_score("reading", 1.0, "characters", cfg=yaml_cfg),
        "manga_pages": estimate_score("reading", 1.0, "comic_pages", cfg=yaml_cfg),
        "reading_pages": estimate_score("reading", 1.0, "pages", cfg=yaml_cfg),
        "audiobook_minutes": estimate_score(
            "listening", 1.0, "minutes_high_density", cfg=yaml_cfg
        ),
    }


def compute_race_context(
    db: Session,
    *,
    contest_id: Optional[str] = None,
    now: Optional[datetime] = None,
    cfg: Optional[AppYamlConfig] = None,
) -> dict[str, Any]:
    """Compute contest metadata, resolved `me_user_id`, and contest-scoped unsubmitted points."""
    yaml_cfg = cfg or get_settings().yaml_config
    ref_now = _to_utc(now) or datetime.now(timezone.utc)

    meta = _resolve_contest_metadata(db, contest_id=contest_id, cfg=yaml_cfg)
    contest_language = meta["contest_language"]
    start_dt = _parse_contest_start(meta["contest_start"])
    end_dt = _parse_contest_end_inclusive(meta["contest_end"])

    # Contest active today: start <= now <= end (or True when bounds are unknown)
    active_today = True
    if start_dt is not None and ref_now < start_dt:
        active_today = False
    if end_dt is not None and ref_now > end_dt:
        active_today = False

    # Strictly contest-scoped queued logs:
    #   status in ("pending", "ready", "failed"), mode != "never",
    #   normalized language == contest_language, timestamp within [start, end].
    rows = (
        db.query(LogEntry)
        .filter(LogEntry.tadoku_status.in_(_UNSUBMITTED_STATUSES))
        .all()
    )

    queue_score = 0.0
    queue_count = 0
    for entry in rows:
        status = (entry.tadoku_status or "").strip().lower()
        mode = (entry.tadoku_mode or "").strip().lower()
        if status in _EXCLUDED_STATUSES or status not in _UNSUBMITTED_STATUSES:
            continue
        if mode == "never":
            continue

        entry_lang = normalize_tadoku_language(entry.language, default="jpn")
        if entry_lang != contest_language:
            continue

        ts = _to_utc(entry.timestamp)
        if ts is not None:
            if start_dt is not None and ts < start_dt:
                continue
            if end_dt is not None and ts > end_dt:
                continue

        est = float(entry.tadoku_score_estimate or 0.0)
        if est <= 0.0 and float(entry.amount or 0.0) > 0.0:
            est = estimate_score(
                entry.activity or "listening",
                float(entry.amount),
                entry.unit or "minutes",
                cfg=yaml_cfg,
            )
        if est > 0.0:
            queue_score += est
        queue_count += 1

    queue_score = round(queue_score, 2)

    if active_today:
        gsm_score, gsm_chars = _estimate_gsm_buffer(db, yaml_cfg, contest_language)
        hoshi_score, hoshi_chars = _estimate_hoshi_buffer(db, yaml_cfg, contest_language)
        abs_score, abs_minutes = _estimate_abs_buffer(db, yaml_cfg, contest_language)
        total_buffer_score = round(gsm_score + hoshi_score + abs_score, 2)
        buffer_label = "Today's unlogged buffers (GSM / Hoshi / ABS)"
    else:
        gsm_score, gsm_chars = 0.0, 0
        hoshi_score, hoshi_chars = 0.0, 0
        abs_score, abs_minutes = 0.0, 0.0
        total_buffer_score = 0.0
        buffer_label = "Excluded (contest not active today)"

    buffers = {
        "included": active_today,
        "label": buffer_label,
        "gsm_score": gsm_score,
        "gsm_chars": gsm_chars,
        "hoshi_score": hoshi_score,
        "hoshi_chars": hoshi_chars,
        "abs_score": abs_score,
        "abs_minutes": abs_minutes,
        "total_buffer_score": total_buffer_score,
    }

    total_unsubmitted = round(queue_score + total_buffer_score, 2)
    me_user_id = _resolve_me_user_id(db)
    scoring_rates = _build_scoring_rates(yaml_cfg)

    return {
        "contest_id": meta["contest_id"],
        "contest_name": meta["contest_name"],
        "contest_start": meta["contest_start"],
        "contest_end": meta["contest_end"],
        "contest_language": contest_language,
        "contest_active_today": active_today,
        "me_user_id": me_user_id,
        "scoring_rates": scoring_rates,
        "unsubmitted": {
            "queue_score": queue_score,
            "queue_count": queue_count,
            "buffers": buffers,
            "total_unsubmitted_score": total_unsubmitted,
        },
    }


@router.get("/contest/race-context")
def get_race_context(
    contest_id: Optional[str] = Query(
        None, description="Optional contest_id override (defaults to active race contest)"
    ),
    db: Session = Depends(get_db),
):
    """Return active contest context, resolved `me_user_id`, and contest-scoped unsubmitted points."""
    return compute_race_context(db, contest_id=contest_id)
