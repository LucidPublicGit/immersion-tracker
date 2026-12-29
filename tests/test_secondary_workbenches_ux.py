"""UX, accessibility, error-state, and data-safety tests for the 5 secondary workbenches:
- /fushi-staging (fushi_staging_ui.py)
- /fushi-preview (fushi_preview_ui.py)
- /gsm-games (gsm_games_ui.py)
- Title identity (title_identity_ui.py)
- /progress (progress_ui.py)
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from app.web.fushi_preview_ui import fushi_preview_page
from app.web.fushi_staging_ui import fushi_staging_page
from app.web.gsm_games_ui import game_matches_page
from app.web.progress_ui import PROGRESS_CSS, PROGRESS_JS, progress_page
from app.web.styles import ASSET_VERSION
from app.web.title_identity_ui import TITLE_IDENTITY_JS


def _extract_inline_scripts(html: str) -> list[str]:
    scripts: list[str] = []
    for match in re.finditer(r"<script([^>]*)>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE):
        attrs, body = match.group(1), match.group(2)
        if re.search(r"\bsrc\s*=", attrs, flags=re.IGNORECASE):
            continue
        if body.strip():
            scripts.append(body)
    return scripts


def _run_node(code: str) -> str:
    res = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert res.returncode == 0, f"Node test failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    return res.stdout.strip()


# ── 1. HTML contract & zero-persistence / topbar checks ─────────────────────


def test_fushi_staging_standalone_shell_zero_persistence_and_hooks(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "ui_username", "u")
    monkeypatch.setattr(get_settings(), "ui_password", "p")

    resp = client.get("/fushi-staging", auth=("u", "p"))
    assert resp.status_code == 200
    html = resp.text

    # Zero browser persistence contract
    assert "localStorage" not in html
    assert "indexedDB" not in html

    # Shared Yoru Studio assets & nav (without /progress per AGENTS.md)
    assert f'<link rel="stylesheet" href="/static/app.css?v={ASSET_VERSION}"/>' in html
    assert f'<script src="/static/shell.js?v={ASSET_VERSION}"></script>' in html
    assert 'href="/queue"' in html
    assert 'href="/reading"' in html
    assert 'href="/settings"' in html
    assert 'href="/progress"' not in html

    # Required staging/manual-plan hooks
    assert "<details><summary>3. Manual" in html
    assert "/plan-manga" in html
    assert 'href="#manual-review"' in html
    assert "not an actual reading log" in html
    assert "el('plan-result').textContent=JSON.stringify" in html
    assert 'id="files-meta"' in html
    assert 'id="page-range"' in html
    assert "Load into manual plan" in html
    assert "mediaKey: " in html
    assert "not valid JSON (if you exported a .zip, extract the JSON first)." in html


def test_fushi_preview_hooks(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "ui_username", "u")
    monkeypatch.setattr(get_settings(), "ui_password", "p")

    resp = client.get("/fushi-preview", auth=("u", "p"))
    assert resp.status_code == 200
    html = resp.text

    assert 'type="file"' in html
    assert 'id="files-meta"' in html
    assert "formatBytes" in html
    assert "parseJsonFile" in html
    assert "not valid JSON (if you exported a .zip, extract the JSON first)." in html
    assert 'href="/progress"' not in html


def test_gsm_games_standalone_and_embedded_hooks(client):
    standalone = client.get("/gsm-games")
    assert standalone.status_code == 200
    html = standalone.text

    assert 'id="gm-search"' in html
    assert 'aria-label="Filter recorded GSM sources"' in html
    assert 'id="gm-games-datalist"' in html
    assert 'list="gm-games-datalist"' in html
    assert 'id="gm-rows" aria-busy="true"' in html
    assert "Loading recorded GSM sources…" in html
    assert 'id="gm-error"' in html
    assert 'role="alert"' in html
    assert 'id="gm-retry"' in html
    assert "Creating…" in html
    assert "GM_EMBEDDED=false" in html
    assert "gsm-matches-close" in html
    assert 'href="/progress"' not in html

    embedded = client.get("/gsm-games?embedded=true")
    assert embedded.status_code == 200
    assert "GM_EMBEDDED=true" in embedded.text


def test_title_identity_hooks():
    assert "identifyTitle(${entry.id}, this)" in TITLE_IDENTITY_JS
    assert "titleIdentifyOpening" in TITLE_IDENTITY_JS
    assert "aria-busy" in TITLE_IDENTITY_JS
    assert "Loading…" in TITLE_IDENTITY_JS
    assert "Clearing…" in TITLE_IDENTITY_JS
    assert "showTitleWebDisabledDialog" in TITLE_IDENTITY_JS
    assert "'/settings'" in TITLE_IDENTITY_JS
    assert "Open Settings" in TITLE_IDENTITY_JS
    # Both showTitleWebDisabledDialog and identifyTitle bind litTrapFocus on keydown
    assert len(re.findall(r"window\.litTrapFocus\(dialog,\s*ev\)", TITLE_IDENTITY_JS)) == 2


def test_progress_workbench_hooks_and_topbar_hidden(client):
    resp = client.get("/progress")
    assert resp.status_code == 200
    html = resp.text

    # /progress MUST stay hidden from topbar nav
    assert 'href="/progress"' not in html

    # Initial loading placeholder
    assert 'id="prog-items" aria-busy="true"' in html
    assert "Loading library shelf…" in html

    # Needs your input wrapped in semantic <form> with submit button
    assert '<form class="needs-form" data-needs-form=' in html
    assert '<button type="submit" class="primary" data-needs-save=' in html

    # Confirm dialog focuses safe cancel default
    assert "dlg.querySelector('.confirm-cancel')?.focus()" in html
    assert "dlg.querySelector('.confirm-ok')?.focus()" not in html

    # Explicit Save/Cancel title edit (no blur auto-save)
    assert "prog-title-save" in html
    assert "prog-title-cancel" in html
    assert "input.addEventListener('blur'" not in html

    # esc() delegates to shared window.litEsc when available
    assert "typeof window.litEsc === 'function'" in PROGRESS_JS
    assert "return window.litEsc(s);" in PROGRESS_JS

    # WCAG 2.2 SC 2.5.8 desktop target sizes (>= 24px x 24px) on Progress controls
    assert PROGRESS_CSS in html
    desktop_css, sep, coarse_and_after = PROGRESS_CSS.partition(
        "@media (max-width: 768px), (pointer: coarse)"
    )
    assert sep, "Expected coarse/mobile media query in PROGRESS_CSS"
    desktop_target_rules = [
        r"(?m)^\.prog-card\s+\.cmeta\s+\.prog-status-select,\s*\n\.prog-card\s+\.cmeta\s+\.prog-type-select\s*\{[^}]*\}",
        r"(?m)^\.prog-card\s+\.btn-resync-tadoku\s*\{[^}]*\}",
        r"(?m)^\.prog-card\s+\.btn-fix-meta\s*\{[^}]*\}",
        r"(?m)^\.prog-type-select\s*\{[^}]*\}",
        r"(?m)^\.prog-status-select\s*\{[^}]*\}",
        r"(?m)^\.prog-card\s+\.cmeta\s+a\.logs-link\s*\{[^}]*\}",
        r"(?m)^\.prog-links\s+a\s*\{[^}]*\}",
        r"(?m)^\.needs-form\s+\.hints\s+a\s*\{[^}]*\}",
        r"(?m)^\.btn-resync-tadoku\s*\{[^}]*\}",
        r"(?m)^\.btn-fix-meta,\s*\n\.prog-card\s+\.btn-fix-meta,\s*\n\.prog-row\s+\.btn-fix-meta\s*\{[^}]*\}",
    ]
    for pattern in desktop_target_rules:
        matches = re.findall(pattern, desktop_css)
        assert matches, f"Missing desktop CSS rule matching {pattern}"
        for block in matches:
            assert "min-height: 24px;" in block, f"Expected min-height: 24px in:\n{block}"
            assert "min-width: 24px;" in block, f"Expected min-width: 24px in:\n{block}"
    # Inline <a> requires inline-flex so min-height/min-width take effect
    logs_link_match = re.search(r"(?m)^\.prog-card\s+\.cmeta\s+a\.logs-link\s*\{[^}]*\}", desktop_css)
    assert logs_link_match and "display: inline-flex;" in logs_link_match.group(0)
    # Touch / narrow media query keeps min-height: var(--hit)
    coarse_block = coarse_and_after.split("\n}\n", 1)[0]
    assert "min-height: var(--hit);" in coarse_block
    for sel in (
        ".prog-card .cmeta a.logs-link",
        ".btn-resync-tadoku",
        ".btn-fix-meta",
        ".prog-type-select",
        ".prog-status-select",
    ):
        assert sel in coarse_block, f"Expected {sel} inside coarse/mobile media query"

    # WCAG 2.2 SC 2.4.11 scroll padding for fixed selection toast
    assert ".page-progress.merge-mode {" in html
    assert "padding-bottom: 5.5rem;" in html
    assert "scroll-margin-bottom: 5.5rem;" in html


# ── 2. Syntax check (`node --check`) on every inline <script> ───────────────


def test_all_secondary_workbench_scripts_pass_node_check(tmp_path: Path):
    pages = {
        "fushi_staging": fushi_staging_page(),
        "fushi_preview": fushi_preview_page(),
        "gsm_games": game_matches_page(embedded=False),
        "gsm_games_embedded": game_matches_page(embedded=True),
        "progress": progress_page(),
    }
    for name, html in pages.items():
        scripts = _extract_inline_scripts(html)
        assert scripts, f"Expected inline scripts on {name}"
        for idx, body in enumerate(scripts):
            js_file = tmp_path / f"{name}_{idx}.js"
            js_file.write_text(body, encoding="utf-8")
            chk = subprocess.run(["node", "--check", str(js_file)], capture_output=True, text=True)
            assert chk.returncode == 0, f"Syntax error in {name} script #{idx}: {chk.stderr}"

    ti_file = tmp_path / "title_identity.js"
    ti_file.write_text(TITLE_IDENTITY_JS, encoding="utf-8")
    chk = subprocess.run(["node", "--check", str(ti_file)], capture_output=True, text=True)
    assert chk.returncode == 0, f"Syntax error in title_identity_ui.py: {chk.stderr}"


# ── 3. Node VM behavioral tests ─────────────────────────────────────────────


def test_progress_url_filters_ignored_q_sort_and_safe_title_edit_vm():
    code = f"""
