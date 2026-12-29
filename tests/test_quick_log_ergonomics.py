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

    # window.openQuickLog prefill support (title, content_type, series_key, season/episode, notes, hydration, focus trap)
    for needle in (
        "window.openQuickLog = function(prefill)",
        "prefill.series_key",
        "prefill.season_number",
        "prefill.episode_number",
        "prefill.notes",
        "hydratePrefillFromSeries",
        "nextPosition(p, ct)",
        "window.litTrapFocus(dlg, ev)",
    ):
        assert needle in html, f"Missing expected openQuickLog prefill token: {needle}"

    # Shared CSS styles for chips, repeat button, score estimate, and nav badge
    for css_needle in (
        ".ql-dur-chips",
        ".ql-dur-chip",
        ".ql-repeat-btn",
        ".ql-score-est",
        ".ql-preset-undo",
        ".nav-badge",
    ):
        assert css_needle in SHARED_CSS, f"Missing expected CSS rule: {css_needle}"

    # APG tabs, novalidate, score estimate, compact presets, in-dialog preset undo, and nav inbox badge hooks
    for needle in (
        'id="nav-inbox-badge" hidden',
        'role="tablist"',
        'id="fab-ql-tab-manual" role="tab" aria-selected="true" aria-controls="fab-ql-form" tabindex="0"',
        'id="fab-ql-tab-yt" role="tab" aria-selected="false" aria-controls="fab-ql-yt-form" tabindex="-1"',
        'id="fab-ql-form" role="tabpanel" aria-labelledby="fab-ql-tab-manual" autocomplete="off" novalidate',
        'id="fab-ql-yt-form" role="tabpanel" aria-labelledby="fab-ql-tab-yt" autocomplete="off" novalidate hidden',
        'id="fab-ql-score-est"',
        'class="ql-presets-bar is-empty" id="fab-ql-presets"',
        '<div id="fab-ql-preset-undo" class="ql-preset-undo" role="status" aria-live="polite" hidden>',
        '<button type="button" id="fab-ql-preset-undo-btn" class="skip">Undo</button>',
        '<button type="button" id="fab-ql-preset-undo-dismiss" class="secondary" aria-label="Dismiss">×</button>',
        "Save current as preset",
        "window.refreshNavInboxBadge",
    ):
        assert needle in html, f"Missing expected upgraded Quick Log / nav token: {needle}"

    # Verify #fab-ql-preset-undo is directly INSIDE <dialog id="fab-log-dialog"> above #fab-ql-form (stays visible across tabs)
    dlg_start = html.index('<dialog class="fab-log-dialog" id="fab-log-dialog"')
    dlg_end = html.index("</dialog>", dlg_start)
    form_start = html.index('<form class="fab-log-body" id="fab-ql-form"', dlg_start, dlg_end)
    undo_pos = html.index('id="fab-ql-preset-undo"', dlg_start, dlg_end)
    assert dlg_start < undo_pos < form_start < dlg_end


def test_extracted_js_from_styles_and_pages_passes_node_check(client, tmp_path):
    node_bin = _find_node()
    if not node_bin:
        pytest.skip("node binary not available")

    # 1. nav_html() script from app/web/styles.py (both full & zero-storage modes)
    for nav_name, nav in (
        ("nav_styles.js", nav_html(active="home")),
        ("nav_styles_no_storage.js", nav_html(active="", parent_active="reading", include_client_storage=False)),
    ):
        nav_scripts = re.findall(r"<script>(.*?)</script>", nav, re.S)
        assert len(nav_scripts) == 1
        nav_js = tmp_path / nav_name
        nav_js.write_text(nav_scripts[0], encoding="utf-8")
        res_nav = subprocess.run([node_bin, "--check", str(nav_js)], capture_output=True, text=True)
        assert res_nav.returncode == 0, f"{nav_name} failed node --check:\n{res_nav.stderr}"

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


def test_nav_shell_runtime_stopwatch_toast_quick_log_and_apg_tabs(tmp_path):
    """Execute the real inline script from nav_html() in Node VM to verify AC-1..AC-4 behavior."""
    node_bin = _find_node()
    if not node_bin:
        pytest.skip("node binary not available")

    nav = nav_html(active="home")
    assert 'href="/progress"' not in nav
    nav_scripts = re.findall(r"<script>(.*?)</script>", nav, re.S)
    assert len(nav_scripts) == 1
    script_file = tmp_path / "nav_runtime.js"
    script_file.write_text(nav_scripts[0], encoding="utf-8")

    harness = f"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const code = fs.readFileSync({str(script_file)!r}, 'utf8');

class FakeClassList {{
  constructor(initial = []) {{ this._set = new Set(initial); }}
  add(...xs) {{ xs.forEach(x => this._set.add(x)); }}
  remove(...xs) {{ xs.forEach(x => this._set.delete(x)); }}
  contains(x) {{ return this._set.has(x); }}
  toggle(x, force) {{
    if (force === undefined) {{
      if (this._set.has(x)) {{ this._set.delete(x); return false; }}
      this._set.add(x); return true;
    }}
    if (force) {{ this._set.add(x); return true; }}
    this._set.delete(x); return false;
  }}
}}

