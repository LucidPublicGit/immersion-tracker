"""Server-synced YouTube channel trust/block rules and filter settings."""

from __future__ import annotations

import json
import logging
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import verify_webhook_secret
from app.core.config import get_settings
from app.db.models import LogEntry, SheetSyncState, TadokuMode, TadokuStatus, utcnow
from app.db.session import get_db
from app.sheets.state import get_state, mark_sheets_dirty

logger = logging.getLogger(__name__)

router = APIRouter(tags=["youtube-rules"])

YOUTUBE_RULES_STATE_KEY = "youtube:rules"
VALID_TADOKU_DEFAULTS = frozenset({"", "auto", "pending", "never"})
_TITLE_CHANNEL_SEP = " — "


class TrustedChannelIn(BaseModel):
    channel_id: str = Field(..., min_length=1, max_length=128)
    title: str = Field(default="", max_length=256)


class YouTubeRulesUpdateIn(BaseModel):
    channel_allowlist: Optional[list[str]] = None
    channel_blocklist: Optional[list[str]] = None
    trusted_channels: Optional[list[TrustedChannelIn]] = None
    channel_labels: Optional[dict[str, str]] = None
    viewer_allowlist: Optional[list[str]] = None
    tadoku_default: Optional[str] = None
    require_japanese: Optional[bool] = None
    skip_music: Optional[bool] = None
    history_manual_auto_ready: Optional[bool] = None


class YouTubeChannelRuleActionIn(BaseModel):
    channel_id: str = Field(..., min_length=1, max_length=128)
    channel_title: str = Field(default="", max_length=256)
    action: Literal["block", "unblock", "trust", "allow", "clear"]
    skip_pending: bool = False


def _clean_channel_id(raw: str) -> str:
    cid = str(raw or "").strip()
    if cid.lower().startswith("yt:"):
        cid = cid[3:].strip()
    return cid


def _validate_channel_id(raw: str) -> str:
    cid = _clean_channel_id(raw)
    if not cid:
        raise ValueError("channel_id must not be empty")
    if len(cid) > 128:
        raise ValueError("channel_id is too long (max 128 characters)")
    if cid.lower().startswith("video:"):
        raise ValueError(
            "Invalid channel_id: video pseudo-IDs (yt:video:...) cannot be added to channel rules"
        )
    if any(ch.isspace() or ord(ch) < 32 for ch in cid):
        raise ValueError("channel_id must not contain whitespace or control characters")
    return cid


def _clean_viewer_token(raw: str) -> str:
    tok = str(raw or "").strip()
    if not tok:
        return ""
    if len(tok) > 128:
        raise ValueError("viewer_allowlist entry is too long (max 128 characters)")
    if any(ord(ch) < 32 or ch in "\r\n\t" for ch in tok):
        raise ValueError("viewer_allowlist entry contains invalid control characters")
    return tok


