"""Tests for #Y2: auto-forwarded watch history ingest (progress_unknown, user_reviewed,
trusted_auto), merged DB+YAML YouTube rules enforcement in ingest, and /queue
progress=unknown triage guards."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
from sqlalchemy.orm import sessionmaker

from app.api.youtube_rules import YOUTUBE_RULES_STATE_KEY
from app.core.config import get_settings
from app.db.models import CatalogItem, LogEntry
from app.db.session import get_engine
from app.sheets.state import set_state


def _open_db():
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)()


def _node_bin() -> str:
    local_node = Path("/Users/lucid/.local/node/bin/node")
    if local_node.exists():
        return str(local_node)
    found = shutil.which("node")
    assert found, "node binary is required for JS verification tests"
    return found


def _set_db_rules(**rules) -> None:
    db = _open_db()
    try:
        set_state(db, YOUTUBE_RULES_STATE_KEY, json.dumps(rules))
    finally:
        db.close()


def _log(log_id: int) -> LogEntry:
    db = _open_db()
    try:
        entry = db.get(LogEntry, log_id)
        db.expunge(entry)
        return entry
    finally:
        db.close()


def _payload(**overrides):
    base = {
        "video_id": "afvid000001",
        "title": "日本語の雑談",
        "channel_id": "UCautoForward0000000001",
        "channel_title": "JP Channel",
        "duration_seconds": 1200,
        "watched_seconds": 1140,
        "ratio": 0.95,
        "import_source": "history_autoscan",
        "detected_language": "ja",
        "language_confidence": "high",
    }
    base.update(overrides)
    return base


def _post(client, **overrides):
    return client.post("/api/webhooks/youtube", json=_payload(**overrides))


# ---------------------------------------------------------------------------
# progress_unknown (mobile / TV history)
# ---------------------------------------------------------------------------


def test_progress_unknown_autoscan_lands_pending_with_null_ratio_and_notes(client):
    r = _post(
        client,
        video_id="pu_ok_00001",
        watched_seconds=0,
        ratio=None,
        progress_unknown=True,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["accepted"] is True
    assert body["log"]["watch_ratio"] is None
    assert body["log"]["tadoku_mode"] == "pending"
    entry = _log(body["log_id"])
    assert "progress=unknown" in entry.notes
    assert "mobile_history" in entry.notes
    assert "import=history_autoscan" in entry.notes
    assert entry.watch_ratio is None
    assert entry.amount == 20.0


def test_progress_unknown_still_enforces_min_duration_and_filters(client):
    short = _post(
        client,
        video_id="pu_short_01",
        duration_seconds=120,
        watched_seconds=0,
        ratio=None,
        progress_unknown=True,
    )
    assert short.status_code == 200
    assert short.json()["accepted"] is False
    assert short.json()["reason"].startswith("below_min_watched")

    _set_db_rules(channel_blocklist=["UCblockedViaDb000000001"])
    blocked = _post(
        client,
        video_id="pu_block_01",
        channel_id="UCblockedViaDb000000001",
        watched_seconds=0,
        ratio=None,
        progress_unknown=True,
    )
    assert blocked.json()["accepted"] is False
    assert blocked.json()["reason"] == "channel_blocked"


def test_progress_unknown_only_honored_for_history_autoscan(client):
    r = _post(
        client,
        video_id="pu_wrongsrc",
        import_source="history",
        watched_seconds=0,
        ratio=0.0,
        progress_unknown=True,
    )
    assert r.status_code == 200
    assert r.json()["accepted"] is False
    assert r.json()["reason"].startswith("below_threshold")

    live = _post(
        client,
        video_id="pu_live_src",
        import_source=None,
        watched_seconds=0,
        ratio=0.0,
        progress_unknown=True,
    )
    assert live.json()["accepted"] is False
    assert live.json()["reason"].startswith("below_threshold")


def test_progress_unknown_pending_even_with_trusted_auto(client):
    _set_db_rules(trusted_channels=[{"channel_id": "UCtrustedAuto0000000001", "title": "T"}])
    r = _post(
        client,
        video_id="pu_trusted1",
        channel_id="UCtrustedAuto0000000001",
        watched_seconds=0,
        ratio=None,
        progress_unknown=True,
        trusted_auto=True,
    )
    assert r.status_code == 201
    assert r.json()["log"]["tadoku_mode"] == "pending"


def test_progress_unknown_respects_catalog_never(client):
    cid = "UCneverCatalog000000001"
    db = _open_db()
    try:
        db.add(
            CatalogItem(
                series_key=f"yt:{cid}",
                display_title="Never channel",
                content_type="youtube",
                tadoku_override="never",
            )
        )
        db.commit()
    finally:
        db.close()
    r = _post(
        client,
        video_id="pu_never_01",
        channel_id=cid,
        watched_seconds=0,
        ratio=None,
        progress_unknown=True,
    )
    assert r.status_code == 201
    assert r.json()["log"]["tadoku_mode"] == "never"


# ---------------------------------------------------------------------------
# user_reviewed single-review handoff + trusted_auto
# ---------------------------------------------------------------------------


def test_user_reviewed_history_import_becomes_auto(client):
    reviewed = _post(client, video_id="ur_auto_001", import_source="history", user_reviewed=True)
    assert reviewed.status_code == 201
    assert reviewed.json()["log"]["tadoku_mode"] == "auto"

    plain = _post(client, video_id="ur_plain_01", import_source="history")
    assert plain.status_code == 201
    assert plain.json()["log"]["tadoku_mode"] == "pending"

    # user_reviewed on autoscan / live payloads never promotes
    autoscan = _post(client, video_id="ur_autoscan", user_reviewed=True)
    assert autoscan.json()["log"]["tadoku_mode"] == "pending"


def test_user_reviewed_respects_history_manual_auto_ready_db_toggle(client):
    _set_db_rules(history_manual_auto_ready=False)
    r = _post(client, video_id="ur_toggle01", import_source="history", user_reviewed=True)
    assert r.status_code == 201
    assert r.json()["log"]["tadoku_mode"] == "pending"


def test_user_reviewed_respects_catalog_never(client):
    cid = "UCreviewedNever00000001"
    db = _open_db()
    try:
        db.add(
            CatalogItem(
                series_key=f"yt:{cid}",
                display_title="Never",
                content_type="youtube",
                tadoku_override="never",
            )
        )
        db.commit()
    finally:
        db.close()
    r = _post(
        client,
        video_id="ur_never_01",
        channel_id=cid,
        import_source="history",
        user_reviewed=True,
    )
    assert r.status_code == 201
    assert r.json()["log"]["tadoku_mode"] == "never"


def test_trusted_auto_completed_autoscan_from_trusted_channel(client):
    _set_db_rules(trusted_channels=[{"channel_id": "UCtrustedAuto0000000002", "title": "T"}])
    trusted = _post(
        client,
        video_id="ta_trusted1",
        channel_id="uctrustedauto0000000002",  # case-insensitive match
        trusted_auto=True,
    )
    assert trusted.status_code == 201
    assert trusted.json()["log"]["tadoku_mode"] == "auto"

    not_requested = _post(
        client, video_id="ta_noflag01", channel_id="UCtrustedAuto0000000002"
    )
    assert not_requested.json()["log"]["tadoku_mode"] == "pending"

    untrusted = _post(
        client,
        video_id="ta_untrust1",
        channel_id="UCsomeoneElse0000000001",
        trusted_auto=True,
    )
    assert untrusted.json()["log"]["tadoku_mode"] == "pending"


def test_autoscan_completed_still_requires_threshold(client):
    r = _post(client, video_id="as_partial1", watched_seconds=300, ratio=0.25)
    assert r.json()["accepted"] is False
    assert r.json()["reason"].startswith("below_threshold")


# ---------------------------------------------------------------------------
# Merged DB + YAML rules in ingest
# ---------------------------------------------------------------------------


def test_ingest_enforces_db_blocklist_allowlist_viewer_and_language_rules(client):
    _set_db_rules(channel_blocklist=["UCdbBlocked000000000001"])
    blocked = _post(
        client,
        video_id="db_block_01",
        channel_id="ucdbblocked000000000001",
        import_source=None,
    )
    assert blocked.json() == {
        "accepted": False,
        "reason": "channel_blocked",
        "log_id": None,
        "log": None,
    }

    _set_db_rules(channel_allowlist=["UCdbAllowed000000000001"])
    not_allowed = _post(client, video_id="db_allow_01", channel_id="UCother000000000000001")
    assert not_allowed.json()["reason"] == "channel_not_allowlisted"
    allowed = _post(client, video_id="db_allow_02", channel_id="UCdbAllowed000000000001")
    assert allowed.json()["accepted"] is True

    _set_db_rules(viewer_allowlist=["@myjpaccount"])
    viewer_bad = _post(client, video_id="db_view_01", viewer_handle="@otheraccount")
    assert viewer_bad.json()["reason"] == "viewer_not_allowlisted"
    viewer_ok = _post(client, video_id="db_view_02", viewer_handle="@MyJpAccount")
    assert viewer_ok.json()["accepted"] is True

    _set_db_rules(require_japanese=True, skip_music=True)
    en = _post(client, video_id="db_lang_01", detected_language="en")
    assert en.json()["reason"] == "non_japanese_language:en"
    music = _post(client, video_id="db_music_1", category="Music")
    assert music.json()["reason"] == "music_category"


def test_ingest_yaml_blocklist_unblocked_via_db_tombstone(client):
    settings = get_settings()
    settings.yaml_config.youtube.channel_blocklist = ["UCyamlBlocked0000000001"]
    try:
        blocked = _post(client, video_id="yaml_blk_01", channel_id="UCyamlBlocked0000000001")
        assert blocked.json()["reason"] == "channel_blocked"
        _set_db_rules(removed_yaml_blocklist=["ucyamlblocked0000000001"])
        unblocked = _post(client, video_id="yaml_blk_02", channel_id="UCyamlBlocked0000000001")
        assert unblocked.json()["accepted"] is True
    finally:
        settings.yaml_config.youtube.channel_blocklist = []


def test_ingest_db_tadoku_default_override(client):
    _set_db_rules(tadoku_default="never")
    r = _post(client, video_id="td_never_01")
    assert r.status_code == 201
    assert r.json()["log"]["tadoku_mode"] == "never"


def test_ingest_falls_back_to_yaml_when_merged_rules_fail(client, monkeypatch):
    import app.api.youtube_rules as yr

    def boom(_db):
        raise RuntimeError("rules unavailable")

    monkeypatch.setattr(yr, "get_merged_youtube_rules", boom)
    settings = get_settings()
    settings.yaml_config.youtube.channel_blocklist = ["UCyamlFallback000000001"]
    try:
        blocked = _post(client, video_id="fb_block_01", channel_id="UCyamlFallback000000001")
        assert blocked.json()["reason"] == "channel_blocked"
        ok = _post(client, video_id="fb_ok_00001", channel_id="UCfine0000000000000001")
        assert ok.json()["accepted"] is True
    finally:
        settings.yaml_config.youtube.channel_blocklist = []


def test_effective_rules_helper_layers_db_over_yaml(client):
    from app.ingest.youtube import get_effective_youtube_rules

    _set_db_rules(
        channel_blocklist=["UCdbOnly00000000000001"],
        trusted_channels=[
            {"channel_id": "UCtrustA00000000000001", "title": "A"},
            {"channel_id": "UCdbOnly00000000000001", "title": "blocked wins"},
        ],
        require_japanese=True,
    )
    db = _open_db()
    try:
        rules = get_effective_youtube_rules(db)
    finally:
        db.close()
    assert "UCdbOnly00000000000001" in rules["channel_blocklist"]
    assert rules["trusted_channels"] == ["UCtrustA00000000000001"]
    assert rules["require_japanese"] is True
    assert rules["history_manual_auto_ready"] is True
    assert rules["tadoku_default_override"] == ""


# ---------------------------------------------------------------------------
# /queue progress=unknown triage
# ---------------------------------------------------------------------------


def test_queue_js_progress_unknown_unfinished_and_excluded_from_approve_all():
    from app.web.queue_ui import QUEUE_JS

    node = _node_bin()
    proc = subprocess.run(
        [node, "--check"], input=QUEUE_JS, text=True, capture_output=True, check=False
    )
    assert proc.returncode == 0, proc.stderr

    script = r"""
