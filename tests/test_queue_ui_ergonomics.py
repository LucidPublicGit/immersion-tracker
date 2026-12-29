"""Tests for /queue keyboard-first triage (j/k/a/s/e/Esc/?) and honest loading/error/retry/truncation states."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient

from app.web.pages import queue_page
from app.web.queue_ui import QUEUE_JS
from app.web.styles import SHARED_CSS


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
    assert "kbd-active" in html
    assert ".kbd-active" in SHARED_CSS

    # Honest loading, error/retry, and truncation UI hooks
    assert "setQueueLoadingIndicator" in html
    assert "renderQueueError" in html
    assert 'role="alert"' in html
    assert "q-error-banner" in html
    assert "btn-queue-retry" in html
    assert "q-truncation-notice" in html
    assert "QUEUE_FETCH_LIMIT" in html
    assert "approve or skip items to load more." in html
    # escapeHtml delegates to window.litEsc when available; GSM/ABS status checks r.ok and absSavePrefs uses busy lock
    assert "window.litEsc" in QUEUE_JS
    assert "if(!stRes.ok || !st || typeof st!=='object')" in QUEUE_JS
    assert "if(!pRes.ok || !p || typeof p!=='object')" in QUEUE_JS
    assert "setQueueBtnBusy(saveBtn, true, 'Saving…')" in QUEUE_JS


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
  get textContent() {
    if (this._textContent) return this._textContent;
    if (this.children.length) return this.children.map(c => c.textContent || '').join(' ');
    return '';
  }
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
  assert.equal(rows[0].getAttribute('aria-current'), 'true');
  assert.equal(rows[0].getAttribute('aria-selected'), null);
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
  assert.equal(activeEl, helpBtn, 'closing shortcuts help via Escape restores focus to #btn-queue-shortcuts');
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


def test_api_queue_x_total_count_offset_pagination_and_undo_roundtrip(client):
    """GET /api/queue returns X-Total-Count + supports offset pagination while keeping array JSON body."""
    from datetime import datetime, timedelta, timezone

    from app.db.models import LogEntry, TadokuStatus
    from app.db.session import get_db

    base = datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc)
    db = next(get_db())
    seeded_ids = []
    try:
        # 7 actionable rows: 4 pending, 2 ready, 1 failed
        specs = [
            (TadokuStatus.PENDING.value, "pending"),
            (TadokuStatus.PENDING.value, "pending"),
            (TadokuStatus.READY.value, "auto"),
            (TadokuStatus.FAILED.value, "auto"),
            (TadokuStatus.PENDING.value, "pending"),
            (TadokuStatus.READY.value, "auto"),
            (TadokuStatus.PENDING.value, "pending"),
        ]
        for idx, (st, mode) in enumerate(specs):
            row = LogEntry(
                timestamp=base + timedelta(minutes=idx),
                content_type="anime",
                title=f"Queue Show Ep {idx + 1}",
                series_key="anime:queue-show",
                source="plex",
                amount=24.0,
                unit="minutes",
                language="ja",
                activity="listening",
                tadoku_status=st,
                tadoku_mode=mode,
            )
            db.add(row)
            db.flush()
            seeded_ids.append(row.id)

        # Non-actionable rows excluded from default queue
        for extra_st, extra_mode in (
            (TadokuStatus.PUSHED.value, "auto"),
            (TadokuStatus.SKIPPED.value, "never"),
            (TadokuStatus.NA.value, "never"),
        ):
            db.add(
                LogEntry(
                    timestamp=base + timedelta(hours=2),
                    content_type="anime",
                    title=f"Excluded {extra_st}",
                    series_key="anime:excluded",
                    source="plex",
                    amount=24.0,
                    unit="minutes",
                    language="ja",
                    activity="listening",
                    tadoku_status=extra_st,
                    tadoku_mode=extra_mode,
                )
            )
        db.commit()
    finally:
        db.close()

    # Page 1: limit=3, offset=0 -> 3 items, X-Total-Count=7, JSON is a list
    r1 = client.get("/api/queue?limit=3&offset=0")
    assert r1.status_code == 200
    assert r1.headers.get("X-Total-Count") == "7"
    p1 = r1.json()
    assert isinstance(p1, list) and len(p1) == 3

    # Page 2: limit=3, offset=3 -> next 3 non-overlapping items, X-Total-Count=7
    r2 = client.get("/api/queue?limit=3&offset=3")
    assert r2.status_code == 200
    assert r2.headers.get("X-Total-Count") == "7"
    p2 = r2.json()
    assert len(p2) == 3

    # Page 3: limit=3, offset=6 -> final 1 item, X-Total-Count=7
    r3 = client.get("/api/queue?limit=3&offset=6")
    assert r3.status_code == 200
    assert r3.headers.get("X-Total-Count") == "7"
    p3 = r3.json()
    assert len(p3) == 1

    all_paged_ids = [x["id"] for x in p1 + p2 + p3]
    assert len(set(all_paged_ids)) == 7
    assert set(all_paged_ids) == set(seeded_ids)

    # Past-the-end offset returns empty array with accurate X-Total-Count
    r4 = client.get("/api/queue?limit=3&offset=20")
    assert r4.status_code == 200
    assert r4.headers.get("X-Total-Count") == "7"
    assert r4.json() == []

    # Filtered status + include_pushed counts
    rf = client.get("/api/queue?status=failed&limit=10")
    assert rf.status_code == 200
    assert rf.headers.get("X-Total-Count") == "1"
    assert len(rf.json()) == 1

    rp = client.get("/api/queue?include_pushed=true&limit=2&offset=0")
    assert rp.status_code == 200
    assert rp.headers.get("X-Total-Count") == "8"
    assert len(rp.json()) == 2

    # Negative offset rejected
    assert client.get("/api/queue?offset=-1").status_code == 422

    # Verify real backend atomic undo endpoint POST /api/queue/restore used by /queue:
    # 1) Single skip -> POST /api/queue/restore preserves exact status/mode WITHOUT mutating CatalogItem or siblings
    from app.db.models import CatalogItem

    db = next(get_db())
    try:
        cat_item = CatalogItem(
            series_key="anime:atomic-undo",
            display_title="Atomic Undo Anime",
            content_type="anime",
            tadoku_override=None,
        )
        db.add(cat_item)
        l_pend = LogEntry(
            timestamp=datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc),
            source="plex",
            content_type="anime",
            activity="listening",
            title="Atomic Ep 1",
            series_key="anime:atomic-undo",
            amount=24,
            unit="minutes",
            tadoku_status="pending",
            tadoku_mode="pending",
        )
        l_ready = LogEntry(
            timestamp=datetime(2026, 12, 20, 12, 1, tzinfo=timezone.utc),
            source="plex",
            content_type="anime",
            activity="listening",
            title="Atomic Ep 2",
            series_key="anime:atomic-undo",
            amount=24,
            unit="minutes",
            tadoku_status="ready",
            tadoku_mode="auto",
        )
        l_failed = LogEntry(
            timestamp=datetime(2026, 12, 20, 12, 2, tzinfo=timezone.utc),
            source="plex",
            content_type="anime",
            activity="listening",
            title="Atomic Ep 3",
            series_key="anime:atomic-undo",
            amount=24,
            unit="minutes",
            tadoku_status="failed",
            tadoku_mode="auto",
        )
        l_sibling = LogEntry(
            timestamp=datetime(2026, 12, 20, 12, 3, tzinfo=timezone.utc),
            source="plex",
            content_type="anime",
            activity="listening",
            title="Atomic Sibling Untouched",
            series_key="anime:atomic-undo",
            amount=24,
            unit="minutes",
            tadoku_status="pending",
            tadoku_mode="pending",
        )
        l_pushed = LogEntry(
            timestamp=datetime(2026, 12, 20, 12, 4, tzinfo=timezone.utc),
            source="plex",
            content_type="anime",
            activity="listening",
            title="Atomic Pushed Guard",
            series_key="anime:atomic-undo",
            amount=24,
            unit="minutes",
            tadoku_status="pushed",
            tadoku_mode="auto",
        )
        db.add_all([l_pend, l_ready, l_failed, l_sibling, l_pushed])
        db.commit()
        for row in (l_pend, l_ready, l_failed, l_sibling, l_pushed):
            db.refresh(row)
        aid_pend, aid_ready, aid_failed, aid_sib, aid_push = (
            l_pend.id, l_ready.id, l_failed.id, l_sibling.id, l_pushed.id
        )
    finally:
        db.close()

    # Batch skip the 3 mixed-status rows
    assert client.post("/api/logs/batch/skip", json={"ids": [aid_pend, aid_ready, aid_failed]}).status_code == 200
    # Restore atomically (also include pushed row ID to verify guard refuses to overwrite pushed logs)
    r_restore = client.post(
        "/api/queue/restore",
        json={
            "entries": [
                {"id": aid_pend, "tadoku_status": "pending", "tadoku_mode": "pending"},
                {"id": aid_ready, "tadoku_status": "ready", "tadoku_mode": "auto"},
                {"id": aid_failed, "tadoku_status": "failed", "tadoku_mode": "auto"},
                {"id": aid_push, "tadoku_status": "pending", "tadoku_mode": "pending"},
            ]
        },
    )
    assert r_restore.status_code == 200
    rj = r_restore.json()
    assert rj["ok"] is True
    assert rj["restored_count"] == 3
    assert set(rj["restored_ids"]) == {aid_pend, aid_ready, aid_failed}

    # Verify DB: exact mixed status/mode restored, CatalogItem.tadoku_override untouched, sibling & pushed untouched!
    db = next(get_db())
    try:
        cat_after = db.query(CatalogItem).filter(CatalogItem.series_key == "anime:atomic-undo").one()
        assert cat_after.tadoku_override is None, "POST /api/queue/restore must NEVER mutate CatalogItem.tadoku_override"
        p_after = db.get(LogEntry, aid_pend)
        r_after = db.get(LogEntry, aid_ready)
        f_after = db.get(LogEntry, aid_failed)
        s_after = db.get(LogEntry, aid_sib)
        pu_after = db.get(LogEntry, aid_push)
        assert (p_after.tadoku_status, p_after.tadoku_mode) == ("pending", "pending")
        assert (r_after.tadoku_status, r_after.tadoku_mode) == ("ready", "auto")
        assert (f_after.tadoku_status, f_after.tadoku_mode) == ("failed", "auto")
        assert (s_after.tadoku_status, s_after.tadoku_mode) == ("pending", "pending")
        assert (pu_after.tadoku_status, pu_after.tadoku_mode) == ("pushed", "auto")
    finally:
        db.close()


def test_queue_wcag_target_sizes_and_no_min_height_zero():
    """WCAG 2.2 SC 2.5.8 target sizes, mobile 16px anti-zoom in app.css, and zero runtime <style> injection in QUEUE_JS."""
    app_css = (
        Path(__file__).resolve().parent.parent / "app" / "web" / "static" / "app.css"
    ).read_text(encoding="utf-8")

    # Zero runtime <style> injection in QUEUE_JS
    assert "createElement('style')" not in QUEUE_JS
    assert 'createElement("style")' not in QUEUE_JS
    assert "ensureTadokuDrawerStyles" not in QUEUE_JS
    assert "ensureAbsDiscardStyles" not in QUEUE_JS
    assert "tadoku-drawer-styles" not in QUEUE_JS
    assert "abs-discard-styles" not in QUEUE_JS
    assert "min-height:0" not in QUEUE_JS
    assert "min-height: 0" not in QUEUE_JS

    # Desktop 24x24px WCAG 2.2 SC 2.5.8 target sizes live in app.css
    for selector_pat in (
        r"\.yt-ch-btn\s*\{([^}]+)\}",
        r"\.q-shortcuts-btn\s*\{([^}]+)\}",
        r"\.q-shortcuts-close\s*\{([^}]+)\}",
        r"\.q-chip\s*\{([^}]+)\}",
        r"\.fold-abs\s+\.abs-row-discard\s*\{([^}]+)\}",
    ):
        m = re.search(selector_pat, app_css)
        assert m, f"Missing CSS rule in app.css for {selector_pat}"
        rule = m.group(1)
        assert "min-height: 24px;" in rule, f"{selector_pat} missing min-height: 24px: {rule}"
        assert "min-width: 24px;" in rule, f"{selector_pat} missing min-width: 24px: {rule}"
        assert "min-height: 0" not in rule, f"{selector_pat} must not use min-height: 0"

    # Mobile/touch @media block in app.css preserves --hit touch targets and 16px anti-zoom
    m_media = re.search(
        r"@media\s*\(max-width:\s*768px\),\s*\(pointer:\s*coarse\)\s*\{([\s\S]*)\}\s*\Z",
        app_css,
    )
    assert m_media, "Missing @media (max-width: 768px), (pointer: coarse) block in app.css"
    media_block = m_media.group(1)
    for sel in (".yt-ch-btn", ".q-shortcuts-btn", ".q-shortcuts-close", ".q-chip"):
        assert sel in media_block, f"Missing {sel} in mobile/coarse @media block"
    assert "min-height: var(--hit" in media_block

    m_zoom = re.search(
        r"\.q-filter-source,\s*\.inline-edit-field\s+select,\s*\.inline-edit-field\s+textarea,\s*\.inline-edit-field\s+input\s*\{([^}]+)\}",
        media_block,
    )
    assert m_zoom, "Missing explicit mobile 16px anti-zoom rule for queue filter & inline edit controls"
    assert "font-size: 16px;" in m_zoom.group(1)


def test_queue_local_timestamps_across_timezones():
    """Queue and Recent timestamps format in local YYYY-MM-DD HH:MM with UTC ISO in title."""
    import os

    script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const queueJs = fs.readFileSync(process.argv[2], 'utf8');
const expectedLocal = process.argv[3];
const rawUtc = '2026-12-15T04:05:30Z';

let lastRecentHtml = '';
let lastQueueRowHtml = '';

const fakeGroups = {
  id: 'groups',
  parentNode: { insertBefore() {} },
  innerHTML: '',
  children: [],
  appendChild(ch) { this.children.push(ch); },
  querySelector() { return null; },
  querySelectorAll() { return []; },
};
const fakeRecent = {
  id: 'recent-logs',
  set innerHTML(v) { lastRecentHtml = String(v); },
  get innerHTML() { return lastRecentHtml; },
  querySelectorAll() { return []; },
};

function makeNode(tag) {
  const node = {
    tagName: String(tag || 'DIV').toUpperCase(),
    id: '',
    className: '',
    dataset: {},
    style: {},
    children: [],
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    setAttribute() {},
    removeAttribute() {},
    addEventListener() {},
    appendChild(c) { this.children.push(c); return c; },
    querySelector(sel) {
      if (sel === 'tbody') {
        return {
          appendChild(tr) { lastQueueRowHtml = tr.innerHTML; },
        };
      }
      return null;
    },
    querySelectorAll() { return []; },
    innerHTML: '',
    textContent: '',
  };
  return node;
}

const sandbox = {
  console,
  document: {
    head: makeNode('head'),
    body: makeNode('body'),
    getElementById(id) {
      if (id === 'groups') return fakeGroups;
      if (id === 'recent-logs') return fakeRecent;
      return null;
    },
    querySelector: () => null,
    querySelectorAll: () => [],
    createElement: makeNode,
    addEventListener() {},
  },
  window: { open() {} },
  localStorage: { getItem: () => null, setItem() {} },
  fetch: async (url) => {
    if (url.startsWith('/api/queue')) {
      return {
        ok: true,
        status: 200,
        headers: { get: (k) => (k === 'X-Total-Count' ? '1' : null) },
        json: async () => [{
          id: 501,
          title: 'Local Time Anime',
          series_key: 'anime:lt',
          source: 'plex',
          content_type: 'anime',
          amount: 24,
          unit: 'minutes',
          watch_ratio: 1.0,
          tadoku_status: 'pending',
          tadoku_score_estimate: 9.6,
          timestamp: rawUtc,
        }],
      };
    }
    if (url.startsWith('/api/tadoku/recent')) {
      return {
        ok: true,
        status: 200,
        json: async () => [{
          id: 502,
          title: 'Recent Pushed Anime',
          content_type: 'anime',
          amount: 24,
          unit: 'minutes',
          tadoku_status: 'pushed',
          tadoku_score_estimate: 9.6,
          timestamp: rawUtc,
          updated_at: rawUtc,
          tadoku_remote_id: '11111111-2222-3333-4444-555555555555',
        }],
      };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  },
  setInterval: () => 1,
  clearInterval() {},
  setTimeout: () => 1,
  clearTimeout() {},
  URLSearchParams, Date, Math, Number, String, Array, Object, Set, Map, JSON, RegExp, Promise, encodeURIComponent, isNaN, parseInt, parseFloat,
};

const ctx = vm.createContext(sandbox);
vm.runInContext(queueJs, ctx);
const api = vm.runInContext('({ fmtQueueWhen, loadQueue, loadRecentLogs })', ctx);

(async () => {
  assert.equal(api.fmtQueueWhen(rawUtc), expectedLocal);
  assert.equal(api.fmtQueueWhen('2026-12-15 04:05:30'), expectedLocal);
  assert.equal(api.fmtQueueWhen(''), '—');

  await api.loadQueue({ background: false });
  assert.ok(
    lastQueueRowHtml.includes(`data-label="When" title="${rawUtc}">${expectedLocal}`),
    `Expected local timestamp and UTC ISO title in queue row, got:\n${lastQueueRowHtml}`
  );

  await api.loadRecentLogs({ background: false });
  assert.ok(
    lastRecentHtml.includes(`data-label="Sent" title="${rawUtc}">${expectedLocal}`),
    `Expected local Sent timestamp and UTC ISO title in recent row, got:\n${lastRecentHtml}`
  );
  assert.ok(
    lastRecentHtml.includes(`data-label="Logged" title="${rawUtc}">${expectedLocal}`),
    `Expected local Logged timestamp and UTC ISO title in recent row, got:\n${lastRecentHtml}`
  );
  console.log('LOCAL_TS_OK');
})().catch(err => { console.error(err); process.exit(1); });
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as qf:
        qf.write(QUEUE_JS)
        q_path = Path(qf.name)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as sf:
        sf.write(script)
        s_path = Path(sf.name)
    try:
        # 2026-12-15T04:05:30Z -> 2026-12-14 20:05 in PST (-08:00), 2026-12-15 13:05 in JST (+09:00)
        for tz, expected in (
            ("America/Los_Angeles", "2026-12-14 20:05"),
            ("Asia/Tokyo", "2026-12-15 13:05"),
        ):
            env = dict(os.environ, TZ=tz)
            res = subprocess.run(
                ["node", str(s_path), str(q_path), expected],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0, f"TZ={tz} failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
            assert "LOCAL_TS_OK" in res.stdout
    finally:
        q_path.unlink(missing_ok=True)
        s_path.unlink(missing_ok=True)


def test_queue_craft_undo_armed_block_safe_group_inline_edit_focus_busy_and_gsm_message():
    """End-to-end Node behavioral harness for Improvement #2 acceptance criteria."""
    harness = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const queueJs = fs.readFileSync(process.argv[2], 'utf8');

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

