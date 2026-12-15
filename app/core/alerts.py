"""Outbound operational failure alerts (Discord / ntfy / generic webhooks)
with per-source cooldown deduplication and lightweight ops status recording.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from urllib.parse import urlsplit

import httpx
from sqlalchemy.orm import Session

from app.sheets.state import get_state, set_state

logger = logging.getLogger(__name__)

_ACTIVE_ALERT_URLS_LOCK = threading.Lock()
_ACTIVE_ALERT_URLS: set[str] = set()
_DISCORD_WEBHOOK_RE = re.compile(
    r"(https?://(?:[\w.-]+\.)?discord(?:app)?\.com/api/webhooks/)[^\s\"'<>]+",
    re.IGNORECASE,
)


class _AlertUrlRedactingFilter(logging.Filter):
    """Prevent httpx/httpcore log records from leaking alert webhook URLs or secrets."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:  # noqa: BLE001
            return True
        with _ACTIVE_ALERT_URLS_LOCK:
            active = tuple(_ACTIVE_ALERT_URLS)
        redacted = rendered
        changed = False
        for secret_url in active:
            if secret_url and secret_url in redacted:
                redacted = redacted.replace(secret_url, "<redacted-alert-webhook>")
                changed = True
        new_redacted = _DISCORD_WEBHOOK_RE.sub(r"\1<redacted>", redacted)
        if new_redacted != redacted:
            redacted = new_redacted
            changed = True
        if changed:
            record.msg = redacted
            record.args = ()
        return True


def _silence_httpx_loggers() -> None:
    """Keep httpx/httpcore at WARNING and attach URL redaction filter idempotently."""
    for name in ("httpx", "httpcore"):
        log = logging.getLogger(name)
        if log.level == logging.NOTSET or log.level < logging.WARNING:
            log.setLevel(logging.WARNING)
        if not any(isinstance(f, _AlertUrlRedactingFilter) for f in log.filters):
            log.addFilter(_AlertUrlRedactingFilter())


_silence_httpx_loggers()

ALERTS_CONFIG_KEY = "ops:alerts_config"
ALERTS_STATE_KEY = "ops:alerts_state"
OPS_LAST_RUN_PREFIX = "ops:last_run:"
OPS_LAST_ERROR_PREFIX = "ops:last_error:"

VALID_PROVIDERS = frozenset({"auto", "discord", "ntfy", "generic"})
VALID_SEVERITIES = frozenset({"info", "warning", "error", "critical"})

DEFAULT_ALERTS_CONFIG: dict[str, Any] = {
    "enabled": False,
    "webhook_url": "",
    "provider": "auto",
    "cooldown_minutes": 60,
    "notify_tadoku_auth": True,
    "notify_tadoku_canary": True,
    "notify_integrations": True,
    "notify_submit_failures": True,
}

_ALERT_TIMEOUT_SECONDS = 10.0
_MAX_SENT_TRACKED = 200
_MAX_SENT_AGE_SECONDS = 7 * 86400

# Optional signature for injectable HTTP senders in tests:
# sender(url, headers, json_body, text_body, timeout) -> dict[str, Any]
AlertSenderFn = Callable[
    [str, dict[str, str], Optional[dict[str, Any]], Optional[str], float],
    dict[str, Any],
]


def _utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def validate_http_url(url: str, *, allow_empty: bool = True) -> str:
    """Validate an http:// or https:// URL without control chars or unsafe schemes."""
    cleaned = (url or "").strip()
    if not cleaned:
        if allow_empty:
            return ""
        raise ValueError("URL must not be empty")
    if len(cleaned) > 2048:
        raise ValueError("URL is too long")
    if any(ord(ch) <= 32 or ord(ch) >= 127 for ch in cleaned):
        raise ValueError("URL contains invalid whitespace or control characters")
    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError("URL must start with http:// or https://")
    if not parsed.hostname:
        raise ValueError("URL must include a hostname")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("URL has an invalid port") from exc
    return cleaned


