"""Tests for Quick Log upgrades: manual manga units, presets, mobile webhook, and UI shell."""

from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import UiBasicAuthMiddleware
from app.api.quick_log import PRESETS_STATE_KEY, router as quick_log_router
from app.api.routes import router as main_api_router
from app.core.config import reload_settings
from app.db.models import SheetSyncState
from app.db.session import get_db, init_db, reset_engine
from app.web.styles import nav_html
from tests.conftest import _isolate_runtime_settings


def _basic(user: str, password: str) -> dict[str, str]:
    token = base64.b64encode(f"{user}:{password}".encode()).decode("ascii")
    return {"Authorization": f"Basic {token}"}


@pytest.fixture()
def ql_client(tmp_path, monkeypatch):
    """Isolated FastAPI test app with both main API routes and quick_log router mounted at /api."""
    db_path = tmp_path / "quick_log_test.db"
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
    test_app.include_router(quick_log_router, prefix="/api")
    test_app.include_router(main_api_router, prefix="/api")

    with TestClient(test_app) as c:
        yield c

    reset_engine()


# ---------------------------------------------------------------------------
# 1. Manual manga unit preservation (app/ingest/service.py)
# ---------------------------------------------------------------------------


def test_manual_manga_preserves_explicit_units(ql_client):
    r_comic = ql_client.post(
        "/api/logs",
        json={
            "content_type": "manga",
            "title": "Yotsuba",
            "amount": 50,
            "unit": "comic_pages",
            "activity": "reading",
            "source": "manual",
        },
    )
    assert r_comic.status_code == 201, r_comic.text
    b1 = r_comic.json()
    assert b1["unit"] == "comic_pages"
    assert b1["tadoku_score_estimate"] == pytest.approx(10.0)  # 50 * 0.2

    r_chars = ql_client.post(
        "/api/logs",
        json={
            "content_type": "manga",
            "title": "Yotsuba",
            "amount": 4000,
            "unit": "characters",
            "activity": "reading",
            "source": "manual",
        },
    )
    assert r_chars.status_code == 201, r_chars.text
    b2 = r_chars.json()
    assert b2["unit"] == "characters"
    assert b2["tadoku_score_estimate"] == pytest.approx(10.0)  # 4000 * 0.0025

    r_pages = ql_client.post(
        "/api/logs",
        json={
            "content_type": "manga",
            "title": "Yotsuba",
            "amount": 20,
            "unit": "pages",
            "source": "manual",
        },
    )
    assert r_pages.status_code == 201
    assert r_pages.json()["unit"] == "pages"


def test_manual_manga_uses_catalog_default_unit_and_mokuro_still_forces_comic_pages(ql_client):
    cat = ql_client.post(
        "/api/catalog",
        json={
            "series_key": "manga:yotsuba-custom",
            "display_title": "よつばと!",
            "content_type": "manga",
            "default_unit": "comic_pages",
        },
    )
    assert cat.status_code == 201

    # Manual log without explicit unit inherits catalog default_unit
    r_manual = ql_client.post(
        "/api/logs",
        json={
            "content_type": "manga",
            "title": "よつばと!",
            "series_key": "manga:yotsuba-custom",
            "amount": 30,
            "source": "manual",
        },
    )
    assert r_manual.status_code == 201
    assert r_manual.json()["unit"] == "comic_pages"

    # Mokuro and Fushi continue to enforce comic_pages even if pages is passed
    for src in ("mokuro", "fushi"):
        r_auto = ql_client.post(
            "/api/logs",
            json={
                "content_type": "manga",
                "title": "よつばと!",
                "amount": 25,
                "unit": "pages",
                "source": src,
            },
        )
        assert r_auto.status_code == 201
        assert r_auto.json()["unit"] == "comic_pages"

    # Other non-manual manga sources keep legacy pages normalization
    r_other = ql_client.post(
        "/api/logs",
        json={
            "content_type": "manga",
            "title": "よつばと!",
            "amount": 15,
            "unit": "comic_pages",
            "source": "sheets",
        },
    )
    assert r_other.status_code == 201
    assert r_other.json()["unit"] == "pages"


