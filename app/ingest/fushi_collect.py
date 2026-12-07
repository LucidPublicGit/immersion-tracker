"""Operator-only, pinned TLS GET; normalized private snapshot, never a backup."""
from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import hmac
import http.client
import json
import math
import os
import queue
import re
import secrets
import socket
import ssl
import stat
import sys
import threading
import time
import warnings
from urllib.parse import urlsplit

from app.ingest.fushi_preview import PreviewError, _fold

MAX_BODY = 4 * 1024 * 1024
NETWORK_TIMEOUT = 20.0
ENDPOINT = "/api/library/aggregate"


class CaptureError(ValueError):
    """Only fixed, non-sensitive messages may cross the CLI boundary."""


def target_url(value):
    try:
        # urlsplit silently removes some controls; reject them before parsing.
        if not isinstance(value, str) or any(ord(c) <= 32 or ord(c) >= 127 for c in value):
            raise ValueError
        url = urlsplit(value)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.password is not None or url.path not in ("", "/")
                or "?" in value or "#" in value or "%" in url.netloc
                or not re.fullmatch(r"(?:\[[0-9a-fA-F:.]+\]|[a-zA-Z0-9_.-]+)(?::[0-9]+)?", url.netloc)
                or "\\" in value or url.netloc.endswith(":")):
            raise ValueError
        port = url.port if url.port is not None else 443
        if not 1 <= port <= 65535:
            raise ValueError
        return url.hostname, port
    except ValueError:
        raise CaptureError("Use an HTTPS host URL with a valid port and no credentials, path, query or fragment.") from None


def fingerprint(value):
    if not isinstance(value, str) or not (re.fullmatch(r"[0-9a-fA-F]{64}", value)
            or re.fullmatch(r"(?:[0-9a-fA-F]{2}:){31}[0-9a-fA-F]{2}", value)):
        raise CaptureError("Fingerprint must be exactly one SHA-256 certificate digest (64 hex digits, optionally colon-separated).")
    return bytes.fromhex(value.replace(":", ""))


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CaptureError("Aggregate JSON contains duplicate keys.")
        result[key] = value
    return result


def _nonfinite(_value):
    raise CaptureError("Aggregate JSON contains non-finite numbers.")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise CaptureError("Aggregate JSON contains non-finite numbers.")
    return number


def normalize(body):
    if len(body) > MAX_BODY:
        raise CaptureError("Aggregate exceeds the 4 MiB response limit.")
    try:
        snapshot = json.loads(body.decode("utf-8"), object_pairs_hook=_unique,
                              parse_constant=_nonfinite, parse_float=_finite_float)
        _, tombs, _, legacy = _fold([snapshot], [0])
        # As in staging, validate the full snapshot first, then retain suppressed
        # segments too; tombstones must not erase historical observations here.
        rows, _, _, _ = _fold([{**snapshot, "studySegmentTombstones": []}], [0])
        result = {"version": 1, "studySegments": [rows[k] for k in sorted(rows)],
                  "studySegmentTombstones": [
                      {"profileName": k[0], "mediaKind": k[1], "mediaKey": k[2], "deletedAt": v}
                      for k, v in sorted(tombs.items())]}
        return result, legacy
    except (ValueError, TypeError, RecursionError, OverflowError, PreviewError):
        raise CaptureError("Response is not a supported, bounded version-1 aggregate JSON snapshot.") from None


