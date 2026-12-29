"""Tests for Improvement #6: Settings dirty-state guards, honest error feedback,
non-mutating test alerts, complete Ops Health (youtube + asbplayer), and WCAG 2.2 targets.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.api.ops_health import router as ops_health_router
from app.core import alerts as alerts_mod
from app.core.config import get_settings
from app.db.models import LogEntry
from app.db.session import get_engine
from app.sheets.state import set_state
from app.web.settings_ui import SETTINGS_BODY, SETTINGS_CSS, SETTINGS_JS


def _open_db():
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)()


def _node_bin() -> str:
    node = shutil.which("node")
    assert node, "node binary is required for JS syntax and behavior checks"
    return node


def _extract_inline_scripts(html: str) -> list[str]:
    scripts: list[str] = []
    for match in re.finditer(
        r"<script([^>]*)>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE
    ):
        attrs, body = match.group(1), match.group(2)
        if re.search(r"\bsrc\s*=", attrs, flags=re.IGNORECASE):
            continue
        if body.strip():
            scripts.append(body)
    return scripts


@pytest.fixture()
def ops_client(client):
    """Isolated TestClient mounting ops_health_router at /api over conftest's temp DB."""
    test_app = FastAPI()
    test_app.include_router(ops_health_router, prefix="/api")
    with TestClient(test_app) as c:
        yield c


# ── 1. GET /api/health/integrations: youtube & asbplayer ───────────────────


def test_health_integrations_includes_youtube_and_asbplayer_schema(ops_client):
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
    settings.yaml_config.asbplayer.enabled = True
    settings.yaml_config.youtube.channel_allowlist = []
    settings.yaml_config.youtube.channel_blocklist = []
    settings.yaml_config.youtube.viewer_allowlist = []

    # Baseline without logs -> both present with valid schema and non-error status
    r0 = ops_client.get("/api/health/integrations")
    assert r0.status_code == 200
    body0 = r0.json()
    assert body0["ok"] is True
    assert body0["unhealthy_count"] == 0

    by_name0 = {item["name"]: item for item in body0["integrations"]}
    required_keys = {
        "name",
        "label",
        "category",
        "enabled",
        "configured",
        "status",
        "last_run_at",
        "last_webhook_at",
        "last_error",
        "detail",
        "can_sync",
    }
    for key in ("youtube", "asbplayer"):
        assert key in by_name0
        assert key in body0
        assert body0[key] == by_name0[key]
        assert required_keys.issubset(by_name0[key].keys())
        assert by_name0[key]["category"] == "webhook"
        assert by_name0[key]["can_sync"] is False
        assert by_name0[key]["enabled"] is True
        assert by_name0[key]["status"] == "unconfigured"
        assert by_name0[key]["last_run_at"] is None
        assert by_name0[key]["last_webhook_at"] is None
        assert by_name0[key]["last_error"] is None

    # Insert youtube & asbplayer logs -> both become healthy with exact ISO timestamps
    db = _open_db()
    try:
        db.add(
            LogEntry(
                timestamp=datetime(2026, 12, 20, 14, 15, 0, tzinfo=timezone.utc),
                content_type="youtube",
                title="Japanese Podcast — Comprehensible Japanese",
                source="youtube",
                source_ref="yt:vid12345678",
                amount=18.5,
                unit="minutes",
            )
        )
        db.add(
            LogEntry(
                timestamp=datetime(2026, 12, 21, 9, 45, 0, tzinfo=timezone.utc),
                content_type="anime",
                title="Frieren EP01",
                source="asbplayer",
                source_ref="asbplayer:frieren-01",
                amount=24.0,
                unit="minutes",
            )
        )
        db.commit()
    finally:
        db.close()

    r1 = ops_client.get("/api/health/integrations")
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["ok"] is True
    assert body1["unhealthy_count"] == 0
    assert body1["youtube"]["status"] == "healthy"
    assert body1["youtube"]["configured"] is True
    assert body1["youtube"]["last_run_at"] == "2026-12-20T14:15:00Z"
    assert body1["youtube"]["last_webhook_at"] == "2026-12-20T14:15:00Z"
    assert body1["asbplayer"]["status"] == "healthy"
    assert body1["asbplayer"]["configured"] is True
    assert body1["asbplayer"]["last_run_at"] == "2026-12-21T09:45:00Z"
    assert body1["asbplayer"]["last_webhook_at"] == "2026-12-21T09:45:00Z"

    # Disabled asbplayer must never be flagged unhealthy even if ops error exists
    settings.yaml_config.asbplayer.enabled = False
    db = _open_db()
    try:
        set_state(db, "ops:last_error:asbplayer", "stale error while disabled")
    finally:
        db.close()

    r2 = ops_client.get("/api/health/integrations")
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["asbplayer"]["enabled"] is False
    assert body2["asbplayer"]["status"] == "disabled"
    assert body2["asbplayer"]["last_error"] is None
    assert body2["unhealthy_count"] == 0

    # Active youtube error surfaces in health + alerts
    db = _open_db()
    try:
        set_state(db, "ops:last_error:youtube", "extension auth rejected")
    finally:
        db.close()

    r3 = ops_client.get("/api/health/integrations")
    assert r3.status_code == 200
    body3 = r3.json()
    assert body3["youtube"]["status"] == "error"
    assert body3["youtube"]["last_error"] == "extension auth rejected"
    assert body3["unhealthy_count"] == 1
    assert any(a["source"] == "youtube" for a in body3["alerts"])


# ── 2. POST /api/alerts/test non-mutating unsaved overrides ────────────────