const vm = require('vm');
const progressSrc = {json.dumps(PROGRESS_JS)};

let replacedUrl = null;
const storage = new Map();
const elements = new Map();
let fetchCalls = [];

function makeEl(id, tag = 'div') {{
  const listeners = {{}};
  const attrs = {{}};
  const el = {{
    id,
    tagName: tag.toUpperCase(),
    value: '',
    textContent: '',
    innerHTML: '',
    className: '',
    disabled: false,
    dataset: {{}},
    children: [],
    parentNode: null,
    style: {{}},
    classList: {{
      _set: new Set(),
      add(c) {{ this._set.add(c); }},
      remove(c) {{ this._set.delete(c); }},
      contains(c) {{ return this._set.has(c); }},
      toggle(c, force) {{ if (force === undefined) {{ this._set.has(c) ? this._set.delete(c) : this._set.add(c); }} else if (force) this._set.add(c); else this._set.delete(c); }},
    }},
    setAttribute(k, v) {{ attrs[k] = String(v); }},
    getAttribute(k) {{ return k in attrs ? attrs[k] : null; }},
    removeAttribute(k) {{ delete attrs[k]; }},
    addEventListener(ev, fn) {{ (listeners[ev] ||= []).push(fn); }},
    dispatch(ev, obj = {{}}) {{
      obj.preventDefault ||= () => {{}};
      obj.stopPropagation ||= () => {{}};
      for (const fn of (listeners[ev] || [])) fn(obj);
    }},
    append(...nodes) {{
      for (const n of nodes) {{
        n.parentNode = this;
        this.children.push(n);
      }}
    }},
    replaceChild(next, prev) {{
      const idx = this.children.indexOf(prev);
      if (idx >= 0) {{
        this.children[idx] = next;
        next.parentNode = this;
        prev.parentNode = null;
      }}
    }},
    querySelector(sel) {{
      if (sel === '.confirm-cancel') return this._cancelBtn || null;
      if (sel === '.confirm-ok') return this._okBtn || null;
      if (sel === '.confirm-x') return this._xBtn || null;
      if (sel === '.confirm-body') return this._body || null;
      return null;
    }},
    querySelectorAll() {{ return []; }},
    focus() {{ this._focused = true; sandbox.document.activeElement = this; }},
    select() {{ this._selected = true; }},
    showModal() {{ this._open = true; }},
    close() {{ this._open = false; }},
    remove() {{ this._removed = true; }},
    isConnected: true,
    closest() {{ return null; }},
  }};
  if (id) elements.set(id, el);
  return el;
}}

