"""Tests for #Y4: Mobile Share-Sheet & Web Quick-Paste YouTube URL capture."""

from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import UiBasicAuthMiddleware
from app.api.routes import router as main_api_router
from app.api.youtube_mobile import (
    extract_yt_initial_player_response,
    fetch_youtube_metadata,
    parse_youtube_timestamp,
    parse_youtube_url,
    router as youtube_mobile_router,
)
from app.core.config import reload_settings
from app.db.models import LogEntry
from app.db.session import get_db, init_db, reset_engine
from app.web.styles import nav_html
from tests.conftest import _isolate_runtime_settings


def _basic(user: str, password: str) -> dict[str, str]:
    token = base64.b64encode(f"{user}:{password}".encode()).decode("ascii")
    return {"Authorization": f"Basic {token}"}


@pytest.fixture()
def yt_mobile_client(tmp_path, monkeypatch):
    """Isolated FastAPI app mounting youtube_mobile_router and main_api_router at /api."""
    db_path = tmp_path / "yt_mobile_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("WEBHOOK_SECRET", "")
    monkeypatch.setenv("UI_PASSWORD", "")
    monkeypatch.setenv("TADOKU_COOKIE", "")
    monkeypatch.setenv("TADOKU_SESSION_COOKIE", "")
    monkeypatch.setenv("TADOKU_USERNAME", "")
    monkeypatch.setenv("TADOKU_PASSWORD", "")
    monkeypatch.setenv("IMMERSION_TADOKU_DRY_RUN", "1")

    settings = reload_settings()
    _isolate_runtime_settings(settings)
    reset_engine()
    init_db()

    test_app = FastAPI()
    test_app.add_middleware(UiBasicAuthMiddleware)
    test_app.include_router(youtube_mobile_router, prefix="/api")
    test_app.include_router(main_api_router, prefix="/api")

    with TestClient(test_app) as client:
        yield client

    reset_engine()


# ---------------------------------------------------------------------------
# 1. URL & Timestamp Parsing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw,expected_id,expected_ts",
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ", None),
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL123&index=4", "dQw4w9WgXcQ", None),
        ("https://m.youtube.com/watch?v=dQw4w9WgXcQ&t=123", "dQw4w9WgXcQ", 123),
        ("https://music.youtube.com/watch?v=dQw4w9WgXcQ&t=123s", "dQw4w9WgXcQ", 123),
        ("https://youtu.be/dQw4w9WgXcQ?t=12m34s", "dQw4w9WgXcQ", 754),
        ("https://youtu.be/dQw4w9WgXcQ?si=xyz&t=1h2m3s", "dQw4w9WgXcQ", 3723),
        ("https://www.youtube.com/live/AbCdEfGhIjK?feature=share", "AbCdEfGhIjK", None),
        ("https://www.youtube.com/shorts/ZyXwVuTsRqP", "ZyXwVuTsRqP", None),
        ("https://www.youtube.com/embed/1234567890_?start=95", "1234567890_", 95),
        ("https://www.youtube-nocookie.com/embed/a-b_c123456#t=2m5s", "a-b_c123456", 125),
        ("youtu.be/dQw4w9WgXcQ?t=45", "dQw4w9WgXcQ", 45),
        (
            "Video Title https://youtu.be/dQw4w9WgXcQ?t=12m34s",
            "dQw4w9WgXcQ",
            754,
        ),
        (
            "【日本語】東京散歩 - YouTube\nhttps://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL999。",
            "dQw4w9WgXcQ",
            None,
        ),
    ],
)
def test_parse_youtube_url_variants(raw, expected_id, expected_ts):
    parsed = parse_youtube_url(raw)
    assert parsed is not None, f"Failed to parse: {raw}"
    assert parsed["video_id"] == expected_id
    assert parsed["url"] == f"https://www.youtube.com/watch?v={expected_id}"
    assert parsed["timestamp_seconds"] == expected_ts


def test_parse_youtube_url_share_title_hint_and_invalid_inputs():
    parsed = parse_youtube_url("【日本語】東京散歩 - YouTube\nhttps://youtu.be/dQw4w9WgXcQ")
    assert parsed is not None
    assert parsed["share_title_hint"] == "【日本語】東京散歩"

    for invalid in (
        "",
        "   ",
        "https://vimeo.com/123456789",
        "https://youtu.be/shortid",
        "https://youtu.be/toolongvideoid123",
        "https://www.youtube.com/watch?list=PL123",
        "not a url at all",
    ):
        assert parse_youtube_url(invalid) is None