def fetch(host, port, pin, token):
    """One pinned GET. A daemon + deadline bounds even DNS/header trickle waits.

    No retries or redirects. If DNS/connect outlives the deadline, the worker
    checks cancellation before it can send any HTTP request.
    """
    if not isinstance(token, str) or not token or any(ord(c) < 32 or ord(c) == 127 for c in token):
        raise CaptureError("Enter a nonempty host token without control characters.")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    # Deliberate: the exact leaf certificate digest replaces CA/hostname trust.
    # NEVER send credentials before the explicit post-connect pin check below.
    context.verify_mode = ssl.CERT_NONE
    conn = http.client.HTTPSConnection(host, port, timeout=NETWORK_TIMEOUT, context=context)
    results = queue.Queue(maxsize=1)
    cancelled = threading.Event()
    deadline = time.monotonic() + NETWORK_TIMEOUT

    def remaining():
        left = deadline - time.monotonic()
        if cancelled.is_set() or left <= 0:
            raise CaptureError("Network capture timed out.")
        return left

    def worker():
        try:
            conn.connect()
            remaining()
            cert = conn.sock.getpeercert(binary_form=True)
            if not cert or not hmac.compare_digest(hashlib.sha256(cert).digest(), pin):
                raise CaptureError("TLS certificate fingerprint mismatch; no credentials sent.")
            conn.sock.settimeout(remaining())
            # An empty Basic username; Fushi authenticates the password token.
            auth = base64.b64encode((":" + token).encode("utf-8")).decode("ascii")
            conn.request("GET", ENDPOINT, headers={"Authorization": "Basic " + auth,
                         "Accept": "application/json", "Accept-Encoding": "identity",
                         "Connection": "close"})
            response = conn.getresponse()
            if response.status != 200:
                raise CaptureError("Host did not return HTTP 200; redirects are never followed.")
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                raise CaptureError("Compressed responses are not accepted.")
            length = response.getheader("Content-Length")
            if length is not None and (not re.fullmatch(r"[0-9]+", length) or len(length) > 10
                                       or int(length) > MAX_BODY):
                raise CaptureError("Invalid or oversized response length.")
            chunks, size = [], 0
            while True:
                timeout = remaining()
                if conn.sock is not None:
                    conn.sock.settimeout(timeout)
                chunk = response.read1(min(65536, MAX_BODY + 1 - size))
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
                if size > MAX_BODY:
                    raise CaptureError("Aggregate exceeds the 4 MiB response limit.")
            if length is not None and size != int(length):
                raise CaptureError("Incomplete response body.")
            results.put(b"".join(chunks))
        except CaptureError as exc:
            results.put(exc)
        except Exception:
            # Never include host replies, URLs, tokens or exception strings.
            results.put(CaptureError("Network or TLS capture failed; no snapshot saved."))
        finally:
            conn.close()

    threading.Thread(target=worker, daemon=True, name="fushi-single-get").start()
    try:
        result = results.get(timeout=max(0.0, deadline - time.monotonic()))
    except (queue.Empty, KeyboardInterrupt) as exc:
        cancelled.set()
        # shutdown interrupts slow headers/body reads; never wait for a worker
        # stuck in OS DNS. This foreground process has no persistent worker.
        sock = conn.sock
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        if isinstance(exc, KeyboardInterrupt):
            raise
        raise CaptureError("Network capture timed out; no snapshot saved.") from None
    if isinstance(result, CaptureError):
        raise result
    return result


def private_output(path, snapshot):
    """Publish a complete 0600 file with link(O_EXCL semantics), never replace.

    Directory descriptors pin every component; no symlinks are followed. The
    destination directory must already be owned by this user and mode 0700.
    POSIX guarantees are required rather than weakened on unsupported systems.
    """
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise CaptureError("Private output requires POSIX directory-descriptor support; use macOS or Linux/WSL.")
    fd = None
    temp = None
    try:
        path = os.path.abspath(os.fspath(path))
        parts = path.split("/")[1:]
        if not parts or not parts[-1]:
            raise OSError
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        fd = os.open("/", flags)
        for part in parts[:-1]:
            newfd = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = newfd
            info = os.fstat(fd)
            # Root-owned sticky temp ancestors are safe if the final private
            # directory is owned by us. All other writable ancestors fail shut.
            if info.st_mode & 0o022 and not (info.st_uid == 0 and info.st_mode & stat.S_ISVTX):
                raise OSError
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise OSError
        encoded = (json.dumps(snapshot, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        candidate = ".fushi-capture-" + secrets.token_hex(16)
        out = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        temp = candidate  # cleanup only files we actually created
        with os.fdopen(out, "wb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp, parts[-1], src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
    except (OSError, ValueError, TypeError, NotImplementedError):
        raise CaptureError("Cannot publish private output: use a new filename in an owned 0700 directory, without symlink or writable ancestors.") from None
    finally:
        if fd is not None:
            if temp is not None:
                try:
                    os.unlink(temp, dir_fd=fd)
                except OSError:
                    pass
            os.close(fd)


class _Parser(argparse.ArgumentParser):
    def error(self, _message):
        # argparse normally echoes invalid argument values (possibly secrets).
        raise CaptureError("Invalid arguments; use --help. Never put the host token in arguments.")


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("url", help="HTTPS host root URL, without credentials")
    parser.add_argument("--fingerprint", required=True, help="independently verified SHA-256 leaf certificate digest")
    parser.add_argument("--output", required=True, help="new file in an existing private 0700 directory")
    try:
        args = parser.parse_args(argv)
        host, port = target_url(args.url)
        pin = fingerprint(args.fingerprint)
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            token = getpass.getpass("Fushi host token (hidden; local input only): ")
        body = fetch(host, port, pin, token)
        snapshot, legacy = normalize(body)
        private_output(args.output, snapshot)
        if legacy:
            print("Warning: legacy reading history detected and discarded; this normalized file does not preserve that history.", file=sys.stderr)
        print("Saved normalized observation snapshot (not a backup; no reading credits written).")
        return 0
    except (CaptureError, getpass.GetPassWarning, EOFError, KeyboardInterrupt) as exc:
        message = str(exc) if isinstance(exc, CaptureError) else "Capture cancelled or hidden token input unavailable; no snapshot saved."
        print("Capture failed: " + message, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
