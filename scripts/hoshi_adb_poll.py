#!/usr/bin/env python3
"""
Host-side Hoshi ADB poller for Docker / remote Mac mini.

Docker Desktop usually cannot see USB devices. This script runs on the host:

  1. Reads Books/*/statistics.json (+ optional bookmark/progress position) from Boox via adb
  2. POSTs them to immersion-tracker ``/api/webhooks/hoshi-stats`` with ``X-Webhook-Secret``

Usage (from repo root, with venv optional)::

  python scripts/hoshi_adb_poll.py
  python scripts/hoshi_adb_poll.py --dry-run
  python scripts/hoshi_adb_poll.py --api http://127.0.0.1:8000 --secret "$WEBHOOK_SECRET"

Or: scripts\\hoshi_adb_poll.ps1
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, Optional

# Allow `python scripts/hoshi_adb_poll.py` without install
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def build_books_payload(books: list[Any]) -> list[dict[str, Any]]:
    """Convert AdbDeviceBook objects into the JSON payload list for Hoshi stats ingest."""
    from app.ingest.hoshi_adb import adb_book_to_folder

    payload_books: list[dict[str, Any]] = []
    for b in books:
        folder = adb_book_to_folder(b)
        stats = [
            {
                "title": d.title or b.title,
                "dateKey": d.date_key,
                "charactersRead": d.characters_read,
                "readingTime": d.reading_time,
                "lastStatisticModified": d.last_statistic_modified,
            }
            for d in b.days
        ]
        item: dict[str, Any] = {
            "folder_id": folder.id.removeprefix("adb:"),
            "title": b.title,
            "statistics": stats,
        }
        pos = getattr(b, "position_chars", None)
        total = getattr(b, "book_total_chars", None)
        if pos is not None:
            item["position_chars"] = int(pos)
        if total is not None:
            item["book_total_chars"] = int(total)
        payload_books.append(item)
    return payload_books


def post_books_payload(
    api_base: str,
    payload_books: list[dict[str, Any]],
    *,
    secret: str = "",
    dry_run: bool = False,
    timeout: float = 120.0,
    post_fn: Optional[Callable[..., Any]] = None,
) -> tuple[str, Any]:
    """
    POST book stats to ``/api/webhooks/hoshi-stats`` (sending ``X-Webhook-Secret``
    when configured), falling back to ``/api/hoshi/ingest-stats`` only on 404.
    """
    if post_fn is None:
        import httpx

        post_fn = httpx.post

    base = api_base.rstrip("/")
    suffix = "?dry_run=true" if dry_run else ""
    headers: dict[str, str] = {}
    clean_secret = (secret or "").strip()
    if clean_secret:
        headers["X-Webhook-Secret"] = clean_secret

    webhook_url = f"{base}/api/webhooks/hoshi-stats{suffix}"
    resp = post_fn(
        webhook_url,
        json={"books": payload_books},
        headers=headers,
        timeout=timeout,
    )
    if getattr(resp, "status_code", None) == 404 and not clean_secret:
        legacy_url = f"{base}/api/hoshi/ingest-stats{suffix}"
        resp = post_fn(
            legacy_url,
            json={"books": payload_books},
            headers=headers,
            timeout=timeout,
        )
        return legacy_url, resp
    return webhook_url, resp


def main() -> int:
    parser = argparse.ArgumentParser(description="Poll Hoshi stats via ADB → immersion-tracker")
    parser.add_argument(
        "--api",
        default="http://127.0.0.1:8000",
        help="Immersion Tracker base URL",
    )
    parser.add_argument(
        "--secret",
        default=os.environ.get("WEBHOOK_SECRET", ""),
        help="Webhook secret (or env WEBHOOK_SECRET) sent as X-Webhook-Secret",
    )
    parser.add_argument("--dry-run", action="store_true", help="Server dry-run (no log writes)")
    parser.add_argument(
        "--local",
        action="store_true",
        help="Ingest into local SQLite (no HTTP; needs CONFIG/DATABASE env)",
    )
    parser.add_argument("--binary", default="", help="Path to adb.exe (else PATH / tools/)")
    parser.add_argument("--serial", default="", help="adb device serial")
    parser.add_argument("--connect", default="", help="Wireless adb host:port")
    parser.add_argument("--package", default="moe.antimony.hoshi")
    parser.add_argument("--books-path", default="", help="Override Books dir on device")
    args = parser.parse_args()

    from app.ingest.hoshi_adb import HoshiAdbClient, HoshiAdbError

    binary = args.binary or "adb"
    # Prefer repo-vendored platform-tools when present
    vendored = ROOT / "tools" / "platform-tools" / "adb.exe"
    if not args.binary and vendored.is_file():
        binary = str(vendored)

    try:
        client = HoshiAdbClient(
            binary=binary,
            serial=args.serial,
            package=args.package,
            connect=args.connect,
            books_path=args.books_path,
        )
        books = client.fetch_all_books()
    except HoshiAdbError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    payload_books = build_books_payload(books)
    for b, item in zip(books, payload_books):
        pos_info = ""
        if "position_chars" in item:
            pos_info = f", pos={item['position_chars']}"
            if "book_total_chars" in item:
                pos_info += f"/{item['book_total_chars']}"
        print(f"  {b.title}: {len(item['statistics'])} day(s), mode={b.access_mode}{pos_info}")

    print(f"Fetched {len(payload_books)} book(s) via ADB ({client.access_mode} @ {client.books_root})")

    if args.local:
        from app.core.config import reload_settings
        from app.db.session import get_engine, init_db, reset_engine
        from app.ingest.hoshi import ingest_stats_payload
        from sqlalchemy.orm import sessionmaker

        reload_settings()
        reset_engine()
        init_db()
        SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
        db = SessionLocal()
        try:
            result = ingest_stats_payload(db, payload_books, dry_run=args.dry_run)
        finally:
            db.close()
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.ok else 1

    try:
        import httpx
    except ImportError:
        print("httpx required for API mode; pip install httpx", file=sys.stderr)
        return 2

    try:
        url, r = post_books_payload(
            args.api,
            payload_books,
            secret=args.secret,
            dry_run=args.dry_run,
            timeout=120.0,
        )
    except httpx.HTTPError as e:
        print(f"ERROR: HTTP {e}", file=sys.stderr)
        return 2
    print(f"POST {url} → {r.status_code}")
    try:
        print(json.dumps(r.json(), indent=2))
    except Exception:
        print(r.text)
    return 0 if r.is_success else 1


if __name__ == "__main__":
    raise SystemExit(main())