function makeEl(id, tag = 'DIV', opts = {{}}) {{
  const attrs = new Map(Object.entries(opts.attrs || {{}}));
  const listeners = new Map();
  const el = {{
    id,
    tagName: tag.toUpperCase(),
    value: opts.value ?? '',
    textContent: opts.textContent ?? '',
    _innerHTML: '',
    hidden: Boolean(opts.hidden),
    disabled: Boolean(opts.disabled),
    open: Boolean(opts.open),
    checked: Boolean(opts.checked),
    title: opts.title ?? '',
    isConnected: true,
    offsetParent: {{}},
    dataset: {{ ...(opts.dataset || {{}}) }},
    classList: new FakeClassList(opts.classes || []),
    children: [],
    parentNode: null,
    options: opts.options || [],
    style: {{}},
    setAttribute(k, v) {{ attrs.set(k, String(v)); if (k === 'open') this.open = true; }},
    getAttribute(k) {{ return attrs.has(k) ? attrs.get(k) : null; }},
    removeAttribute(k) {{ attrs.delete(k); }},
    hasAttribute(k) {{ return attrs.has(k); }},
    addEventListener(type, fn) {{
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    }},
    dispatch(type, ev = {{}}) {{
      const event = {{
        type,
        target: ev.target || this,
        currentTarget: this,
        defaultPrevented: false,
        propagationStopped: false,
        preventDefault() {{ this.defaultPrevented = true; }},
        stopPropagation() {{ this.propagationStopped = true; }},
        ...ev,
      }};
      for (const fn of (listeners.get(type) || []).slice()) fn(event);
      return event;
    }},
    appendChild(child) {{
      child.parentNode = this;
      this.children.push(child);
      if (this.tagName === 'SELECT') this.options.push(child);
      return child;
    }},
    contains(other) {{
      if (!other) return false;
      if (other === this) return true;
      return this.children.some(c => c.contains(other));
    }},
    closest(sel) {{
      let cur = this;
      while (cur) {{
        if (sel.startsWith('#') && cur.id === sel.slice(1)) return cur;
        if (sel.startsWith('.') && cur.classList.contains(sel.slice(1))) return cur;
        cur = cur.parentNode;
      }}
      return null;
    }},
    querySelector(sel) {{
      return this.querySelectorAll(sel)[0] || null;
    }},
    querySelectorAll(sel) {{
      const out = [];
      const match = (n) => {{
        if (sel === '[aria-invalid="true"]') return n.getAttribute('aria-invalid') === 'true';
        if (sel.startsWith('.')) return n.classList.contains(sel.slice(1));
        if (sel.startsWith('#')) return n.id === sel.slice(1);
        if (sel.includes('button') && n.tagName === 'BUTTON') return true;
        if (sel.includes('a') && n.tagName === 'A') return true;
        return false;
      }};
      const walk = (n) => {{
        for (const c of n.children) {{
          if (match(c)) out.push(c);
          walk(c);
        }}
      }};
      walk(this);
      return out;
    }},
    focus() {{ doc.activeElement = this; this.dispatch('focus'); }},
    blur() {{ if (doc.activeElement === this) doc.activeElement = null; this.dispatch('blur'); }},
    select() {{}},
    scrollIntoView() {{}},
    showModal() {{ this.open = true; }},
    close() {{ if (!this.open) return; this.open = false; this.dispatch('close'); }},
    getBoundingClientRect() {{ return {{ height: 64 }}; }},
    get innerHTML() {{ return this._innerHTML; }},
    set innerHTML(html) {{
      this._innerHTML = String(html || '');
      this.children = [];
      // Parse rendered buttons for presets and suggestions so tests can click real elements
      const btnRe = /<button\\b([^>]*)>([\\s\\S]*?)<\\/button>/g;
      let m;
      while ((m = btnRe.exec(this._innerHTML)) !== null) {{
        const rawAttrs = m[1];
        const inner = m[2].replace(/<[^>]+>/g, '').trim();
        const clsM = /class="([^"]+)"/.exec(rawAttrs);
        const idM = /id="([^"]+)"/.exec(rawAttrs);
        const ds = {{}};
        const dataRe = /data-([a-z-]+)="([^"]*)"/g;
        let dm;
        while ((dm = dataRe.exec(rawAttrs)) !== null) {{
          const camel = dm[1].replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
          ds[camel] = dm[2];
        }}
        const child = makeEl(idM ? idM[1] : '', 'BUTTON', {{
          classes: clsM ? clsM[1].split(/\\s+/) : [],
          dataset: ds,
          textContent: inner,
        }});
        this.appendChild(child);
      }}
    }},
  }};
  return el;
}}

const els = new Map();
function reg(el) {{ if (el.id) els.set(el.id, el); return el; }}

// Build DOM tree needed by nav_html() script
reg(makeEl('shell-health', 'SPAN', {{ hidden: true }}));
reg(makeEl('shell-health-dot', 'SPAN'));
reg(makeEl('shell-health-text', 'SPAN'));
reg(makeEl('app-topbar', 'HEADER'));
reg(makeEl('topbar-nav', 'NAV'));
const navInboxBadge = reg(makeEl('nav-inbox-badge', 'SPAN', {{ hidden: true, classes: ['nav-badge'] }}));
const toolsToggle = reg(makeEl('topbar-tools-toggle', 'BUTTON', {{ attrs: {{ 'aria-expanded': 'false' }} }}));
const toolsDrawer = reg(makeEl('topbar-tools-drawer', 'NAV'));
const swWidget = reg(makeEl('sw-widget', 'DIV'));
const swDisplay = reg(makeEl('sw-display', 'SPAN', {{ textContent: '00:00' }}));
const swToggle = reg(makeEl('sw-toggle', 'BUTTON', {{ textContent: 'Start' }}));
const swReset = reg(makeEl('sw-reset', 'BUTTON', {{ textContent: 'Reset', attrs: {{ 'aria-label': 'Reset stopwatch' }} }}));
const swLogBtn = reg(makeEl('sw-log', 'BUTTON', {{ disabled: true, textContent: 'Log elapsed' }}));
const swMiniPill = reg(makeEl('sw-mini-pill', 'BUTTON', {{ hidden: true }}));
const swMiniTime = reg(makeEl('sw-mini-time', 'SPAN', {{ textContent: '00:00' }}));
swMiniPill.appendChild(swMiniTime);
toolsDrawer.appendChild(swWidget);
swWidget.appendChild(swToggle);
swWidget.appendChild(swReset);
swWidget.appendChild(swLogBtn);
const railBtn = reg(makeEl('rail-ql-btn', 'BUTTON'));
toolsDrawer.appendChild(railBtn);

const fab = reg(makeEl('fab-log', 'BUTTON'));
const dlg = reg(makeEl('fab-log-dialog', 'DIALOG'));
const tabListEl = reg(makeEl('fab-ql-tablist', 'DIV'));
const tabManualBtn = reg(makeEl('fab-ql-tab-manual', 'BUTTON', {{ classes: ['is-active'], attrs: {{ 'aria-selected': 'true', tabindex: '0' }} }}));
const tabYtBtn = reg(makeEl('fab-ql-tab-yt', 'BUTTON', {{ attrs: {{ 'aria-selected': 'false', tabindex: '-1' }} }}));
tabListEl.appendChild(tabManualBtn);
tabListEl.appendChild(tabYtBtn);

const form = reg(makeEl('fab-ql-form', 'FORM'));
const ytForm = reg(makeEl('fab-ql-yt-form', 'FORM', {{ hidden: true }}));
const titleEl = reg(makeEl('fab-ql-title', 'INPUT', {{ value: '' }}));
const typeEl = reg(makeEl('fab-ql-type', 'SELECT', {{ value: 'anime' }}));
const unitEl = reg(makeEl('fab-ql-unit', 'SELECT', {{ value: 'minutes' }}));
const activityEl = reg(makeEl('fab-ql-activity', 'SELECT', {{ value: 'listening' }}));
const langEl = reg(makeEl('fab-ql-language', 'SELECT', {{ value: 'ja', options: [{{ value: 'ja' }}, {{ value: 'en' }}] }}));
const tsEl = reg(makeEl('fab-ql-timestamp', 'INPUT', {{ value: '' }}));
const tsNowBtn = reg(makeEl('fab-ql-ts-now', 'BUTTON'));
const seriesEl = reg(makeEl('fab-ql-series', 'INPUT', {{ value: '' }}));
const amountEl = reg(makeEl('fab-ql-amount', 'INPUT', {{ value: '' }}));
const amountLabel = reg(makeEl('fab-ql-amount-label', 'SPAN', {{ textContent: 'Amount (minutes)' }}));
const scoreEstEl = reg(makeEl('fab-ql-score-est', 'SPAN', {{ hidden: true }}));
const posWrap = reg(makeEl('fab-ql-pos-wrap', 'DIV'));
const posLabel = reg(makeEl('fab-ql-pos-label', 'LABEL'));
const seasonEl = reg(makeEl('fab-ql-season', 'INPUT', {{ value: '' }}));
const epEl = reg(makeEl('fab-ql-episode', 'INPUT', {{ value: '' }}));
const notesEl = reg(makeEl('fab-ql-notes', 'INPUT', {{ value: '' }}));
const suggestEl = reg(makeEl('fab-ql-suggest', 'DIV', {{ hidden: true }}));
const hintEl = reg(makeEl('fab-ql-hint', 'P'));
const qlErrEl = reg(makeEl('fab-ql-err', 'DIV', {{ hidden: true }}));
const subBtn = reg(makeEl('fab-ql-submit', 'BUTTON', {{ textContent: 'Log & submit' }}));
const qBtn = reg(makeEl('fab-ql-queue', 'BUTTON', {{ textContent: 'Queue only' }}));
const locBtn = reg(makeEl('fab-ql-local', 'BUTTON', {{ textContent: 'Save locally (skip Tadoku)' }}));
const closeBtn = reg(makeEl('fab-ql-close', 'BUTTON'));
const repeatLastBtn = reg(makeEl('ql-repeat-last', 'BUTTON', {{ hidden: true }}));

