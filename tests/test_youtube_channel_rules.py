"""Tests for #Y3: server-synced YouTube channel trust/block rules, protected auth boundaries,
extension-config merge, /queue human channel names + Block/Trust buttons, and /settings editor."""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.deps import UiBasicAuthMiddleware
from app.api.routes import router as main_router
from app.api.youtube_rules import (
    YOUTUBE_RULES_STATE_KEY,
    get_merged_youtube_rules,
    router as youtube_rules_router,
)
from app.core.config import get_settings, reload_settings
from app.db.models import LogEntry, TadokuMode, TadokuStatus
from app.db.session import get_engine
from app.sheets.state import get_state, is_sheets_dirty


def _open_db():
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)()


def _node_bin() -> str:
    local_node = Path("/Users/lucid/.local/node/bin/node")
    if local_node.exists():
        return str(local_node)
    found = shutil.which("node")
    assert found, "node binary is required for JS verification tests"
    return found


@pytest.fixture()
def yt_rules_client(client):
    """Isolated FastAPI app mounting youtube_rules_router + main_router at /api on conftest DB."""
    test_app = FastAPI()
    test_app.include_router(youtube_rules_router, prefix="/api")
    test_app.include_router(main_router, prefix="/api")
    with TestClient(test_app) as tc:
        yield tc


def _seed_yt_log(
    db,
    *,
    video_id: str,
    title: str,
    series_key: str,
    status: str = TadokuStatus.PENDING.value,
    mode: str = TadokuMode.PENDING.value,
    language: str = "ja",
    source: str = "youtube",
    content_type: str = "youtube",
) -> LogEntry:
    entry = LogEntry(
        content_type=content_type,
        title=title,
        series_key=series_key,
        source=source,
        source_ref=video_id,
        amount=12.0,
        unit="minutes",
        language=language,
        activity="listening",
        tadoku_mode=mode,
        tadoku_status=status,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


# ---------------------------------------------------------------------------
# 1. Merge & YAML tombstone / unblock semantics + PUT validation
# ---------------------------------------------------------------------------


def test_merged_rules_yaml_defaults_and_clean_yaml_unblock(yt_rules_client):
    settings = get_settings()
    settings.yaml_config.youtube.channel_blocklist = ["UCyamlBlocked1", "UCyamlBlocked2"]
    settings.yaml_config.youtube.channel_allowlist = ["UCyamlAllow1"]
    settings.yaml_config.youtube.viewer_allowlist = ["@yamlviewer"]
    settings.yaml_config.youtube.tadoku_default = "pending"

    r0 = yt_rules_client.get("/api/settings/youtube-rules")
    assert r0.status_code == 200
    d0 = r0.json()
    assert d0["channel_blocklist"] == ["UCyamlBlocked1", "UCyamlBlocked2"]
    assert d0["channel_allowlist"] == ["UCyamlAllow1"]
    assert d0["viewer_allowlist"] == ["@yamlviewer"]
    assert d0["tadoku_default"] == "pending"
    assert d0["tadoku_default_override"] == ""
    assert d0["require_japanese"] is False
    assert d0["skip_music"] is False
    assert d0["history_manual_auto_ready"] is True
    assert d0["yaml_defaults"]["channel_blocklist"] == ["UCyamlBlocked1", "UCyamlBlocked2"]

    # Unblocking a YAML-blocked channel via action="clear" must remove it cleanly!
    r_clear = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": "UCyamlBlocked1", "action": "clear"},
    )
    assert r_clear.status_code == 200
    assert r_clear.json()["rules"]["channel_blocklist"] == ["UCyamlBlocked2"]

    # Trusting a YAML-blocked channel removes it from blocklist and adds to trusted_channels
    r_trust = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={
            "channel_id": "UCyamlBlocked2",
            "channel_title": "Comprehensible Japanese",
            "action": "trust",
        },
    )
    assert r_trust.status_code == 200
    rules_after_trust = r_trust.json()["rules"]
    assert rules_after_trust["channel_blocklist"] == []
    assert rules_after_trust["trusted_channels"] == [
        {"channel_id": "UCyamlBlocked2", "title": "Comprehensible Japanese"}
    ]

    # Newly added YAML items not tombstoned still merge in automatically
    settings.yaml_config.youtube.channel_blocklist.append("UCyamlBrandNew")
    r_new_yaml = yt_rules_client.get("/api/settings/youtube-rules")
    assert r_new_yaml.status_code == 200
    assert r_new_yaml.json()["channel_blocklist"] == ["UCyamlBrandNew"]

    # Re-blocking a previously unblocked YAML channel removes its tombstone
    r_reblock = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": "UCyamlBlocked1", "channel_title": "Noisy Ch", "action": "block"},
    )
    assert r_reblock.status_code == 200
    assert "UCyamlBlocked1" in r_reblock.json()["rules"]["channel_blocklist"]
    assert r_reblock.json()["rules"]["channel_labels"]["UCyamlBlocked1"] == "Noisy Ch"


