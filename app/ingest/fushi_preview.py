"""Pure, bounded Fushi aggregate preview. No database or integration dependencies."""
from __future__ import annotations

from datetime import date

MAX_ROWS = 10000
MAX_SNAPSHOTS = 8
MAX_INT = 2**53 - 1


class PreviewError(ValueError):
    pass


def _text(row, key, *, required=False):
    value = row.get(key, "")
    if not isinstance(value, str) or len(value) > 1024 or (required and not value):
        raise PreviewError(f"{key}: expected {'nonempty ' if required else ''}string, max 1024 characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise PreviewError(f"{key}: expected valid Unicode text") from None
    return value


def _integer(row, key):
    value = row.get(key)
    if type(value) is not int or not 0 <= value <= MAX_INT:
        raise PreviewError(f"{key}: expected nonnegative safe JSON integer")
    return value


def _identity(row):
    return (row["profileName"], row["mediaKind"], row["mediaKey"])


def _fold(snapshots, budget):
    if not isinstance(snapshots, list) or len(snapshots) > MAX_SNAPSHOTS:
        raise PreviewError(f"snapshots: expected list of at most {MAX_SNAPSHOTS}")
    segments, tombstones = {}, {}
    legacy = False
    for snapshot in snapshots:
        if not isinstance(snapshot, dict) or type(snapshot.get("version")) is not int or snapshot["version"] != 1:
            raise PreviewError("Each snapshot must be a version 1 aggregate object")
        legacy |= any(snapshot.get(k) for k in ("readingStats", "readingHourly", "readingHourlyByFormat"))
        for family in ("studySegments", "studySegmentTombstones"):
            rows = snapshot.get(family, [])
            if not isinstance(rows, list):
                raise PreviewError(f"{family}: expected list")
            budget[0] += len(rows)
            if budget[0] > MAX_ROWS:
                raise PreviewError(f"At most {MAX_ROWS} segment/tombstone rows across current and baseline uploads")
            for raw in rows:
                if not isinstance(raw, dict):
                    raise PreviewError(f"{family}: expected object rows")
                row = {k: _text(raw, k, required=k in ("mediaKind", "mediaKey"))
                       for k in ("profileName", "mediaKind", "mediaKey")}
                if family == "studySegmentTombstones":
                    stamp = _integer(raw, "deletedAt")
                    key = _identity(row)
                    tombstones[key] = max(tombstones.get(key, 0), stamp)
                    continue
                row.update({k: _text(raw, k, required=k == "uid")
                            for k in ("uid", "deviceId", "format", "title", "dateKey")})
                row.update({k: _integer(raw, k) for k in
                            ("startAt", "endAt", "hour", "durationMs", "chars", "pages", "updatedAt")})
                try:
                    if date.fromisoformat(row["dateKey"]).isoformat() != row["dateKey"]:
                        raise ValueError
                except ValueError:
                    raise PreviewError("dateKey: expected YYYY-MM-DD") from None
                if row["hour"] > 23 or row["endAt"] < row["startAt"]:
                    raise PreviewError("Invalid hour or reversed segment interval")
                old = segments.get(row["uid"])
                if old is None or row["updatedAt"] > old["updatedAt"]:
                    segments[row["uid"]] = row
                elif row["updatedAt"] == old["updatedAt"] and row != old:
                    raise PreviewError("Conflicting equal-updatedAt rows for one uid; resolve export conflict first")
    active = {uid: row for uid, row in segments.items()
              if row["startAt"] >= tombstones.get(_identity(row), 0)}
    return active, tombstones, len(segments) - len(active), legacy


def preview(payload):
    if not isinstance(payload, dict):
        raise PreviewError("Expected preview envelope object")
    budget = [0]
    baseline, _, _, base_legacy = _fold(payload.get("baselineSnapshots", []), budget)
    current = payload.get("snapshots")
    if not isinstance(current, list) or not current:
        raise PreviewError("Provide at least one current snapshot")
    # Baseline is prior observed state, not a subtraction of aggregate counters.
    active, tombs, suppressed, legacy = _fold(payload.get("baselineSnapshots", []) + current, [0])
    mappings = payload.get("mappings", [])
    if not isinstance(mappings, list) or len(mappings) > 1000:
        raise PreviewError("mappings: expected list of at most 1000 explicit links")
    links = {}
    for raw in mappings:
        if not isinstance(raw, dict):
            raise PreviewError("mapping: expected object")
        link = {k: _text(raw, k, required=k != "profileName") for k in
                ("profileName", "mediaKind", "mediaKey", "mokuroVolumeId")}
        key = _identity(link)
        if key in links and links[key] != link["mokuroVolumeId"]:
            raise PreviewError("Conflicting Mokuro volume links for one Fushi identity")
        links[key] = link["mokuroVolumeId"]
    rows = []
    for uid, row in sorted(active.items()):
        old = baseline.get(uid)
        status = "new" if old is None else ("unchanged" if old == row else "updated")
        rows.append({**row, "status": status, "historyCaution": True,
                     "mokuroVolumeId": links.get(_identity(row)),
                     "identityLinked": _identity(row) in links})
    return {
        "previewOnly": True, "persisted": False,
        "baselineProvided": bool(payload.get("baselineSnapshots")),
        "historyCaution": True, "crossSourceReconciled": False,
        "legacyReadingPresent": legacy or base_legacy,
        "summary": {"activeSegments": len(rows), "suppressedSegments": suppressed,
                    "removedBaselineSegments": len(set(baseline) - set(active)),
                    "tombstoneScopes": len(tombs),
                    "pages": sum(r["pages"] for r in rows),
                    "chars": sum(r["chars"] for r in rows),
                    "durationMs": sum(r["durationMs"] for r in rows)},
        "segments": rows,
        "removedBaselineSegmentUids": sorted(set(baseline) - set(active)),
        "tombstones": [{"profileName": key[0], "mediaKind": key[1],
                        "mediaKey": key[2], "deletedAt": stamp}
                       for key, stamp in sorted(tombs.items())],
        "warnings": [
            "No logs, settings, Sheets, Tadoku, or Fushi state were written.",
            "New means absent from the supplied baseline, not newly read. Exports can contain imported history.",
            "Totals include all active segments, including unchanged baseline history and non-manga media; pages and characters are separate units.",
            "Explicit links are user assertions, not verified Mokuro IDs or activity deduplication. Do not sum these totals with Mokuro logs.",
            "Legacy statistic families are not imported. No bookmarks or Anki data are processed.",
            "Game rows are raw inspection only: current Fushi synchronization excludes device-local game segments and tombstones.",
        ],
    }
