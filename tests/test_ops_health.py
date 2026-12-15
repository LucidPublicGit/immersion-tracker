"""Tests for Operational Health, Outbound Alerts, Manual Sync Hub, Runtime Settings, and Scheduler Hooks."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sqlalchemy.orm import sessionmaker

from app.api.ops_health import get_runtime_tool_urls, router as ops_health_router
from app.core import alerts as alerts_mod
from app.core.config import get_settings
from app.core.timezone import get_app_timezone_name
from app.db.models import LogEntry
from app.db.session import get_engine
from app.ingest.base import PollResult
from app.sheets.state import set_state


def _open_db():
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)()


@pytest.fixture()
def ops_client(client):
    """TestClient mounting ops_health_router at /api on an isolated test app (using conftest DB)."""
    test_app = FastAPI()
    test_app.include_router(ops_health_router, prefix="/api")
    with TestClient(test_app) as c:
        yield c


# ── Outbound Alerts Unit Tests ──────────────────────────────────────────────


def test_provider_detection_and_payload_formats():
    assert alerts_mod.detect_provider("https://discord.com/api/webhooks/123/abc", "auto") == "discord"
    assert alerts_mod.detect_provider("https://discordapp.com/api/webhooks/123/abc", "auto") == "discord"
    assert alerts_mod.detect_provider("https://ntfy.sh/my-immersion-alerts", "auto") == "ntfy"
    assert alerts_mod.detect_provider("https://ntfy.example.com/ops", "auto") == "ntfy"
    assert alerts_mod.detect_provider("https://hooks.example.com/notify", "auto") == "generic"
    # Explicit override wins
    assert alerts_mod.detect_provider("https://hooks.example.com/notify", "ntfy") == "ntfy"

    # Discord JSON format
    h, j, t = alerts_mod.build_alert_request(
        "auto",
        "https://discord.com/api/webhooks/1/tok",
        source="steam",
        title="Steam poll failed",
        message="HTTP 503",
        severity="error",
        timestamp="2026-12-15T00:00:00Z",
    )
    assert j is not None and t is None
    assert "content" in j
    assert "Steam poll failed" in j["content"]
    assert "HTTP 503" in j["content"]

    # ntfy plain text + headers (ASCII-safe header sanitization)
    h, j, t = alerts_mod.build_alert_request(
        "auto",
        "https://ntfy.sh/immersion",
        source="tadoku_canary",
        title="Canary failed — テスト\nline2",
        message="leaderboard returned 404",
        severity="error",
        timestamp="2026-12-15T00:00:00Z",
    )
    assert j is None and t is not None
    assert "\n" not in h["Title"]
    h["Title"].encode("ascii")  # must be pure ASCII for HTTP header safety
    assert h["Priority"] == "high"
    assert "leaderboard returned 404" in t

    # Generic JSON format
    h, j, t = alerts_mod.build_alert_request(
        "auto",
        "https://hooks.example.com/alert",
        source="sheets",
        title="Sheets push failed",
        message="quota exceeded",
        severity="warning",
        timestamp="2026-12-15T00:00:00Z",
    )
    assert j == {
        "source": "sheets",
        "severity": "warning",
        "title": "Sheets push failed",
        "message": "quota exceeded",
        "timestamp": "2026-12-15T00:00:00Z",
    }
    assert t is None


def test_url_validation_rejects_unsafe_schemes():
    assert alerts_mod.validate_http_url("https://discord.com/api/webhooks/1/x") == "https://discord.com/api/webhooks/1/x"
    assert alerts_mod.validate_http_url("http://100.64.0.1:8096") == "http://100.64.0.1:8096"
    assert alerts_mod.validate_http_url("", allow_empty=True) == ""

    for bad in (
        "javascript:alert(1)",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "http://",
        "http://example.com:99999",
        "https://example.com/has space",
        "https://example.com/\nheader",
    ):
        with pytest.raises(ValueError):
            alerts_mod.validate_http_url(bad, allow_empty=True)


def test_alert_network_blocked_by_default_in_pytest(client):
    db = _open_db()
    try:
        alerts_mod.save_alerts_config(
            db,
            {
                "enabled": True,
                "webhook_url": "https://discord.com/api/webhooks/123/secret",
                "provider": "auto",
            },
        )
        res = alerts_mod.send_alert(
            db, "steam", "Failure", "timeout", severity="error"
        )
        assert res["ok"] is False
        assert res.get("blocked") is True
    finally:
        db.close()


def test_alert_cooldown_deduplication_and_force_test(client):
    db = _open_db()
    delivered: list[dict] = []

    def fake_sender(url, headers, json_body, text_body, timeout):
        delivered.append(
            {
                "url": url,
                "headers": headers,
                "json": json_body,
                "text": text_body,
                "timeout": timeout,
            }
        )
        return {"ok": True, "sent": True, "status_code": 204}

    try:
        alerts_mod.save_alerts_config(
            db,
            {
                "enabled": True,
                "webhook_url": "https://discord.com/api/webhooks/123/secret",
                "provider": "auto",
                "cooldown_minutes": 60,
                "notify_tadoku_auth": False,
                "notify_integrations": True,
            },
        )

        # Category disabled -> suppressed
        r0 = alerts_mod.send_alert(
            db, "tadoku_auth", "Expired", "cookie expired", sender=fake_sender
        )
        assert r0["suppressed"] is True
        assert len(delivered) == 0

        # First integration error -> delivered
        r1 = alerts_mod.send_alert(
            db,
            "steam",
            "Steam poll failed",
            "HTTP 502",
            fingerprint="steam:502",
            sender=fake_sender,
        )
        assert r1["ok"] is True and r1["sent"] is True
        assert r1["provider"] == "discord"
        assert len(delivered) == 1
        assert delivered[0]["timeout"] == 10.0

        # Identical (source, fingerprint) within cooldown -> suppressed
        r2 = alerts_mod.send_alert(
            db,
            "steam",
            "Steam poll failed",
            "HTTP 502",
            fingerprint="steam:502",
            sender=fake_sender,
        )
        assert r2["suppressed"] is True
        assert r2["reason"] == "cooldown"
        assert len(delivered) == 1

        # Different fingerprint -> delivered
        r3 = alerts_mod.send_alert(
            db,
            "steam",
            "Steam poll failed",
            "HTTP 500",
            fingerprint="steam:500",
            sender=fake_sender,
        )
        assert r3["ok"] is True and r3["sent"] is True
        assert len(delivered) == 2

        # Force test alert bypasses cooldown and enabled=False
        alerts_mod.save_alerts_config(db, {"enabled": False})
        rt = alerts_mod.send_test_alert(db, sender=fake_sender)
        assert rt["ok"] is True and rt["sent"] is True
        assert len(delivered) == 3

        # Never raises even if sender throws
        def exploding_sender(*_args, **_kwargs):
            raise RuntimeError("boom")

        r_err = alerts_mod.send_alert(
            db, "hoshi", "Oops", "boom", force=True, sender=exploding_sender
        )
        assert r_err["ok"] is False
    finally:
        db.close()


# ── Operational Health API Tests ────────────────────────────────────────────


def test_health_integrations_all_sources_and_disabled_never_unhealthy(ops_client, monkeypatch):
    settings = get_settings()
    settings.yaml_config.tadoku.live_submit = False
    settings.yaml_config.sheets.enabled = False
    settings.yaml_config.hoshi.enabled = False
    settings.yaml_config.mokuro.enabled = False
    settings.yaml_config.fushi.enabled = False
    settings.yaml_config.audiobookshelf.enabled = False
    settings.yaml_config.steam.enabled = False
    settings.yaml_config.anki.enabled = False
    settings.yaml_config.spotify.enabled = False
    settings.yaml_config.mpv.enabled = False
    settings.yaml_config.gsm.enabled = False
    settings.yaml_config.scheduler.tadoku_upstream_check = False

    # Even if disabled integrations have old errors in DB, they must NOT be flagged unhealthy
    db = _open_db()
    try:
        set_state(db, "steam:last_error", "old error while disabled")
        set_state(db, "ops:last_error:sheets", "old sheets error")
        # Add Plex & Jellyfin logs to verify last_webhook_at extraction
        db.add(
            LogEntry(
                timestamp=datetime(2026, 12, 14, 18, 0, 0, tzinfo=timezone.utc),
                content_type="anime",
                title="Frieren",
                source="plex",
                source_ref="plex:ep1",
                amount=24.0,
                unit="minutes",
            )
        )
        db.add(
            LogEntry(
                timestamp=datetime(2026, 12, 14, 19, 30, 0, tzinfo=timezone.utc),
                content_type="anime",
                title="Dungeon Meshi",
                source="jellyfin",
                source_ref="jf:ep1",
                amount=24.0,
                unit="minutes",
            )
        )
        db.commit()
    finally:
        db.close()

    r = ops_client.get("/api/health/integrations")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["unhealthy_count"] == 0
    assert body["alerts"] == []

    expected = {
        "tadoku_auth",
        "tadoku_canary",
        "sheets",
        "gsm",
        "hoshi",
        "mokuro",
        "fushi",
        "audiobookshelf",
        "plex",
        "jellyfin",
        "steam",
        "anki",
        "spotify",
        "mpv",
    }
    names = {item["name"] for item in body["integrations"]}
    assert expected.issubset(names)
    for k in expected:
        assert k in body

    assert body["steam"]["status"] == "disabled"
    assert body["sheets"]["status"] == "disabled"
    assert body["plex"]["last_webhook_at"] == "2026-12-14T18:00:00Z"
    assert body["jellyfin"]["last_webhook_at"] == "2026-12-14T19:30:00Z"


def test_health_integrations_flags_enabled_errors_and_expired_auth(ops_client, monkeypatch):
    settings = get_settings()
    settings.yaml_config.tadoku.live_submit = True
    settings.yaml_config.steam.enabled = True
    settings.yaml_config.scheduler.tadoku_upstream_check = True

    monkeypatch.setattr(
        "app.tadoku.session.session_public_dict",
        lambda force_check=False: {
            "session_cookie_configured": True,
            "credentials_configured": True,
            "session_status": "expired",
            "session_detail": "Session cookie rejected (expired).",
            "session_checked_at": "2026-12-15T00:00:00Z",
        },
    )
    monkeypatch.setattr(
        "app.tadoku.upstream_monitor.load_last_report",
        lambda: {
            "ok": False,
            "checked_at": "2026-12-15T00:05:00Z",
            "contest_id": "cid-1",
            "error_count": 1,
            "skipped_reason": "",
            "probes": [
                {
                    "name": "contest_leaderboard_api",
                    "ok": False,
                    "url": "https://tadoku.app/api",
                    "status_code": 502,
                    "detail": "HTTP 502",
                }
            ],
        },
    )

    db = _open_db()
    try:
        set_state(db, "steam:last_error", "HTTP 503 Service Unavailable")
    finally:
        db.close()

    r = ops_client.get("/api/health/integrations")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False
    assert body["unhealthy_count"] == 3
    alert_sources = {a["source"] for a in body["alerts"]}
    assert alert_sources == {"tadoku_auth", "tadoku_canary", "steam"}
    assert body["tadoku_auth"]["status"] == "error"
    assert body["tadoku_canary"]["status"] == "error"
    assert body["steam"]["status"] == "error"


# ── Manual Sync Hub Tests ───────────────────────────────────────────────────


def test_ops_sync_endpoints(ops_client, monkeypatch):
    # Unknown source -> 404
    r404 = ops_client.post("/api/ops/sync/nonexistent_source")
    assert r404.status_code == 404

    # tadoku_canary
    fake_report = SimpleNamespace(
        ok=True,
        probes=[SimpleNamespace(name="p1", ok=True, detail="ok")],
        skipped_reason="",
        to_dict=lambda: {"ok": True, "probes": [{"name": "p1", "ok": True, "detail": "ok"}]},
    )
    monkeypatch.setattr(
        "app.tadoku.upstream_monitor.run_minimal_probes", lambda: fake_report
    )
    rc = ops_client.post("/api/ops/sync/tadoku_canary")
    assert rc.status_code == 200
    assert rc.json()["ok"] is True
    assert rc.json()["source"] == "tadoku_canary"

    # Registry-backed source (steam, fushi, mokuro, anki, spotify, mpv)
    called = []

    def fake_run_poll(db, name):
        called.append(name)
        return PollResult(ok=True, source=name, logs_created=1, message=f"{name} synced")

    monkeypatch.setattr("app.ingest.registry.run_poll", fake_run_poll)
    for src in ("steam", "fushi", "mokuro", "anki", "spotify", "mpv"):
        res = ops_client.post(f"/api/ops/sync/{src}")
        assert res.status_code == 200
        assert res.json()["ok"] is True
        assert res.json()["source"] == src
    assert called == ["steam", "fushi", "mokuro", "anki", "spotify", "mpv"]

    # Sheets disabled returns ok=False cleanly without 500
    get_settings().yaml_config.sheets.enabled = False
    rs = ops_client.post("/api/ops/sync/sheets")
    assert rs.status_code == 200
    assert rs.json()["ok"] is False

    # Sheets enabled invokes full_sync
    get_settings().yaml_config.sheets.enabled = True
    monkeypatch.setattr(
        "app.sheets.sync.full_sync",
        lambda db, run_tadoku=False: {"pull": {"ok": True}, "push": {"ok": True}},
    )
    rs2 = ops_client.post("/api/ops/sync/sheets")
    assert rs2.status_code == 200
    assert rs2.json()["ok"] is True

    # Hoshi
    monkeypatch.setattr(
        "app.ingest.hoshi.poll_hoshi",
        lambda db: SimpleNamespace(
            ok=True,
            sessions_added=2,
            logs_created=1,
            reason="",
            errors=[],
            to_dict=lambda: {"ok": True, "sessions_added": 2, "logs_created": 1},
        ),
    )
    rh = ops_client.post("/api/ops/sync/hoshi")
    assert rh.status_code == 200
    assert rh.json()["ok"] is True

    # GSM & ABS
    monkeypatch.setattr(
        "app.ingest.gsm.process_auto_export",
        lambda db: {"ok": True, "message": "gsm ok", "created": []},
    )
    assert ops_client.post("/api/ops/sync/gsm").json()["ok"] is True

    monkeypatch.setattr(
        "app.ingest.audiobookshelf.poll_sessions",
        lambda db: {"ok": True, "message": "abs ok"},
    )
    assert ops_client.post("/api/ops/sync/audiobookshelf").json()["ok"] is True


# ── Runtime Settings, Remote Tool URLs & UI Tests ───────────────────────────


def test_runtime_settings_remote_urls_timezone_and_sidebar_update(ops_client, client):
    settings = get_settings()
    settings.jellyfin_url = "http://100.64.0.2:8096"

    # Initial GET reflects settings.jellyfin_url default
    g1 = ops_client.get("/api/settings/runtime")
    assert g1.status_code == 200
    data = g1.json()
    assert data["plex_url"] == "http://127.0.0.1:32400/web"
    assert data["jellyfin_url"] == "http://100.64.0.2:8096"
    assert data["tautulli_url"] == "http://127.0.0.1:8181"

    # Invalid URL or timezone rejected with 400
    bad_url = ops_client.put(
        "/api/settings/runtime", json={"plex_url": "javascript:alert(1)"}
    )
    assert bad_url.status_code == 400

    bad_tz = ops_client.put(
        "/api/settings/runtime", json={"app_timezone": "Not/A_Real_Zone"}
    )
    assert bad_tz.status_code == 400

    # Valid Tailscale URLs + timezone + alerts saved and immediately reflected in pages!
    put = ops_client.put(
        "/api/settings/runtime",
        json={
            "plex_url": "https://macmini.tail.ts.net:32400/web",
            "jellyfin_url": "https://macmini.tail.ts.net:8096",
            "tautulli_url": "https://macmini.tail.ts.net:8181",
            "app_timezone": "Asia/Tokyo",
            "alerts": {
                "enabled": True,
                "webhook_url": "https://ntfy.sh/lucid-immersion-test",
                "provider": "ntfy",
                "cooldown_minutes": 30,
                "notify_tadoku_auth": True,
                "notify_tadoku_canary": True,
                "notify_integrations": True,
                "notify_submit_failures": False,
            },
        },
    )
    assert put.status_code == 200
    saved = put.json()
    assert saved["plex_url"] == "https://macmini.tail.ts.net:32400/web"
    assert saved["jellyfin_url"] == "https://macmini.tail.ts.net:8096"
    assert saved["tautulli_url"] == "https://macmini.tail.ts.net:8181"
    assert saved["app_timezone"] == "Asia/Tokyo"
    assert saved["alerts"]["provider"] == "ntfy"
    assert saved["alerts"]["cooldown_minutes"] == 30
    assert saved["alerts"]["notify_submit_failures"] is False

    # Timezone helper reflects new value
    db = _open_db()
    try:
        assert get_app_timezone_name(db) == "Asia/Tokyo"
        urls = get_runtime_tool_urls(db)
        assert urls["plex_url"] == "https://macmini.tail.ts.net:32400/web"
    finally:
        db.close()

    # Sidebar links on /, /queue, and /settings immediately render the updated Tailscale URLs
    for path in ("/", "/queue", "/settings"):
        page = client.get(path)
        assert page.status_code == 200
        html = page.text
        assert "https://macmini.tail.ts.net:32400/web" in html
        assert "https://macmini.tail.ts.net:8096" in html
        assert "https://macmini.tail.ts.net:8181" in html
        # AGENTS.md: /progress stays hidden from the topbar
        assert 'href="/progress"' not in html

    # Health banner hook exists on / and /queue (hidden by default), not on /settings
    assert 'id="ops-health-banner"' in client.get("/").text
    assert 'id="ops-health-banner"' in client.get("/queue").text
    settings_html = client.get("/settings").text
    assert 'id="ops-health-banner"' not in settings_html
    # Settings page contains all new sections AND preserves existing Local AI section
    assert "Operational Health &amp; Manual Sync Hub" in settings_html
    assert 'id="runtime-settings-form"' in settings_html
    assert 'id="alerts-settings-form"' in settings_html
    assert 'id="alerts-test-btn"' in settings_html
    assert 'id="ai-settings-form"' in settings_html


def test_alerts_test_endpoint(ops_client, monkeypatch):
    ops_client.put(
        "/api/settings/runtime",
        json={
            "alerts": {
                "enabled": False,
                "webhook_url": "https://ntfy.sh/test-topic",
                "provider": "auto",
            }
        },
    )
    captured = []

    def fake_send_http(url, headers, json_body, text_body, timeout=10.0):
        captured.append((url, headers, text_body))
        return {"ok": True, "sent": True, "status_code": 200}

    monkeypatch.setattr("app.core.alerts._send_http", fake_send_http)
    r = ops_client.post("/api/alerts/test")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["sent"] is True
    assert body["provider"] == "ntfy"
    assert body["status_code"] == 200
    assert len(captured) == 1
    assert captured[0][0] == "https://ntfy.sh/test-topic"


# ── Scheduler Alert Hook Tests ──────────────────────────────────────────────


def test_scheduler_error_hooks_send_deduplicated_alerts(client, monkeypatch):
    from app.workers import scheduler

    sent_events: list[dict] = []

    def fake_send_http(url, headers, json_body, text_body, timeout=10.0):
        sent_events.append({"url": url, "json": json_body, "text": text_body})
        return {"ok": True, "sent": True, "status_code": 200}

    monkeypatch.setattr("app.core.alerts._send_http", fake_send_http)

    db = _open_db()
    try:
        alerts_mod.save_alerts_config(
            db,
            {
                "enabled": True,
                "webhook_url": "https://hooks.example.com/alerts",
                "provider": "generic",
                "cooldown_minutes": 60,
            },
        )
    finally:
        db.close()

    # 1. Registry integration poll failure -> sends alert once, deduplicates 2nd run
    monkeypatch.setattr(
        "app.ingest.registry.run_poll",
        lambda db, name: PollResult(ok=False, source=name, message="API 503"),
    )
    scheduler._job_poll_integration("steam")
    scheduler._job_poll_integration("steam")
    assert len(sent_events) == 1
    assert sent_events[0]["json"]["source"] == "steam"

    # 2. Tadoku upstream canary failure -> sends alert
    monkeypatch.setattr(
        "app.tadoku.upstream_monitor.run_minimal_probes",
        lambda: SimpleNamespace(
            ok=False,
            skipped_reason="",
            probes=[SimpleNamespace(name="leaderboard", ok=False, detail="HTTP 404")],
        ),
    )
    scheduler.job_tadoku_upstream_check()
    assert len(sent_events) == 2
    assert sent_events[1]["json"]["source"] == "tadoku_canary"

    # 3. Tadoku process failure with auth expiration -> sends tadoku_auth + tadoku_submit alerts
    monkeypatch.setattr(
        "app.workers.scheduler.process_ready",
        lambda db: {"pushed": 0, "failed": 2, "errors": ["401 session expired"]},
    )
    scheduler.job_process_auto_tadoku()
    sources = [e["json"]["source"] for e in sent_events[2:]]
    assert "tadoku_auth" in sources
    assert "tadoku_submit" in sources

    # 4. Sheets pull exception -> sends sheets alert and never raises
    fake_client = SimpleNamespace(enabled=True)
    monkeypatch.setattr("app.workers.scheduler.get_sheets_client", lambda: fake_client)

    def boom_pull(*_args, **_kwargs):
        raise RuntimeError("Google API down")

    monkeypatch.setattr("app.workers.scheduler.pull_user_edits", boom_pull)
    scheduler.job_sheet_pull()
    assert any(e["json"]["source"] == "sheets" for e in sent_events)

    # 5. Hoshi poll failure -> sends hoshi alert
    get_settings().yaml_config.hoshi.enabled = True
    monkeypatch.setattr(
        "app.ingest.hoshi.poll_hoshi",
        lambda db: SimpleNamespace(
            ok=False,
            logs_created=0,
            sessions_added=0,
            reason="Drive token expired",
            errors=[],
            to_dict=lambda: {"ok": False, "reason": "Drive token expired"},
        ),
    )
    scheduler.job_hoshi_drive_poll()
    assert any(e["json"]["source"] == "hoshi" for e in sent_events)


# ── Critical & Missing-Work Regression Tests ────────────────────────────────


def test_sheets_nested_step_errors_and_unconfigured_client(ops_client, monkeypatch):
    from app.workers import scheduler

    # Helper unit checks
    assert alerts_mod.extract_sheets_errors(
        {"ok": True, "logs_pull": {"ok": False, "error": "403 quota"}}
    ) == ["logs_pull: 403 quota"]
    assert alerts_mod.extract_sheets_errors(
        {
            "catalog_pull": {"ok": False, "reason": "sheets_disabled"},
            "logs": {"ok": False, "reason": "sheets_disabled"},
        }
    ) == ["catalog_pull: sheets_disabled", "logs: sheets_disabled"]
    assert alerts_mod.extract_sheets_errors({"ok": True, "pull": {"ok": True}, "push": {"ok": True}}) == []

    # ops_sync_source("sheets") catches nested sub-step errors
    get_settings().yaml_config.sheets.enabled = True
    monkeypatch.setattr(
        "app.sheets.sync.full_sync",
        lambda db, run_tadoku=False: {
            "ok": True,
            "pull": {"ok": True},
            "push": {"ok": True},
            "logs_pull": {"ok": False, "error": "403 quota"},
        },
    )
    r = ops_client.post("/api/ops/sync/sheets")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False
    assert "403 quota" in body["message"]

    # Health immediately reflects the recorded error
    h = ops_client.get("/api/health/integrations").json()
    assert h["sheets"]["status"] == "error"
    assert "403 quota" in (h["sheets"]["last_error"] or "")

    # ops_sync_source("sheets") catches unconfigured SheetsClient (no pull/push keys)
    monkeypatch.setattr(
        "app.sheets.sync.full_sync",
        lambda db, run_tadoku=False: {
            "catalog_pull": {"ok": False, "reason": "sheets_disabled"},
            "manual": {"ok": False, "reason": "sheets_disabled"},
            "logs": {"ok": False, "reason": "sheets_disabled"},
        },
    )
    r_unconf = ops_client.post("/api/ops/sync/sheets")
    assert r_unconf.status_code == 200
    assert r_unconf.json()["ok"] is False
    assert "sheets_disabled" in r_unconf.json()["message"]

    # Scheduler job_sheet_pull catches nested step error and fires alert
    sent = []

    def fake_send_http(url, headers, json_body, text_body, timeout=10.0):
        sent.append(json_body)
        return {"ok": True, "sent": True, "status_code": 200}

    monkeypatch.setattr("app.core.alerts._send_http", fake_send_http)
    db = _open_db()
    try:
        alerts_mod.save_alerts_config(
            db,
            {
                "enabled": True,
                "webhook_url": "https://hooks.example.com/alerts",
                "provider": "generic",
                "cooldown_minutes": 60,
            },
        )
    finally:
        db.close()

    monkeypatch.setattr(
        "app.workers.scheduler.get_sheets_client",
        lambda: SimpleNamespace(enabled=True),
    )
    monkeypatch.setattr(
        "app.workers.scheduler.pull_user_edits",
        lambda db, client, include_type_tabs=False: {
            "ok": True,
            "logs_pull": {"ok": False, "error": "403 quota"},
        },
    )
    scheduler.job_sheet_pull()
    assert len(sent) == 1
    assert sent[0]["source"] == "sheets"
    assert "403 quota" in sent[0]["message"]


def test_webhook_secret_token_never_leaked_in_httpx_logs(client, monkeypatch, caplog):
    import logging
    import httpx

    secret_token = "SUPER_SECRET_DISCORD_TOKEN_987654"
    webhook_url = f"https://discord.com/api/webhooks/111222333/{secret_token}"

    # Mock httpx.Client transport so real httpx logging pipeline runs without touching network
    transport = httpx.MockTransport(lambda req: httpx.Response(204))
    real_client = httpx.Client

    def mock_client(*args, **kwargs):
        kwargs["transport"] = transport
        return real_client(*args, **kwargs)

    monkeypatch.setattr("app.core.alerts.alerts_network_blocked", lambda: False)
    monkeypatch.setattr("app.core.alerts.httpx.Client", mock_client)

    db = _open_db()
    try:
        alerts_mod.save_alerts_config(
            db,
            {
                "enabled": True,
                "webhook_url": webhook_url,
                "provider": "auto",
            },
        )
        # Even if caplog forces INFO on root + httpx logger, secret token must never leak
        with caplog.at_level(logging.INFO):
            with caplog.at_level(logging.INFO, logger="httpx"):
                res = alerts_mod.send_alert(
                    db, "steam", "Failure", "test", force=True
                )
        assert res["ok"] is True
        assert res["status_code"] == 204
        assert secret_token not in caplog.text
        assert webhook_url not in caplog.text
    finally:
        db.close()


def test_abs_and_gsm_non_exception_failure_payloads_surface_in_health_and_alerts(
    ops_client, monkeypatch
):
    import json
    from app.workers import scheduler

    settings = get_settings()
    settings.yaml_config.audiobookshelf.enabled = True
    settings.yaml_config.audiobookshelf.base_url = "http://127.0.0.1:13378"
    settings.yaml_config.audiobookshelf.api_token = "tok"
    settings.yaml_config.gsm.enabled = True

    # 1. ABS failure persisted via abs:last_result (e.g. /api/abs/sync or /api/abs/preview) surfaces in health
    db = _open_db()
    try:
        set_state(
            db,
            "abs:last_result",
            json.dumps({"ok": False, "error": "ABS auth failed"}),
        )
        alerts_mod.save_alerts_config(
            db,
            {
                "enabled": True,
                "webhook_url": "https://hooks.example.com/alerts",
                "provider": "generic",
                "cooldown_minutes": 60,
            },
        )
    finally:
        db.close()

    h = ops_client.get("/api/health/integrations").json()
    assert h["audiobookshelf"]["status"] == "error"
    assert h["audiobookshelf"]["last_error"] == "ABS auth failed"

    # 2. Manual sync preserves real ABS error field
    monkeypatch.setattr(
        "app.ingest.audiobookshelf.poll_sessions",
        lambda db: {"ok": False, "error": "ABS auth failed"},
    )
    rs = ops_client.post("/api/ops/sync/audiobookshelf").json()
    assert rs["ok"] is False
    assert rs["message"] == "ABS auth failed"

    # 3. Scheduler job_abs_auto_export & job_gsm_auto_export alert on non-exception ok=False payloads
    sent = []

    def fake_send_http(url, headers, json_body, text_body, timeout=10.0):
        sent.append(json_body)
        return {"ok": True, "sent": True, "status_code": 200}

    monkeypatch.setattr("app.core.alerts._send_http", fake_send_http)
    monkeypatch.setattr(
        "app.ingest.audiobookshelf.process_auto_export",
        lambda db: {"ok": False, "poll": {"ok": False, "error": "ABS token rejected"}},
    )
    scheduler.job_abs_auto_export()
    assert any(
        e["source"] == "audiobookshelf" and "ABS token rejected" in e["message"]
        for e in sent
    )

    monkeypatch.setattr(
        "app.ingest.gsm.process_auto_export",
        lambda db: {"ok": False, "error": "gsm db locked"},
    )
    scheduler.job_gsm_auto_export()
    assert any(
        e["source"] == "gsm" and "gsm db locked" in e["message"]
        for e in sent
    )


def test_runtime_settings_atomic_validation_no_partial_commit(ops_client):
    # Set initial known timezone
    r0 = ops_client.put("/api/settings/runtime", json={"app_timezone": "UTC"})
    assert r0.status_code == 200
    assert r0.json()["app_timezone"] == "UTC"

    # Send valid app_timezone + invalid alerts webhook_url -> must reject 400 and NOT commit app_timezone
    r_bad = ops_client.put(
        "/api/settings/runtime",
        json={
            "app_timezone": "Asia/Tokyo",
            "plex_url": "https://macmini.tail.ts.net:32400/web",
            "alerts": {"webhook_url": "javascript:alert(1)"},
        },
    )
    assert r_bad.status_code == 400

    # Verify timezone and plex_url remain unchanged
    after = ops_client.get("/api/settings/runtime").json()
    assert after["app_timezone"] == "UTC"
    assert after["overrides"]["plex_url"] == ""

    # Malformed port rejected with 400
    r_port = ops_client.put(
        "/api/settings/runtime", json={"plex_url": "http://127.0.0.1:99999/web"}
    )
    assert r_port.status_code == 400


def test_ops_endpoints_require_ui_basic_auth_when_password_set(client, monkeypatch):
    import base64
    from app.api.deps import UiBasicAuthMiddleware
    from app.core.config import reload_settings

    monkeypatch.setenv("UI_PASSWORD", "s3cret-ops")
    monkeypatch.setenv("UI_USERNAME", "admin")
    settings = reload_settings()
    settings.ui_password = "s3cret-ops"
    settings.ui_username = "admin"
    settings.yaml_config.sheets.enabled = False

    authed_app = FastAPI()
    authed_app.add_middleware(UiBasicAuthMiddleware)
    authed_app.include_router(ops_health_router, prefix="/api")

    token = base64.b64encode(b"admin:s3cret-ops").decode("ascii")
    hdrs = {"Authorization": f"Basic {token}"}

    with TestClient(authed_app) as c:
        # Unauthenticated -> 401 on every ops route
        assert c.get("/api/health/integrations").status_code == 401
        assert c.post("/api/ops/sync/sheets").status_code == 401
        assert c.get("/api/settings/runtime").status_code == 401
        assert c.put("/api/settings/runtime", json={"app_timezone": "UTC"}).status_code == 401
        assert c.post("/api/alerts/test").status_code == 401

        # Authenticated -> 200 on every ops route
        assert c.get("/api/health/integrations", headers=hdrs).status_code == 200
        assert c.post("/api/ops/sync/sheets", headers=hdrs).status_code == 200
        assert c.get("/api/settings/runtime", headers=hdrs).status_code == 200
        assert (
            c.put("/api/settings/runtime", json={"app_timezone": "UTC"}, headers=hdrs).status_code
            == 200
        )
        assert c.post("/api/alerts/test", headers=hdrs).status_code == 200
