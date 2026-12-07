#!/usr/bin/env python3
"""Interactive local Fushi enrollment/rotation. Never accepts passwords in argv/env."""
from __future__ import annotations

import argparse
import getpass
from pathlib import Path
import sys
import warnings

# Direct invocation from the image's /app working directory or a local checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.core.fushi_access import access_path, provision, _username, _password


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["user-auth"])
    parser.parse_args()
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Refusing non-interactive enrollment; use a private terminal.", file=sys.stderr)
        return 1
    try:
        settings = get_settings()
        if (settings.ui_password or "").strip():
            print("Global UI Basic Auth is configured and remains authoritative. No file changed.")
            return 1
        username = input("Fushi username: ")
        if not _username(username):
            raise ValueError()
        # Do not permit getpass's echoing fallback when a controlling terminal is unavailable.
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Fushi password (1–1024 UTF-8 bytes): ")
            confirmation = getpass.getpass("Repeat Fushi password: ")
        _password(password)
        if password != confirmation:
            print("Passwords do not match. No file changed.", file=sys.stderr)
            return 1
        provision(access_path(settings), username, password)
    except (OSError, ValueError, EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        # Never print exception text: it may include private inputs or filesystem details.
        print("Enrollment failed; check input and data directory ownership/permissions. No credentials displayed.", file=sys.stderr)
        return 1
    print("Fushi access saved privately. New Fushi credentials apply on the next request; no restart needed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
