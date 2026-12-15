from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import LogEntry
from app.ingest.service import DuplicateLogError, create_log

_WATCH_SOURCES = ("plex", "jellyfin")
_DEDUP_WINDOW = timedelta(days=7)


class PlexWatchEvent(BaseModel):
    """Normalized Plex/Tautulli watch payload."""

    rating_key: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    grandparent_title: Optional[str] = None  # show name
    library_name: str = ""
    media_type: str = "episode"  # episode | movie
    duration_ms: Optional[float] = None
    view_offset_ms: Optional[float] = None
    progress_percent: Optional[float] = None  # 0-100 or 0-1
    progress_ratio: Optional[float] = None  # unambiguous 0-1 ratio (preferred by _ratio)
    watched: bool = False
    finished_at: Optional[datetime] = None
    year: Optional[int] = None
    season_num: Optional[int] = None
    episode_num: Optional[int] = None
    username: Optional[str] = None
    user_id: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_user_fields(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value
        out = dict(value)
        account = out.get("Account") or out.get("account")
        account_title = None
        account_id = None
        if isinstance(account, dict):
            account_title = _first_clean(
                account.get("title"), account.get("username"), account.get("name")
            )
            account_id = _first_clean(account.get("id"))

        raw_username = _first_clean(
            out.get("username"),
            out.get("user"),
            out.get("NotificationUsername"),
            out.get("Username"),
            out.get("UserName"),
            account_title,
        )
        raw_user_id = _first_clean(
            out.get("user_id"),
            out.get("userId"),
            out.get("UserId"),
            account_id,
        )
        out["username"] = str(raw_username).strip() if raw_username is not None else None
        out["user_id"] = str(raw_user_id).strip() if raw_user_id is not None else None
        if out["username"] == "":
            out["username"] = None
        if out["user_id"] == "":
            out["user_id"] = None
        if out.get("progress_ratio") is None and _clean_tautulli(out.get("action")) is not None:
            raw_pct = _first_clean(out.get("progress_percent"), out.get("progress"))
            if raw_pct is not None:
                try:
                    out["progress_ratio"] = max(0.0, min(1.0, float(raw_pct) / 100.0))
                except (TypeError, ValueError):
                    pass
        return out


class PlexIngestResult(BaseModel):
    accepted: bool
    reason: str
    log_id: Optional[int] = None


def _recent_watch_duplicate(
    db: Session,
    *,
    rating_key: str,
    series_key: Optional[str],
    season: Optional[int],
    episode: Optional[int],
    when: Optional[datetime],
    movie: bool,
) -> Optional[LogEntry]:
    """Same Plex/Jellyfin watch already logged in the last week."""
    ts = when or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    q = db.query(LogEntry).filter(
        LogEntry.source.in_(_WATCH_SOURCES),
        LogEntry.timestamp >= ts - _DEDUP_WINDOW,
    )
    clauses = []
    key = (rating_key or "").strip()
    if key:
        clauses.append(
            or_(
                LogEntry.source_ref == key,
                LogEntry.source_ref.startswith(f"{key}:"),
            )
        )
    sk = (series_key or "").strip()
    if sk and movie:
        clauses.append(
            and_(
                LogEntry.series_key == sk,
                LogEntry.season.is_(None),
                LogEntry.episode.is_(None),
            )
        )
    elif sk and episode is not None:
        clauses.append(
            and_(
                LogEntry.series_key == sk,
                LogEntry.season == season,
                LogEntry.episode == episode,
            )
        )
    if not clauses:
        return None
    return q.filter(or_(*clauses)).order_by(LogEntry.id.desc()).first()


def _ratio(event: PlexWatchEvent) -> float:
    if event.progress_ratio is not None:
        return max(0.0, min(1.0, event.progress_ratio))
    if event.progress_percent is not None:
        p = event.progress_percent
        return max(0.0, min(1.0, p / 100.0 if p > 1.0 else p))
    if event.duration_ms and event.view_offset_ms is not None and event.duration_ms > 0:
        return max(0.0, min(1.0, event.view_offset_ms / event.duration_ms))
    if event.watched:
        return 1.0
    return 0.0


def _user_allowed(event: PlexWatchEvent, cfg: Any) -> bool:
    raw_allowlist = getattr(cfg, "user_allowlist", None) or []
    allowlist = {
        str(item).strip().casefold()
        for item in raw_allowlist
        if item is not None and str(item).strip()
    }
    if not allowlist:
        return True
    candidates = {
        str(val).strip().casefold()
        for val in (event.username, event.user_id)
        if val is not None and str(val).strip()
    }
    return bool(candidates & allowlist)


def map_content_type(library_name: str, media_type: str, cfg: Any = None) -> str:
    cfg = cfg or get_settings().yaml_config.plex
    if library_name in cfg.library_map:
        return cfg.library_map[library_name]
    if media_type == "movie":
        return "show"
    return "anime"


def _clean_tautulli(val: Any) -> Any:
    """Drop unreplaced Tautulli template tokens like '{rating_key}'."""
    if val is None:
        return None
    if isinstance(val, str):
        s = val.strip()
        if not s or (s.startswith("{") and s.endswith("}") and " " not in s):
            return None
        return s
    return val


def _first_clean(*values: Any) -> Any:
    for val in values:
        cleaned = _clean_tautulli(val)
        if cleaned is not None:
            return cleaned
    return None


def _parse_duration_ms(duration: Any) -> Optional[float]:
    """Tautulli may send minutes, ms, seconds, or mm:ss / hh:mm:ss."""
    if duration is None:
        return None
    if isinstance(duration, (int, float)):
        d = float(duration)
        if d > 10000:  # ms
            return d
        if d > 300:  # likely seconds for long media
            return d * 1000.0
        return d * 60_000.0  # minutes
    s = str(duration).strip()
    if not s:
        return None
    if ":" in s:
        parts = [float(p) for p in s.split(":")]
        if len(parts) == 3:
            h, m, sec = parts
            return ((h * 60 + m) * 60 + sec) * 1000.0
        if len(parts) == 2:
            m, sec = parts
            return (m * 60 + sec) * 1000.0
    try:
        return _parse_duration_ms(float(s))
    except (TypeError, ValueError):
        return None


def _parse_intish(val: Any) -> Optional[int]:
    val = _clean_tautulli(val)
    if val is None or val == "":
        return None
    try:
        return int(float(str(val).strip()))
    except (TypeError, ValueError):
        return None


def from_tautulli_webhook(payload: dict[str, Any]) -> PlexWatchEvent:
    """
    Accept common Tautulli webhook shapes (custom JSON body or nested data)
    as well as Plex webhook payloads with Account/Metadata blocks.
    """
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    meta = payload.get("Metadata") if isinstance(payload.get("Metadata"), dict) else {}
    # nested tautulli often uses action + media fields
    action = str(_first_clean(payload.get("action"), data.get("action")) or "").lower()
    plex_event = str(_first_clean(payload.get("event"), data.get("event")) or "").lower()
    watched_raw = _first_clean(
        data.get("watched"),
        payload.get("watched") if data is not payload else None,
    )
    if isinstance(watched_raw, str):
        watched_flag = watched_raw.strip().lower() in ("1", "true", "yes", "watched")
    else:
        watched_flag = bool(watched_raw)
    watched = action in ("watched", "on_watched") or plex_event == "media.scrobble" or watched_flag

    progress = _first_clean(
        data.get("progress_percent"),
        data.get("progress"),
        payload.get("progress_percent") if data is not payload else None,
        payload.get("progress") if data is not payload else None,
    )
    if progress is not None:
        try:
            progress = float(progress)
        except (TypeError, ValueError):
            progress = None

    duration_ms = _parse_duration_ms(
        _first_clean(data.get("duration"), data.get("duration_ms"), meta.get("duration"))
    )
    raw_offset = _first_clean(data.get("view_offset_ms"), meta.get("viewOffset"))
    view_offset_ms: Optional[float] = None
    if raw_offset is not None:
        try:
            view_offset_ms = float(raw_offset)
        except (TypeError, ValueError):
            view_offset_ms = None

    rating_key = str(
        _first_clean(
            data.get("rating_key"),
            data.get("ratingKey"),
            data.get("session_key"),
            data.get("id"),
            meta.get("ratingKey"),
        )
        or ""
    )
    title = str(
        _first_clean(data.get("title"), data.get("full_title"), meta.get("title"))
        or "Unknown"
    )
    show = _first_clean(
        data.get("grandparent_title"),
        data.get("show_name"),
        meta.get("grandparentTitle"),
    )
    library = str(
        _first_clean(
            data.get("library_name"),
            data.get("section_name"),
            meta.get("librarySectionTitle"),
        )
        or ""
    )
    media_type = str(
        _first_clean(data.get("media_type"), data.get("type"), meta.get("type"))
        or "episode"
    )
    season = _parse_intish(
        _first_clean(data.get("season_num"), data.get("season"), meta.get("parentIndex"))
    )
    episode = _parse_intish(
        _first_clean(
            data.get("episode_num"),
            data.get("episode"),
            data.get("media_index"),
            meta.get("index"),
        )
    )

    account = (
        payload.get("Account")
        or data.get("Account")
        or payload.get("account")
        or data.get("account")
    )
    account_title = None
    account_id = None
    if isinstance(account, dict):
        account_title = _first_clean(
            account.get("title"), account.get("username"), account.get("name")
        )
        account_id = _first_clean(account.get("id"))

    raw_username = _first_clean(
        data.get("username"),
        data.get("user"),
        payload.get("username"),
        payload.get("user"),
        account_title,
    )
    raw_user_id = _first_clean(
        data.get("user_id"),
        data.get("userId"),
        payload.get("user_id"),
        payload.get("userId"),
        account_id,
    )

    progress_ratio = (
        max(0.0, min(1.0, progress / 100.0)) if progress is not None else None
    )

    event = PlexWatchEvent(
        rating_key=rating_key or title,
        title=title,
        grandparent_title=str(show) if show else None,
        library_name=library,
        media_type=media_type,
        duration_ms=duration_ms,
        view_offset_ms=view_offset_ms,
        progress_percent=progress,
        progress_ratio=progress_ratio,
        watched=watched,
        finished_at=datetime.now(timezone.utc),
        season_num=season,
        episode_num=episode,
        username=str(raw_username) if raw_username is not None else None,
        user_id=str(raw_user_id) if raw_user_id is not None else None,
    )
    return event


def ingest_plex_watch(
    db: Session,
    event: PlexWatchEvent,
    *,
    source: str = "plex",
    cfg: Any = None,
) -> PlexIngestResult:
    cfg = cfg or get_settings().yaml_config.plex
    if not _user_allowed(event, cfg):
        return PlexIngestResult(accepted=False, reason="user_not_allowed")
    ratio = _ratio(event)
    if not event.watched and ratio < cfg.watch_threshold:
        return PlexIngestResult(
            accepted=False,
            reason=f"below_threshold:{ratio:.3f}<{cfg.watch_threshold}",
        )

    content_type = map_content_type(event.library_name, event.media_type, cfg)
    series = event.grandparent_title or event.title
    from app.media.catalog_resolve import resolve_series

    # Alias / display_title from Catalog: links Plex English names → manual series_key
    key_ct = content_type if content_type != "show" else "anime"
    resolved = resolve_series(db, key_ct, series)
    # Keep mapped library content_type (anime vs show) unless catalog forces another
    if resolved.catalog and resolved.catalog.content_type:
        content_type = resolved.catalog.content_type
    series_key = resolved.series_key
    title = resolved.display_title

    if event.duration_ms and event.duration_ms > 0:
        amount = round(event.duration_ms / 60_000.0, 3)
    else:
        amount = 0.0

    source_ref = f"{event.rating_key}:{event.finished_at.date().isoformat() if event.finished_at else 'na'}"
    season = event.season_num
    episode = event.episode_num
    # Movies are single works — drop Plex S00E00 / index noise
    is_movie = (content_type or "").strip().lower() in ("movie", "film") or (
        event.media_type or ""
    ).strip().lower() == "movie"
    if is_movie and amount <= 0:
        return PlexIngestResult(accepted=False, reason="missing_movie_duration")
    if is_movie:
        season = None
        episode = None
    existing = _recent_watch_duplicate(
        db,
        rating_key=event.rating_key,
        series_key=series_key,
        season=season,
        episode=episode,
        when=event.finished_at,
        movie=is_movie,
    )
    if existing:
        return PlexIngestResult(accepted=False, reason="duplicate", log_id=existing.id)
    notes = (
        f"library={event.library_name}; ratio={ratio:.3f}; ep_title={event.title}; "
        f"{source}_title={series}; match={resolved.matched_by}"
    )

    # Language from library map (TV Shows → en) so Progress can hide non-JP media
    lib_lang = ""
    try:
        lib_lang = (cfg.library_language or {}).get(event.library_name or "", "") or ""
    except Exception:  # noqa: BLE001
        lib_lang = ""
    if not lib_lang:
        # Heuristic: non-anime libraries default to English unless name suggests JP
        ln = (event.library_name or "").lower()
        if any(x in ln for x in ("anime", "animoo", "jdrama", "japanese", "jp ")):
            lib_lang = "ja"
        elif any(x in ln for x in ("tv", "movie", "film", "shows", "netflix", "western")):
            lib_lang = "en"
        else:
            lib_lang = "ja"

    tadoku_mode_override = None
    if source == "jellyfin" and lib_lang == "ja" and not (resolved.catalog and resolved.catalog.tadoku_override):
        from app.sheets.state import get_state

        if get_state(db, "jellyfin:auto_japanese") != "0":
            tadoku_mode_override = "auto"

    try:
        entry = create_log(
            db,
            content_type=content_type,
            title=title,
            source=source,
            amount=amount if amount > 0 else 24.0,  # fallback ~episode
            unit="minutes",
            series_key=series_key,
            source_ref=source_ref,
            notes=notes,
            timestamp=event.finished_at,
            watch_ratio=ratio if ratio > 0 else 1.0,
            season=season,
            episode=episode,
            language=lib_lang or None,
            tadoku_mode_override=tadoku_mode_override,
        )
    except DuplicateLogError as dup:
        return PlexIngestResult(accepted=False, reason="duplicate", log_id=dup.existing.id)

    return PlexIngestResult(accepted=True, reason="logged", log_id=entry.id)