let createdDialog = null;
const sandbox = {{
  URL,
  URLSearchParams,
  console,
  setTimeout: (fn) => {{ fn(); return 1; }},
  clearTimeout: () => {{}},
  localStorage: {{
    getItem: k => storage.has(k) ? storage.get(k) : null,
    setItem: (k, v) => storage.set(k, String(v)),
  }},
  history: {{
    replaceState: (_s, _t, url) => {{ replacedUrl = url; }},
  }},
  window: {{
    location: {{ href: 'http://localhost/progress?status=ignored&q=frieren&sort=title&type=anime' }},
    matchMedia: () => ({{ matches: false }}),
  }},
  document: {{
    activeElement: null,
    body: {{
      appendChild(el) {{ createdDialog = el; return el; }},
    }},
    getElementById: id => elements.get(id) || null,
    querySelectorAll: () => [],
    addEventListener: () => {{}},
    createElement(tag) {{
      const el = makeEl('', tag);
      if (tag === 'dialog') {{
        el._cancelBtn = makeEl('', 'button');
        el._okBtn = makeEl('', 'button');
        el._xBtn = makeEl('', 'button');
        el._body = makeEl('', 'div');
      }}
      return el;
    }},
  }},
  fetch: async (url, opts) => {{
    fetchCalls.push({{ url, opts }});
    return {{ ok: true, json: async () => ({{ ok: true, progress: {{ items: [], content_types: {{}}, status_counts: {{}} }} }}) }};
  }},
}};
sandbox.window.document = sandbox.document;
vm.runInNewContext(progressSrc + '\\nthis.__test = {{ state, readUrlFilters, syncUrl, beginTitleEdit, progConfirmDialog }};', sandbox);

const {{ state, readUrlFilters, syncUrl, beginTitleEdit, progConfirmDialog }} = sandbox.__test;

// 1. readUrlFilters preserves status=ignored, q, sort, type
state.filter = '';
state.statusFilter = 'active';
state.q = '';
state.sort = 'last_logged';
readUrlFilters();
if (state.statusFilter !== 'ignored') throw new Error('Expected statusFilter=ignored, got ' + state.statusFilter);
if (state.q !== 'frieren') throw new Error('Expected q=frieren, got ' + state.q);
if (state.sort !== 'title') throw new Error('Expected sort=title, got ' + state.sort);
if (state.filter !== 'anime') throw new Error('Expected filter=anime, got ' + state.filter);

// 2. syncUrl writes status=ignored, q, sort, type back to URL
syncUrl();
if (!replacedUrl || !replacedUrl.includes('status=ignored') || !replacedUrl.includes('q=frieren') || !replacedUrl.includes('sort=title') || !replacedUrl.includes('type=anime')) {{
  throw new Error('syncUrl did not persist filters: ' + replacedUrl);
}}

// 3. beginTitleEdit: blur does NOT auto-save; explicit Cancel restores without fetch; Save calls rename
state.items = [{{ series_key: 'anime:frieren', title: 'Frieren' }}];
const container = makeEl('card-head');
const titleNode = makeEl('title-node');
titleNode.setAttribute('data-edit-title', 'anime:frieren');
titleNode.textContent = 'Frieren';
container.append(titleNode);

beginTitleEdit(titleNode);
const editorWrap = container.children[0];
const input = editorWrap.children[0];
const actions = editorWrap.children[1];
const saveBtn = actions.children[0];
const cancelBtn = actions.children[1];
if (saveBtn.textContent !== 'Save' || cancelBtn.textContent !== 'Cancel') {{
  throw new Error('Expected Save and Cancel buttons');
}}
input.value = 'Accidental Typo';
input.dispatch('blur');
if (fetchCalls.length !== 0) throw new Error('Blur must NOT auto-save title!');
if (container.children[0] !== editorWrap) throw new Error('Blur must NOT dismiss inline editor!');

// Clicking Cancel restores original title node without calling fetch
cancelBtn.dispatch('click');
if (fetchCalls.length !== 0) throw new Error('Cancel must NOT call fetch!');
if (container.children[0] !== titleNode) throw new Error('Cancel should restore title node');

// Re-open and click Save -> triggers rename API call
beginTitleEdit(titleNode);
const editorWrap2 = container.children[0];
editorWrap2.children[0].value = 'Sousou no Frieren';
editorWrap2.children[1].children[0].dispatch('click');
if (fetchCalls.length !== 1 || fetchCalls[0].url !== '/api/progress/fixup') {{
  throw new Error('Expected Save button to call /api/progress/fixup, got: ' + JSON.stringify(fetchCalls));
}}

// 4. progConfirmDialog focuses .confirm-cancel (safe default), NOT .confirm-ok
const p = progConfirmDialog('Heal library', 'Body', 'Heal library');
if (!createdDialog._cancelBtn._focused || createdDialog._okBtn._focused) {{
  throw new Error('Expected confirm dialog to focus .confirm-cancel, not .confirm-ok');
}}
createdDialog._cancelBtn.dispatch('click');
p.then((ok) => {{
  if (ok !== false) throw new Error('Expected cancel click to resolve false');
  console.log('OK');
}});
"""
    assert _run_node(code) == "OK"


def test_fushi_staging_and_preview_friendly_json_pagination_and_plan_prefill_vm():
    staging_scripts = _extract_inline_scripts(fushi_staging_page())
    staging_js = staging_scripts[-1]
    preview_scripts = _extract_inline_scripts(fushi_preview_page())
    preview_js = preview_scripts[-1]

    code = f"""
const vm = require('vm');
const stagingJs = {json.dumps(staging_js)};
const previewJs = {json.dumps(preview_js)};