def test_put_youtube_rules_persistence_and_validation(yt_rules_client):
    # Invalid tadoku_default -> 400
    r_bad_td = yt_rules_client.put(
        "/api/settings/youtube-rules", json={"tadoku_default": "invalid_mode"}
    )
    assert r_bad_td.status_code == 400

    # Video pseudo-ID rejected -> 400
    r_bad_vid = yt_rules_client.put(
        "/api/settings/youtube-rules",
        json={"channel_blocklist": ["yt:video:dQw4w9WgXcQ"]},
    )
    assert r_bad_vid.status_code == 400

    # Valid save
    r_ok = yt_rules_client.put(
        "/api/settings/youtube-rules",
        json={
            "channel_allowlist": ["yt:UCallow1", "ucallow1"],
            "channel_blocklist": ["UCblock1"],
            "trusted_channels": [
                {"channel_id": "yt:UCtrust1", "title": "Dogen"},
                {"channel_id": "UCblock1", "title": "Should Be Stripped By Block"},
            ],
            "channel_labels": {"UCblock1": "English Clickbait"},
            "viewer_allowlist": ["@jpviewer", "@JPVIEWER"],
            "tadoku_default": "auto",
            "require_japanese": True,
            "skip_music": True,
            "history_manual_auto_ready": False,
        },
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["channel_allowlist"] == ["UCallow1"]
    assert body["channel_blocklist"] == ["UCblock1"]
    # Blocklist takes precedence defensively over trusted_channels
    assert body["trusted_channels"] == [{"channel_id": "UCtrust1", "title": "Dogen"}]
    assert body["channel_labels"]["UCblock1"] == "English Clickbait"
    assert body["channel_labels"]["UCtrust1"] == "Dogen"
    assert body["viewer_allowlist"] == ["@jpviewer"]
    assert body["tadoku_default"] == "auto"
    assert body["tadoku_default_override"] == "auto"
    assert body["require_japanese"] is True
    assert body["skip_music"] is True
    assert body["history_manual_auto_ready"] is False

    # Persisted under SheetSyncState key "youtube:rules"
    db = _open_db()
    try:
        raw = get_state(db, YOUTUBE_RULES_STATE_KEY)
        assert raw
        stored = json.loads(raw)
        assert stored["require_japanese"] is True
        assert stored["skip_music"] is True
        assert stored["history_manual_auto_ready"] is False
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 2. Block with skip_pending + Trust/Allow/Clear actions + Extension Config
# ---------------------------------------------------------------------------


def test_block_channel_skips_matching_pending_and_ready_logs_case_insensitive(yt_rules_client):
    db = _open_db()
    try:
        p1 = _seed_yt_log(
            db,
            video_id="v1",
            title="Noisy Ep 1 — Noisy Channel",
            series_key="yt:UCnoisy123",
            status=TadokuStatus.PENDING.value,
        )
        p2 = _seed_yt_log(
            db,
            video_id="v2",
            title="Noisy Ep 2 — Noisy Channel",
            series_key="yt:ucnoisy123",  # case variant
            status=TadokuStatus.READY.value,
            mode=TadokuMode.AUTO.value,
        )
        pushed_same = _seed_yt_log(
            db,
            video_id="v3",
            title="Old Pushed — Noisy Channel",
            series_key="yt:UCnoisy123",
            status=TadokuStatus.PUSHED.value,
            mode=TadokuMode.AUTO.value,
        )
        other_ch = _seed_yt_log(
            db,
            video_id="v4",
            title="Good JP Video — Good JP",
            series_key="yt:UCgoodJP999",
            status=TadokuStatus.PENDING.value,
        )
        p1_id, p2_id, pushed_id, other_id = p1.id, p2.id, pushed_same.id, other_ch.id
    finally:
        db.close()

    # First trust the channel, then block it to verify mutual exclusion
    r_tr = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": "UCnoisy123", "channel_title": "Noisy Channel", "action": "trust"},
    )
    assert r_tr.status_code == 200
    assert len(r_tr.json()["rules"]["trusted_channels"]) == 1

    r_blk = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={
            "channel_id": "UCnoisy123",
            "channel_title": "Noisy Channel",
            "action": "block",
            "skip_pending": True,
        },
    )
    assert r_blk.status_code == 200
    res = r_blk.json()
    assert res["ok"] is True
    assert res["skipped_count"] == 2
    assert res["rules"]["channel_blocklist"] == ["UCnoisy123"]
    assert res["rules"]["trusted_channels"] == []
    assert res["rules"]["channel_labels"]["UCnoisy123"] == "Noisy Channel"

    db = _open_db()
    try:
        assert is_sheets_dirty(db) is True
        r1 = db.get(LogEntry, p1_id)
        r2 = db.get(LogEntry, p2_id)
        rp = db.get(LogEntry, pushed_id)
        ro = db.get(LogEntry, other_id)
        assert r1.tadoku_status == "skipped" and r1.tadoku_mode == "never"
        assert r2.tadoku_status == "skipped" and r2.tadoku_mode == "never"
        assert rp.tadoku_status == "pushed"  # already pushed untouched
        assert ro.tadoku_status == "pending"  # other channel untouched
    finally:
        db.close()

    # Immediately reflected in GET /api/youtube/extension-config
    ext_cfg = yt_rules_client.get("/api/youtube/extension-config")
    assert ext_cfg.status_code == 200
    cfg = ext_cfg.json()
    assert "UCnoisy123" in cfg["channel_blocklist"]
    assert cfg["trusted_channels"] == []
    # Backwards-compatible fields intact
    assert "completion_threshold" in cfg
    assert "min_watched_seconds" in cfg
    assert "tadoku_default" in cfg
    assert "require_japanese" in cfg
    assert "skip_music" in cfg
    assert "history_manual_auto_ready" in cfg