const presetsBarEl = reg(makeEl('fab-ql-presets', 'DIV', {{ classes: ['ql-presets-bar', 'is-empty'] }}));
const presetListEl = reg(makeEl('fab-ql-preset-list', 'DIV', {{ hidden: true }}));
const savePresetBtn = reg(makeEl('fab-ql-save-preset', 'BUTTON', {{ textContent: 'Save current as preset' }}));
const presetSaveRow = reg(makeEl('fab-ql-preset-save-row', 'DIV', {{ hidden: true }}));
const presetNameEl = reg(makeEl('fab-ql-preset-name', 'INPUT'));
const presetModeEl = reg(makeEl('fab-ql-preset-mode', 'SELECT', {{ value: 'pending' }}));
const presetConfirmBtn = reg(makeEl('fab-ql-preset-confirm', 'BUTTON', {{ textContent: 'Save' }}));
const presetCancelBtn = reg(makeEl('fab-ql-preset-cancel', 'BUTTON'));
const presetUndoEl = reg(makeEl('fab-ql-preset-undo', 'DIV', {{ hidden: true, classes: ['ql-preset-undo'], attrs: {{ role: 'status', 'aria-live': 'polite' }} }}));
const presetUndoMsgEl = reg(makeEl('fab-ql-preset-undo-msg', 'SPAN', {{ classes: ['ql-preset-undo-msg'] }}));
const presetUndoBtn = reg(makeEl('fab-ql-preset-undo-btn', 'BUTTON', {{ classes: ['skip'], textContent: 'Undo' }}));
const presetUndoDismissBtn = reg(makeEl('fab-ql-preset-undo-dismiss', 'BUTTON', {{ classes: ['secondary'], textContent: '×', attrs: {{ 'aria-label': 'Dismiss' }} }}));
presetUndoEl.appendChild(presetUndoMsgEl);
presetUndoEl.appendChild(presetUndoBtn);
presetUndoEl.appendChild(presetUndoDismissBtn);
presetSaveRow.appendChild(presetNameEl);
presetsBarEl.appendChild(presetSaveRow);
presetsBarEl.appendChild(presetListEl);

const durChipsEl = reg(makeEl('fab-ql-dur-chips', 'DIV'));
const durLabelEl = reg(makeEl('fab-ql-dur-label', 'SPAN', {{ textContent: 'Add min' }}));
durChipsEl.appendChild(durLabelEl);
const chipDefs = [
  ['15', '+15m'],
  ['24', '+24m'],
  ['30', '+30m'],
  ['60', '+60m'],
];
const chipBtns = chipDefs.map(([v, txt]) => {{
  const b = makeEl('', 'BUTTON', {{ classes: ['ql-dur-chip'], dataset: {{ addMin: v, addVal: v }}, textContent: txt }});
  durChipsEl.appendChild(b);
  return b;
}});
form.appendChild(titleEl);
form.appendChild(amountEl);
form.appendChild(tsEl);
form.appendChild(presetsBarEl);
form.appendChild(presetUndoEl);
dlg.appendChild(form);
dlg.appendChild(ytForm);

const ytUrlEl = reg(makeEl('fab-ql-yt-url', 'INPUT', {{ value: '' }}));
const ytMinEl = reg(makeEl('fab-ql-yt-minutes', 'INPUT', {{ value: '' }}));
const ytNotesEl = reg(makeEl('fab-ql-yt-notes', 'INPUT', {{ value: '' }}));
const ytUseTsEl = reg(makeEl('fab-ql-yt-use-ts', 'INPUT'));
const ytRewatchEl = reg(makeEl('fab-ql-yt-rewatch', 'INPUT'));
const ytInfoEl = reg(makeEl('fab-ql-yt-info', 'P', {{ hidden: true }}));
const ytErrEl = reg(makeEl('fab-ql-yt-err', 'DIV', {{ hidden: true }}));
const ytSubBtn = reg(makeEl('fab-ql-yt-submit', 'BUTTON', {{ textContent: 'Log & submit' }}));
const ytQueueBtn = reg(makeEl('fab-ql-yt-queue', 'BUTTON', {{ textContent: 'Queue only' }}));
const ytLocalBtn = reg(makeEl('fab-ql-yt-local', 'BUTTON', {{ textContent: 'Save locally' }}));
const ytSnippetEl = reg(makeEl('fab-ql-yt-snippet', 'PRE'));
const ytCopyBtn = reg(makeEl('fab-ql-yt-copy', 'BUTTON', {{ textContent: 'Copy snippet' }}));
ytForm.appendChild(ytUrlEl);
ytForm.appendChild(ytMinEl);

const toastEl = reg(makeEl('global-toast', 'DIV', {{ classes: ['global-toast', 'hidden'] }}));
const toastMsgEl = makeEl('', 'SPAN', {{ classes: ['toast-msg'] }});
const toastUndoBtn = makeEl('', 'BUTTON', {{ classes: ['toast-undo'], hidden: true, textContent: 'Undo' }});
const toastDismissBtn = makeEl('', 'BUTTON', {{ classes: ['toast-dismiss'], textContent: '×' }});
toastEl.appendChild(toastMsgEl);
toastEl.appendChild(toastUndoBtn);
toastEl.appendChild(toastDismissBtn);

const docListeners = new Map();
const winListeners = new Map();
const doc = {{
  title: 'Dashboard — Immersion Tracker',
  hidden: false,
  activeElement: null,
  documentElement: {{ style: {{ setProperty() {{}} }} }},
  getElementById(id) {{ return els.get(id) || null; }},
  querySelectorAll() {{ return []; }},
  createElement(tag) {{ return makeEl('', tag); }},
  addEventListener(type, fn) {{
    if (!docListeners.has(type)) docListeners.set(type, []);
    docListeners.get(type).push(fn);
  }},
  dispatch(type, ev = {{}}) {{
    const event = {{
      type,
      defaultPrevented: false,
      preventDefault() {{ this.defaultPrevented = true; }},
      ...ev,
    }};
    for (const fn of (docListeners.get(type) || []).slice()) fn(event);
    return event;
  }},
}};

