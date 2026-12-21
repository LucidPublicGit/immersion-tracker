"""WCAG accessibility tests for /logs: sortable header buttons, mobile sort control, and Duplicates drawer focus trap."""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from app.web.logs_ui import LOGS_CSS, LOGS_JS


def test_logs_renders_accessible_sort_headers_and_styles(client):
    """GET /logs renders 200 OK with <button class="th-sort-btn"> inside <th aria-sort=...> and focus-visible styling."""
    r = client.get("/logs")
    assert r.status_code == 200
    html = r.text

    # No legacy mouse-only <th data-sort="..."> headers
    assert not re.search(r"<th\b[^>]*\bdata-sort=", html)

    # Every sortable column uses <th ... aria-sort="..."><button type="button" class="th-sort-btn" data-sort="...">
    sort_headers = re.findall(
        r'<th\b[^>]*\baria-sort="(none|ascending|descending)"[^>]*>'
        r'<button type="button" class="th-sort-btn" data-sort="([^"]+)">'
        r'.*?<span class="sort-ind" aria-hidden="true">[^<]*</span></button></th>',
        html,
    )
    keys = [key for _, key in sort_headers]
    expected_keys = [
        "id",
        "timestamp",
        "content_type",
        "title",
        "ep",
        "amount",
        "activity",
        "source",
        "tadoku_status",
        "tadoku_mode",
        "tadoku_score_estimate",
    ]
    assert keys == expected_keys

    # Default sort is timestamp descending
    by_key = {key: aria for aria, key in sort_headers}
    assert by_key["timestamp"] == "descending"
    for k in expected_keys:
        if k != "timestamp":
            assert by_key[k] == "none"

    # CSS styles .th-sort-btn cleanly and provides a clear :focus-visible outline
    assert ".th-sort-btn" in LOGS_CSS
    assert ".th-sort-btn:focus-visible" in LOGS_CSS
    assert "outline:" in LOGS_CSS


def test_logs_renders_mobile_sort_dropdown(client):
    """GET /logs renders an accessible mobile sort dropdown synced with desktop sort headers."""
    r = client.get("/logs")
    assert r.status_code == 200
    html = r.text

    assert '<label for="f-sort-mobile">Sort</label>' in html
    assert '<select id="f-sort-mobile">' in html
    for opt_val in (
        "timestamp:desc",
        "timestamp:asc",
        "title:asc",
        "amount:desc",
        "content_type:asc",
        "source:asc",
    ):
        assert f'value="{opt_val}"' in html

    # Mobile media query reveals the control when table headers are hidden
    assert ".mobile-sort-field" in LOGS_CSS
    assert "syncMobileSort" in LOGS_JS


def test_duplicates_drawer_focus_trap_and_restoration_present(client):
    """GET /logs includes Duplicates drawer dialog semantics, focus trap, and focus restoration."""
    r = client.get("/logs")
    assert r.status_code == 200
    html = r.text

    assert 'id="dup-overlay"' in html
    assert 'id="dup-body" role="dialog" aria-modal="true"' in html

    # Focus recording, focus on open, Tab trap, and focus restoration
    assert "_dupReturnFocus = document.activeElement" in LOGS_JS
    assert "body.querySelector('.drawer-close')" in LOGS_JS
    assert "trapDrawerTab(ev, document.getElementById('dup-body'))" in LOGS_JS
    assert "trapDrawerTab(ev, document.getElementById('edit-body'))" in LOGS_JS
    assert "_dupReturnFocus.focus()" in LOGS_JS
    assert "ev.target.id === 'dup-overlay') closeDuplicatesModal()" in LOGS_JS