def test_parse_youtube_timestamp_edge_cases():
    assert parse_youtube_timestamp("123") == 123
    assert parse_youtube_timestamp("123s") == 123
    assert parse_youtube_timestamp("12m34s") == 754
    assert parse_youtube_timestamp("1h2m3s") == 3723
    assert parse_youtube_timestamp("2H") == 7200
    assert parse_youtube_timestamp("0") is None
    assert parse_youtube_timestamp("0s") is None
    assert parse_youtube_timestamp("abc") is None
    assert parse_youtube_timestamp(None) is None


# ---------------------------------------------------------------------------
# 2. Server-side Metadata Resolver (Mocked HTTP — zero live network calls)
# ---------------------------------------------------------------------------


def test_fetch_youtube_metadata_watch_page_json():
    vid = "dQw4w9WgXcQ"
    player_payload = {
        "videoDetails": {
            "videoId": vid,
            "title": "東京散歩 Vlog",
            "author": "Comprehensible Japanese",
            "channelId": "UC1234567890123456789012",
            "lengthSeconds": "1110",
            "defaultAudioLanguage": "ja",
        },
        "microformat": {
            "playerMicroformatRenderer": {
                "category": "Education",
                "audioLanguage": "ja-JP",
            }
        },
        "captions": {
            "playerCaptionsTracklistRenderer": {
                "captionTracks": [
                    {"languageCode": "en", "vssId": ".en"},
                    {"languageCode": "ja", "kind": "asr", "vssId": "a.ja"},
                ]
            }
        },
    }
    html = (
        "<!doctype html><html><head></head><body><script>"
        f"var ytInitialPlayerResponse = {json.dumps(player_payload, ensure_ascii=False)};"
        "var ytInitialData = {};</script></body></html>"
    )
    assert extract_yt_initial_player_response(html) is not None

    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if "/watch" in request.url.path:
            return httpx.Response(200, text=html)
        return httpx.Response(500)

    with httpx.Client(transport=httpx.MockTransport(handler)) as mock_client:
        meta = fetch_youtube_metadata(vid, client=mock_client)

    assert len(seen_urls) == 1  # watch page succeeded; oEmbed skipped
    assert f"v={vid}" in seen_urls[0]
    assert "hl=ja" in seen_urls[0]
    assert meta["source"] == "watch_page"
    assert meta["title"] == "東京散歩 Vlog"
    assert meta["channel_title"] == "Comprehensible Japanese"
    assert meta["channel_id"] == "UC1234567890123456789012"
    assert meta["duration_seconds"] == 1110.0
    assert meta["default_audio_language"] == "ja"
    assert meta["audio_language"] == "ja-JP"
    assert meta["asr_language"] == "ja"
    assert meta["category"] == "Education"


def test_fetch_youtube_metadata_falls_back_to_oembed_on_consent_wall():
    vid = "AbCdEfGhIjK"
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if "/watch" in request.url.path:
            # Consent / bot wall page with no ytInitialPlayerResponse
            return httpx.Response(200, text="<html><body>Before you continue to YouTube</body></html>")
        if "/oembed" in request.url.path:
            return httpx.Response(
                200,
                json={
                    "title": "日本語ポッドキャスト #42",
                    "author_name": "Nihongo Podcast",
                },
            )
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as mock_client:
        meta = fetch_youtube_metadata(vid, client=mock_client)

    assert len(seen_urls) == 2
    assert meta["source"] == "oembed"
    assert meta["title"] == "日本語ポッドキャスト #42"
    assert meta["channel_title"] == "Nihongo Podcast"
    assert meta["channel_id"] == ""
    assert meta["duration_seconds"] is None


# ---------------------------------------------------------------------------
# 3. Endpoints: Full duration, ?t= guard, partial_minutes, 422 fallback, dedupe, modes
# ---------------------------------------------------------------------------