def test_channel_rule_rejects_video_pseudo_ids(yt_rules_client):
    for bad in ("yt:video:abc123", "video:abc123", "   "):
        r = yt_rules_client.post(
            "/api/settings/youtube-channel-rule",
            json={"channel_id": bad, "action": "block", "skip_pending": True},
        )
        assert r.status_code in (400, 422)


# ---------------------------------------------------------------------------
# 3. Learned JP channels calculation
# ---------------------------------------------------------------------------


def test_learned_jp_channels_derivation_and_blocklist_exclusion(yt_rules_client):
    db = _open_db()
    try:
        # Eligible: 2 pushed JP logs with UC... series_key
        _seed_yt_log(
            db,
            video_id="jp1",
            title="Ep 1 — Comprehensible Japanese",
            series_key="yt:UClearnedJP001",
            status=TadokuStatus.PUSHED.value,
            language="ja",
        )
        _seed_yt_log(
            db,
            video_id="jp2",
            title="Ep 2 — Comprehensible Japanese",
            series_key="yt:UClearnedJP001",
            status=TadokuStatus.PUSHED.value,
            language="ja",
        )
        # Ineligible: only 1 pushed JP log
        _seed_yt_log(
            db,
            video_id="jp_one",
            title="Single — One Off JP",
            series_key="yt:UConeOffJP002",
            status=TadokuStatus.PUSHED.value,
            language="ja",
        )
        # Ineligible: 2 pending (not pushed)
        _seed_yt_log(
            db,
            video_id="jp_pend1",
            title="Pend 1 — Pending Ch",
            series_key="yt:UCpendingCh003",
            status=TadokuStatus.PENDING.value,
            language="ja",
        )
        _seed_yt_log(
            db,
            video_id="jp_pend2",
            title="Pend 2 — Pending Ch",
            series_key="yt:UCpendingCh003",
            status=TadokuStatus.PENDING.value,
            language="ja",
        )
        # Ineligible: 2 pushed English logs
        _seed_yt_log(
            db,
            video_id="en1",
            title="EN 1 — English Ch",
            series_key="yt:UCenglishCh004",
            status=TadokuStatus.PUSHED.value,
            language="en",
        )
        _seed_yt_log(
            db,
            video_id="en2",
            title="EN 2 — English Ch",
            series_key="yt:UCenglishCh004",
            status=TadokuStatus.PUSHED.value,
            language="en",
        )
        # Ineligible: non-UC series_key (video pseudo-id & @handle)
        _seed_yt_log(
            db,
            video_id="vid_pseudo1",
            title="Pseudo 1",
            series_key="yt:video:vid_pseudo1",
            status=TadokuStatus.PUSHED.value,
            language="ja",
        )
        _seed_yt_log(
            db,
            video_id="handle1",
            title="Handle 1 — Handle Ch",
            series_key="yt:@handlech",
            status=TadokuStatus.PUSHED.value,
            language="ja",
        )
        _seed_yt_log(
            db,
            video_id="handle2",
            title="Handle 2 — Handle Ch",
            series_key="yt:@handlech",
            status=TadokuStatus.PUSHED.value,
            language="ja",
        )
    finally:
        db.close()

    r = yt_rules_client.get("/api/settings/youtube-rules")
    assert r.status_code == 200
    body = r.json()
    assert body["learned_jp_channels"] == ["UClearnedJP001"]
    assert body["learned_jp_channel_details"] == [
        {
            "channel_id": "UClearnedJP001",
            "title": "Comprehensible Japanese",
            "pushed_count": 2,
        }
    ]

    # Extension config also exposes learned_jp_channels
    ext = yt_rules_client.get("/api/youtube/extension-config").json()
    assert ext["learned_jp_channels"] == ["UClearnedJP001"]

    # Blocking the learned channel immediately removes it from learned_jp_channels
    r_blk = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": "UClearnedJP001", "action": "block"},
    )
    assert r_blk.status_code == 200
    assert r_blk.json()["rules"]["learned_jp_channels"] == []

    db = _open_db()
    try:
        merged = get_merged_youtube_rules(db)
        assert merged["learned_jp_channels"] == []
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 4. Security / Auth Boundary Tests (Basic Auth + X-Webhook-Secret)
# ---------------------------------------------------------------------------


