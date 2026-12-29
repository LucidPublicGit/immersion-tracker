"""Tests for Dashboard WCAG accessibility, static versioned assets, and honest timeline error state."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from app.web.styles import ASSET_VERSION, SHARED_CSS, nav_html

REPO_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = REPO_ROOT / "app" / "web" / "static"


def _extract_inline_scripts(html: str) -> list[str]:
    """Return all inline <script> bodies (excluding external <script src=...>)."""
    scripts: list[str] = []
    for match in re.finditer(r"<script([^>]*)>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE):
        attrs, body = match.group(1), match.group(2)
        if re.search(r'\bsrc\s*=', attrs, flags=re.IGNORECASE):
            continue
        if body.strip():
            scripts.append(body)
    return scripts


def test_static_assets_served_and_linked_with_version(client):
    assert re.fullmatch(r"[0-9a-f]{10}", ASSET_VERSION)
    assert len(SHARED_CSS) > 50_000

    css_resp = client.get(f"/static/app.css?v={ASSET_VERSION}")
    assert css_resp.status_code == 200
    assert css_resp.text == SHARED_CSS
    assert "--paper: #0b0e14;" in css_resp.text

    js_resp = client.get(f"/static/shell.js?v={ASSET_VERSION}")
    assert js_resp.status_code == 200
    assert "litEsc" in js_resp.text
    assert "litTrapFocus" in js_resp.text

    home_resp = client.get("/")
    assert home_resp.status_code == 200
    html = home_resp.text

    assert f'<link rel="stylesheet" href="/static/app.css?v={ASSET_VERSION}"/>' in html
    assert f'<script src="/static/shell.js?v={ASSET_VERSION}"></script>' in html
    # Full SHARED_CSS must NOT be inlined into the HTML document
    assert "--paper: #0b0e14;" not in html
    assert SHARED_CSS[:200] not in html
    # Progress must remain hidden from the topbar nav per AGENTS.md
    assert 'href="/progress"' not in html


def test_dashboard_roving_tabindex_and_aria_pressed(client):
    html = client.get("/").text

    # Mix window & grouping chips have initial aria-pressed and JS sync
    assert 'data-win="30d" aria-pressed="true"' in html
    assert 'data-win="7d" aria-pressed="false"' in html
    assert 'data-mode="content_type" aria-pressed="true"' in html
    assert 'data-mode="source" aria-pressed="false"' in html
    assert "btn.setAttribute('aria-pressed', active ? 'true' : 'false')" in html
    assert "btn.setAttribute('aria-pressed', on ? 'true' : 'false')" in html

    # Heat map roving tabindex and keyboard arrows (weeks are vertical columns:
    # ArrowDown/Up move day-to-day idx ± 1; ArrowRight/Left move week-to-week idx ± 7)
    assert 'tabindex="-1"' in html
    assert "setAttribute('tabindex', c === targetEl ? '0' : '-1')" in html
    assert "if (ev.key === 'ArrowDown') nextIdx = Math.min(all.length - 1, idx + 1);" in html
    assert "else if (ev.key === 'ArrowUp') nextIdx = Math.max(0, idx - 1);" in html
    assert "else if (ev.key === 'ArrowRight') nextIdx = Math.min(all.length - 1, idx + 7);" in html
    assert "else if (ev.key === 'ArrowLeft') nextIdx = Math.max(0, idx - 7);" in html
    assert "else if (ev.key === 'Home') nextIdx = 0;" in html
    assert "else if (ev.key === 'End') nextIdx = all.length - 1;" in html


def test_edit_goals_modal_focus_trap_and_restore(client):
    html = client.get("/").text

    assert "_goalsModalReturnFocus" in html
    assert "window.litTrapFocus(modal, ev)" in html
    assert "returnEl.focus()" in html


def test_honest_timeline_error_and_retry_state(client):
    html = client.get("/").text

    assert 'id="timeline-error" role="alert" hidden' in html
    assert 'id="btn-timeline-retry"' in html
    assert "renderTimelineError()" in html
    # Must NOT fabricate empty timeline data on fetch failure
    assert "days: [], totals: {}" not in html


def test_honest_dashboard_summary_error_and_retry_button(client):
    html = client.get("/").text

    assert 'id="summary-error" role="alert"' in html
    assert 'id="btn-summary-retry"' in html
    assert "document.getElementById('btn-summary-retry')" in html
    assert "refreshDashboardSummary();" in html


def test_html_escaper_deduplicated(client):
    home_html = client.get("/").text
    cat_html = client.get("/catalog").text

    assert "window.litEsc(v)" in home_html
    assert "window.litEsc(s)" in home_html
    assert "window.litEsc(s)" in cat_html
    # No duplicated inline regex escaper in pages.py or styles.py output
    assert ".replace(/[&<>\"']/g" not in home_html
    assert ".replace(/[&<>\"']/g" not in cat_html


def test_shell_js_and_inline_scripts_pass_node_check(client, tmp_path):
    shell_js = STATIC_DIR / "shell.js"
    res = subprocess.run(["node", "--check", str(shell_js)], capture_output=True, text=True)
    assert res.returncode == 0, f"shell.js syntax error: {res.stderr}"

    for route in ("/", "/catalog"):
        html = client.get(route).text
        scripts = _extract_inline_scripts(html)
        assert scripts, f"Expected inline scripts on {route}"
        for idx, body in enumerate(scripts):
            script_file = tmp_path / f"{route.strip('/') or 'home'}_{idx}.js"
            script_file.write_text(body, encoding="utf-8")
            chk = subprocess.run(["node", "--check", str(script_file)], capture_output=True, text=True)
            assert chk.returncode == 0, f"JS syntax error on {route} script #{idx}: {chk.stderr}"


def test_shell_js_runtime_lit_esc_and_trap_focus():
    shell_js = STATIC_DIR / "shell.js"
    harness = f"""