def test_webhook_youtube_url_logs_full_duration_ignoring_timestamp_by_default(
    yt_mobile_client, monkeypatch
):
    monkeypatch.setattr(
        "app.api.youtube_mobile.fetch_youtube_metadata",
        lambda vid: {
            "video_id": vid,
            "title": "東京散歩 Vlog",
            "channel_title": "Comprehensible Japanese",
            "channel_id": "UC1234567890123456789012",
            "duration_seconds": 1110.0,  # 18.5 min
            "default_audio_language": "ja",
            "asr_language": "ja",
            "category": "Education",
            "source": "watch_page",
        },
    )

    resp = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        json={"url": "Some Video https://youtu.be/dQw4w9WgXcQ?list=PL123&t=12"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["accepted"] is True
    assert body["log_id"] > 0
    assert body["minutes"] == pytest.approx(18.5)
    assert body["title"] == "東京散歩 Vlog — Comprehensible Japanese"
    assert body["channel_title"] == "Comprehensible Japanese"
    assert body["tadoku_status"] == "pending"
    assert body["message"] == "Logged 18.5 min: 東京散歩 Vlog — Comprehensible Japanese (pending)"
    assert body["log"]["source"] == "youtube"
    assert body["log"]["source_ref"] == "dQw4w9WgXcQ"
    assert body["log"]["series_key"] == "yt:UC1234567890123456789012"
    assert body["log"]["unit"] == "minutes"
    assert body["log"]["activity"] == "listening"
    assert body["log"]["language"] == "ja"
    assert body["log"]["watch_ratio"] == pytest.approx(1.0)


def test_partial_minutes_and_use_timestamp_as_partial(yt_mobile_client, monkeypatch):
    monkeypatch.setattr(
        "app.api.youtube_mobile.fetch_youtube_metadata",
        lambda vid: {
            "video_id": vid,
            "title": "Long Zatsudan Stream",
            "channel_title": "JP Streamer",
            "channel_id": "UCaaaaaaaaaaaaaaaaaaaaaa",
            "duration_seconds": 10800.0,  # 180 min
            "source": "watch_page",
        },
    )

    # Explicit partial_minutes: 30 on 180m livestream logs 30.0 min
    r1 = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        json={
            "url": "https://www.youtube.com/live/StreamVid01",
            "partial_minutes": 30,
            "mode": "pending",
        },
    )
    assert r1.status_code == 201, r1.text
    b1 = r1.json()
    assert b1["minutes"] == pytest.approx(30.0)
    assert b1["log"]["watch_ratio"] is None
    assert "partial_min=30.0" in (b1["log"]["notes"] or "")

    # Opt-in use_timestamp_as_partial=True uses ?t=12m30s -> 12.5 min
    r2 = yt_mobile_client.post(
        "/api/quick-log/youtube-url",
        json={
            "url": "https://youtu.be/StreamVid02?t=12m30s",
            "use_timestamp_as_partial": True,
            "mode": "never",
        },
    )
    assert r2.status_code == 201, r2.text
    b2 = r2.json()
    assert b2["minutes"] == pytest.approx(12.5)
    assert b2["tadoku_status"] == "skipped"
    assert b2["log"]["tadoku_mode"] == "never"


def test_duration_unavailable_returns_422_then_succeeds_with_partial_minutes(
    yt_mobile_client, monkeypatch
):
    monkeypatch.setattr(
        "app.api.youtube_mobile.fetch_youtube_metadata",
        lambda vid: {
            "video_id": vid,
            "title": "Consent Blocked Video",
            "channel_title": "Nihongo Channel",
            "channel_id": "",
            "duration_seconds": None,
            "source": "oembed",
        },
    )

    r_fail = yt_mobile_client.post(
        "/api/quick-log/youtube-url",
        json={"url": "https://youtu.be/NoDurVid123?t=90"},
    )
    assert r_fail.status_code == 422, r_fail.text
    err = r_fail.json()
    assert err["error"] == "duration_unavailable"
    assert err["video_id"] == "NoDurVid123"
    assert err["title"] == "Consent Blocked Video"
    assert err["channel_title"] == "Nihongo Channel"
    assert err["timestamp_seconds"] == 90
    assert "enter minutes to log" in err["message"]

    # Confirm zero logs were written
    assert yt_mobile_client.get("/api/logs").json() == []

    # Re-submitting with partial_minutes succeeds
    r_ok = yt_mobile_client.post(
        "/api/quick-log/youtube-url",
        json={"url": "https://youtu.be/NoDurVid123", "partial_minutes": 15.5, "mode": "pending"},
    )
    assert r_ok.status_code == 201, r_ok.text
    b_ok = r_ok.json()
    assert b_ok["accepted"] is True
    assert b_ok["minutes"] == pytest.approx(15.5)
    assert b_ok["log"]["series_key"] == "yt:video:NoDurVid123"