def test_auth_boundaries_basic_auth_and_webhook_secret(client, monkeypatch):
    monkeypatch.setenv("UI_PASSWORD", "yt-rules-pw")
    monkeypatch.setenv("UI_USERNAME", "admin")
    monkeypatch.setenv("WEBHOOK_SECRET", "ext-secret-99")
    settings = reload_settings()
    settings.ui_password = "yt-rules-pw"
    settings.ui_username = "admin"
    settings.webhook_secret = "ext-secret-99"

    authed_app = FastAPI()
    authed_app.add_middleware(UiBasicAuthMiddleware)
    authed_app.include_router(youtube_rules_router, prefix="/api")
    authed_app.include_router(main_router, prefix="/api")

    token = base64.b64encode(b"admin:yt-rules-pw").decode("ascii")
    basic_hdrs = {"Authorization": f"Basic {token}"}
    webhook_hdrs = {"X-Webhook-Secret": "ext-secret-99"}

    with TestClient(authed_app) as c:
        # /api/settings/* MUST return 401 without Basic Auth
        assert c.get("/api/settings/youtube-rules").status_code == 401
        assert (
            c.put("/api/settings/youtube-rules", json={"require_japanese": True}).status_code
            == 401
        )
        assert (
            c.post(
                "/api/settings/youtube-channel-rule",
                json={"channel_id": "UCauth1", "action": "block"},
            ).status_code
            == 401
        )

        # /api/settings/* MUST return 200 with valid Basic Auth
        assert c.get("/api/settings/youtube-rules", headers=basic_hdrs).status_code == 200
        assert (
            c.put(
                "/api/settings/youtube-rules",
                json={"require_japanese": True},
                headers=basic_hdrs,
            ).status_code
            == 200
        )
        assert (
            c.post(
                "/api/settings/youtube-channel-rule",
                json={"channel_id": "UCauth1", "action": "trust", "channel_title": "Auth JP"},
                headers=basic_hdrs,
            ).status_code
            == 200
        )

        # /api/webhooks/youtube-channel-rule MUST enforce X-Webhook-Secret (exempt from Basic Auth)
        assert (
            c.post(
                "/api/webhooks/youtube-channel-rule",
                json={"channel_id": "UCextBlock", "action": "block"},
            ).status_code
            == 401
        )
        assert (
            c.post(
                "/api/webhooks/youtube-channel-rule",
                json={"channel_id": "UCextBlock", "action": "block"},
                headers={"X-Webhook-Secret": "wrong-secret"},
            ).status_code
            == 401
        )
        r_wh = c.post(
            "/api/webhooks/youtube-channel-rule",
            json={
                "channel_id": "UCextBlock",
                "channel_title": "Blocked From Ext",
                "action": "block",
                "skip_pending": True,
            },
            headers=webhook_hdrs,
        )
        assert r_wh.status_code == 200
        assert "UCextBlock" in r_wh.json()["rules"]["channel_blocklist"]

        # /api/youtube/extension-config requires X-Webhook-Secret (exempt from Basic Auth)
        assert c.get("/api/youtube/extension-config").status_code == 401
        r_ext = c.get("/api/youtube/extension-config", headers=webhook_hdrs)
        assert r_ext.status_code == 200
        ext_data = r_ext.json()
        assert "UCextBlock" in ext_data["channel_blocklist"]
        assert ext_data["trusted_channels"] == [
            {"channel_id": "UCauth1", "title": "Auth JP"}
        ]
        assert ext_data["require_japanese"] is True


