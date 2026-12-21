"""Tests for Dashboard WCAG accessibility, static versioned assets, and honest timeline error state."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from app.web.styles import ASSET_VERSION, SHARED_CSS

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
const container = {{
  querySelectorAll() {{ return [first, last]; }},
  contains(el) {{ return el === first || el === last; }},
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

// 2. litTrapFocus forward wrap (last -> first)
let prevented = false;
sandbox.litTrapFocus(container, {{ key: 'Tab', shiftKey: false, preventDefault() {{ prevented = true; }} }});
if (!prevented || sandbox.document.activeElement !== first) {{
  throw new Error('Forward Tab wrap failed');
}}

// 3. litTrapFocus backward wrap (first -> last)
prevented = false;
sandbox.litTrapFocus(container, {{ key: 'Tab', shiftKey: true, preventDefault() {{ prevented = true; }} }});
if (!prevented || sandbox.document.activeElement !== last) {{
  throw new Error('Backward Shift+Tab wrap failed');
}}
console.log('OK');
"""
    res = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
    assert res.returncode == 0, f"shell.js runtime test failed: {res.stderr}"
    assert res.stdout.strip() == "OK"
