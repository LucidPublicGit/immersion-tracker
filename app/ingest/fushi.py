"""One page ledger for mapped Mokuro/Fushi manga; bookmarks are not sessions.

The manga sources deliberately share a poller. A mirrored bookmark can never be
credited by the legacy Mokuro poller. Imported history is baseline-only. Activity
segments are absolute, correctable supporting facts, not a second page log.
"""
from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import os
import re
import ssl
import stat
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import getproxies, proxy_bypass

import httpx

from app.core.config import get_settings
from app.ingest.base import PollResult
from app.ingest.service import DuplicateLogError, create_log
from app.sheets.state import get_state, set_state

_LOCK = threading.Lock()
LAST_RESULT = "fushi:last_result"
MAX_RESPONSE = 4 * 1024 * 1024


def read_token(path):
    """Open a private regular file through pinned, nonsymlink directories."""
    from app.core.fushi_access import private_directory
    path = Path(path)
    if not path.is_absolute() or os.name != "posix":
        raise ValueError("Fushi token requires an absolute private POSIX file")
    with private_directory(path.parent) as directory:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
                    or not 0 < info.st_size <= 4096):
                raise ValueError("Unsafe Fushi token file")
            raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("Oversized Fushi token")
    token = raw.decode("ascii").strip()
    if not token or any(ord(c) < 33 or ord(c) > 126 for c in token):
        raise ValueError("Invalid Fushi token")
    return token


def _json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    def nonfinite(_value):
        raise ValueError("Non-finite JSON number")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)


def load_mapping(cfg):
    mapping = json.loads(Path(cfg.mapping_file).read_text(encoding="utf-8"))
    if not isinstance(mapping, dict) or not mapping:
        raise ValueError("Fushi mapping must be a nonempty UUID dictionary")
    keys = []
    for uid, item in mapping.items():
        if not uid or not item.get("bookKey") or int(item.get("pages", 0)) <= 0:
            raise ValueError("Invalid manga mapping")
        keys.append(item["bookKey"])
    if len(keys) != len(set(keys)):
        raise ValueError("Ambiguous manga mapping")
    return mapping