# ---------------------------------------------------------------------------
# 5. /settings HTML & /queue JS behavior checks
# ---------------------------------------------------------------------------


def test_settings_page_contains_youtube_rules_card_and_preserves_existing_cards(client):
    from app.web.settings_ui import SETTINGS_BODY, SETTINGS_JS

    html = client.get("/settings").text
    assert "YouTube Filters &amp; Channel Rules" in html
    assert 'id="yt-rules-form"' in html
    assert 'id="yt-trusted-list"' in html
    assert 'id="yt-blocked-list"' in html
    assert 'id="yt-allow-list"' in html
    assert 'id="yt-learned-list"' in html
    # Settings card itself stays independent of #Y4 (global Quick Log modal is rendered in layout)
    assert "/api/webhooks/youtube-url" not in SETTINGS_BODY
    assert "/api/webhooks/youtube-url" not in SETTINGS_JS
    # All existing cards preserved
    assert "Operational Health &amp; Manual Sync Hub" in html
    assert 'id="runtime-settings-form"' in html
    assert 'id="alerts-settings-form"' in html
    assert 'id="ai-settings-form"' in html


def test_queue_js_youtube_channel_name_and_button_guards():
    """Verify QUEUE_JS human channel parsing and strict omission of buttons on yt:video:/empty keys."""
    from app.web.queue_ui import QUEUE_JS
    from app.web.settings_ui import SETTINGS_JS

    node = _node_bin()

    # Syntax check both QUEUE_JS and SETTINGS_JS via node --check
    for label, js_code in (("QUEUE_JS", QUEUE_JS), ("SETTINGS_JS", SETTINGS_JS)):
        proc = subprocess.run(
            [node, "--check"],
            input=js_code,
            text=True,
            capture_output=True,
            check=False,
        )
        assert proc.returncode == 0, f"{label} syntax error:\n{proc.stderr}"

    # Behavioral check on extracted YouTube channel helpers from QUEUE_JS
    script = r"""
const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');

const queueJs = fs.readFileSync(process.argv[1], 'utf8');
const fnStart = queueJs.indexOf('function escapeHtml(');
assert(fnStart >= 0, 'escapeHtml not found');
const ctx = { Set };
vm.createContext(ctx);
// Load escapeHtml and our YouTube channel helpers
const escapeEnd = queueJs.indexOf('\nfunction epLabel(', fnStart);
vm.runInContext(queueJs.slice(fnStart, escapeEnd), ctx);

const ytHelperStart = queueJs.indexOf('const _ytTrustedSessionChannels=');
const ytHelperEnd = queueJs.indexOf('\nasync function ytChannelRuleAction(', ytHelperStart);
assert(ytHelperStart >= 0 && ytHelperEnd > ytHelperStart, 'YT helpers not found');
vm.runInContext(queueJs.slice(ytHelperStart, ytHelperEnd), ctx);

// 1. Human channel name parsed from " — <Channel>" suffix
const normalRow = {
  title: 'Beginner Story — Comprehensible Japanese',
  series_key: 'yt:UCabc1234567890',
};
assert.equal(ctx.ytChannelId(normalRow), 'UCabc1234567890');
assert.equal(ctx.ytParsedChannelTitle(normalRow), 'Comprehensible Japanese');
assert.equal(ctx.ytChannelName(normalRow), 'Comprehensible Japanese');
const htmlNormal = ctx.ytChannelCellHtml(normalRow);
assert.match(htmlNormal, /Comprehensible Japanese/);
assert.match(htmlNormal, /Block ch/);
assert.match(htmlNormal, /Trust ch/);
assert.match(htmlNormal, /data-channel-id="UCabc1234567890"/);

// 2. Multiple " — " in video title takes trailing channel name
const multiDash = {
  title: 'Part 1 — Tokyo Trip — Dogen',
  series_key: 'yt:UCdogen123',
};
assert.equal(ctx.ytChannelName(multiDash), 'Dogen');

// 3. No " — " suffix falls back to stripped series_key (not CatalogItem.display_title)
const noSuffix = {
  title: 'Standalone Video Title',
  series_key: 'yt:UCfallback999',
};
assert.equal(ctx.ytChannelName(noSuffix), 'UCfallback999');
assert.equal(ctx.ytParsedChannelTitle(noSuffix), '');
const htmlNoSuffix = ctx.ytChannelCellHtml(noSuffix);
assert.match(htmlNoSuffix, /Block ch/);
assert.match(htmlNoSuffix, /data-channel-title=""/);

// 4. Legacy yt:video:... MUST strictly omit both Block ch and Trust ch buttons
const videoKeyRow = {
  title: 'Legacy Video — Some Channel',
  series_key: 'yt:video:dQw4w9WgXcQ',
};
assert.equal(ctx.ytChannelId(videoKeyRow), '');
assert.equal(ctx.ytChannelName(videoKeyRow), 'Some Channel');
const htmlVideoKey = ctx.ytChannelCellHtml(videoKeyRow);
assert.match(htmlVideoKey, /Some Channel/);
assert.doesNotMatch(htmlVideoKey, /Block ch/);
assert.doesNotMatch(htmlVideoKey, /Trust ch/);

// 5. Empty series_key MUST strictly omit both Block ch and Trust ch buttons
const emptyKeyRow = { title: 'Orphan Video', series_key: '' };
assert.equal(ctx.ytChannelId(emptyKeyRow), '');
assert.equal(ctx.ytChannelName(emptyKeyRow), '—');
const htmlEmpty = ctx.ytChannelCellHtml(emptyKeyRow);
assert.doesNotMatch(htmlEmpty, /Block ch/);
assert.doesNotMatch(htmlEmpty, /Trust ch/);

console.log('QUEUE_JS YouTube channel helpers verified');
"""
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp_q:
        tmp_q.write(QUEUE_JS)
        q_path = tmp_q.name
    try:
        proc = subprocess.run(
            [node, "-e", script, q_path],
            text=True,
            capture_output=True,
            check=False,
        )
        assert proc.returncode == 0, f"QUEUE_JS behavior check failed:\n{proc.stdout}\n{proc.stderr}"
    finally:
        Path(q_path).unlink(missing_ok=True)


