from __future__ import annotations

from types import SimpleNamespace

from app.core.config import get_settings
from app.db.models import LogEntry
from app.db.session import get_db
from app.ingest import youtube as yt_ingest


def _watch_payload(**overrides):
    base = {
        "video_id": "langvid1",
        "title": "日本語で雑談配信",
        "channel_id": "UCjpchannel123456789012",
        "channel_title": "JP Streamer",
        "duration_seconds": 1200,
        "watched_seconds": 1140,
        "ratio": 0.95,
    }
    base.update(overrides)
    return base


def test_youtube_webhook_stores_language_category_and_short_metadata_in_notes(client):
    r = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(
            video_id="lang_notes_1",
            detected_language="ja-JP",
            language_confidence="high",
            language_reason="audio:ja",
            category="Entertainment",
            is_short=True,
        ),
    )
    assert r.status_code == 201
    body = r.json()
    assert body["accepted"] is True

    db = next(get_db())
    try:
        entry = db.query(LogEntry).filter(LogEntry.id == body["log_id"]).one()
        notes = entry.notes or ""
        assert "lang=ja(high)" in notes
        assert "cat=Entertainment" in notes
        assert "short=1" in notes
    finally:
        db.close()


def test_youtube_webhook_omits_optional_tags_when_absent(client):
    r = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(video_id="lang_notes_compat"),
    )
    assert r.status_code == 201
    body = r.json()
    assert body["accepted"] is True

    db = next(get_db())
    try:
        entry = db.query(LogEntry).filter(LogEntry.id == body["log_id"]).one()
        notes = entry.notes or ""
        assert "; lang=" not in notes
        assert "; cat=" not in notes
        assert "; short=" not in notes
    finally:
        db.close()


def _patch_youtube_cfg(monkeypatch, **overrides):
    real_settings = get_settings()
    real_yt = real_settings.yaml_config.youtube
    merged = {
        "completion_threshold": real_yt.completion_threshold,
        "min_watched_seconds": real_yt.min_watched_seconds,
        "channel_allowlist": list(real_yt.channel_allowlist),
        "channel_blocklist": list(real_yt.channel_blocklist),
        "viewer_allowlist": list(real_yt.viewer_allowlist),
        "tadoku_default": real_yt.tadoku_default,
    }
    merged.update(overrides)
    yt_proxy = SimpleNamespace(**merged)
    settings_proxy = SimpleNamespace(
        yaml_config=SimpleNamespace(youtube=yt_proxy),
    )
    monkeypatch.setattr(yt_ingest, "get_settings", lambda: settings_proxy)


def test_youtube_require_japanese_rejects_explicit_non_ja_and_allows_ja_or_unknown(
    client, monkeypatch
):
    _patch_youtube_cfg(monkeypatch, require_japanese=True)

    # Explicit English -> rejected
    r_en = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(
            video_id="nonja_en",
            title="Trying ラーメン in Tokyo",
            detected_language="en-US",
            language_confidence="non_ja",
            language_reason="audio:en",
        ),
    )
    assert r_en.status_code == 200
    assert r_en.json()["accepted"] is False
    assert r_en.json()["reason"] == "non_japanese_language:en"

    # Explicit Chinese -> rejected
    r_zh = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(
            video_id="nonja_zh",
            title="今天去東京旅遊",
            detected_language="zh-Hant",
            language_confidence="non_ja",
        ),
    )
    assert r_zh.status_code == 200
    assert r_zh.json()["accepted"] is False
    assert r_zh.json()["reason"] == "non_japanese_language:zh"

    # Explicit Japanese ("jp" normalized to "ja") -> accepted
    r_ja = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(
            video_id="ja_ok_1",
            detected_language="jp",
            language_confidence="high",
        ),
    )
    assert r_ja.status_code == 201
    assert r_ja.json()["accepted"] is True

    # Missing detected_language (legacy client) -> still accepted
    r_unknown = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(video_id="unknown_ok_1"),
    )
    assert r_unknown.status_code == 201
    assert r_unknown.json()["accepted"] is True


def test_youtube_skip_music_opt_in_strictly_matches_music_category(client, monkeypatch):
    # Default (skip_music unset/False) accepts Music category
    r_default = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(
            video_id="music_allowed_default",
            title="Official MV",
            category="Music",
            detected_language="ja",
        ),
    )
    assert r_default.status_code == 201
    assert r_default.json()["accepted"] is True

    # Opt-in skip_music=True rejects Music category
    _patch_youtube_cfg(monkeypatch, skip_music=True)
    r_music = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(
            video_id="music_blocked",
            title="Official MV 2",
            category="Music",
            detected_language="ja",
        ),
    )
    assert r_music.status_code == 200
    assert r_music.json()["accepted"] is False
    assert r_music.json()["reason"] == "music_category"

    # Zatsudan stream with "BGM" / "karaoke" in title but category="Entertainment" is NOT blocked
    r_zatsudan = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(
            video_id="zatsudan_bgm_ok",
            title="深夜雑談配信 BGM karaoke",
            category="Entertainment",
            detected_language="ja",
            language_confidence="high",
        ),
    )
    assert r_zatsudan.status_code == 201
    assert r_zatsudan.json()["accepted"] is True


def test_youtube_channel_allowed_matches_uc_case_insensitively(client, monkeypatch):
    # Legacy lowercased uc... in blocklist must block canonical mixed-case UC...
    _patch_youtube_cfg(
        monkeypatch,
        channel_blocklist=["ucmixedblock123456789012"],
        channel_allowlist=[],
    )
    r_blk = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(
            video_id="uc_case_blk_1",
            channel_id="UCMixedBlock123456789012",
        ),
    )
    assert r_blk.status_code == 200
    assert r_blk.json()["accepted"] is False
    assert r_blk.json()["reason"] == "channel_blocked"

    # Legacy lowercased uc... in allowlist must allow canonical mixed-case UC...
    _patch_youtube_cfg(
        monkeypatch,
        channel_blocklist=[],
        channel_allowlist=["ucmixedallow123456789012"],
    )
    r_allow = client.post(
        "/api/webhooks/youtube",
        json=_watch_payload(
            video_id="uc_case_allow_1",
            channel_id="UCMixedAllow123456789012",
        ),
    )
    assert r_allow.status_code == 201
    assert r_allow.json()["accepted"] is True