def test_manual_backdated_speaking_writing_and_local_only(ql_client):
    # Backdated Japanese speaking session
    ts = "2026-12-10T04:15:00Z"
    r_speak = ql_client.post(
        "/api/logs",
        json={
            "content_type": "study",
            "title": "iTalki conversation",
            "amount": 45,
            "unit": "minutes",
            "activity": "speaking",
            "language": "ja",
            "timestamp": ts,
            "source": "manual",
            "tadoku_mode": "pending",
        },
    )
    assert r_speak.status_code == 201, r_speak.text
    sp = r_speak.json()
    assert sp["activity"] == "speaking"
    assert sp["unit"] == "minutes"
    assert sp["language"] == "ja"
    assert sp["tadoku_score_estimate"] == pytest.approx(22.5)  # 45 * 0.5
    parsed = datetime.fromisoformat(sp["timestamp"].replace("Z", "+00:00"))
    assert parsed.replace(tzinfo=timezone.utc) == datetime(2026, 12, 10, 4, 15, tzinfo=timezone.utc)

    # Local-only book entry (skip Tadoku) overrides catalog tadoku_override=auto
    ql_client.post(
        "/api/catalog",
        json={
            "series_key": "book:local-diary",
            "display_title": "Japanese Journal",
            "content_type": "book",
            "tadoku_override": "auto",
        },
    )
    r_local = ql_client.post(
        "/api/logs",
        json={
            "content_type": "book",
            "title": "Japanese Journal",
            "series_key": "book:local-diary",
            "amount": 1200,
            "unit": "characters",
            "activity": "writing",
            "source": "manual",
            "tadoku_mode": "never",
        },
    )
    assert r_local.status_code == 201, r_local.text
    loc = r_local.json()
    assert loc["activity"] == "writing"
    assert loc["tadoku_mode"] == "never"
    assert loc["tadoku_status"] == "skipped"


# ---------------------------------------------------------------------------
# 2. Saved Quick Log Presets (/api/quick-log/presets)
# ---------------------------------------------------------------------------


def test_quick_log_presets_crud_and_persistence(ql_client):
    r0 = ql_client.get("/api/quick-log/presets")
    assert r0.status_code == 200
    assert r0.json() == []

    # Create preset
    c1 = ql_client.post(
        "/api/quick-log/presets",
        json={
            "name": "iTalki 60m",
            "title": "iTalki Lesson",
            "content_type": "study",
            "amount": 60,
            "unit": "minutes",
            "activity": "speaking",
            "language": "ja",
            "tadoku_mode": "pending",
            "notes": "Weekly tutor",
        },
    )
    assert c1.status_code == 201, c1.text
    p1 = c1.json()
    assert p1["id"]
    assert p1["name"] == "iTalki 60m"
    assert p1["activity"] == "speaking"
    assert p1["unit"] == "minutes"
    assert p1["amount"] == 60.0
    assert p1["notes"] == "Weekly tutor"

    # Verify stored in SheetSyncState under "quick_log:presets"
    db = next(get_db())
    try:
        row = db.query(SheetSyncState).filter(SheetSyncState.key == PRESETS_STATE_KEY).one()
        stored = json.loads(row.value)
        assert len(stored) == 1
        assert stored[0]["id"] == p1["id"]
    finally:
        db.close()

    # Update existing preset by id
    u1 = ql_client.post(
        "/api/quick-log/presets",
        json={
            "id": p1["id"],
            "name": "iTalki 45m",
            "title": "iTalki Lesson",
            "content_type": "study",
            "amount": 45,
            "unit": "minutes",
            "activity": "speaking",
            "language": "ja",
        },
    )
    assert u1.status_code == 200, u1.text
    assert u1.json()["id"] == p1["id"]
    assert u1.json()["amount"] == 45.0
    assert u1.json()["name"] == "iTalki 45m"

    # List returns 1 updated item
    r1 = ql_client.get("/api/quick-log/presets")
    assert r1.status_code == 200
    assert len(r1.json()) == 1
    assert r1.json()[0]["name"] == "iTalki 45m"

    # Delete preset
    d1 = ql_client.delete(f"/api/quick-log/presets/{p1['id']}")
    assert d1.status_code == 200
    assert d1.json() == {"ok": True, "deleted_id": p1["id"]}

    # Deleting again returns 404
    d2 = ql_client.delete(f"/api/quick-log/presets/{p1['id']}")
    assert d2.status_code == 404

    assert ql_client.get("/api/quick-log/presets").json() == []


