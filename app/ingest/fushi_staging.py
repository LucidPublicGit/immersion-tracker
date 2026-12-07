"""G1 isolated observations, not reading credits. Call mutations in a fresh transaction."""
from __future__ import annotations

import json
from datetime import timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.models import FushiStageSegment, FushiStageState, FushiStageTombstone, utcnow
from app.ingest.fushi_preview import PreviewError, _fold, _identity

MAX_LEDGER_ROWS = 50000  # segments + deletion scopes; never silently evict dedupe state
SOURCES = {"ipad", "windows", "manual"}
CONFIRMATION = "Exclude all staged history from credit"
WARNINGS = [
    "Observation only: no LogEntry, Tadoku, Sheets, Anki or Hoshi writes; no automatic credit.",
    "Import history is unknown. Newly observed does not mean newly read, even after baseline confirmation.",
    "Baseline history stays excluded, including corrections. Pending rows need cross-source review before any future credit.",
    "Fushi UID replay only: different UIDs and overlapping Mokuro activity are not reconciled.",
    "Legacy counters, favorites, bookmarks and Anki payloads are ignored, not stored. Game facts are inspection only.",
]


class StageConflict(PreviewError):
    pass


def _json(facts):
    return json.dumps(facts, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _state(db: Session):
    return db.get(FushiStageState, 1)


def _lock(db: Session):
    # SQLite is the supported deployment DB. Serialize read/merge/write, including
    # first-use singleton creation, so concurrent imports cannot lose LWW updates.
    if db.get_bind().dialect.name == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    state = db.scalar(select(FushiStageState).where(FushiStageState.id == 1).with_for_update())
    if state is None:
        state = FushiStageState(id=1, revision=0, legacy_reading_present=False)
        db.add(state)
        db.flush()
    return state


def _segments(db):
    return {r.uid: r for r in db.scalars(select(FushiStageSegment))}


def _tombstones(db):
    return {(r.profile_name, r.media_kind, r.media_key): r
            for r in db.scalars(select(FushiStageTombstone))}


def stage_import(db: Session, payload):
    if not isinstance(payload, dict) or set(payload) - {"snapshots", "source"}:
        raise PreviewError("Expected staging envelope with snapshots and source only")
    source = payload.get("source")
    if not isinstance(source, str) or source not in SOURCES:
        raise PreviewError("source: expected ipad, windows or manual (user-asserted provenance)")
    snapshots = payload.get("snapshots")
    if not isinstance(snapshots, list) or not snapshots:
        raise PreviewError("Provide at least one decoded aggregate snapshot")
    # Reuse the bounded, strict wire validator; retain suppressed segments too.
    _, tombs, _, legacy = _fold(snapshots, [0])
    incoming, _, _, _ = _fold([{**s, "studySegmentTombstones": []} for s in snapshots], [0])
    state = _lock(db)
    segments, stored_tombs = _segments(db), _tombstones(db)
    if len(segments.keys() | incoming.keys()) + len(stored_tombs.keys() | tombs.keys()) > MAX_LEDGER_ROWS:
        raise PreviewError("Staging ledger capacity reached; no rows imported or evicted")
    # Detect conflicts before touching rows. Caller must rollback any exception.
    for uid, facts in incoming.items():
        if uid in segments:
            old = json.loads(segments[uid].facts_json)
            if facts["updatedAt"] == old["updatedAt"] and facts != old:
                raise StageConflict("Conflicting equal-updatedAt facts for stored UID; resolve export conflict first")
    now = utcnow()
    added = corrected = tomb_changed = 0
    for uid, facts in incoming.items():
        row = segments.get(uid)
        if row is None:
            row = FushiStageSegment(uid=uid, facts_json=_json(facts), baseline=False,
                                    first_observed_at=now, facts_observed_at=now,
                                    first_source=source, facts_source=source)
            db.add(row)
            added += 1
        elif facts["updatedAt"] > json.loads(row.facts_json)["updatedAt"]:
            row.facts_json = _json(facts)
            row.facts_source, row.facts_observed_at = source, now
            corrected += 1
    for key, stamp in tombs.items():
        row = stored_tombs.get(key)
        if row is None:
            db.add(FushiStageTombstone(profile_name=key[0], media_kind=key[1], media_key=key[2],
                                      deleted_at=stamp, facts_source=source, facts_observed_at=now))
            tomb_changed += 1
        elif stamp > row.deleted_at:
            row.deleted_at, row.facts_source, row.facts_observed_at = stamp, source, now
            tomb_changed += 1
    changed = added + corrected + tomb_changed > 0 or (legacy and not state.legacy_reading_present)
    state.legacy_reading_present |= legacy
    if changed:
        state.revision += 1
    db.flush()
    return {"added": added, "corrected": corrected, "tombstoneChanges": tomb_changed,
            "replay": not changed, "revision": state.revision, "creditsWritten": 0}


def confirm_baseline(db: Session, payload):
    if not isinstance(payload, dict) or set(payload) != {"revision", "confirmation"}:
        raise PreviewError("Expected revision and explicit baseline confirmation")
    if type(payload["revision"]) is not int or payload["confirmation"] != CONFIRMATION:
        raise PreviewError("Explicit baseline confirmation required")
    state = _lock(db)
    if payload["revision"] != state.revision:
        raise StageConflict("Staging changed; refresh and review before confirming baseline")
    if state.baseline_confirmed_at:
        return {"revision": state.revision, "alreadyConfirmed": True, "creditsWritten": 0}
    rows = list(db.scalars(select(FushiStageSegment)))
    if not rows:
        raise StageConflict("Stage at least one segment before confirming baseline")
    for row in rows:
        row.baseline = True
    state.baseline_confirmed_at = utcnow()
    state.revision += 1
    db.flush()
    return {"revision": state.revision, "baselineSegments": len(rows), "creditsWritten": 0}


def status(db: Session, *, offset=0, limit=100):
    # A fresh-session explicit read transaction is needed with sqlite3's legacy
    # transaction mode: SELECT alone does not pin a snapshot across these queries.
    if db.get_bind().dialect.name == "sqlite" and not db.in_transaction():
        db.execute(text("BEGIN"))
    state = _state(db)
    tombs = _tombstones(db)
    counts = {k: 0 for k in ("baseline", "awaiting_baseline", "history_review", "pending_review", "suppressed")}
    rows = []
    confirmed = state.baseline_confirmed_at if state else None
    cutoff = int(confirmed.replace(tzinfo=timezone.utc).timestamp() * 1000) if confirmed else None
    for index, row in enumerate(db.scalars(select(FushiStageSegment).order_by(FushiStageSegment.uid))):
        facts = json.loads(row.facts_json)
        tomb = tombs.get(_identity(facts))
        suppressed = tomb is not None and facts["startAt"] < tomb.deleted_at
        classification = ("baseline" if row.baseline else "awaiting_baseline" if not confirmed
                          else "history_review" if facts["startAt"] <= cutoff else "pending_review")
        counts[classification] += 1
        if suppressed:
            counts["suppressed"] += 1
        if offset <= index < offset + limit:
            rows.append({**facts, "classification": classification, "suppressed": suppressed,
                         "baseline": row.baseline, "historyCaution": True, "source": "fushi",
                         "firstSource": row.first_source, "factsSource": row.facts_source,
                         "firstObservedAt": row.first_observed_at.isoformat(),
                         "factsObservedAt": row.facts_observed_at.isoformat()})
    return {"persisted": True, "stagingOnly": True, "creditsWritten": 0,
            "revision": state.revision if state else 0, "baselineConfirmed": bool(confirmed),
            "baselineConfirmedAt": confirmed.isoformat() if confirmed else None,
            "historyCaution": True, "crossSourceReconciled": False,
            "legacyReadingPresent": bool(state and state.legacy_reading_present),
            "summary": counts | {"tombstoneScopes": len(tombs)},
            "segments": rows, "offset": offset, "limit": limit,
            "tombstones": [{"profileName": key[0], "mediaKind": key[1], "mediaKey": key[2],
                            "deletedAt": row.deleted_at, "source": "fushi", "factsSource": row.facts_source}
                           for key, row in sorted(tombs.items())[offset:offset + limit]],
            "warnings": WARNINGS}