def alerts_network_blocked() -> bool:
    """Prevent accidental outbound alert HTTP calls during pytest runs."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        allow = (os.environ.get("IMMERSION_ALERTS_ALLOW_IN_TESTS") or "").strip().lower()
        return allow not in ("1", "true", "yes", "on")
    return False


def detect_provider(webhook_url: str, configured_provider: str = "auto") -> str:
    """Resolve effective provider format ('discord', 'ntfy', or 'generic')."""
    prov = (configured_provider or "auto").strip().lower()
    if prov in ("discord", "ntfy", "generic"):
        return prov
    parsed = urlsplit((webhook_url or "").strip())
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()
    if (
        host in ("discord.com", "discordapp.com", "canary.discord.com", "ptb.discord.com")
        or host.endswith(".discord.com")
        or host.endswith(".discordapp.com")
    ) and "/api/webhooks/" in path:
        return "discord"
    if host == "ntfy.sh" or host.endswith(".ntfy.sh") or host.startswith("ntfy."):
        return "ntfy"
    return "generic"


def _ascii_header(value: str, max_len: int = 200) -> str:
    """Sanitize a string for safe HTTP header transmission (single-line ASCII)."""
    single = " ".join((value or "").splitlines()).strip()
    ascii_only = single.encode("ascii", errors="replace").decode("ascii")
    return ascii_only[:max_len] or "Immersion Tracker Alert"


def build_alert_request(
    provider: str,
    url: str,
    *,
    source: str,
    title: str,
    message: str,
    severity: str = "warning",
    timestamp: Optional[str] = None,
) -> tuple[dict[str, str], Optional[dict[str, Any]], Optional[str]]:
    """Build (headers, json_body, text_body) for the resolved webhook provider."""
    ts = timestamp or _utc_now_iso()
    sev = severity if severity in VALID_SEVERITIES else "warning"
    eff_provider = detect_provider(url, provider)

    if eff_provider == "discord":
        badge = {
            "critical": "[CRITICAL]",
            "error": "[ERROR]",
            "warning": "[WARN]",
            "info": "[INFO]",
        }.get(sev, "[ALERT]")
        content = f"{badge} **{title}** (`{source}`)\n{message}"
        if len(content) > 1950:
            content = content[:1947] + "..."
        return (
            {
                "Content-Type": "application/json",
                "User-Agent": "immersion-tracker/alerts",
            },
            {"content": content},
            None,
        )

    if eff_provider == "ntfy":
        priority = {
            "critical": "urgent",
            "error": "high",
            "warning": "default",
            "info": "low",
        }.get(sev, "default")
        tags = {
            "critical": "rotating_light",
            "error": "x",
            "warning": "warning",
            "info": "information_source",
        }.get(sev, "warning")
        body = f"{message}\n\nSource: {source}\nTime: {ts}"
        return (
            {
                "Title": _ascii_header(f"Immersion Tracker: {title}"),
                "Priority": priority,
                "Tags": tags,
                "Content-Type": "text/plain; charset=utf-8",
                "User-Agent": "immersion-tracker/alerts",
            },
            None,
            body,
        )

    return (
        {
            "Content-Type": "application/json",
            "User-Agent": "immersion-tracker/alerts",
        },
        {
            "source": source,
            "severity": sev,
            "title": title,
            "message": message,
            "timestamp": ts,
        },
        None,
    )


def _load_json_state(db: Session, key: str) -> dict[str, Any]:
    raw = get_state(db, key)
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def get_alerts_config(db: Session) -> dict[str, Any]:
    """Read persisted outbound alert configuration merged with defaults."""
    stored = _load_json_state(db, ALERTS_CONFIG_KEY)
    cfg = dict(DEFAULT_ALERTS_CONFIG)
    for k in DEFAULT_ALERTS_CONFIG:
        if k in stored:
            cfg[k] = stored[k]
    cfg["enabled"] = bool(cfg.get("enabled", False))
    cfg["webhook_url"] = str(cfg.get("webhook_url") or "").strip()
    prov = str(cfg.get("provider") or "auto").strip().lower()
    cfg["provider"] = prov if prov in VALID_PROVIDERS else "auto"
    try:
        cd = int(cfg.get("cooldown_minutes", 60))
    except (TypeError, ValueError):
        cd = 60
    cfg["cooldown_minutes"] = max(1, min(10080, cd))
    for flag in (
        "notify_tadoku_auth",
        "notify_tadoku_canary",
        "notify_integrations",
        "notify_submit_failures",
    ):
        cfg[flag] = bool(cfg.get(flag, True))
    return cfg


def build_validated_alerts_config(
    base: dict[str, Any], updates: dict[str, Any]
) -> dict[str, Any]:
    """Validate alert config updates against ``base`` without writing to DB."""
    if not isinstance(updates, dict):
        raise ValueError("alerts config must be an object")
    cfg = dict(base)

    if "enabled" in updates:
        cfg["enabled"] = bool(updates["enabled"])
    if "webhook_url" in updates:
        cfg["webhook_url"] = validate_http_url(
            str(updates["webhook_url"] or ""), allow_empty=True
        )
    if "provider" in updates:
        prov = str(updates["provider"] or "auto").strip().lower()
        if prov not in VALID_PROVIDERS:
            raise ValueError(f"Invalid alert provider: {prov!r}")
        cfg["provider"] = prov
    if "cooldown_minutes" in updates:
        try:
            cd = int(updates["cooldown_minutes"])
        except (TypeError, ValueError) as exc:
            raise ValueError("cooldown_minutes must be an integer") from exc
        if cd < 1 or cd > 10080:
            raise ValueError("cooldown_minutes must be between 1 and 10080")
        cfg["cooldown_minutes"] = cd
    for flag in (
        "notify_tadoku_auth",
        "notify_tadoku_canary",
        "notify_integrations",
        "notify_submit_failures",
    ):
        if flag in updates:
            cfg[flag] = bool(updates[flag])

    return cfg


def save_alerts_config(db: Session, updates: dict[str, Any]) -> dict[str, Any]:
    """Validate and persist outbound alert configuration."""
    cfg = build_validated_alerts_config(get_alerts_config(db), updates)
    set_state(db, ALERTS_CONFIG_KEY, json.dumps(cfg, ensure_ascii=False))
    return cfg


def get_alerts_state(db: Session) -> dict[str, Any]:
    """Read deduplication & last delivery state."""
    state = _load_json_state(db, ALERTS_STATE_KEY)
    sent = state.get("sent")
    if not isinstance(sent, dict):
        sent = {}
    return {
        "sent": sent,
        "last_sent_at": state.get("last_sent_at"),
        "last_error": state.get("last_error") or "",
        "last_source": state.get("last_source") or "",
    }


def _save_alerts_state(db: Session, state: dict[str, Any]) -> None:
    sent = state.get("sent")
    if isinstance(sent, dict):
        now_ts = time.time()
        pruned = {
            k: float(v)
            for k, v in sent.items()
            if isinstance(v, (int, float)) and (now_ts - float(v)) <= _MAX_SENT_AGE_SECONDS
        }
        if len(pruned) > _MAX_SENT_TRACKED:
            items = sorted(pruned.items(), key=lambda kv: kv[1], reverse=True)
            pruned = dict(items[:_MAX_SENT_TRACKED])
        state["sent"] = pruned
    set_state(db, ALERTS_STATE_KEY, json.dumps(state, ensure_ascii=False))


def _category_flag_for_source(source: str) -> str:
    s = (source or "").strip().lower()
    if s in ("tadoku_auth", "tadoku_session"):
        return "notify_tadoku_auth"
    if s in ("tadoku_canary", "tadoku_upstream"):
        return "notify_tadoku_canary"
    if s in ("tadoku_submit", "tadoku_process"):
        return "notify_submit_failures"
    return "notify_integrations"


def _dedup_key(source: str, title: str, message: str, fingerprint: str) -> str:
    raw = (fingerprint or "").strip() or f"{title}|{message}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"{(source or 'ops').strip().lower()}:{digest}"


def _send_http(
    url: str,
    headers: dict[str, str],
    json_body: Optional[dict[str, Any]],
    text_body: Optional[str],
    timeout: float = _ALERT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Perform the outbound webhook POST (never logs webhook_url)."""
    if alerts_network_blocked():
        return {
            "ok": False,
            "sent": False,
            "blocked": True,
            "error": "Outbound alert HTTP requests are blocked in test mode",
        }
    _silence_httpx_loggers()
    with _ACTIVE_ALERT_URLS_LOCK:
        _ACTIVE_ALERT_URLS.add(url)
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            if json_body is not None:
                resp = client.post(url, headers=headers, json=json_body)
            else:
                resp = client.post(
                    url,
                    headers=headers,
                    content=(text_body or "").encode("utf-8"),
                )
        if 200 <= resp.status_code < 300:
            return {"ok": True, "sent": True, "status_code": resp.status_code}
        return {
            "ok": False,
            "sent": False,
            "status_code": resp.status_code,
            "error": f"Webhook returned HTTP {resp.status_code}",
        }
    except httpx.TimeoutException:
        return {"ok": False, "sent": False, "error": "Webhook request timed out"}
    except httpx.HTTPError as exc:
        return {
            "ok": False,
            "sent": False,
            "error": f"Webhook transport error ({type(exc).__name__})",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "sent": False,
            "error": f"Webhook send failed ({type(exc).__name__})",
        }
    finally:
        with _ACTIVE_ALERT_URLS_LOCK:
            _ACTIVE_ALERT_URLS.discard(url)


