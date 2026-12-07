"""G2 manual assertions to a pure plan. No saved mappings or credit writes."""
from __future__ import annotations

import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.fushi_staging import _payload, _response, require_ui_auth_configured, same_origin
from app.db.models import FushiStageSegment
from app.db.session import get_db
from app.ingest.fushi_reconcile import MangaEditionLink, plan_manga_credit

router = APIRouter(tags=["fushi-reconciliation"], dependencies=[
    Depends(require_ui_auth_configured), Depends(same_origin)])
FIELDS = {"segmentUid", "profileName", "mediaKind", "mediaKey", "mokuroVolumeId",
          "pageCount", "pageManifestSha256", "editionConfirmed", "coverageConfirmed",
          "confirmedReadRanges", "alreadyCreditedRanges"}


def _text(data, key, *, blank=False):
    value = data[key]
    if (not isinstance(value, str) or len(value) > 1024 or (not blank and not value)
            or any(0xD800 <= ord(c) <= 0xDFFF for c in value)):
        raise ValueError(f"{key}: expected bounded exact text")
    return value


def _validate(data):
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise ValueError("Expected exact manual-plan schema; all fields are required")
    for key in ("segmentUid", "profileName", "mediaKind", "mediaKey", "mokuroVolumeId", "pageManifestSha256"):
        _text(data, key, blank=key == "profileName")
    try:
        valid_uuid = str(UUID(data["mokuroVolumeId"])) == data["mokuroVolumeId"]
    except ValueError:
        valid_uuid = False
    if not valid_uuid:
        raise ValueError("mokuroVolumeId: expected canonical Mokuro UUID (not verified to exist)")
    count = data["pageCount"]
    if type(count) is not int or not 0 < count <= 100000:
        raise ValueError("pageCount: expected integer 1–100000")
    for key in ("editionConfirmed", "coverageConfirmed"):
        if type(data[key]) is not bool:
            raise ValueError(f"{key}: expected boolean")
    # Validate even when the planner would return an early blocker.
    for key in ("confirmedReadRanges", "alreadyCreditedRanges"):
        ranges = data[key]
        if not isinstance(ranges, list) or len(ranges) > 1000:
            raise ValueError(f"{key}: expected at most 1000 ranges")
        for pair in ranges:
            if (not isinstance(pair, list) or len(pair) != 2
                    or any(type(n) is not int for n in pair)
                    or not 0 <= pair[0] < pair[1] <= count):
                raise ValueError(f"{key}: expected zero-based half-open integer ranges within pageCount")


@router.post("/api/fushi/staging/plan-manga")
async def plan_manga(request: Request, db: Session = Depends(get_db)):
    data = await _payload(request)  # shared streamed 4 MiB cap, strict JSON, CSRF
    try:
        _validate(data)
        row = db.get(FushiStageSegment, data["segmentUid"])
        if row is None:
            raise ValueError("segmentUid: no matching staged manga observation")
        facts = json.loads(row.facts_json)
        if (facts.get("mediaKind") != "book" or facts.get("format") != "manga"
                or any(facts.get(key, "") != data[key] for key in ("profileName", "mediaKind", "mediaKey"))):
            raise ValueError("Exact profile/media identity must match the targeted staged book/manga facts")
        result = plan_manga_credit(MangaEditionLink(
            fushi_media_key=data["mediaKey"], mokuro_volume_id=data["mokuroVolumeId"],
            page_count=data["pageCount"], page_manifest_sha256=data["pageManifestSha256"],
            edition_confirmed=data["editionConfirmed"]),
            confirmed_read_ranges=data["confirmedReadRanges"] if data["coverageConfirmed"] else None,
            already_credited_ranges=data["alreadyCreditedRanges"], origin="manual_confirmed")
    except (ValueError, TypeError, RecursionError) as exc:
        raise HTTPException(422, str(exc) if isinstance(exc, ValueError) else "Invalid manual plan") from None
    # Intentionally no commit, flush, staging mutation, mapping storage or log writer.
    return _response(result | {"persisted": False, "creditsWritten": 0,
        "identityVerified": False, "coverageVerified": False, "historyCaution": True,
        "segmentUid": data["segmentUid"], "profileName": data["profileName"],
        "warnings": [
            "Manual assertions only: UUID existence, edition identity, manifest and coverage are not verified.",
            "Uncovered ranges are not credit authorization or an actual reading log.",
            "Staged baseline/history/suppression and arbitrary UIDs or page counters do not establish actual coverage.",
            "No mapping is retained; no Mokuro logs are queried. Include all already-credited coverage yourself."]})