const store = new Map();
const localStorage = {{
  getItem(k) {{ return store.has(k) ? store.get(k) : null; }},
  setItem(k, v) {{ store.set(k, String(v)); }},
  removeItem(k) {{ store.delete(k); }},
}};

let nextTimerId = 1;
const timers = new Map();
function fakeSetTimeout(fn, ms) {{
  const id = nextTimerId++;
  timers.set(id, {{ fn, ms: ms || 0 }});
  return id;
}}
function fakeClearTimeout(id) {{ timers.delete(id); }}
function runTimers(filterFn) {{
  for (const [id, t] of Array.from(timers.entries())) {{
    if (!filterFn || filterFn(t)) {{
      timers.delete(id);
      t.fn();
    }}
  }}
}}

let nowMs = 1_700_000_000_000;
const FakeDate = class extends Date {{
  constructor(...args) {{ super(...(args.length ? args : [nowMs])); }}
  static now() {{ return nowMs; }}
}};

const fetchLog = [];
let fetchHandler = async (url, init) => ({{ ok: true, status: 200, async json() {{ return {{}}; }} }});
let dashSummaryCalls = 0;
let visualsCalls = 0;

const sandbox = {{
  window: null,
  document: doc,
  localStorage,
  Event: class FakeEvent {{}},
  Date: FakeDate,
  setTimeout: fakeSetTimeout,
  clearTimeout: fakeClearTimeout,
  setInterval() {{ return nextTimerId++; }},
  clearInterval() {{}},
  innerWidth: 500,
  location: {{ origin: 'http://localhost:8000' }},
  addEventListener(type, fn) {{
    if (!winListeners.has(type)) winListeners.set(type, []);
    winListeners.get(type).push(fn);
  }},
  fetch: async (url, init = {{}}) => {{
    fetchLog.push({{ url: String(url), method: (init.method || 'GET').toUpperCase(), body: init.body || null }});
    return fetchHandler(String(url), init);
  }},
  litEsc: (s) => String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c])),
  refreshDashboardSummary: () => {{ dashSummaryCalls++; }},
  refreshImmersionVisuals: (force) => {{ if (force === true) visualsCalls++; }},
  console,
}};
sandbox.window = sandbox;

vm.runInNewContext(code, sandbox);