function makeDomNode(id = '', tag = 'div') {{
  const attrs = {{}};
  const listeners = {{}};
  return {{
    id,
    tagName: tag.toUpperCase(),
    value: '',
    textContent: '',
    className: '',
    disabled: false,
    checked: false,
    hidden: false,
    open: false,
    files: [],
    elements: [],
    children: [],
    setAttribute(k, v) {{ attrs[k] = String(v); }},
    getAttribute(k) {{ return k in attrs ? attrs[k] : null; }},
    addEventListener(ev, fn) {{ (listeners[ev] ||= []).push(fn); }},
    dispatch(ev, obj = {{}}) {{ for (const fn of (listeners[ev] || [])) fn(obj); }},
    replaceChildren(...nodes) {{ this.children = [...nodes]; }},
    append(...nodes) {{ this.children.push(...nodes); }},
    querySelector(sel) {{
      if (sel === 'details') return this._details || null;
      return null;
    }},
    scrollIntoView() {{}},
    focus() {{ this._focused = true; }},
  }};
}}

async function runStagingChecks() {{
  const ids = [
    'source','files','files-meta','upload','refresh','ack','confirm','message',
    'summary-cards','previous','next','page-range','rows-list','tombs-list',
    'summary','rows','tombs','manual-review','plan-form','plan-uid','plan-profile',
    'plan-key','plan-volume','plan-count','plan-sha','plan-edition','plan-read',
    'plan-credited','plan-coverage','plan-submit','plan-message','plan-result'
  ];
  const map = new Map(ids.map(id => [id, makeDomNode(id)]));
  const detailsNode = makeDomNode('', 'details');
  map.get('manual-review')._details = detailsNode;

  const sampleState = {{
    revision: 3,
    baselineConfirmed: false,
    csrfToken: 'a'.repeat(64),
    summary: {{ baseline: 0, awaiting_baseline: 100, history_review: 0, pending_review: 0, suppressed: 0, tombstoneScopes: 0 }},
    segments: Array.from({{ length: 100 }}, (_, i) => ({{
      uid: 'ipad:' + (i + 1),
      profileName: 'main',
      mediaKind: 'book',
      mediaKey: 'manga-key-' + (i + 1),
      format: 'manga',
      title: 'Example Title ' + (i + 1),
      pages: 10,
      chars: 500,
      durationMs: 60000,
      dateKey: '2026-05-01',
    }})),
    tombstones: [],
    warnings: [],
  }};

  const sandbox = {{
    console,
    TextEncoder,
    document: {{
      getElementById: id => map.get(id) || null,
      createElement: tag => makeDomNode('', tag),
    }},
    fetch: async () => ({{ ok: true, status: 200, json: async () => sampleState }}),
  }};

  vm.runInNewContext(
    stagingJs + '\\nthis.__st = {{ parseJsonFile, formatBytes, updateFilesMeta, computePagination, renderCards, loadIntoManualPlan, run, setState: s => {{ state = s; }} }};',
    sandbox,
  );
  await new Promise(r => setImmediate(r));

  const st = sandbox.__st;

  // 1. Friendly JSON error on invalid file
  let errMsg = '';
  try {{
    await st.parseJsonFile({{ name: 'export.zip', text: async () => 'PK\\x03\\x04not-json' }});
  }} catch (e) {{
    errMsg = e.message;
  }}
  if (errMsg !== "File 'export.zip' is not valid JSON (if you exported a .zip, extract the JSON first).") {{
    throw new Error('Unexpected staging JSON error: ' + errMsg);
  }}

  // 2. Selected file count & size
  map.get('files').files = [{{ name: 'a.json', size: 100 * 1024 }}, {{ name: 'b.json', size: 48 * 1024 }}];
  st.updateFilesMeta();
  if (map.get('files-meta').textContent !== '2 files · 148 KB') {{
    throw new Error('Unexpected staging files-meta: ' + map.get('files-meta').textContent);
  }}

  // 3. Pagination disables Next cleanly when exact 100 matches totalStaged=100
  st.setState(sampleState);
  const pg = st.computePagination(sampleState);
  if (!pg.nextDisabled || pg.rangeText !== 'Showing 1–100 of 100') {{
    throw new Error('Unexpected pagination for exact 100: ' + JSON.stringify(pg));
  }}

  // 4. Segment cards display mediaKey visibly even when title is present, and Load into manual plan works
  st.renderCards();
  const firstCard = map.get('rows-list').children[0];
  const hasMediaKeyNode = firstCard.children.some(c => c.className === 'fushi-item-key' && c.textContent.includes('manga-key-1'));
  if (!hasMediaKeyNode) throw new Error('Expected visible mediaKey on staged segment card');
  const actionsNode = firstCard.children.find(c => c.className === 'fushi-item-actions');
  const loadBtn = actionsNode && actionsNode.children[0];
  if (!loadBtn || loadBtn.textContent !== 'Load into manual plan') throw new Error('Missing Load into manual plan button');
  loadBtn.dispatch('click');
  if (map.get('plan-uid').value !== 'ipad:1' || map.get('plan-profile').value !== 'main' || map.get('plan-key').value !== 'manga-key-1') {{
    throw new Error('Manual plan prefill mismatch');
  }}
  if (!detailsNode.open || !map.get('plan-volume')._focused) {{
    throw new Error('Expected manual review <details> open and #plan-volume focused');
  }}

  // 5. run(fn) preserves meaningful summary with .form-msg.ok and styles errors with .form-msg.err + role=alert
  await st.run(async () => 'Baseline confirmed (100 segments). No credit written.');
  if (map.get('message').textContent !== 'Baseline confirmed (100 segments). No credit written.' || map.get('message').className !== 'form-msg ok') {{
    throw new Error('Unexpected success banner: ' + map.get('message').textContent + ' / ' + map.get('message').className);
  }}
  await st.run(async () => {{ throw Error('Bad export'); }});
  if (map.get('message').className !== 'form-msg err' || map.get('message').getAttribute('role') !== 'alert') {{
    throw new Error('Expected error banner with role=alert');
  }}
}}