def send_alert(
    db: Optional[Session],
    source: str,
    title: str,
    message: str,
    *,
    severity: str = "warning",
    fingerprint: str = "",
    force: bool = False,
    sender: Optional[AlertSenderFn] = None,
) -> dict[str, Any]:
    """Dispatch an operational alert if enabled and outside cooldown.

    Never raises uncaught exceptions so scheduler loops remain safe.
    """
    owns_session = False
    try:
        if db is None:
            from sqlalchemy.orm import sessionmaker

            from app.db.session import get_engine

            SessionLocal = sessionmaker(
                bind=get_engine(), autoflush=False, autocommit=False
            )
            db = SessionLocal()
            owns_session = True

        cfg = get_alerts_config(db)
        webhook_url = (cfg.get("webhook_url") or "").strip()
        if not force and not cfg.get("enabled"):
            return {"ok": True, "sent": False, "suppressed": True, "reason": "disabled"}

        if not webhook_url:
            return {
                "ok": False,
                "sent": False,
                "error": "Alert webhook URL is not configured",
            }

        try:
            validated_url = validate_http_url(webhook_url, allow_empty=False)
        except ValueError as exc:
            return {"ok": False, "sent": False, "error": str(exc)}

        if not force:
            flag = _category_flag_for_source(source)
            if not cfg.get(flag, True):
                return {
                    "ok": True,
                    "sent": False,
                    "suppressed": True,
                    "reason": f"category_disabled:{flag}",
                }

        provider = detect_provider(validated_url, str(cfg.get("provider") or "auto"))
        state = get_alerts_state(db)
        dkey = _dedup_key(source, title, message, fingerprint)
        now_epoch = time.time()
        cooldown_sec = max(1, int(cfg.get("cooldown_minutes") or 60)) * 60

        if not force:
            prev_ts = state["sent"].get(dkey)
            if isinstance(prev_ts, (int, float)) and (now_epoch - float(prev_ts)) < cooldown_sec:
                return {
                    "ok": True,
                    "sent": False,
                    "suppressed": True,
                    "reason": "cooldown",
                    "source": source,
                    "provider": provider,
                }

        now_iso = _utc_now_iso()
        headers, json_body, text_body = build_alert_request(
            provider,
            validated_url,
            source=source,
            title=title,
            message=message,
            severity=severity,
            timestamp=now_iso,
        )

        dispatch = sender or _send_http
        delivery = dispatch(
            validated_url, headers, json_body, text_body, _ALERT_TIMEOUT_SECONDS
        )
        ok = bool(delivery.get("ok"))

        if ok:
            if not force:
                state["sent"][dkey] = now_epoch
            state["last_sent_at"] = now_iso
            state["last_error"] = ""
            state["last_source"] = source
            logger.info(
                "ops alert sent source=%s provider=%s status=%s",
                source,
                provider,
                delivery.get("status_code"),
            )
        else:
            state["last_error"] = str(delivery.get("error") or "delivery failed")[:300]
            state["last_source"] = source
            logger.warning(
                "ops alert delivery failed source=%s provider=%s error=%s",
                source,
                provider,
                state["last_error"],
            )

        try:
            _save_alerts_state(db, state)
        except Exception:  # noqa: BLE001
            logger.debug("failed to persist alerts state", exc_info=True)

        return {
            **delivery,
            "source": source,
            "provider": provider,
            "suppressed": False,
        }
    except Exception as exc:  # noqa: BLE001
        logger.debug("send_alert encountered unexpected error: %s", type(exc).__name__, exc_info=True)
        return {
            "ok": False,
            "sent": False,
            "error": f"Alert dispatch error ({type(exc).__name__})",
        }
    finally:
        if owns_session and db is not None:
            try:
                db.close()
            except Exception:  # noqa: BLE001
                pass


