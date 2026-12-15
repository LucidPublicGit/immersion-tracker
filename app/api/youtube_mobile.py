"""Instant mobile Share-Sheet & Web Quick-Paste YouTube URL capture."""

from __future__ import annotations

import json
import logging
import math
import re
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from urllib.parse import parse_qs, quote, urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.deps import verify_webhook_secret
from app.core.config import get_settings
from app.db.session import get_db
from app.ingest.service import DuplicateLogError, create_log
from app.ingest.youtube import (
    find_existing_youtube_log,
    find_existing_youtube_log_for_day,
)
from app.tadoku.queue import approve

logger = logging.getLogger(__name__)

router = APIRouter()

VALID_MODES = frozenset({"auto", "pending", "never"})
YOUTUBE_FETCH_TIMEOUT = 10.0

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
        "www.youtu.be",
        "youtube-nocookie.com",
        "www.youtube-nocookie.com",
    }
)
_URL_CANDIDATE_RE = re.compile(
    r"(?:https?://)?(?:(?:www|m|music)\.)?(?:youtube\.com|youtu\.be|youtube-nocookie\.com)/[A-Za-z0-9\-._~:/?#@!$&*+,;=%]+",
    re.IGNORECASE,
)
_TRAILING_PUNCT_RE = re.compile(r"[.,!?;:)\]>'\"]+$")
_PURE_SECONDS_RE = re.compile(r"^(\d+)s?$", re.IGNORECASE)
_HMS_RE = re.compile(r"^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$", re.IGNORECASE)
_PLAYER_RESPONSE_RE = re.compile(
    r"(?:(?:var|let|const)\s+|window\s*\[\s*[\"']|window\.)?ytInitialPlayerResponse(?:\s*[\"']\s*\])?\s*=\s*",
)

_WATCH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ja,en-US;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
_OEMBED_HEADERS = {
    "User-Agent": _WATCH_HEADERS["User-Agent"],
    "Accept": "application/json",
}