async function runPreviewChecks() {{
  const ids = ['current','baseline','links','files-meta','run','status','summary','summary-cards','counts','warnings','details','result'];
  const map = new Map(ids.map(id => [id, makeDomNode(id)]));
  const sandbox = {{
    console,
    TextEncoder,
    document: {{
      getElementById: id => map.get(id) || null,
      createElement: tag => makeDomNode('', tag),
    }},
    fetch: async () => ({{ ok: true, status: 200, json: async () => ({{ summary: {{ activeSegments: 0, pages: 0, chars: 0, durationMs: 0 }}, warnings: [] }}) }}),
  }};
  vm.runInNewContext(previewJs + '\\nthis.__pv = {{ parseJsonFile, updateFilesMeta }};', sandbox);

  let errMsg = '';
  try {{
    await sandbox.__pv.parseJsonFile({{ name: 'backup.zip', text: async () => 'not-json' }});
  }} catch (e) {{
    errMsg = e.message;
  }}
  if (errMsg !== "File 'backup.zip' is not valid JSON (if you exported a .zip, extract the JSON first).") {{
    throw new Error('Unexpected preview JSON error: ' + errMsg);
  }}

  map.get('current').files = [{{ name: 'c1.json', size: 100 * 1024 }}, {{ name: 'c2.json', size: 48 * 1024 }}];
  sandbox.__pv.updateFilesMeta();
  if (map.get('files-meta').textContent !== '2 files · 148 KB') {{
    throw new Error('Unexpected preview files-meta: ' + map.get('files-meta').textContent);
  }}
}}

Promise.all([runStagingChecks(), runPreviewChecks()])
  .then(() => console.log('OK'))
  .catch(err => {{ console.error(err); process.exit(1); }});
"""
    assert _run_node(code) == "OK"


def test_title_identity_busy_guard_and_web_disabled_settings_link_vm():
    code = f"""
const vm = require('vm');
const tiJs = {json.dumps(TITLE_IDENTITY_JS)};

let createdDialogs = [];
let fetchResolvers = [];

function makeNode(tag = 'div') {{
  const attrs = {{}};
  const listeners = {{}};
  return {{
    tagName: tag.toUpperCase(),
    textContent: '',
    className: '',
    disabled: false,
    dataset: {{}},
    style: {{}},
    children: [],
    isConnected: true,
    setAttribute(k, v) {{ attrs[k] = String(v); }},
    getAttribute(k) {{ return k in attrs ? attrs[k] : null; }},
    removeAttribute(k) {{ delete attrs[k]; }},
    addEventListener(ev, fn) {{ (listeners[ev] ||= []).push(fn); }},
    append(...nodes) {{ this.children.push(...nodes); }},
    showModal() {{ this._open = true; }},
    close() {{ this._open = false; for (const fn of (listeners.close || [])) fn(); }},
    remove() {{ this._removed = true; createdDialogs = createdDialogs.filter(d => d !== this); }},
    focus() {{ this._focused = true; }},
    querySelectorAll() {{ return []; }},
  }};
}}

const sandbox = {{
  console,
  setTimeout: (fn) => {{ fn(); return 1; }},
  escapeHtml: s => String(s),
  window: {{}},
  document: {{
    activeElement: null,
    body: {{
      appendChild(el) {{ createdDialogs.push(el); return el; }},
    }},
    querySelector(sel) {{
      if (sel === 'dialog[data-title-identification]') return createdDialogs.find(d => d.dataset.titleIdentification === 'true') || null;
      return null;
    }},
    querySelectorAll: () => [],
    createElement: tag => makeNode(tag),
  }},
  fetch: (url) => new Promise(resolve => fetchResolvers.push({{ url, resolve }})),
}};
sandbox.window.document = sandbox.document;
vm.runInNewContext(tiJs + '\\nthis.__ti = {{ identifyTitle, titleIdentityActionsHtml }};', sandbox);

async function run() {{
  const html = sandbox.__ti.titleIdentityActionsHtml({{ id: 42, content_type: 'manga', source: 'mokuro', title: 'Test' }});
  if (!html.includes('onclick="identifyTitle(42, this)"')) {{
    throw new Error('Expected triggering button (this) passed to identifyTitle: ' + html);
  }}

  const btn = makeNode('button');
  btn.textContent = 'Identify';

  // Start first call (in-flight)
  const p1 = sandbox.__ti.identifyTitle(42, btn);
  if (!btn.disabled || btn.getAttribute('aria-busy') !== 'true' || btn.textContent !== 'Loading…') {{
    throw new Error('Expected active busy state on button during pre-flight fetches');
  }}

  // Concurrent second click must be ignored while first is in flight
  const p2 = sandbox.__ti.identifyTitle(42, btn);
  await p2;
  if (fetchResolvers.length !== 1) {{
    throw new Error('Concurrent identifyTitle should be guarded; fetches=' + fetchResolvers.length);
  }}

  // Resolve settings (web_enabled: false) and log fetch
  fetchResolvers[0].resolve({{ ok: true, json: async () => ({{ web_enabled: false }}) }});
  await new Promise(r => setImmediate(r));
  fetchResolvers[1].resolve({{ ok: true, json: async () => ({{ id: 42, title: 'Test', content_type: 'manga' }}) }});
  await p1;

  // Button restored cleanly in finally
  if (btn.disabled || btn.getAttribute('aria-busy') !== null || btn.textContent !== 'Identify') {{
    throw new Error('Expected button state restored after pre-flight fetches');
  }}

  // Dialog opened with clickable <a href="/settings">Open Settings</a>
  if (createdDialogs.length !== 1) throw new Error('Expected web-disabled dialog to open');
  const dlg = createdDialogs[0];
  function findNodes(node, out = []) {{
    out.push(node);
    for (const c of (node.children || [])) findNodes(c, out);
    return out;
  }}
  const all = findNodes(dlg);
  const link = all.find(n => n.tagName === 'A' && n.getAttribute('href') === '/settings' && n.textContent === 'Open Settings');
  if (!link) throw new Error('Expected clickable <a href="/settings">Open Settings</a> inside dialog');

  console.log('OK');
}}

run().catch(err => {{ console.error(err); process.exit(1); }});
"""
    assert _run_node(code) == "OK"


def test_gsm_games_filter_counts_search_error_banner_and_embedded_escape_vm():
    embedded_scripts = _extract_inline_scripts(game_matches_page(embedded=True))
    gsm_js = embedded_scripts[-1]

    code = f"""
const vm = require('vm');
const gsmJs = {json.dumps(gsm_js)};

const listenersByDoc = {{}};
const postedMessages = [];