def send_test_alert(
    db: Session,
    *,
    sender: Optional[AlertSenderFn] = None,
) -> dict[str, Any]:
    """Send a forced test notification bypassing cooldown and enabled toggles."""
    return send_alert(
        db,
        source="test",
        title="Test alert",
        message="Immersion Tracker outbound alerts are configured and working.",
        severity="info",
        fingerprint="test",
        force=True,
        sender=sender,
    )


def record_ops_run(
    db: Optional[Session],
    source: str,
    *,
    ok: bool,
    error: str = "",
) -> None:
    """Persist lightweight last-run timestamp and last-error for operational health."""
    src = (source or "").strip().lower()
    if not src:
        return
    owns_session = False
    try:
        if db is None:
            from sqlalchemy.orm import sessionmaker

            from app.db.session import get_engine

            SessionLocal = sessionmaker(
                bind=get_engine(), autoflush=False, autocommit=False
            )
            db = SessionLocal()
            owns_session = True
        set_state(db, f"{OPS_LAST_RUN_PREFIX}{src}", _utc_now_iso())
        set_state(
            db,
            f"{OPS_LAST_ERROR_PREFIX}{src}",
            "" if ok else str(error or "failed").strip()[:500],
        )
    except Exception:  # noqa: BLE001
        logger.debug("record_ops_run failed for %s", src, exc_info=True)
    finally:
        if owns_session and db is not None:
            try:
                db.close()
            except Exception:  # noqa: BLE001
                pass


def extract_sheets_errors(res: Any) -> list[str]:
    """Recursively collect error/reason strings from Sheets sync result dicts.

    ``pull_user_edits``, ``push_db_to_sheets``, and ``full_sync`` catch per-step
    exceptions and embed ``{"ok": False, "error": ...}`` inside nested dicts
    even when the outer envelope has ``"ok": True`` or omits ``"pull"/"push"``.
    """
    errors: list[str] = []
    seen: set[str] = set()

    def _add(msg: str) -> None:
        cleaned = (msg or "").strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            errors.append(cleaned)

    def _walk(node: Any, path: str, depth: int) -> None:
        if depth > 6 or not isinstance(node, dict):
            return
        if node.get("ok") is False:
            detail = (
                str(node.get("error") or "").strip()
                or str(node.get("reason") or "").strip()
                or str(node.get("message") or "").strip()
                or "step failed"
            )
            _add(f"{path}: {detail}" if path else detail)
        for key, val in node.items():
            if isinstance(val, dict):
                child_path = f"{path}.{key}" if path else str(key)
                _walk(val, child_path, depth + 1)

    _walk(res, "", 0)
    return errors