const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
function extract(name){
  const start = src.indexOf('function ' + name + '(');
  assert(start >= 0, name + ' not found');
  let depth = 0, i = src.indexOf('{', start);
  for (; i < src.length; i++) {
    const ch = src[i];
    if (ch === '{') depth++;
    else if (ch === '}') { depth--; if (depth === 0) break; }
  }
  return src.slice(start, i + 1);
}
const ctx = {};
vm.createContext(ctx);
vm.runInContext(extract('pendingCompletion') + '\n' + extract('isApproveAllFinishedEligible'), ctx);

const unknownRow = {
  source: 'youtube', amount: 20, watch_ratio: null, tadoku_status: 'pending',
  notes: 'ratio=unknown; duration_s=1200; video_id=x; import=history_autoscan; progress=unknown; mobile_history',
};
const comp = ctx.pendingCompletion(unknownRow);
assert.equal(comp.finished, false);
assert.equal(comp.label, 'Unfinished');
assert.equal(comp.detail, 'mobile · progress unknown');
assert.equal(ctx.isApproveAllFinishedEligible(unknownRow), false);

const finishedRow = {
  source: 'youtube', amount: 20, watch_ratio: 0.95, tadoku_status: 'pending',
  notes: 'ratio=0.950; duration_s=1200; video_id=y; import=history_autoscan',
};
assert.equal(ctx.pendingCompletion(finishedRow).finished, true);
assert.equal(ctx.isApproveAllFinishedEligible(finishedRow), true);

// Legacy null-ratio rows without the marker keep previous Finished behavior
const legacyNull = { source: 'youtube', amount: 5, watch_ratio: null, tadoku_status: 'ready', notes: 'video_id=z' };
assert.equal(ctx.pendingCompletion(legacyNull).finished, true);
assert.equal(ctx.isApproveAllFinishedEligible(legacyNull), true);
console.log('QUEUE_PROGRESS_UNKNOWN_OK');
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp:
        tmp.write(QUEUE_JS)
        q_path = tmp.name
    try:
        proc = subprocess.run(
            [node, "-e", script, q_path], text=True, capture_output=True, check=False
        )
        assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
        assert "QUEUE_PROGRESS_UNKNOWN_OK" in proc.stdout
    finally:
        Path(q_path).unlink(missing_ok=True)


@pytest.mark.parametrize("path", ["/queue"])
def test_queue_page_still_renders(client, path):
    r = client.get(path)
    assert r.status_code == 200