def test_quick_log_preset_validation(ql_client):
    bad_unit = ql_client.post(
        "/api/quick-log/presets",
        json={"name": "Bad", "title": "X", "content_type": "book", "amount": 10, "unit": "bogus"},
    )
    assert bad_unit.status_code == 422

    bad_act = ql_client.post(
        "/api/quick-log/presets",
        json={"name": "Bad", "title": "X", "content_type": "book", "amount": 10, "activity": "dancing"},
    )
    assert bad_act.status_code == 422

    bad_mode = ql_client.post(
        "/api/quick-log/presets",
        json={"name": "Bad", "title": "X", "content_type": "book", "amount": 10, "tadoku_mode": "always"},
    )
    assert bad_mode.status_code == 422


# ---------------------------------------------------------------------------
# 3. Mobile Quick-Capture Webhook (POST /api/webhooks/quick-log)
# ---------------------------------------------------------------------------


def test_webhook_quick_log_modes_and_fields(ql_client):
    # Minimal payload → pending anime log
    r1 = ql_client.post(
        "/api/webhooks/quick-log",
        json={"title": "Frieren", "amount": 24},
    )
    assert r1.status_code == 201, r1.text
    b1 = r1.json()
    assert b1["source"] == "manual"
    assert b1["content_type"] == "anime"
    assert b1["amount"] == 24.0
    assert b1["tadoku_mode"] == "pending"
    assert b1["tadoku_status"] == "pending"

    # mode=never (local only) with manga comic_pages + speaking/backdating
    r2 = ql_client.post(
        "/api/webhooks/quick-log",
        json={
            "title": "Dandadan",
            "amount": 42,
            "content_type": "manga",
            "unit": "comic_pages",
            "activity": "reading",
            "language": "ja",
            "episode": 5,
            "notes": "From iOS Shortcut",
            "tags": "mobile",
            "timestamp": "2026-12-12T18:30:00Z",
            "mode": "never",
        },
    )
    assert r2.status_code == 201, r2.text
    b2 = r2.json()
    assert b2["unit"] == "comic_pages"
    assert b2["episode"] == 5
    assert b2["notes"] == "From iOS Shortcut"
    assert b2["tags"] == "mobile"
    assert b2["tadoku_mode"] == "never"
    assert b2["tadoku_status"] == "skipped"

    # mode=auto with auto_submit_on_approve=True submits immediately (dry-run → pushed)
    settings = reload_settings()
    _isolate_runtime_settings(settings)
    settings.yaml_config.tadoku.auto_submit_on_approve = True
    r3 = ql_client.post(
        "/api/webhooks/quick-log",
        json={
            "title": "Conversation Practice",
            "amount": 30,
            "content_type": "study",
            "unit": "minutes",
            "activity": "speaking",
            "mode": "auto",
        },
    )
    assert r3.status_code == 201, r3.text
    b3 = r3.json()
    assert b3["activity"] == "speaking"
    assert b3["tadoku_mode"] == "auto"
    assert b3["tadoku_status"] == "pushed"

    # mode=auto with auto_submit_on_approve=False leaves status=ready
    settings.yaml_config.tadoku.auto_submit_on_approve = False
    r4 = ql_client.post(
        "/api/webhooks/quick-log",
        json={"title": "Ready Log", "amount": 15, "mode": "auto"},
    )
    assert r4.status_code == 201, r4.text
    assert r4.json()["tadoku_mode"] == "auto"
    assert r4.json()["tadoku_status"] == "ready"


