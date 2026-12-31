#!/usr/bin/env python3
"""Repeatable annual Tadoku contest rollover helper for immersion-tracker.

Stages a seamless, UTC-boundary cutover to a new Tadoku contest:
  1. Parses a contest URL or UUID and fetches contest metadata from tadoku.app.
  2. Resolves your registration_id for the new contest using the active session cookie.
  3. Updates config/settings.yaml ``tadoku.contest`` to the new contest.
  4. Saves both the current contest and the incoming contest into SQLite
     (``tadoku:active_contests``) so submissions, /race, contest cache, and
     the upstream monitor stay on the old contest until its end date and flip
     automatically to the new contest at ``contest_start`` (00:00:00Z).

Usage (dry-run by default):
  python scripts/tadoku_rollover.py --contest-url https://tadoku.app/contests/<UUID>/leaderboard/1
  python scripts/tadoku_rollover.py --contest-url https://tadoku.app/contests/<UUID>/leaderboard/1 --apply
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


def parse_contest_id(value: str) -> str:
    """Extract a Tadoku contest UUID from a URL or bare UUID string."""
    raw = (value or "").strip()
    m = _UUID_RE.search(raw)
    if not m:
        raise ValueError(f"Could not find a contest UUID in {value!r}")
    return m.group(0).lower()


def format_contest_display_name(title: str, start: str, end: str) -> str:
    """Format a human-readable settings.yaml contest name with date window."""
    clean = (title or "").strip()
    try:
        s_dt = datetime.fromisoformat(start[:10])
        e_dt = datetime.fromisoformat(end[:10])
        window = f"{s_dt.strftime('%b')} {s_dt.day}, {s_dt.year} ~ {e_dt.strftime('%b')} {e_dt.day}, {e_dt.year}"
        if window not in clean:
            return f"{clean} ({window})"
    except (ValueError, TypeError):
        pass
    return clean


def fetch_contest_meta(contest_id: str, *, api_base: str) -> dict[str, Any]:
    """Fetch public contest metadata (title, start/end dates, allowed languages)."""
    url = f"{api_base.rstrip('/')}/contests/{contest_id}"
    r = httpx.get(
        url,
        headers={
            "Accept": "application/json",
            "Origin": "https://tadoku.app",
            "Referer": "https://tadoku.app/",
            "User-Agent": "immersion-tracker/tadoku-rollover",
        },
        timeout=20.0,
        follow_redirects=True,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Tadoku contest lookup failed (HTTP {r.status_code}): {url}")
    data = r.json()
    langs = [
        str(item.get("code")).strip()
        for item in (data.get("allowed_languages") or [])
        if isinstance(item, dict) and item.get("code")
    ]
    return {
        "contest_id": str(data.get("id") or contest_id).strip(),
        "title": str(data.get("title") or "").strip(),
        "contest_start": str(data.get("contest_start") or "")[:10],
        "contest_end": str(data.get("contest_end") or "")[:10],
        "official": bool(data.get("official", False)),
        "languages": langs or ["jpn"],
    }


def fetch_contest_registration(contest_id: str, *, api_base: str, cookie: str) -> Optional[dict[str, Any]]:
    """Fetch the signed-in user's registration for a specific contest (ongoing or upcoming)."""
    url = f"{api_base.rstrip('/')}/contests/{contest_id}/registration"
    r = httpx.get(
        url,
        headers={
            "Cookie": cookie,
            "Accept": "application/json",
            "Origin": "https://tadoku.app",
            "Referer": "https://tadoku.app/logs/new",
            "User-Agent": "immersion-tracker/tadoku-rollover",
        },
        timeout=20.0,
        follow_redirects=True,
    )
    if r.status_code == 204 or r.status_code == 404:
        return None
    if r.status_code != 200:
        raise RuntimeError(f"Tadoku registration lookup failed (HTTP {r.status_code}): {url}")
    data = r.json()
    rid = str(data.get("id") or "").strip()
    if not rid:
        return None
    return data