def test_real_youtube_webhook_preserves_uc_case_populates_learned_and_skips_failed(client):
    """End-to-end: POST /api/webhooks/youtube preserves exact yt:UC... case,
    populates learned_jp_channels (alongside legacy lowercased yt:uc... rows),
    and Block ch skips PENDING, READY, and FAILED rows."""
    from app.db.models import LogEntry, TadokuStatus
    from app.db.session import get_db

    cid = "UCAbCdEfGhIjKlMnOpQr-99"  # mixed-case + trailing -NN (must NOT be truncated!)
    for idx in (1, 2):
        r = client.post(
            "/api/webhooks/youtube",
            json={
                "video_id": f"e2e_vid_{idx}",
                "title": f"日本語雑談 #{idx}",
                "channel_id": cid,
                "channel_title": "MixedCase JP",
                "duration_seconds": 1200,
                "watched_seconds": 1150,
                "ratio": 0.96,
            },
        )
        assert r.status_code == 201
        body = r.json()
        assert body["accepted"] is True
        assert body["log_id"] is not None

    # Verify exact mixed-case yt:UC... persisted in SQLite, mark both pushed,
    # seed 2 legacy lowercased yt:uc... pushed rows + 1 FAILED row on another channel
    db = next(get_db())
    try:
        saved_rows = db.query(LogEntry).filter(LogEntry.series_key == f"yt:{cid}").all()
        assert len(saved_rows) == 2
        for row in saved_rows:
            row.tadoku_status = TadokuStatus.PUSHED.value
        for idx in (1, 2):
            db.add(
                LogEntry(
                    content_type="youtube",
                    title=f"Legacy Ep {idx} — Legacy JP",
                    source="youtube",
                    source_ref=f"leg_vid_{idx}",
                    series_key="yt:uclegacy0000000000000001",
                    amount=15.0,
                    unit="minutes",
                    activity="listening",
                    language="ja",
                    tadoku_mode="auto",
                    tadoku_status=TadokuStatus.PUSHED.value,
                )
            )
        db.add(
            LogEntry(
                content_type="youtube",
                title="Failed Row — Noisy",
                source="youtube",
                source_ref="fail_vid_1",
                series_key="yt:UCNoisyChannel0000000001",
                amount=10.0,
                unit="minutes",
                activity="listening",
                language="ja",
                tadoku_mode="pending",
                tadoku_status=TadokuStatus.FAILED.value,
            )
        )
        db.commit()
    finally:
        db.close()

    ext_cfg = client.get("/api/youtube/extension-config").json()
    learned_ids = set(ext_cfg["learned_jp_channels"])
    assert cid in learned_ids
    assert "uclegacy0000000000000001" in learned_ids

    # Block noisy channel -> also skips FAILED row
    r_blk = client.post(
        "/api/settings/youtube-channel-rule",
        json={
            "channel_id": "UCNoisyChannel0000000001",
            "action": "block",
            "skip_pending": True,
        },
    )
    assert r_blk.status_code == 200
    blk_json = r_blk.json()
    assert blk_json["skipped_count"] == 1
    assert len(blk_json["skipped_log_ids"]) == 1
    assert blk_json["skipped_entries"] == [
        {
            "id": blk_json["skipped_log_ids"][0],
            "tadoku_status": "failed",
            "tadoku_mode": "pending",
        }
    ]
    assert blk_json["previous_state"] == {
        "trusted": False,
        "allowlisted": False,
        "blocked": False,
        "label": "",
    }