const fs = require('fs');
const vm = require('vm');
const code = fs.readFileSync({str(shell_js)!r}, 'utf8');

function makeEl(id) {{
  return {{
    id,
    focused: false,
    focus() {{ this.focused = true; sandbox.document.activeElement = this; }},
    hasAttribute() {{ return false; }},
    getAttribute() {{ return null; }},
    closest() {{ return null; }},
  }};
}}

const first = makeEl('first');
const last = makeEl('last');
const closedDetailsChild = Object.assign(makeEl('closed-details-child'), {{
  getClientRects() {{ return []; }},
}});
const openDetailsChild = Object.assign(makeEl('open-details-child'), {{
  getClientRects() {{ return [{{ width: 40, height: 24 }}]; }},
}});
const container = {{
  querySelectorAll() {{ return [first, openDetailsChild, last, closedDetailsChild]; }},
  contains(el) {{ return el === first || el === openDetailsChild || el === last || el === closedDetailsChild; }},
}};

const sandbox = {{
  window: {{}},
  document: {{ activeElement: last }},
}};
sandbox.window = sandbox;
sandbox.getComputedStyle = () => ({{ display: 'block', visibility: 'visible' }});

vm.runInNewContext(code, sandbox);

// 1. litEsc behavior
const escaped = sandbox.litEsc(`<a href="x" title='y'>&</a>`);
if (escaped !== '&lt;a href=&quot;x&quot; title=&#39;y&#39;&gt;&amp;&lt;/a&gt;') {{
  throw new Error('Unexpected litEsc output: ' + escaped);
}}
if (sandbox.litEsc(null) !== '' || sandbox.litEsc(undefined) !== '') {{
  throw new Error('litEsc failed on null/undefined');
}}

// 2. litTrapFocus forward wrap skips closed-details element with 0 client rects (last -> first)
let prevented = false;
sandbox.litTrapFocus(container, {{ key: 'Tab', shiftKey: false, preventDefault() {{ prevented = true; }} }});
if (!prevented || sandbox.document.activeElement !== first) {{
  throw new Error('Forward Tab wrap failed (closed-details child should be skipped)');
}}

