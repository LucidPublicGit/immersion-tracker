"""Tests for Quick Log ergonomics: Continue immersing + Log cards, duration chips, and repeat-last."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.web.styles import SHARED_CSS, nav_html


def _find_node() -> str | None:
    node_bin = shutil.which("node") or "/Users/lucid/.local/node/bin/node"
    if node_bin and Path(node_bin).exists():
        return node_bin
    return None


def test_dashboard_renders_continue_immersing_quick_log_hooks(client):
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text

    # AGENTS.md: /progress stays hidden from topbar
    assert 'href="/progress"' not in html
    assert "href='/progress'" not in html

    # Currently Immersing + Log button and openQuickLog prefill hooks
    for needle in (
        'id="dash-active-works-section"',
        'id="active-works-list"',
        'class="active-work-log-btn"',
        'aria-label="Log another session for ',
        "+ Log</button>",
        "window.openQuickLog(prefill)",
        "series_key: w.series_key || ''",
        "content_type: w.content_type || 'anime'",
    ):
        assert needle in html, f"Missing expected Currently Immersing hook: {needle}"


def test_quick_log_html_has_duration_chips_repeat_last_and_prefill_helper():
    html = nav_html(active="home")

    # AGENTS.md: /progress stays hidden from topbar
    assert 'href="/progress"' not in html
    assert "href='/progress'" not in html

    # Duration chips (+15m, +24m, +30m, +60m) with accessible aria-labels
    for needle in (
        'id="fab-ql-dur-chips"',
        'data-add-min="15"',
        'aria-label="Add 15 minutes">+15m</button>',
        'data-add-min="24"',
        'aria-label="Add 24 minutes (anime episode)"',
        ">+24m</button>",
        'data-add-min="30"',
        'aria-label="Add 30 minutes">+30m</button>',
        'data-add-min="60"',
        'aria-label="Add 60 minutes">+60m</button>',
        "syncDurationChips",
    ):
        assert needle in html, f"Missing expected duration chip token: {needle}"

    # Repeat last button & localStorage persistence
    for needle in (
        'id="ql-repeat-last"',
        "↻ Repeat last",
        "lit:lastQuickLog",
        "loadLastQuickLog",
        "saveLastQuickLog",
        "syncRepeatLastBtn",
    ):
        assert needle in html, f"Missing expected Repeat Last token: {needle}"

    # window.openQuickLog prefill support (title, content_type, series_key, season/episode, notes, hydration)
    for needle in (
        "window.openQuickLog = function(prefill)",
        "prefill.series_key",
        "prefill.season_number",
        "prefill.episode_number",
        "prefill.notes",
        "hydratePrefillFromSeries",
        "nextPosition(p, ct)",
    ):
        assert needle in html, f"Missing expected openQuickLog prefill token: {needle}"

    # Shared CSS styles for chips and repeat button
    for css_needle in (
        ".ql-dur-chips",
        ".ql-dur-chip",
        ".ql-repeat-btn",
    ):
        assert css_needle in SHARED_CSS, f"Missing expected CSS rule: {css_needle}"


def test_extracted_js_from_styles_and_pages_passes_node_check(client, tmp_path):
    node_bin = _find_node()
    if not node_bin:
        pytest.skip("node binary not available")

    # 1. nav_html() script from app/web/styles.py
    nav = nav_html(active="home")
    nav_scripts = re.findall(r"<script>(.*?)</script>", nav, re.S)
    assert len(nav_scripts) == 1
    nav_js = tmp_path / "nav_styles.js"
    nav_js.write_text(nav_scripts[0], encoding="utf-8")
    res_nav = subprocess.run([node_bin, "--check", str(nav_js)], capture_output=True, text=True)
    assert res_nav.returncode == 0, f"styles.py nav_html JS failed node --check:\n{res_nav.stderr}"

    # 2. All inline <script> blocks on `/` (app/web/pages.py + nav_html)
    resp = client.get("/")
    assert resp.status_code == 200
    page_scripts = re.findall(r"<script>(.*?)</script>", resp.text, re.S)
    assert len(page_scripts) >= 2
    for idx, src in enumerate(page_scripts):
        js_file = tmp_path / f"dashboard_script_{idx}.js"
        js_file.write_text(src, encoding="utf-8")
        res = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
        assert res.returncode == 0, f"dashboard script #{idx} failed node --check:\n{res.stderr}"