def test_webhook_quick_log_auth_exempt_from_ui_password(ql_client, monkeypatch):
    monkeypatch.setenv("UI_PASSWORD", "ui-secret-pw")
    monkeypatch.setenv("UI_USERNAME", "admin")
    monkeypatch.setenv("WEBHOOK_SECRET", "wh-token-123")
    settings = reload_settings()
    _isolate_runtime_settings(settings)
    settings.ui_password = "ui-secret-pw"
    settings.ui_username = "admin"
    settings.webhook_secret = "wh-token-123"

    # Presets endpoint requires UI Basic Auth
    assert ql_client.get("/api/quick-log/presets").status_code == 401
    assert (
        ql_client.get("/api/quick-log/presets", headers=_basic("admin", "ui-secret-pw")).status_code
        == 200
    )

    # Webhook skips UI Basic Auth, enforces X-Webhook-Secret / ?secret=
    no_sec = ql_client.post("/api/webhooks/quick-log", json={"title": "No Sec", "amount": 10})
    assert no_sec.status_code == 401

    bad_sec = ql_client.post(
        "/api/webhooks/quick-log",
        headers={"X-Webhook-Secret": "wrong"},
        json={"title": "Bad Sec", "amount": 10},
    )
    assert bad_sec.status_code == 401

    ok_hdr = ql_client.post(
        "/api/webhooks/quick-log",
        headers={"X-Webhook-Secret": "wh-token-123"},
        json={"title": "Mobile Capture", "amount": 20, "mode": "pending"},
    )
    assert ok_hdr.status_code == 201, ok_hdr.text
    assert ok_hdr.json()["title"] == "Mobile Capture"

    ok_qs = ql_client.post(
        "/api/webhooks/quick-log?secret=wh-token-123",
        json={"title": "Mobile QS", "amount": 15, "mode": "never"},
    )
    assert ok_qs.status_code == 201, ok_qs.text
    assert ok_qs.json()["tadoku_status"] == "skipped"


# ---------------------------------------------------------------------------
# 4. Global Quick Log HTML, Stopwatch, Shortcut & AGENTS.md Nav Rule
# ---------------------------------------------------------------------------


def test_nav_html_quick_log_controls_stopwatch_and_no_progress_link(tmp_path):
    html = nav_html(active="queue")

    # AGENTS.md: /progress stays hidden from topbar
    assert 'href="/progress"' not in html
    assert "href='/progress'" not in html

    # Upgraded Quick Log controls
    for needle in (
        'id="fab-ql-unit"',
        'value="comic_pages"',
        'value="two_column_pages"',
        'value="minutes_high_density"',
        'value="sentences"',
        'id="fab-ql-activity"',
        'value="speaking"',
        'value="writing"',
        'id="fab-ql-timestamp"',
        'type="datetime-local"',
        'id="fab-ql-language"',
        'id="fab-ql-local"',
        "Save locally (skip Tadoku)",
        'id="fab-ql-presets"',
        'id="fab-ql-save-preset"',
        'id="fab-ql-preset-mode"',
        'id="fab-ql-preset-list"',
        'class="ql-preset-run"',
        "fabSubmit(p.tadoku_mode || 'pending')",
        "/api/quick-log/presets",
        "localDatetimeToUtcIso",
        # Dashboard live-refresh hooks after Quick Log submit
        "refreshDashboardSummary",
        "refreshImmersionVisuals",
        # Persistent Session Stopwatch
        'id="sw-widget"',
        'id="sw-display"',
        'id="sw-toggle"',
        'id="sw-reset"',
        'id="sw-log"',
        "it.stopwatch",
        # Global Shift+L shortcut with input guard
        "Shift+L",
        "isContentEditable",
    ):
        assert needle in html, f"Missing expected Quick Log shell element/token: {needle}"

    # Verify extracted inline JS parses cleanly with node --check when available
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert len(scripts) == 1
    node_bin = shutil.which("node") or "/Users/lucid/.local/node/bin/node"
    if node_bin and Path(node_bin).exists():
        js_path = tmp_path / "nav_quick_log.js"
        js_path.write_text(scripts[0], encoding="utf-8")
        res = subprocess.run([node_bin, "--check", str(js_path)], capture_output=True, text=True)
        assert res.returncode == 0, f"node --check failed:\n{res.stderr}"