def test_block_channel_returns_previous_state_and_all_skipped_entries_beyond_200_and_undo_restores_rules(
    yt_rules_client,
):
    """POST /api/settings/youtube-channel-rule returns accurate previous_state, skipped_log_ids,
    and skipped_entries across >200 rows (pending/ready/failed), and unblock/trust/allow undo
    preserves prior rules cleanly."""
    cid = "UCBulkUndoChannel000001"
    db = _open_db()
    expected_entries: list[dict] = []
    try:
        # Seed 205 open logs across pending/ready/failed (> 200 UI page cap!) + 1 pushed (untouched)
        rows = []
        for idx in range(205):
            if idx % 3 == 0:
                st, mode = TadokuStatus.PENDING.value, TadokuMode.PENDING.value
            elif idx % 3 == 1:
                st, mode = TadokuStatus.READY.value, TadokuMode.AUTO.value
            else:
                st, mode = TadokuStatus.FAILED.value, TadokuMode.AUTO.value
            row = LogEntry(
                content_type="youtube",
                title=f"Bulk Ep {idx + 1} — Bulk JP Channel",
                series_key=f"yt:{cid}",
                source="youtube",
                source_ref=f"bulk_vid_{idx}",
                amount=12.0,
                unit="minutes",
                language="ja",
                activity="listening",
                tadoku_mode=mode,
                tadoku_status=st,
            )
            db.add(row)
            rows.append((row, st, mode))
        pushed_row = LogEntry(
            content_type="youtube",
            title="Already Pushed — Bulk JP Channel",
            series_key=f"yt:{cid}",
            source="youtube",
            source_ref="bulk_vid_pushed",
            amount=12.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode=TadokuMode.AUTO.value,
            tadoku_status=TadokuStatus.PUSHED.value,
        )
        db.add(pushed_row)
        db.commit()
        for row, st, mode in rows:
            expected_entries.append(
                {"id": int(row.id), "tadoku_status": st, "tadoku_mode": mode}
            )
        pushed_id = pushed_row.id
    finally:
        db.close()

    # Pre-seed BOTH trusted and allowlisted state for cid, plus a separate trusted channel
    r_other = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": "UCKeepMeTrusted000001", "channel_title": "Keep JP", "action": "trust"},
    )
    assert r_other.status_code == 200
    r_tr = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": cid, "channel_title": "Bulk JP Channel", "action": "trust"},
    )
    assert r_tr.status_code == 200
    r_al = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": cid, "channel_title": "Bulk JP Channel", "action": "allow"},
    )
    assert r_al.status_code == 200

    # Block with skip_pending=True -> must report exact previous_state and ALL 205 skipped entries
    r_blk = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={
            "channel_id": cid,
            "channel_title": "Bulk JP Channel",
            "action": "block",
            "skip_pending": True,
        },
    )
    assert r_blk.status_code == 200
    body = r_blk.json()
    assert body["ok"] is True
    assert body["skipped_count"] == 205
    assert body["previous_state"] == {
        "trusted": True,
        "allowlisted": True,
        "blocked": False,
        "label": "Bulk JP Channel",
    }
    assert len(body["skipped_log_ids"]) == 205
    assert body["skipped_log_ids"] == [e["id"] for e in expected_entries]
    assert body["skipped_entries"] == expected_entries
    assert cid in body["rules"]["channel_blocklist"]
    assert all(tc["channel_id"] != cid for tc in body["rules"]["trusted_channels"])
    assert cid not in body["rules"]["channel_allowlist"]

    # Pushed row stays pushed
    db = _open_db()
    try:
        assert db.get(LogEntry, pushed_id).tadoku_status == TadokuStatus.PUSHED.value
    finally:
        db.close()

    # Undo: restore prior trust + allow rules (removes from blocklist, keeps other channels intact)
    r_undo_trust = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={
            "channel_id": cid,
            "channel_title": body["previous_state"]["label"],
            "action": "trust",
            "skip_pending": False,
        },
    )
    assert r_undo_trust.status_code == 200
    r_undo_allow = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={
            "channel_id": cid,
            "channel_title": body["previous_state"]["label"],
            "action": "allow",
            "skip_pending": False,
        },
    )
    assert r_undo_allow.status_code == 200
    restored_rules = r_undo_allow.json()["rules"]
    assert cid not in restored_rules["channel_blocklist"]
    assert cid in restored_rules["channel_allowlist"]
    trusted_map = {tc["channel_id"]: tc["title"] for tc in restored_rules["trusted_channels"]}
    assert trusted_map[cid] == "Bulk JP Channel"
    assert trusted_map["UCKeepMeTrusted000001"] == "Keep JP"


