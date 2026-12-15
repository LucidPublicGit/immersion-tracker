from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import LogEntry
from app.ingest.service import DuplicateLogError, create_log


class YouTubeWatchEvent(BaseModel):
    video_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    channel_id: str = ""
    channel_title: str = ""
    duration_seconds: float = Field(..., ge=0)
    watched_seconds: float = Field(..., ge=0)
    ratio: Optional[float] = None
    url: Optional[str] = None
    finished_at: Optional[datetime] = None
    # Signed-in YouTube account that watched (not the video uploader)
    viewer_channel_id: str = ""
    viewer_handle: str = ""
    # "history" = user-approved log from YouTube watch history (catch-up / any device)
    import_source: Optional[str] = None
    # Explicit user-edited partial duration (minutes) for history imports (e.g. partial VOD/stream)
    partial_minutes: Optional[float] = None
    # Explicit rewatch opt-in (e.g. Force-Queue on a new UTC day); auto-tracking stays once-ever
    allow_rewatch: bool = False
    # Optional client-classified language & content metadata
    detected_language: Optional[str] = None
    language_confidence: Optional[str] = None
    language_reason: Optional[str] = None
    category: Optional[str] = None
    is_short: Optional[bool] = None
    # Mobile/TV history rows frequently omit percentDurationWatched. Only honored with
    # import_source="history_autoscan": skips completion threshold, lands as pending.
    progress_unknown: bool = False
    # Manual approval in the extension's history review (single-review handoff)
    user_reviewed: bool = False
    # Extension opt-in: completed autoscan watches from trusted_channels → tadoku auto
    trusted_auto: bool = False

    @field_validator("video_id")
    @classmethod
    def strip_id(cls, v: str) -> str:
        return v.strip()

    @field_validator("import_source")
    @classmethod
    def norm_import_source(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = str(v).strip().lower()
        return s or None

    @field_validator("detected_language")
    @classmethod
    def norm_detected_language(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = str(v).strip().lower().replace("_", "-")
        if not s:
            return None
        base = s.split("-")[0].strip()
        if base in ("jp", "jpn"):
            return "ja"
        return base or None

    @field_validator("language_confidence", "language_reason", "category")
    @classmethod
    def strip_optional_meta(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = str(v).strip()
        return s or None

    def computed_ratio(self) -> float:
        if self.ratio is not None:
            return max(0.0, min(1.0, self.ratio))
        if self.duration_seconds <= 0:
            return 0.0
        return max(0.0, min(1.0, self.watched_seconds / self.duration_seconds))

    def is_history_import(self) -> bool:
        return (self.import_source or "") == "history"

    def is_history_autoscan(self) -> bool:
        return (self.import_source or "") == "history_autoscan"

    def is_progress_unknown(self) -> bool:
        return bool(self.progress_unknown) and self.is_history_autoscan()


class YouTubeIngestResult(BaseModel):
    accepted: bool
    reason: str
    log_id: Optional[int] = None
    log: Optional[dict] = None


def _norm_account_token(value: str) -> str:
    from urllib.parse import unquote

    v = (value or "").strip()
    if not v:
        return ""
    # Extension may send URL-encoded handles (@%E3%83%86… → @テスト…)
    if "%" in v:
        try:
            v = unquote(v)
        except Exception:  # noqa: BLE001
            pass
    if len(v) >= 22 and v[:2].lower() == "uc" and all(c.isalnum() or c in "_-" for c in v):
        return v.lower()
    # Case-fold ASCII only so Japanese handles stay intact
    def _fold(s: str) -> str:
        return "".join(ch.lower() if "A" <= ch <= "Z" else ch for ch in s)

    if v.startswith("@"):
        return "@" + _fold(v[1:])
    # bare handle
    if "/" not in v and " " not in v:
        return "@" + _fold(v)
    return v


def _account_tokens(*parts: str) -> set[str]:
    out: set[str] = set()
    for p in parts:
        t = _norm_account_token(p)
        if t:
            out.add(t)
            if t.startswith("@"):
                out.add(t[1:])  # also bare handle
    return out


_RULE_BOOL_KEYS = ("require_japanese", "skip_music", "history_manual_auto_ready")
_VALID_MODES = frozenset({"auto", "pending", "never"})


def _str_list(values) -> list[str]:
    return [str(x).strip() for x in (values or []) if str(x or "").strip()]


def _dedupe_ci(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def _yaml_rules(cfg) -> dict:
    """YAML-only YouTube rules (fallback when DB runtime rules are unavailable)."""
    return {
        "channel_blocklist": _str_list(getattr(cfg, "channel_blocklist", None)),
        "channel_allowlist": _str_list(getattr(cfg, "channel_allowlist", None)),
        "viewer_allowlist": _str_list(getattr(cfg, "viewer_allowlist", None)),
        "trusted_channels": [],
        "learned_jp_channels": [],
        "require_japanese": bool(getattr(cfg, "require_japanese", False)),
        "skip_music": bool(getattr(cfg, "skip_music", False)),
        "history_manual_auto_ready": bool(getattr(cfg, "history_manual_auto_ready", True)),
        # Only set when a DB runtime override exists; YAML default already flows
        # through resolve_tadoku_mode(source="youtube").
        "tadoku_default_override": "",
    }


def get_effective_youtube_rules(db: Optional[Session], cfg=None) -> dict:
    """
    Runtime YouTube filter rules: ``get_merged_youtube_rules(db)`` (DB + YAML) layered
    over this module's YAML config. YAML entries removed via DB tombstones stay removed;
    DB booleans/tadoku_default override YAML only when explicitly stored. Falls back to
    YAML-only rules on any error (e.g. DB unavailable / router not installed).
    """
    cfg = cfg if cfg is not None else get_settings().yaml_config.youtube
    base = _yaml_rules(cfg)
    if db is None:
        return base
    try:
        import json

        from app.api.youtube_rules import YOUTUBE_RULES_STATE_KEY, get_merged_youtube_rules
        from app.sheets.state import get_state

        merged = get_merged_youtube_rules(db)
        raw_state: dict = {}
        raw = get_state(db, YOUTUBE_RULES_STATE_KEY)
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    raw_state = parsed
            except (TypeError, ValueError):
                raw_state = {}
    except Exception:  # noqa: BLE001
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
        return base

    def _tombstones(key: str) -> set[str]:
        vals = raw_state.get(key)
        if not isinstance(vals, list):
            return set()
        return {str(x or "").strip().lower() for x in vals if str(x or "").strip()}

    def _layer(list_key: str, tomb_key: str) -> list[str]:
        removed = _tombstones(tomb_key)
        yaml_kept = [x for x in base[list_key] if x.lower() not in removed]
        return _dedupe_ci(yaml_kept + _str_list(merged.get(list_key)))

    blocklist = _layer("channel_blocklist", "removed_yaml_blocklist")
    blocked_lower = {x.lower() for x in blocklist}
    allowlist = [
        x
        for x in _layer("channel_allowlist", "removed_yaml_allowlist")
        if x.lower() not in blocked_lower
    ]
    viewers = _layer("viewer_allowlist", "removed_yaml_viewer_allowlist")

    trusted: list[str] = []
    for item in merged.get("trusted_channels") or []:
        cid = str(item.get("channel_id") if isinstance(item, dict) else item or "").strip()
        if cid and cid.lower() not in blocked_lower:
            trusted.append(cid)
    learned = [
        x for x in _str_list(merged.get("learned_jp_channels")) if x.lower() not in blocked_lower
    ]

    out = dict(base)
    out.update(
        {
            "channel_blocklist": blocklist,
            "channel_allowlist": allowlist,
            "viewer_allowlist": viewers,
            "trusted_channels": _dedupe_ci(trusted),
            "learned_jp_channels": _dedupe_ci(learned),
        }
    )
    for key in _RULE_BOOL_KEYS:
        if raw_state.get(key) is not None:
            out[key] = bool(merged.get(key, base[key]))
    td = str(raw_state.get("tadoku_default") or "").strip().lower()
    if td in _VALID_MODES:
        out["tadoku_default_override"] = td
    return out


def channel_allowed(channel_id: str, rules: Optional[dict] = None) -> tuple[bool, str]:
    """Filter by *uploader* channel (who made the video)."""
    if rules is None:
        rules = _yaml_rules(get_settings().yaml_config.youtube)
    cid = (channel_id or "").strip()
    present = _account_tokens(cid)
    block_cfg = rules.get("channel_blocklist") or []
    allow_cfg = rules.get("channel_allowlist") or []
    if block_cfg:
        blocked = _account_tokens(*[str(x) for x in block_cfg if str(x).strip()])
        if present.intersection(blocked):
            return False, "channel_blocked"
    if allow_cfg:
        if not present:
            return False, "channel_unknown_with_allowlist"
        allowed = _account_tokens(*[str(x) for x in allow_cfg if str(x).strip()])
        if not present.intersection(allowed):
            return False, "channel_not_allowlisted"
    return True, "ok"


def viewer_allowed(
    viewer_channel_id: str, viewer_handle: str, rules: Optional[dict] = None
) -> tuple[bool, str]:
    """Filter by signed-in *viewer* account. Empty allowlist = allow all."""
    if rules is None:
        rules = _yaml_rules(get_settings().yaml_config.youtube)
    allow = [_norm_account_token(x) for x in (rules.get("viewer_allowlist") or []) if str(x).strip()]
    if not allow:
        return True, "ok"

    present = _account_tokens(viewer_channel_id, viewer_handle)
    if not present:
        return False, "viewer_unknown_with_allowlist"

    allowed_set = set(allow)
    # expand bare handles in allowlist
    for a in list(allowed_set):
        if a.startswith("@"):
            allowed_set.add(a[1:])
    if present.intersection(allowed_set):
        return True, "ok"
    return False, "viewer_not_allowlisted"


def find_existing_youtube_log(db: Session, video_id: str) -> Optional[LogEntry]:
    """
    Once-ever uniqueness by video_id.

    New rows use source_ref = video_id. Legacy rows used video_id:YYYY-MM-DD —
    treat those as already logged so rewatches do not create a second entry.
    """
    vid = (video_id or "").strip()
    if not vid:
        return None
    exact = (
        db.query(LogEntry)
        .filter(LogEntry.source == "youtube", LogEntry.source_ref == vid)
        .one_or_none()
    )
    if exact:
        return exact
    legacy = (
        db.query(LogEntry)
        .filter(
            LogEntry.source == "youtube",
            LogEntry.source_ref.like(f"{vid}:%"),
        )
        .order_by(LogEntry.id.asc())
        .first()
    )
    return legacy


def _utc_day_str(dt: Optional[datetime]) -> str:
    if dt is None:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if dt.tzinfo is None:
        return dt.strftime("%Y-%m-%d")
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")


def find_existing_youtube_log_for_day(
    db: Session, video_id: str, day_str: str
) -> Optional[LogEntry]:
    """Check whether video_id already has a YouTube log on the given UTC calendar day."""
    vid = (video_id or "").strip()
    if not vid or not day_str:
        return None
    day_ref = f"{vid}:{day_str}"
    same_day = (
        db.query(LogEntry)
        .filter(LogEntry.source == "youtube", LogEntry.source_ref == day_ref)
        .one_or_none()
    )
    if same_day:
        return same_day
    # Also prevent same-day spam when the original log used source_ref = video_id
    exact = (
        db.query(LogEntry)
        .filter(LogEntry.source == "youtube", LogEntry.source_ref == vid)
        .one_or_none()
    )
    if exact and exact.timestamp is not None:
        ts = exact.timestamp
        exact_day = (
            ts.astimezone(timezone.utc).strftime("%Y-%m-%d")
            if ts.tzinfo is not None
            else ts.strftime("%Y-%m-%d")
        )
        if exact_day == day_str:
            return exact
    return None


def ingest_youtube_watch(db: Session, event: YouTubeWatchEvent) -> YouTubeIngestResult:
    cfg = get_settings().yaml_config.youtube
    is_partial_history = (
        event.is_history_import()
        and event.partial_minutes is not None
        and math.isfinite(event.partial_minutes)
        and event.partial_minutes > 0
    )

    if not is_partial_history and event.duration_seconds <= 0:
        return YouTubeIngestResult(
            accepted=False,
            reason="invalid_duration",
        )

    ratio = event.computed_ratio()
    progress_unknown = event.is_progress_unknown() and not is_partial_history

    if (
        not is_partial_history
        and not progress_unknown
        and ratio < cfg.completion_threshold
    ):
        return YouTubeIngestResult(
            accepted=False,
            reason=f"below_threshold:{ratio:.3f}<{cfg.completion_threshold}",
        )

    min_watched = float(cfg.min_watched_seconds or 0)
    # Peak progress and reported watch time both count toward the floor
    effective_watched = max(
        float(event.watched_seconds or 0),
        float(event.duration_seconds or 0) * ratio,
    )
    if progress_unknown:
        # Mobile/TV history: progress is unknown, so the video must at least be long
        # enough to satisfy the floor on its own; the user triages it in /queue.
        if min_watched > 0 and float(event.duration_seconds or 0) < min_watched:
            return YouTubeIngestResult(
                accepted=False,
                reason=(
                    f"below_min_watched:{float(event.duration_seconds or 0):.1f}"
                    f"<{min_watched:.0f}"
                ),
            )
    # Log-from-history: user explicitly approved each video after a history scan.
    # Keep completion_threshold (unless user provided explicit partial_minutes)
    # + channel/viewer filters; skip min-watch floor so shorter watches can still
    # be logged after review.
    elif (
        min_watched > 0
        and effective_watched < min_watched
        and not event.is_history_import()
    ):
        return YouTubeIngestResult(
            accepted=False,
            reason=f"below_min_watched:{effective_watched:.1f}<{min_watched:.0f}",
        )

    rules = get_effective_youtube_rules(db, cfg)

    ok, why = channel_allowed(event.channel_id, rules)
    if not ok:
        return YouTubeIngestResult(accepted=False, reason=why)

    ok_v, why_v = viewer_allowed(event.viewer_channel_id, event.viewer_handle, rules)
    if not ok_v:
        return YouTubeIngestResult(accepted=False, reason=why_v)

    if rules.get("require_japanese"):
        if event.detected_language and event.detected_language != "ja":
            return YouTubeIngestResult(
                accepted=False,
                reason=f"non_japanese_language:{event.detected_language}",
            )

    if rules.get("skip_music"):
        if event.category and event.category.lower() == "music":
            return YouTubeIngestResult(
                accepted=False,
                reason="music_category",
            )

    if event.allow_rewatch:
        day_str = _utc_day_str(event.finished_at)
        existing = find_existing_youtube_log_for_day(db, event.video_id, day_str)
        if existing:
            return YouTubeIngestResult(
                accepted=False,
                reason="duplicate",
                log_id=existing.id,
                log=_log_dict(existing),
            )
        source_ref = f"{event.video_id}:{day_str}"
    else:
        # Same video_id only once (ever) — not once per calendar day
        existing = find_existing_youtube_log(db, event.video_id)
        if existing:
            return YouTubeIngestResult(
                accepted=False,
                reason="duplicate",
                log_id=existing.id,
                log=_log_dict(existing),
            )
        source_ref = event.video_id

    if is_partial_history:
        req_minutes = round(float(event.partial_minutes), 3)
        if event.duration_seconds > 0:
            amount_minutes = min(req_minutes, round(event.duration_seconds / 60.0, 3))
        else:
            amount_minutes = req_minutes
    else:
        # Original media duration in minutes (Tadoku-friendly for speed-watching)
        amount_minutes = round(event.duration_seconds / 60.0, 3)

    series_key = (
        f"yt:{event.channel_id}" if event.channel_id else f"yt:video:{event.video_id}"
    )
    title = event.title
    if event.channel_title:
        title = f"{event.title} — {event.channel_title}"

    notes = (
        f"ratio={ratio:.3f}; duration_s={event.duration_seconds}; "
        f"watched_s={effective_watched:.1f}; video_id={event.video_id}"
    )
    if event.is_history_import():
        notes += "; import=history"
    elif event.is_history_autoscan():
        notes += "; import=history_autoscan"
    if event.user_reviewed and event.is_history_import():
        notes += "; reviewed=1"
    if progress_unknown:
        notes = notes.replace(f"ratio={ratio:.3f}", "ratio=unknown", 1)
        notes += "; progress=unknown; mobile_history"
    if is_partial_history:
        notes += f"; partial_min={amount_minutes}"
    if event.allow_rewatch:
        notes += "; rewatch=1"
    if event.url:
        notes += f"; url={event.url}"
    if event.viewer_channel_id or event.viewer_handle:
        notes += (
            f"; viewer={event.viewer_handle or event.viewer_channel_id}"
        )
    if event.detected_language:
        if event.language_confidence:
            notes += f"; lang={event.detected_language}({event.language_confidence})"
        else:
            notes += f"; lang={event.detected_language}"
    elif event.language_confidence:
        notes += f"; lang=unknown({event.language_confidence})"
    if event.category:
        notes += f"; cat={event.category}"
    if event.is_short:
        notes += "; short=1"

    mode_override, force_mode = _resolve_youtube_mode(
        db, event, rules, series_key, progress_unknown
    )

    try:
        entry = create_log(
            db,
            content_type="youtube",
            title=title,
            source="youtube",
            amount=amount_minutes,
            unit="minutes",
            series_key=series_key,
            source_ref=source_ref,
            notes=notes,
            timestamp=event.finished_at,
            watch_ratio=None if progress_unknown else ratio,
            tadoku_mode_override=mode_override,
            force_mode=force_mode,
        )
    except DuplicateLogError as dup:
        return YouTubeIngestResult(
            accepted=False,
            reason="duplicate",
            log_id=dup.existing.id,
            log=_log_dict(dup.existing),
        )

    return YouTubeIngestResult(
        accepted=True,
        reason="logged",
        log_id=entry.id,
        log=_log_dict(entry),
    )


def _catalog_override(db: Session, series_key: str) -> str:
    if not series_key:
        return ""
    try:
        from sqlalchemy import func

        from app.db.models import CatalogItem

        item = (
            db.query(CatalogItem)
            .filter(func.lower(CatalogItem.series_key) == series_key.lower())
            .first()
        )
    except Exception:  # noqa: BLE001
        return ""
    if item is None or not item.tadoku_override:
        return ""
    return str(item.tadoku_override).strip().lower()


def _channel_in(channel_id: str, ids: list[str]) -> bool:
    present = _account_tokens(channel_id or "")
    if not present or not ids:
        return False
    return bool(present.intersection(_account_tokens(*[str(x) for x in ids if str(x).strip()])))


def _resolve_youtube_mode(
    db: Session,
    event: YouTubeWatchEvent,
    rules: dict,
    series_key: str,
    progress_unknown: bool,
) -> tuple[Optional[str], bool]:
    """
    Return (tadoku_mode_override, force_mode) for create_log.

    - progress_unknown autoscan rows always land as pending (catalog "never" still wins).
    - user-reviewed manual history imports become auto when history_manual_auto_ready.
    - completed autoscan rows from trusted_channels become auto when trusted_auto.
    - otherwise a DB runtime tadoku_default override (non-forced; catalog wins).
    """
    promote_auto = False
    if progress_unknown:
        if _catalog_override(db, series_key) == "never":
            return None, False
        return "pending", True
    if event.user_reviewed and event.is_history_import():
        promote_auto = bool(rules.get("history_manual_auto_ready"))
    elif event.trusted_auto and event.is_history_autoscan():
        promote_auto = _channel_in(event.channel_id, rules.get("trusted_channels") or [])
    if promote_auto:
        if _catalog_override(db, series_key) == "never":
            return None, False
        return "auto", True
    td = str(rules.get("tadoku_default_override") or "").strip().lower()
    if td in _VALID_MODES:
        return td, False
    return None, False


def _log_dict(entry: LogEntry) -> dict:
    return {
        "id": entry.id,
        "title": entry.title,
        "amount": entry.amount,
        "unit": entry.unit,
        "tadoku_status": entry.tadoku_status,
        "tadoku_mode": entry.tadoku_mode,
        "tadoku_score_estimate": entry.tadoku_score_estimate,
        "watch_ratio": entry.watch_ratio,
    }
