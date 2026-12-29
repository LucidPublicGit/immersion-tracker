"""Operational health summary, manual sync hub, runtime settings, and test alerts."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.alerts import (
    OPS_LAST_ERROR_PREFIX,
    OPS_LAST_RUN_PREFIX,
    build_validated_alerts_config,
    extract_sheets_errors,
    get_alerts_config,
    get_alerts_state,
    record_ops_run,
    save_alerts_config,
    send_test_alert,
    validate_http_url,
)
from app.core.config import get_settings
from app.core.timezone import (
    get_app_timezone_name,
    resolve_timezone,
    set_app_timezone_name,
)
from app.db.models import LogEntry
from app.db.session import get_db
from app.sheets.state import get_state, is_sheets_dirty, mark_sheets_dirty, set_state

logger = logging.getLogger(__name__)

router = APIRouter(tags=["ops"])

RUNTIME_SETTINGS_KEY = "ops:runtime_settings"

DEFAULT_PLEX_URL = "http://127.0.0.1:32400/web"
DEFAULT_JELLYFIN_URL = "http://127.0.0.1:8096"
DEFAULT_TAUTULLI_URL = "http://127.0.0.1:8181"

SYNC_SOURCES = frozenset(
    {
        "sheets",
        "tadoku_canary",
        "hoshi",
        "mokuro",
        "fushi",
        "gsm",
        "audiobookshelf",
        "steam",
        "anki",
        "spotify",
        "mpv",
    }
)


def _utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _dt_to_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _default_tool_urls() -> dict[str, str]:
    settings = get_settings()
    jf_default = (settings.jellyfin_url or "").strip() or DEFAULT_JELLYFIN_URL
    return {
        "plex_url": DEFAULT_PLEX_URL,
        "jellyfin_url": jf_default,
        "tautulli_url": DEFAULT_TAUTULLI_URL,
    }


def _read_runtime_overrides(db: Optional[Session] = None) -> dict[str, str]:
    raw = ""
    if db is not None:
        try:
            raw = get_state(db, RUNTIME_SETTINGS_KEY)
        except Exception:  # noqa: BLE001
            raw = ""
    else:
        try:
            from sqlalchemy.orm import sessionmaker

            from app.db.session import get_engine

            SessionLocal = sessionmaker(
                bind=get_engine(), autoflush=False, autocommit=False
            )
            sess = SessionLocal()
            try:
                raw = get_state(sess, RUNTIME_SETTINGS_KEY)
            finally:
                sess.close()
        except Exception:  # noqa: BLE001
            raw = ""

    if not raw:
        return {"plex_url": "", "jellyfin_url": "", "tautulli_url": ""}
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            return {"plex_url": "", "jellyfin_url": "", "tautulli_url": ""}
    except json.JSONDecodeError:
        return {"plex_url": "", "jellyfin_url": "", "tautulli_url": ""}

    out: dict[str, str] = {}
    for key in ("plex_url", "jellyfin_url", "tautulli_url"):
        val = str(parsed.get(key) or "").strip()
        if val:
            try:
                val = validate_http_url(val, allow_empty=True)
            except ValueError:
                val = ""
        out[key] = val
    return out


def get_runtime_tool_urls(db: Optional[Session] = None) -> dict[str, str]:
    """Resolve effective remote tool URLs (DB runtime override → env/config → loopback default)."""
    defaults = _default_tool_urls()
    overrides = _read_runtime_overrides(db)
    return {
        "plex_url": overrides["plex_url"] or defaults["plex_url"],
        "jellyfin_url": overrides["jellyfin_url"] or defaults["jellyfin_url"],
        "tautulli_url": overrides["tautulli_url"] or defaults["tautulli_url"],
    }


def _ops_last_run(db: Session, name: str) -> Optional[str]:
    return get_state(db, f"{OPS_LAST_RUN_PREFIX}{name}") or None


def _ops_last_error(db: Session, name: str) -> Optional[str]:
    return get_state(db, f"{OPS_LAST_ERROR_PREFIX}{name}") or None


def _parse_json_state(db: Session, key: str) -> Optional[dict[str, Any]]:
    raw = get_state(db, key)
    if not raw:
        return None
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _last_webhook_at(db: Session, sources: tuple[str, ...]) -> Optional[str]:
    try:
        latest = (
            db.query(func.max(LogEntry.timestamp))
            .filter(LogEntry.source.in_(sources))
            .scalar()
        )
    except Exception:  # noqa: BLE001
        return None
    return _dt_to_iso(latest)


def _build_tadoku_auth_health(db: Session) -> dict[str, Any]:
    from app.tadoku.session import session_public_dict

    cfg = get_settings().yaml_config.tadoku
    enabled = bool(cfg.live_submit)
    try:
        pub = session_public_dict(force_check=False)
    except Exception as exc:  # noqa: BLE001
        pub = {
            "session_status": "error",
            "session_detail": f"Session check failed ({type(exc).__name__})",
            "session_cookie_configured": False,
            "credentials_configured": False,
            "session_checked_at": None,
        }

    session_status = str(pub.get("session_status") or "unknown")
    configured = bool(
        pub.get("session_cookie_configured") or pub.get("credentials_configured")
    )
    checked_at = pub.get("session_checked_at")
    ops_err = _ops_last_error(db, "tadoku_auth")
    last_error: Optional[str] = None
    detail = str(pub.get("session_detail") or "")

    if not enabled:
        status = "disabled"
        detail = detail or "live_submit is false (export-only)"
    elif session_status in ("expired", "error"):
        status = "error"
        last_error = detail or f"Tadoku session {session_status}"
    elif session_status == "ok":
        status = "healthy"
    elif session_status == "skipped":
        if ops_err:
            status = "error"
            last_error = ops_err
            detail = ops_err
        else:
            status = "healthy"
    elif session_status == "missing":
        status = "warning" if configured else "unconfigured"
    else:
        status = "warning"

    return {
        "name": "tadoku_auth",
        "label": "Tadoku Auth",
        "category": "tadoku",
        "enabled": enabled,
        "configured": configured,
        "status": status,
        "session_status": session_status,
        "last_run_at": checked_at,
        "last_error": last_error,
        "detail": detail,
        "can_sync": False,
    }


def _build_tadoku_canary_health(db: Session) -> dict[str, Any]:
    from app.tadoku.upstream_monitor import load_last_report

    sched = get_settings().yaml_config.scheduler
    enabled = bool(getattr(sched, "tadoku_upstream_check", True))
    report = load_last_report()
    ops_err = _ops_last_error(db, "tadoku_canary")

    last_run_at = (report or {}).get("checked_at") or _ops_last_run(db, "tadoku_canary")
    last_error: Optional[str] = None
    detail = "Not checked yet"

    if not enabled:
        status = "disabled"
        detail = "Upstream canary disabled in scheduler settings"
    elif report is None:
        if ops_err:
            status = "error"
            last_error = ops_err
            detail = ops_err
        else:
            status = "healthy"
            detail = "No canary check run yet"
    elif report.get("ok"):
        status = "healthy"
        probes = report.get("probes") or []
        detail = f"All {len(probes)} canary probe(s) OK" if probes else "Canary OK"
    else:
        skipped = str(report.get("skipped_reason") or "").strip()
        if skipped == "no contest_id configured":
            status = "warning"
            detail = "No contest_id configured for canary probe"
        else:
            status = "error"
            failed = [
                f"{p.get('name')}: {p.get('detail') or 'failed'}"
                for p in (report.get("probes") or [])
                if not p.get("ok")
            ]
            last_error = "; ".join(failed) or skipped or "Upstream canary failed"
            detail = last_error

    return {
        "name": "tadoku_canary",
        "label": "Tadoku Canary",
        "category": "tadoku",
        "enabled": enabled,
        "configured": bool(
            (get_settings().yaml_config.tadoku.contest.contest_id or "").strip()
        ),
        "status": status,
        "last_run_at": last_run_at,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
        "report": report,
    }


def _build_sheets_health(db: Session) -> dict[str, Any]:
    cfg = get_settings().yaml_config.sheets
    enabled = bool(cfg.enabled)
    configured = bool((cfg.spreadsheet_id or "").strip())
    dirty = is_sheets_dirty(db)
    last_pull_at = _ops_last_run(db, "sheets_pull")
    last_push_at = (
        get_state(db, "last_push_at:logs")
        or _ops_last_run(db, "sheets_push")
        or None
    )
    last_sync_at = _ops_last_run(db, "sheets")
    candidates = [ts for ts in (last_pull_at, last_push_at, last_sync_at) if ts]
    last_run_at = max(candidates) if candidates else None
    last_error = _ops_last_error(db, "sheets")

    if not enabled:
        status = "disabled"
        detail = "Google Sheets sync is disabled"
        last_error = None
    elif last_error:
        status = "error"
        detail = last_error
    elif not configured:
        status = "warning"
        detail = "spreadsheet_id not configured"
    else:
        status = "healthy"
        detail = "Dirty (pending push)" if dirty else "Synced"

    return {
        "name": "sheets",
        "label": "Google Sheets",
        "category": "sync",
        "enabled": enabled,
        "configured": configured,
        "status": status,
        "dirty": dirty,
        "last_pull_at": last_pull_at,
        "last_push_at": last_push_at,
        "last_run_at": last_run_at,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
    }


def _build_gsm_health(db: Session) -> dict[str, Any]:
    cfg = get_settings().yaml_config.gsm
    enabled = bool(getattr(cfg, "enabled", True))
    last_run_at = _ops_last_run(db, "gsm")
    ops_err = _ops_last_error(db, "gsm")

    gsm_exists = False
    gsm_readable = False
    gsm_msg = ""
    if enabled:
        try:
            from app.ingest.gsm import get_status as gsm_get_status

            st = gsm_get_status(db)
            gsm_exists = bool(st.exists)
            gsm_readable = bool(st.readable)
            gsm_msg = st.message or ""
        except Exception as exc:  # noqa: BLE001
            gsm_msg = f"GSM status error: {exc}"

    device_sync: dict[str, Any] = {"enabled": False, "devices": []}
    try:
        from app.api.gsm_sync import device_status

        device_sync = device_status()
    except Exception:  # noqa: BLE001
        device_sync = {"enabled": False, "devices": []}

    alert_devices = [
        d.get("name") or d.get("id") or "device"
        for d in (device_sync.get("devices") or [])
        if d.get("alert")
    ]

    last_error: Optional[str] = None
    if not enabled:
        status = "disabled"
        detail = "GSM disabled"
    elif ops_err:
        status = "error"
        last_error = ops_err
        detail = ops_err
    elif device_sync.get("enabled") and alert_devices:
        status = "error"
        last_error = f"Device sync overdue: {', '.join(alert_devices)}"
        detail = last_error
    elif not gsm_exists:
        status = "warning"
        detail = gsm_msg or "GSM database not found"
    elif not gsm_readable:
        status = "error"
        last_error = gsm_msg or "GSM database unreadable"
        detail = last_error
    else:
        status = "healthy"
        dev_count = len(device_sync.get("devices") or [])
        if device_sync.get("enabled"):
            detail = f"DB ready · {dev_count} paired device(s)"
        else:
            detail = gsm_msg or "DB ready"

    return {
        "name": "gsm",
        "label": "GameSentenceMiner",
        "category": "poll",
        "enabled": enabled,
        "configured": bool(gsm_exists or device_sync.get("enabled")),
        "status": status,
        "last_run_at": last_run_at,
        "last_error": last_error,
        "detail": detail,
        "device_sync": device_sync,
        "can_sync": True,
    }


def _build_hoshi_health(db: Session) -> dict[str, Any]:
    cfg = get_settings().yaml_config.hoshi
    enabled = bool(cfg.enabled)
    last_poll = get_state(db, "hoshi:last_poll_at") or _ops_last_run(db, "hoshi")
    last_res = _parse_json_state(db, "hoshi:last_result")
    ops_err = _ops_last_error(db, "hoshi")

    res_err: Optional[str] = None
    if isinstance(last_res, dict) and last_res.get("ok") is False:
        errs = last_res.get("errors") or []
        res_err = str(last_res.get("reason") or "; ".join(str(e) for e in errs[:3]) or "Hoshi poll failed")

    last_error = ops_err or res_err
    if not enabled:
        status = "disabled"
        detail = "Hoshi disabled"
        last_error = None
    elif last_error:
        status = "error"
        detail = last_error
    else:
        status = "healthy"
        detail = f"Source: {(cfg.source or 'drive').lower()}"

    return {
        "name": "hoshi",
        "label": "Hoshi Reader",
        "category": "poll",
        "enabled": enabled,
        "configured": enabled,
        "status": status,
        "last_run_at": last_poll or None,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
    }


def _build_mokuro_health(db: Session) -> dict[str, Any]:
    cfg = get_settings().yaml_config.mokuro
    enabled = bool(cfg.enabled)
    last_poll = get_state(db, "mokuro:last_poll") or _ops_last_run(db, "mokuro")
    mod_err = get_state(db, "mokuro:last_error") or None
    ops_err = _ops_last_error(db, "mokuro")
    last_error = ops_err or mod_err

    if not enabled:
        status = "disabled"
        detail = "Mokuro disabled"
        last_error = None
    elif last_error:
        status = "error"
        detail = last_error
    else:
        status = "healthy"
        detail = f"Folder: {cfg.root_folder_name or 'mokuro-reader'}"

    return {
        "name": "mokuro",
        "label": "Mokuro Reader",
        "category": "poll",
        "enabled": enabled,
        "configured": enabled,
        "status": status,
        "last_run_at": last_poll or None,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
    }


def _build_fushi_health(db: Session) -> dict[str, Any]:
    cfg = get_settings().yaml_config.fushi
    enabled = bool(cfg.enabled)
    last_res = _parse_json_state(db, "fushi:last_result")
    last_run_at = _ops_last_run(db, "fushi")
    ops_err = _ops_last_error(db, "fushi")
    res_err: Optional[str] = None
    if isinstance(last_res, dict) and last_res.get("ok") is False:
        res_err = str(last_res.get("message") or "Fushi sync failed")

    configured = bool((cfg.url or "").strip() and (cfg.mapping_file or "").strip())
    last_error = ops_err or res_err

    if not enabled:
        status = "disabled"
        detail = "Fushi disabled"
        last_error = None
    elif last_error:
        status = "error"
        detail = last_error
    elif not configured:
        status = "warning"
        detail = "Missing url or mapping_file"
    else:
        status = "healthy"
        detail = "OK" if last_res else "Ready"

    return {
        "name": "fushi",
        "label": "Fushi Manga",
        "category": "poll",
        "enabled": enabled,
        "configured": configured,
        "status": status,
        "last_run_at": last_run_at,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
    }


def _build_abs_health(db: Session) -> dict[str, Any]:
    from app.ingest.audiobookshelf import get_status as abs_get_status

    st = abs_get_status(db)
    enabled = bool(st.get("enabled"))
    configured = bool(st.get("configured"))
    last_poll = st.get("last_poll_at") or _ops_last_run(db, "audiobookshelf")
    ops_err = _ops_last_error(db, "audiobookshelf")
    last_res = _parse_json_state(db, "abs:last_result")
    res_err: Optional[str] = None
    if isinstance(last_res, dict) and last_res.get("ok") is False:
        res_err = (
            str(last_res.get("error") or "").strip()
            or str(last_res.get("message") or "").strip()
            or str(last_res.get("reason") or "").strip()
            or "ABS poll failed"
        )
    combined_err = ops_err or res_err

    last_error: Optional[str] = None
    if not enabled:
        status = "disabled"
        detail = "Audiobookshelf disabled"
    elif combined_err:
        status = "error"
        last_error = combined_err
        detail = combined_err
    elif not configured:
        status = "warning"
        detail = st.get("message") or "Missing base_url or api_token"
    else:
        status = "healthy"
        pending_m = st.get("pending_minutes") or 0
        detail = f"{pending_m}m pending" if pending_m else "Connected"

    return {
        "name": "audiobookshelf",
        "label": "Audiobookshelf",
        "category": "poll",
        "enabled": enabled,
        "configured": configured,
        "status": status,
        "last_run_at": last_poll,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
    }


def _build_steam_health(db: Session) -> dict[str, Any]:
    from app.ingest.steam import steam_status

    st = steam_status(db)
    enabled = bool(st.get("enabled"))
    configured = bool(st.get("configured"))
    last_poll = st.get("last_poll_at") or _ops_last_run(db, "steam")
    last_error = _ops_last_error(db, "steam") or st.get("last_error") or None

    if not enabled:
        status = "disabled"
        detail = "Steam disabled"
        last_error = None
    elif last_error:
        status = "error"
        detail = last_error
    elif not configured:
        status = "warning"
        detail = "Missing Steam API key or SteamID"
    else:
        status = "healthy"
        detail = f"{st.get('tracked_apps', 0)} tracked app(s)"

    return {
        "name": "steam",
        "label": "Steam",
        "category": "poll",
        "enabled": enabled,
        "configured": configured,
        "status": status,
        "last_run_at": last_poll,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
    }


def _build_anki_health(db: Session) -> dict[str, Any]:
    cfg = get_settings().yaml_config.anki
    enabled = bool(cfg.enabled)
    configured = bool((cfg.connect_url or "").strip())
    last_run_at = _ops_last_run(db, "anki")
    last_error = _ops_last_error(db, "anki")
    bootstrapped = get_state(db, "anki:bootstrapped") in ("1", "true", "yes")

    if not enabled:
        status = "disabled"
        detail = "Anki disabled"
        last_error = None
    elif last_error:
        status = "error"
        detail = last_error
    elif not configured:
        status = "warning"
        detail = "connect_url is empty"
    else:
        status = "healthy"
        detail = "Bootstrapped" if bootstrapped else "Awaiting first poll"

    return {
        "name": "anki",
        "label": "AnkiConnect",
        "category": "poll",
        "enabled": enabled,
        "configured": configured,
        "status": status,
        "last_run_at": last_run_at,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
    }


def _build_spotify_health(db: Session) -> dict[str, Any]:
    from app.ingest.spotify import spotify_status

    st = spotify_status(db)
    enabled = bool(st.get("enabled"))
    configured = bool(
        st.get("has_client_id") and st.get("has_client_secret") and st.get("token_ok")
    )
    last_poll = st.get("last_poll_at") or _ops_last_run(db, "spotify")
    last_res = st.get("last_result")
    res_err: Optional[str] = None
    if isinstance(last_res, dict) and last_res.get("ok") is False:
        errs = last_res.get("errors") or []
        res_err = str(last_res.get("message") or "; ".join(str(e) for e in errs[:3]) or "Spotify poll failed")
    last_error = _ops_last_error(db, "spotify") or res_err

    if not enabled:
        status = "disabled"
        detail = "Spotify disabled"
        last_error = None
    elif last_error:
        status = "error"
        detail = last_error
    elif not configured:
        status = "warning"
        detail = "OAuth client or refresh token missing"
    else:
        status = "healthy"
        detail = "Token ready"

    return {
        "name": "spotify",
        "label": "Spotify Podcasts",
        "category": "poll",
        "enabled": enabled,
        "configured": configured,
        "status": status,
        "last_run_at": last_poll,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
    }


def _build_mpv_health(db: Session) -> dict[str, Any]:
    from app.ingest.mpv import mpv_status

    st = mpv_status(db)
    enabled = bool(st.get("enabled"))
    configured = bool(st.get("history_exists") or st.get("history_path"))
    last_run_at = _ops_last_run(db, "mpv")
    last_error = _ops_last_error(db, "mpv")

    if not enabled:
        status = "disabled"
        detail = "mpv polling disabled (webhook still available)"
        last_error = None
    elif last_error:
        status = "error"
        detail = last_error
    elif not st.get("history_exists"):
        status = "warning"
        detail = "History file not found"
    else:
        status = "healthy"
        detail = "History file accessible"

    return {
        "name": "mpv",
        "label": "mpv Player",
        "category": "poll",
        "enabled": enabled,
        "configured": configured,
        "status": status,
        "last_run_at": last_run_at,
        "last_error": last_error,
        "detail": detail,
        "can_sync": True,
    }


def _build_plex_health(db: Session) -> dict[str, Any]:
    cfg = get_settings().yaml_config.plex
    last_wh = _last_webhook_at(db, ("plex", "tautulli"))
    configured = bool(last_wh or cfg.library_map)
    return {
        "name": "plex",
        "label": "Plex / Tautulli",
        "category": "webhook",
        "enabled": True,
        "configured": configured,
        "status": "healthy",
        "last_run_at": last_wh,
        "last_webhook_at": last_wh,
        "last_error": None,
        "detail": "Webhook receiver active" if last_wh else "Awaiting webhook events",
        "can_sync": False,
    }


def _build_jellyfin_health(db: Session) -> dict[str, Any]:
    settings = get_settings()
    last_wh = _last_webhook_at(db, ("jellyfin",))
    configured = bool((settings.jellyfin_url or "").strip() or last_wh)
    return {
        "name": "jellyfin",
        "label": "Jellyfin",
        "category": "webhook",
        "enabled": True,
        "configured": configured,
        "status": "healthy" if configured else "unconfigured",
        "last_run_at": last_wh,
        "last_webhook_at": last_wh,
        "last_error": None,
        "detail": "Webhook receiver active" if last_wh else (
            "Configured · awaiting webhook" if configured else "Webhook receiver available"
        ),
        "can_sync": False,
    }


def _build_youtube_health(db: Session) -> dict[str, Any]:
    cfg = get_settings().yaml_config.youtube
    last_wh = _last_webhook_at(db, ("youtube",))
    ops_err = _ops_last_error(db, "youtube")
    has_rules = bool(
        get_state(db, "youtube:rules")
        or cfg.channel_allowlist
        or cfg.channel_blocklist
        or cfg.viewer_allowlist
    )
    configured = bool(last_wh or has_rules)
    last_error: Optional[str] = None
    if ops_err:
        status = "error"
        last_error = ops_err
        detail = ops_err
    elif last_wh:
        status = "healthy"
        detail = "Extension webhook active"
    elif configured:
        status = "healthy"
        detail = "Rules configured · awaiting webhook"
    else:
        status = "unconfigured"
        detail = "Webhook receiver available"
    return {
        "name": "youtube",
        "label": "YouTube Extension",
        "category": "webhook",
        "enabled": True,
        "configured": configured,
        "status": status,
        "last_run_at": last_wh,
        "last_webhook_at": last_wh,
        "last_error": last_error,
        "detail": detail,
        "can_sync": False,
    }


def _build_asbplayer_health(db: Session) -> dict[str, Any]:
    cfg = get_settings().yaml_config.asbplayer
    enabled = bool(cfg.enabled)
    last_wh = _last_webhook_at(db, ("asbplayer",))
    ops_err = _ops_last_error(db, "asbplayer")
    configured = bool(last_wh)
    last_error: Optional[str] = None
    if not enabled:
        status = "disabled"
        detail = "asbplayer disabled (webhook still accepts events)"
    elif ops_err:
        status = "error"
        last_error = ops_err
        detail = ops_err
    elif last_wh:
        status = "healthy"
        detail = "Webhook receiver active"
    else:
        status = "unconfigured"
        detail = "Webhook receiver available"
    return {
        "name": "asbplayer",
        "label": "asbplayer",
        "category": "webhook",
        "enabled": enabled,
        "configured": configured,
        "status": status,
        "last_run_at": last_wh,
        "last_webhook_at": last_wh,
        "last_error": last_error,
        "detail": detail,
        "can_sync": False,
    }


@router.get("/health/integrations")
def health_integrations(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Unified live operational health summary across all integrations + Tadoku + Sheets."""
    items = [
        _build_tadoku_auth_health(db),
        _build_tadoku_canary_health(db),
        _build_sheets_health(db),
        _build_gsm_health(db),
        _build_hoshi_health(db),
        _build_mokuro_health(db),
        _build_fushi_health(db),
        _build_abs_health(db),
        _build_plex_health(db),
        _build_jellyfin_health(db),
        _build_youtube_health(db),
        _build_asbplayer_health(db),
        _build_steam_health(db),
        _build_anki_health(db),
        _build_spotify_health(db),
        _build_mpv_health(db),
    ]

    alerts: list[dict[str, str]] = []
    for item in items:
        # Only enabled integrations in explicit error state produce alerts.
        if item.get("enabled") and item.get("status") == "error":
            alerts.append(
                {
                    "source": str(item["name"]),
                    "label": str(item.get("label") or item["name"]),
                    "message": str(
                        item.get("last_error")
                        or item.get("detail")
                        or f"{item['name']} is unhealthy"
                    ),
                }
            )

    payload: dict[str, Any] = {
        "ok": len(alerts) == 0,
        "checked_at": _utc_now_iso(),
        "unhealthy_count": len(alerts),
        "alerts": alerts,
        "integrations": items,
    }
    for item in items:
        payload[item["name"]] = item
    return payload