let activeEl = null;
const elementsById = new Map();
const docListeners = {};
const winListeners = {};
let lastCreatedDialog = null;

class FakeEl {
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
    this.open = false;
    this._textContent = '';
    this._innerHTML = '';
    this.listeners = {};
    this.focusedCount = 0;
    this.isConnected = true;
  }
  set textContent(v) { this._textContent = String(v ?? ''); }
  get textContent() {
    if (this._textContent) return this._textContent;
    if (this.children.length) return this.children.map(c => c.textContent || '').join(' ');
    return '';
  }
  set innerHTML(v) {
    this._innerHTML = String(v ?? '');
    this.children = [];
    if (this.tagName === 'DIALOG' && this.className.includes('tadoku-warn-dialog')) {
      const cancelBtn = new FakeEl('button');
      cancelBtn.className = 'secondary td-dlg-cancel';
      const okBtn = new FakeEl('button');
      okBtn.className = 'td-dlg-ok';
      const xBtn = new FakeEl('button');
      xBtn.className = 'secondary td-dlg-x';
      this._dlgCancel = cancelBtn;
      this._dlgOk = okBtn;
      this._dlgX = xBtn;
      this.appendChild(xBtn);
      this.appendChild(cancelBtn);
      this.appendChild(okBtn);
    }
    if (this.tagName === 'TR' && this.dataset && this.dataset.logId != null && this._innerHTML.includes('q-edit-btn')) {
      const editBtn = new FakeEl('button');
      editBtn.className = 'secondary q-edit-btn';
      editBtn.dataset.editId = String(this.dataset.logId);
      const approveBtn = new FakeEl('button');
      approveBtn.className = 'approve';
      approveBtn.textContent = 'Approve';
      const skipBtn = new FakeEl('button');
      skipBtn.className = 'skip';
      skipBtn.textContent = 'Skip';
      this._editBtn = editBtn;
      this._approveBtn = approveBtn;
      this._skipBtn = skipBtn;
      this.appendChild(editBtn);
      this.appendChild(approveBtn);
      this.appendChild(skipBtn);
    }
    if (this._innerHTML.includes('q-shortcuts-dialog')) {
      const chips = ['all', 'finished', 'unfinished', 'failed'].map((st, idx) => {
        const b = new FakeEl('button');
        b.className = idx === 0 ? 'q-chip active' : 'q-chip';
        b.dataset.qStatus = st;
        b.setAttribute('aria-pressed', idx === 0 ? 'true' : 'false');
        const nSpan = new FakeEl('span');
        nSpan.className = 'q-chip-n';
        b.appendChild(nSpan);
        return b;
      });
      this._chips = chips;
      const sBtn = new FakeEl('button'); sBtn.id = 'btn-queue-shortcuts';
      const cBtn = new FakeEl('button'); cBtn.id = 'btn-queue-shortcuts-close';
      const dlg = new FakeEl('div'); dlg.id = 'q-shortcuts-dialog'; dlg.hidden = true;
      elementsById.set('btn-queue-shortcuts', sBtn);
      elementsById.set('btn-queue-shortcuts-close', cBtn);
      elementsById.set('q-shortcuts-dialog', dlg);
    }
  }
  get innerHTML() { return this._innerHTML; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null; }
  removeAttribute(k) { delete this.attributes[k]; }
  append(...nodes) { nodes.forEach(n => this.appendChild(n)); }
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
    if (pos === 'afterend' && idx >= 0) this.parentNode.children.splice(idx + 1, 0, el);
    else this.parentNode.children.push(el);
    return el;
  }
  remove() {
    this.isConnected = false;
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
  scrollIntoView() {}
  showModal() { this.open = true; }
  close() {
    if (!this.open) return;
    this.open = false;
    this.dispatchEvent({ type: 'close', target: this });
  }
  closest(sel) {
    let cur = this;
    while (cur) {
      if (sel === '[data-mode]' && cur.dataset && cur.dataset.mode) return cur;
      if (sel === '.group-actions' && cur.className.includes('group-actions')) return cur;
      if (sel === '.yt-ch-actions' && cur.className.includes('yt-ch-actions')) return cur;
      if (sel === 'form.inline-edit-form' && cur.tagName === 'FORM') return cur;
      cur = cur.parentNode;
    }
    return null;
  }
  _walk(pred, out) {
    for (const c of this.children) {
      if (pred(c)) out.push(c);
      if (c._walk) c._walk(pred, out);
    }
    return out;
  }
  querySelectorAll(sel) {
    if (sel === 'tr[data-log-id]') return this._walk(n => n.tagName === 'TR' && n.dataset.logId != null, []);
    if (sel === '.q-chip[data-q-status]') return this._chips || [];
    if (sel === '.row-review button') return [this._editBtn, this._approveBtn, this._skipBtn].filter(Boolean);
    if (sel === 'button') return this._walk(n => n.tagName === 'BUTTON', []);
    if (sel === 'tr.inline-edit-row' || sel === '#groups tr.inline-edit-row') return this._walk(n => n.tagName === 'TR' && n.className.includes('inline-edit-row'), []);
    if (sel === 'tr.is-editing' || sel === '#groups tr.is-editing') return this._walk(n => n.tagName === 'TR' && n.classList.contains('is-editing'), []);
    return [];
  }
  querySelector(sel) {
    if (sel === 'tbody') {
      let tb = this.children.find(c => c.tagName === 'TBODY');
      if (!tb) { tb = new FakeEl('tbody'); this.appendChild(tb); }
      return tb;
    }
    if (sel === '.td-dlg-cancel') return this._dlgCancel || null;
    if (sel === '.td-dlg-ok') return this._dlgOk || null;
    if (sel === '.td-dlg-x') return this._dlgX || null;
    if (sel === '.row-review button.approve') return this._approveBtn || null;
    if (sel === '.row-review button.skip') return this._skipBtn || null;
    if (sel === 'button.q-edit-btn') return this._editBtn || null;
    if (sel === '.q-chip-n') return this.children.find(c => c.className === 'q-chip-n') || null;
    if (sel === 'input[name="title"]') {
      if (!this._titleInp) { this._titleInp = new FakeEl('input'); this._titleInp.name = 'title'; }
      return this._titleInp;
    }
    if (sel === '#btn-queue-shortcuts') return elementsById.get('btn-queue-shortcuts') || null;
    if (sel === '#btn-queue-shortcuts-close') return elementsById.get('btn-queue-shortcuts-close') || null;
    return null;
  }
}

const rootWrap = new FakeEl('div');
const groupsEl = new FakeEl('div'); groupsEl.id = 'groups';
rootWrap.appendChild(groupsEl);
const qCountEl = new FakeEl('span'); qCountEl.id = 'q-count';
const qSubEl = new FakeEl('span'); qSubEl.id = 'q-sub';
const msgEl = new FakeEl('span'); msgEl.id = 'msg';
const processBtn = new FakeEl('button'); processBtn.className = 'primary process'; processBtn.textContent = 'Submit ready now';

// GSM & ABS mode toggle groups
const gsmFold = new FakeEl('details'); gsmFold.id = 'gsm-fold';
const gsmModeGroup = new FakeEl('div'); gsmModeGroup.id = 'gsm-pref-mode';
const gsmManualBtn = new FakeEl('button'); gsmManualBtn.dataset.mode = 'manual'; gsmManualBtn.setAttribute('data-mode', 'manual');
const gsmAutoBtn = new FakeEl('button'); gsmAutoBtn.dataset.mode = 'auto'; gsmAutoBtn.setAttribute('data-mode', 'auto');
gsmModeGroup.append(gsmManualBtn, gsmAutoBtn);
gsmFold.appendChild(gsmModeGroup);

const absFold = new FakeEl('details'); absFold.id = 'abs-fold';
const absModeGroup = new FakeEl('div'); absModeGroup.id = 'abs-pref-mode';
const absManualBtn = new FakeEl('button'); absManualBtn.dataset.mode = 'manual'; absManualBtn.setAttribute('data-mode', 'manual');
const absAutoBtn = new FakeEl('button'); absAutoBtn.dataset.mode = 'auto'; absAutoBtn.setAttribute('data-mode', 'auto');
absModeGroup.append(absManualBtn, absAutoBtn);
absFold.appendChild(absModeGroup);

elementsById.set('groups', groupsEl);
elementsById.set('q-count', qCountEl);
elementsById.set('q-sub', qSubEl);
elementsById.set('msg', msgEl);
elementsById.set('gsm-fold', gsmFold);
elementsById.set('gsm-pref-mode', gsmModeGroup);
elementsById.set('abs-fold', absFold);
elementsById.set('abs-pref-mode', absModeGroup);

const bodyEl = new FakeEl('body');