// 3. litTrapFocus backward wrap skips closed-details element (first -> last, not closedDetailsChild)
prevented = false;
sandbox.litTrapFocus(container, {{ key: 'Tab', shiftKey: true, preventDefault() {{ prevented = true; }} }});
if (!prevented || sandbox.document.activeElement !== last) {{
  throw new Error('Backward Shift+Tab wrap failed (closed-details child should be skipped)');
}}
console.log('OK');
"""
    res = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
    assert res.returncode == 0, f"shell.js runtime test failed: {res.stderr}"
    assert res.stdout.strip() == "OK"


def test_wcag_22_target_sizes_scroll_margins_mounted_toast_and_apg_tabs(client):
    home_html = client.get("/").text

    # AGENTS.md: /progress stays hidden from topbar; Inbox nav badge present
    assert 'href="/progress"' not in home_html
    assert "href='/progress'" not in home_html
    assert 'id="nav-inbox-badge" hidden' in home_html

    # Persistent aria-live toast region uses opacity/visibility/pointer-events (never display: none)
    assert 'id="global-toast" role="status" aria-live="polite"' in home_html
    toast_hidden_block = re.search(r"\.global-toast\.hidden\s*\{([^}]+)\}", SHARED_CSS)
    assert toast_hidden_block, "Missing .global-toast.hidden CSS rule"
    toast_rules = toast_hidden_block.group(1)
    assert "display: none" not in toast_rules
    assert "opacity: 0;" in toast_rules
    assert "visibility: hidden;" in toast_rules
    assert "pointer-events: none;" in toast_rules
    assert "translateY(" in toast_rules

    # WCAG 2.2 SC 2.5.8 minimum 24x24px desktop target sizes
    for selector_pat in (
        r"\.fab-log-dialog\s+\.ql-preset-run\s*\{([^}]+)\}",
        r"\.fab-log-dialog\s+\.ql-preset-del\s*\{([^}]+)\}",
        r"\.fab-log-dialog\s+\.ql-preset-undo\s+button\s*\{([^}]+)\}",
        r"\.fab-log-dialog\s+\.ql-shortcut-copy\s*\{([^}]+)\}",
        r"\.sw-mini-pill\s*\{([^}]+)\}",
        r"\.title-identity-actions\s+\.ti-btn\s*\{([^}]+)\}",
        r"button\.btn-pin-me,\s*\.btn-pin-me\s*\{([^}]+)\}",
    ):
        m = re.search(selector_pat, SHARED_CSS)
        assert m, f"Missing target-size rule for {selector_pat}"
        body = m.group(1)
        assert "min-height: 24px;" in body, f"Missing min-height: 24px in {selector_pat}"
        assert "min-width: 24px;" in body, f"Missing min-width: 24px in {selector_pat}"
        assert "min-height: 0" not in body, f"Forbidden min-height: 0 in {selector_pat}"

    # WCAG 2.2 SC 2.4.11 focus-not-obscured scroll margins (Inbox sticky bar + mobile FAB/toast)
    inbox_focus = re.search(
        r"\.page-inbox\s+:focus,\s*\.page-inbox\s+:target\s*\{([^}]+)\}",
        SHARED_CSS,
    )
    assert inbox_focus, "Missing .page-inbox :focus, .page-inbox :target rule"
    assert "scroll-margin-top: calc(var(--topbar-h) + 4.75rem);" in inbox_focus.group(1)

    mobile_focus = re.search(
        r"@media\s*\(max-width:\s*959px\)\s*\{\s*:focus,\s*:target\s*\{([^}]+)\}\s*\}",
        SHARED_CSS,
    )
    assert mobile_focus, "Missing mobile @media (max-width: 959px) :focus, :target rule"
    assert "scroll-margin-bottom: 5.5rem;" in mobile_focus.group(1)

    # WAI-ARIA APG Tabs + novalidate on Quick Log forms
    for needle in (
        'role="tablist"',
        'id="fab-ql-tab-manual" role="tab" aria-selected="true" aria-controls="fab-ql-form" tabindex="0"',
        'id="fab-ql-tab-yt" role="tab" aria-selected="false" aria-controls="fab-ql-yt-form" tabindex="-1"',
        'id="fab-ql-form" role="tabpanel" aria-labelledby="fab-ql-tab-manual" autocomplete="off" novalidate',
        'id="fab-ql-yt-form" role="tabpanel" aria-labelledby="fab-ql-tab-yt" autocomplete="off" novalidate hidden',
    ):
        assert needle in home_html, f"Missing APG / validation markup: {needle}"


def test_fushi_shared_nav_zero_persistence_honest_aria_current_and_node_check(client, monkeypatch, tmp_path):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "ui_username", "u")
    monkeypatch.setattr(get_settings(), "ui_password", "p")

    # 1. Shared nav_html(include_client_storage=False, parent_active="reading") contract
    shared_no_storage = nav_html(active="", parent_active="reading", include_client_storage=False)
    assert "localStorage" not in shared_no_storage
    assert "indexedDB" not in shared_no_storage
    assert 'id="fab-log-dialog"' not in shared_no_storage
    assert 'id="sw-widget"' not in shared_no_storage
    assert 'id="sw-mini-pill"' not in shared_no_storage
    assert 'href="/progress"' not in shared_no_storage
    assert '<a href="/reading" class="active-parent">Reading</a>' in shared_no_storage
    assert 'aria-current="page"' not in shared_no_storage

    # 2. GET /fushi-staging: zero persistence, honest parent highlight (no aria-current on /reading), valid inline JS
    staging_resp = client.get("/fushi-staging", auth=("u", "p"))
    assert staging_resp.status_code == 200
    staging_html = staging_resp.text
    assert "localStorage" not in staging_html
    assert "indexedDB" not in staging_html
    assert 'href="/progress"' not in staging_html
    assert 'id="fab-log-dialog"' not in staging_html
    assert 'id="sw-widget"' not in staging_html
    assert '<a href="/reading" class="active-parent">Reading</a>' in staging_html
    assert not re.search(r'<a\b[^>]*href="/reading"[^>]*aria-current="page"', staging_html)
    assert 'aria-current="page"' not in staging_html

    staging_scripts = _extract_inline_scripts(staging_html)
    assert len(staging_scripts) >= 2, "Expected shared nav script + Fushi staging script"
    for idx, body in enumerate(staging_scripts):
        script_file = tmp_path / f"fushi_staging_{idx}.js"
        script_file.write_text(body, encoding="utf-8")
        chk = subprocess.run(["node", "--check", str(script_file)], capture_output=True, text=True)
        assert chk.returncode == 0, f"JS syntax error on /fushi-staging script #{idx}: {chk.stderr}"

    # 3. GET /fushi-preview: honest nav (parent_active="reading" without false aria-current="page"), /progress hidden
    preview_resp = client.get("/fushi-preview", auth=("u", "p"))
    assert preview_resp.status_code == 200
    preview_html = preview_resp.text
    assert 'href="/progress"' not in preview_html
    assert '<a href="/reading" class="active-parent">Reading</a>' in preview_html
    assert not re.search(r'<a\b[^>]*href="/reading"[^>]*aria-current="page"', preview_html)
    assert 'aria-current="page"' not in preview_html


def test_catalog_jellyfin_preference_error_handling_and_queue_chrome_cleanup(client, tmp_path):
    """Catalog saveJellyfinPreference keeps checkbox disabled when offline reload fails, styles #jf_pref_msg with role='alert', and _queue_chrome drops unused full_page_link."""
    import inspect
    from app.web.pages import _queue_chrome

    sig = inspect.signature(_queue_chrome)
    assert "full_page_link" not in sig.parameters
    assert client.get("/queue").status_code == 200

    cat_resp = client.get("/catalog")
    assert cat_resp.status_code == 200
    scripts = _extract_inline_scripts(cat_resp.text)
    cat_script = next((s for s in scripts if "async function saveJellyfinPreference" in s), None)
    assert cat_script is not None

    script_file = tmp_path / "catalog_jf_pref.js"
    script_file.write_text(cat_script, encoding="utf-8")

    harness = r"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const code = fs.readFileSync(process.argv[1], 'utf8');

