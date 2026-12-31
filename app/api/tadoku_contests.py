"""Multi-contest Tadoku picker, active contest state, and Inbox Tadoku pull."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.tadoku.client import (
    is_contest_ended,
    is_contest_upcoming,
    live_submit_blocked,
    load_active_contests_state,
    load_cached_registrations,
    save_active_contests_state,
    save_cached_registrations,
)
from app.tadoku.rules import effective_source_modes
from app.tadoku.session import ensure_session, resolve_cookie

logger = logging.getLogger(__name__)

router = APIRouter()


class TadokuContestsUpdate(BaseModel):
    registration_ids: Optional[list[str]] = None
    race_contest_id: Optional[str] = None
    race_contest_name: Optional[str] = None
    contests_meta: Optional[dict[str, dict[str, Any]]] = None


class TadokuPullIn(BaseModel):
    user_id: Optional[str] = None
    dry_run: bool = False
    q: Optional[str] = None
    title_query: Optional[str] = None
    series_key: Optional[str] = None


def _api_base() -> str:
    cfg = get_settings().yaml_config.tadoku
    return (cfg.api_base or "https://tadoku.app/api/internal/immersion").rstrip("/")


def _normalize_registration(
    raw: dict[str, Any],
    *,
    selected_ids: set[str],
    now: Optional[datetime] = None,
) -> Optional[dict[str, Any]]:
    rid = str(raw.get("registration_id") or raw.get("id") or "").strip()
    if not rid:
        return None
    contest = raw.get("contest") if isinstance(raw.get("contest"), dict) else {}
    cid = str(contest.get("id") or raw.get("contest_id") or "").strip()
    name = str(
        contest.get("title")
        or contest.get("name")
        or raw.get("contest_name")
        or raw.get("title")
        or raw.get("name")
        or rid
    ).strip()
    contest_start = (
        contest.get("contest_start")
        or contest.get("start")
        or contest.get("starts_at")
        or raw.get("contest_start")
        or ""
    )
    contest_end = (
        contest.get("contest_end")
        or contest.get("end")
        or contest.get("ends_at")
        or raw.get("contest_end")
        or ""
    )
    official = bool(contest.get("official", raw.get("official", False)))
    raw_langs = raw.get("languages") or contest.get("languages") or []
    languages: list[str] = []
    if isinstance(raw_langs, list):
        for item in raw_langs:
            if isinstance(item, dict):
                code = str(item.get("code") or item.get("name") or "").strip()
                if code:
                    languages.append(code)
            elif item:
                languages.append(str(item).strip())

    ended = is_contest_ended(contest_end, now=now)
    upcoming = is_contest_upcoming(contest_start, now=now)
    return {
        "registration_id": rid,
        "contest_id": cid,
        "contest_name": name,
        "contest_start": str(contest_start or ""),
        "contest_end": str(contest_end or ""),
        "ended": ended,
        "upcoming": upcoming,
        "selected": rid in selected_ids,
        "official": official,
        "languages": languages,
    }


def _fetch_ongoing_registrations_live(cookie: str) -> tuple[bool, list[dict[str, Any]], str]:
    """
    Fetch GET {api_base}/contests/ongoing-registrations from Tadoku.

    Returns (ok, raw_list, detail_message). Retries once after 401 if credentials exist.
    """
    url = f"{_api_base()}/contests/ongoing-registrations"
    headers = {
        "Cookie": cookie,
        "Accept": "application/json",
        "Origin": "https://tadoku.app",
        "Referer": "https://tadoku.app/logs/new",
        "User-Agent": "immersion-tracker/tadoku-contests",
    }
    try:
        with httpx.Client(timeout=25.0, headers=headers, follow_redirects=True) as client:
            r = client.get(url)
            if r.status_code == 401:
                try:
                    new_cookie = ensure_session(force_login=True)
                except Exception:  # noqa: BLE001
                    new_cookie = ""
                if new_cookie:
                    headers["Cookie"] = new_cookie
                    client.headers["Cookie"] = new_cookie
                    r = client.get(url, headers=headers)
            if r.status_code == 401:
                return False, [], "Tadoku session expired; refresh login to load ongoing registrations."
            if r.status_code != 200:
                return False, [], f"Tadoku returned HTTP {r.status_code} while loading registrations."
            data = r.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("tadoku ongoing-registrations fetch failed: %s", type(exc).__name__)
        return False, [], f"Could not reach tadoku.app ({type(exc).__name__}); showing cached contests."

    if isinstance(data, list):
        regs = [item for item in data if isinstance(item, dict)]
    elif isinstance(data, dict):
        raw_list = data.get("registrations") or data.get("Registrations") or []
        regs = [item for item in raw_list if isinstance(item, dict)]
    else:
        regs = []
    return True, regs, ""


def _contests_response(db: Session, *, state: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    cfg = get_settings().yaml_config
    st = state if state is not None else load_active_contests_state(db, cfg=cfg.tadoku)
    return {
        "ok": True,
        **st,
        "effective_source_modes": effective_source_modes(cfg),
    }


@router.get("/tadoku/contests")
def get_tadoku_contests(db: Session = Depends(get_db)):
    """Return active Tadoku contest selection (DB or YAML fallback) + effective source modes."""
    return _contests_response(db)


@router.patch("/tadoku/contests")
def patch_tadoku_contests(
    body: TadokuContestsUpdate,
    db: Session = Depends(get_db),
):
    """Persist selected Tadoku registration UUIDs and primary race contest."""
    cfg = get_settings().yaml_config
    updated = save_active_contests_state(
        db,
        registration_ids=body.registration_ids,
        race_contest_id=body.race_contest_id,
        race_contest_name=body.race_contest_name,
        contests_meta=body.contests_meta,
        cfg=cfg.tadoku,
    )
    return _contests_response(db, state=updated)


@router.get("/tadoku/registrations")
def get_tadoku_registrations(db: Session = Depends(get_db)):
    """
    Fetch user's ongoing Tadoku registrations, annotate ended contests, and
    return currently saved contest selections + effective per-source modes.

    Gracefully returns cached/empty registrations with a clear message when
    offline, logged out, or in dry-run/test mode.
    """
    now = datetime.now(timezone.utc)
    cfg = get_settings().yaml_config
    state = load_active_contests_state(db, cfg=cfg.tadoku, now=now)
    selected_ids = set(state.get("registration_ids") or [])
    modes = effective_source_modes(cfg)

    def _annotate_list(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for raw in items:
            norm = _normalize_registration(raw, selected_ids=selected_ids, now=now)
            if norm is not None:
                out.append(norm)
        return out

    if live_submit_blocked():
        cached = _annotate_list(load_cached_registrations(db))
        return {
            "ok": False,
            "reason": "dry_run",
            "cached": bool(cached),
            "message": "Dry-run / test mode — live Tadoku registration lookup skipped.",
            "registrations": cached,
            **state,
            "effective_source_modes": modes,
        }

    cookie = resolve_cookie()
    if not cookie:
        cached = _annotate_list(load_cached_registrations(db))
        return {
            "ok": False,
            "reason": "unauthenticated",
            "cached": bool(cached),
            "message": "Not signed in to Tadoku — save credentials and refresh login to fetch ongoing registrations.",
            "registrations": cached,
            **state,
            "effective_source_modes": modes,
        }

    ok, raw_regs, err_msg = _fetch_ongoing_registrations_live(cookie)
    if not ok:
        cached = _annotate_list(load_cached_registrations(db))
        return {
            "ok": False,
            "reason": "offline_or_error",
            "cached": bool(cached),
            "message": err_msg,
            "registrations": cached,
            **state,
            "effective_source_modes": modes,
        }

    annotated = _annotate_list(raw_regs)
    save_cached_registrations(db, annotated)
    # Re-evaluate state against freshly cached contest_end timestamps!
    fresh_state = load_active_contests_state(db, cfg=cfg.tadoku, now=now)
    fresh_selected = set(fresh_state.get("registration_ids") or [])
    for reg in annotated:
        reg["selected"] = reg["registration_id"] in fresh_selected

    return {
        "ok": True,
        "reason": "ok",
        "cached": False,
        "message": f"Loaded {len(annotated)} registration(s) from Tadoku.",
        "registrations": annotated,
        **fresh_state,
        "effective_source_modes": modes,
    }


@router.post("/tadoku/pull")
def post_tadoku_pull(
    user_id: Optional[str] = Query(None),
    dry_run: bool = Query(False),
    q: Optional[str] = Query(None),
    series_key: Optional[str] = Query(None),
    body: Optional[TadokuPullIn] = Body(default=None),
    db: Session = Depends(get_db),
):
    """Pull missing logs from tadoku.app into local SQLite (surfaced in Inbox)."""
    from app.tadoku.pull import pull_tadoku_logs

    eff_uid = (body.user_id if body and body.user_id else None) or user_id
    eff_dry = bool(body.dry_run) if body and body.dry_run else bool(dry_run)
    eff_q = (
        (body.title_query if body and body.title_query else None)
        or (body.q if body and body.q else None)
        or q
    )
    eff_sk = (body.series_key if body and body.series_key else None) or series_key

    return pull_tadoku_logs(
        db,
        user_id=eff_uid,
        dry_run=eff_dry,
        title_query=eff_q,
        series_key=eff_sk,
    )