def test_alerts_test_accepts_unsaved_overrides_without_mutating_persisted_config(
    ops_client, monkeypatch
):
    # Persist known baseline alert config
    put = ops_client.put(
        "/api/settings/runtime",
        json={
            "alerts": {
                "enabled": True,
                "webhook_url": "https://ntfy.sh/saved-production-topic",
                "provider": "ntfy",
                "cooldown_minutes": 45,
                "notify_submit_failures": False,
            }
        },
    )
    assert put.status_code == 200
    saved_before = ops_client.get("/api/settings/runtime").json()["alerts"]

    captured: list[dict] = []

    def fake_send_http(url, headers, json_body, text_body, timeout=10.0):
        captured.append(
            {
                "url": url,
                "headers": headers,
                "json": json_body,
                "text": text_body,
                "timeout": timeout,
            }
        )
        return {"ok": True, "sent": True, "status_code": 204}

    monkeypatch.setattr("app.core.alerts._send_http", fake_send_http)

    # 1. Nested `alerts` unsaved override (matches Settings UI payload)
    draft_secret = "DRAFT_SECRET_TOKEN_XYZ"
    draft_discord = f"https://discord.com/api/webhooks/999/{draft_secret}"
    r_nested = ops_client.post(
        "/api/alerts/test",
        json={
            "alerts": {
                "enabled": False,
                "webhook_url": draft_discord,
                "provider": "auto",
                "cooldown_minutes": 15,
            }
        },
    )
    assert r_nested.status_code == 200
    b_nested = r_nested.json()
    assert b_nested["ok"] is True
    assert b_nested["sent"] is True
    assert b_nested["provider"] == "discord"
    assert b_nested["status_code"] == 204
    assert b_nested["unsaved_override"] is True
    # Never echo secret webhook URL in response JSON
    assert draft_secret not in json.dumps(b_nested)
    assert len(captured) == 1
    assert captured[0]["url"] == draft_discord

    # Persisted config MUST be completely unchanged
    saved_after_1 = ops_client.get("/api/settings/runtime").json()["alerts"]
    assert saved_after_1 == saved_before

    # 2. Flat override fields also accepted without persisting
    r_flat = ops_client.post(
        "/api/alerts/test",
        json={
            "webhook_url": "https://hooks.example.com/unsaved-generic",
            "provider": "generic",
        },
    )
    assert r_flat.status_code == 200
    b_flat = r_flat.json()
    assert b_flat["ok"] is True
    assert b_flat["provider"] == "generic"
    assert b_flat["unsaved_override"] is True
    assert captured[-1]["url"] == "https://hooks.example.com/unsaved-generic"
    assert ops_client.get("/api/settings/runtime").json()["alerts"] == saved_before

    # 3. Invalid unsaved URL rejected with 400 and does not touch persisted config
    r_bad = ops_client.post(
        "/api/alerts/test",
        json={"alerts": {"webhook_url": "javascript:alert(1)"}},
    )
    assert r_bad.status_code == 400
    assert ops_client.get("/api/settings/runtime").json()["alerts"] == saved_before

    # 4. Explicitly blank unsaved webhook_url fails honestly instead of silently using old saved URL
    r_empty_url = ops_client.post(
        "/api/alerts/test",
        json={"alerts": {"webhook_url": ""}},
    )
    assert r_empty_url.status_code == 200
    assert r_empty_url.json()["ok"] is False
    assert "not configured" in r_empty_url.json()["error"].lower()
    assert ops_client.get("/api/settings/runtime").json()["alerts"] == saved_before

    # 5. Omitting body or sending {} falls back to persisted settings
    r_saved = ops_client.post("/api/alerts/test")
    assert r_saved.status_code == 200
    assert r_saved.json()["ok"] is True
    assert r_saved.json()["provider"] == "ntfy"
    assert captured[-1]["url"] == "https://ntfy.sh/saved-production-topic"

    r_empty_obj = ops_client.post("/api/alerts/test", json={})
    assert r_empty_obj.status_code == 200
    assert r_empty_obj.json()["ok"] is True
    assert captured[-1]["url"] == "https://ntfy.sh/saved-production-topic"


# ── 3. GET /settings HTML, CSS, WCAG 2.2, Discoverability & node --check ───