function makeNode(id = '', tag = 'div') {{
  const attrs = {{}};
  const listeners = {{}};
  const node = {{
    id,
    tagName: tag.toUpperCase(),
    value: '',
    textContent: '',
    className: '',
    disabled: false,
    hidden: false,
    open: false,
    options: [],
    children: [],
    style: {{}},
    isConnected: true,
    classList: {{
      add() {{}},
      remove() {{}},
    }},
    setAttribute(k, v) {{ attrs[k] = String(v); }},
    getAttribute(k) {{ return k in attrs ? attrs[k] : null; }},
    removeAttribute(k) {{ delete attrs[k]; }},
    addEventListener(ev, fn) {{ (listeners[ev] ||= []).push(fn); }},
    dispatch(ev, obj = {{}}) {{
      obj.preventDefault ||= () => {{ obj.defaultPrevented = true; }};
      obj.stopPropagation ||= () => {{}};
      for (const fn of (listeners[ev] || [])) fn(obj);
    }},
    replaceChildren(...nodes) {{ this.children = [...nodes]; }},
    append(...nodes) {{
      for (const n of nodes) {{
        if (n && typeof n === 'object') n.parentNode = this;
        this.children.push(n);
      }}
    }},
    focus() {{ this._focused = true; sandbox.document.activeElement = this; }},
    closest() {{ return null; }},
    querySelector(sel) {{ return this._slots?.[sel] || null; }},
    querySelectorAll() {{ return []; }},
    reset() {{}},
  }};
  if (tag === 'section') {{
    const more = makeNode('', 'details');
    more._slots = {{ summary: makeNode('', 'summary'), '.gm-more-menu': makeNode('', 'div') }};
    node._slots = {{
      'strong': makeNode('', 'strong'),
      '.gm-preview-button': makeNode('', 'button'),
      '.gm-source span': makeNode('', 'span'),
      '.gm-source': makeNode('', 'div'),
      '.gm-game-filter': makeNode('', 'input'),
      'select': makeNode('', 'select'),
      '.gm-preview': makeNode('', 'div'),
      '.gm-more': more,
      '.gm-ignore': makeNode('', 'button'),
      '.gm-discard': makeNode('', 'button'),
      '.gm-accept': makeNode('', 'button'),
      '.gm-ai': makeNode('', 'button'),
      '.gm-remove': makeNode('', 'button'),
    }};
  }}
  return node;
}}

const map = new Map();
for (const id of ['gm-message','gm-error','gm-error-text','gm-retry','gm-search','gm-filter','gm-reload','gm-rows','gm-games-datalist','gm-new-game']) {{
  map.set(id, makeNode(id));
}}
const newGameSubmit = makeNode('', 'button');
newGameSubmit.textContent = 'Add game';
map.get('gm-new-game')._slots = {{ 'button[type="submit"]': newGameSubmit }};

const filterSel = map.get('gm-filter');
filterSel.value = 'review';
filterSel.options = [
  {{ value: 'review', textContent: 'Needs review' }},
  {{ value: 'all', textContent: 'All' }},
  {{ value: 'saved', textContent: 'Matched' }},
  {{ value: 'ignored', textContent: 'Ignored' }},
];

let failNext = true;
const mockPayload = {{
  games: [
    {{ id: 'g1', title: 'Steins;Gate', type: 'Visual Novel', vndb_id: 'v2002', names: ['Steins;Gate'] }},
    {{ id: 'g2', title: 'Clannad', type: 'Visual Novel', vndb_id: 'v4', names: ['Clannad'] }},
  ],
  sources: [
    {{ name: 'SG_EXE', lines: 100, game_id: null, title: null, explicit: false, ignored: false, suggestions: [] }},
    {{ name: 'MatchedGame', lines: 200, game_id: 'g1', title: 'Steins;Gate', explicit: true, ignored: false, suggestions: [] }},
    {{ name: 'NoiseApp', lines: 5, game_id: null, title: null, explicit: false, ignored: true, suggestions: [] }},
  ],
}};

const sandbox = {{
  console,
  Option: function(text, value) {{ return {{ textContent: text, value }}; }},
  FormData: function() {{ return {{ get: (k) => k === 'title' ? 'New VN' : k === 'type' ? 'Visual Novel' : '' }}; }},
  window: {{
    location: {{ origin: 'http://localhost:8000' }},
    innerWidth: 1280,
    parent: {{
      postMessage(msg, origin) {{ postedMessages.push({{ msg, origin }}); }},
    }},
  }},
  document: {{
    activeElement: null,
    getElementById: id => map.get(id) || null,
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener(ev, fn) {{ (listenersByDoc[ev] ||= []).push(fn); }},
    createElement: tag => makeNode('', tag),
  }},
  fetch: async (url) => {{
    if (failNext) {{
      failNext = false;
      return {{ ok: false, status: 503, json: async () => ({{ detail: 'Shared GSM history is not configured' }}) }};
    }}
    if (String(url).endsWith('/preview')) {{
      return {{ ok: true, status: 200, json: async () => ({{ target: 'Steins;Gate', lines: 100, changed_lines: 100, already_skipped: 0, samples: [], revision: 'rev1', export_pending: false }}) }};
    }}
    return {{ ok: true, status: 200, json: async () => mockPayload }};
  }},
}};
sandbox.window.document = sandbox.document;

vm.runInNewContext(gsmJs + '\\nthis.__gm = {{ gmLoad, gmRender, gmUpdateFilterCounts }};', sandbox);