class YouTubeUrlCaptureIn(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)
    partial_minutes: Optional[float] = Field(default=None, gt=0)
    use_timestamp_as_partial: bool = False
    mode: str = "pending"
    allow_rewatch: bool = False
    notes: Optional[str] = Field(default=None, max_length=2000)
    title: Optional[str] = Field(default=None, max_length=512)

    @field_validator("partial_minutes")
    @classmethod
    def check_finite_partial(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not math.isfinite(v):
            raise ValueError("partial_minutes must be a finite number")
        return v


def parse_youtube_timestamp(raw: Optional[str]) -> Optional[int]:
    """Parse YouTube ?t= / &start= timestamp ('123', '123s', '12m34s', '1h2m3s') into seconds."""
    if not raw:
        return None
    val = str(raw).strip()
    if not val:
        return None
    m_sec = _PURE_SECONDS_RE.match(val)
    if m_sec:
        total = int(m_sec.group(1))
        return total if total > 0 else None
    m_hms = _HMS_RE.match(val)
    if m_hms and any(m_hms.groups()):
        hours = int(m_hms.group(1) or 0)
        minutes = int(m_hms.group(2) or 0)
        seconds = int(m_hms.group(3) or 0)
        total = hours * 3600 + minutes * 60 + seconds
        return total if total > 0 else None
    return None


def _extract_share_title_hint(raw_text: str, matched_url: str) -> Optional[str]:
    """Extract an optional title hint from iOS/Android Share-Sheet text surrounding a URL."""
    remainder = raw_text.replace(matched_url, " ").strip()
    if not remainder:
        return None
    # Collapse whitespace/newlines and strip outer quotes/separators
    cleaned = re.sub(r"\s+", " ", remainder).strip(" \t\r\n\"'“”‘’-:—|•")
    # Strip trailing " - YouTube" / " | YouTube" share suffix
    cleaned = re.sub(r"\s*[-—|]\s*YouTube\s*$", "", cleaned, flags=re.IGNORECASE).strip()
    if not cleaned or cleaned.lower().startswith(("http://", "https://")):
        return None
    return cleaned[:300]


def parse_youtube_url(raw_text: str) -> Optional[dict[str, Any]]:
    """
    Extract YouTube video_id and optional timestamp from a raw URL or Share-Sheet string.

    Supports youtube.com/watch, m.youtube.com, music.youtube.com, youtu.be,
    /live/<id>, /shorts/<id>, /embed/<id>, and youtube-nocookie.com.
    """
    if not raw_text or not isinstance(raw_text, str):
        return None
    text = raw_text.strip()
    if not text:
        return None

    for match in _URL_CANDIDATE_RE.finditer(text):
        raw_url = _TRAILING_PUNCT_RE.sub("", match.group(0))
        candidate_url = raw_url if re.match(r"^https?://", raw_url, re.IGNORECASE) else f"https://{raw_url}"
        try:
            parts = urlsplit(candidate_url)
        except ValueError:
            continue

        host = (parts.hostname or "").lower()
        if host not in _YOUTUBE_HOSTS:
            continue

        path_segments = [seg for seg in (parts.path or "").split("/") if seg]
        qs = parse_qs(parts.query or "", keep_blank_values=False)

        video_id: Optional[str] = None
        if host in ("youtu.be", "www.youtu.be"):
            if path_segments:
                video_id = path_segments[0]
        else:
            first = path_segments[0].lower() if path_segments else ""
            if first == "watch" or not path_segments:
                v_vals = qs.get("v")
                if v_vals:
                    video_id = v_vals[0]
            elif first in ("shorts", "live", "embed", "v") and len(path_segments) >= 2:
                video_id = path_segments[1]

        if not video_id or not _VIDEO_ID_RE.fullmatch(video_id):
            continue

        # Parse optional ?t= / &start= / #t= timestamp
        ts_raw: Optional[str] = None
        for key in ("t", "start"):
            vals = qs.get(key)
            if vals and vals[0]:
                ts_raw = vals[0]
                break
        if not ts_raw and parts.fragment:
            frag_qs = parse_qs(parts.fragment.lstrip("#"), keep_blank_values=False)
            for key in ("t", "start"):
                vals = frag_qs.get(key)
                if vals and vals[0]:
                    ts_raw = vals[0]
                    break
            if not ts_raw and parts.fragment.lower().startswith("t="):
                ts_raw = parts.fragment[2:]

        timestamp_seconds = parse_youtube_timestamp(ts_raw)
        return {
            "video_id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "raw_url": raw_url,
            "timestamp_seconds": timestamp_seconds,
            "share_title_hint": _extract_share_title_hint(text, raw_url),
        }

    return None


def extract_yt_initial_player_response(html: str) -> Optional[dict[str, Any]]:
    """Extract balanced JSON object assigned to ytInitialPlayerResponse in a watch page."""
    if not html:
        return None
    decoder = json.JSONDecoder()
    for m in _PLAYER_RESPONSE_RE.finditer(html):
        idx = m.end()
        while idx < len(html) and html[idx].isspace():
            idx += 1
        if idx >= len(html) or html[idx] != "{":
            continue
        try:
            obj, _ = decoder.raw_decode(html, idx)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            return obj
    return None


def _parse_positive_seconds(raw: Any) -> Optional[float]:
    if raw is None or raw == "":
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val <= 0:
        return None
    return val


def _extract_asr_language(player_response: dict[str, Any]) -> Optional[str]:
    captions = player_response.get("captions")
    if not isinstance(captions, dict):
        return None
    renderer = captions.get("playerCaptionsTracklistRenderer")
    if not isinstance(renderer, dict):
        return None
    tracks = renderer.get("captionTracks")
    if not isinstance(tracks, list):
        return None
    for track in tracks:
        if not isinstance(track, dict):
            continue
        kind = str(track.get("kind") or "").strip().lower()
        vss_id = str(track.get("vssId") or "").strip()
        if kind == "asr" or vss_id.startswith("a."):
            lang = str(track.get("languageCode") or "").strip()
            if lang:
                return lang
    return None


def _parse_player_metadata(video_id: str, player_response: dict[str, Any]) -> dict[str, Any]:
    video_details = player_response.get("videoDetails")
    if not isinstance(video_details, dict):
        video_details = {}

    resp_vid = str(video_details.get("videoId") or "").strip()
    if resp_vid and resp_vid != video_id:
        return {}

    micro_root = player_response.get("microformat")
    micro = (
        micro_root.get("playerMicroformatRenderer")
        if isinstance(micro_root, dict)
        else None
    )
    if not isinstance(micro, dict):
        micro = {}

    title = str(video_details.get("title") or "").strip()
    if not title:
        micro_title = micro.get("title")
        if isinstance(micro_title, dict):
            title = str(micro_title.get("simpleText") or "").strip()

    channel_title = str(video_details.get("author") or "").strip()
    if not channel_title:
        channel_title = str(micro.get("ownerChannelName") or "").strip()

    channel_id = str(video_details.get("channelId") or "").strip()
    if not channel_id:
        channel_id = str(micro.get("externalChannelId") or "").strip()

    duration_seconds = _parse_positive_seconds(video_details.get("lengthSeconds"))
    if duration_seconds is None:
        duration_seconds = _parse_positive_seconds(micro.get("lengthSeconds"))

    default_audio_language = (
        str(video_details.get("defaultAudioLanguage") or "").strip() or None
    )
    audio_language = str(micro.get("audioLanguage") or "").strip() or None
    category = str(micro.get("category") or "").strip() or None
    asr_language = _extract_asr_language(player_response)

    return {
        "title": title,
        "channel_title": channel_title,
        "channel_id": channel_id,
        "duration_seconds": duration_seconds,
        "default_audio_language": default_audio_language,
        "audio_language": audio_language,
        "asr_language": asr_language,
        "category": category,
    }


def fetch_youtube_metadata(
    video_id: str,
    *,
    client: Optional[httpx.Client] = None,
) -> dict[str, Any]:
    """
    Fetch YouTube metadata server-side from the watch page with oEmbed fallback.

    Accepts an injectable httpx.Client for deterministic unit tests (zero live HTTP).
    """
    result: dict[str, Any] = {
        "video_id": video_id,
        "title": "",
        "channel_title": "",
        "channel_id": "",
        "duration_seconds": None,
        "default_audio_language": None,
        "audio_language": None,
        "asr_language": None,
        "category": None,
        "source": "none",
    }
    if not video_id or not _VIDEO_ID_RE.fullmatch(video_id):
        return result

    watch_url = f"https://www.youtube.com/watch?v={video_id}&hl=ja"
    canonical_url = f"https://www.youtube.com/watch?v={video_id}"
    oembed_url = (
        f"https://www.youtube.com/oembed?url={quote(canonical_url, safe='')}&format=json"
    )

    owns_client = client is None
    http_client = (
        httpx.Client(timeout=YOUTUBE_FETCH_TIMEOUT, follow_redirects=True)
        if owns_client
        else client
    )

    got_watch = False
    got_oembed = False
    try:
        try:
            resp = http_client.get(
                watch_url,
                headers=_WATCH_HEADERS,
                timeout=YOUTUBE_FETCH_TIMEOUT,
            )
            if resp.status_code == 200 and resp.text:
                player_response = extract_yt_initial_player_response(resp.text)
                if player_response:
                    parsed_meta = _parse_player_metadata(video_id, player_response)
                    if parsed_meta:
                        result.update(parsed_meta)
                        if any(
                            parsed_meta.get(k)
                            for k in ("title", "channel_title", "channel_id", "duration_seconds")
                        ):
                            got_watch = True
        except Exception as exc:  # noqa: BLE001
            logger.warning("YouTube watch page fetch failed for %s: %s", video_id, exc)

        # Fallback to oEmbed whenever title or channel_title is missing
        if not result["title"] or not result["channel_title"]:
            try:
                oresp = http_client.get(
                    oembed_url,
                    headers=_OEMBED_HEADERS,
                    timeout=YOUTUBE_FETCH_TIMEOUT,
                )
                if oresp.status_code == 200:
                    odata = oresp.json()
                    if isinstance(odata, dict):
                        o_title = str(odata.get("title") or "").strip()
                        o_author = str(odata.get("author_name") or "").strip()
                        if o_title and not result["title"]:
                            result["title"] = o_title
                            got_oembed = True
                        if o_author and not result["channel_title"]:
                            result["channel_title"] = o_author
                            got_oembed = True
            except Exception as exc:  # noqa: BLE001
                logger.warning("YouTube oEmbed fetch failed for %s: %s", video_id, exc)
    finally:
        if owns_client:
            http_client.close()

    if got_watch and got_oembed:
        result["source"] = "watch_page+oembed"
    elif got_watch:
        result["source"] = "watch_page"
    elif got_oembed:
        result["source"] = "oembed"
    return result


def get_youtube_metadata_fetcher() -> Callable[[str], dict[str, Any]]:
    """FastAPI dependency returning the metadata fetcher (supports monkeypatch or override)."""
    return fetch_youtube_metadata


def _normalize_mode(raw: Optional[str]) -> str:
    if raw is None or not str(raw).strip():
        return "pending"
    mode = str(raw).strip().lower()
    if mode not in VALID_MODES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid mode '{raw}'. Allowed: auto, pending, never",
        )
    return mode