function makeEl(id) {
  const attrs = new Map([['role', 'status'], ['aria-live', 'polite']]);
  return {
    id,
    value: '',
    checked: false,
    disabled: false,
    className: 'form-msg',
    textContent: '',
    innerHTML: '',
    setAttribute(k, v) { attrs.set(k, String(v)); },
    getAttribute(k) { return attrs.has(k) ? attrs.get(k) : null; },
    removeAttribute(k) { attrs.delete(k); },
  };
}

const byId = new Map();
for (const id of ['jf_auto_japanese', 'jf_pref_msg', 'list', 'msg', 'cat_filter']) {
  byId.set(id, makeEl(id));
}
const box = byId.get('jf_auto_japanese');
const msgEl = byId.get('jf_pref_msg');

let jfGetMode = 'ok_true';
let jfPatchMode = 'ok';

const sandbox = {
  window: { litEsc: (s) => String(s ?? '') },
  document: {
    getElementById(id) { return byId.get(id) || null; },
    querySelectorAll() { return []; },
  },
  fetch: async (url, init = {}) => {
    const method = (init && init.method) || 'GET';
    if (url === '/api/catalog') {
      return { ok: true, status: 200, async json() { return []; } };
    }
    if (url === '/api/jellyfin/preferences' && method === 'GET') {
      if (jfGetMode === 'offline') throw new Error('network offline');
      if (jfGetMode === 'http_500') return { ok: false, status: 500, async json() { return {}; } };
      return { ok: true, status: 200, async json() { return { auto_japanese: jfGetMode === 'ok_true' }; } };
    }
    if (url === '/api/jellyfin/preferences' && method === 'PATCH') {
      if (jfPatchMode === 'offline') throw new Error('network offline');
      if (jfPatchMode === 'http_500') return { ok: false, status: 500, async json() { return {}; } };
      return { ok: true, status: 200, async json() { return { ok: true }; } };
    }
    return { ok: true, status: 200, async json() { return {}; } };
  },
  console,
};