async function run() {{
  await new Promise(r => setImmediate(r));
  // 1. Initial load failed -> honest error banner with server detail & Retry visible
  if (map.get('gm-error').hidden) throw new Error('Expected error banner visible on load failure');
  if (map.get('gm-error-text').textContent !== 'Shared GSM history is not configured') {{
    throw new Error('Expected real server detail in error banner, got: ' + map.get('gm-error-text').textContent);
  }}
  if (map.get('gm-retry').hidden) throw new Error('Expected Retry button visible');

  // 2. Clicking Retry reloads cleanly, populates filter counts & datalist
  await sandbox.__gm.gmLoad();
  if (!map.get('gm-error').hidden) throw new Error('Expected error banner cleared on retry success');
  const labels = Object.fromEntries(filterSel.options.map(o => [o.value, o.textContent]));
  if (labels.review !== 'Needs review (1)' || labels.all !== 'All (3)' || labels.saved !== 'Matched (1)' || labels.ignored !== 'Ignored (1)') {{
    throw new Error('Unexpected filter option counts: ' + JSON.stringify(labels));
  }}
  if (map.get('gm-games-datalist').children.length !== 2) {{
    throw new Error('Expected 2 games in datalist');
  }}

  // 3. Search filter narrows rows and Escape clears search
  filterSel.value = 'all';
  sandbox.__gm.gmRender();
  if (map.get('gm-rows').children.length !== 3) throw new Error('Expected 3 rows in All');
  map.get('gm-search').value = 'SG_EXE';
  map.get('gm-search').dispatch('input');
  if (map.get('gm-rows').children.length !== 1) throw new Error('Expected 1 row matching SG_EXE');
  map.get('gm-search').dispatch('keydown', {{ key: 'Escape' }});
  if (map.get('gm-search').value !== '' || map.get('gm-rows').children.length !== 3) {{
    throw new Error('Expected Escape to clear search and restore 3 rows');
  }}

  // 4. Inline preview moves focus to Cancel button and restores to triggering button on cancel
  const row0 = map.get('gm-rows').children[0];
  row0._slots['select'].value = 'g1';
  const previewBtn = row0._slots['.gm-preview-button'];
  previewBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  const previewPanel = row0._slots['.gm-preview'];
  if (previewPanel.hidden) throw new Error('Expected preview panel open');
  const bar = previewPanel.children[previewPanel.children.length - 1];
  const cancelBtn = bar.children.find(b => b.textContent === 'Cancel');
  if (!cancelBtn || !cancelBtn._focused) throw new Error('Expected focus moved to Cancel button on preview open');
  cancelBtn.dispatch('click');
  if (!previewPanel.hidden || !previewBtn._focused) throw new Error('Expected focus restored to triggering button on cancel');

  // 5. Embedded Escape posts gsm-matches-close to window.parent
  sandbox.document.activeElement = null;
  for (const fn of (listenersByDoc.keydown || [])) {{
    fn({{ key: 'Escape', defaultPrevented: false, preventDefault() {{}} }});
  }}
  if (postedMessages.length !== 1 || postedMessages[0].msg.type !== 'gsm-matches-close' || postedMessages[0].origin !== 'http://localhost:8000') {{
    throw new Error('Expected gsm-matches-close postMessage on Escape, got: ' + JSON.stringify(postedMessages));
  }}

  console.log('OK');
}}

run().catch(err => {{ console.error(err); process.exit(1); }});
"""
    assert _run_node(code) == "OK"


def test_title_identity_clear_error_recovery_and_dialog_focus_trap_vm():
    code = f"""
const vm = require('vm');
const tiJs = {json.dumps(TITLE_IDENTITY_JS)};

let createdDialogs = [];
let toasts = [];
let refreshCount = 0;
let trapCalls = [];
let fetchCalls = [];
let nextFetchImpl = null;

function makeNode(tag = 'div') {{
  const attrs = {{}};
  const listeners = {{}};
  const cls = new Set();
  const node = {{
    tagName: tag.toUpperCase(),
    textContent: '',
    innerHTML: '',
    className: '',
    disabled: false,
    dataset: {{}},
    style: {{}},
    children: [],
    isConnected: true,
    classList: {{
      add(c) {{ cls.add(c); }},
      remove(c) {{ cls.delete(c); }},
      contains(c) {{ return cls.has(c); }},
    }},
    setAttribute(k, v) {{ attrs[k] = String(v); }},
    getAttribute(k) {{ return k in attrs ? attrs[k] : null; }},
    removeAttribute(k) {{ delete attrs[k]; }},
    addEventListener(ev, fn) {{ (listeners[ev] ||= []).push(fn); }},
    dispatch(ev, obj = {{}}) {{
      for (const fn of (listeners[ev] || [])) fn(obj);
    }},
    append(...nodes) {{ this.children.push(...nodes); }},
    replaceChildren(...nodes) {{ this.children = [...nodes]; }},
    showModal() {{ this._open = true; }},
    close() {{ this._open = false; for (const fn of (listeners.close || [])) fn(); }},
    remove() {{ this._removed = true; createdDialogs = createdDialogs.filter(d => d !== this); }},
    focus() {{ this._focused = true; }},
    querySelector(sel) {{ return this._slots?.[sel] || null; }},
    querySelectorAll() {{ return []; }},
  }};
  if (tag === 'dialog') {{
    const queryEl = makeNode('input');
    const aiEl = makeNode('input');
    const refEl = makeNode('input');
    const submitBtn = makeNode('button');
    const formEl = makeNode('form');
    formEl.elements = {{ query: queryEl, ai: aiEl, provider_reference: refEl }};
    formEl._slots = {{ 'button[type="submit"]': submitBtn }};
    formEl.requestSubmit = () => {{}};
    node._slots = {{
      form: formEl,
      '.title-status': makeNode('p'),
      '.title-results': makeNode('div'),
      '.close-title': makeNode('button'),
      '.close-title-btn': makeNode('button'),
    }};
  }}
  return node;
}}

const sandbox = {{
  console,
  AbortController,
  setTimeout: () => 1,
  escapeHtml: s => String(s),
  loadLogs: () => {{ refreshCount++; }},
  window: {{
    showAppToast: (text) => toasts.push(text),
    litTrapFocus: (dlg, ev) => trapCalls.push({{ dlg, key: ev.key }}),
  }},
  document: {{
    activeElement: null,
    body: {{
      appendChild(el) {{ createdDialogs.push(el); return el; }},
    }},
    querySelector(sel) {{
      if (sel === 'dialog[data-title-identification]') return createdDialogs.find(d => d.dataset.titleIdentification === 'true') || null;
      return null;
    }},
    querySelectorAll: () => [],
    createElement: tag => makeNode(tag),
  }},
  fetch: (url, opts) => {{
    fetchCalls.push({{ url, opts }});
    return nextFetchImpl(url, opts);
  }},
}};
sandbox.window.document = sandbox.document;
vm.runInNewContext(tiJs + '\\nthis.__ti = {{ clearTitleIdentity, identifyTitle }};', sandbox);