@router.post("/ops/sync/{name}")
def ops_sync_source(name: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Trigger an on-demand sync/poll uniformly for any supported integration."""
    key = (name or "").strip().lower()
    if key not in SYNC_SOURCES:
        raise HTTPException(status_code=404, detail=f"Unknown sync source: {name}")

    try:
        if key == "sheets":
            cfg = get_settings().yaml_config.sheets
            if not cfg.enabled:
                return {
                    "ok": False,
                    "source": "sheets",
                    "message": "Google Sheets sync is disabled",
                    "detail": {"reason": "sheets_disabled"},
                }
            from app.sheets.sync import full_sync

            res = full_sync(db, run_tadoku=False)
            errors = extract_sheets_errors(res)
            ok = len(errors) == 0
            err_msg = "; ".join(errors[:4])
            record_ops_run(db, "sheets", ok=ok, error=err_msg)
            if ok:
                record_ops_run(db, "sheets_pull", ok=True)
                record_ops_run(db, "sheets_push", ok=True)
            return {
                "ok": ok,
                "source": "sheets",
                "message": "Sheets sync completed" if ok else err_msg,
                "detail": res,
            }

        if key == "tadoku_canary":
            from app.tadoku.upstream_monitor import run_minimal_probes

            report = run_minimal_probes()
            detail = report.to_dict()
            err = ""
            if not report.ok:
                failed = [
                    f"{p.name}: {p.detail}" for p in report.probes if not p.ok
                ]
                err = "; ".join(failed) or report.skipped_reason or "Canary failed"
            record_ops_run(db, "tadoku_canary", ok=report.ok, error=err)
            return {
                "ok": bool(report.ok),
                "source": "tadoku_canary",
                "message": "All canary probes passed" if report.ok else err,
                "detail": detail,
            }

        if key == "hoshi":
            from app.ingest.hoshi import poll_hoshi

            res = poll_hoshi(db)
            detail = res.to_dict()
            if res.logs_created:
                mark_sheets_dirty(db)
            err = "" if res.ok else (res.reason or "; ".join(res.errors[:3]) or "Hoshi poll failed")
            if get_settings().yaml_config.hoshi.enabled:
                record_ops_run(db, "hoshi", ok=bool(res.ok), error=err)
            return {
                "ok": bool(res.ok),
                "source": "hoshi",
                "message": (
                    f"Hoshi sync ok (sessions={res.sessions_added}, logs={res.logs_created})"
                    if res.ok
                    else err
                ),
                "detail": detail,
            }

        if key == "gsm":
            from app.ingest.gsm import process_auto_export

            res = process_auto_export(db)
            ok = bool(res.get("ok", True))
            if res.get("created"):
                mark_sheets_dirty(db)
            msg = str(
                res.get("error")
                or res.get("message")
                or res.get("reason")
                or ("ok" if ok else "GSM sync failed")
            )
            if getattr(get_settings().yaml_config.gsm, "enabled", True):
                record_ops_run(db, "gsm", ok=ok, error="" if ok else msg)
            return {
                "ok": ok,
                "source": "gsm",
                "message": msg,
                "detail": res,
            }

        if key == "audiobookshelf":
            from app.ingest.audiobookshelf import poll_sessions

            res = poll_sessions(db)
            ok = bool(res.get("ok", True))
            msg = str(
                res.get("error")
                or res.get("message")
                or res.get("reason")
                or ("ok" if ok else "ABS sync failed")
            )
            if getattr(get_settings().yaml_config.audiobookshelf, "enabled", False):
                record_ops_run(db, "audiobookshelf", ok=ok, error="" if ok else msg)
            return {
                "ok": ok,
                "source": "audiobookshelf",
                "message": msg,
                "detail": res,
            }

        # Registry-backed poll integrations: mokuro, fushi, steam, anki, spotify, mpv
        from app.ingest.registry import is_enabled, run_poll

        res = run_poll(db, key)
        if res.logs_created:
            mark_sheets_dirty(db)
        err = "" if res.ok else (res.message or "; ".join(res.errors[:3]) or f"{key} sync failed")
        if is_enabled(get_settings().yaml_config, key):
            record_ops_run(db, key, ok=bool(res.ok), error=err)
        return {
            "ok": bool(res.ok),
            "source": key,
            "message": res.message or ("ok" if res.ok else err),
            "detail": res.to_dict(),
        }
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("ops sync failed for %s", key)
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
        record_ops_run(db, key, ok=False, error=str(exc))
        return {
            "ok": False,
            "source": key,
            "message": str(exc),
            "detail": {"error": str(exc)},
        }


def _runtime_settings_payload(db: Session) -> dict[str, Any]:
    defaults = _default_tool_urls()
    overrides = _read_runtime_overrides(db)
    effective = {
        "plex_url": overrides["plex_url"] or defaults["plex_url"],
        "jellyfin_url": overrides["jellyfin_url"] or defaults["jellyfin_url"],
        "tautulli_url": overrides["tautulli_url"] or defaults["tautulli_url"],
    }
    alert_state = get_alerts_state(db)
    return {
        **effective,
        "defaults": defaults,
        "overrides": overrides,
        "app_timezone": get_app_timezone_name(db),
        "alerts": get_alerts_config(db),
        "alerts_state": {
            "last_sent_at": alert_state.get("last_sent_at"),
            "last_error": alert_state.get("last_error") or "",
            "last_source": alert_state.get("last_source") or "",
        },
    }


@router.get("/settings/runtime")
def get_runtime_settings(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Read runtime preferences (remote tool URLs, timezone, outbound alert config)."""
    return _runtime_settings_payload(db)


@router.put("/settings/runtime")
def put_runtime_settings(
    body: dict[str, Any],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Validate and persist runtime settings (applies immediately without restart)."""
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Request body must be a JSON object")

    # Validate ALL fields before persisting anything so invalid requests never partially commit.
    overrides = _read_runtime_overrides(db)
    url_changed = False
    for field in ("plex_url", "jellyfin_url", "tautulli_url"):
        if field in body:
            raw_val = "" if body[field] is None else str(body[field]).strip()
            try:
                overrides[field] = validate_http_url(raw_val, allow_empty=True)
            except ValueError as exc:
                raise HTTPException(
                    status_code=400, detail=f"{field}: {exc}"
                ) from exc
            url_changed = True

    validated_tz: Optional[str] = None
    if "app_timezone" in body and body["app_timezone"] is not None:
        tz_raw = str(body["app_timezone"]).strip()
        if tz_raw:
            try:
                validated_tz, _ = resolve_timezone(tz_raw, db)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    validated_alerts: Optional[dict[str, Any]] = None
    if "alerts" in body and body["alerts"] is not None:
        try:
            validated_alerts = build_validated_alerts_config(
                get_alerts_config(db), body["alerts"]
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # All validations passed — now persist cleanly.
    if validated_tz is not None:
        set_app_timezone_name(db, validated_tz)
    if validated_alerts is not None:
        save_alerts_config(db, validated_alerts)
    if url_changed:
        set_state(db, RUNTIME_SETTINGS_KEY, json.dumps(overrides, ensure_ascii=False))

    return _runtime_settings_payload(db)


@router.post("/alerts/test")
def alerts_test_route(
    body: Optional[dict[str, Any]] = Body(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Send a test outbound alert immediately (bypasses cooldown).

    Accepts optional unsaved alert overrides in the JSON body (flat fields or
    nested under ``alerts``) and dispatches against them without mutating
    persisted runtime settings. Falls back to saved alert settings when omitted.
    """
    raw_overrides: Optional[dict[str, Any]] = None
    if body is not None:
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=400, detail="Request body must be a JSON object"
            )
        candidate = body.get("alerts") if "alerts" in body else body
        if candidate is not None:
            if not isinstance(candidate, dict):
                raise HTTPException(
                    status_code=400, detail="alerts config must be a JSON object"
                )
            if candidate:
                raw_overrides = candidate

    if not raw_overrides:
        return send_test_alert(db)

    from app.core import alerts as alerts_mod

    try:
        cfg = build_validated_alerts_config(get_alerts_config(db), raw_overrides)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    webhook_url = (cfg.get("webhook_url") or "").strip()
    if not webhook_url:
        return {
            "ok": False,
            "sent": False,
            "error": "Alert webhook URL is not configured",
            "unsaved_override": True,
        }

    try:
        validated_url = validate_http_url(webhook_url, allow_empty=False)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    provider = alerts_mod.detect_provider(
        validated_url, str(cfg.get("provider") or "auto")
    )
    now_iso = _utc_now_iso()
    headers, json_body, text_body = alerts_mod.build_alert_request(
        provider,
        validated_url,
        source="test",
        title="Test alert",
        message="Immersion Tracker outbound alerts are configured and working.",
        severity="info",
        timestamp=now_iso,
    )
    try:
        delivery = alerts_mod._send_http(
            validated_url,
            headers,
            json_body,
            text_body,
            alerts_mod._ALERT_TIMEOUT_SECONDS,
        )
    except Exception as exc:  # noqa: BLE001
        delivery = {
            "ok": False,
            "sent": False,
            "error": f"Alert dispatch error ({type(exc).__name__})",
        }
    return {
        **delivery,
        "source": "test",
        "provider": provider,
        "suppressed": False,
        "unsaved_override": True,
    }