vm.runInNewContext(code, sandbox);

(async () => {
  // Initial load succeeds (triggered at bottom of script; call explicitly too to assert return value)
  jfGetMode = 'ok_true';
  const loadedOk = await sandbox.loadJellyfinPreference();
  assert.strictEqual(loadedOk, true);
  assert.strictEqual(box.checked, true);
  assert.strictEqual(box.disabled, false);
  assert.strictEqual(msgEl.getAttribute('role'), 'status');

  // 1. Save succeeds -> .form-msg.ok + role="status" + box re-enabled
  box.checked = false;
  jfPatchMode = 'ok';
  await sandbox.saveJellyfinPreference();
  assert.strictEqual(box.disabled, false);
  assert.strictEqual(msgEl.className, 'form-msg ok');
  assert.strictEqual(msgEl.getAttribute('role'), 'status');
  assert.strictEqual(msgEl.getAttribute('aria-live'), 'polite');
  assert.ok(msgEl.textContent.includes('saved'));

  // 2. PATCH fails (500) while GET reload succeeds -> reverts checkbox, re-enables box, keeps .form-msg.err + role="alert"
  box.checked = true;
  jfPatchMode = 'http_500';
  jfGetMode = 'ok_false';
  await sandbox.saveJellyfinPreference();
  assert.strictEqual(box.checked, false, 'Reload should revert checkbox to persisted server state');
  assert.strictEqual(box.disabled, false, 'Checkbox should re-enable when reload succeeds');
  assert.strictEqual(msgEl.className, 'form-msg err');
  assert.strictEqual(msgEl.getAttribute('role'), 'alert');
  assert.strictEqual(msgEl.getAttribute('aria-live'), 'assertive');
  assert.ok(msgEl.textContent.includes('Could not save'));

  // 3. Offline: PATCH fails AND reload fails -> checkbox MUST stay disabled + .form-msg.err + role="alert"
  box.checked = true;
  jfPatchMode = 'offline';
  jfGetMode = 'offline';
  await sandbox.saveJellyfinPreference();
  assert.strictEqual(box.disabled, true, 'Offline reload failure must keep checkbox disabled (finally must not undo it)');
  assert.strictEqual(msgEl.className, 'form-msg err');
  assert.strictEqual(msgEl.getAttribute('role'), 'alert');
  assert.strictEqual(msgEl.getAttribute('aria-live'), 'assertive');
  assert.ok(msgEl.textContent.includes('Could not load'));

  // Direct offline load returns false and leaves box disabled
  const loadedFail = await sandbox.loadJellyfinPreference();
  assert.strictEqual(loadedFail, false);
  assert.strictEqual(box.disabled, true);
  assert.strictEqual(msgEl.getAttribute('role'), 'alert');

  console.log('CATALOG_JF_OK');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
    res = subprocess.run(["node", "-e", harness, str(script_file)], capture_output=True, text=True)
    assert res.returncode == 0, f"Catalog Jellyfin pref test failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "CATALOG_JF_OK" in res.stdout
