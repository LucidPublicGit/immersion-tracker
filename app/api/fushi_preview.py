"""Authenticated, stateless offline preview; deliberately no DB dependency."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

from app.core.config import get_settings
from app.core.fushi_access import require_access
from app.ingest.fushi_preview import PreviewError, preview
from app.web.fushi_preview_ui import fushi_preview_page

MAX_BYTES = 4 * 1024 * 1024


def require_ui_auth_configured(request: Request):
    # Shared by preview and staging; never changes authentication for other routes.
    require_access(request, get_settings())


router = APIRouter(tags=["fushi-preview"], dependencies=[Depends(require_ui_auth_configured)])


@router.get("/fushi-preview", response_class=HTMLResponse)
def page():
    return HTMLResponse(fushi_preview_page(), headers={"Cache-Control": "no-store"})


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise PreviewError("Duplicate JSON object key")
        obj[key] = value
    return obj


@router.post("/api/fushi/preview")
async def upload(request: Request):
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "Expected application/json preview envelope")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Preview payload exceeds 4 MiB")
        body.extend(chunk)
    try:
        payload = json.loads(body, object_pairs_hook=_unique_object,
                             parse_constant=lambda _: (_ for _ in ()).throw(PreviewError("Non-finite JSON number")))
        result = preview(payload)
    except (ValueError, TypeError, RecursionError) as exc:
        # Never echo uploaded data (which may contain private history).
        detail = str(exc) if isinstance(exc, PreviewError) else "Invalid JSON preview payload"
        raise HTTPException(422, detail) from None
    return JSONResponse(result, headers={"Cache-Control": "no-store"})