(async () => {{
  // === AC-1: Mobile Stopwatch #sw-mini-pill, drawer auto-close, #sw-reset arming, ticking on Log elapsed, document.title ===
  sandbox.immersionStopwatch.start();
  nowMs += 125_000; // 02:05
  sandbox.immersionStopwatch.pause();
  sandbox.immersionStopwatch.start();
  assert.strictEqual(doc.title, '⏱ 02:05 · Dashboard — Immersion Tracker');
  assert.strictEqual(swMiniPill.hidden, false);

  // Tap #sw-mini-pill on mobile (<960px): stops propagation & opens drawer via setToolsOpen
  const pillEv = swMiniPill.dispatch('click');
  assert.strictEqual(pillEv.propagationStopped, true, '#sw-mini-pill must call stopPropagation');
  assert.strictEqual(toolsDrawer.classList.contains('is-open'), true, 'Drawer must open on #sw-mini-pill tap');
  assert.strictEqual(toolsToggle.getAttribute('aria-expanded'), 'true');

  // Even if a click bubbles to document from inner #sw-mini-time, drawer must NOT self-close
  doc.dispatch('click', {{ target: swMiniTime }});
  assert.strictEqual(toolsDrawer.classList.contains('is-open'), true, 'Document click-outside must exempt #sw-mini-pill');

  // Clicking outside DOES close the drawer
  doc.dispatch('click', {{ target: fab }});
  assert.strictEqual(toolsDrawer.classList.contains('is-open'), false);

  // Re-open drawer, then click Log elapsed: drawer auto-closes AND stopwatch keeps running!
  swMiniPill.dispatch('click');
  assert.strictEqual(toolsDrawer.classList.contains('is-open'), true);
  swLogBtn.dispatch('click');
  assert.strictEqual(toolsDrawer.classList.contains('is-open'), false, 'openQuickLog must auto-close #topbar-tools-drawer');
  assert.strictEqual(dlg.open, true);
  assert.strictEqual(amountEl.value, '2');
  assert.strictEqual(sandbox.immersionStopwatch.load().running, true, 'Stopwatch must keep ticking when Log elapsed opens dialog');

  // Closing/cancelling Quick Log must NOT stop/reset the stopwatch
  dlg.close();
  assert.strictEqual(sandbox.immersionStopwatch.load().running, true, 'Cancelling Quick Log must keep stopwatch ticking');

  // 2-click inline arming on #sw-reset when elapsed > 0
  swReset.dispatch('click');
  assert.strictEqual(swReset.classList.contains('is-armed'), true, 'First reset click must arm button');
  assert.strictEqual(swReset.textContent, 'Confirm reset?');
  assert.strictEqual(swReset.getAttribute('aria-label'), 'Confirm reset stopwatch');
  assert.strictEqual(sandbox.immersionStopwatch.load().running, true, 'First reset click must NOT wipe stopwatch');

  // 4s auto-disarm timer resets button without wiping stopwatch
  runTimers(t => t.ms === 4000);
  assert.strictEqual(swReset.classList.contains('is-armed'), false, '4s timer must disarm #sw-reset');
  assert.strictEqual(swReset.textContent, 'Reset');
  assert.strictEqual(sandbox.immersionStopwatch.load().running, true);

  // Pause restores original base document.title
  sandbox.immersionStopwatch.pause();
  assert.strictEqual(doc.title, 'Dashboard — Immersion Tracker', 'Pause must restore base document.title');

  // Arm + 2nd click resets paused session
  swReset.dispatch('click');
  assert.strictEqual(swReset.classList.contains('is-armed'), true);
  swReset.dispatch('click');
  assert.strictEqual(swReset.classList.contains('is-armed'), false);
  assert.strictEqual(sandbox.immersionStopwatch.elapsedMs(), 0, '2nd reset click must reset stopwatch');

  // Starting, clicking Log elapsed, and SUBMITTING Quick Log resets stopwatch & saves season/episode
  sandbox.immersionStopwatch.start();
  nowMs += 180_000; // 3 min
  swLogBtn.dispatch('click');
  assert.strictEqual(sandbox.immersionStopwatch.load().running, true);
  titleEl.value = 'Frieren';
  seasonEl.value = '1';
  epEl.value = '12';
  let inFlightSubText = '';
  let inFlightBusy = '';
  fetchHandler = async (url, init) => {{
    if (url === '/api/logs' && (init.method || 'GET').toUpperCase() === 'POST') {{
      inFlightSubText = subBtn.textContent;
      inFlightBusy = form.getAttribute('aria-busy');
      return {{ ok: true, status: 201, async json() {{ return {{ id: 77 }}; }} }};
    }}
    if (url === '/api/logs/77/approve') return {{ ok: true, status: 200, async json() {{ return {{ ok: true }}; }} }};
    if (url === '/api/metrics') return {{ ok: true, status: 200, async json() {{ return {{ tadoku_pending: 2, tadoku_ready: 1 }}; }} }};
    return {{ ok: true, status: 200, async json() {{ return []; }} }};
  }};
  // Cmd/Ctrl+Enter inside form triggers primary submit
  form.dispatch('keydown', {{ key: 'Enter', ctrlKey: true, target: titleEl }});
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(inFlightSubText, 'Submitting…', 'Primary submit must show Submitting…');
  assert.strictEqual(inFlightBusy, 'true', 'Form must have aria-busy="true" during submit');
  assert.strictEqual(subBtn.textContent, 'Log & submit', 'Button text must restore after submit');
  assert.strictEqual(form.getAttribute('aria-busy'), null);
  assert.strictEqual(sandbox.immersionStopwatch.load().running, false, 'Successful submit must stop/reset stopwatch');
  assert.strictEqual(sandbox.immersionStopwatch.elapsedMs(), 0);
  assert.strictEqual(doc.title, 'Dashboard — Immersion Tracker');

  // Verify season & episode persisted in lit:lastQuickLog and restored on Repeat Last
  const savedLast = JSON.parse(localStorage.getItem('lit:lastQuickLog'));
  assert.strictEqual(savedLast.season, 1);
  assert.strictEqual(savedLast.episode, 12);
  repeatLastBtn.dispatch('click');
  assert.strictEqual(titleEl.value, 'Frieren');
  assert.strictEqual(seasonEl.value, '1');
  assert.strictEqual(epEl.value, '12');

  // === AC-2: Unified Undo Toast (custom onUndo, undoLabel, error fallback) + Dashboard refresh on undo ===
  let customUndone = 0;
  sandbox.showAppToast('Archived item', {{
    undoLabel: 'Restore',
    onUndo: async () => {{ customUndone++; }},
  }});
  assert.strictEqual(toastEl.classList.contains('hidden'), false);
  assert.strictEqual(toastUndoBtn.hidden, false);
  assert.strictEqual(toastUndoBtn.textContent, 'Restore');
  toastUndoBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.strictEqual(customUndone, 1, 'Custom onUndo callback must run');

  // Rejecting onUndo shows actionable error toast with Retry undo
  sandbox.showAppToast('Deleted preset', {{
    onUndo: async () => {{ throw new Error('boom'); }},
  }});
  toastUndoBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.strictEqual(toastMsgEl.textContent, 'Undo failed: boom');
  assert.strictEqual(toastUndoBtn.hidden, false, 'Failed custom onUndo must offer Retry undo');
  assert.strictEqual(toastUndoBtn.textContent, 'Retry undo');

  // undoLogById & undoLastLog both refresh Dashboard summary + visuals
  fetchHandler = async (url, init) => {{
    if (url === '/api/logs/77' && init.method === 'DELETE') return {{ ok: true, status: 200, async json() {{ return {{ ok: true }}; }} }};
    if (url === '/api/logs/undo-last' && init.method === 'POST') return {{ ok: true, status: 200, async json() {{ return {{ ok: true, deleted: {{ id: 76, title: 'Yotsuba' }} }}; }} }};
    if (url === '/api/metrics') return {{ ok: true, status: 200, async json() {{ return {{ tadoku_pending: 0, tadoku_ready: 0 }}; }} }};
    return {{ ok: true, status: 200, async json() {{ return []; }} }};
  }};
  dashSummaryCalls = 0;
  visualsCalls = 0;
  await sandbox.undoLogById(77);
  assert.strictEqual(dashSummaryCalls, 1, 'undoLogById must call refreshDashboardSummary');
  assert.strictEqual(visualsCalls, 1, 'undoLogById must call refreshImmersionVisuals(true)');
  await sandbox.undoLastLog();
  assert.strictEqual(dashSummaryCalls, 2, 'undoLastLog must call refreshDashboardSummary');
  assert.strictEqual(visualsCalls, 2, 'undoLastLog must call refreshImmersionVisuals(true)');

  // === AC-3: Unit-aware quick-add chips + live Tadoku score estimate ===
  unitEl.value = 'characters';
  activityEl.value = 'reading';
  amountEl.value = '2000';
  unitEl.dispatch('change');
  assert.deepStrictEqual(chipBtns.map(b => b.textContent), ['+5k', '+10k', '+25k', '+50k']);
  chipBtns[1].dispatch('click'); // +10k
  assert.strictEqual(unitEl.value, 'characters', 'Chip click must NOT clobber characters unit');
  assert.strictEqual(amountEl.value, '12000', 'Chip click must add 10000 to existing 2000');
  assert.strictEqual(scoreEstEl.hidden, false);
  assert.strictEqual(scoreEstEl.textContent, '≈ 30.0 pts est.');

  unitEl.value = 'comic_pages';
  amountEl.value = '10';
  unitEl.dispatch('change');
  assert.deepStrictEqual(chipBtns.map(b => b.textContent), ['+10p', '+25p', '+50p', '+100p']);
  chipBtns[2].dispatch('click'); // +50p
  assert.strictEqual(unitEl.value, 'comic_pages');
  assert.strictEqual(amountEl.value, '60');
  assert.strictEqual(scoreEstEl.textContent, '≈ 12.0 pts est.');

  unitEl.value = 'sentences';
  amountEl.value = '';
  unitEl.dispatch('change');
  assert.deepStrictEqual(chipBtns.map(b => b.textContent), ['+25', '+50', '+100', '+250']);
  chipBtns[0].dispatch('click');
  assert.strictEqual(unitEl.value, 'sentences');
  assert.strictEqual(amountEl.value, '25');
  assert.strictEqual(scoreEstEl.textContent, '≈ 1.3 pts est.');

  unitEl.value = 'minutes_high_density';
  activityEl.value = 'listening';
  amountEl.value = '';
  unitEl.dispatch('change');
  assert.deepStrictEqual(chipBtns.map(b => b.textContent), ['+15m', '+24m', '+30m', '+60m']);
  chipBtns[1].dispatch('click');
  assert.strictEqual(unitEl.value, 'minutes_high_density');
  assert.strictEqual(amountEl.value, '24');
  assert.strictEqual(scoreEstEl.textContent, '≈ 9.6 pts est.');

  // === AC-3: Recent & active works shown when #fab-ql-title focused with empty query ===
  fetchHandler = async (url) => {{
    if (url === '/api/catalog') return {{ ok: true, status: 200, async json() {{ return [
      {{ series_key: 'anime:frieren', display_title: 'Frieren', content_type: 'anime', default_unit: 'minutes' }},
    ]; }} }};
    if (url === '/api/progress') return {{ ok: true, status: 200, async json() {{ return {{
      items: [
        {{ series_key: 'anime:frieren', title: 'Frieren', content_type: 'anime', progress_status: 'active', last_logged: '2026-12-28T10:00:00Z' }},
        {{ series_key: 'book:kuma', title: 'Kuma', content_type: 'book', progress_status: 'active', last_logged: '2026-12-27T10:00:00Z' }},
      ],
    }}; }} }};
    if (url === '/api/logs?limit=20') return {{ ok: true, status: 200, async json() {{ return [
      {{ title: 'Podcast Ep 9', content_type: 'podcast', unit: 'minutes' }},
    ]; }} }};
    if (url === '/api/quick-log/presets') return {{ ok: true, status: 200, async json() {{ return []; }} }};
    return {{ ok: true, status: 200, async json() {{ return []; }} }};
  }};
  titleEl.value = '';
  titleEl.focus();
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(suggestEl.hidden, false, 'Empty title focus must show recent suggestions');
  assert(suggestEl.innerHTML.includes('Recent'), 'Recent heading/label must appear');
  assert(suggestEl.innerHTML.includes('Frieren') && suggestEl.innerHTML.includes('Podcast Ep 9'));

  // === AC-3: Inline validation (novalidate + aria-invalid + clear on input) + Queueing…/Saving… ===
  titleEl.value = '';
  amountEl.value = '10';
  qBtn.dispatch('click');
  assert.strictEqual(qlErrEl.hidden, false);
  assert.strictEqual(titleEl.getAttribute('aria-invalid'), 'true');
  form.dispatch('input');
  assert.strictEqual(qlErrEl.hidden, true);
  assert.strictEqual(titleEl.getAttribute('aria-invalid'), null);

  let qInFlight = '';
  let locInFlight = '';
  fetchHandler = async (url, init) => {{
    if (url === '/api/logs' && (init.method || 'GET').toUpperCase() === 'POST') {{
      const payload = JSON.parse(init.body);
      if (payload.tadoku_mode === 'pending') qInFlight = qBtn.textContent;
      if (payload.tadoku_mode === 'never') locInFlight = locBtn.textContent;
      return {{ ok: true, status: 201, async json() {{ return {{ id: 88 }}; }} }};
    }}
    if (url === '/api/quick-log/presets') return {{ ok: true, status: 200, async json() {{ return []; }} }};
    return {{ ok: true, status: 200, async json() {{ return {{}}; }} }};
  }};
  titleEl.value = 'Queued Work';
  amountEl.value = '15';
  qBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(qInFlight, 'Queueing…');
  assert.strictEqual(qBtn.textContent, 'Queue only');

  titleEl.value = 'Local Work';
  amountEl.value = '15';
  locBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(locInFlight, 'Saving…');
  assert.strictEqual(locBtn.textContent, 'Save locally (skip Tadoku)');

  // === AC-3 & In-Dialog Preset Delete Undo: compact bar, 2-click arming, in-dialog Undo & close handoff ===
  sandbox.openQuickLog();
  await new Promise(r => setImmediate(r));
  assert.strictEqual(presetsBarEl.classList.contains('is-empty'), true);
  assert.strictEqual(presetListEl.hidden, true);
  assert.strictEqual(savePresetBtn.textContent, 'Save current as preset');
  assert.strictEqual(presetUndoEl.hidden, true);

  // Now simulate 1 saved preset and verify 2-click arming + IN-DIALOG Undo recreation while dialog remains open
  let presetRestored = null;
  let presetDeleted = false;
  fetchHandler = async (url, init) => {{
    if (url === '/api/quick-log/presets' && (init.method || 'GET').toUpperCase() === 'GET') {{
      return {{ ok: true, status: 200, async json() {{ return presetDeleted && !presetRestored ? [] : [
        {{ id: 'p1', name: 'iTalki 60m', title: 'iTalki', content_type: 'study', amount: 60, unit: 'minutes', activity: 'speaking', language: 'ja', tadoku_mode: 'pending' }},
      ]; }} }};
    }}
    if (url === '/api/quick-log/presets/p1' && init.method === 'DELETE') {{
      presetDeleted = true;
      return {{ ok: true, status: 200, async json() {{ return {{ ok: true }}; }} }};
    }}
    if (url === '/api/quick-log/presets' && init.method === 'POST') {{
      presetRestored = JSON.parse(init.body);
      return {{ ok: true, status: 201, async json() {{ return presetRestored; }} }};
    }}
    return {{ ok: true, status: 200, async json() {{ return []; }} }};
  }};
  // Dismiss any prior log-creation toast before verifying in-dialog preset delete undo
  toastDismissBtn.dispatch('click');
  assert.strictEqual(toastEl.classList.contains('hidden'), true);

  presetNameEl.value = 'iTalki 60m';
  titleEl.value = 'iTalki';
  amountEl.value = '60';
  presetConfirmBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(presetsBarEl.classList.contains('is-empty'), false);
  assert.strictEqual(presetListEl.hidden, false);
  const delBtn = presetListEl.querySelector('.ql-preset-del');
  assert(delBtn, 'Rendered preset delete button must exist');
  delBtn.dispatch('click');
  assert.strictEqual(delBtn.classList.contains('is-armed'), true, '1st click on preset delete must arm');
  assert.strictEqual(presetDeleted, false);
  delBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.strictEqual(presetDeleted, true, '2nd click on preset delete must DELETE');
  assert.strictEqual(dlg.open, true, 'Dialog must stay open after preset delete');
  assert.strictEqual(dlg.contains(presetUndoEl), true, '#fab-ql-preset-undo must live inside #fab-log-dialog');
  assert.strictEqual(presetUndoEl.hidden, false, 'Preset delete must show inline #fab-ql-preset-undo inside dialog');
  assert(presetUndoMsgEl.textContent.includes('iTalki 60m'), 'Inline undo bar must mention deleted preset');
  assert.strictEqual(toastEl.classList.contains('hidden'), true, 'Global toast behind dialog backdrop must NOT be used while dialog is open');

  // Clicking in-dialog Undo restores preset via POST while dialog remains open
  presetRestored = null;
  presetUndoBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert(presetRestored && presetRestored.id === 'p1', 'In-dialog Undo must recreate deleted preset via POST /api/quick-log/presets');
  assert.strictEqual(dlg.open, true, 'Dialog must remain open after in-dialog preset Undo');
  assert.strictEqual(presetUndoEl.hidden, true, 'In-dialog Undo bar must hide after restoring preset');
  assert.strictEqual(doc.activeElement, presetsBarEl, 'Restoring preset must return focus to #fab-ql-presets');
  assert(hintEl.textContent.includes('Restored preset: iTalki 60m'), 'Restoring preset must confirm in #fab-ql-hint');
  assert.strictEqual(presetListEl.hidden, false, 'Restored preset must reappear in list');

  // Verify 10s auto-hide timer clears #fab-ql-preset-undo cleanly
  presetDeleted = false;
  const delBtn2 = presetListEl.querySelector('.ql-preset-del');
  delBtn2.dispatch('click');
  delBtn2.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.strictEqual(presetUndoEl.hidden, false);
  runTimers(t => t.ms === 10000);
  assert.strictEqual(presetUndoEl.hidden, true, '10s timer must auto-hide #fab-ql-preset-undo');

  // Verify Dismiss button hides #fab-ql-preset-undo and prevents handoff on close
  presetDeleted = false;
  presetRestored = null;
  presetNameEl.value = 'iTalki 60m';
  presetConfirmBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  const delBtnDismiss = presetListEl.querySelector('.ql-preset-del');
  delBtnDismiss.dispatch('click');
  delBtnDismiss.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.strictEqual(presetUndoEl.hidden, false);
  presetUndoDismissBtn.dispatch('click');
  assert.strictEqual(presetUndoEl.hidden, true, 'Dismiss button must hide #fab-ql-preset-undo');
  assert.strictEqual(doc.activeElement, presetsBarEl, 'Dismiss must return focus to #fab-ql-presets');

  // Verify dialog close during active undo window hides bar and hands off Undo to global toast
  presetDeleted = false;
  presetRestored = null;
  presetNameEl.value = 'iTalki 60m';
  presetConfirmBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  const delBtn3 = presetListEl.querySelector('.ql-preset-del');
  delBtn3.dispatch('click');
  delBtn3.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.strictEqual(presetUndoEl.hidden, false);
  dlg.close();
  assert.strictEqual(presetUndoEl.hidden, true, 'Closing dialog must hide #fab-ql-preset-undo');
  assert.strictEqual(toastEl.classList.contains('hidden'), false, 'Closing dialog mid-undo must hand off Undo to global toast');
  presetRestored = null;
  toastUndoBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert(presetRestored && presetRestored.id === 'p1', 'Handed-off toast Undo must restore preset after dialog close');

  // Re-open dialog for APG Tabs tests below
  sandbox.openQuickLog();
  await new Promise(r => setImmediate(r));

  // === AC-3: WAI-ARIA APG Tabs keyboard navigation ===
  tabManualBtn.focus();
  tabManualBtn.dispatch('keydown', {{ key: 'ArrowRight' }});
  assert.strictEqual(tabYtBtn.getAttribute('aria-selected'), 'true');
  assert.strictEqual(tabYtBtn.getAttribute('tabindex'), '0');
  assert.strictEqual(tabManualBtn.getAttribute('tabindex'), '-1');
  assert.strictEqual(ytForm.hidden, false);
  assert.strictEqual(form.hidden, true);
  assert.strictEqual(doc.activeElement, tabYtBtn, 'ArrowRight must focus YouTube tab button');

  tabYtBtn.dispatch('keydown', {{ key: 'Home' }});
  assert.strictEqual(tabManualBtn.getAttribute('aria-selected'), 'true');
  assert.strictEqual(tabManualBtn.getAttribute('tabindex'), '0');
  assert.strictEqual(tabYtBtn.getAttribute('tabindex'), '-1');
  assert.strictEqual(doc.activeElement, tabManualBtn);

  tabManualBtn.dispatch('keydown', {{ key: 'End' }});
  assert.strictEqual(tabYtBtn.getAttribute('aria-selected'), 'true');
  assert.strictEqual(doc.activeElement, tabYtBtn);

  // YouTube tab in-flight Fetching… + aria-busy="true" via Cmd/Ctrl+Enter
  ytUrlEl.value = 'https://youtu.be/dQw4w9WgXcQ';
  let ytInFlightText = '';
  let ytInFlightBusy = '';
  fetchHandler = async (url) => {{
    if (url === '/api/quick-log/youtube-url') {{
      ytInFlightText = ytSubBtn.textContent;
      ytInFlightBusy = ytForm.getAttribute('aria-busy');
      return {{ ok: true, status: 200, async json() {{ return {{ accepted: true, log_id: 99, message: 'Logged #99' }}; }} }};
    }}
    return {{ ok: true, status: 200, async json() {{ return {{}}; }} }};
  }};
  ytForm.dispatch('keydown', {{ key: 'Enter', metaKey: true, target: ytUrlEl }});
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(ytInFlightText, 'Fetching…');
  assert.strictEqual(ytInFlightBusy, 'true');
  assert.strictEqual(ytSubBtn.textContent, 'Log & submit');

  // === AC-4: Nav Inbox badge (lazy /api/metrics + silent offline fallback) ===
  fetchHandler = async (url) => {{
    if (url === '/api/metrics') return {{ ok: true, status: 200, async json() {{ return {{ tadoku_pending: 4, tadoku_ready: 2 }}; }} }};
    return {{ ok: true, status: 200, async json() {{ return {{}}; }} }};
  }};
  await sandbox.refreshNavInboxBadge();
  assert.strictEqual(navInboxBadge.hidden, false);
  assert.strictEqual(navInboxBadge.textContent, '6');

  fetchHandler = async () => {{ throw new Error('offline'); }};
  await sandbox.refreshNavInboxBadge(); // must not throw or clear/show error visibly
  assert.strictEqual(navInboxBadge.textContent, '6');

  await sandbox.refreshNavInboxBadge(120);
  assert.strictEqual(navInboxBadge.textContent, '99+');
  await sandbox.refreshNavInboxBadge(0);
  assert.strictEqual(navInboxBadge.hidden, true);

  console.log('ALL_OK');
}})().catch(err => {{
  console.error(err);
  process.exit(1);
}});
"""
    res = subprocess.run([node_bin, "-e", harness], capture_output=True, text=True)
    assert res.returncode == 0, f"nav_html runtime test failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "ALL_OK" in res.stdout


def test_quick_log_focus_trap_and_hydrate_season_rollover(tmp_path):
    """fab-log-dialog keydown delegates to window.litTrapFocus (even under non-modal fallback) and hydratePrefillFromSeries rolls over season_totals."""
    node_bin = _find_node()
    if not node_bin:
        pytest.skip("node binary not available")

    nav = nav_html(active="home")
    nav_scripts = re.findall(r"<script>(.*?)</script>", nav, re.S)
    assert len(nav_scripts) == 1
    script_file = tmp_path / "nav_trap_rollover.js"
    script_file.write_text(nav_scripts[0], encoding="utf-8")

    harness = f"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const code = fs.readFileSync({str(script_file)!r}, 'utf8');

function makeEl(id, tag = 'DIV', opts = {{}}) {{
  const attrs = new Map(Object.entries(opts.attrs || {{}}));
  const listeners = new Map();
  const el = {{
    id,
    tagName: tag.toUpperCase(),
    value: opts.value ?? '',
    textContent: opts.textContent ?? '',
    innerHTML: '',
    hidden: Boolean(opts.hidden),
    disabled: Boolean(opts.disabled),
    open: Boolean(opts.open),
    isConnected: true,
    dataset: {{}},
    options: opts.options || [],
    style: {{}},
    classList: {{ add() {{}}, remove() {{}}, toggle() {{}}, contains() {{ return false; }} }},
    setAttribute(k, v) {{ attrs.set(k, String(v)); if (k === 'open') this.open = true; }},
    getAttribute(k) {{ return attrs.has(k) ? attrs.get(k) : null; }},
    removeAttribute(k) {{ attrs.delete(k); if (k === 'open') this.open = false; }},
    hasAttribute(k) {{ return attrs.has(k); }},
    addEventListener(type, fn) {{
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    }},
    dispatch(type, ev = {{}}) {{
      const event = {{ type, target: ev.target || this, currentTarget: this, preventDefault() {{}}, stopPropagation() {{}}, ...ev }};
      for (const fn of (listeners.get(type) || []).slice()) fn(event);
      return event;
    }},
    querySelector() {{ return null; }},
    querySelectorAll() {{ return []; }},
    contains() {{ return false; }},
    focus() {{ doc.activeElement = this; }},
    close() {{ this.open = false; this.removeAttribute('open'); this.dispatch('close'); }},
  }};
  return el;
}}

const els = new Map();
const reg = (el) => {{ els.set(el.id, el); return el; }};

// Dialog intentionally omits showModal so openQuickLog exercises the non-modal setAttribute('open', '') fallback
const dlg = reg(makeEl('fab-log-dialog', 'DIALOG'));
const form = reg(makeEl('fab-ql-form', 'FORM'));
const titleEl = reg(makeEl('fab-ql-title', 'INPUT'));
const typeEl = reg(makeEl('fab-ql-type', 'SELECT', {{ value: 'anime' }}));
const unitEl = reg(makeEl('fab-ql-unit', 'SELECT', {{ value: 'minutes' }}));
const activityEl = reg(makeEl('fab-ql-activity', 'SELECT', {{ value: 'listening' }}));
const langEl = reg(makeEl('fab-ql-language', 'SELECT', {{ value: 'ja', options: [{{ value: 'ja' }}] }}));
const seriesEl = reg(makeEl('fab-ql-series', 'INPUT'));
const amountEl = reg(makeEl('fab-ql-amount', 'INPUT'));
const seasonEl = reg(makeEl('fab-ql-season', 'INPUT'));
const epEl = reg(makeEl('fab-ql-episode', 'INPUT'));
const notesEl = reg(makeEl('fab-ql-notes', 'INPUT'));
const hintEl = reg(makeEl('fab-ql-hint', 'P'));
reg(makeEl('fab-ql-pos-wrap', 'DIV'));
reg(makeEl('fab-ql-pos-label', 'LABEL'));
reg(makeEl('fab-ql-err', 'DIV', {{ hidden: true }}));
reg(makeEl('fab-ql-suggest', 'DIV', {{ hidden: true }}));
reg(makeEl('fab-ql-presets', 'DIV'));
reg(makeEl('fab-ql-preset-list', 'DIV', {{ hidden: true }}));

const doc = {{
  title: 'Dashboard',
  hidden: false,
  activeElement: null,
  documentElement: {{ style: {{ setProperty() {{}} }} }},
  getElementById(id) {{ return els.get(id) || null; }},
  querySelectorAll() {{ return []; }},
  addEventListener() {{}},
}};

const trapCalls = [];
const sandbox = {{
  window: null,
  document: doc,
  localStorage: {{ getItem() {{ return null; }}, setItem() {{}}, removeItem() {{}} }},
  Event: class FakeEvent {{}},
  setTimeout: (fn) => {{ fn(); return 1; }},
  clearTimeout() {{}},
  setInterval: () => 1,
  clearInterval() {{}},
  location: {{ origin: 'http://localhost:8000' }},
  addEventListener() {{}},
  litEsc: (s) => String(s ?? ''),
  litTrapFocus: (container, ev) => {{ trapCalls.push({{ container, key: ev.key, shiftKey: Boolean(ev.shiftKey) }}); }},
  fetch: async (url) => {{
    if (url === '/api/catalog') {{
      return {{ ok: true, status: 200, async json() {{ return [
        {{ series_key: 'anime:bocchi', display_title: 'Bocchi', content_type: 'anime', default_unit: 'minutes' }},
      ]; }} }};
    }}
    if (url === '/api/progress') {{
      return {{ ok: true, status: 200, async json() {{ return {{
        items: [
          {{
            series_key: 'anime:bocchi',
            title: 'Bocchi',
            content_type: 'anime',
            progress_status: 'active',
            progress_season: 1,
            progress_episode: 12,
            season_totals: {{ '1': 12, '2': 12 }},
          }},
        ],
      }}; }} }};
    }}
    if (url.startsWith('/api/logs')) {{
      return {{ ok: true, status: 200, async json() {{ return [{{ amount: 24, unit: 'minutes', activity: 'listening', language: 'ja' }}]; }} }};
    }}
    return {{ ok: true, status: 200, async json() {{ return []; }} }};
  }},
  console,
}};
sandbox.window = sandbox;

vm.runInNewContext(code, sandbox);

(async () => {{
  // 1. Focus trap on <dialog id="fab-log-dialog"> under non-modal fallback
  sandbox.openQuickLog();
  assert.strictEqual(dlg.open, true);
  assert.strictEqual(dlg.getAttribute('open'), '');
  dlg.dispatch('keydown', {{ key: 'Tab', shiftKey: false }});
  dlg.dispatch('keydown', {{ key: 'Tab', shiftKey: true }});
  assert.strictEqual(trapCalls.length, 2, 'Expected fab-log-dialog keydown to delegate to window.litTrapFocus(dlg, ev)');
  assert.strictEqual(trapCalls[0].container, dlg);
  assert.strictEqual(trapCalls[0].key, 'Tab');
  assert.strictEqual(trapCalls[0].shiftKey, false);
  assert.strictEqual(trapCalls[1].container, dlg);
  assert.strictEqual(trapCalls[1].shiftKey, true);

  // 2a. hydratePrefillFromSeries rolls over S01E13 -> S02E01 when prefilled with auto_next: true
  sandbox.openQuickLog({{
    title: 'Bocchi',
    content_type: 'anime',
    series_key: 'anime:bocchi',
    season_number: 1,
    episode_number: 13,
    auto_next: true,
  }});
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(seasonEl.value, '2', 'Expected season rollover to 2');
  assert.strictEqual(epEl.value, '1', 'Expected episode rollover to 1');
  assert.ok(hintEl.textContent.includes('S02E01'), 'Expected hint to show next S02E01');

  // 2b. hydratePrefillFromSeries also rolls over S01E13 -> S02E01 when matching progress_episode + 1 (even without auto_next)
  sandbox.openQuickLog({{
    title: 'Bocchi',
    content_type: 'anime',
    series_key: 'anime:bocchi',
    season_number: 1,
    episode_number: 13,
  }});
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(seasonEl.value, '2');
  assert.strictEqual(epEl.value, '1');

  // 2c. Already-rolled S02E01 stays S02E01
  sandbox.openQuickLog({{
    title: 'Bocchi',
    content_type: 'anime',
    series_key: 'anime:bocchi',
    season_number: 2,
    episode_number: 1,
    auto_next: true,
  }});
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(seasonEl.value, '2');
  assert.strictEqual(epEl.value, '1');

  // 2d. Explicit Repeat-Last of S01E12 (not exceeding season_totals and not auto_next) is preserved as S01E12
  sandbox.openQuickLog({{
    title: 'Bocchi',
    content_type: 'anime',
    series_key: 'anime:bocchi',
    season_number: 1,
    episode_number: 12,
    hint: 'Repeated last log: Bocchi',
  }});
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.strictEqual(seasonEl.value, '1');
  assert.strictEqual(epEl.value, '12');

  console.log('TRAP_AND_ROLLOVER_OK');
}})().catch(err => {{
  console.error(err);
  process.exit(1);
}});
"""
    res = subprocess.run([node_bin, "-e", harness], capture_output=True, text=True)
    assert res.returncode == 0, f"Focus trap & rollover test failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "TRAP_AND_ROLLOVER_OK" in res.stdout