async function run() {{
  const btn = makeNode('button');
  btn.textContent = 'Remove';

  // 1. First click arms button without firing DELETE
  await sandbox.__ti.clearTitleIdentity(77, btn);
  if (btn.dataset.armed !== '1' || btn.textContent !== 'Confirm remove?' || !btn.classList.contains('is-armed')) {{
    throw new Error('Expected first click to arm remove button');
  }}
  if (fetchCalls.length !== 0) throw new Error('Expected no fetch on first arming click');

  // 2. Second click rejects with network error -> busy state shown during flight, caught cleanly, restored in finally
  let rejectNet;
  nextFetchImpl = () => new Promise((_, rej) => {{ rejectNet = rej; }});
  const pNet = sandbox.__ti.clearTitleIdentity(77, btn);
  if (!btn.disabled || btn.getAttribute('aria-busy') !== 'true' || btn.textContent !== 'Clearing…') {{
    throw new Error('Expected disabled + aria-busy=true + Clearing… during DELETE flight');
  }}
  if (btn.dataset.armed !== '0' || btn.classList.contains('is-armed')) {{
    throw new Error('Expected button disarmed when DELETE starts');
  }}
  // Concurrent click while in-flight is ignored
  await sandbox.__ti.clearTitleIdentity(77, btn);
  if (fetchCalls.length !== 1) throw new Error('Expected concurrent clearTitleIdentity to be ignored while busy');

  rejectNet(new Error('Network offline'));
  await pNet;

  if (btn.disabled || btn.getAttribute('aria-busy') !== null || btn.textContent !== 'Remove') {{
    throw new Error('Expected button disabled=false, aria-busy cleared, text restored in finally after network error');
  }}
  if (toasts.length !== 1 || !toasts[0].includes('Could not remove saved title mapping') || !toasts[0].includes('Network offline')) {{
    throw new Error('Expected clear network error notification via tiNotify, got: ' + JSON.stringify(toasts));
  }}
  if (refreshCount !== 0) throw new Error('Expected no refresh after failed DELETE');

  // 3. HTTP error (500 with detail) surfaces detail and restores button in finally
  await sandbox.__ti.clearTitleIdentity(77, btn);
  nextFetchImpl = async () => ({{ ok: false, status: 500, json: async () => ({{ detail: 'Database locked' }}) }});
  await sandbox.__ti.clearTitleIdentity(77, btn);
  if (btn.disabled || btn.getAttribute('aria-busy') !== null || btn.textContent !== 'Remove') {{
    throw new Error('Expected button restored in finally after HTTP error');
  }}
  if (toasts[1] !== 'Could not remove saved title mapping: Database locked') {{
    throw new Error('Unexpected HTTP error toast: ' + toasts[1]);
  }}

  // 4. Success notifies, refreshes views, and restores button in finally
  await sandbox.__ti.clearTitleIdentity(77, btn);
  nextFetchImpl = async () => ({{ ok: true, status: 200 }});
  await sandbox.__ti.clearTitleIdentity(77, btn);
  if (btn.disabled || btn.getAttribute('aria-busy') !== null || btn.textContent !== 'Remove') {{
    throw new Error('Expected button restored in finally after DELETE success');
  }}
  if (toasts[2] !== 'Saved title mapping removed.' || refreshCount !== 1) {{
    throw new Error('Expected success toast and view refresh');
  }}

  // 5. Main identifyTitle <dialog> binds window.litTrapFocus(dialog, ev) on keydown
  nextFetchImpl = async (url) => {{
    if (url === '/api/title-identification/settings') {{
      return {{ ok: true, json: async () => ({{ web_enabled: true, local_ai_enabled: false, auto_suggest_enabled: false, provider_by_type: {{ manga: 'anilist' }} }}) }};
    }}
    return {{ ok: true, json: async () => ({{ id: 77, title: 'Yotsuba', content_type: 'manga', source: 'mokuro' }}) }};
  }};
  const opener = makeNode('button');
  opener.textContent = 'Identify';
  await sandbox.__ti.identifyTitle(77, opener);
  if (createdDialogs.length !== 1) throw new Error('Expected main identifyTitle dialog to open');
  const mainDlg = createdDialogs[0];
  mainDlg.dispatch('keydown', {{ key: 'Tab' }});
  if (trapCalls.length !== 1 || trapCalls[0].dlg !== mainDlg || trapCalls[0].key !== 'Tab') {{
    throw new Error('Expected main identifyTitle dialog keydown to delegate to window.litTrapFocus(dialog, ev), got: ' + JSON.stringify(trapCalls));
  }}

  console.log('OK');
}}

run().catch(err => {{ console.error(err); process.exit(1); }});
"""
    assert _run_node(code) == "OK"


def test_progress_esc_delegates_to_lit_esc_and_fallback_vm():
    code = f"""
const vm = require('vm');
const progressSrc = {json.dumps(PROGRESS_JS)};

let litEscCalls = [];
const sandbox = {{
  URL,
  URLSearchParams,
  console,
  setTimeout: () => 1,
  clearTimeout: () => {{}},
  localStorage: {{ getItem: () => null, setItem: () => {{}} }},
  history: {{ replaceState: () => {{}} }},
  window: {{
    location: {{ href: 'http://localhost/progress' }},
    matchMedia: () => ({{ matches: false }}),
    litEsc: (s) => {{ litEscCalls.push(s); return 'LIT:' + String(s ?? ''); }},
  }},
  document: {{
    getElementById: () => null,
    querySelectorAll: () => [],
    addEventListener: () => {{}},
  }},
  fetch: async () => ({{ ok: true, json: async () => ({{}}) }}),
}};
sandbox.window.document = sandbox.document;
vm.runInNewContext(progressSrc + '\\nthis.__test = {{ esc }};', sandbox);

// 1. Delegates to window.litEsc when available
const delegated = sandbox.__test.esc('<script>&"x"');
if (delegated !== 'LIT:<script>&"x"' || litEscCalls.length !== 1 || litEscCalls[0] !== '<script>&"x"') {{
  throw new Error('Expected esc() to delegate to window.litEsc, got: ' + delegated);
}}

// 2. Clean standalone fallback when window.litEsc is absent
delete sandbox.window.litEsc;
const escaped = sandbox.__test.esc(`<a & "b" 'c'>`);
if (escaped !== '&lt;a &amp; &quot;b&quot; &#39;c&#39;&gt;') {{
  throw new Error('Unexpected fallback esc() output: ' + escaped);
}}
if (sandbox.__test.esc(null) !== '' || sandbox.__test.esc(undefined) !== '') {{
  throw new Error('Expected fallback esc() to coerce nullish values to empty string');
}}

console.log('OK');
"""
    assert _run_node(code) == "OK"