def update_settings_yaml(
    settings_path: Path,
    *,
    contest_id: str,
    registration_id: str,
    display_name: str,
) -> dict[str, Any]:
    """Update ``tadoku.contest`` in settings.yaml while preserving other keys."""
    raw = yaml.safe_load(settings_path.read_text(encoding="utf-8")) or {}
    tadoku = raw.setdefault("tadoku", {})
    contest = tadoku.setdefault("contest", {})
    previous = dict(contest)
    contest["name"] = display_name
    contest["contest_id"] = contest_id
    contest["registration_id"] = registration_id
    tmp = settings_path.with_suffix(settings_path.suffix + ".tmp")
    tmp.write_text(
        yaml.safe_dump(raw, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    tmp.replace(settings_path)
    return previous


def build_rollover_payload(
    *,
    new_meta: dict[str, Any],
    new_registration_id: str,
    existing_state: Optional[dict[str, Any]] = None,
    keep_current: bool = True,
) -> dict[str, Any]:
    """Build the ``save_active_contests_state`` payload for timed cutover."""
    reg_ids: list[str] = []
    contests_meta: dict[str, dict[str, Any]] = {}

    if keep_current and existing_state:
        existing_meta = existing_state.get("contests_meta") or {}
        for rid in existing_state.get("active_registration_ids") or []:
            if rid and rid != new_registration_id and rid not in reg_ids:
                reg_ids.append(rid)
                if rid in existing_meta:
                    contests_meta[rid] = dict(existing_meta[rid])

    if new_registration_id not in reg_ids:
        reg_ids.append(new_registration_id)

    contests_meta[new_registration_id] = {
        "registration_id": new_registration_id,
        "contest_id": new_meta["contest_id"],
        "contest_name": new_meta["title"],
        "contest_start": new_meta["contest_start"],
        "contest_end": new_meta["contest_end"],
        "official": bool(new_meta.get("official", False)),
        "languages": list(new_meta.get("languages") or ["jpn"]),
    }

    return {
        "registration_ids": reg_ids,
        "race_contest_id": new_meta["contest_id"],
        "race_contest_name": new_meta["title"],
        "contests_meta": contests_meta,
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Stage a timed Tadoku contest rollover for immersion-tracker."
    )
    parser.add_argument(
        "--contest-url",
        required=True,
        help="New Tadoku contest URL or UUID (e.g. https://tadoku.app/contests/<UUID>/leaderboard/1)",
    )
    parser.add_argument(
        "--registration-id",
        default="",
        help="Optional registration UUID override (otherwise auto-fetched via active Tadoku session)",
    )
    parser.add_argument(
        "--settings",
        default=str(ROOT / "config" / "settings.yaml"),
        help="Path to settings.yaml (default: config/settings.yaml)",
    )
    parser.add_argument(
        "--no-keep-current",
        action="store_true",
        help="Do not retain the currently active contest alongside the incoming one",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply changes to settings.yaml and SQLite (default is dry-run preview)",
    )
    args = parser.parse_args(argv)

    from app.core.config import get_settings
    from app.db.session import get_engine
    from app.tadoku.client import load_active_contests_state, save_active_contests_state
    from app.tadoku.session import ensure_session, resolve_cookie
    from sqlalchemy.orm import sessionmaker

    cfg = get_settings().yaml_config.tadoku
    api_base = (cfg.api_base or "https://tadoku.app/api/internal/immersion").rstrip("/")
    contest_id = parse_contest_id(args.contest_url)
    meta = fetch_contest_meta(contest_id, api_base=api_base)

    reg_id = (args.registration_id or "").strip()
    if not reg_id:
        cookie = resolve_cookie() or ensure_session(force_login=False)
        if not cookie:
            print("ERROR: No active Tadoku session cookie found. Refresh login in /queue first.", file=sys.stderr)
            return 2
        reg = fetch_contest_registration(contest_id, api_base=api_base, cookie=cookie)
        if not reg:
            print(
                f"ERROR: Not registered for contest {meta['title']!r} ({contest_id}) yet.\n"
                f"Join first at: https://tadoku.app/contests/{contest_id}/leaderboard/1",
                file=sys.stderr,
            )
            return 3
        reg_id = str(reg["id"]).strip()

    display_name = format_contest_display_name(
        meta["title"], meta["contest_start"], meta["contest_end"]
    )
    SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    with SessionLocal() as db:
        current_state = load_active_contests_state(db, cfg=cfg)
        payload = build_rollover_payload(
            new_meta=meta,
            new_registration_id=reg_id,
            existing_state=current_state,
            keep_current=not args.no_keep_current,
        )

        print("Contest rollover plan:")
        print(f"  Title:           {meta['title']}")
        print(f"  Display name:    {display_name}")
        print(f"  Contest ID:      {contest_id}")
        print(f"  Registration ID: {reg_id}")
        print(f"  Window (UTC):    {meta['contest_start']} -> {meta['contest_end']}")
        print(f"  Staged regs:     {payload['registration_ids']}")

        if not args.apply:
            print("\nDry-run only. Re-run with --apply to write settings.yaml and DB state.")
            return 0

        settings_path = Path(args.settings)
        update_settings_yaml(
            settings_path,
            contest_id=contest_id,
            registration_id=reg_id,
            display_name=display_name,
        )
        updated = save_active_contests_state(
            db,
            registration_ids=payload["registration_ids"],
            race_contest_id=payload["race_contest_id"],
            race_contest_name=payload["race_contest_name"],
            contests_meta=payload["contests_meta"],
            cfg=cfg,
        )
        print("\nApplied! Effective state right now:")
        print(json.dumps({
            "active_registration_ids": updated["active_registration_ids"],
            "upcoming_registration_ids": updated["upcoming_registration_ids"],
            "ended_registration_ids": updated["ended_registration_ids"],
            "race_contest_id": updated["race_contest_id"],
            "race_contest_name": updated["race_contest_name"],
            "warnings": updated["warnings"],
        }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
