"""Local-only Fushi credential storage and request verification (no enrollment API)."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
from contextlib import contextmanager

from fastapi import HTTPException, Request

ITERATIONS = 600_000
MAX_PASSWORD_BYTES = 1024
MAX_FILE_BYTES = 4096
FILENAME = "fushi-access.json"


def access_path(settings) -> Path:
    # Docker bind mounts can report permissive ownership/modes. A private named
    # volume may be selected explicitly without weakening directory validation.
    configured = os.environ.get("FUSHI_ACCESS_DIR")
    if configured:
        directory = Path(configured)
        if not directory.is_absolute():
            raise ValueError("Fushi access directory must be absolute")
        return directory / FILENAME
    # Settings has no shared data_dir. Follow its SQLite data directory when available.
    db = settings.sqlite_file_path()
    directory = db.parent if db is not None and db.name != ":memory:" else Path("data")
    return directory / FILENAME


def _username(value: str) -> bool:
    return (isinstance(value, str) and 1 <= len(value.encode("utf-8")) <= 128
            and value == value.strip() and not any(ord(c) < 32 or ord(c) == 127 or c == ":" for c in value))


def _password(value: str) -> bytes:
    raw = value.encode("utf-8")
    if not 1 <= len(raw) <= MAX_PASSWORD_BYTES:
        raise ValueError("Password must contain 1–1024 UTF-8 bytes")
    return raw


@contextmanager
def private_directory(path: Path):
    """Pin each directory with no-follow open; never traverse a symlink.

    Data directory must exist, belong to this uid, and not be group/world writable.
    Root-owned sticky ancestors (e.g. /tmp) are allowed, not the final directory.
    """
    path = Path(os.path.abspath(path))
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for index, part in enumerate(path.parts[1:]):
            new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = new
            info = os.fstat(fd)
            final = index == len(path.parts[1:]) - 1
            sticky_root = info.st_uid == 0 and bool(info.st_mode & stat.S_ISVTX) and not final
            if (info.st_uid not in ({os.geteuid()} if final else {0, os.geteuid()})
                    or (info.st_mode & 0o022 and not sticky_root)):
                raise ValueError("Unsafe credential directory")
        yield fd
    finally:
        os.close(fd)


def _check_file(info):
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
            or info.st_size > MAX_FILE_BYTES):
        raise ValueError("Unsafe credential file")


def _unique_record(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate credential property")
        result[key] = value
    return result


def _read_at(directory: int):
    fd = os.open(FILENAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        _check_file(os.fstat(stream.fileno()))
        raw = stream.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("Invalid credential file")
    record = json.loads(raw, object_pairs_hook=_unique_record)
    if (not isinstance(record, dict) or set(record) != {"version", "username", "algorithm", "iterations", "salt", "hash"}
            or type(record["version"]) is not int or record["version"] != 1
            or record["algorithm"] != "pbkdf2-sha256"
            or type(record["iterations"]) is not int or record["iterations"] != ITERATIONS
            or not _username(record["username"])):
        raise ValueError("Invalid credential file")
    for key, length in (("salt", 16), ("hash", 32)):
        value = record[key]
        if not isinstance(value, str) or len(value) != length * 2:
            raise ValueError("Invalid credential file")
        decoded = bytes.fromhex(value)
        if len(decoded) != length:
            raise ValueError("Invalid credential file")
    return record


def provision(path: Path, username: str, password: str) -> None:
    """Called only by the local interactive helper; atomic creation/rotation."""
    if path.name != FILENAME or not _username(username):
        raise ValueError("Invalid Fushi username or credential path")
    raw = _password(password)
    salt = secrets.token_bytes(16)
    record = dict(version=1, username=username, algorithm="pbkdf2-sha256", iterations=ITERATIONS,
                  salt=salt.hex(), hash=hashlib.pbkdf2_hmac("sha256", raw, salt, ITERATIONS).hex())
    with private_directory(path.parent) as directory:
        try:
            _check_file(os.stat(FILENAME, dir_fd=directory, follow_symlinks=False))
        except FileNotFoundError:
            pass
        temporary = ".fushi-access-" + secrets.token_hex(16)
        try:
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=directory)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                os.fchmod(stream.fileno(), 0o600)
                json.dump(record, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, FILENAME, src_dir_fd=directory, dst_dir_fd=directory)
            os.fsync(directory)
        finally:
            try:
                os.unlink(temporary, dir_fd=directory)
            except FileNotFoundError:
                pass


def require_access(request: Request, settings) -> None:
    header = request.headers.get("authorization", "")
    # Match the existing middleware exactly. Fushi credentials never override UI auth.
    global_password = (settings.ui_password or "").strip()
    if global_password:
        try:
            if header.lower().startswith("basic "):
                user, _, password = base64.b64decode(header.split(" ", 1)[1].strip()).decode("utf-8").partition(":")
                expected_user = (settings.ui_username or "admin").strip() or "admin"
                user_ok = secrets.compare_digest(user.encode(), expected_user.encode())
                password_ok = secrets.compare_digest(password.encode(), global_password.encode())
                if user_ok & password_ok:
                    return
        except (ValueError, UnicodeError):
            pass
        raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate": 'Basic realm="Immersion Tracker"'})
    try:
        with private_directory(access_path(settings).parent) as directory:
            record = _read_at(directory)
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        raise HTTPException(503, "Fushi access requires locally configured authentication") from None
    try:
        if len(header) > 2048 or not header.lower().startswith("basic "):
            raise ValueError()
        decoded = base64.b64decode(header.split(" ", 1)[1], validate=True).decode("utf-8")
        user, separator, password = decoded.partition(":")
        if not separator or not _username(user):
            raise ValueError()
        raw = _password(password)
        actual = hashlib.pbkdf2_hmac("sha256", raw, bytes.fromhex(record["salt"]), ITERATIONS)
        user_ok = secrets.compare_digest(user.encode(), record["username"].encode())
        password_ok = secrets.compare_digest(actual, bytes.fromhex(record["hash"]))
        if user_ok & password_ok:
            return
    except (ValueError, UnicodeError):
        pass
    raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate": 'Basic realm="Fushi"'})