def test_unblock_channel_preserves_other_rules_and_handles_yaml_blocklist(yt_rules_client):
    """action='unblock' removes from DB & YAML blocklist without deleting trusted/allowlist rules."""
    settings = get_settings()
    settings.yaml_config.youtube.channel_blocklist = ["UCyamlBlkUndo1"]
    settings.yaml_config.youtube.channel_allowlist = ["UCyamlAllowKeep1"]

    # Trust a channel and block a plain channel
    r_tr = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": "UCtrustedKeep1", "channel_title": "Trusted JP", "action": "trust"},
    )
    assert r_tr.status_code == 200
    r_blk = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": "UCplainBlocked1", "channel_title": "Plain Ch", "action": "block"},
    )
    assert r_blk.status_code == 200
    assert r_blk.json()["previous_state"] == {
        "trusted": False,
        "allowlisted": False,
        "blocked": False,
        "label": "",
    }
    assert "UCplainBlocked1" in r_blk.json()["rules"]["channel_blocklist"]

    # Unblock DB-blocked channel -> removed from blocklist; trusted/allowlist & label preserved
    r_unblk = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": "UCplainBlocked1", "action": "unblock"},
    )
    assert r_unblk.status_code == 200
    res_unblk = r_unblk.json()
    assert res_unblk["previous_state"]["blocked"] is True
    assert "UCplainBlocked1" not in res_unblk["rules"]["channel_blocklist"]
    assert "UCyamlBlkUndo1" in res_unblk["rules"]["channel_blocklist"]
    assert res_unblk["rules"]["channel_allowlist"] == ["UCyamlAllowKeep1"]
    assert res_unblk["rules"]["trusted_channels"] == [
        {"channel_id": "UCtrustedKeep1", "title": "Trusted JP"}
    ]
    assert res_unblk["rules"]["channel_labels"]["UCplainBlocked1"] == "Plain Ch"

    # Unblock YAML-blocked channel -> tombstoned cleanly without wiping allowlist/trusted
    r_unblk_yaml = yt_rules_client.post(
        "/api/settings/youtube-channel-rule",
        json={"channel_id": "UCyamlBlkUndo1", "action": "unblock"},
    )
    assert r_unblk_yaml.status_code == 200
    rules_after = r_unblk_yaml.json()["rules"]
    assert rules_after["channel_blocklist"] == []
    assert rules_after["channel_allowlist"] == ["UCyamlAllowKeep1"]
    assert rules_after["trusted_channels"] == [
        {"channel_id": "UCtrustedKeep1", "title": "Trusted JP"}
    ]


