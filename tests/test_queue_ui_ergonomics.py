"""Tests for /queue keyboard-first triage (j/k/a/s/e/Esc/?) and honest loading/error/retry/truncation states."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient

from app.web.pages import queue_page
from app.web.queue_ui import QUEUE_JS


def _queue_page_client() -> TestClient:
    test_app = FastAPI()

    @test_app.get("/queue", response_class=HTMLResponse)
    def _queue():
        return queue_page()

    return TestClient(test_app)


def test_queue_page_renders_ergonomics_hooks():
    """GET /queue returns 200 OK with keyboard triage, shortcut help, error/retry, and truncation hooks."""
    tc = _queue_page_client()
    r = tc.get("/queue")
    assert r.status_code == 200
    html = r.text

    # Keyboard-first triage handlers and discoverable help popover
    assert "handleQueueKeydown" in html
    assert "bindQueueKeyboardTriage" in html
    assert "moveQueueSelection" in html
    assert "toggleQueueShortcutsHelp" in html
    assert "btn-queue-shortcuts" in html
    assert "? Shortcuts" in html
    assert "q-shortcuts-dialog" in html
    assert ".kbd-active" in html

    # Honest loading, error/retry, and truncation UI hooks
    assert "setQueueLoadingIndicator" in html
    assert "renderQueueError" in html
    assert 'role="alert"' in html
    assert "q-error-banner" in html
    assert "btn-queue-retry" in html
    assert "q-truncation-notice" in html
    assert "QUEUE_FETCH_LIMIT" in html
    assert "approve or skip items to load more." in html
    # escapeHtml delegates to window.litEsc when available
    assert "window.litEsc" in QUEUE_JS


def test_queue_escape_html_delegates_to_lit_esc_with_fallback():
    """escapeHtml delegates to window.litEsc when present and falls back cleanly in standalone harnesses."""
    harness = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const queueJs = fs.readFileSync(process.argv[2], 'utf8');
const escLine = queueJs.split('\n').find(l => l.startsWith('function escapeHtml('));
assert.ok(escLine, 'escapeHtml definition not found');

// 1. Delegates to window.litEsc when present
let delegatedWith = null;
const ctxWithLit = vm.createContext({
  window: {
    litEsc(v) {
      delegatedWith = v;
      return 'DELEGATED:' + String(v);
    },
  },
});
vm.runInContext(escLine, ctxWithLit);
assert.equal(ctxWithLit.escapeHtml('<b>hi</b>'), 'DELEGATED:<b>hi</b>');
assert.equal(delegatedWith, '<b>hi</b>');

// 2. Falls back cleanly when window.litEsc is unavailable
const ctxFallback = vm.createContext({ window: {} });
vm.runInContext(escLine, ctxFallback);
assert.equal(
  ctxFallback.escapeHtml(`<a href="x" title='y'>&</a>`),
  '&lt;a href=&quot;x&quot; title=&#39;y&#39;&gt;&amp;&lt;/a&gt;'
);
assert.equal(ctxFallback.escapeHtml(null), '');
console.log('OK');
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as qf:
        qf.write(QUEUE_JS)
        queue_path = Path(qf.name)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as hf:
        hf.write(harness)
        harness_path = Path(hf.name)
    try:
        res = subprocess.run(
            ["node", str(harness_path), str(queue_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"escapeHtml test failed:\n{res.stderr}"
        assert res.stdout.strip() == "OK"
    finally:
        queue_path.unlink(missing_ok=True)
        harness_path.unlink(missing_ok=True)


def test_queue_js_valid_syntax_via_node_check():
    """QUEUE_JS passes `node --check` without syntax errors."""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(QUEUE_JS)
        js_path = Path(f.name)
    try:
        res = subprocess.run(
            ["node", "--check", str(js_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"node --check failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    finally:
        js_path.unlink(missing_ok=True)


def test_queue_js_error_retry_loading_truncation_and_keyboard_triage():
    """Behavioral Node.js harness for loading/error/retry, 200-item truncation, and j/k/a/s/e/Esc/? triage."""
    harness = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const queueJs = fs.readFileSync(process.argv[2], 'utf8');

// Minimal DOM implementation sufficient for queue rendering, events, and keyboard triage
class FakeClassList {
  constructor(el) { this.el = el; this._set = new Set(); }
  add(...cls) { cls.forEach(c => { if (c) this._set.add(c); }); }
  remove(...cls) { cls.forEach(c => this._set.delete(c)); }
  contains(c) { return this._set.has(c); }
  toggle(c, force) {
    if (force === undefined) {
      if (this._set.has(c)) { this._set.delete(c); return false; }
      this._set.add(c); return true;
    }
    if (force) { this._set.add(c); return true; }
    this._set.delete(c); return false;
  }
}

class FakeElement {
  constructor(tag) {
    this.tagName = String(tag || 'DIV').toUpperCase();
    this.id = '';
    this.className = '';
    this.classList = new FakeClassList(this);
    this.dataset = {};
    this.attributes = {};
    this.style = {};
    this.children = [];
    this.parentNode = null;
    this.hidden = false;
    this.disabled = false;
    this.value = '';
    this._textContent = '';
    this._innerHTML = '';
    this.listeners = {};
    this.scrolledCount = 0;
    this.focusedCount = 0;
    this.isConnected = true;
  }
  set textContent(v) { this._textContent = String(v ?? ''); }
  get textContent() { return this._textContent; }
  set innerHTML(v) {
    this._innerHTML = String(v ?? '');
    this.children = [];
  }
  get innerHTML() { return this._innerHTML; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null; }
  removeAttribute(k) { delete this.attributes[k]; }
  appendChild(child) {
    if (!child) return child;
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
  insertBefore(newNode, refNode) {
    newNode.parentNode = this;
    const idx = this.children.indexOf(refNode);
    if (idx < 0) this.children.push(newNode);
    else this.children.splice(idx, 0, newNode);
    return newNode;
  }
  insertAdjacentElement(pos, el) {
    if (!this.parentNode) return el;
    el.parentNode = this.parentNode;
    const idx = this.parentNode.children.indexOf(this);
    if (pos === 'afterend' && idx >= 0) {
      this.parentNode.children.splice(idx + 1, 0, el);
    } else {
      this.parentNode.children.push(el);
    }
    return el;
  }
  remove() {
    if (!this.parentNode) return;
    const idx = this.parentNode.children.indexOf(this);
    if (idx >= 0) this.parentNode.children.splice(idx, 1);
    this.parentNode = null;
  }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  dispatchEvent(ev) {
    const fns = this.listeners[ev.type] || [];
    for (const fn of fns) fn(ev);
  }
  click() {
    this.dispatchEvent({ type: 'click', target: this, currentTarget: this, preventDefault() {}, stopPropagation() {} });
  }
  focus() {
    this.focusedCount += 1;
    activeEl = this;
  }
  scrollIntoView() {
    this.scrolledCount += 1;
  }
  contains(node) {
    if (node === this) return true;
    for (const c of this.children) {
      if (c.contains && c.contains(node)) return true;
    }
    return false;
  }
  _walk(pred, out) {
    for (const c of this.children) {
      if (pred(c)) out.push(c);
      if (c._walk) c._walk(pred, out);
    }
    return out;
  }
  querySelectorAll(sel) {
    if (sel === 'tr[data-log-id]') {
      return this._walk(n => n.tagName === 'TR' && n.dataset && n.dataset.logId != null, []);
    }
    if (sel === '.q-chip[data-q-status]') {
      return [];
    }
    if (sel === '#groups tr.inline-edit-row' || sel === 'tr.inline-edit-row') {
      return this._walk(n => n.tagName === 'TR' && n.className.includes('inline-edit-row'), []);
    }
    if (sel === '#groups tr.is-editing' || sel === 'tr.is-editing') {
      return this._walk(n => n.tagName === 'TR' && n.classList.contains('is-editing'), []);
    }
    return [];
  }
  querySelector(sel) {
    if (sel === 'tbody') {
      // Lazily attach a real tbody child for rendered group divs
      let tb = this.children.find(c => c.tagName === 'TBODY');
      if (!tb) {
        tb = new FakeElement('tbody');
        this.appendChild(tb);
      }
      return tb;
    }
    if (sel === '.q-error-banner') {
      return this._innerHTML.includes('q-error-banner') ? { className: 'q-error-banner' } : null;
    }
    if (sel === '#btn-queue-retry') {
      if (!this._innerHTML.includes('btn-queue-retry')) return null;
      if (!this._retryBtn) {
        this._retryBtn = new FakeElement('button');
        this._retryBtn.id = 'btn-queue-retry';
      }
      return this._retryBtn;
    }
    if (sel === 'input[name="title"]') {
      if (!this._titleInput) {
        this._titleInput = new FakeElement('input');
        this._titleInput.name = 'title';
      }
      return this._titleInput;
    }
    if (sel === '#btn-queue-shortcuts') return elementsById.get('btn-queue-shortcuts') || null;
    if (sel === '#btn-queue-shortcuts-close') return elementsById.get('btn-queue-shortcuts-close') || null;
    if (sel.startsWith('#groups tr[data-log-id="')) {
      const id = sel.match(/data-log-id="(\d+)"/)?.[1];
      return this._walk(n => n.tagName === 'TR' && String(n.dataset.logId) === String(id), [])[0] || null;
    }
    return null;
  }
}

const elementsById = new Map();
const container = new FakeElement('div');
const groupsEl = new FakeElement('div');
groupsEl.id = 'groups';
container.appendChild(groupsEl);

const qCountEl = new FakeElement('span');
qCountEl.id = 'q-count';
const qSubEl = new FakeElement('span');
qSubEl.id = 'q-sub';
qSubEl.textContent = 'loading…';
const msgEl = new FakeElement('span');
msgEl.id = 'msg';

elementsById.set('groups', groupsEl);
elementsById.set('q-count', qCountEl);
elementsById.set('q-sub', qSubEl);
elementsById.set('msg', msgEl);

// Pre-register shortcuts dialog/button inside filter bar when created
let activeEl = null;
let openDialog = null;
const docListeners = {};

const fakeDocument = {
  head: new FakeElement('head'),
  body: new FakeElement('body'),
  get activeElement() { return activeEl; },
  addEventListener(type, fn) {
    if (!docListeners[type]) docListeners[type] = [];
    docListeners[type].push(fn);
  },
  dispatchKeydown(opts) {
    let prevented = false;
    const ev = {
      type: 'keydown',
      key: opts.key,
      shiftKey: !!opts.shiftKey,
      ctrlKey: !!opts.ctrlKey,
      metaKey: !!opts.metaKey,
      altKey: !!opts.altKey,
      target: opts.target || activeEl || fakeDocument.body,
      get defaultPrevented() { return prevented; },
      preventDefault() { prevented = true; },
    };
    for (const fn of (docListeners.keydown || [])) fn(ev);
    return ev;
  },
  getElementById(id) {
    if (elementsById.has(id)) return elementsById.get(id);
    const found = container._walk(n => n.id === id, [])[0] || null;
    if (found) return found;
    return null;
  },
  querySelector(sel) {
    if (sel === 'dialog[open]') return openDialog;
    if (sel.startsWith('#groups tr[data-log-id="')) {
      return groupsEl.querySelector(sel);
    }
    return null;
  },
  querySelectorAll(sel) {
    if (sel === '#groups tr.inline-edit-row' || sel === '#groups tr.is-editing') {
      return groupsEl.querySelectorAll(sel);
    }
    return [];
  },
  createElement(tag) {
    const el = new FakeElement(tag);
    // When queue-filter-bar is built via innerHTML, wire synthetic shortcut elements so getElementById finds them
    const origDesc = Object.getOwnPropertyDescriptor(FakeElement.prototype, 'innerHTML');
    Object.defineProperty(el, 'innerHTML', {
      get() { return origDesc.get.call(this); },
      set(v) {
        origDesc.set.call(this, v);
        if (String(v).includes('q-shortcuts-dialog')) {
          const btn = new FakeElement('button');
          btn.id = 'btn-queue-shortcuts';
          const closeBtn = new FakeElement('button');
          closeBtn.id = 'btn-queue-shortcuts-close';
          const dlg = new FakeElement('div');
          dlg.id = 'q-shortcuts-dialog';
          dlg.hidden = true;
          dlg.setAttribute('role', 'dialog');
          elementsById.set('btn-queue-shortcuts', btn);
          elementsById.set('btn-queue-shortcuts-close', closeBtn);
          elementsById.set('q-shortcuts-dialog', dlg);
        }
      },
    });
    return el;
  },
};

let fetchMode = 'ok';
let queuePayload = [];
let loadingSeenDuringFetch = false;
const postCalls = [];

async function fakeFetch(url, opts) {
  const method = (opts && opts.method) || 'GET';
  if (url.startsWith('/api/queue')) {
    const loadEl = fakeDocument.getElementById('q-loading');
    loadingSeenDuringFetch = !!(loadEl && !loadEl.hidden);
    if (fetchMode === 'http500') {
      return {
        ok: false,
        status: 500,
        statusText: 'Internal Server Error',
        json: async () => ({ detail: 'database unavailable' }),
      };
    }
    if (fetchMode === 'network_err') {
      throw new Error('Failed to fetch');
    }
    return { ok: true, status: 200, json: async () => queuePayload };
  }
  if (method === 'POST' && url.startsWith('/api/logs/')) {
    postCalls.push({ url, method });
    const id = Number(url.split('/')[3]);
    // Remove item from subsequent queuePayload so loadQueue reflects approval/skip
    queuePayload = queuePayload.filter(item => item.id !== id);
    return {
      ok: true,
      status: 200,
      json: async () => ({ id, tadoku_status: url.endsWith('/approve') ? 'pushed' : 'skipped' }),
    };
  }
  return { ok: true, status: 200, json: async () => ({}) };
}

const sandbox = {
  console,
  document: fakeDocument,
  window: { open() {} },
  localStorage: { getItem: () => null, setItem() {} },
  fetch: fakeFetch,
  setInterval: () => 1,
  clearInterval() {},
  setTimeout: () => 1,
  clearTimeout() {},
  URLSearchParams,
  Date,
  Math,
  Number,
  String,
  Array,
  Object,
  Set,
  Map,
  JSON,
  RegExp,
  Promise,
  encodeURIComponent,
  isNaN,
  parseInt,
  parseFloat,
};

const ctx = vm.createContext(sandbox);
vm.runInContext(queueJs, ctx);
const api = vm.runInContext(
  '({ _queueUiState, loadQueue, renderQueueView, getQueueTriageRows, toggleQueueShortcutsHelp })',
  ctx
);

function makeItem(id, title) {
  return {
    id,
    title: title || `Episode ${id}`,
    series_key: `anime:series-${id}`,
    source: 'plex',
    content_type: 'anime',
    amount: 24,
    unit: 'minutes',
    watch_ratio: 0.95,
    tadoku_status: 'pending',
    tadoku_score_estimate: 9.6,
    timestamp: new Date().toISOString(),
  };
}

(async () => {
  // 1. Initial load failure -> shows loading during fetch, renders role="alert" error + Retry, updates #q-sub
  fetchMode = 'http500';
  loadingSeenDuringFetch = false;
  await api.loadQueue({ background: false });
  assert.equal(loadingSeenDuringFetch, true, 'initial loadQueue must show loading indicator while fetching');
  const loadElAfterErr = fakeDocument.getElementById('q-loading');
  assert.equal(loadElAfterErr.hidden, true, 'loading indicator must hide after error');
  assert.ok(groupsEl.innerHTML.includes('role="alert"'), 'error banner must have role="alert"');
  assert.ok(groupsEl.innerHTML.includes('database unavailable'), 'error banner must display error detail');
  assert.ok(groupsEl.innerHTML.includes('btn-queue-retry'), 'error banner must include Retry button');
  assert.notEqual(qSubEl.textContent, 'loading…', '#q-sub must not stay stuck on loading…');
  assert.equal(qSubEl.textContent, 'failed to load', '#q-sub should indicate failure');

  // 2. Clicking Retry reloads cleanly with 3 items
  fetchMode = 'ok';
  queuePayload = [makeItem(10, 'Alpha'), makeItem(20, 'Beta'), makeItem(30, 'Gamma')];
  const retryBtn = groupsEl.querySelector('#btn-queue-retry');
  assert.ok(retryBtn, 'Retry button should be queryable');
  retryBtn.click();
  // Wait for async loadQueue triggered by retry click
  await new Promise(r => setImmediate(r));
  assert.equal(qSubEl.textContent, '3 item(s) need attention', '#q-sub should update after retry succeeds');
  assert.equal(api.getQueueTriageRows().length, 3, '3 rows should be rendered');
  assert.equal(fakeDocument.getElementById('q-truncation-notice'), null, 'no truncation notice for 3 items');

  // 3. Background poll must NOT flash loading indicator, and transient bg error must NOT wipe #groups
  loadingSeenDuringFetch = false;
  await api.loadQueue({ background: true });
  assert.equal(loadingSeenDuringFetch, false, 'background poll must not show loading indicator');

  fetchMode = 'network_err';
  await api.loadQueue({ background: true });
  assert.equal(api.getQueueTriageRows().length, 3, 'transient background poll error must preserve existing queue rows');
  assert.ok(msgEl.textContent.includes('Failed to fetch'), 'background error should surface in #msg');
  fetchMode = 'ok';

  // 4. Truncation notice when >= 200 items returned
  queuePayload = Array.from({ length: 200 }, (_, i) => makeItem(i + 1, `Item ${String(i + 1).padStart(3, '0')}`));
  await api.loadQueue({ background: false });
  const truncEl = fakeDocument.getElementById('q-truncation-notice');
  assert.ok(truncEl, 'truncation notice must render when 200 items returned');
  assert.ok(
    truncEl.textContent.includes('Showing first 200 queued items — approve or skip items to load more.'),
    'truncation notice text must explain 200-item cap'
  );

  // Reload with 3 items for keyboard triage tests
  queuePayload = [makeItem(10, 'Alpha'), makeItem(20, 'Beta'), makeItem(30, 'Gamma')];
  await api.loadQueue({ background: false });
  assert.equal(fakeDocument.getElementById('q-truncation-notice'), null, 'truncation notice must disappear below 200');

  // 5. Keyboard navigation: j auto-selects first item, j/ArrowDown moves down, k/ArrowUp moves up
  let ev = fakeDocument.dispatchKeydown({ key: 'j' });
  assert.equal(ev.defaultPrevented, true);
  assert.equal(api._queueUiState.activeRowId, 10, 'j auto-selects first row');
  let rows = api.getQueueTriageRows();
  assert.equal(rows[0].classList.contains('kbd-active'), true);
  assert.equal(rows[0].getAttribute('aria-selected'), 'true');
  assert.ok(rows[0].scrolledCount >= 1, 'selected row should scroll into view');

  fakeDocument.dispatchKeydown({ key: 'ArrowDown' });
  assert.equal(api._queueUiState.activeRowId, 20, 'ArrowDown moves to second row');
  assert.equal(rows[0].classList.contains('kbd-active'), false);
  assert.equal(rows[1].classList.contains('kbd-active'), true);

  fakeDocument.dispatchKeydown({ key: 'j' });
  assert.equal(api._queueUiState.activeRowId, 30, 'j moves to third row');

  fakeDocument.dispatchKeydown({ key: 'k' });
  assert.equal(api._queueUiState.activeRowId, 20, 'k moves back to second row');

  // 6. Guardrails: ignore shortcuts inside input/textarea/select/contenteditable, with meta/ctrl/alt, or open dialog
  const inputEl = new FakeElement('input');
  ev = fakeDocument.dispatchKeydown({ key: 'j', target: inputEl });
  assert.equal(ev.defaultPrevented, false, 'shortcuts must be ignored when target is <input>');
  assert.equal(api._queueUiState.activeRowId, 20);

  const taEl = new FakeElement('textarea');
  ev = fakeDocument.dispatchKeydown({ key: 'a', target: taEl });
  assert.equal(ev.defaultPrevented, false, 'shortcuts must be ignored when target is <textarea>');

  const selEl = new FakeElement('select');
  ev = fakeDocument.dispatchKeydown({ key: 's', target: selEl });
  assert.equal(ev.defaultPrevented, false, 'shortcuts must be ignored when target is <select>');

  const ceEl = new FakeElement('div');
  ceEl.isContentEditable = true;
  ev = fakeDocument.dispatchKeydown({ key: 'e', target: ceEl });
  assert.equal(ev.defaultPrevented, false, 'shortcuts must be ignored when target is contenteditable');

  ev = fakeDocument.dispatchKeydown({ key: 'a', ctrlKey: true });
  assert.equal(ev.defaultPrevented, false, 'shortcuts must ignore ctrlKey');

  ev = fakeDocument.dispatchKeydown({ key: 's', metaKey: true });
  assert.equal(ev.defaultPrevented, false, 'shortcuts must ignore metaKey');

  openDialog = new FakeElement('dialog');
  ev = fakeDocument.dispatchKeydown({ key: 'j' });
  assert.equal(ev.defaultPrevented, false, 'shortcuts must be ignored when a <dialog open> is present');
  openDialog = null;

  // 7. e toggles inline edit on selected row (#20) and focuses title input; Escape cancels edit
  ev = fakeDocument.dispatchKeydown({ key: 'e' });
  assert.equal(ev.defaultPrevented, true);
  assert.equal(api._queueUiState.editingRowId, 20, 'e opens inline edit for selected row');
  assert.equal(activeEl && activeEl.tagName, 'INPUT', 'opening inline edit focuses title input');
  activeEl = null; // blur input to test Escape from non-input
  ev = fakeDocument.dispatchKeydown({ key: 'Escape' });
  assert.equal(ev.defaultPrevented, true);
  assert.equal(api._queueUiState.editingRowId, null, 'Escape closes inline edit');
  assert.equal(api._queueUiState.activeRowId, 20, 'closing inline edit preserves active row selection');

  // 8. a approves selected row (#20) and selection clamps cleanly to next remaining item (#30)
  ev = fakeDocument.dispatchKeydown({ key: 'a' });
  assert.equal(ev.defaultPrevented, true);
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.equal(postCalls[0].url, '/api/logs/20/approve', 'a must invoke approve on selected item');
  assert.equal(api.getQueueTriageRows().length, 2, 'approved item removed from queue');
  assert.equal(api._queueUiState.activeRowId, 30, 'selection must clamp to next remaining row (#30)');

  // 9. s skips last row (#30) and selection clamps to previous remaining item (#10)
  ev = fakeDocument.dispatchKeydown({ key: 's' });
  assert.equal(ev.defaultPrevented, true);
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.equal(postCalls[1].url, '/api/logs/30/skip', 's must invoke skip on selected item');
  assert.equal(api.getQueueTriageRows().length, 1);
  assert.equal(api._queueUiState.activeRowId, 10, 'selection must clamp to remaining row (#10)');

  // 10. ? toggles shortcuts help popover; Escape closes help first, then second Escape clears selection
  const helpDlg = fakeDocument.getElementById('q-shortcuts-dialog');
  const helpBtn = fakeDocument.getElementById('btn-queue-shortcuts');
  assert.equal(helpDlg.hidden, true);
  ev = fakeDocument.dispatchKeydown({ key: '?', shiftKey: true });
  assert.equal(ev.defaultPrevented, true);
  assert.equal(helpDlg.hidden, false, '? opens shortcuts help dialog');
  assert.equal(helpBtn.getAttribute('aria-expanded'), 'true');

  ev = fakeDocument.dispatchKeydown({ key: 'Escape' });
  assert.equal(ev.defaultPrevented, true);
  assert.equal(helpDlg.hidden, true, 'first Escape closes shortcuts help');
  assert.equal(helpBtn.getAttribute('aria-expanded'), 'false');
  assert.equal(api._queueUiState.activeRowId, 10, 'closing help keeps active row');

  ev = fakeDocument.dispatchKeydown({ key: 'Escape' });
  assert.equal(ev.defaultPrevented, true);
  assert.equal(api._queueUiState.activeRowId, null, 'second Escape clears active triage selection');

  console.log('ALL_QUEUE_ERGONOMICS_CHECKS_PASSED');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as qf:
        qf.write(QUEUE_JS)
        queue_path = Path(qf.name)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as hf:
        hf.write(harness)
        harness_path = Path(hf.name)
    try:
        res = subprocess.run(
            ["node", str(harness_path), str(queue_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Node ergonomics harness failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        assert "ALL_QUEUE_ERGONOMICS_CHECKS_PASSED" in res.stdout
    finally:
        queue_path.unlink(missing_ok=True)
        harness_path.unlink(missing_ok=True)