def _dedupe_ci(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in items:
        s = str(raw or "").strip()
        if not s:
            continue
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def _remove_ci(items: list[str], target: str) -> list[str]:
    t = target.lower()
    return [x for x in items if x.lower() != t]


def _contains_ci(items: list[str], target: str) -> bool:
    t = target.lower()
    return any(x.lower() == t for x in items)


def _set_label_ci(labels: dict[str, str], cid: str, title: str) -> None:
    clean_title = str(title or "").strip()[:256]
    if not clean_title:
        return
    t = cid.lower()
    for k in [k for k in labels if k.lower() == t]:
        labels.pop(k, None)
    labels[cid] = clean_title


def _get_label_ci(labels: dict[str, str], cid: str) -> str:
    t = cid.lower()
    for k, v in labels.items():
        if k.lower() == t and str(v or "").strip():
            return str(v).strip()
    return ""


def _delete_label_ci(labels: dict[str, str], cid: str) -> None:
    t = cid.lower()
    for k in [k for k in labels if k.lower() == t]:
        labels.pop(k, None)


def _parse_channel_title_from_log_title(title: Optional[str]) -> str:
    raw = str(title or "")
    idx = raw.rfind(_TITLE_CHANNEL_SEP)
    if idx < 0:
        return ""
    return raw[idx + len(_TITLE_CHANNEL_SEP) :].strip()


def _yaml_youtube_defaults() -> dict[str, Any]:
    yt = get_settings().yaml_config.youtube
    return {
        "channel_allowlist": _dedupe_ci(
            [_clean_channel_id(x) for x in (yt.channel_allowlist or []) if _clean_channel_id(x)]
        ),
        "channel_blocklist": _dedupe_ci(
            [_clean_channel_id(x) for x in (yt.channel_blocklist or []) if _clean_channel_id(x)]
        ),
        "viewer_allowlist": _dedupe_ci(
            [str(x).strip() for x in (yt.viewer_allowlist or []) if str(x).strip()]
        ),
        "tadoku_default": str(yt.tadoku_default or "pending").strip().lower() or "pending",
        "completion_threshold": float(yt.completion_threshold),
        "min_watched_seconds": float(yt.min_watched_seconds),
        "require_japanese": bool(getattr(yt, "require_japanese", False)),
        "skip_music": bool(getattr(yt, "skip_music", False)),
        "history_manual_auto_ready": bool(getattr(yt, "history_manual_auto_ready", True)),
    }


def _default_db_rules(yaml_defaults: dict[str, Any]) -> dict[str, Any]:
    return {
        "channel_allowlist": [],
        "channel_blocklist": [],
        "trusted_channels": [],
        "channel_labels": {},
        "viewer_allowlist": [],
        "tadoku_default": "",
        "require_japanese": bool(yaml_defaults["require_japanese"]),
        "skip_music": bool(yaml_defaults["skip_music"]),
        "history_manual_auto_ready": bool(yaml_defaults["history_manual_auto_ready"]),
        "removed_yaml_blocklist": [],
        "removed_yaml_allowlist": [],
        "removed_yaml_viewer_allowlist": [],
    }


def _load_db_rules(db: Session, yaml_defaults: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    yd = yaml_defaults if yaml_defaults is not None else _yaml_youtube_defaults()
    base = _default_db_rules(yd)
    raw = get_state(db, YOUTUBE_RULES_STATE_KEY)
    if not raw:
        return base
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            return base
    except json.JSONDecodeError:
        return base

    for list_key in (
        "channel_allowlist",
        "channel_blocklist",
        "removed_yaml_blocklist",
        "removed_yaml_allowlist",
    ):
        vals = parsed.get(list_key)
        if isinstance(vals, list):
            cleaned = []
            for item in vals:
                cid = _clean_channel_id(str(item or ""))
                if cid and not cid.lower().startswith("video:"):
                    cleaned.append(cid)
            base[list_key] = _dedupe_ci(cleaned)

    for list_key in ("viewer_allowlist", "removed_yaml_viewer_allowlist"):
        vals = parsed.get(list_key)
        if isinstance(vals, list):
            base[list_key] = _dedupe_ci([str(x or "").strip() for x in vals if str(x or "").strip()])

    trusted_raw = parsed.get("trusted_channels")
    if isinstance(trusted_raw, list):
        trusted_out: list[dict[str, str]] = []
        seen_trusted: set[str] = set()
        for item in trusted_raw:
            if not isinstance(item, dict):
                continue
            cid = _clean_channel_id(str(item.get("channel_id") or ""))
            if not cid or cid.lower().startswith("video:"):
                continue
            key = cid.lower()
            if key in seen_trusted:
                continue
            seen_trusted.add(key)
            trusted_out.append(
                {
                    "channel_id": cid,
                    "title": str(item.get("title") or "").strip()[:256],
                }
            )
        base["trusted_channels"] = trusted_out

    labels_raw = parsed.get("channel_labels")
    if isinstance(labels_raw, dict):
        labels_out: dict[str, str] = {}
        for k, v in labels_raw.items():
            cid = _clean_channel_id(str(k or ""))
            title = str(v or "").strip()[:256]
            if cid and title and not cid.lower().startswith("video:"):
                _set_label_ci(labels_out, cid, title)
        base["channel_labels"] = labels_out

    td = str(parsed.get("tadoku_default") or "").strip().lower()
    base["tadoku_default"] = td if td in VALID_TADOKU_DEFAULTS else ""

    for bool_key in ("require_japanese", "skip_music", "history_manual_auto_ready"):
        if bool_key in parsed and parsed[bool_key] is not None:
            base[bool_key] = bool(parsed[bool_key])

    return base


def _save_db_rules_no_commit(db: Session, rules: dict[str, Any]) -> None:
    payload = json.dumps(rules, ensure_ascii=False, separators=(",", ":"))
    row = (
        db.query(SheetSyncState)
        .filter(SheetSyncState.key == YOUTUBE_RULES_STATE_KEY)
        .one_or_none()
    )
    if row is None:
        row = SheetSyncState(key=YOUTUBE_RULES_STATE_KEY, value=payload, updated_at=utcnow())
        db.add(row)
    else:
        row.value = payload
        row.updated_at = utcnow()


def _merge_list_with_tombstones(
    yaml_items: list[str],
    db_items: list[str],
    removed_yaml: list[str],
) -> list[str]:
    removed_ci = {x.lower() for x in removed_yaml}
    kept_yaml = [x for x in yaml_items if x.lower() not in removed_ci]
    return _dedupe_ci(kept_yaml + db_items)


def _compute_learned_jp_channels(
    db: Session,
    blocked_lower: set[str],
) -> list[dict[str, Any]]:
    rows = (
        db.query(LogEntry.series_key, LogEntry.title)
        .filter(
            or_(LogEntry.source == "youtube", LogEntry.content_type == "youtube"),
            LogEntry.tadoku_status == TadokuStatus.PUSHED.value,
            func.lower(func.trim(LogEntry.language)) == "ja",
            LogEntry.series_key.isnot(None),
        )
        .order_by(LogEntry.id.desc())
        .all()
    )

    counts: dict[str, dict[str, Any]] = {}
    for series_key, title in rows:
        sk = str(series_key or "").strip()
        if not sk.lower().startswith("yt:"):
            continue
        cid = sk[3:].strip()
        if not cid or cid.lower().startswith("video:"):
            continue
        # Support canonical mixed-case UC... IDs as well as legacy lowercased yt:uc... rows
        if not (cid.lower().startswith("uc") and len(cid) >= 12):
            continue
        key = cid.lower()
        if key in blocked_lower:
            continue
        bucket = counts.get(key)
        parsed_title = _parse_channel_title_from_log_title(title)
        if bucket is None:
            counts[key] = {
                "channel_id": cid,
                "title": parsed_title,
                "pushed_count": 1,
            }
        else:
            bucket["pushed_count"] += 1
            # Prefer canonical mixed-case UC... over legacy lowercased uc... when both exist
            if cid.startswith("UC") and not bucket["channel_id"].startswith("UC"):
                bucket["channel_id"] = cid
            if not bucket["title"] and parsed_title:
                bucket["title"] = parsed_title

    learned = [info for info in counts.values() if info["pushed_count"] >= 2]
    learned.sort(key=lambda item: (-int(item["pushed_count"]), item["channel_id"].lower()))
    return learned


def _harvest_log_channel_labels(db: Session, channel_ids: list[str]) -> dict[str, str]:
    """Best-effort human names from recent YouTube logs for channels missing an explicit label."""
    if not channel_ids:
        return {}
    wanted = {f"yt:{cid}".lower(): cid for cid in channel_ids}
    rows = (
        db.query(LogEntry.series_key, LogEntry.title)
        .filter(
            or_(LogEntry.source == "youtube", LogEntry.content_type == "youtube"),
            func.lower(LogEntry.series_key).in_(list(wanted.keys())),
        )
        .order_by(LogEntry.id.desc())
        .all()
    )
    out: dict[str, str] = {}
    for series_key, title in rows:
        sk_lower = str(series_key or "").strip().lower()
        cid = wanted.get(sk_lower)
        if not cid or cid in out:
            continue
        parsed = _parse_channel_title_from_log_title(title)
        if parsed:
            out[cid] = parsed
            if len(out) >= len(wanted):
                break
    return out


def _compose_merged(db: Session) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    yd = _yaml_youtube_defaults()
    db_rules = _load_db_rules(db, yd)

    channel_blocklist = _merge_list_with_tombstones(
        yd["channel_blocklist"],
        db_rules["channel_blocklist"],
        db_rules["removed_yaml_blocklist"],
    )
    channel_allowlist = _merge_list_with_tombstones(
        yd["channel_allowlist"],
        db_rules["channel_allowlist"],
        db_rules["removed_yaml_allowlist"],
    )
    viewer_allowlist = _merge_list_with_tombstones(
        yd["viewer_allowlist"],
        db_rules["viewer_allowlist"],
        db_rules["removed_yaml_viewer_allowlist"],
    )

    blocked_lower = {x.lower() for x in channel_blocklist}
    # Blocklist takes precedence over allowlist and trusted_channels defensively.
    channel_allowlist = [x for x in channel_allowlist if x.lower() not in blocked_lower]
    trusted_channels = [
        {"channel_id": item["channel_id"], "title": item.get("title") or ""}
        for item in db_rules["trusted_channels"]
        if item["channel_id"].lower() not in blocked_lower
    ]

    learned_details = _compute_learned_jp_channels(db, blocked_lower)
    learned_ids = [item["channel_id"] for item in learned_details]

    labels: dict[str, str] = dict(db_rules["channel_labels"])
    for tc in trusted_channels:
        if tc["title"]:
            _set_label_ci(labels, tc["channel_id"], tc["title"])
    for item in learned_details:
        if item["title"] and not _get_label_ci(labels, item["channel_id"]):
            _set_label_ci(labels, item["channel_id"], item["title"])

    # Fill missing labels for blocked/allowlisted/trusted channels from YouTube log history.
    missing_label_ids = [
        cid
        for cid in _dedupe_ci(
            channel_blocklist
            + channel_allowlist
            + [tc["channel_id"] for tc in trusted_channels]
        )
        if not _get_label_ci(labels, cid)
    ]
    if missing_label_ids:
        for cid, title in _harvest_log_channel_labels(db, missing_label_ids).items():
            _set_label_ci(labels, cid, title)

    # Backfill blank trusted_channels titles from resolved labels
    for tc in trusted_channels:
        if not tc["title"]:
            tc["title"] = _get_label_ci(labels, tc["channel_id"])

    effective_tadoku_default = db_rules["tadoku_default"] or yd["tadoku_default"] or "pending"

    merged = {
        "channel_allowlist": channel_allowlist,
        "channel_blocklist": channel_blocklist,
        "trusted_channels": trusted_channels,
        "channel_labels": labels,
        "viewer_allowlist": viewer_allowlist,
        "tadoku_default": effective_tadoku_default,
        "require_japanese": bool(db_rules["require_japanese"]),
        "skip_music": bool(db_rules["skip_music"]),
        "history_manual_auto_ready": bool(db_rules["history_manual_auto_ready"]),
        "learned_jp_channels": learned_ids,
    }
    return merged, db_rules, learned_details, yd


def get_merged_youtube_rules(db: Session) -> dict[str, Any]:
    """Return merged runtime DB + YAML YouTube filter rules plus computed learned_jp_channels."""
    merged, _, _, _ = _compose_merged(db)
    return merged


def _build_rules_api_response(db: Session) -> dict[str, Any]:
    merged, db_rules, learned_details, yd = _compose_merged(db)
    return {
        **merged,
        "tadoku_default_override": db_rules["tadoku_default"],
        "learned_jp_channel_details": learned_details,
        "yaml_defaults": {
            "channel_allowlist": yd["channel_allowlist"],
            "channel_blocklist": yd["channel_blocklist"],
            "viewer_allowlist": yd["viewer_allowlist"],
            "tadoku_default": yd["tadoku_default"],
            "completion_threshold": yd["completion_threshold"],
            "min_watched_seconds": yd["min_watched_seconds"],
        },
    }


def _apply_channel_rule_action(
    db: Session,
    body: YouTubeChannelRuleActionIn,
) -> dict[str, Any]:
    try:
        cid = _validate_channel_id(body.channel_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    title = str(body.channel_title or "").strip()[:256]
    yd = _yaml_youtube_defaults()
    db_rules = _load_db_rules(db, yd)

    existing_label = _get_label_ci(db_rules["channel_labels"], cid)
    prev_trusted_entry = next(
        (
            tc
            for tc in db_rules["trusted_channels"]
            if tc["channel_id"].lower() == cid.lower()
        ),
        None,
    )
    prev_blocklist = _merge_list_with_tombstones(
        yd["channel_blocklist"],
        db_rules["channel_blocklist"],
        db_rules["removed_yaml_blocklist"],
    )
    prev_allowlist = _merge_list_with_tombstones(
        yd["channel_allowlist"],
        db_rules["channel_allowlist"],
        db_rules["removed_yaml_allowlist"],
    )
    prev_blocked = _contains_ci(prev_blocklist, cid)
    prev_allowlisted = (not prev_blocked) and _contains_ci(prev_allowlist, cid)
    prev_trusted = (not prev_blocked) and (prev_trusted_entry is not None)
    prev_label = existing_label or (
        str(prev_trusted_entry.get("title") or "").strip() if prev_trusted_entry else ""
    )
    previous_state = {
        "trusted": bool(prev_trusted),
        "allowlisted": bool(prev_allowlisted),
        "blocked": bool(prev_blocked),
        "label": prev_label,
    }

    if title:
        _set_label_ci(db_rules["channel_labels"], cid, title)
    elif not existing_label:
        harvested = _harvest_log_channel_labels(db, [cid]).get(cid, "")
        if harvested:
            _set_label_ci(db_rules["channel_labels"], cid, harvested)
            title = harvested
    resolved_title = title or existing_label

    skipped_count = 0
    skipped_log_ids: list[int] = []
    skipped_entries: list[dict[str, Any]] = []

    if body.action == "block":
        if not _contains_ci(db_rules["channel_blocklist"], cid):
            db_rules["channel_blocklist"].append(cid)
        db_rules["removed_yaml_blocklist"] = _remove_ci(
            db_rules["removed_yaml_blocklist"], cid
        )
        db_rules["trusted_channels"] = [
            tc
            for tc in db_rules["trusted_channels"]
            if tc["channel_id"].lower() != cid.lower()
        ]
        db_rules["channel_allowlist"] = _remove_ci(db_rules["channel_allowlist"], cid)
        if _contains_ci(yd["channel_allowlist"], cid) and not _contains_ci(
            db_rules["removed_yaml_allowlist"], cid
        ):
            db_rules["removed_yaml_allowlist"].append(cid)

        if body.skip_pending:
            target_series_key = f"yt:{cid}".lower()
            open_logs = (
                db.query(LogEntry)
                .filter(
                    or_(LogEntry.source == "youtube", LogEntry.content_type == "youtube"),
                    LogEntry.tadoku_status.in_(
                        (
                            TadokuStatus.PENDING.value,
                            TadokuStatus.READY.value,
                            TadokuStatus.FAILED.value,
                        )
                    ),
                    func.lower(LogEntry.series_key) == target_series_key,
                )
                .order_by(LogEntry.id.asc())
                .all()
            )
            now = utcnow()
            for entry in open_logs:
                skipped_log_ids.append(int(entry.id))
                skipped_entries.append(
                    {
                        "id": int(entry.id),
                        "tadoku_status": str(
                            entry.tadoku_status or TadokuStatus.PENDING.value
                        ),
                        "tadoku_mode": str(
                            entry.tadoku_mode or TadokuMode.PENDING.value
                        ),
                    }
                )
                entry.tadoku_status = TadokuStatus.SKIPPED.value
                entry.tadoku_mode = TadokuMode.NEVER.value
                entry.updated_at = now
                skipped_count += 1

    elif body.action == "unblock":
        db_rules["channel_blocklist"] = _remove_ci(db_rules["channel_blocklist"], cid)
        if _contains_ci(yd["channel_blocklist"], cid) and not _contains_ci(
            db_rules["removed_yaml_blocklist"], cid
        ):
            db_rules["removed_yaml_blocklist"].append(cid)

    elif body.action == "trust":
        db_rules["channel_blocklist"] = _remove_ci(db_rules["channel_blocklist"], cid)
        if _contains_ci(yd["channel_blocklist"], cid) and not _contains_ci(
            db_rules["removed_yaml_blocklist"], cid
        ):
            db_rules["removed_yaml_blocklist"].append(cid)

        updated = False
        for tc in db_rules["trusted_channels"]:
            if tc["channel_id"].lower() == cid.lower():
                tc["channel_id"] = cid
                if resolved_title:
                    tc["title"] = resolved_title
                updated = True
                break
        if not updated:
            db_rules["trusted_channels"].append(
                {"channel_id": cid, "title": resolved_title}
            )

    elif body.action == "allow":
        db_rules["channel_blocklist"] = _remove_ci(db_rules["channel_blocklist"], cid)
        if _contains_ci(yd["channel_blocklist"], cid) and not _contains_ci(
            db_rules["removed_yaml_blocklist"], cid
        ):
            db_rules["removed_yaml_blocklist"].append(cid)

        if not _contains_ci(db_rules["channel_allowlist"], cid):
            db_rules["channel_allowlist"].append(cid)
        db_rules["removed_yaml_allowlist"] = _remove_ci(
            db_rules["removed_yaml_allowlist"], cid
        )

    elif body.action == "clear":
        db_rules["channel_blocklist"] = _remove_ci(db_rules["channel_blocklist"], cid)
        db_rules["channel_allowlist"] = _remove_ci(db_rules["channel_allowlist"], cid)
        db_rules["trusted_channels"] = [
            tc
            for tc in db_rules["trusted_channels"]
            if tc["channel_id"].lower() != cid.lower()
        ]
        if _contains_ci(yd["channel_blocklist"], cid) and not _contains_ci(
            db_rules["removed_yaml_blocklist"], cid
        ):
            db_rules["removed_yaml_blocklist"].append(cid)
        if _contains_ci(yd["channel_allowlist"], cid) and not _contains_ci(
            db_rules["removed_yaml_allowlist"], cid
        ):
            db_rules["removed_yaml_allowlist"].append(cid)
        _delete_label_ci(db_rules["channel_labels"], cid)

    _save_db_rules_no_commit(db, db_rules)
    db.commit()

    if skipped_count > 0:
        mark_sheets_dirty(db)

    return {
        "ok": True,
        "action": body.action,
        "channel_id": cid,
        "channel_title": resolved_title,
        "skipped_count": skipped_count,
        "skipped_log_ids": skipped_log_ids,
        "skipped_entries": skipped_entries,
        "previous_state": previous_state,
        "rules": _build_rules_api_response(db),
    }


@router.get("/settings/youtube-rules")
def get_youtube_rules_endpoint(db: Session = Depends(get_db)):
    """Return merged YouTube rules, learned JP channels, and YAML defaults (behind UI Basic Auth)."""
    return _build_rules_api_response(db)


@router.put("/settings/youtube-rules")
def update_youtube_rules_endpoint(
    body: YouTubeRulesUpdateIn,
    db: Session = Depends(get_db),
):
    """Validate and save DB runtime YouTube filter rules (behind UI Basic Auth)."""
    yd = _yaml_youtube_defaults()
    db_rules = _load_db_rules(db, yd)

    try:
        if body.tadoku_default is not None:
            td = str(body.tadoku_default).strip().lower()
            if td not in VALID_TADOKU_DEFAULTS:
                raise ValueError(
                    "tadoku_default must be one of '', 'auto', 'pending', or 'never'"
                )
            db_rules["tadoku_default"] = td

        if body.channel_blocklist is not None:
            cleaned_block = _dedupe_ci(
                [_validate_channel_id(x) for x in body.channel_blocklist if str(x or "").strip()]
            )
            db_rules["channel_blocklist"] = cleaned_block
            db_rules["removed_yaml_blocklist"] = [
                y for y in yd["channel_blocklist"] if not _contains_ci(cleaned_block, y)
            ]

        if body.channel_allowlist is not None:
            cleaned_allow = _dedupe_ci(
                [_validate_channel_id(x) for x in body.channel_allowlist if str(x or "").strip()]
            )
            db_rules["channel_allowlist"] = cleaned_allow
            db_rules["removed_yaml_allowlist"] = [
                y for y in yd["channel_allowlist"] if not _contains_ci(cleaned_allow, y)
            ]

        if body.viewer_allowlist is not None:
            cleaned_viewers = _dedupe_ci(
                [
                    _clean_viewer_token(x)
                    for x in body.viewer_allowlist
                    if str(x or "").strip()
                ]
            )
            db_rules["viewer_allowlist"] = cleaned_viewers
            db_rules["removed_yaml_viewer_allowlist"] = [
                y for y in yd["viewer_allowlist"] if not _contains_ci(cleaned_viewers, y)
            ]

        if body.channel_labels is not None:
            new_labels: dict[str, str] = {}
            for raw_k, raw_v in body.channel_labels.items():
                if not str(raw_k or "").strip():
                    continue
                cid = _validate_channel_id(raw_k)
                title = str(raw_v or "").strip()[:256]
                if title:
                    _set_label_ci(new_labels, cid, title)
            db_rules["channel_labels"] = new_labels

        if body.trusted_channels is not None:
            new_trusted: list[dict[str, str]] = []
            seen_trusted: set[str] = set()
            for tc in body.trusted_channels:
                cid = _validate_channel_id(tc.channel_id)
                key = cid.lower()
                if key in seen_trusted:
                    continue
                seen_trusted.add(key)
                title = str(tc.title or "").strip()[:256]
                new_trusted.append({"channel_id": cid, "title": title})
            db_rules["trusted_channels"] = new_trusted
            # If caller explicitly trusted channels without passing blocklist, unblock them
            if body.channel_blocklist is None:
                for tc in new_trusted:
                    cid = tc["channel_id"]
                    db_rules["channel_blocklist"] = _remove_ci(
                        db_rules["channel_blocklist"], cid
                    )
                    if _contains_ci(yd["channel_blocklist"], cid) and not _contains_ci(
                        db_rules["removed_yaml_blocklist"], cid
                    ):
                        db_rules["removed_yaml_blocklist"].append(cid)

        # Enforce clean invariant: effective blocklist items are removed from trusted/allowlist
        effective_block = _merge_list_with_tombstones(
            yd["channel_blocklist"],
            db_rules["channel_blocklist"],
            db_rules["removed_yaml_blocklist"],
        )
        blocked_lower = {x.lower() for x in effective_block}
        db_rules["trusted_channels"] = [
            tc
            for tc in db_rules["trusted_channels"]
            if tc["channel_id"].lower() not in blocked_lower
        ]
        db_rules["channel_allowlist"] = [
            x for x in db_rules["channel_allowlist"] if x.lower() not in blocked_lower
        ]
        # Sync surviving trusted channel titles with channel_labels
        for tc in db_rules["trusted_channels"]:
            if tc["title"]:
                _set_label_ci(db_rules["channel_labels"], tc["channel_id"], tc["title"])
            else:
                tc["title"] = _get_label_ci(db_rules["channel_labels"], tc["channel_id"])

        if body.require_japanese is not None:
            db_rules["require_japanese"] = bool(body.require_japanese)
        if body.skip_music is not None:
            db_rules["skip_music"] = bool(body.skip_music)
        if body.history_manual_auto_ready is not None:
            db_rules["history_manual_auto_ready"] = bool(body.history_manual_auto_ready)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _save_db_rules_no_commit(db, db_rules)
    db.commit()
    return _build_rules_api_response(db)


@router.post("/settings/youtube-channel-rule")
def post_settings_youtube_channel_rule(
    body: YouTubeChannelRuleActionIn,
    db: Session = Depends(get_db),
):
    """Apply a 1-click channel rule action (block/unblock/trust/allow/clear) from UI (behind UI Basic Auth)."""
    return _apply_channel_rule_action(db, body)


@router.post(
    "/webhooks/youtube-channel-rule",
    dependencies=[Depends(verify_webhook_secret)],
)
def post_webhook_youtube_channel_rule(
    body: YouTubeChannelRuleActionIn,
    db: Session = Depends(get_db),
):
    """Apply a channel rule action from browser extension (exempt from Basic Auth, requires X-Webhook-Secret)."""
    return _apply_channel_rule_action(db, body)