def test_dedupe_and_allow_rewatch_same_day_guard(yt_mobile_client, monkeypatch):
    monkeypatch.setattr(
        "app.api.youtube_mobile.fetch_youtube_metadata",
        lambda vid: {
            "video_id": vid,
            "title": "Daily Japanese News",
            "channel_title": "News JP",
            "channel_id": "UCbbbbbbbbbbbbbbbbbbbbbb",
            "duration_seconds": 600.0,
            "source": "watch_page",
        },
    )

    first = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        json={"url": "https://youtu.be/RewatchId01"},
    )
    assert first.status_code == 201
    first_id = first.json()["log_id"]

    # Default allow_rewatch=False -> HTTP 200 duplicate
    dup = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        json={"url": "https://youtu.be/RewatchId01"},
    )
    assert dup.status_code == 200
    dbody = dup.json()
    assert dbody["accepted"] is False
    assert dbody["reason"] == "duplicate"
    assert dbody["log_id"] == first_id
    assert dbody["message"].startswith("Already logged:")

    # Same-day allow_rewatch=True also dedupes cleanly
    same_day = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        json={"url": "https://youtu.be/RewatchId01", "allow_rewatch": True},
    )
    assert same_day.status_code == 200
    assert same_day.json()["accepted"] is False
    assert same_day.json()["reason"] == "duplicate"

    # Backdate original log to yesterday so allow_rewatch=True today succeeds with video_id:YYYY-MM-DD
    db = next(get_db())
    try:
        row = db.query(LogEntry).filter(LogEntry.id == first_id).one()
        row.timestamp = datetime.now(timezone.utc) - timedelta(days=2)
        db.commit()
    finally:
        db.close()

    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rewatch = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        json={"url": "https://youtu.be/RewatchId01", "allow_rewatch": True},
    )
    assert rewatch.status_code == 201, rewatch.text
    rbody = rewatch.json()
    assert rbody["accepted"] is True
    assert rbody["log_id"] != first_id
    assert rbody["log"]["source_ref"] == f"RewatchId01:{today_utc}"

    # Second rewatch on the same day is deduped cleanly
    rewatch_dup = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        json={"url": "https://youtu.be/RewatchId01", "allow_rewatch": True},
    )
    assert rewatch_dup.status_code == 200
    assert rewatch_dup.json()["accepted"] is False
    assert rewatch_dup.json()["reason"] == "duplicate"


def test_mode_auto_triggers_approve_when_auto_submit_enabled(yt_mobile_client, monkeypatch):
    monkeypatch.setattr(
        "app.api.youtube_mobile.fetch_youtube_metadata",
        lambda vid: {
            "video_id": vid,
            "title": "Auto Submit Video",
            "channel_title": "JP Auto",
            "channel_id": "UCcccccccccccccccccccccc",
            "duration_seconds": 900.0,
            "source": "watch_page",
        },
    )

    settings = reload_settings()
    _isolate_runtime_settings(settings)
    settings.yaml_config.tadoku.auto_submit_on_approve = True

    r_auto = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        json={"url": "https://youtu.be/AutoSubId01", "mode": "auto"},
    )
    assert r_auto.status_code == 201, r_auto.text
    b_auto = r_auto.json()
    assert b_auto["tadoku_status"] == "pushed"
    assert "(pushed)" in b_auto["message"]

    settings.yaml_config.tadoku.auto_submit_on_approve = False
    r_ready = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        json={"url": "https://youtu.be/AutoSubId02", "mode": "auto"},
    )
    assert r_ready.status_code == 201
    assert r_ready.json()["tadoku_status"] == "ready"

    # Invalid mode & invalid URL -> 422
    assert (
        yt_mobile_client.post(
            "/api/webhooks/youtube-url",
            json={"url": "https://youtu.be/AutoSubId03", "mode": "invalid"},
        ).status_code
        == 422
    )
    assert (
        yt_mobile_client.post(
            "/api/webhooks/youtube-url",
            json={"url": "https://example.com/not-youtube"},
        ).status_code
        == 422
    )


# ---------------------------------------------------------------------------
# 4. Auth Boundaries & viewer_allowlist Bypass
# ---------------------------------------------------------------------------