def test_logs_extracted_scripts_pass_node_check(client):
    """All inline <script> blocks rendered by /logs pass `node --check`."""
    r = client.get("/logs")
    assert r.status_code == 200
    scripts = re.findall(r"<script(?:\s[^>]*)?>([\s\S]*?)</script>", r.text)
    assert scripts, "Expected at least one <script> block in /logs"

    with tempfile.TemporaryDirectory() as tmpdir:
        for idx, script_body in enumerate(scripts):
            if not script_body.strip():
                continue
            p = Path(tmpdir) / f"logs_script_{idx}.js"
            p.write_text(script_body, encoding="utf-8")
            res = subprocess.run(
                ["node", "--check", str(p)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0, f"Script #{idx} failed node --check:\n{res.stderr}"


def test_trap_drawer_tab_wraps_focus_forward_and_backward():
    """trapDrawerTab delegates to window.litTrapFocus when present and uses getComputedStyle in fallback."""
    start = LOGS_JS.index("function trapDrawerTab(ev, container){")
    end = LOGS_JS.index("document.addEventListener('keydown'", start)
    helper_js = LOGS_JS[start:end]

    assert "window.litTrapFocus(container, ev)" in helper_js
    assert "offsetParent" not in helper_js
    assert "getComputedStyle" in helper_js

    script = (
        helper_js
        + r"""
const assert = require('node:assert/strict');

function makeBtn(name, { disabled = false, display = 'block', visibility = 'visible', offsetParent = null } = {}) {
  return {
    name,
    disabled,
    offsetParent,
    _style: { display, visibility },
    focused: false,
    focus() { this.focused = true; global.document.activeElement = this; },
  };
}

global.getComputedStyle = (el) => el._style || { display: 'block', visibility: 'visible' };

// Note: offsetParent is null on all buttons (simulating position: fixed drawer)
const first = makeBtn('close');
const mid = makeBtn('swap');
const disabledBtn = makeBtn('disabled', { disabled: true });
const displayNoneBtn = makeBtn('hidden-display', { display: 'none' });
const visibilityHiddenBtn = makeBtn('hidden-vis', { visibility: 'hidden' });
const last = makeBtn('merge');
const outside = makeBtn('trigger');

const container = {
  querySelectorAll() { return [first, mid, disabledBtn, displayNoneBtn, visibilityHiddenBtn, last]; },
  contains(el) { return el === first || el === mid || el === last; },
};

global.document = { activeElement: last };

// Forward Tab on last -> wraps to first (even with offsetParent === null)
let prevented = false;
trapDrawerTab({ key: 'Tab', shiftKey: false, preventDefault() { prevented = true; } }, container);
assert.equal(prevented, true);
assert.equal(document.activeElement, first);

// Shift+Tab on first -> wraps to last (skipping disabled/display:none/visibility:hidden)
prevented = false;
trapDrawerTab({ key: 'Tab', shiftKey: true, preventDefault() { prevented = true; } }, container);
assert.equal(prevented, true);
assert.equal(document.activeElement, last);

// Tab on middle -> does not preventDefault
document.activeElement = mid;
prevented = false;
trapDrawerTab({ key: 'Tab', shiftKey: false, preventDefault() { prevented = true; } }, container);
assert.equal(prevented, false);
assert.equal(document.activeElement, mid);

// Focus escaped outside container -> Tab pulls back to first, Shift+Tab to last
document.activeElement = outside;
prevented = false;
trapDrawerTab({ key: 'Tab', shiftKey: false, preventDefault() { prevented = true; } }, container);
assert.equal(prevented, true);
assert.equal(document.activeElement, first);

document.activeElement = outside;
prevented = false;
trapDrawerTab({ key: 'Tab', shiftKey: true, preventDefault() { prevented = true; } }, container);
assert.equal(prevented, true);
assert.equal(document.activeElement, last);

// Delegates to window.litTrapFocus(container, ev) when available
let delegated = null;
global.window = {
  litTrapFocus(c, e) {
    delegated = { c, e };
  },
};
const tabEv = { key: 'Tab', shiftKey: false, preventDefault() {} };
trapDrawerTab(tabEv, container);
assert.ok(delegated, 'expected delegation to window.litTrapFocus');
assert.equal(delegated.c, container);
assert.equal(delegated.e, tabEv);
"""
    )

    res = subprocess.run(
        ["node", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"trapDrawerTab behavioral test failed:\n{res.stderr}"