def test_settings_page_renders_ux_upgrades_wcag_targets_and_fushi_links(client, tmp_path):
    resp = client.get("/settings")
    assert resp.status_code == 200
    html = resp.text

    # AGENTS.md: /progress stays hidden from topbar
    assert 'href="/progress"' not in html

    # AC-1: Dirty-state badges & tracking hooks on all 4 forms + beforeunload guard
    for form_id, badge_id in (
        ("runtime-settings-form", "runtime-dirty-badge"),
        ("alerts-settings-form", "alerts-dirty-badge"),
        ("yt-rules-form", "yt-rules-dirty-badge"),
        ("ai-settings-form", "ai-dirty-badge"),
    ):
        assert f'id="{form_id}"' in html
        assert f'id="{badge_id}"' in html
    assert 'class="dirty-badge"' in html
    assert "Unsaved changes" in html
    assert "beforeunload" in SETTINGS_JS
    assert "is-dirty" in SETTINGS_JS

    # AC-2: Semantic .form-msg status/error styling & role="alert" on errors
    assert ".ai-settings .form-msg.ok" in SETTINGS_CSS
    assert ".ai-settings .form-msg.err" in SETTINGS_CSS
    assert "setAttribute('role', 'alert')" in SETTINGS_JS
    assert "setAttribute('role', 'status')" in SETTINGS_JS
    for msg_id in (
        "runtime-settings-message",
        "alerts-settings-message",
        "yt-rules-message",
        "ai-settings-message",
        "ops-sync-feedback",
    ):
        assert f'id="{msg_id}"' in html

    # AC-2: Non-mutating test alert copy & no silent PUT before /api/alerts/test
    assert "Tested unsaved values — click Save alerts to persist." in SETTINGS_JS
    start = SETTINGS_JS.index("const alertsTestBtn")
    end = SETTINGS_JS.index("refreshOpsHealth();", start)
    test_btn_section = SETTINGS_JS[start:end]
    assert "/api/settings/runtime" not in test_btn_section
    assert "/api/alerts/test" in test_btn_section

    # AC-2: Live timezone preview uses aria-live="off" (no 1s screen-reader spam) + dedicated invalid-TZ region
    assert '<span id="tz-live-preview" class="tz-preview" aria-live="off"></span>' in html
    assert not re.search(r'id="tz-live-preview"[^>]*aria-live="polite"', html)
    assert 'id="tz-invalid-announce"' in html
    assert "Intl.DateTimeFormat" in SETTINGS_JS
    assert 'id="runtime-reset-urls-btn"' in html
    assert "Reset URLs to defaults" in html
    assert 'id="yt-block-note"' in html
    assert "Confirm block & skip pending" in SETTINGS_JS

    # Section jump navigation bar resolves every anchor to a matching .settings-card section id
    jump_nav_match = re.search(
        r'<nav class="settings-jump-nav" aria-label="Settings sections">([\s\S]*?)</nav>',
        html,
    )
    assert jump_nav_match, "Missing accessible .settings-jump-nav on /settings"
    jump_links = re.findall(
        r'<a class="settings-jump-link" href="#([^"]+)">([^<]+)</a>',
        jump_nav_match.group(1),
    )
    assert len(jump_links) >= 6
    jump_labels = [label for _, label in jump_links]
    for expected_label in (
        "Operational Health",
        "Runtime &amp; Tools",
        "Failure Alerts",
        "YouTube Rules",
        "Local AI",
        "Other Tools &amp; Fushi",
    ):
        assert expected_label in jump_labels, f"Missing jump nav link: {expected_label}"
    for target_id, _ in jump_links:
        assert re.search(
            rf'<section\b[^>]*\bid="{re.escape(target_id)}"[^>]*class="settings-card"',
            html,
        ), f"Jump nav link #{target_id} has no matching .settings-card id"
    settings_card_css = re.search(r"\.ai-settings\s+\.settings-card\s*\{([^}]+)\}", SETTINGS_CSS)
    assert settings_card_css and "scroll-margin-top:" in settings_card_css.group(1)
    jump_link_css = re.search(r"\.ai-settings\s+\.settings-jump-link\s*\{([^}]+)\}", SETTINGS_CSS)
    assert jump_link_css and "min-height: 24px;" in jump_link_css.group(1)

    # Round-1 AC-3: novalidate on runtime & alerts forms, aria-invalid CSS, busy submit locks, and /queue link
    assert '<form id="runtime-settings-form" novalidate>' in html
    assert '<form id="alerts-settings-form" novalidate>' in html
    assert 'input[aria-invalid="true"]' in SETTINGS_CSS
    assert "aria-busy" in SETTINGS_JS
    assert "Saving…" in SETTINGS_JS
    assert "Review Inbox →" in SETTINGS_JS

    # AC-3: Ops Health filter toggle, Sync all enabled, deep-links, copyable webhooks, mobile cards
    assert 'id="ops-filter-active"' in html
    assert 'aria-pressed="true"' in html
    assert "Enabled / Issues only" in html
    assert 'id="ops-sync-all-btn"' in html
    assert "Sync all enabled" in html
    assert "@media (max-width: 700px)" in SETTINGS_CSS
    assert "data-label" in SETTINGS_JS
    for link_path in ("/gsm-games", "/reading", "/fushi-staging", "/queue"):
        assert link_path in SETTINGS_JS
    for wh_path in (
        "/api/webhooks/plex",
        "/api/webhooks/jellyfin",
        "/api/webhooks/youtube",
        "/api/webhooks/asbplayer",
    ):
        assert wh_path in SETTINGS_JS

    # AC-4: Discoverable Fushi links under Other configuration & labeled YouTube channel inputs
    assert 'href="/fushi-staging"' in SETTINGS_BODY
    assert 'href="/fushi-preview"' in SETTINGS_BODY
    for input_id in (
        "yt-add-trusted-id",
        "yt-add-trusted-title",
        "yt-add-blocked-id",
        "yt-add-blocked-title",
        "yt-add-allow-id",
        "yt-add-allow-title",
    ):
        assert re.search(rf'id="{input_id}"[^>]*aria-label="[^"]+"', SETTINGS_BODY), (
            f"Missing aria-label on #{input_id}"
        )

    # AC-4: WCAG 2.2 SC 2.5.8 target-size compliance (no min-height: 0 regression)
    assert "min-height: 0" not in SETTINGS_CSS
    assert "min-height: 24px;" in SETTINGS_CSS
    assert "min-width: 24px;" in SETTINGS_CSS
    coarse_start = SETTINGS_CSS.index("@media (max-width: 768px), (pointer: coarse)")
    coarse_end = SETTINGS_CSS.index("@media (max-width: 700px)", coarse_start)
    coarse_block = SETTINGS_CSS[coarse_start:coarse_end]
    assert ".yt-chip-act" in coarse_block
    assert ".settings-jump-link" in coarse_block
    assert re.search(
        r"\.settings-jump-link\s*\{[^}]*min-height:\s*var\(--hit\)",
        coarse_block,
    )

    # AC-5: Every inline <script> in GET /settings passes node --check
    node = _node_bin()
    scripts = _extract_inline_scripts(html)
    assert scripts, "Expected inline <script> tags on /settings"
    for idx, script_body in enumerate(scripts):
        script_path = tmp_path / f"settings_inline_{idx}.js"
        script_path.write_text(script_body, encoding="utf-8")
        proc = subprocess.run(
            [node, "--check", str(script_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"Inline script #{idx} failed node --check:\n{proc.stderr}"


# ── 4. Behavioral JS execution in Node VM ──────────────────────────────────


def test_settings_js_runtime_behaviors_in_node(tmp_path):
    """Execute SETTINGS_JS in Node VM with a lightweight DOM + fetch mock to verify:
    - Dirty tracking across all 4 forms + single beforeunload guard
    - Semantic .form-msg.ok/.err and role='alert' vs 'status'
    - Live timezone preview for valid vs invalid IANA zones
    - Reset URLs to defaults marks dirty without mutating server
    - Non-mutating Send test alert with unsaved values (no PUT /api/settings/runtime)
    - Ops Health Enabled/Issues filter + Sync all enabled sequential summary
    - 2-step YouTube channel block arming + exact skipped count feedback
    """
    js_file = tmp_path / "settings_runtime.js"
    js_file.write_text(SETTINGS_JS, encoding="utf-8")

    harness = r"""
const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');

class ClassList {
  constructor(initial = '') {
    this._set = new Set(String(initial || '').split(/\s+/).filter(Boolean));
  }
  add(...names) { for (const n of names) if (n) this._set.add(n); }
  remove(...names) { for (const n of names) this._set.delete(n); }
  toggle(name, force) {
    const on = force === undefined ? !this._set.has(name) : Boolean(force);
    if (on) this._set.add(name); else this._set.delete(name);
    return on;
  }
  contains(name) { return this._set.has(name); }
  toString() { return Array.from(this._set).join(' '); }
}

class MockEl {
  constructor(tag, id = '', attrs = {}) {
    this.tagName = tag.toUpperCase();
    this.id = id;
    this.name = attrs.name || '';
    this.type = attrs.type || '';
    this.value = attrs.value != null ? String(attrs.value) : '';
    this.checked = Boolean(attrs.checked);
    this.disabled = Boolean(attrs.disabled);
    this.hidden = Boolean(attrs.hidden);
    this.textContent = attrs.textContent || '';
    this.placeholder = attrs.placeholder || '';
    this.href = attrs.href || '';
    this.title = '';
    this.style = {};
    this.dataset = {};
    this.attrs = { ...(attrs.attrs || {}) };
    this.children = [];
    this.listeners = {};
    this.classList = new ClassList(attrs.className || '');
    this._elements = [];
    this.focused = false;
  }
  get className() { return this.classList.toString(); }
  set className(v) { this.classList = new ClassList(v); }
  get elements() {
    const arr = this._elements.slice();
    for (const el of this._elements) {
      if (el.name) arr[el.name] = el;
    }
    return arr;
  }
  addField(el) { this._elements.push(el); this.appendChild(el); return el; }
  appendChild(child) {
    if (child && typeof child === 'object') child.parentNode = this;
    this.children.push(child);
    return child;
  }
  append(...nodes) { for (const n of nodes) this.appendChild(n); }
  replaceChildren(...nodes) {
    this.children = [];
    for (const n of nodes) this.appendChild(n);
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  dispatchEvent(type, ev = {}) {
    const event = { target: this, ...(ev || {}) };
    let cur = this;
    while (cur) {
      for (const fn of (cur.listeners && cur.listeners[type] || [])) fn(event);
      if (type !== 'input' && type !== 'change') break;
      cur = cur.parentNode || null;
    }
  }
  focus() { this.focused = true; }
  select() {}
  querySelector(sel) {
    if (sel === '.dirty-badge') return this._find(n => n.classList.contains('dirty-badge'));
    if (sel === 'button[type=submit]') return this._find(n => n.tagName === 'BUTTON' && n.type === 'submit');
    if (sel === 'option[value=""]') return this._find(n => n.tagName === 'OPTION' && n.value === '');
    return null;
  }
  _find(pred) {
    for (const ch of this.children) {
      if (pred(ch)) return ch;
      if (ch._find) {
        const hit = ch._find(pred);
        if (hit) return hit;
      }
    }
    return null;
  }
}

const byId = new Map();
function reg(el) { if (el.id) byId.set(el.id, el); return el; }

// Ops Health elements
const opsSummary = reg(new MockEl('span', 'ops-health-summary'));
const opsSyncAllBtn = reg(new MockEl('button', 'ops-sync-all-btn', { textContent: 'Sync all enabled' }));
const opsRefreshBtn = reg(new MockEl('button', 'ops-health-refresh', { textContent: 'Refresh status' }));
const opsFeedback = reg(new MockEl('p', 'ops-sync-feedback', { className: 'form-msg', attrs: { role: 'status' } }));
const opsFilterBtn = reg(new MockEl('button', 'ops-filter-active', { attrs: { 'aria-pressed': 'true' } }));
const opsFilterCount = reg(new MockEl('span', 'ops-filter-count'));
const opsTbody = reg(new MockEl('tbody', 'ops-health-tbody'));

// Runtime settings form
const runtimeForm = reg(new MockEl('form', 'runtime-settings-form'));
const plexIn = runtimeForm.addField(new MockEl('input', '', { name: 'plex_url', type: 'url' }));
const jfIn = runtimeForm.addField(new MockEl('input', '', { name: 'jellyfin_url', type: 'url' }));
const tautIn = runtimeForm.addField(new MockEl('input', '', { name: 'tautulli_url', type: 'url' }));
const tzIn = runtimeForm.addField(new MockEl('input', 'runtime-app-timezone', { name: 'app_timezone', type: 'text' }));
reg(tzIn);
const tzPreview = reg(new MockEl('span', 'tz-live-preview', { attrs: { 'aria-live': 'off' } }));
const tzInvalidAnnounce = reg(new MockEl('span', 'tz-invalid-announce', { attrs: { role: 'status', 'aria-live': 'polite' } }));
const runtimeSaveBtn = reg(new MockEl('button', 'runtime-save-btn', { type: 'submit', textContent: 'Save settings' }));
const runtimeResetBtn = reg(new MockEl('button', 'runtime-reset-urls-btn', { type: 'button' }));
const runtimeDirtyBadge = reg(new MockEl('span', 'runtime-dirty-badge', { className: 'dirty-badge', hidden: true }));
runtimeForm.appendChild(runtimeDirtyBadge);
const runtimeMsg = reg(new MockEl('span', 'runtime-settings-message', { className: 'form-msg' }));

// Alerts form
const alertsForm = reg(new MockEl('form', 'alerts-settings-form'));
const alertsEnabledIn = alertsForm.addField(new MockEl('input', '', { name: 'enabled', type: 'checkbox' }));
const whIn = alertsForm.addField(new MockEl('input', '', { name: 'webhook_url', type: 'url' }));
alertsForm.addField(new MockEl('select', '', { name: 'provider', value: 'auto' }));
const cdIn = alertsForm.addField(new MockEl('input', '', { name: 'cooldown_minutes', type: 'number', value: '60' }));
for (const flag of ['notify_tadoku_auth', 'notify_tadoku_canary', 'notify_integrations', 'notify_submit_failures']) {
  alertsForm.addField(new MockEl('input', '', { name: flag, type: 'checkbox', checked: true }));
}
const alertsDirtyBadge = reg(new MockEl('span', 'alerts-dirty-badge', { className: 'dirty-badge', hidden: true }));
alertsForm.appendChild(alertsDirtyBadge);
const alertsSaveBtn = reg(new MockEl('button', 'alerts-save-btn', { type: 'submit', textContent: 'Save alerts' }));
const alertsTestBtn = reg(new MockEl('button', 'alerts-test-btn', { type: 'button', textContent: 'Send test alert' }));
const alertsMsg = reg(new MockEl('span', 'alerts-settings-message', { className: 'form-msg' }));
const alertsLastState = reg(new MockEl('p', 'alerts-last-state'));

// YouTube rules form & channel inputs
const ytForm = reg(new MockEl('form', 'yt-rules-form'));
const ytReqJp = ytForm.addField(new MockEl('input', '', { name: 'require_japanese', type: 'checkbox' }));
ytForm.addField(new MockEl('input', '', { name: 'skip_music', type: 'checkbox' }));
ytForm.addField(new MockEl('input', '', { name: 'history_manual_auto_ready', type: 'checkbox', checked: true }));
const ytTadokuSel = ytForm.addField(new MockEl('select', 'yt-tadoku-default', { name: 'tadoku_default', value: '' }));
ytTadokuSel.appendChild(new MockEl('option', '', { value: '' }));
ytForm.addField(new MockEl('input', '', { name: 'viewer_allowlist', type: 'text' }));
const ytDirtyBadge = reg(new MockEl('span', 'yt-rules-dirty-badge', { className: 'dirty-badge', hidden: true }));
ytForm.appendChild(ytDirtyBadge);
const ytSaveBtn = reg(new MockEl('button', 'yt-rules-save-btn', { type: 'submit', textContent: 'Save YouTube rules' }));
reg(new MockEl('button', 'yt-rules-refresh', { type: 'button' }));
const ytMsg = reg(new MockEl('span', 'yt-rules-message', { className: 'form-msg' }));
for (const id of ['yt-trusted-list', 'yt-blocked-list', 'yt-allow-list', 'yt-learned-list']) reg(new MockEl('div', id));
for (const id of ['yt-add-trusted-id', 'yt-add-trusted-title', 'yt-add-allow-id', 'yt-add-allow-title']) reg(new MockEl('input', id));
for (const id of ['yt-add-trusted-btn', 'yt-add-allow-btn']) reg(new MockEl('button', id));
const ytBlockId = reg(new MockEl('input', 'yt-add-blocked-id'));
const ytBlockTitle = reg(new MockEl('input', 'yt-add-blocked-title'));
const ytBlockBtn = reg(new MockEl('button', 'yt-add-blocked-btn', { textContent: 'Block channel' }));

// Local AI form
const aiForm = reg(new MockEl('form', 'ai-settings-form'));
const aiLocalCb = aiForm.addField(new MockEl('input', '', { name: 'local_ai_enabled', type: 'checkbox' }));
aiForm.addField(new MockEl('input', '', { name: 'web_enabled', type: 'checkbox' }));
aiForm.addField(new MockEl('input', '', { name: 'auto_suggest_enabled', type: 'checkbox' }));
aiForm.addField(new MockEl('input', '', { name: 'model_path', type: 'text' }));
aiForm.addField(new MockEl('input', '', { name: 'minimum_similarity', type: 'number' }));
aiForm.addField(new MockEl('input', '', { name: 'query_prefix', type: 'text' }));
aiForm.addField(new MockEl('input', '', { name: 'document_prefix', type: 'text' }));
const aiSubmitBtn = new MockEl('button', '', { type: 'submit', disabled: true, textContent: 'Save settings' });
aiForm.appendChild(aiSubmitBtn);
const aiDirtyBadge = reg(new MockEl('span', 'ai-dirty-badge', { className: 'dirty-badge', hidden: true }));
aiForm.appendChild(aiDirtyBadge);
reg(new MockEl('fieldset', 'ai-model-fields'));
reg(new MockEl('p', 'ai-model-help'));
const aiMsg = reg(new MockEl('span', 'ai-settings-message', { className: 'form-msg' }));
reg(new MockEl('p', 'ai-worker-state'));
reg(new MockEl('button', 'ai-refresh'));
reg(new MockEl('input', 'ai-live', { type: 'checkbox', checked: false }));
reg(new MockEl('p', 'ai-activity-scope'));
reg(new MockEl('ul', 'ai-activity'));
reg(new MockEl('span', 'settings-tadoku-state'));

const fetchCalls = [];
let pendingDeferred = null;
function deferNextFetch() {
  let resolve, reject;
  const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
  pendingDeferred = { promise, resolve, reject };
  return pendingDeferred;
}
const mockIntegrations = [
  { name: 'gsm', label: 'GameSentenceMiner', category: 'poll', enabled: true, configured: true, status: 'healthy', last_run_at: '2026-12-20T10:00:00Z', last_error: null, detail: 'DB ready', can_sync: true },
  { name: 'steam', label: 'Steam', category: 'poll', enabled: true, configured: true, status: 'healthy', last_run_at: '2026-12-20T10:00:00Z', last_error: null, detail: '2 apps', can_sync: true },
  { name: 'hoshi', label: 'Hoshi Reader', category: 'poll', enabled: false, configured: false, status: 'disabled', last_run_at: null, last_error: null, detail: 'Hoshi disabled', can_sync: true },
  { name: 'youtube', label: 'YouTube Extension', category: 'webhook', enabled: true, configured: true, status: 'healthy', last_run_at: '2026-12-20T11:00:00Z', last_error: null, detail: 'Extension webhook active', can_sync: false },
  { name: 'asbplayer', label: 'asbplayer', category: 'webhook', enabled: true, configured: false, status: 'unconfigured', last_run_at: null, last_error: null, detail: 'Webhook receiver available', can_sync: false },
];

async function mockFetch(url, opts = {}) {
  const method = (opts && opts.method) || 'GET';
  const body = opts && opts.body ? JSON.parse(opts.body) : null;
  fetchCalls.push({ url, method, body });

  const jsonResp = (data, status = 200) => ({
    ok: status >= 200 && status < 300,
    status,
    async json() { return data; },
  });

  if (url === '/api/health/integrations') {
    return jsonResp({ ok: true, unhealthy_count: 0, integrations: mockIntegrations });
  }
  if (url === '/api/settings/runtime' && method === 'GET') {
    return jsonResp({
      plex_url: 'https://tail.ts.net:32400/web',
      jellyfin_url: 'http://127.0.0.1:8096',
      tautulli_url: 'http://127.0.0.1:8181',
      defaults: { plex_url: 'http://127.0.0.1:32400/web', jellyfin_url: 'http://127.0.0.1:8096', tautulli_url: 'http://127.0.0.1:8181' },
      overrides: { plex_url: 'https://tail.ts.net:32400/web', jellyfin_url: '', tautulli_url: '' },
      app_timezone: 'Asia/Tokyo',
      alerts: {
        enabled: true,
        webhook_url: 'https://ntfy.sh/saved-topic',
        provider: 'ntfy',
        cooldown_minutes: 60,
        notify_tadoku_auth: true,
        notify_tadoku_canary: true,
        notify_integrations: true,
        notify_submit_failures: true,
      },
      alerts_state: { last_sent_at: null, last_error: '', last_source: '' },
    });
  }
  if (url === '/api/settings/runtime' && method === 'PUT') {
    if (pendingDeferred) {
      const d = pendingDeferred;
      pendingDeferred = null;
      return d.promise;
    }
    return jsonResp({
      plex_url: body.plex_url || 'http://127.0.0.1:32400/web',
      jellyfin_url: body.jellyfin_url || 'http://127.0.0.1:8096',
      tautulli_url: body.tautulli_url || 'http://127.0.0.1:8181',
      defaults: { plex_url: 'http://127.0.0.1:32400/web', jellyfin_url: 'http://127.0.0.1:8096', tautulli_url: 'http://127.0.0.1:8181' },
      overrides: { plex_url: body.plex_url || '', jellyfin_url: body.jellyfin_url || '', tautulli_url: body.tautulli_url || '' },
      app_timezone: body.app_timezone || 'Asia/Tokyo',
      alerts: body.alerts || { enabled: true, webhook_url: 'https://ntfy.sh/saved-topic', provider: 'ntfy', cooldown_minutes: 60 },
      alerts_state: { last_sent_at: null, last_error: '', last_source: '' },
    });
  }
  if (url === '/api/settings/youtube-rules' && method === 'PUT') {
    if (pendingDeferred) {
      const d = pendingDeferred;
      pendingDeferred = null;
      return d.promise;
    }
    return jsonResp({
      require_japanese: Boolean(body.require_japanese),
      skip_music: Boolean(body.skip_music),
      history_manual_auto_ready: Boolean(body.history_manual_auto_ready),
      tadoku_default_override: body.tadoku_default || '',
      yaml_defaults: { tadoku_default: 'pending' },
      viewer_allowlist: body.viewer_allowlist || [],
      trusted_channels: [],
      channel_blocklist: [],
      channel_allowlist: [],
      learned_jp_channel_details: [],
      channel_labels: {},
    });
  }
  if (url === '/api/alerts/test' && method === 'POST') {
    return jsonResp({ ok: true, sent: true, provider: 'discord', status_code: 204, unsaved_override: Boolean(body) });
  }
  if (url === '/api/ops/sync/gsm' && method === 'POST') {
    return jsonResp({ ok: true, source: 'gsm', message: 'gsm synced' });
  }
  if (url === '/api/ops/sync/steam' && method === 'POST') {
    return jsonResp({ ok: false, source: 'steam', message: 'Steam 503' });
  }
  if (url === '/api/settings/youtube-rules' && method === 'GET') {
    return jsonResp({
      require_japanese: false,
      skip_music: false,
      history_manual_auto_ready: true,
      tadoku_default_override: '',
      yaml_defaults: { tadoku_default: 'pending' },
      viewer_allowlist: [],
      trusted_channels: [],
      channel_blocklist: [],
      channel_allowlist: [],
      learned_jp_channel_details: [],
      channel_labels: {},
    });
  }
  if (url === '/api/settings/youtube-channel-rule' && method === 'POST') {
    return jsonResp({
      ok: true,
      action: body.action,
      channel_id: body.channel_id,
      channel_title: body.channel_title || 'Noisy Channel',
      skipped_count: 3,
      rules: {
        require_japanese: false,
        skip_music: false,
        history_manual_auto_ready: true,
        tadoku_default_override: '',
        yaml_defaults: { tadoku_default: 'pending' },
        viewer_allowlist: [],
        trusted_channels: [],
        channel_blocklist: [body.channel_id],
        channel_allowlist: [],
        learned_jp_channel_details: [],
        channel_labels: { [body.channel_id]: body.channel_title || 'Noisy Channel' },
      },
    });
  }
  if (url === '/api/settings/local-ai' && method === 'GET') {
    return jsonResp({
      options: { local_ai_enabled: false, web_enabled: true, auto_suggest_enabled: false },
      worker: { online: false, busy: false, enabled: false, settings_supported: false, config: null, config_digest: '', activity: [] },
      activity: [],
      activity_scope: 'recent',
    });
  }
  if (url === '/api/settings/local-ai' && method === 'PUT') {
    if (pendingDeferred) {
      const d = pendingDeferred;
      pendingDeferred = null;
      return d.promise;
    }
    return jsonResp({
      options: { local_ai_enabled: body.local_ai_enabled, web_enabled: body.web_enabled, auto_suggest_enabled: body.auto_suggest_enabled },
      worker: { online: false, busy: false, enabled: false, settings_supported: false, config: null, config_digest: '', activity: [] },
      activity: [],
      activity_scope: 'recent',
    });
  }
  if (url === '/api/tadoku/settings') {
    return jsonResp({ session_status: 'ok', contest: { name: 'Dec 2026' } });
  }
  return jsonResp({ detail: 'not found' }, 404);
}

const windowListeners = {};
const registeredIntervals = [];
const sandbox = {
  console,
  Set,
  Map,
  Date,
  Intl,
  URL,
  JSON,
  Array,
  Object,
  Number,
  Boolean,
  String,
  Error,
  encodeURIComponent,
  setTimeout: () => 1,
  clearTimeout: () => {},
  setInterval: (fn, ms) => {
    registeredIntervals.push({ fn, ms });
    return registeredIntervals.length;
  },
  fetch: mockFetch,
  navigator: { clipboard: { writeText: async () => {} } },
  document: {
    hidden: false,
    body: new MockEl('body'),
    getElementById: id => byId.get(id) || null,
    createElement: tag => new MockEl(tag),
    querySelectorAll: () => [],
    execCommand: () => true,
  },
  window: null,
};
sandbox.window = {
  location: { origin: 'http://127.0.0.1:8000' },
  litEsc: v => String(v == null ? '' : v),
  addEventListener(type, fn) { (windowListeners[type] ||= []).push(fn); },
};

(async () => {
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), sandbox);
  // Wait for initial async fetches to settle
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));

  // 1. Only a single beforeunload handler registered; clean forms do NOT trigger warning
  assert.equal((windowListeners.beforeunload || []).length, 1);
  let unloadPrevented = false;
  windowListeners.beforeunload[0]({ preventDefault() { unloadPrevented = true; }, returnValue: undefined });
  assert.equal(unloadPrevented, false);

  // 2. Live timezone preview shows valid time for Asia/Tokyo with aria-live="off",
  // announces invalid TZ once on transition, and 1-second clock tick NEVER sets aria-live="polite" or role="alert"
  const tzTickInterval = registeredIntervals.find(i => i.ms === 1000);
  assert.ok(tzTickInterval, 'Expected 1000ms timezone preview interval');
  assert.equal(tzPreview.classList.contains('ok'), true);
  assert.match(tzPreview.textContent, /Local time:/);
  assert.equal(tzPreview.getAttribute('aria-live'), 'off');
  assert.equal(tzPreview.getAttribute('role'), null);
  assert.equal(tzInvalidAnnounce.textContent, '');
  // Running the 1-second tick multiple times never promotes #tz-live-preview to polite/alert
  tzTickInterval.fn();
  tzTickInterval.fn();
  assert.equal(tzPreview.getAttribute('aria-live'), 'off');
  assert.equal(tzPreview.getAttribute('role'), null);
  assert.equal(tzInvalidAnnounce.textContent, '');

  tzIn.value = 'Mars/Olympus';
  tzIn.dispatchEvent('input');
  runtimeForm.dispatchEvent('input');
  assert.equal(tzPreview.classList.contains('err'), true);
  assert.match(tzPreview.textContent, /Invalid IANA timezone/);
  assert.equal(tzPreview.getAttribute('aria-live'), 'off');
  assert.equal(tzPreview.getAttribute('role'), null);
  assert.match(tzInvalidAnnounce.textContent, /Invalid IANA timezone: "Mars\/Olympus"/);
  // Subsequent 1-second ticks while invalid MUST NOT re-announce or toggle aria-live/role on #tz-live-preview
  tzInvalidAnnounce.textContent = '';
  tzTickInterval.fn();
  tzTickInterval.fn();
  assert.equal(tzPreview.getAttribute('aria-live'), 'off');
  assert.equal(tzPreview.getAttribute('role'), null);
  assert.equal(tzInvalidAnnounce.textContent, '');
  assert.equal(runtimeForm.classList.contains('is-dirty'), true);
  assert.equal(runtimeDirtyBadge.hidden, false);

  // beforeunload now warns
  unloadPrevented = false;
  windowListeners.beforeunload[0]({ preventDefault() { unloadPrevented = true; }, returnValue: undefined });
  assert.equal(unloadPrevented, true);

  // Restore timezone -> runtime form clean again and invalid announcement cleared
  tzIn.value = 'Asia/Tokyo';
  tzIn.dispatchEvent('input');
  runtimeForm.dispatchEvent('input');
  assert.equal(tzInvalidAnnounce.textContent, '');
  assert.equal(tzPreview.getAttribute('aria-live'), 'off');
  assert.equal(runtimeForm.classList.contains('is-dirty'), false);
  assert.equal(runtimeDirtyBadge.hidden, true);

  // 3. Reset URLs to defaults clears plex_url and marks runtime form dirty WITHOUT PUTting
  const putsBeforeReset = fetchCalls.filter(c => c.method === 'PUT').length;
  assert.equal(plexIn.value, 'https://tail.ts.net:32400/web');
  runtimeResetBtn.onclick();
  assert.equal(plexIn.value, '');
  assert.equal(runtimeForm.classList.contains('is-dirty'), true);
  assert.equal(runtimeDirtyBadge.hidden, false);
  assert.equal(fetchCalls.filter(c => c.method === 'PUT').length, putsBeforeReset);

  // Saving runtime form clears dirty state and applies semantic ok styling
  await runtimeForm.onsubmit({ preventDefault() {} });
  assert.equal(runtimeForm.classList.contains('is-dirty'), false);
  assert.equal(runtimeDirtyBadge.hidden, true);
  assert.equal(runtimeMsg.classList.contains('ok'), true);
  assert.equal(runtimeMsg.getAttribute('role'), 'status');

  // 4. Non-mutating test alert while alerts form is dirty (NO PUT /api/settings/runtime!)
  whIn.value = 'https://discord.com/api/webhooks/1/unsaved';
  alertsForm.dispatchEvent('input');
  assert.equal(alertsForm.classList.contains('is-dirty'), true);
  assert.equal(alertsDirtyBadge.hidden, false);
  const putsBeforeTest = fetchCalls.filter(c => c.url === '/api/settings/runtime' && c.method === 'PUT').length;
  await alertsTestBtn.onclick();
  const putsAfterTest = fetchCalls.filter(c => c.url === '/api/settings/runtime' && c.method === 'PUT').length;
  assert.equal(putsAfterTest, putsBeforeTest, 'Send test alert must NEVER silently PUT /api/settings/runtime');
  const testCall = fetchCalls.filter(c => c.url === '/api/alerts/test').pop();
  assert.equal(testCall.body.alerts.webhook_url, 'https://discord.com/api/webhooks/1/unsaved');
  assert.match(alertsMsg.textContent, /Tested unsaved values — click Save alerts to persist/);
  assert.equal(alertsMsg.classList.contains('ok'), true);
  assert.equal(alertsForm.classList.contains('is-dirty'), true, 'Form must stay dirty until Save alerts is clicked');

  // Revert alerts form cleanly
  whIn.value = 'https://ntfy.sh/saved-topic';
  alertsForm.dispatchEvent('input');
  assert.equal(alertsForm.classList.contains('is-dirty'), false);

  // 5. Ops Health Enabled/Issues filter toggle (4 enabled shown initially, 5 total when toggled off)
  assert.equal(opsFilterBtn.getAttribute('aria-pressed'), 'true');
  assert.equal(opsTbody.children.length, 4);
  assert.match(opsFilterCount.textContent, /Showing 4 of 5/);
  opsFilterBtn.onclick();
  assert.equal(opsFilterBtn.getAttribute('aria-pressed'), 'false');
  assert.equal(opsTbody.children.length, 5);

  // 6. Sync all enabled runs sequentially for enabled syncable sources (gsm, steam; skips disabled hoshi)
  await opsSyncAllBtn.onclick();
  const syncUrls = fetchCalls.filter(c => c.url.startsWith('/api/ops/sync/')).map(c => c.url);
  assert.deepEqual(syncUrls, ['/api/ops/sync/gsm', '/api/ops/sync/steam']);
  assert.match(opsFeedback.textContent, /1 succeeded, 1 failed/);
  assert.equal(opsFeedback.classList.contains('err'), true);
  assert.equal(opsFeedback.getAttribute('role'), 'alert');
  assert.equal(opsSyncAllBtn.disabled, false);

  // 7. Dirty tracking on yt-rules-form & ai-settings-form + 2-step block channel arming
  ytReqJp.checked = true;
  ytForm.dispatchEvent('change');
  assert.equal(ytForm.classList.contains('is-dirty'), true);
  assert.equal(ytDirtyBadge.hidden, false);

  // Empty block channel input sets semantic error + role="alert"
  ytBlockId.value = '';
  await ytBlockBtn.onclick();
  assert.equal(ytMsg.classList.contains('err'), true);
  assert.equal(ytMsg.getAttribute('role'), 'alert');

  ytBlockId.value = 'UCnoisy1234567890';
  ytBlockTitle.value = 'Noisy Channel';
  // Click 1 arms without posting
  await ytBlockBtn.onclick();
  assert.equal(ytBlockBtn.classList.contains('is-armed'), true);
  assert.match(ytMsg.textContent, /skip any pending Inbox videos/i);
  assert.equal(fetchCalls.filter(c => c.url === '/api/settings/youtube-channel-rule').length, 0);
  // Click 2 executes block with skip_pending: true and reports exact skipped count while preserving dirty ytForm!
  await ytBlockBtn.onclick();
  const blockCalls = fetchCalls.filter(c => c.url === '/api/settings/youtube-channel-rule');
  assert.equal(blockCalls.length, 1);
  assert.equal(blockCalls[0].body.action, 'block');
  assert.equal(blockCalls[0].body.skip_pending, true);
  assert.match(ytMsg.textContent, /3 pending Inbox videos skipped/);
  assert.equal(ytMsg.classList.contains('ok'), true);
  assert.equal(ytForm.classList.contains('is-dirty'), true, 'Chip mutation must not clobber unsaved yt-rules-form edits');
  // Post-block message includes a safe clickable <a href="/queue">Review Inbox →</a> DOM node!
  const inboxLink = ytMsg.children.find(ch => ch.tagName === 'A');
  assert.ok(inboxLink, 'Expected clickable Review Inbox link after blocking channel with skipped videos');
  assert.equal(inboxLink.href, '/queue');
  assert.equal(inboxLink.textContent, 'Review Inbox →');

  // 8. Inline validation on #runtime-settings-form (novalidate + aria-invalid + focus + clear on input)
  const putsBeforeInvalid = fetchCalls.filter(c => c.url === '/api/settings/runtime' && c.method === 'PUT').length;
  plexIn.value = 'ftp://not-http.example';
  plexIn.focused = false;
  await runtimeForm.onsubmit({ preventDefault() {} });
  assert.equal(fetchCalls.filter(c => c.url === '/api/settings/runtime' && c.method === 'PUT').length, putsBeforeInvalid);
  assert.equal(plexIn.getAttribute('aria-invalid'), 'true');
  assert.equal(plexIn.focused, true);
  assert.equal(runtimeMsg.classList.contains('err'), true);
  assert.equal(runtimeMsg.getAttribute('role'), 'alert');
  assert.match(runtimeMsg.textContent, /Plex URL.*http:\/\//);
  // Clearing aria-invalid on input
  plexIn.value = 'https://plex.tail.ts.net';
  plexIn.dispatchEvent('input');
  assert.equal(plexIn.getAttribute('aria-invalid'), null);

  // Invalid timezone rejected inline with aria-invalid="true"
  tzIn.value = 'Mars/Olympus';
  tzIn.focused = false;
  await runtimeForm.onsubmit({ preventDefault() {} });
  assert.equal(fetchCalls.filter(c => c.url === '/api/settings/runtime' && c.method === 'PUT').length, putsBeforeInvalid);
  assert.equal(tzIn.getAttribute('aria-invalid'), 'true');
  assert.equal(tzIn.focused, true);
  tzIn.value = 'Asia/Tokyo';
  tzIn.dispatchEvent('input');
  assert.equal(tzIn.getAttribute('aria-invalid'), null);

  // 9. Inline validation on #alerts-settings-form (enabled + blank URL, bad scheme, bad cooldown)
  alertsEnabledIn.checked = true;
  whIn.value = '';
  whIn.focused = false;
  await alertsForm.onsubmit({ preventDefault() {} });
  assert.equal(fetchCalls.filter(c => c.url === '/api/settings/runtime' && c.method === 'PUT').length, putsBeforeInvalid);
  assert.equal(whIn.getAttribute('aria-invalid'), 'true');
  assert.equal(whIn.focused, true);
  assert.equal(alertsMsg.classList.contains('err'), true);
  assert.equal(alertsMsg.getAttribute('role'), 'alert');

  whIn.value = 'javascript:alert(1)';
  whIn.dispatchEvent('input');
  assert.equal(whIn.getAttribute('aria-invalid'), null);
  await alertsForm.onsubmit({ preventDefault() {} });
  assert.equal(whIn.getAttribute('aria-invalid'), 'true');
  whIn.value = 'https://ntfy.sh/valid-topic';
  whIn.dispatchEvent('input');
  assert.equal(whIn.getAttribute('aria-invalid'), null);

  cdIn.value = '0';
  cdIn.focused = false;
  await alertsForm.onsubmit({ preventDefault() {} });
  assert.equal(cdIn.getAttribute('aria-invalid'), 'true');
  assert.equal(cdIn.focused, true);
  cdIn.value = '60';
  cdIn.dispatchEvent('input');
  assert.equal(cdIn.getAttribute('aria-invalid'), null);

  // 10. Busy submit locks ("Saving…", disabled, aria-busy="true") & finally restoration across all 4 forms
  // 10a. #runtime-settings-form (success)
  const rtDef = deferNextFetch();
  const rtSubmitP = runtimeForm.onsubmit({ preventDefault() {} });
  assert.equal(runtimeSaveBtn.disabled, true);
  assert.equal(runtimeSaveBtn.getAttribute('aria-busy'), 'true');
  assert.equal(runtimeSaveBtn.textContent, 'Saving…');
  rtDef.resolve({
    ok: true,
    status: 200,
    async json() {
      return {
        plex_url: 'https://plex.tail.ts.net',
        jellyfin_url: 'http://127.0.0.1:8096',
        tautulli_url: 'http://127.0.0.1:8181',
        defaults: { plex_url: 'http://127.0.0.1:32400/web', jellyfin_url: 'http://127.0.0.1:8096', tautulli_url: 'http://127.0.0.1:8181' },
        overrides: { plex_url: 'https://plex.tail.ts.net', jellyfin_url: '', tautulli_url: '' },
        app_timezone: 'Asia/Tokyo',
        alerts: { enabled: true, webhook_url: 'https://ntfy.sh/valid-topic', provider: 'ntfy', cooldown_minutes: 60 },
        alerts_state: { last_sent_at: null, last_error: '', last_source: '' },
      };
    },
  });
  await rtSubmitP;
  assert.equal(runtimeSaveBtn.disabled, false);
  assert.equal(runtimeSaveBtn.getAttribute('aria-busy'), null);
  assert.equal(runtimeSaveBtn.textContent, 'Save settings');

  // 10b. #alerts-settings-form (HTTP 500 error -> finally restores cleanly)
  const alDef = deferNextFetch();
  const alSubmitP = alertsForm.onsubmit({ preventDefault() {} });
  assert.equal(alertsSaveBtn.disabled, true);
  assert.equal(alertsSaveBtn.getAttribute('aria-busy'), 'true');
  assert.equal(alertsSaveBtn.textContent, 'Saving…');
  alDef.resolve({ ok: false, status: 500, async json() { return { detail: 'alert write failed' }; } });
  await alSubmitP;
  assert.equal(alertsSaveBtn.disabled, false);
  assert.equal(alertsSaveBtn.getAttribute('aria-busy'), null);
  assert.equal(alertsSaveBtn.textContent, 'Save alerts');
  assert.equal(alertsMsg.classList.contains('err'), true);

  // 10c. #yt-rules-form (success + clears old Inbox link cleanly)
  const ytDef = deferNextFetch();
  const ytSubmitP = ytForm.onsubmit({ preventDefault() {} });
  assert.equal(ytSaveBtn.disabled, true);
  assert.equal(ytSaveBtn.getAttribute('aria-busy'), 'true');
  assert.equal(ytSaveBtn.textContent, 'Saving…');
  ytDef.resolve({
    ok: true,
    status: 200,
    async json() {
      return {
        require_japanese: true,
        skip_music: false,
        history_manual_auto_ready: true,
        tadoku_default_override: '',
        yaml_defaults: { tadoku_default: 'pending' },
        viewer_allowlist: [],
        trusted_channels: [],
        channel_blocklist: [],
        channel_allowlist: [],
        learned_jp_channel_details: [],
        channel_labels: {},
      };
    },
  });
  await ytSubmitP;
  assert.equal(ytSaveBtn.disabled, false);
  assert.equal(ytSaveBtn.getAttribute('aria-busy'), null);
  assert.equal(ytSaveBtn.textContent, 'Save YouTube rules');
  assert.equal(ytMsg.children.length, 0);

  // 10d. #ai-settings-form dirty -> busy submit lock -> clean restore
  aiLocalCb.checked = true;
  aiForm.dispatchEvent('change');
  assert.equal(aiForm.classList.contains('is-dirty'), true);
  assert.equal(aiDirtyBadge.hidden, false);
  const aiDef = deferNextFetch();
  const aiSubmitP = aiForm.onsubmit({ preventDefault() {} });
  assert.equal(aiSubmitBtn.disabled, true);
  assert.equal(aiSubmitBtn.getAttribute('aria-busy'), 'true');
  assert.equal(aiSubmitBtn.textContent, 'Saving…');
  aiDef.resolve({
    ok: true,
    status: 200,
    async json() {
      return {
        options: { local_ai_enabled: true, web_enabled: true, auto_suggest_enabled: false },
        worker: { online: false, busy: false, enabled: false, settings_supported: false, config: null, config_digest: '', activity: [] },
        activity: [],
        activity_scope: 'recent',
      };
    },
  });
  await aiSubmitP;
  assert.equal(aiSubmitBtn.disabled, false);
  assert.equal(aiSubmitBtn.getAttribute('aria-busy'), null);
  assert.equal(aiSubmitBtn.textContent, 'Save settings');
  assert.equal(aiForm.classList.contains('is-dirty'), false);
  assert.equal(aiDirtyBadge.hidden, true);
  assert.equal(aiMsg.classList.contains('ok'), true);

  console.log('ALL_SETTINGS_JS_BEHAVIORS_OK');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""

    proc = subprocess.run(
        [_node_bin(), "-e", harness, str(js_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Node runtime harness failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "ALL_SETTINGS_JS_BEHAVIORS_OK" in proc.stdout
