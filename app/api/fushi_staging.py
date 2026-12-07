"""Authenticated G1 staging endpoints. No integration or formal-log write path."""
from __future__ import annotations

import json
import secrets
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.orm import Session

from app.api.fushi_preview import MAX_BYTES, _unique_object, require_ui_auth_configured
from app.db.session import get_db
from app.ingest.fushi_preview import PreviewError
from app.ingest.fushi_staging import StageConflict, confirm_baseline, stage_import, status
from app.web.fushi_staging_ui import fushi_staging_page

COOKIE = "fushi_stage_csrf"


def same_origin(request: Request):
    # Do not trust forwarded-host headers here. Deploy behind a proxy preserving Host
    # and scheme; a mismatch fails closed rather than accepting arbitrary origins.
    origin = request.headers.get("origin")
    expected = urlsplit(str(request.url))
    if origin:
        try:
            actual = urlsplit(origin)
            def port(url):
                return url.port or (443 if url.scheme == "https" else 80)
            valid = (actual.scheme in {"http", "https"} and not actual.username and not actual.password
                     and not actual.path and not actual.query and not actual.fragment
                     and (actual.scheme, actual.hostname, port(actual)) ==
                     (expected.scheme, expected.hostname, port(expected)))
        except ValueError:
            valid = False
        if not valid:
            raise HTTPException(403, "Same-origin Fushi staging access required")
    if request.headers.get("sec-fetch-site") not in (None, "same-origin", "none"):
        raise HTTPException(403, "Cross-site Fushi staging access rejected")


router = APIRouter(tags=["fushi-staging"], dependencies=[Depends(require_ui_auth_configured), Depends(same_origin)])


def _response(data):
    return JSONResponse(data, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/fushi-staging", response_class=HTMLResponse)
def page():
    return HTMLResponse(fushi_staging_page(), headers={"Cache-Control": "no-store",
                                                     "X-Frame-Options": "DENY"})


@router.get("/api/fushi/staging")
def get_status(request: Request, offset: int = Query(0, ge=0, le=50000),
               limit: int = Query(100, ge=1, le=200), db: Session = Depends(get_db)):
    token = request.cookies.get(COOKIE, "")
    if len(token) != 64 or any(c not in "0123456789abcdef" for c in token):
        token = secrets.token_hex(32)
    response = _response(status(db, offset=offset, limit=limit) | {"csrfToken": token})
    response.set_cookie(COOKIE, token, httponly=True, secure=request.url.scheme == "https",
                        samesite="strict", path="/api/fushi/staging")
    return response


async def _payload(request: Request):
    token = request.headers.get("x-fushi-csrf", "")
    cookie = request.cookies.get(COOKIE, "")
    if len(token) != 64 or not secrets.compare_digest(token.encode("utf-8"), cookie.encode("utf-8")):
        raise HTTPException(403, "Refresh staging status before mutation (CSRF token required)")
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "Expected application/json staging envelope")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Staging payload exceeds 4 MiB")
        body.extend(chunk)
    try:
        return json.loads(body, object_pairs_hook=_unique_object,
                          parse_constant=lambda _: (_ for _ in ()).throw(PreviewError("Non-finite JSON number")))
    except (ValueError, TypeError, RecursionError):
        raise HTTPException(422, "Invalid staging JSON") from None


async def _mutate(request, db, action):
    payload = await _payload(request)
    try:
        result = action(db, payload)
        db.commit()
    except (PreviewError, TypeError, RecursionError) as exc:
        db.rollback()
        detail = str(exc) if isinstance(exc, PreviewError) else "Invalid staging payload"
        raise HTTPException(409 if isinstance(exc, StageConflict) else 422, detail) from None
    except Exception:
        db.rollback()
        raise
    return _response(result)


@router.post("/api/fushi/staging/import")
async def upload(request: Request, db: Session = Depends(get_db)):
    return await _mutate(request, db, stage_import)


@router.post("/api/fushi/staging/confirm-baseline")
async def baseline(request: Request, db: Session = Depends(get_db)):
    return await _mutate(request, db, confirm_baseline)