def test_auth_boundaries_and_viewer_allowlist_bypass(yt_mobile_client, monkeypatch):
    monkeypatch.setenv("UI_PASSWORD", "ui-secret-pw")
    monkeypatch.setenv("UI_USERNAME", "admin")
    monkeypatch.setenv("WEBHOOK_SECRET", "wh-token-456")
    settings = reload_settings()
    _isolate_runtime_settings(settings)
    settings.ui_password = "ui-secret-pw"
    settings.ui_username = "admin"
    settings.webhook_secret = "wh-token-456"
    # Enable strict viewer_allowlist — mobile URL capture must bypass it cleanly
    settings.yaml_config.youtube.viewer_allowlist = ["@OnlyDesktopJapaneseAccount"]

    monkeypatch.setattr(
        "app.api.youtube_mobile.fetch_youtube_metadata",
        lambda vid: {
            "video_id": vid,
            "title": "iPad Watch Video",
            "channel_title": "JP Channel",
            "channel_id": "UCdddddddddddddddddddddd",
            "duration_seconds": 1200.0,
            "source": "watch_page",
        },
    )

    # /api/quick-log/youtube-url MUST require UI Basic Auth -> 401 without credentials
    r_no_auth = yt_mobile_client.post(
        "/api/quick-log/youtube-url",
        json={"url": "https://youtu.be/AuthVid0001"},
    )
    assert r_no_auth.status_code == 401

    # /api/quick-log/youtube-url succeeds with Basic Auth (even with viewer_allowlist set)
    r_basic = yt_mobile_client.post(
        "/api/quick-log/youtube-url",
        headers=_basic("admin", "ui-secret-pw"),
        json={"url": "https://youtu.be/AuthVid0001"},
    )
    assert r_basic.status_code == 201, r_basic.text
    assert r_basic.json()["minutes"] == pytest.approx(20.0)

    # /api/webhooks/youtube-url skips UI Basic Auth but requires X-Webhook-Secret / ?secret=
    assert (
        yt_mobile_client.post(
            "/api/webhooks/youtube-url",
            json={"url": "https://youtu.be/AuthVid0002"},
        ).status_code
        == 401
    )
    assert (
        yt_mobile_client.post(
            "/api/webhooks/youtube-url",
            headers={"X-Webhook-Secret": "wrong-secret"},
            json={"url": "https://youtu.be/AuthVid0002"},
        ).status_code
        == 401
    )

    # Valid X-Webhook-Secret works with NO Basic Auth and bypasses viewer_allowlist!
    r_wh = yt_mobile_client.post(
        "/api/webhooks/youtube-url",
        headers={"X-Webhook-Secret": "wh-token-456"},
        json={"url": "Share Title https://youtu.be/AuthVid0002?list=PL123"},
    )
    assert r_wh.status_code == 201, r_wh.text
    b_wh = r_wh.json()
    assert b_wh["accepted"] is True
    assert b_wh["minutes"] == pytest.approx(20.0)
    assert b_wh["message"] == "Logged 20 min: iPad Watch Video — JP Channel (pending)"

    # Query param ?secret= also works
    r_qs = yt_mobile_client.post(
        "/api/webhooks/youtube-url?secret=wh-token-456",
        json={"url": "https://www.youtube.com/shorts/AuthVid0003"},
    )
    assert r_qs.status_code == 201, r_qs.text


# ---------------------------------------------------------------------------
# 5. Quick Log Modal YouTube URL Tab, Shortcut Snippet & AGENTS.md Nav Check
# ---------------------------------------------------------------------------


def test_nav_html_youtube_url_tab_shortcut_snippet_and_js_syntax(tmp_path):
    html = nav_html(active="queue")

    # AGENTS.md: /progress MUST stay hidden from topbar
    assert 'href="/progress"' not in html
    assert "href='/progress'" not in html

    for needle in (
        'id="fab-ql-tab-manual"',
        'id="fab-ql-tab-yt"',
        'id="fab-ql-yt-form"',
        'id="fab-ql-yt-url"',
        'id="fab-ql-yt-minutes"',
        'id="fab-ql-yt-use-ts"',
        'id="fab-ql-yt-rewatch"',
        'id="fab-ql-yt-notes"',
        'id="fab-ql-yt-submit"',
        'id="fab-ql-yt-queue"',
        'id="fab-ql-yt-local"',
        'id="fab-ql-yt-shortcut"',
        "iPad / Android Shortcut setup",
        "/api/webhooks/youtube-url",
        "X-Webhook-Secret",
        'id="fab-ql-yt-copy"',
        "/api/quick-log/youtube-url",
        "duration_unavailable",
    ):
        assert needle in html, f"Missing YouTube Quick-Paste UI token: {needle}"

    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert len(scripts) == 1
    node_bin = shutil.which("node") or "/Users/lucid/.local/node/bin/node"
    assert node_bin and Path(node_bin).exists(), "node binary not found for syntax check"
    js_path = tmp_path / "nav_yt_mobile.js"
    js_path.write_text(scripts[0], encoding="utf-8")
    res = subprocess.run([node_bin, "--check", str(js_path)], capture_output=True, text=True)
    assert res.returncode == 0, f"node --check failed:\n{res.stderr}"