class FushiClient:
    def __init__(self, cfg):
        self.cfg = cfg
        self.url = urlsplit(cfg.url)
        pin = cfg.certificate_sha256.replace(":", "").lower()
        if (self.url.scheme != "https" or not self.url.hostname
                or not re.fullmatch(r"[a-f0-9]{64}", pin)
                or self.url.username is not None or self.url.password is not None
                or self.url.path not in ("", "/") or self.url.query or self.url.fragment
                or any(ord(c) <= 32 or ord(c) >= 127 for c in cfg.url)):
            raise ValueError("Fushi requires HTTPS and a SHA256 certificate pin")
        self.pin = pin

    def request(self, method, path, body=None):
        proxy = getproxies().get("https") or getproxies().get("http")
        gateway = urlsplit(proxy) if proxy and not proxy_bypass(self.url.hostname) else None
        conn = http.client.HTTPSConnection(
            gateway.hostname if gateway else self.url.hostname,
            (gateway.port or 80) if gateway else (self.url.port or 443), timeout=45,
            context=ssl._create_unverified_context(),
        )
        if gateway:
            if gateway.scheme != "http" or gateway.username:
                raise ValueError("Unsupported Fushi proxy configuration")
            conn.set_tunnel(self.url.hostname, self.url.port or 443)
        try:
            conn.connect()
            actual = hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest()
            if not hmac.compare_digest(actual, self.pin):
                raise ValueError("Fushi certificate pin mismatch")
            # Do not read or transmit the credential before authenticating the host.
            token = read_token(self.cfg.token_file)
            conn.request(method, "/api/admin/host" + path,
                         body=json.dumps(body) if body is not None else None,
                         headers={"Authorization": "Bearer " + token,
                                  "Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status not in (200, 204):
                raise RuntimeError(f"Fushi HTTP {response.status}")
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise ValueError("Oversized Fushi response")
            return _json(raw) if raw else None
        finally:
            conn.close()

    def progress(self):
        return self.request("GET", "/library/book-progress")

    def aggregate(self):
        return self.request("GET", "/library/aggregate")

    def put_position(self, key, value):
        path = "/library/books/" + quote(key, safe="") + "/progress"
        self.request("PUT", path, value)
        return self.request("GET", path)


def millis(value):
    if isinstance(value, (int, float)):
        return int(value)
    if not value:
        return 0
    return int(datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp() * 1000)


def iso(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat().replace("+00:00", "Z")


def choose_position(rec, recent, host, pages):
    """Source timestamps win, including backwards moves; ties favor Mokuro.

    Equal-timestamp conflicts must not bounce between readers. Real zero/never
    opened Fushi registers are excluded; Mokuro's 0 means reset/unread.
    """
    cloud = None
    if rec and not rec.get("deletedOn"):
        cloud = (millis(rec.get("lastProgressUpdate")), int(rec.get("progress", 0)), "mokuro")
    if recent and len(recent) >= 2 and (cloud is None or int(recent[0]) > cloud[0]):
        cloud = (int(recent[0]), int(recent[1]), "mokuro")
    local = None
    if host and int(host.get("updatedAtMs", 0)) > 0:
        local = (int(host["updatedAtMs"]), int(host.get("sectionIndex", 0)) + 1, "fushi")
    candidates = [p for p in (cloud, local) if p and p[0] > 0]
    if not candidates:
        return None
    winner = max(candidates, key=lambda p: (p[0], p[2] == "mokuro"))
    return (winner[0], max(0, min(pages, winner[1])), winner[2])


def ingest_position(db, uid, item, position, *, dry_run=False):
    """Idempotent forward delta, with a new read pass after a newer rewind.

    Every transition has a deterministic log reference. A process crash after
    create_log commits but before the cursor commits is safe on replay.
    """
    from app.ingest.mokuro import _volume_num

    key = "manga:cursor:" + uid
    raw = get_state(db, key)
    at, page, source = position
    if not raw:
        if not dry_run:
            set_state(db, key, json.dumps({"at": at, "page": page, "pass": 0}))
        return "baseline"
    old = json.loads(raw)
    if at <= old["at"]:
        return "unchanged"
    cycle = old["pass"] + int(page < old["page"])
    delta = page - old["page"]
    if delta > 0 and not dry_run:
        ref = f"manga:{uid}:{cycle}:{at}:{page}"
        try:
            create_log(
                db, content_type="manga", title=item.get("series") or item["volume"],
                source=source, amount=delta, unit="comic_pages", activity="reading",
                source_ref=ref, episode=_volume_num(item.get("volume", "")),
                timestamp=datetime.fromtimestamp(at / 1000, timezone.utc),
                notes=f"manga_uuid={uid}; reader={source}; read_pass={cycle}; "
                      f"pages {old['page']}→{page} (+{delta}); total={item['pages']}; shared manga ledger",
                tadoku_mode_override="pending",
            )
        except DuplicateLogError:
            pass
    if not dry_run:
        set_state(db, key, json.dumps({"at": at, "page": page, "pass": cycle}))
    return "logged" if delta > 0 else "rewind" if delta < 0 else "unchanged"


def ingest_segments(db, snapshot, mapping, *, dry_run=False):
    """Retain absolute facts, corrections and tombstones without making logs.

    Never aggregate legacy totals too. Segment page counts are not used to infer
    page positions, which would count bridged bookmarks twice.
    """
    from app.ingest.fushi_preview import _fold
    allowed = {item["bookKey"] for item in mapping.values()}
    previous = json.loads(get_state(db, "fushi:segments") or "{}")
    deleted = json.loads(get_state(db, "fushi:scope_deletions") or "[]")
    baseline = json.loads(get_state(db, "fushi:segment_baseline") or "null")
    # Upstream tombstones delete sessions by profile/media scope and startAt,
    # not by uid or updatedAt. Retain their watermarks across stale replays.
    active, tombs, _, _ = _fold([
        {"version": 1, "studySegments": list(previous.values()),
         "studySegmentTombstones": deleted}, snapshot,
    ], [0])
    previous = {uid: row for uid, row in active.items()
                if row["mediaKind"] == "book" and row["format"] == "manga"
                and row["mediaKey"].removeprefix("fushi://book/") in allowed}
    deleted = [{"profileName": key[0], "mediaKind": key[1], "mediaKey": key[2], "deletedAt": stamp}
               for key, stamp in tombs.items()
               if key[1] == "book" and key[2].removeprefix("fushi://book/") in allowed]
    if not dry_run:
        set_state(db, "fushi:segments", json.dumps(previous, ensure_ascii=False))
        set_state(db, "fushi:scope_deletions", json.dumps(deleted))
        if baseline is None:
            set_state(db, "fushi:segment_baseline", json.dumps({
                "at": int(time.time() * 1000),
                "values": {k: {field: s.get(field, 0) for field in ("durationMs", "pages", "chars")}
                           for k, s in previous.items()},
            }))
    return len(previous)


class DriveState:
    """Conditional merge of the two existing Mokuro JSON files only.

    Fail closed if Drive does not return a strong ETag. Never replace the file
    based on a cached snapshot or modify reading-time/history counters.
    """
    def __init__(self, drive):
        self.drive = drive

    def _get(self, client, url, *, params=None):
        with client.stream("GET", url, params=params, headers=self.drive._headers()) as response:
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_bytes():
                if len(body) + len(chunk) > MAX_RESPONSE:
                    raise ValueError("Oversized Drive response")
                body.extend(chunk)
            return _json(body)

    def read(self, fid):
        with httpx.Client(timeout=60) as client:
            # v3 media GET omits ETag. v2 metadata supplies the revision ETag
            # enforced by v2 media PUT (including at the final upload commit).
            url = f"https://www.googleapis.com/drive/v2/files/{fid}"
            for _ in range(3):
                before = self._get(client, url)
                data = self._get(client, f"https://www.googleapis.com/drive/v3/files/{fid}",
                                 params={"alt": "media"})
                after = self._get(client, url)
                etag = before.get("etag", "")
                if etag and etag == after.get("etag"):
                    return data, etag
            raise RuntimeError("Mokuro changed during read; retry next poll")

    def merge(self, fid, change):
        for _ in range(3):
            data, etag = self.read(fid)
            if not change(data):
                return
            if not etag or etag.startswith("W/"):
                raise RuntimeError("Drive did not supply a strong ETag; refusing unsafe write")
            headers = self.drive._headers() | {"If-Match": etag, "Content-Type": "application/json"}
            with httpx.Client(timeout=60) as client:
                # Only status is needed; never buffer an unbounded response body.
                with client.stream("PUT",
                    f"https://www.googleapis.com/upload/drive/v2/files/{fid}",
                    params={"uploadType": "media"}, headers=headers,
                    content=json.dumps(data, ensure_ascii=False).encode(),
                ) as response:
                    status = response.status_code
            if status == 412:
                continue
            if status != 200:
                raise RuntimeError(f"Mokuro conditional write HTTP {status}")
            return
        raise RuntimeError("Mokuro changed concurrently; retry next poll")


def publish_mokuro(store, cfg, updates):
    def volume_change(data):
        changed = False
        for uid, (at, page, _source, total) in updates.items():
            rec = data.setdefault(uid, {})
            if not isinstance(rec, dict) or rec.get("deletedOn"):
                continue  # Never resurrect a deleted volume.
            if millis(rec.get("lastProgressUpdate")) >= at:
                continue
            was_completed = bool(rec.get("completed"))
            rec.update(progress=page, lastProgressUpdate=iso(at), completed=page >= total)
            if page >= total and not was_completed:
                rec["completedAt"] = iso(at)
            changed = True
        return changed

    def positions_change(data):
        changed = False
        positions = data.setdefault("positions", {})
        cutoff = int(time.time() * 1000) - 30 * 86400 * 1000
        for uid, (at, page, _source, _total) in updates.items():
            if at < cutoff:
                continue  # Mokuro's handoff cache is only for the last 30 days.
            old = positions.get(uid)
            if old and int(old[0]) >= at:
                continue
            # Character totals belong to Mokuro's session accounting, not pages.
            positions[uid] = [at, page, old[2] if old and len(old) > 2 else 0, "fushi-bridge"]
            changed = True
        return changed

    store.merge(cfg.volume_data_file_id, volume_change)
    store.merge(cfg.positions_file_id, positions_change)


def poll_fushi(db, *, dry_run=False, client=None, drive=None):
    cfg = get_settings().yaml_config.fushi
    result = PollResult(ok=True, source="fushi")
    if not cfg.enabled:
        result.message = "disabled"
        return result
    if not _LOCK.acquire(blocking=False):
        result.message = "sync already running"
        return result
    try:
        from app.ingest.hoshi_drive import HoshiDriveClient
        mapping = load_mapping(cfg)
        host = client or FushiClient(cfg)
        cloud = DriveState(drive or HoshiDriveClient())
        volumes, _ = cloud.read(cfg.volume_data_file_id)
        recent, _ = cloud.read(cfg.positions_file_id)
        positions = host.progress()
        segments = host.aggregate()
        # All inputs must succeed before any state is written.
        count = ingest_segments(db, segments, mapping, dry_run=dry_run)
        outcomes = {}
        outgoing = {}
        for uid, item in mapping.items():
            rec = volumes.get(uid)
            if isinstance(rec, dict) and rec.get("deletedOn"):
                continue
            key = item["bookKey"]
            current = positions.get(key)
            position = choose_position(rec, recent.get("positions", {}).get(uid), current, item["pages"])
            if not position:
                ingest_position(db, uid, item, (0, 0, "fushi"), dry_run=dry_run)
                continue
            at, page, source = position
            action = ingest_position(db, uid, item, position, dry_run=dry_run)
            outcomes[action] = outcomes.get(action, 0) + 1
            if action == "logged":
                result.logs_created += 1
            if source == "mokuro" and cfg.sync_to_fushi and not dry_run:
                if not current or int(current.get("updatedAtMs", 0)) < at:
                    host.put_position(key, {"sectionIndex": max(0, page - 1), "normCharOffset": 0,
                                            "charOffset": 0, "updatedAtMs": at})
            elif source == "fushi" and cfg.sync_to_mokuro:
                outgoing[uid] = (*position, item["pages"])
        if outgoing and not dry_run:
            publish_mokuro(cloud, cfg, outgoing)
        result.details = {"volumes": len(mapping), "segments": count, "positions": outcomes,
                          "writeback_enabled": cfg.sync_to_mokuro}
        result.message = "preview" if dry_run else "ok"
    except Exception as exc:
        db.rollback()
        result.ok = False
        # HTTP exceptions can contain URLs; do not persist credentials or responses.
        result.message = f"Fushi sync failed ({type(exc).__name__})"
    finally:
        _LOCK.release()
    if not dry_run:
        set_state(db, LAST_RESULT, json.dumps(result.to_dict()))
    return result


def fushi_status(db):
    cfg = get_settings().yaml_config.fushi
    segments = json.loads(get_state(db, "fushi:segments") or "{}")
    baseline = json.loads(get_state(db, "fushi:segment_baseline") or "{}")
    totals = {field: 0 for field in ("durationMs", "pages", "chars")}
    for uid, segment in segments.items():
        old = baseline.get("values", {}).get(uid)
        if old is None and millis(segment.get("startAt")) < baseline.get("at", 0):
            continue
        for field in totals:
            totals[field] += max(0, int(segment.get(field, 0)) - int((old or {}).get(field, 0)))
    return {"enabled": cfg.enabled, "sync_to_mokuro": cfg.sync_to_mokuro,
            "activity_since_baseline": totals,
            "last": json.loads(get_state(db, LAST_RESULT) or "null")}