def _format_minutes(minutes: float) -> str:
    return f"{round(float(minutes), 2):g}"


def _duplicate_response(existing: Any, video_id: str) -> JSONResponse:
    from app.api.routes import _log_out

    return JSONResponse(
        status_code=200,
        content={
            "accepted": False,
            "reason": "duplicate",
            "log_id": existing.id,
            "video_id": video_id,
            "title": existing.title,
            "minutes": existing.amount,
            "tadoku_status": existing.tadoku_status,
            "message": f"Already logged: {existing.title}",
            "log": _log_out(existing).model_dump(mode="json"),
        },
    )


def _capture_youtube_url(
    body: YouTubeUrlCaptureIn,
    db: Session,
    *,
    fetcher: Callable[[str], dict[str, Any]],
    capture_source: str,
) -> JSONResponse:
    mode = _normalize_mode(body.mode)

    parsed = parse_youtube_url(body.url)
    if not parsed:
        raise HTTPException(
            status_code=422,
            detail="Could not find a valid YouTube URL or 11-character video ID",
        )

    video_id: str = parsed["video_id"]
    canonical_url: str = parsed["url"]
    timestamp_seconds: Optional[int] = parsed["timestamp_seconds"]
    share_title_hint: Optional[str] = parsed["share_title_hint"]

    # Dedupe BEFORE network lookup (bypasses viewer_allowlist cleanly for Share Sheet)
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if body.allow_rewatch:
        existing = find_existing_youtube_log_for_day(db, video_id, today_utc)
        if existing is not None:
            return _duplicate_response(existing, video_id)
        source_ref = f"{video_id}:{today_utc}"
    else:
        existing = find_existing_youtube_log(db, video_id)
        if existing is not None:
            return _duplicate_response(existing, video_id)
        source_ref = video_id

    meta = fetcher(video_id) or {}
    meta_title = str(meta.get("title") or "").strip()
    channel_title = str(meta.get("channel_title") or "").strip()
    channel_id = str(meta.get("channel_id") or "").strip()
    duration_seconds = _parse_positive_seconds(meta.get("duration_seconds"))

    explicit_title = (body.title or "").strip()
    resolved_title = explicit_title or meta_title or (share_title_hint or "")

    # Duration resolution:
    # 1. Explicit partial_minutes
    # 2. Explicit use_timestamp_as_partial=True when ?t= > 0
    # 3. Full video duration_seconds (ignoring ?t= by default!)
    # 4. Otherwise explicit HTTP 422 duration_unavailable (never silently log 0m)
    used_partial = False
    partial_source: Optional[str] = None
    if body.partial_minutes is not None:
        amount_minutes = round(float(body.partial_minutes), 3)
        used_partial = True
        partial_source = "manual"
    elif body.use_timestamp_as_partial and timestamp_seconds and timestamp_seconds > 0:
        amount_minutes = round(float(timestamp_seconds) / 60.0, 3)
        if amount_minutes <= 0:
            amount_minutes = 0.017
        used_partial = True
        partial_source = "timestamp"
    elif duration_seconds is not None and duration_seconds > 0:
        amount_minutes = round(float(duration_seconds) / 60.0, 3)
    else:
        return JSONResponse(
            status_code=422,
            content={
                "error": "duration_unavailable",
                "detail": "Could not detect video length — enter minutes to log",
                "video_id": video_id,
                "title": resolved_title,
                "channel_title": channel_title,
                "timestamp_seconds": timestamp_seconds,
                "message": "Could not detect video length — enter minutes to log",
            },
        )

    base_title = resolved_title or f"YouTube {video_id}"
    full_title = base_title
    if channel_title and not base_title.endswith(f" — {channel_title}"):
        full_title = f"{base_title} — {channel_title}"

    series_key = f"yt:{channel_id}" if channel_id else f"yt:video:{video_id}"

    note_parts = [f"video_id={video_id}", f"capture={capture_source}"]
    if duration_seconds is not None:
        note_parts.append(f"duration_s={int(round(duration_seconds))}")
    if used_partial:
        note_parts.append(f"partial_min={amount_minutes}")
        if partial_source == "timestamp" and timestamp_seconds:
            note_parts.append(f"from_t={timestamp_seconds}s")
    if body.allow_rewatch:
        note_parts.append("rewatch=1")
    audio_lang = meta.get("default_audio_language") or meta.get("audio_language")
    if audio_lang:
        note_parts.append(f"audio_lang={audio_lang}")
    if meta.get("asr_language"):
        note_parts.append(f"asr_lang={meta['asr_language']}")
    if meta.get("category"):
        note_parts.append(f"category={meta['category']}")
    note_parts.append(f"url={canonical_url}")
    user_notes = (body.notes or "").strip()
    if user_notes:
        note_parts.append(f"note={user_notes}")
    notes_str = "; ".join(note_parts)

    try:
        entry = create_log(
            db,
            content_type="youtube",
            title=full_title,
            source="youtube",
            source_ref=source_ref,
            series_key=series_key,
            amount=amount_minutes,
            unit="minutes",
            activity="listening",
            language="ja",
            notes=notes_str,
            watch_ratio=None if used_partial else 1.0,
            tadoku_mode_override=mode,
            force_mode=True,
        )
    except DuplicateLogError as dup:
        return _duplicate_response(dup.existing, video_id)

    if mode == "auto" and get_settings().yaml_config.tadoku.auto_submit_on_approve:
        approved = approve(db, entry.id)
        if approved is not None:
            entry = approved

    from app.api.routes import _log_out

    mins_label = _format_minutes(entry.amount)
    message = f"Logged {mins_label} min: {entry.title} ({entry.tadoku_status})"

    return JSONResponse(
        status_code=201,
        content={
            "accepted": True,
            "reason": "logged",
            "log_id": entry.id,
            "video_id": video_id,
            "title": entry.title,
            "channel_title": channel_title,
            "channel_id": channel_id,
            "minutes": entry.amount,
            "tadoku_status": entry.tadoku_status,
            "tadoku_mode": entry.tadoku_mode,
            "message": message,
            "log": _log_out(entry).model_dump(mode="json"),
        },
    )


@router.post(
    "/webhooks/youtube-url",
    status_code=201,
    dependencies=[Depends(verify_webhook_secret)],
)
def youtube_url_webhook(
    body: YouTubeUrlCaptureIn,
    db: Session = Depends(get_db),
    fetcher: Callable[[str], dict[str, Any]] = Depends(get_youtube_metadata_fetcher),
):
    """
    iPad / Android Share-Sheet YouTube URL capture webhook.

    Auth: X-Webhook-Secret header or ?secret= query param (exempt from UI Basic Auth).
    Bypasses signed-in browser viewer_allowlist cleanly.
    """
    return _capture_youtube_url(body, db, fetcher=fetcher, capture_source="mobile_webhook")


@router.post(
    "/quick-log/youtube-url",
    status_code=201,
)
def youtube_url_quick_log(
    body: YouTubeUrlCaptureIn,
    db: Session = Depends(get_db),
    fetcher: Callable[[str], dict[str, Any]] = Depends(get_youtube_metadata_fetcher),
):
    """
    Web Quick-Paste YouTube URL endpoint (protected by UiBasicAuthMiddleware when UI_PASSWORD is set).
    """
    return _capture_youtube_url(body, db, fetcher=fetcher, capture_source="quick_paste")