const fakeDocument = {
  head: new FakeEl('head'),
  body: bodyEl,
  get activeElement() { return activeEl; },
  addEventListener(type, fn) {
    if (!docListeners[type]) docListeners[type] = [];
    docListeners[type].push(fn);
  },
  getElementById(id) {
    if (elementsById.has(id)) return elementsById.get(id);
    const inWrap = rootWrap._walk(n => n.id === id, [])[0];
    if (inWrap) return inWrap;
    return bodyEl._walk(n => n.id === id, [])[0] || null;
  },
  querySelector(sel) {
    if (sel === 'dialog.tadoku-warn-dialog') return bodyEl._walk(n => n.tagName === 'DIALOG' && n.className.includes('tadoku-warn-dialog'), [])[0] || null;
    if (sel === 'dialog.gsm-matches-dialog') return bodyEl._walk(n => n.tagName === 'DIALOG' && n.className.includes('gsm-matches-dialog'), [])[0] || null;
    if (sel === 'dialog[open]') return bodyEl._walk(n => n.tagName === 'DIALOG' && n.open, [])[0] || null;
    if (sel === '#queue-fold .process-cluster button.process') return processBtn;
    const mRow = sel.match(/^#groups tr\[data-log-id="(\d+)"\]$/);
    if (mRow) return groupsEl._walk(n => n.tagName === 'TR' && String(n.dataset.logId) === mRow[1], [])[0] || null;
    const mEditBtn = sel.match(/^#groups button\.q-edit-btn\[data-edit-id="(\d+)"\]$/);
    if (mEditBtn) return groupsEl._walk(n => n.tagName === 'BUTTON' && String(n.dataset.editId) === mEditBtn[1], [])[0] || null;
    return null;
  },
  querySelectorAll(sel) {
    if (sel === '#groups tr.inline-edit-row' || sel === '#groups tr.is-editing') return groupsEl.querySelectorAll(sel);
    if (sel === '#gsm-pref-mode [data-mode]') return [gsmManualBtn, gsmAutoBtn];
    if (sel === '#abs-pref-mode [data-mode]') return [absManualBtn, absAutoBtn];
    if (sel === '.yt-block-btn.is-armed') return [];
    return [];
  },
  createElement(tag) {
    const el = new FakeEl(tag);
    if (String(tag).toLowerCase() === 'dialog') lastCreatedDialog = el;
    return el;
  },
};

const toasts = [];
let badgeRefreshCount = 0;
const fakeWindow = {
  location: { origin: 'https://tracker.local' },
  open() {},
  showAppToast(msg, opts) { toasts.push({ msg, opts }); },
  refreshNavInboxBadge() { badgeRefreshCount += 1; },
  addEventListener(type, fn) {
    if (!winListeners[type]) winListeners[type] = [];
    winListeners[type].push(fn);
  },
  removeEventListener(type, fn) {
    if (!winListeners[type]) return;
    winListeners[type] = winListeners[type].filter(f => f !== fn);
  },
  dispatchMessage(ev) {
    for (const fn of (winListeners.message || []).slice()) fn(ev);
  },
};

const fetchCalls = [];
let queueRows = [];
let queueTotalHeader = null;
let deferredHandlers = {};

function makeDeferred(key) {
  let resolve;
  const promise = new Promise(r => { resolve = r; });
  deferredHandlers[key] = { promise, resolve };
  return deferredHandlers[key];
}

async function fakeFetch(url, opts) {
  const method = (opts && opts.method) || 'GET';
  const body = opts && opts.body ? JSON.parse(opts.body) : null;
  fetchCalls.push({ url, method, body });

  if (deferredHandlers[url]) {
    const d = deferredHandlers[url];
    delete deferredHandlers[url];
    await d.promise;
  }

  if (url.startsWith('/api/queue')) {
    const u = new URL('https://tracker.local' + url);
    const limit = Number(u.searchParams.get('limit') || 200);
    const offset = Number(u.searchParams.get('offset') || 0);
    const slice = queueRows.slice(offset, offset + limit);
    const total = queueTotalHeader != null ? queueTotalHeader : queueRows.length;
    return {
      ok: true,
      status: 200,
      headers: { get: (k) => (k.toLowerCase() === 'x-total-count' ? String(total) : null) },
      json: async () => slice,
    };
  }
  if (method === 'POST' && url.match(/^\/api\/logs\/\d+\/(approve|skip)$/)) {
    const id = Number(url.split('/')[3]);
    const kind = url.split('/')[4];
    queueRows = queueRows.filter(x => x.id !== id);
    return { ok: true, status: 200, json: async () => ({ id, tadoku_status: kind === 'approve' ? 'pushed' : 'skipped' }) };
  }
  if (method === 'PATCH' && url.match(/^\/api\/logs\/\d+$/)) {
    const id = Number(url.split('/')[3]);
    const existing = queueRows.find(x => x.id === id) || { id, title: 'Restored', series_key: 'anime:r', source: 'plex', content_type: 'anime', amount: 24, unit: 'minutes', watch_ratio: 1, tadoku_score_estimate: 9.6, timestamp: new Date().toISOString() };
    const updated = { ...existing, ...body };
    if (!queueRows.some(x => x.id === id)) queueRows.push(updated);
    else queueRows = queueRows.map(x => (x.id === id ? updated : x));
    return { ok: true, status: 200, json: async () => updated };
  }
  if (method === 'POST' && url === '/api/logs/batch/skip') {
    const drop = new Set(body.ids);
    queueRows = queueRows.filter(x => !drop.has(x.id));
    return { ok: true, status: 200, json: async () => ({ skipped: body.ids.length }) };
  }
  if (method === 'POST' && url === '/api/logs/batch/approve') {
    const drop = new Set(body.ids);
    queueRows = queueRows.filter(x => !drop.has(x.id));
    return { ok: true, status: 200, json: async () => ({ pushed: body.ids.length, failed: 0, skipped: 0, results: [] }) };
  }
  if (method === 'POST' && url === '/api/logs/bulk') {
    return { ok: true, status: 200, json: async () => ({ ok: true, action: body.action, matched: body.ids.length, updated: body.ids.length, deleted: 0, missing_ids: [] }) };
  }
  if (method === 'POST' && url === '/api/settings/youtube-channel-rule') {
    if (body.action === 'block' && body.skip_pending) {
      const want = 'yt:' + body.channel_id.toLowerCase();
      const before = queueRows.length;
      queueRows = queueRows.filter(x => String(x.series_key || '').toLowerCase() !== want);
      return { ok: true, status: 200, json: async () => ({ ok: true, skipped_count: before - queueRows.length }) };
    }
    return { ok: true, status: 200, json: async () => ({ ok: true, skipped_count: 0 }) };
  }
  if (method === 'POST' && url === '/api/tadoku/process') {
    return { ok: true, status: 200, json: async () => ({ pushed: 2, failed: 0, waiting: 0, results: [] }) };
  }
  return { ok: true, status: 200, json: async () => ({}) };
}

const sandbox = {
  console,
  document: fakeDocument,
  window: fakeWindow,
  localStorage: { getItem: () => null, setItem() {} },
  fetch: fakeFetch,
  setInterval: () => 1,
  clearInterval() {},
  setTimeout: () => 1,
  clearTimeout() {},
  URL,
  URLSearchParams,
  Date, Math, Number, String, Array, Object, Set, Map, JSON, RegExp, Promise, encodeURIComponent, isNaN, parseInt, parseFloat,
};

const ctx = vm.createContext(sandbox);
vm.runInContext(queueJs, ctx);
const api = vm.runInContext(`({
  _queueUiState,
  loadQueue,
  loadMoreQueue,
  renderQueueView,
  buildInlineEditFormHtml,
  openInlineEdit,
  closeInlineEdit,
  saveInlineEdit,
  act,
  batchApprove,
  batchSkip,
  processAll,
  ytChannelRuleAction,
  showTadokuConfirmDialog,
  toggleQueueShortcutsHelp,
  openGsmMatches,
  gsmPaintPrefs,
  absPaintPrefs,
  bindGsmPanel,
  bindAbsPanel,
  getTotalCount: () => _queueTotalCount,
  getAllEntries: () => _queueAllEntries,
})`, ctx);

function makeItem(id, extra) {
  return {
    id,
    title: `Work #${id}`,
    series_key: 'anime:shared',
    source: 'plex',
    content_type: 'anime',
    amount: 24,
    unit: 'minutes',
    watch_ratio: 0.96,
    tadoku_status: 'pending',
    tadoku_score_estimate: 9.6,
    timestamp: new Date().toISOString(),
    ...extra,
  };
}

(async () => {
  // === 1. True X-Total-Count (342) + Load more offset pagination ===
  queueRows = Array.from({ length: 342 }, (_, i) => makeItem(i + 1, { title: `Show Ep ${i + 1}` }));
  queueTotalHeader = 342;
  badgeRefreshCount = 0;
  await api.loadQueue({ background: false });
  assert.equal(api.getTotalCount(), 342);
  assert.equal(api.getAllEntries().length, 200);
  assert.equal(qCountEl.textContent, '342', '#q-count must show real X-Total-Count');
  assert.ok(qSubEl.textContent.includes('342') && qSubEl.textContent.includes('200'));
  assert.ok(badgeRefreshCount >= 1, 'loadQueue must refresh nav inbox badge');
  const trunc = fakeDocument.getElementById('q-truncation-notice');
  assert.ok(trunc && trunc.textContent.includes('Showing 200 of 342 pending items'));
  const loadMoreBtn = fakeDocument.getElementById('btn-queue-load-more');
  assert.ok(loadMoreBtn, 'Load more button must render when total > loaded');
  assert.ok(loadMoreBtn.textContent.includes('142 remaining'));

  // Click Load more -> fetches offset=200, appends 142 rows, removes truncation notice
  fetchCalls.length = 0;
  await api.loadMoreQueue(loadMoreBtn);
  assert.equal(fetchCalls[0].url, '/api/queue?limit=200&offset=200');
  assert.equal(api.getAllEntries().length, 342);
  assert.equal(fakeDocument.getElementById('q-truncation-notice'), null, 'truncation notice clears once all 342 loaded');

  // === 2. Safe Approve group (mixed finished/unfinished & all-unfinished + batchApprove guard) ===
  queueTotalHeader = null;
  queueRows = [
    makeItem(1, { title: 'Ep 1 Finished', series_key: 'anime:mixed', watch_ratio: 0.95 }),
    makeItem(2, { title: 'Ep 2 Finished', series_key: 'anime:mixed', watch_ratio: 0.92 }),
    makeItem(3, { title: 'Ep 3 Partial', series_key: 'anime:mixed', watch_ratio: 0.45 }),
    makeItem(4, { title: 'Vol 1 Unfinished', series_key: 'manga:unfin', source: 'mokuro', content_type: 'manga', notes: 'pages 0→50 (+50); total=180' }),
  ];
  await api.loadQueue({ background: false });
  const groupDivs = groupsEl.children.filter(c => c.className.includes('group'));
  const mixedGroup = groupDivs.find(g => g.innerHTML.includes('anime:mixed'));
  assert.ok(mixedGroup, 'mixed group rendered');
  assert.ok(mixedGroup.innerHTML.includes('Approve finished (2)'), 'mixed group button must label Approve finished (2)');
  assert.ok(mixedGroup.innerHTML.includes('batchApprove([1,2],this)'), 'mixed group must exclude unfinished #3 from batchApprove');
  const unfinGroup = groupDivs.find(g => g.innerHTML.includes('manga:unfin'));
  assert.ok(unfinGroup, 'unfinished group rendered');
  assert.ok(unfinGroup.innerHTML.includes('Approve finished (0)'), 'all-unfinished group must label Approve finished (0)');
  assert.ok(unfinGroup.innerHTML.includes('class="approve-group" disabled'), 'all-unfinished group approve button must be disabled');

  // Direct batchApprove on unfinished ID warns via showTadokuConfirmDialog; Cancel aborts
  fetchCalls.length = 0;
  const openerBtn = new FakeEl('button');
  openerBtn.focus();
  const batchP = api.batchApprove([4]);
  await new Promise(r => setImmediate(r));
  const warnDlg = fakeDocument.querySelector('dialog.tadoku-warn-dialog');
  assert.ok(warnDlg && warnDlg.open, 'batchApprove on unfinished item must open confirm dialog');
  assert.equal(warnDlg.getAttribute('aria-labelledby'), 'td-confirm-title');
  assert.ok(warnDlg.innerHTML.includes('<h2 id="td-confirm-title">'));
  assert.ok(warnDlg.innerHTML.includes('Unfinished items'));
  assert.equal(activeEl, warnDlg._dlgCancel, 'confirm dialog must focus safe Cancel button on open');
  warnDlg._dlgCancel.click();
  await batchP;
  assert.equal(activeEl, openerBtn, 'closing confirm dialog must restore focus to opener');
  assert.equal(fetchCalls.filter(c => c.url === '/api/logs/batch/approve').length, 0, 'cancelled batchApprove must not POST');

  // === 3. Undo on Single Skip (click + s shortcut) ===
  toasts.length = 0;
  fetchCalls.length = 0;
  badgeRefreshCount = 0;
  await api.act(1, 'skip');
  assert.equal(toasts.length, 1, 'single Skip must show Undo toast');
  assert.equal(toasts[0].opts.ms, 10000);
  assert.equal(typeof toasts[0].opts.onUndo, 'function');
  fetchCalls.length = 0;
  badgeRefreshCount = 0;
  await toasts[0].opts.onUndo();
  const restoreUndo = fetchCalls.find(c => c.method === 'POST' && c.url === '/api/queue/restore');
  assert.ok(restoreUndo, 'single Skip Undo must POST /api/queue/restore');
  assert.deepEqual(restoreUndo.body, { entries: [{ id: 1, tadoku_status: 'pending' }] });
  assert.ok(fetchCalls.some(c => c.url.startsWith('/api/queue')), 'single Skip Undo must reload queue');
  assert.ok(badgeRefreshCount >= 1, 'single Skip Undo must refresh nav badge');

  // === 4. Undo on batchSkip (atomic POST /api/queue/restore preserving exact tadoku_status/tadoku_mode) ===
  toasts.length = 0;
  fetchCalls.length = 0;
  await api.batchSkip([1, 2]);
  assert.equal(toasts.length, 1, 'batchSkip must show Undo toast');
  assert.equal(toasts[0].opts.ms, 10000);
  fetchCalls.length = 0;
  badgeRefreshCount = 0;
  await toasts[0].opts.onUndo();
  const batchRestore = fetchCalls.find(c => c.method === 'POST' && c.url === '/api/queue/restore');
  assert.ok(batchRestore, 'batchSkip Undo must POST /api/queue/restore');
  assert.deepEqual(batchRestore.body, {
    entries: [
      { id: 1, tadoku_status: 'pending' },
      { id: 2, tadoku_status: 'pending' },
    ],
  });
  assert.ok(fetchCalls.some(c => c.url.startsWith('/api/queue')));
  assert.ok(badgeRefreshCount >= 1);

  // === 5. Armed YouTube Block ch + 10s Undo (unblocks without wiping prior rules AND restores logs atomically) ===
  queueRows = [
    makeItem(101, { title: 'Vid 1 — Noisy Ch', source: 'youtube', content_type: 'youtube', series_key: 'yt:UCnoisy999', tadoku_status: 'pending', tadoku_mode: 'pending' }),
    makeItem(102, { title: 'Vid 2 — Noisy Ch', source: 'youtube', content_type: 'youtube', series_key: 'yt:UCnoisy999', tadoku_status: 'ready', tadoku_mode: 'auto' }),
    makeItem(103, { title: 'Vid 3 — Good JP', source: 'youtube', content_type: 'youtube', series_key: 'yt:UCgoodJP111' }),
  ];
  await api.loadQueue({ background: false });
  const blkBtn = new FakeEl('button');
  blkBtn.className = 'yt-ch-btn yt-block-btn';
  blkBtn.textContent = 'Block ch';
  blkBtn.dataset.ytAction = 'block';
  blkBtn.dataset.channelId = 'UCnoisy999';
  blkBtn.dataset.channelTitle = 'Noisy Ch';

  fetchCalls.length = 0;
  toasts.length = 0;
  // 1st click -> arms only, NO network call
  await api.ytChannelRuleAction(blkBtn);
  assert.equal(blkBtn.dataset.armed, '1', '1st click on Block ch must arm button');
  assert.equal(blkBtn.textContent, 'Confirm block (2 pending)?');
  assert.equal(blkBtn.classList.contains('is-armed'), true);
  assert.equal(fetchCalls.length, 0, '1st click must not POST channel block');

  // 2nd click -> blocks channel + shows 10s Undo toast
  badgeRefreshCount = 0;
  await api.ytChannelRuleAction(blkBtn);
  const blockPost = fetchCalls.find(c => c.url === '/api/settings/youtube-channel-rule' && c.body.action === 'block');
  assert.ok(blockPost && blockPost.body.skip_pending === true);
  assert.equal(toasts.length, 1, 'Block ch must show Undo toast');
  assert.equal(toasts[0].opts.ms, 10000);
  assert.ok(badgeRefreshCount >= 1);

  // Undo Block ch -> unblocks (NEVER action='clear') AND restores [101, 102] atomically with exact status/mode
  fetchCalls.length = 0;
  badgeRefreshCount = 0;
  await toasts[0].opts.onUndo();
  const clearPost = fetchCalls.find(c => c.url === '/api/settings/youtube-channel-rule' && c.body.action === 'clear');
  assert.equal(clearPost, undefined, 'Block ch Undo must NEVER call action=clear');
  const unblockPost = fetchCalls.find(c => c.url === '/api/settings/youtube-channel-rule' && c.body.action === 'unblock');
  assert.ok(unblockPost && unblockPost.body.channel_id === 'UCnoisy999', 'Block ch Undo must unblock channel');
  const blockRestore = fetchCalls.find(c => c.method === 'POST' && c.url === '/api/queue/restore');
  assert.deepEqual(blockRestore && blockRestore.body, {
    entries: [
      { id: 101, tadoku_status: 'pending', tadoku_mode: 'pending' },
      { id: 102, tadoku_status: 'ready', tadoku_mode: 'auto' },
    ],
  });
  assert.ok(badgeRefreshCount >= 1);

  // === 6. Accessible Inline Edit (<label for=...> x7) + Save & Approve + focus restoration ===
  queueRows = [makeItem(201, { title: 'Edit Me' }), makeItem(202, { title: 'Second Item' })];
  await api.loadQueue({ background: false });
  const formHtml = api.buildInlineEditFormHtml(queueRows[0]);
  assert.ok(!formHtml.includes('<span class="ie-lbl">'), 'all inline edit labels must be <label>, not <span>');
  const expectedFields = [
    ['ie-201-title', 'name="title"'],
    ['ie-201-content-type', 'name="content_type"'],
    ['ie-201-amount', 'name="amount"'],
    ['ie-201-unit', 'name="unit"'],
    ['ie-201-season', 'name="season"'],
    ['ie-201-episode', 'name="episode"'],
    ['ie-201-notes', 'name="notes"'],
  ];
  for (const [fid, nameAttr] of expectedFields) {
    assert.ok(formHtml.includes(`for="${fid}"`), `Missing <label for="${fid}">`);
    assert.ok(formHtml.includes(`id="${fid}"`), `Missing input/select/textarea id="${fid}"`);
    assert.ok(formHtml.includes(nameAttr), `Missing ${nameAttr}`);
  }
  assert.ok(formHtml.includes('class="primary q-edit-save-approve"'), 'Missing primary Save & Approve button');
  assert.ok(formHtml.includes('Save &amp; Approve'));

  // Open inline edit -> closeInlineEdit restores focus to row's Edit button
  api.openInlineEdit(201);
  assert.equal(api._queueUiState.editingRowId, 201);
  api.closeInlineEdit();
  assert.equal(api._queueUiState.editingRowId, null);
  const editBtn201 = fakeDocument.querySelector('#groups button.q-edit-btn[data-edit-id="201"]');
  assert.equal(activeEl, editBtn201, 'closeInlineEdit must restore focus to row Edit button');

  // Save & Approve -> PATCH then POST /approve + reload + badge + focus fallback to active row (#202)
  api._queueUiState.activeRowId = 201;
  api._queueUiState.activeRowIndex = 0;
  api.openInlineEdit(201);
  const fakeSaveBtn = new FakeEl('button'); fakeSaveBtn.textContent = 'Save';
  const fakeSaveApproveBtn = new FakeEl('button'); fakeSaveApproveBtn.textContent = 'Save & Approve';
  const mockForm = {
    tagName: 'FORM',
    elements: {
      title: { value: 'Fixed Title' },
      content_type: { value: 'anime' },
      unit: { value: 'minutes' },
      amount: { value: '25' },
      season: { value: '1' },
      episode: { value: '2' },
      notes: { value: 'clean' },
    },
    querySelector(sel) {
      if (sel === '.q-edit-save') return fakeSaveBtn;
      if (sel === '.q-edit-save-approve') return fakeSaveApproveBtn;
      return { textContent: '' };
    },
  };
  fetchCalls.length = 0;
  badgeRefreshCount = 0;
  await api.saveInlineEdit({ preventDefault() {}, target: mockForm }, 201, { approve: true });
  assert.ok(fetchCalls.some(c => c.method === 'PATCH' && c.url === '/api/logs/201' && c.body.title === 'Fixed Title'));
  assert.ok(fetchCalls.some(c => c.method === 'POST' && c.url === '/api/logs/201/approve'));
  assert.ok(badgeRefreshCount >= 1);
  const editBtn202 = fakeDocument.querySelector('#groups button.q-edit-btn[data-edit-id="202"]');
  assert.equal(activeEl, editBtn202, 'when edited row is removed by Save & Approve, focus restores to active triage row');

  // === 7. #q-shortcuts-dialog focus return on × close ===
  const helpBtn = fakeDocument.getElementById('btn-queue-shortcuts');
  const helpCloseBtn = fakeDocument.getElementById('btn-queue-shortcuts-close');
  api.toggleQueueShortcutsHelp(true);
  assert.equal(activeEl, helpCloseBtn);
  api.toggleQueueShortcutsHelp(false);
  assert.equal(activeEl, helpBtn, 'closing shortcuts popover must return focus to #btn-queue-shortcuts');

  // === 8. aria-pressed on .q-chip and GSM/ABS mode toggle buttons ===
  const bar = fakeDocument.getElementById('queue-filter-bar');
  const chips = bar.querySelectorAll('.q-chip[data-q-status]');
  assert.equal(chips[0].getAttribute('aria-pressed'), 'true');
  assert.equal(chips[1].getAttribute('aria-pressed'), 'false');
  api._queueUiState.statusFilter = 'finished';
  api.renderQueueView();
  assert.equal(chips[0].getAttribute('aria-pressed'), 'false');
  assert.equal(chips[1].getAttribute('aria-pressed'), 'true');
  api._queueUiState.statusFilter = 'all';

  api.gsmPaintPrefs({ log_mode: 'auto' });
  assert.equal(gsmAutoBtn.getAttribute('aria-pressed'), 'true');
  assert.equal(gsmManualBtn.getAttribute('aria-pressed'), 'false');
  api.absPaintPrefs({ log_mode: 'manual' });
  assert.equal(absManualBtn.getAttribute('aria-pressed'), 'true');
  assert.equal(absAutoBtn.getAttribute('aria-pressed'), 'false');

  // === 9. Busy locks (disabled, aria-busy="true", working label, double-submit lock) ===
  queueRows = [makeItem(301), makeItem(302), makeItem(303)];
  await api.loadQueue({ background: false });

  // 9a. act() busy lock
  const actDef = makeDeferred('/api/logs/301/approve');
  const actBtn = new FakeEl('button'); actBtn.textContent = 'Approve';
  fetchCalls.length = 0;
  const pAct1 = api.act(301, 'approve', actBtn);
  const pAct2 = api.act(301, 'approve', actBtn); // duplicate blocked!
  await new Promise(r => setImmediate(r));
  assert.equal(actBtn.disabled, true);
  assert.equal(actBtn.getAttribute('aria-busy'), 'true');
  assert.equal(actBtn.textContent, 'Approving…');
  assert.equal(fetchCalls.filter(c => c.url === '/api/logs/301/approve').length, 1, 'act() must block concurrent double-submit');
  actDef.resolve();
  await Promise.all([pAct1, pAct2]);
  assert.equal(actBtn.disabled, false);
  assert.equal(actBtn.getAttribute('aria-busy'), null);
  assert.equal(actBtn.textContent, 'Approve');

  // 9b. batchApprove() busy lock
  const baDef = makeDeferred('/api/logs/batch/approve');
  const baBtn = new FakeEl('button'); baBtn.textContent = 'Approve group';
  fetchCalls.length = 0;
  const pBa1 = api.batchApprove([302], baBtn);
  const pBa2 = api.batchApprove([302], baBtn);
  await new Promise(r => setImmediate(r));
  assert.equal(baBtn.disabled, true);
  assert.equal(baBtn.getAttribute('aria-busy'), 'true');
  assert.equal(baBtn.textContent, 'Approving…');
  assert.equal(fetchCalls.filter(c => c.url === '/api/logs/batch/approve').length, 1);
  baDef.resolve();
  await Promise.all([pBa1, pBa2]);
  assert.equal(baBtn.disabled, false);
  assert.equal(baBtn.getAttribute('aria-busy'), null);

  // 9c. batchSkip() busy lock
  const bsDef = makeDeferred('/api/logs/batch/skip');
  const bsBtn = new FakeEl('button'); bsBtn.textContent = 'Skip group';
  fetchCalls.length = 0;
  const pBs1 = api.batchSkip([303], bsBtn);
  const pBs2 = api.batchSkip([303], bsBtn);
  await new Promise(r => setImmediate(r));
  assert.equal(bsBtn.disabled, true);
  assert.equal(bsBtn.getAttribute('aria-busy'), 'true');
  assert.equal(bsBtn.textContent, 'Skipping…');
  assert.equal(fetchCalls.filter(c => c.url === '/api/logs/batch/skip').length, 1);
  bsDef.resolve();
  await Promise.all([pBs1, pBs2]);
  assert.equal(bsBtn.disabled, false);
  assert.equal(bsBtn.getAttribute('aria-busy'), null);

  // 9d. processAll() busy lock (resolves #queue-fold .process-cluster button.process automatically)
  const procDef = makeDeferred('/api/tadoku/process');
  fetchCalls.length = 0;
  const pProc1 = api.processAll();
  const pProc2 = api.processAll();
  await new Promise(r => setImmediate(r));
  assert.equal(processBtn.disabled, true);
  assert.equal(processBtn.getAttribute('aria-busy'), 'true');
  assert.equal(processBtn.textContent, 'Submitting…');
  assert.equal(fetchCalls.filter(c => c.url === '/api/tadoku/process').length, 1, 'processAll() must block concurrent double-submit');
  procDef.resolve();
  await Promise.all([pProc1, pProc2]);
  assert.equal(processBtn.disabled, false);
  assert.equal(processBtn.getAttribute('aria-busy'), null);
  assert.equal(processBtn.textContent, 'Submit ready now');

  // === 10. GSM iframe postMessage Escape close + origin guard + listener cleanup ===
  const gsmTrigger = new FakeEl('button');
  gsmTrigger.focus();
  api.openGsmMatches();
  const gsmDlg = fakeDocument.querySelector('dialog.gsm-matches-dialog');
  assert.ok(gsmDlg && gsmDlg.open, 'openGsmMatches must open dialog');
  assert.equal((winListeners.message || []).length, 1, 'message listener attached');

  // Cross-origin message ignored
  fakeWindow.dispatchMessage({ origin: 'https://evil.example', data: { type: 'gsm-matches-close' } });
  assert.equal(gsmDlg.open, true, 'cross-origin gsm-matches-close must be ignored');

  // Same-origin message closes dialog, cleans up listener, restores focus
  fakeWindow.dispatchMessage({ origin: 'https://tracker.local', data: { type: 'gsm-matches-close' } });
  assert.equal(gsmDlg.open, false, 'same-origin gsm-matches-close must close dialog');
  assert.equal((winListeners.message || []).length, 0, 'message listener must be removed on dialog close');
  assert.equal(activeEl, gsmTrigger, 'closing GSM matches dialog must restore opener focus');

  console.log('ALL_IMPROVEMENT_2_CHECKS_PASSED');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as qf:
        qf.write(QUEUE_JS)
        q_path = Path(qf.name)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as hf:
        hf.write(harness)
        h_path = Path(hf.name)
    try:
        res = subprocess.run(
            ["node", str(h_path), str(q_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Improvement #2 Node harness failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        assert "ALL_IMPROVEMENT_2_CHECKS_PASSED" in res.stdout
    finally:
        q_path.unlink(missing_ok=True)
        h_path.unlink(missing_ok=True)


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


def test_all_html_routes_inline_scripts_syntax_and_zero_symbol_collisions(
    client, monkeypatch, tmp_path
):
    """Audit ALL HTML routes: node --check passes AND zero duplicate top-level JS declarations exist."""
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "ui_username", "u")
    monkeypatch.setattr(settings, "ui_password", "p")

    routes = [
        "/",
        "/queue",
        "/logs",
        "/reading",
        "/race",
        "/catalog",
        "/settings",
        "/progress",
        "/gsm-games",
        "/fushi-staging",
        "/fushi-preview",
    ]

    inspector_js = r"""
const fs = require('node:fs');
const vm = require('node:vm');

const code = fs.readFileSync(process.argv[2], 'utf8');
// Compile via vm.Script to validate syntax
new vm.Script(code);

function tokenize(src) {
  const tokens = [];
  let i = 0;
  const n = src.length;
  const tplBraceStack = [];
  let braceDepth = 0;
  let parenDepth = 0;
  let bracketDepth = 0;

  function canStartRegex() {
    const prev = tokens[tokens.length - 1];
    if (!prev) return true;
    if (prev.type === 'punct') {
      return ![')', ']', '++', '--'].includes(prev.val);
    }
    if (prev.type === 'id') {
      return [
        'return', 'throw', 'case', 'in', 'of', 'typeof', 'void',
        'delete', 'new', 'yield', 'await', 'else', 'do',
      ].includes(prev.val);
    }
    return false;
  }

  function scanTemplateContinuation() {
    while (i < n) {
      if (src[i] === '\\') { i += 2; continue; }
      if (src[i] === '`') { i++; break; }
      if (src[i] === '$' && src[i + 1] === '{') {
        tplBraceStack.push(braceDepth);
        braceDepth++;
        i += 2;
        tokens.push({ type: 'tpl_open', val: '${', braceDepth: braceDepth - 1, parenDepth, bracketDepth });
        break;
      }
      i++;
    }
  }

  while (i < n) {
    const ch = src[i];
    if (/\s/.test(ch)) { i++; continue; }
    if (ch === '/' && src[i + 1] === '/') {
      i += 2;
      while (i < n && src[i] !== '\n') i++;
      continue;
    }
    if (ch === '/' && src[i + 1] === '*') {
      i += 2;
      while (i < n && !(src[i] === '*' && src[i + 1] === '/')) i++;
      i += 2;
      continue;
    }
    if (ch === "'" || ch === '"') {
      const q = ch;
      i++;
      while (i < n && src[i] !== q) {
        if (src[i] === '\\') i++;
        i++;
      }
      i++;
      tokens.push({ type: 'str', val: '', braceDepth, parenDepth, bracketDepth });
      continue;
    }
    if (ch === '`') {
      i++;
      scanTemplateContinuation();
      continue;
    }
    if (ch === '}' && tplBraceStack.length && braceDepth - 1 === tplBraceStack[tplBraceStack.length - 1]) {
      tplBraceStack.pop();
      braceDepth--;
      i++;
      tokens.push({ type: 'tpl_close', val: '}', braceDepth, parenDepth, bracketDepth });
      scanTemplateContinuation();
      continue;
    }
    if (ch === '/' && canStartRegex()) {
      i++;
      let inClass = false;
      while (i < n) {
        if (src[i] === '\\') { i += 2; continue; }
        if (src[i] === '[') { inClass = true; i++; continue; }
        if (src[i] === ']') { inClass = false; i++; continue; }
        if (src[i] === '/' && !inClass) {
          i++;
          while (i < n && /[a-z]/i.test(src[i])) i++;
          break;
        }
        if (src[i] === '\n') break;
        i++;
      }
      tokens.push({ type: 'regex', val: '', braceDepth, parenDepth, bracketDepth });
      continue;
    }
    if (/[A-Za-z_$]/.test(ch)) {
      const start = i;
      while (i < n && /[A-Za-z0-9_$]/.test(src[i])) i++;
      tokens.push({ type: 'id', val: src.slice(start, i), braceDepth, parenDepth, bracketDepth });
      continue;
    }
    if (/[0-9]/.test(ch)) {
      const start = i;
      while (i < n && /[0-9a-fA-FxXoObBn._]/.test(src[i])) i++;
      tokens.push({ type: 'num', val: src.slice(start, i), braceDepth, parenDepth, bracketDepth });
      continue;
    }
    if (ch === '{') { tokens.push({ type: 'punct', val: '{', braceDepth, parenDepth, bracketDepth }); braceDepth++; i++; continue; }
    if (ch === '}') { braceDepth = Math.max(0, braceDepth - 1); tokens.push({ type: 'punct', val: '}', braceDepth, parenDepth, bracketDepth }); i++; continue; }
    if (ch === '(') { tokens.push({ type: 'punct', val: '(', braceDepth, parenDepth, bracketDepth }); parenDepth++; i++; continue; }
    if (ch === ')') { parenDepth = Math.max(0, parenDepth - 1); tokens.push({ type: 'punct', val: ')', braceDepth, parenDepth, bracketDepth }); i++; continue; }
    if (ch === '[') { tokens.push({ type: 'punct', val: '[', braceDepth, parenDepth, bracketDepth }); bracketDepth++; i++; continue; }
    if (ch === ']') { bracketDepth = Math.max(0, bracketDepth - 1); tokens.push({ type: 'punct', val: ']', braceDepth, parenDepth, bracketDepth }); i++; continue; }
    if ((ch === '+' && src[i + 1] === '+') || (ch === '-' && src[i + 1] === '-')) {
      tokens.push({ type: 'punct', val: ch + ch, braceDepth, parenDepth, bracketDepth });
      i += 2;
      continue;
    }
    tokens.push({ type: 'punct', val: ch, braceDepth, parenDepth, bracketDepth });
    i++;
  }
  return { tokens, finalDepth: { braceDepth, parenDepth, bracketDepth } };
}

function scanTopLevelDeclarations(src) {
  const { tokens, finalDepth } = tokenize(src);
  const decls = [];
  for (let t = 0; t < tokens.length; t++) {
    const tk = tokens[t];
    if (tk.braceDepth !== 0 || tk.parenDepth !== 0 || tk.bracketDepth !== 0) continue;
    if (tk.type === 'id' && tk.val === 'function') {
      let idx = t + 1;
      if (tokens[idx] && tokens[idx].type === 'punct' && tokens[idx].val === '*') idx++;
      if (tokens[idx] && tokens[idx].type === 'id') {
        decls.push({ kind: 'function', name: tokens[idx].val });
      }
    } else if (tk.type === 'id' && tk.val === 'class') {
      const next = tokens[t + 1];
      if (next && next.type === 'id') decls.push({ kind: 'class', name: next.val });
    } else if (tk.type === 'id' && (tk.val === 'const' || tk.val === 'let' || tk.val === 'var')) {
      const kind = tk.val;
      let j = t + 1;
      while (j < tokens.length) {
        const cur = tokens[j];
        if (cur.braceDepth === 0 && cur.parenDepth === 0 && cur.bracketDepth === 0) {
          if (cur.type === 'id') {
            decls.push({ kind, name: cur.val });
            j++;
            while (j < tokens.length) {
              const c2 = tokens[j];
              if (c2.braceDepth === 0 && c2.parenDepth === 0 && c2.bracketDepth === 0) {
                if (c2.type === 'punct' && (c2.val === ',' || c2.val === ';')) break;
                if (c2.type === 'id' && ['function','async','const','let','var','class','if','for','while','try','return'].includes(c2.val)) {
                  j--;
                  break;
                }
              }
              j++;
            }
            if (j < tokens.length && tokens[j].type === 'punct' && tokens[j].val === ',') { j++; continue; }
            break;
          }
          break;
        }
        j++;
      }
    }
  }
  return { decls, finalDepth };
}

const { decls, finalDepth } = scanTopLevelDeclarations(code);
const seen = new Map();
const dups = [];
for (const d of decls) {
  if (seen.has(d.name)) dups.push({ name: d.name, first: seen.get(d.name), again: d.kind });
  else seen.set(d.name, d.kind);
}
console.log(JSON.stringify({ finalDepth, dups, decls }));
"""
    inspector_path = tmp_path / "inspect_top_level.js"
    inspector_path.write_text(inspector_js, encoding="utf-8")

    queue_decl_names: set[str] = set()
    for route in routes:
        resp = client.get(route, auth=("u", "p"))
        assert resp.status_code == 200, f"GET {route} returned {resp.status_code}"
        scripts = _extract_inline_scripts(resp.text)
        assert scripts, f"Expected at least one inline <script> on {route}"

        route_seen: dict[str, tuple[int, str]] = {}
        slug = route.strip("/").replace("/", "_") or "home"
        for idx, body in enumerate(scripts):
            script_path = tmp_path / f"{slug}_script_{idx}.js"
            script_path.write_text(body, encoding="utf-8")

            chk = subprocess.run(
                ["node", "--check", str(script_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert chk.returncode == 0, (
                f"node --check failed on {route} script #{idx}:\n{chk.stderr}"
            )

            scan = subprocess.run(
                ["node", str(inspector_path), str(script_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert scan.returncode == 0, (
                f"vm.Script / tokenizer audit failed on {route} script #{idx}:\n{scan.stderr}"
            )
            info = json.loads(scan.stdout)
            assert info["finalDepth"] == {
                "braceDepth": 0,
                "parenDepth": 0,
                "bracketDepth": 0,
            }, f"Unbalanced delimiter depth on {route} script #{idx}: {info['finalDepth']}"
            assert not info["dups"], (
                f"Duplicate top-level JS declarations in {route} script #{idx}: {info['dups']}"
            )
            for d in info["decls"]:
                name = d["name"]
                if name in route_seen:
                    prev_idx, prev_kind = route_seen[name]
                    raise AssertionError(
                        f"Cross-script top-level JS symbol collision on {route}: "
                        f"'{name}' declared as {prev_kind} in script #{prev_idx} "
                        f"and again as {d['kind']} in script #{idx}"
                    )
                route_seen[name] = (idx, d["kind"])
                if route == "/queue":
                    queue_decl_names.add(name)

    # Specifically verify /queue isolates QUEUE_JS and READING_JS symbols cleanly
    assert "setQueueBtnBusy" in queue_decl_names
    assert "setReadingBtnBusy" in queue_decl_names
    assert "fmtQueueCountdown" in queue_decl_names
    assert "fmtReadingCountdown" in queue_decl_names
    assert "setBtnBusy" not in queue_decl_names
    assert "fmtCountdown" not in queue_decl_names


def test_combined_queue_page_script_vm_runtime_no_collisions_and_clear_tadoku_login(
    client, tmp_path
):
    """Execute the ACTUAL rendered combined <script> from GET /queue (QUEUE_JS + READING_JS together) in Node VM."""
    resp = client.get("/queue")
    assert resp.status_code == 200
    scripts = _extract_inline_scripts(resp.text)
    combined_scripts = [
        s for s in scripts if "setQueueBtnBusy" in s and "setReadingBtnBusy" in s
    ]
    assert len(combined_scripts) == 1, (
        "Expected GET /queue to render one combined <script> containing both QUEUE_JS and READING_JS"
    )
    combined_path = tmp_path / "queue_page_combined.js"
    combined_path.write_text(combined_scripts[0], encoding="utf-8")

    harness = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

let unhandledRejection = null;
process.on('unhandledRejection', (err) => {
  unhandledRejection = err;
});

const combinedJs = fs.readFileSync(process.argv[2], 'utf8');

class FakeClassList {
  constructor() { this._set = new Set(); }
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

class FakeEl {
  constructor(tag, id) {
    this.tagName = String(tag || 'DIV').toUpperCase();
    this.id = id || '';
    this.className = '';
    this.classList = new FakeClassList();
    this.dataset = {};
    this.attributes = {};
    this.style = {};
    this.children = [];
    this.parentNode = null;
    this.hidden = false;
    this.disabled = false;
    this.checked = false;
    this.value = '';
    this._textContent = '';
    this._innerHTML = '';
    this.listeners = {};
    this.isConnected = true;
  }
  set textContent(v) { this._textContent = String(v ?? ''); }
  get textContent() { return this._textContent; }
  set innerHTML(v) { this._innerHTML = String(v ?? ''); this.children = []; }
  get innerHTML() { return this._innerHTML; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null; }
  removeAttribute(k) { delete this.attributes[k]; }
  appendChild(c) { if (c) { c.parentNode = this; this.children.push(c); } return c; }
  insertBefore(n, r) {
    n.parentNode = this;
    const idx = this.children.indexOf(r);
    if (idx < 0) this.children.push(n);
    else this.children.splice(idx, 0, n);
    return n;
  }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  closest() { return null; }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  focus() {}
}

const byId = new Map();
function makeEl(tag, id, text) {
  const el = new FakeEl(tag, id);
  if (text != null) el.textContent = text;
  if (id) byId.set(id, el);
  return el;
}

const wrap = makeEl('div', 'wrap');
const groupsEl = makeEl('div', 'groups');
wrap.appendChild(groupsEl);
const msgEl = makeEl('span', 'msg');
const authStatusEl = makeEl('span', 'tadoku-auth-status');
const clearLoginBtn = makeEl('button', 'btn-clear-tadoku-login', 'Clear login');
const processBtn = makeEl('button', 'btn-process-ready', 'Submit ready now');
processBtn.className = 'primary process';
makeEl('span', 'q-count', '0');
makeEl('span', 'q-sub', 'loading…');
makeEl('div', 'recent-logs');
makeEl('div', 'reading-msg');
makeEl('div', 'reading-summary');
makeEl('div', 'bucket-list');

const fakeDoc = {
  hidden: false,
  head: new FakeEl('head'),
  body: new FakeEl('body'),
  activeElement: null,
  getElementById(id) { return byId.get(id) || null; },
  querySelector(sel) {
    if (sel === '#queue-fold .process-cluster button.process') return processBtn;
    return null;
  },
  querySelectorAll() { return []; },
  createElement(tag) { return new FakeEl(tag); },
  addEventListener() {},
};

const fetchCalls = [];
const routesMap = new Map();

function makeDeferred() {
  let resolve, reject;
  const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

async function fakeFetch(url, opts) {
  const method = (opts && opts.method) || 'GET';
  fetchCalls.push({ url, method });
  const key = `${method} ${url}`;
  if (routesMap.has(key)) {
    const handler = routesMap.get(key);
    routesMap.delete(key);
    return await handler(url, opts);
  }
  if (url.startsWith('/api/queue')) {
    return {
      ok: true,
      status: 200,
      headers: { get: () => '1' },
      json: async () => [{
        id: 42,
        title: 'Test Episode',
        series_key: 'anime:test',
        source: 'plex',
        content_type: 'anime',
        amount: 24,
        unit: 'minutes',
        watch_ratio: 1.0,
        tadoku_status: 'pending',
        tadoku_score_estimate: 9.6,
        timestamp: new Date().toISOString(),
      }],
    };
  }
  if (url.startsWith('/api/tadoku/settings')) {
    return {
      ok: true,
      status: 200,
      json: async () => ({
        session_status: 'ok',
        tadoku_credentials_configured: false,
        auto_process: { enabled: true, next_process_at: new Date(Date.now() + 90000).toISOString() },
      }),
    };
  }
  if (url === '/api/hoshi/reading') {
    return { ok: true, status: 200, json: async () => ({ buckets: [], total_not_on_tadoku_chars: 0 }) };
  }
  return { ok: true, status: 200, json: async () => ({}) };
}

const sandbox = {
  console,
  document: fakeDoc,
  window: { open() {} },
  localStorage: { getItem: () => null, setItem() {} },
  fetch: fakeFetch,
  setInterval: () => 1,
  clearInterval() {},
  setTimeout: () => 1,
  clearTimeout() {},
  URL,
  URLSearchParams,
  Date, Math, Number, String, Boolean, Array, Object, Set, Map, JSON, RegExp, Error, Promise,
  encodeURIComponent, isNaN, parseInt, parseFloat,
};
sandbox.window = sandbox;

const ctx = vm.createContext(sandbox);
// Execute the ACTUAL combined <script> block rendered by GET /queue
vm.runInContext(combinedJs, ctx);

const api = vm.runInContext(`({
  fmtQueueCountdown,
  fmtReadingCountdown,
  setQueueBtnBusy,
  setReadingBtnBusy,
  processAll,
  saveInlineEdit,
  loadMoreQueue,
  act,
  batchApprove,
  batchSkip,
  clearTadokuLogin,
  logToTadoku,
  loadQueue,
})`, ctx);

(async () => {
  // Let initial boot calls from GET /queue <script> settle
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));

  // 1. Countdown formatters stay completely isolated
  assert.equal(api.fmtQueueCountdown(90), '1:30', 'fmtQueueCountdown(90) must return M:SS');
  assert.equal(api.fmtReadingCountdown(90), '1m 30s', 'fmtReadingCountdown(90) must return "1m 30s"');
  assert.equal(api.fmtQueueCountdown(0), '0:00');
  assert.equal(api.fmtReadingCountdown(0), 'now');

  // 2. processAll ("Submit ready now") on SUCCESS
  {
    const d = makeDeferred();
    routesMap.set('POST /api/tadoku/process', async () => {
      await d.promise;
      return { ok: true, status: 200, json: async () => ({ pushed: 1, failed: 0, waiting: 0, results: [] }) };
    });
    const p1 = api.processAll(processBtn);
    const p2 = api.processAll(processBtn); // concurrent duplicate ignored
    assert.equal(processBtn.disabled, true);
    assert.equal(processBtn.getAttribute('aria-busy'), 'true');
    assert.equal(processBtn.textContent, 'Submitting…');
    assert.notEqual(processBtn.textContent, 'true', 'processAll button text must NEVER become "true"');
    d.resolve();
    await Promise.all([p1, p2]);
    assert.equal(processBtn.disabled, false);
    assert.equal(processBtn.getAttribute('aria-busy'), null);
    assert.equal(processBtn.textContent, 'Submit ready now');
  }

  // 3. processAll ("Submit ready now") on FAILURE (network error)
  {
    const d = makeDeferred();
    routesMap.set('POST /api/tadoku/process', async () => {
      await d.promise;
      throw new Error('network down');
    });
    const p = api.processAll(processBtn);
    assert.equal(processBtn.disabled, true);
    assert.equal(processBtn.textContent, 'Submitting…');
    assert.notEqual(processBtn.textContent, 'true');
    d.resolve();
    await p;
    assert.equal(processBtn.disabled, false, 'processAll must re-enable button in finally on error');
    assert.equal(processBtn.getAttribute('aria-busy'), null);
    assert.equal(processBtn.textContent, 'Submit ready now');
    assert.equal(msgEl.textContent, 'Submit failed (network)');
  }

  // 4. saveInlineEdit on network error -> shows "Saving…", never "true", unlocks in finally
  {
    const saveBtn = new FakeEl('button'); saveBtn.textContent = 'Save';
    const saveApproveBtn = new FakeEl('button'); saveApproveBtn.textContent = 'Save & Approve';
    const errEl = new FakeEl('span');
    const fakeForm = {
      tagName: 'FORM',
      elements: {
        title: { value: 'Updated Title' },
        content_type: { value: 'anime' },
        unit: { value: 'minutes' },
        amount: { value: '24' },
        season: { value: '' },
        episode: { value: '' },
        notes: { value: '' },
      },
      querySelector(sel) {
        if (sel === '.q-edit-save') return saveBtn;
        if (sel === '.q-edit-save-approve') return saveApproveBtn;
        if (sel === '.q-edit-err') return errEl;
        return null;
      },
    };
    const d = makeDeferred();
    routesMap.set('PATCH /api/logs/42', async () => {
      await d.promise;
      throw new Error('offline');
    });
    const p = api.saveInlineEdit({ preventDefault() {}, target: fakeForm }, 42);
    assert.equal(saveBtn.disabled, true);
    assert.equal(saveBtn.getAttribute('aria-busy'), 'true');
    assert.equal(saveBtn.textContent, 'Saving…');
    assert.notEqual(saveBtn.textContent, 'true');
    d.resolve();
    await p;
    assert.equal(saveBtn.disabled, false, 'saveInlineEdit must unlock Save button in finally on error');
    assert.equal(saveBtn.getAttribute('aria-busy'), null);
    assert.equal(saveBtn.textContent, 'Save');
    assert.equal(saveApproveBtn.disabled, false);
  }

  // 5. loadMoreQueue on network error -> shows "Loading more…", never "true", unlocks in finally
  {
    const moreBtn = new FakeEl('button'); moreBtn.textContent = 'Load more';
    const d = makeDeferred();
    routesMap.set('GET /api/queue?limit=200&offset=1', async () => {
      await d.promise;
      throw new Error('timeout');
    });
    const p = api.loadMoreQueue(moreBtn);
    assert.equal(moreBtn.disabled, true);
    assert.equal(moreBtn.getAttribute('aria-busy'), 'true');
    assert.equal(moreBtn.textContent, 'Loading more…');
    assert.notEqual(moreBtn.textContent, 'true');
    d.resolve();
    await p;
    assert.equal(moreBtn.disabled, false, 'loadMoreQueue must unlock button in finally on error');
    assert.equal(moreBtn.getAttribute('aria-busy'), null);
    assert.equal(moreBtn.textContent, 'Load more');
  }

  // 6. act(approve) and act(skip) on network error -> "Approving…" / "Skipping…", never "true", unlock in finally
  {
    const appBtn = new FakeEl('button'); appBtn.textContent = 'Approve';
    const d1 = makeDeferred();
    routesMap.set('POST /api/logs/42/approve', async () => {
      await d1.promise;
      throw new Error('net err');
    });
    const p1 = api.act(42, 'approve', appBtn);
    await new Promise(r => setImmediate(r));
    assert.equal(appBtn.disabled, true);
    assert.equal(appBtn.getAttribute('aria-busy'), 'true');
    assert.equal(appBtn.textContent, 'Approving…');
    assert.notEqual(appBtn.textContent, 'true');
    d1.resolve();
    await p1;
    assert.equal(appBtn.disabled, false);
    assert.equal(appBtn.getAttribute('aria-busy'), null);
    assert.equal(appBtn.textContent, 'Approve');

    const skipBtn = new FakeEl('button'); skipBtn.textContent = 'Skip';
    const d2 = makeDeferred();
    routesMap.set('POST /api/logs/42/skip', async () => {
      await d2.promise;
      throw new Error('net err');
    });
    const p2 = api.act(42, 'skip', skipBtn);
    await new Promise(r => setImmediate(r));
    assert.equal(skipBtn.disabled, true);
    assert.equal(skipBtn.getAttribute('aria-busy'), 'true');
    assert.equal(skipBtn.textContent, 'Skipping…');
    assert.notEqual(skipBtn.textContent, 'true');
    d2.resolve();
    await p2;
    assert.equal(skipBtn.disabled, false);
    assert.equal(skipBtn.getAttribute('aria-busy'), null);
    assert.equal(skipBtn.textContent, 'Skip');
  }

  // 7. batchApprove & batchSkip on network error -> "Approving…" / "Skipping…", never "true", unlock in finally
  {
    const baBtn = new FakeEl('button'); baBtn.textContent = 'Approve group';
    const d1 = makeDeferred();
    routesMap.set('POST /api/logs/batch/approve', async () => {
      await d1.promise;
      throw new Error('net err');
    });
    const p1 = api.batchApprove([42], baBtn);
    await new Promise(r => setImmediate(r));
    assert.equal(baBtn.disabled, true);
    assert.equal(baBtn.getAttribute('aria-busy'), 'true');
    assert.equal(baBtn.textContent, 'Approving…');
    assert.notEqual(baBtn.textContent, 'true');
    d1.resolve();
    await p1;
    assert.equal(baBtn.disabled, false);
    assert.equal(baBtn.getAttribute('aria-busy'), null);
    assert.equal(baBtn.textContent, 'Approve group');

    const bsBtn = new FakeEl('button'); bsBtn.textContent = 'Skip group';
    const d2 = makeDeferred();
    routesMap.set('POST /api/logs/batch/skip', async () => {
      await d2.promise;
      throw new Error('net err');
    });
    const p2 = api.batchSkip([42], bsBtn);
    assert.equal(bsBtn.disabled, true);
    assert.equal(bsBtn.getAttribute('aria-busy'), 'true');
    assert.equal(bsBtn.textContent, 'Skipping…');
    assert.notEqual(bsBtn.textContent, 'true');
    d2.resolve();
    await p2;
    assert.equal(bsBtn.disabled, false);
    assert.equal(bsBtn.getAttribute('aria-busy'), null);
    assert.equal(bsBtn.textContent, 'Skip group');
  }

  // 8. clearTadokuLogin: arm confirm, busy lock "Clearing…", network failure (no unhandled rejection), HTTP 500, and success
  {
    const beforeCalls = fetchCalls.length;
    // 1st click arms only
    await api.clearTadokuLogin(clearLoginBtn);
    assert.equal(clearLoginBtn.dataset.armed, '1');
    assert.equal(clearLoginBtn.textContent, 'Confirm clear?');
    assert.equal(fetchCalls.length, beforeCalls, '1st click must arm without sending DELETE');

    // 2nd click -> network failure
    const dNet = makeDeferred();
    routesMap.set('DELETE /api/tadoku/credentials', async () => {
      await dNet.promise;
      throw new Error('ECONNRESET');
    });
    const pNet1 = api.clearTadokuLogin(clearLoginBtn);
    const pNet2 = api.clearTadokuLogin(clearLoginBtn); // duplicate blocked while in-flight
    assert.equal(clearLoginBtn.disabled, true, 'clearTadokuLogin must disable button during flight');
    assert.equal(clearLoginBtn.getAttribute('aria-busy'), 'true');
    assert.equal(clearLoginBtn.textContent, 'Clearing…');
    assert.notEqual(clearLoginBtn.textContent, 'true');
    dNet.resolve();
    await Promise.all([pNet1, pNet2]);
    assert.equal(unhandledRejection, null, 'clearTadokuLogin network error must not cause unhandled rejection');
    assert.equal(clearLoginBtn.disabled, false, 'clearTadokuLogin must re-enable button in finally');
    assert.equal(clearLoginBtn.getAttribute('aria-busy'), null);
    assert.equal(clearLoginBtn.textContent, 'Clear login');
    assert.equal(msgEl.textContent, 'Clear failed (network)');
    assert.equal(authStatusEl.textContent, 'Clear failed (network)');

    // Non-OK HTTP 500
    await api.clearTadokuLogin(clearLoginBtn); // arm
    routesMap.set('DELETE /api/tadoku/credentials', async () => ({
      ok: false,
      status: 500,
      json: async () => ({ detail: 'Credential store locked' }),
    }));
    await api.clearTadokuLogin(clearLoginBtn); // confirm
    assert.equal(clearLoginBtn.disabled, false);
    assert.equal(clearLoginBtn.textContent, 'Clear login');
    assert.equal(msgEl.textContent, 'Credential store locked');
    assert.equal(authStatusEl.textContent, 'Credential store locked');

    // Success (200 OK)
    await api.clearTadokuLogin(clearLoginBtn); // arm
    const settingsBefore = fetchCalls.filter(c => c.url.startsWith('/api/tadoku/settings')).length;
    routesMap.set('DELETE /api/tadoku/credentials', async () => ({
      ok: true,
      status: 200,
      json: async () => ({ ok: true }),
    }));
    await api.clearTadokuLogin(clearLoginBtn); // confirm
    assert.equal(clearLoginBtn.disabled, false);
    assert.equal(clearLoginBtn.getAttribute('aria-busy'), null);
    assert.equal(clearLoginBtn.textContent, 'Clear login');
    assert.equal(msgEl.textContent, 'Tadoku login cleared');
    assert.equal(authStatusEl.textContent, 'Tadoku login cleared');
    const settingsAfter = fetchCalls.filter(c => c.url.startsWith('/api/tadoku/settings')).length;
    assert.ok(settingsAfter > settingsBefore, 'clearTadokuLogin success must reload Tadoku settings');
  }

  // 9. Verify READING_JS busy helper (setReadingBtnBusy via logToTadoku) still works in the same combined context
  {
    const readBtn = new FakeEl('button'); readBtn.textContent = 'Log to Tadoku · 500 chars';
    const dRead = makeDeferred();
    routesMap.set('POST /api/hoshi/buckets/7/log-to-tadoku', async () => {
      await dRead.promise;
      return { ok: true, status: 200, json: async () => ({ ok: true, chars_logged: 500, failed: 0 }) };
    });
    const pRead = api.logToTadoku(7, readBtn);
    assert.equal(readBtn.disabled, true);
    assert.equal(readBtn.getAttribute('aria-busy'), 'true');
    assert.equal(readBtn.textContent, 'Logging…');
    dRead.resolve();
    await pRead;
    assert.equal(readBtn.disabled, false);
    assert.equal(readBtn.getAttribute('aria-busy'), null);
    assert.equal(readBtn.textContent, 'Log to Tadoku · 500 chars');
  }

  assert.equal(unhandledRejection, null);
  console.log('COMBINED_QUEUE_PAGE_RUNTIME_OK');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
    harness_path = tmp_path / "combined_queue_runtime_harness.js"
    harness_path.write_text(harness, encoding="utf-8")
    res = subprocess.run(
        ["node", str(harness_path), str(combined_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, (
        f"Combined /queue runtime harness failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    )
    assert "COMBINED_QUEUE_PAGE_RUNTIME_OK" in res.stdout


def test_round3_undo_fidelity_shortcuts_guard_recent_retry_and_confirm_focus_trap(tmp_path):
    """Behavioral Node.js verification for Round 3 Queue Undo fidelity, shortcuts guard,
    Recent logs Retry button, and showTadokuConfirmDialog litTrapFocus."""
    queue_path = tmp_path / "queue_round3.js"
    queue_path.write_text(QUEUE_JS, encoding="utf-8")

    harness = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const queueJs = fs.readFileSync(process.argv[2], 'utf8');

class FakeClassList {
  constructor() { this._set = new Set(); }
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

let activeEl = null;
const byId = new Map();
const docListeners = {};

class FakeEl {
  constructor(tag, id) {
    this.tagName = String(tag || 'DIV').toUpperCase();
    this.id = id || '';
    this.className = '';
    this.classList = new FakeClassList();
    this.dataset = {};
    this.attributes = {};
    this.style = {};
    this.children = [];
    this.parentNode = null;
    this.hidden = false;
    this.disabled = false;
    this.value = '';
    this.open = false;
    this._textContent = '';
    this._innerHTML = '';
    this.listeners = {};
    this.isConnected = true;
    if (id) byId.set(id, this);
  }
  set textContent(v) { this._textContent = String(v ?? ''); }
  get textContent() { return this._textContent; }
  set innerHTML(v) {
    this._innerHTML = String(v ?? '');
    this.children = [];
    if (this.tagName === 'DIALOG' && this.className.includes('tadoku-warn-dialog')) {
      this._dlgX = new FakeEl('button');
      this._dlgCancel = new FakeEl('button');
      this._dlgOk = new FakeEl('button');
      this.appendChild(this._dlgX);
      this.appendChild(this._dlgCancel);
      this.appendChild(this._dlgOk);
    }
    if (this._innerHTML.includes('q-shortcuts-dialog')) {
      const sBtn = new FakeEl('button', 'btn-queue-shortcuts');
      const cBtn = new FakeEl('button', 'btn-queue-shortcuts-close');
      const dlg = new FakeEl('div', 'q-shortcuts-dialog');
      dlg.hidden = true;
    }
  }
  get innerHTML() { return this._innerHTML; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null; }
  removeAttribute(k) { delete this.attributes[k]; }
  appendChild(c) { if (c) { c.parentNode = this; this.children.push(c); } return c; }
  insertBefore(n, r) {
    n.parentNode = this;
    const idx = this.children.indexOf(r);
    if (idx < 0) this.children.push(n);
    else this.children.splice(idx, 0, n);
    return n;
  }
  insertAdjacentElement(pos, el) {
    if (!this.parentNode) return el;
    el.parentNode = this.parentNode;
    const idx = this.parentNode.children.indexOf(this);
    if (pos === 'afterend' && idx >= 0) this.parentNode.children.splice(idx + 1, 0, el);
    else this.parentNode.children.push(el);
    return el;
  }
  remove() {
    this.isConnected = false;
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
    for (const fn of (this.listeners[ev.type] || [])) fn(ev);
  }
  click() {
    this.dispatchEvent({ type: 'click', target: this, currentTarget: this, preventDefault() {}, stopPropagation() {} });
  }
  focus() { activeEl = this; }
  scrollIntoView() {}
  showModal() { this.open = true; }
  close() { this.open = false; this.dispatchEvent({ type: 'close', target: this }); }
  closest() { return null; }
  _walk(pred, out) {
    for (const c of this.children) {
      if (pred(c)) out.push(c);
      if (c._walk) c._walk(pred, out);
    }
    return out;
  }
  querySelectorAll(sel) {
    if (sel === 'tr[data-log-id]') return this._walk(n => n.tagName === 'TR' && n.dataset.logId != null, []);
    if (sel === 'tr.inline-edit-row' || sel === '#groups tr.inline-edit-row') return this._walk(n => n.tagName === 'TR' && n.className.includes('inline-edit-row'), []);
    if (sel === 'tr.is-editing' || sel === '#groups tr.is-editing') return this._walk(n => n.tagName === 'TR' && n.classList.contains('is-editing'), []);
    return [];
  }
  querySelector(sel) {
    if (sel === 'tbody') {
      let tb = this.children.find(c => c.tagName === 'TBODY');
      if (!tb) { tb = new FakeEl('tbody'); this.appendChild(tb); }
      return tb;
    }
    if (sel === '.td-dlg-x') return this._dlgX || null;
    if (sel === '.td-dlg-cancel') return this._dlgCancel || null;
    if (sel === '.td-dlg-ok') return this._dlgOk || null;
    if (sel === '#btn-queue-shortcuts') return byId.get('btn-queue-shortcuts') || null;
    if (sel === '#btn-queue-shortcuts-close') return byId.get('btn-queue-shortcuts-close') || null;
    return null;
  }
}

const wrap = new FakeEl('div', 'wrap');
const groupsEl = new FakeEl('div', 'groups');
wrap.appendChild(groupsEl);
const recentEl = new FakeEl('div', 'recent-logs');
const recentCountEl = new FakeEl('span', 'recent-count');
const recentSubEl = new FakeEl('span', 'recent-sub');
new FakeEl('span', 'q-count');
new FakeEl('span', 'q-sub');
new FakeEl('span', 'msg');
const bodyEl = new FakeEl('body');

const fakeDoc = {
  head: new FakeEl('head'),
  body: bodyEl,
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
      target: opts.target || activeEl || bodyEl,
      get defaultPrevented() { return prevented; },
      preventDefault() { prevented = true; },
    };
    for (const fn of (docListeners.keydown || [])) fn(ev);
    return ev;
  },
  getElementById(id) {
    if (byId.has(id)) return byId.get(id);
    return wrap._walk(n => n.id === id, [])[0] || bodyEl._walk(n => n.id === id, [])[0] || null;
  },
  querySelector(sel) {
    if (sel === 'dialog[open]') return bodyEl._walk(n => n.tagName === 'DIALOG' && n.open, [])[0] || null;
    if (sel === 'dialog.tadoku-warn-dialog') return bodyEl._walk(n => n.tagName === 'DIALOG' && n.className.includes('tadoku-warn-dialog'), [])[0] || null;
    const mRow = sel.match(/^#groups tr\[data-log-id="(\d+)"\]$/);
    if (mRow) return groupsEl._walk(n => n.tagName === 'TR' && String(n.dataset.logId) === mRow[1], [])[0] || null;
    return null;
  },
  querySelectorAll(sel) {
    if (sel === '#groups tr.inline-edit-row' || sel === '#groups tr.is-editing') return groupsEl.querySelectorAll(sel);
    return [];
  },
  createElement(tag) {
    assert.notEqual(String(tag).toLowerCase(), 'style', 'QUEUE_JS must NEVER inject runtime <style> elements');
    return new FakeEl(tag);
  },
};

const toasts = [];
const trapCalls = [];
const fakeWindow = {
  location: { origin: 'https://tracker.local' },
  open() {},
  showAppToast(msg, opts) { toasts.push({ msg, opts }); },
  refreshNavInboxBadge() {},
  litTrapFocus(dlg, ev) { trapCalls.push({ dlg, key: ev.key, shiftKey: !!ev.shiftKey }); },
};

const fetchCalls = [];
let queueRows = [];
let recentMode = 'ok';
let nextBlockResponse = null;

async function fakeFetch(url, opts) {
  const method = (opts && opts.method) || 'GET';
  const body = opts && opts.body ? JSON.parse(opts.body) : null;
  fetchCalls.push({ url, method, body });

  if (url.startsWith('/api/queue')) {
    return {
      ok: true,
      status: 200,
      headers: { get: () => String(queueRows.length) },
      json: async () => queueRows.slice(),
    };
  }
  if (url.startsWith('/api/tadoku/recent')) {
    if (recentMode === 'error') {
      return { ok: false, status: 503, json: async () => ({ detail: 'upstream down' }) };
    }
    return {
      ok: true,
      status: 200,
      json: async () => [{
        id: 88,
        title: 'Recovered Recent Log',
        content_type: 'anime',
        amount: 24,
        unit: 'minutes',
        tadoku_status: 'pushed',
        tadoku_score_estimate: 9.6,
        timestamp: '2026-12-20T10:00:00Z',
        updated_at: '2026-12-20T10:05:00Z',
      }],
    };
  }
  if (method === 'POST' && url.match(/^\/api\/logs\/\d+\/(approve|skip)$/)) {
    const id = Number(url.split('/')[3]);
    queueRows = queueRows.filter(x => x.id !== id);
    return { ok: true, status: 200, json: async () => ({ id, tadoku_status: 'skipped' }) };
  }
  if (method === 'POST' && url === '/api/logs/batch/skip') {
    const drop = new Set(body.ids);
    queueRows = queueRows.filter(x => !drop.has(x.id));
    return { ok: true, status: 200, json: async () => ({ skipped: body.ids.length }) };
  }
  if (method === 'POST' && url === '/api/queue/restore') {
    const restoredIds = (body && Array.isArray(body.entries)) ? body.entries.map(e => e.id) : [];
    return { ok: true, status: 200, json: async () => ({ ok: true, restored_count: restoredIds.length, restored_ids: restoredIds }) };
  }
  if (method === 'PATCH' && url.match(/^\/api\/logs\/\d+$/)) {
    return { ok: true, status: 200, json: async () => ({ id: Number(url.split('/')[3]), ...body }) };
  }
  if (method === 'POST' && url === '/api/settings/youtube-channel-rule') {
    if (body.action === 'block' && nextBlockResponse) {
      const resp = nextBlockResponse;
      nextBlockResponse = null;
      return { ok: true, status: 200, json: async () => resp };
    }
    return { ok: true, status: 200, json: async () => ({ ok: true, skipped_count: 0 }) };
  }
  return { ok: true, status: 200, json: async () => ({}) };
}

const sandbox = {
  console,
  document: fakeDoc,
  window: fakeWindow,
  localStorage: { getItem: () => null, setItem() {} },
  fetch: fakeFetch,
  setInterval: () => 1,
  clearInterval() {},
  setTimeout: () => 1,
  clearTimeout() {},
  URL, URLSearchParams, Date, Math, Number, String, Array, Object, Set, Map, JSON, RegExp, Promise,
  encodeURIComponent, isNaN, parseInt, parseFloat,
};

const ctx = vm.createContext(sandbox);
vm.runInContext(queueJs, ctx);
const api = vm.runInContext(`({
  _queueUiState,
  _ytTrustedSessionChannels,
  loadQueue,
  loadRecentLogs,
  act,
  batchSkip,
  restoreSkippedLogs,
  ytChannelRuleAction,
  isQueueShortcutBlocked,
  toggleQueueShortcutsHelp,
  showTadokuConfirmDialog,
})`, ctx);

function makeItem(id, extra) {
  return {
    id,
    title: `Work #${id}`,
    series_key: 'anime:fidelity',
    source: 'plex',
    content_type: 'anime',
    amount: 24,
    unit: 'minutes',
    watch_ratio: 0.98,
    tadoku_status: 'pending',
    tadoku_mode: 'pending',
    tadoku_score_estimate: 9.6,
    timestamp: new Date().toISOString(),
    ...extra,
  };
}

(async () => {
  // === 1. Single Skip Undo sends atomic POST /api/queue/restore preserving ready/auto & failed/auto ===
  queueRows = [
    makeItem(11, { tadoku_status: 'ready', tadoku_mode: 'auto' }),
    makeItem(12, { tadoku_status: 'failed', tadoku_mode: 'auto' }),
    makeItem(13, { tadoku_status: 'pending', tadoku_mode: 'pending' }),
  ];
  await api.loadQueue({ background: false });

  toasts.length = 0;
  await api.act(11, 'skip');
  fetchCalls.length = 0;
  await toasts[0].opts.onUndo();
  const restore11 = fetchCalls.find(c => c.method === 'POST' && c.url === '/api/queue/restore');
  assert.deepEqual(restore11 && restore11.body, { entries: [{ id: 11, tadoku_status: 'ready', tadoku_mode: 'auto' }] });
  assert.equal(fetchCalls.filter(c => c.method === 'PATCH').length, 0, 'Must NOT send series-mutating PATCH on Undo');

  toasts.length = 0;
  await api.act(12, 'skip');
  fetchCalls.length = 0;
  await toasts[0].opts.onUndo();
  const restore12 = fetchCalls.find(c => c.method === 'POST' && c.url === '/api/queue/restore');
  assert.deepEqual(restore12 && restore12.body, { entries: [{ id: 12, tadoku_status: 'failed', tadoku_mode: 'auto' }] });

  // === 2. Skip group (batchSkip) Undo sends ONE atomic POST /api/queue/restore for mixed statuses ===
  queueRows = [
    makeItem(21, { tadoku_status: 'pending', tadoku_mode: 'pending' }),
    makeItem(22, { tadoku_status: 'ready', tadoku_mode: 'auto' }),
    makeItem(23, { tadoku_status: 'failed', tadoku_mode: 'auto' }),
  ];
  await api.loadQueue({ background: false });
  toasts.length = 0;
  await api.batchSkip([21, 22, 23]);
  fetchCalls.length = 0;
  await toasts[0].opts.onUndo();
  const restoreBatch = fetchCalls.filter(c => c.method === 'POST' && c.url === '/api/queue/restore');
  assert.equal(restoreBatch.length, 1, 'Batch Undo must send ONE atomic POST /api/queue/restore');
  assert.deepEqual(restoreBatch[0].body, {
    entries: [
      { id: 21, tadoku_status: 'pending', tadoku_mode: 'pending' },
      { id: 22, tadoku_status: 'ready', tadoku_mode: 'auto' },
      { id: 23, tadoku_status: 'failed', tadoku_mode: 'auto' },
    ],
  });

  // Plain numeric ID fallback in restoreSkippedLogs
  fetchCalls.length = 0;
  await api.restoreSkippedLogs([777]);
  const restorePlain = fetchCalls.filter(c => c.method === 'POST' && c.url === '/api/queue/restore');
  assert.equal(restorePlain.length, 1);
  assert.deepEqual(restorePlain[0].body, { entries: [{ id: 777, tadoku_status: 'pending' }] });

  // === 3. Block ch Undo restores prior trusted/allowlisted/unblock & ALL 205 server-skipped entries atomically ===
  async function runBlockUndoScenario(prevState, serverSkipped) {
    queueRows = [
      makeItem(301, { title: 'V1 — My JP', source: 'youtube', content_type: 'youtube', series_key: 'yt:UCscenario1' }),
      makeItem(302, { title: 'V2 — My JP', source: 'youtube', content_type: 'youtube', series_key: 'yt:UCscenario1', tadoku_status: 'ready', tadoku_mode: 'auto' }),
    ];
    await api.loadQueue({ background: false });
    const btn = new FakeEl('button');
    btn.className = 'yt-ch-btn yt-block-btn';
    btn.textContent = 'Block ch';
    btn.dataset.ytAction = 'block';
    btn.dataset.channelId = 'UCscenario1';
    btn.dataset.channelTitle = 'My JP';

    toasts.length = 0;
    nextBlockResponse = {
      ok: true,
      action: 'block',
      channel_id: 'UCscenario1',
      skipped_count: serverSkipped.length,
      skipped_log_ids: serverSkipped.map(e => e.id),
      skipped_entries: serverSkipped,
      previous_state: prevState,
    };
    await api.ytChannelRuleAction(btn); // arm
    await api.ytChannelRuleAction(btn); // confirm block
    assert.equal(toasts.length, 1);
    fetchCalls.length = 0;
    await toasts[0].opts.onUndo();
    const ruleActions = fetchCalls
      .filter(c => c.url === '/api/settings/youtube-channel-rule')
      .map(c => ({ action: c.body.action, channel_title: c.body.channel_title }));
    const restoreCalls = fetchCalls.filter(c => c.method === 'POST' && c.url === '/api/queue/restore');
    const restoredEntries = restoreCalls.length ? restoreCalls[0].body.entries : [];
    return { ruleActions, restoreCalls, restoredEntries };
  }

  // 3a. Prior trusted + 205 server-skipped entries (beyond 200 loaded UI rows!) in ONE atomic request
  const server205 = Array.from({ length: 205 }, (_, i) => ({
    id: 1000 + i,
    tadoku_status: i % 3 === 0 ? 'pending' : (i % 3 === 1 ? 'ready' : 'failed'),
    tadoku_mode: i % 3 === 0 ? 'pending' : 'auto',
  }));
  const resTrusted = await runBlockUndoScenario(
    { trusted: true, allowlisted: false, blocked: false, label: 'Prior Trusted Label' },
    server205
  );
  assert.deepEqual(resTrusted.ruleActions, [{ action: 'trust', channel_title: 'Prior Trusted Label' }]);
  assert.equal(api._ytTrustedSessionChannels.has('ucscenario1'), true, 'Undo of trusted channel re-adds session trust badge');
  assert.equal(resTrusted.restoreCalls.length, 1, 'Block ch Undo must restore all 205 logs in ONE atomic POST /api/queue/restore');
  assert.equal(resTrusted.restoredEntries.length, 205, 'Block ch Undo must restore ALL 205 server-skipped logs beyond 200');
  assert.deepEqual(resTrusted.restoredEntries[0], { id: 1000, tadoku_status: 'pending', tadoku_mode: 'pending' });
  assert.deepEqual(resTrusted.restoredEntries[1], { id: 1001, tadoku_status: 'ready', tadoku_mode: 'auto' });
  assert.deepEqual(resTrusted.restoredEntries[2], { id: 1002, tadoku_status: 'failed', tadoku_mode: 'auto' });
  assert.equal(resTrusted.restoredEntries[204].id, 1204);

  // 3b. Prior allowlisted only -> restores allow (NEVER clear)
  const resAllow = await runBlockUndoScenario(
    { trusted: false, allowlisted: true, blocked: false, label: 'Allowlisted Ch' },
    [{ id: 501, tadoku_status: 'ready', tadoku_mode: 'auto' }]
  );
  assert.deepEqual(resAllow.ruleActions, [{ action: 'allow', channel_title: 'Allowlisted Ch' }]);

  // 3c. Prior BOTH trusted & allowlisted -> restores both trust and allow (NEVER clear)
  const resBoth = await runBlockUndoScenario(
    { trusted: true, allowlisted: true, blocked: false, label: 'Both Ch' },
    []
  );
  assert.deepEqual(resBoth.ruleActions, [
    { action: 'trust', channel_title: 'Both Ch' },
    { action: 'allow', channel_title: 'Both Ch' },
  ]);

  // 3d. Prior neither -> restores unblock (NEVER clear)
  const resNeither = await runBlockUndoScenario(
    { trusted: false, allowlisted: false, blocked: false, label: '' },
    [{ id: 601, tadoku_status: 'failed', tadoku_mode: 'pending' }]
  );
  assert.deepEqual(resNeither.ruleActions, [{ action: 'unblock', channel_title: 'My JP' }]);
  assert.deepEqual(resNeither.restoredEntries[0], { id: 601, tadoku_status: 'failed', tadoku_mode: 'pending' });

  // === 4. #q-shortcuts-dialog blocks a/s/e/j/k/ArrowDown/ArrowUp while Escape & ? close it ===
  queueRows = [makeItem(401, { title: 'Row 1' }), makeItem(402, { title: 'Row 2' })];
  await api.loadQueue({ background: false });
  fakeDoc.dispatchKeydown({ key: 'j' });
  assert.equal(api._queueUiState.activeRowId, 401);

  // Open shortcuts popover
  const helpDlg = byId.get('q-shortcuts-dialog');
  const helpBtn = byId.get('btn-queue-shortcuts');
  fakeDoc.dispatchKeydown({ key: '?', shiftKey: true });
  assert.equal(helpDlg.hidden, false);
  assert.equal(api.isQueueShortcutBlocked({ key: 'a' }), true, 'isQueueShortcutBlocked must return true when #q-shortcuts-dialog is open');

  fetchCalls.length = 0;
  for (const blockedKey of ['a', 's', 'e', 'j', 'k', 'ArrowDown', 'ArrowUp']) {
    const ev = fakeDoc.dispatchKeydown({ key: blockedKey });
    assert.equal(ev.defaultPrevented, false, `Key "${blockedKey}" must be blocked while #q-shortcuts-dialog is open`);
  }
  assert.equal(fetchCalls.length, 0, 'No approve/skip network calls allowed while #q-shortcuts-dialog is open');
  assert.equal(api._queueUiState.activeRowId, 401, 'Selection must not move while #q-shortcuts-dialog is open');
  assert.equal(api._queueUiState.editingRowId, null, 'Inline edit must not open while #q-shortcuts-dialog is open');

  // Escape closes #q-shortcuts-dialog
  let evEsc = fakeDoc.dispatchKeydown({ key: 'Escape' });
  assert.equal(evEsc.defaultPrevented, true);
  assert.equal(helpDlg.hidden, true, 'Escape must close #q-shortcuts-dialog');
  assert.equal(activeEl, helpBtn);

  // Re-open and close with ?
  fakeDoc.dispatchKeydown({ key: '?', shiftKey: true });
  assert.equal(helpDlg.hidden, false);
  let evQ = fakeDoc.dispatchKeydown({ key: '?', shiftKey: true });
  assert.equal(evQ.defaultPrevented, true);
  assert.equal(helpDlg.hidden, true, '? must toggle-close #q-shortcuts-dialog');
  assert.equal(activeEl, helpBtn);

  // === 5. loadRecentLogs() error fallback renders role="alert" + working busy Retry button ===
  recentMode = 'error';
  await api.loadRecentLogs({ background: false });
  assert.ok(recentEl.innerHTML.includes('role="alert"'), 'Recent logs error must use role="alert"');
  assert.ok(
    recentEl.innerHTML.includes('<button type="button" class="secondary" id="btn-recent-retry" onclick="loadRecentLogs({retryBtn:this})">Retry</button>'),
    `Expected exact Retry button markup in recent logs error, got:\n${recentEl.innerHTML}`
  );
  assert.equal(recentCountEl.textContent, '0');

  // Retrying with retryBtn disables & restores cleanly
  recentMode = 'ok';
  const retryBtn = new FakeEl('button');
  retryBtn.textContent = 'Retry';
  await api.loadRecentLogs({ retryBtn });
  assert.ok(recentEl.innerHTML.includes('Recovered Recent Log'), 'Retry via loadRecentLogs() must recover recent logs');
  assert.equal(recentCountEl.textContent, '1');
  assert.equal(retryBtn.disabled, false);
  assert.equal(retryBtn.getAttribute('aria-busy'), null);

  // === 6. showTadokuConfirmDialog binds window.litTrapFocus on keydown ===
  trapCalls.length = 0;
  const dlgPromise = api.showTadokuConfirmDialog({ title: 'Trap Check', bodyHtml: '<p>Hi</p>' });
  const dlg = fakeDoc.querySelector('dialog.tadoku-warn-dialog');
  assert.ok(dlg && dlg.open, 'confirm dialog opened');
  dlg.dispatchEvent({ type: 'keydown', key: 'Tab', shiftKey: false, preventDefault() {} });
  dlg.dispatchEvent({ type: 'keydown', key: 'Tab', shiftKey: true, preventDefault() {} });
  assert.equal(trapCalls.length, 2, 'showTadokuConfirmDialog must call window.litTrapFocus on keydown');
  assert.equal(trapCalls[0].dlg, dlg);
  assert.equal(trapCalls[0].key, 'Tab');
  assert.equal(trapCalls[0].shiftKey, false);
  assert.equal(trapCalls[1].shiftKey, true);
  dlg._dlgCancel.click();
  assert.equal(await dlgPromise, false);

  console.log('ROUND3_ALL_CHECKS_PASSED');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
    harness_path = tmp_path / "round3_harness.js"
    harness_path.write_text(harness, encoding="utf-8")
    res = subprocess.run(
        ["node", str(harness_path), str(queue_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, (
        f"Round 3 Node harness failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    )
    assert "ROUND3_ALL_CHECKS_PASSED" in res.stdout


def test_save_tadoku_credentials_single_body_read_and_busy_locks(tmp_path):
    """saveTadokuCredentials reads response body once on non-JSON 502 error and releases busy lock."""
    assert "let _tadokuContestsSaving=false;" in QUEUE_JS
    assert "let _tadokuCredsSaving=false;" in QUEUE_JS
    assert "let _gsmPrefsSaving=false;" in QUEUE_JS
    assert 'id="btn-apply-tadoku-manual-uuids"' in QUEUE_JS

    queue_path = tmp_path / "queue_creds.js"
    queue_path.write_text(QUEUE_JS, encoding="utf-8")
    harness = r"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const code = fs.readFileSync(process.argv[2], 'utf8');
const elems = {};
function makeEl(id, val) {
  const el = {
    id, value: val || '', textContent: '', disabled: false, isConnected: true,
    dataset: {}, attrs: {},
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    removeAttribute(k) { delete this.attrs[k]; },
  };
  elems[id] = el;
  return el;
}
const msgEl = makeEl('msg');
makeEl('tadoku-username', 'reader@example.com');
makeEl('tadoku-password', 'secret-pass');
const saveBtn = makeEl('btn-save-tadoku-login');
saveBtn.textContent = 'Save login';

let textReads = 0;
let jsonReads = 0;
let resolveFetch;
let fetchCalls = 0;

const sandbox = {
  console, setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {},
  URLSearchParams, Date, Math, Number, String, Array, Object, Set, Map, JSON, Promise, RegExp,
  window: {},
  document: {
    getElementById: (id) => elems[id] || null,
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener: () => {},
  },
  fetch: (url) => {
    fetchCalls += 1;
    if (url === '/api/tadoku/credentials') {
      return new Promise((resolve) => {
        resolveFetch = () => resolve({
          ok: false,
          status: 502,
          async json() {
            jsonReads += 1;
            throw new SyntaxError('Unexpected token < in JSON');
          },
          async text() {
            textReads += 1;
            if (textReads > 1) throw new TypeError('Body stream already read');
            return '502 Bad Gateway';
          },
        });
      });
    }
    return Promise.resolve({ ok: true, status: 200, json: async () => ({}), text: async () => '{}' });
  },
};
sandbox.window = sandbox;
vm.runInNewContext(code, sandbox);

(async () => {
  const p1 = sandbox.saveTadokuCredentials({ preventDefault() {} });
  // Re-entrant click while in-flight must be ignored
  const p2 = sandbox.saveTadokuCredentials({ preventDefault() {} });
  assert.strictEqual(await p2, false);
  assert.strictEqual(fetchCalls, 1, 'Expected single in-flight credential save');
  assert.strictEqual(saveBtn.disabled, true);
  assert.strictEqual(saveBtn.getAttribute('aria-busy'), 'true');

  resolveFetch();
  const ok = await p1;
  assert.strictEqual(ok, false);
  assert.strictEqual(textReads, 1, 'Response body must be read exactly once');
  assert.strictEqual(jsonReads, 0, 'Must not double-read body via r.json() + r.text()');
  assert.strictEqual(msgEl.textContent, '502 Bad Gateway');
  assert.strictEqual(saveBtn.disabled, false);
  assert.strictEqual(saveBtn.getAttribute('aria-busy'), null);
  assert.strictEqual(saveBtn.textContent, 'Save login');
  console.log('CREDS_SINGLE_READ_OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    harness_path = tmp_path / "creds_harness.js"
    harness_path.write_text(harness, encoding="utf-8")
    res = subprocess.run(
        ["node", str(harness_path), str(queue_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"Creds harness failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "CREDS_SINGLE_READ_OK" in res.stdout


