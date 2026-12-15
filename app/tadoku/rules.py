from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import AppYamlConfig, ContentTypeDefault, get_settings
from app.db.models import CatalogItem, TadokuMode, TadokuStatus

# All ingestion sources that may define per-source ``tadoku_default`` in YAML,
# paired with their fallback default content_type (when the config lacks one).
_KNOWN_SOURCES: tuple[tuple[str, str], ...] = (
    ("youtube", "youtube"),
    ("plex", "anime"),
    ("jellyfin", "anime"),
    ("hoshi", "book"),
    ("gsm", "visual_novel"),
    ("audiobookshelf", "audiobook"),
    ("steam", "game"),
    ("anki", "study"),
    ("spotify", "podcast"),
    ("mpv", "anime"),
    ("asbplayer", "anime"),
    ("mokuro", "manga"),
    ("fushi", "manga"),
)
_KNOWN_SOURCE_NAMES = frozenset(name for name, _ in _KNOWN_SOURCES)


def _type_default(cfg: AppYamlConfig, content_type: str) -> ContentTypeDefault:
    defaults = cfg.content_type_defaults
    if content_type in defaults:
        return defaults[content_type]
    return ContentTypeDefault()


def _source_tadoku_default(cfg: AppYamlConfig, source: str) -> Optional[str]:
    """Return explicit per-source ``tadoku_default`` if configured and non-empty."""
    src = (source or "").strip().lower()
    if src not in _KNOWN_SOURCE_NAMES:
        return None
    sub = getattr(cfg, src, None)
    if sub is None:
        return None
    raw = getattr(sub, "tadoku_default", None)
    if raw is None:
        return None
    mode = str(raw).strip().lower()
    return mode or None


def resolve_tadoku_mode(
    db: Session,
    content_type: str,
    series_key: Optional[str],
    source: str,
    cfg: Optional[AppYamlConfig] = None,
) -> str:
    """
    Resolution order:
      1. CatalogItem.tadoku_override (if set)
      2. Explicit per-source tadoku_default (youtube, plex, jellyfin, hoshi, gsm,
         audiobookshelf, steam, anki, spotify, mpv, asbplayer, mokuro, fushi)
      3. content_type_defaults[content_type].tadoku_mode (if explicitly configured)
      4. "pending"
    """
    cfg = cfg or get_settings().yaml_config

    if series_key:
        item = (
            db.query(CatalogItem)
            .filter(CatalogItem.series_key == series_key)
            .one_or_none()
        )
        if item and item.tadoku_override and str(item.tadoku_override).strip():
            return str(item.tadoku_override).strip().lower()

    source_mode = _source_tadoku_default(cfg, source)
    if source_mode:
        return source_mode

    defaults = cfg.content_type_defaults or {}
    if content_type in defaults:
        td = defaults[content_type]
        if td and td.tadoku_mode and str(td.tadoku_mode).strip():
            return str(td.tadoku_mode).strip().lower()

    return TadokuMode.PENDING.value


def effective_source_modes(
    cfg: Optional[AppYamlConfig] = None,
) -> dict[str, dict[str, Any]]:
    """
    Compute each source's effective resolved Tadoku mode (without catalog overrides)
    so the UI can surface active ``auto`` / ``pending`` / ``never`` behavior clearly.
    """
    cfg = cfg or get_settings().yaml_config
    defaults = cfg.content_type_defaults or {}
    out: dict[str, dict[str, Any]] = {}
    for src, fallback_ct in _KNOWN_SOURCES:
        sub = getattr(cfg, src, None)
        ct = str(getattr(sub, "content_type", "") or fallback_ct).strip() or fallback_ct
        enabled = bool(getattr(sub, "enabled", True)) if sub is not None else False
        src_mode = _source_tadoku_default(cfg, src)
        if src_mode:
            mode = src_mode
            origin = "source_default"
        elif ct in defaults and defaults[ct].tadoku_mode and str(defaults[ct].tadoku_mode).strip():
            mode = str(defaults[ct].tadoku_mode).strip().lower()
            origin = "content_type_default"
        else:
            mode = TadokuMode.PENDING.value
            origin = "fallback"
        out[src] = {
            "mode": mode,
            "origin": origin,
            "content_type": ct,
            "enabled": enabled,
        }
    return out


def resolve_activity_unit(
    content_type: str, cfg: Optional[AppYamlConfig] = None
) -> tuple[str, str]:
    cfg = cfg or get_settings().yaml_config
    td = _type_default(cfg, content_type)
    return td.activity, td.unit


def mode_to_initial_status(mode: str) -> str:
    if mode == TadokuMode.NEVER.value:
        return TadokuStatus.SKIPPED.value
    if mode == TadokuMode.AUTO.value:
        return TadokuStatus.READY.value
    if mode == TadokuMode.PENDING.value:
        return TadokuStatus.PENDING.value
    return TadokuStatus.PENDING.value


# Built-in JP official contest multipliers (fallback if yaml incomplete).
# Note: Tadoku's immersion API accepts only duration_seconds for timed logs (no
# separate high-density multiplier), scoring timed listening at 0.4 pts/min and
# speaking at 0.5 pts/min.
_DEFAULT_SCORES: dict[str, dict[str, float]] = {
    "reading": {
        "pages": 1.0,
        "two_column_pages": 1.6,
        "comic_pages": 0.2,
        "sentences": 0.05,
        "characters": 0.0025,
        "minutes": 0.4,
    },
    "listening": {
        "minutes": 0.4,
        "minutes_high_density": 0.4,
    },
    "study": {"minutes": 0.5},
    "writing": {
        "pages": 1.0,
        "sentences": 0.05,
        "characters": 0.0025,
    },
    "speaking": {
        "minutes": 0.5,
        "minutes_high_density": 0.5,
    },
}


def estimate_score(
    activity: str,
    amount: float,
    unit: str,
    cfg: Optional[AppYamlConfig] = None,
) -> float:
    cfg = cfg or get_settings().yaml_config
    scores = cfg.tadoku_scores or {}
    defaults = _DEFAULT_SCORES.get(activity) or _DEFAULT_SCORES["listening"]
    by_activity = {**defaults, **(scores.get(activity) or {})}
    unit_key = (unit or "").strip().lower().replace(" ", "_")
    # Tadoku's API accepts only duration_seconds for timed logs, so
    # minutes_high_density is always scored at the activity's minutes rate
    # (0.4/min for listening, 0.5/min for speaking) rather than legacy 0.6/0.7.
    if unit_key in ("minutes_high_density", "minute_high_density"):
        mult = by_activity.get("minutes")
    else:
        mult = by_activity.get(unit)
    if mult is None:
        mult = 0.4 if unit_key in ("minutes", "minutes_high_density", "minute_high_density") else 0.0
    return round(float(amount) * float(mult), 4)
