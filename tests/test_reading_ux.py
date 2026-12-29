"""Tests for /reading ergonomics: clutter cleanup, responsive session tables, ETA, filters, honest states & validation."""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from app.web.reading_ui import READING_CSS, READING_JS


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


def test_reading_page_ergonomics_markup_and_clutter_cleanup(client):
    """GET /reading renders responsive session-table wrapper, filter bar, 12h dump select, ETA/logs/error hooks, and zero per-card boilerplate."""
    resp = client.get("/reading")
    assert resp.status_code == 200
    html = resp.text

    # AC-1: Boilerplate removed and session tables wrapped for mobile scroll
    assert (
        "Log to Tadoku pushes all unsubmitted chars; Log locally saves to your tracker/queue without pushing; Discard clears bad pending spikes."
        not in html
    )
    assert ".session-table-wrap" in html
    assert "overflow-x: auto" in READING_CSS
    assert "-webkit-overflow-scrolling: touch" in READING_CSS
    assert '<div class="session-table-wrap">' in READING_JS

    # AC-2: Filter bar, ETA & View logs helpers, Fushi staging link (and /progress stays hidden)
    assert 'id="reading-search"' in html
    assert 'aria-label="Filter books"' in html
    assert 'id="reading-pending-only"' in html
    assert 'aria-pressed="false"' in html
    assert "Clear filter" in html
    assert "fmtEta" in html
    assert "bucketSpeedCph" in html
    assert "bucketLogsHref" in html
    assert "View logs →" in html
    assert 'href="/fushi-staging"' in html
    assert 'href="/progress"' not in html

    # AC-3: Empty-guard button, initial skeleton with aria-busy, and error/Retry banner hooks
    assert 'id="btn-log-all" disabled aria-disabled="true">Log all pending (0)</button>' in html
    assert 'id="bucket-list" aria-busy="true"' in html
    assert 'class="reading-skeleton"' in html
    assert "renderReadingSkeleton" in html
    assert "renderReadingError" in html
    assert 'class="reading-error-banner" role="alert"' in html
    assert 'id="btn-reading-retry"' in html

    # AC-4: 12-hour Daily Dump <select> (0-23), inline validation errors, busy locks
    assert re.search(r'<select[^>]+id="pref-daily-hour"', html)
    assert not re.search(r'<input[^>]+id="pref-daily-hour"', html)
    for hour, expected_label in (
        (0, "12:00 AM"),
        (1, "1:00 AM"),
        (4, "4:00 AM"),
        (11, "11:00 AM"),
        (12, "12:00 PM"),
        (13, "1:00 PM"),
        (23, "11:00 PM"),
    ):
        assert re.search(
            rf'<option value="{hour}"(?: selected)?>{re.escape(expected_label)}</option>',
            html,
        ), f"Missing option {hour} -> {expected_label}"
    for h in range(24):
        assert f'<option value="{h}"' in html

    assert 'id="reading-prefs-err" class="form-msg err" role="alert"' in html
    assert 'id="reading-daily-err" class="form-msg err" role="alert"' in html
    assert '<form class="book-edit-form" data-act="save-book" data-id="${b.id}" novalidate>' in READING_JS
    assert "thr||500" not in READING_JS
    assert "parsePositiveInt" in READING_JS
    assert "setReadingBtnBusy" in READING_JS
    assert "fmtReadingCountdown" in READING_JS
    assert "function setBtnBusy" not in READING_JS
    assert "function fmtCountdown" not in READING_JS

    # WCAG 2.2 SC 2.5.8 target size on .bucket-logs-link (desktop 24px)
    logs_link_match = re.search(r"\.bucket-logs-link\s*\{([^}]*)\}", READING_CSS)
    assert logs_link_match, "Missing .bucket-logs-link CSS rule"
    logs_link_rule = logs_link_match.group(1)
    assert "min-height: 24px" in logs_link_rule
    assert "display: inline-flex" in logs_link_rule
    assert "align-items: center" in logs_link_rule

    # Shared escaper delegation
    assert "window.litEsc" in READING_JS


def test_reading_and_queue_inline_scripts_pass_node_check(client, tmp_path):
    """All inline <script> blocks in GET /reading (and GET /queue which embeds READING_JS) pass node --check."""
    for route in ("/reading", "/queue"):
        resp = client.get(route)
        assert resp.status_code == 200
        scripts = _extract_inline_scripts(resp.text)
        assert scripts, f"Expected inline scripts on {route}"
        for idx, body in enumerate(scripts):
            script_file = tmp_path / f"{route.strip('/')}_{idx}.js"
            script_file.write_text(body, encoding="utf-8")
            chk = subprocess.run(
                ["node", "--check", str(script_file)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert (
                chk.returncode == 0
            ), f"node --check failed on {route} script #{idx}:\n{chk.stderr}"


def test_reading_js_behavioral_vm_suite():
    """Node.js VM tests for validation, empty-guard, busy locks, filtering, ETA, logs links, and honest error/retry."""
    harness = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const readingJs = fs.readFileSync(process.argv[2], 'utf8');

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

class FakeElement {
  constructor(tag, id) {
    this.tagName = String(tag || 'DIV').toUpperCase();
    this.id = id || '';
    this.className = '';
    this.classList = new FakeClassList();
    this.dataset = {};
    this.attributes = {};
    this.hidden = false;
    this.disabled = false;
    this.checked = false;
    this.value = '';
    this.textContent = '';
    this._innerHTML = '';
    this.listeners = {};
    this.isConnected = true;
    this.focusedCount = 0;
    this._childrenBySelector = {};
  }
  get innerHTML() { return this._innerHTML; }
  set innerHTML(v) {
    this._innerHTML = String(v ?? '');
    this._childrenBySelector = {};
    // Create synthetic interactive buttons when rendered inside bucket-list so tests can click them
    if (this.id === 'bucket-list') {
      if (this._innerHTML.includes('id="btn-reading-retry"')) {
        const b = new FakeElement('BUTTON', 'btn-reading-retry');
        b.textContent = 'Retry';
        this._childrenBySelector['#btn-reading-retry'] = b;
        elements['btn-reading-retry'] = b;
      } else {
        delete elements['btn-reading-retry'];
      }
      if (this._innerHTML.includes('id="btn-reading-clear-filter"')) {
        const b = new FakeElement('BUTTON', 'btn-reading-clear-filter');
        b.textContent = 'Clear filter';
        this._childrenBySelector['#btn-reading-clear-filter'] = b;
        elements['btn-reading-clear-filter'] = b;
      } else {
        delete elements['btn-reading-clear-filter'];
      }
    }
  }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null; }
  removeAttribute(k) { delete this.attributes[k]; }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  dispatchEvent(ev) {
    for (const fn of (this.listeners[ev.type] || [])) fn(ev);
  }
  click() {
    if (this.disabled) return;
    this.dispatchEvent({ type: 'click', target: this, currentTarget: this, preventDefault() {} });
  }
  focus() {
    this.focusedCount += 1;
    doc.activeElement = this;
  }
  contains(node) { return node === this; }
  querySelector(sel) {
    if (this._childrenBySelector[sel]) return this._childrenBySelector[sel];
    if (sel === '.reading-error-banner' && this._innerHTML.includes('reading-error-banner')) {
      return { className: 'reading-error-banner' };
    }
    return null;
  }
  querySelectorAll() { return []; }
}

const elements = {};
function reg(tag, id, init) {
  const el = new FakeElement(tag, id);
  if (init) Object.assign(el, init);
  elements[id] = el;
  return el;
}

const pageHost = reg('MAIN', 'main-reading');
const btnPoll = reg('BUTTON', 'btn-poll', { textContent: 'Sync Hoshi' });
const btnLogAll = reg('BUTTON', 'btn-log-all', { textContent: 'Log all pending (0)', disabled: true });
const btnRefresh = reg('BUTTON', 'btn-refresh', { textContent: 'Refresh' });
const readingMsg = reg('DIV', 'reading-msg');
const readingSummary = reg('DIV', 'reading-summary');
const readingSearch = reg('INPUT', 'reading-search', { value: '' });
const readingPendingOnly = reg('BUTTON', 'reading-pending-only', { textContent: 'Pending only' });
readingPendingOnly.setAttribute('aria-pressed', 'false');
const readingFilterCount = reg('SPAN', 'reading-filter-count');
const bucketList = reg('DIV', 'bucket-list');
bucketList.setAttribute('aria-busy', 'true');
const btnModeManual = new FakeElement('BUTTON', '');
btnModeManual.textContent = 'Manual only';
btnModeManual.dataset.mode = 'pending';
btnModeManual.setAttribute('aria-pressed', 'false');
btnModeManual.closest = (sel) => sel === '[data-mode]' ? btnModeManual : null;
const btnModeAuto = new FakeElement('BUTTON', '');
btnModeAuto.textContent = 'Auto after min';
btnModeAuto.dataset.mode = 'auto';
btnModeAuto.setAttribute('aria-pressed', 'false');
btnModeAuto.closest = (sel) => sel === '[data-mode]' ? btnModeAuto : null;
const prefMode = reg('DIV', 'pref-mode');
prefMode.querySelectorAll = (sel) => sel === '[data-mode]' ? [btnModeManual, btnModeAuto] : [];
const prefThreshold = reg('INPUT', 'pref-threshold', { value: '500' });
const prefIdle = reg('INPUT', 'pref-idle', { value: '30' });
const btnSavePrefs = reg('BUTTON', 'btn-save-prefs', { textContent: 'Save' });
const prefsErr = reg('DIV', 'reading-prefs-err', { hidden: true });
const prefDailyEnabled = reg('INPUT', 'pref-daily-enabled', { checked: false });
const prefDailyHour = reg('SELECT', 'pref-daily-hour', { value: '4' });
const btnSaveDaily = reg('BUTTON', 'btn-save-daily', { textContent: 'Save daily dump' });
const dailyMeta = reg('SPAN', 'pref-daily-meta');
const dailyErr = reg('DIV', 'reading-daily-err', { hidden: true });

const docListeners = {};
const doc = {
  activeElement: null,
  getElementById(id) { return elements[id] || null; },
  querySelector(sel) {
    if (sel === '.page-reading') return pageHost;
    return null;
  },
  querySelectorAll() { return []; },
  addEventListener(type, fn) {
    if (!docListeners[type]) docListeners[type] = [];
    docListeners[type].push(fn);
  },
};

const fetchCalls = [];
let fetchHandler = async (url, opts) => ({
  ok: true,
  status: 200,
  async json() { return { buckets: [], total_not_on_tadoku_chars: 0 }; },
});

const pendingTimers = [];
let nextTimerId = 1;
let navBadgeRefreshCalls = 0;
const ctx = vm.createContext({
  console,
  Date,
  Math,
  Number,
  String,
  Boolean,
  Array,
  Object,
  Set,
  Map,
  RegExp,
  JSON,
  Error,
  Promise,
  encodeURIComponent,
  parseInt,
  parseFloat,
  isNaN,
  document: doc,
  window: {},
  refreshNavInboxBadge: () => { navBadgeRefreshCalls += 1; },
  fetch: async (url, opts) => {
    fetchCalls.push({ url, opts: opts || {} });
    return fetchHandler(url, opts || {});
  },
  setTimeout: (fn, ms) => {
    const id = nextTimerId++;
    pendingTimers.push({ id, fn, ms, cleared: false });
    return id;
  },
  clearTimeout: (id) => {
    const t = pendingTimers.find(x => x.id === id);
    if (t) t.cleared = true;
  },
  setInterval: () => 999,
  clearInterval: () => {},
});
ctx.window = ctx;

// 1. Test esc() delegation to window.litEsc and fallback
vm.runInContext(readingJs, ctx);
assert.equal(ctx.esc(`<a href="x" title='y'>&</a>`), '&lt;a href=&quot;x&quot; title=&#39;y&#39;&gt;&amp;&lt;/a&gt;');
ctx.window.litEsc = (v) => 'LIT:' + String(v);
assert.equal(ctx.esc('<b>hi</b>'), 'LIT:<b>hi</b>');
delete ctx.window.litEsc;

// 2. Test ETA formatting, countdown formatting & speed extraction
assert.equal(ctx.fmtReadingCountdown(90), '1m 30s');
assert.equal(ctx.fmtReadingCountdown(0), 'now');
assert.equal(ctx.fmtEta(25000, 10000), '~2.5 h left');
assert.equal(ctx.fmtEta(5000, 10000), '~30m left');
assert.equal(ctx.fmtEta(9950, 10000), '~1.0 h left');
assert.equal(ctx.fmtEta(50, 10000), '~1m left');
assert.equal(ctx.fmtEta(0, 10000), null);
assert.equal(ctx.fmtEta(-100, 10000), null);
assert.equal(ctx.fmtEta(5000, 0), null);
assert.equal(ctx.fmtEta(5000, -500), null);
assert.equal(ctx.fmtEta(null, 10000), null);
assert.equal(ctx.bucketSpeedCph({ chars_per_hour: 12000 }), 12000);
assert.equal(ctx.bucketSpeedCph({ speed_cph: 9500 }), 9500);
assert.equal(ctx.bucketSpeedCph({ total_chars_per_hour: 8000 }), 8000);
assert.equal(ctx.bucketSpeedCph({ pending_chars: 1000, pending_seconds: 360 }), 10000);
assert.equal(ctx.bucketSpeedCph({ pending_chars: 1000, pending_seconds: 0 }), null);

// 3. Test View logs href builder
assert.equal(ctx.bucketLogsHref({ title: '魔女の宅急便', series_key: 'book:kiki' }), '/logs?series_key=book%3Akiki');
assert.equal(ctx.bucketLogsHref({ title: '魔女の宅急便', series_key: '' }), '/logs?q=%E9%AD%94%E5%A5%B3%E3%81%AE%E5%AE%85%E6%80%A5%E4%BE%BF');
assert.equal(ctx.bucketLogsHref({ title: 'My Book' }), '/logs?q=My%20Book');

async function runAsyncTests() {
  // 4. Honest loading skeleton & error banner + working Retry button
  let attempt = 0;
  const sampleDash = {
    log_mode: 'manual',
    min_submit_characters: 500,
    auto_submit_idle_minutes: 30,
    total_not_on_tadoku_chars: 12450,
    total_tadoku_pushed_chars: 40000,
    total_progress_chars: 52450,
    buckets: [
      {
        id: 1,
        title: '魔女の宅急便',
        series_key: 'book:kiki',
        pending_chars: 12450,
        not_on_tadoku_chars: 12450,
        tadoku_pushed_chars: 10000,
        position_chars: 25000,
        book_total_chars: 50000,
        chars_per_hour: 10000,
        pending_seconds: 3600,
        total_logged_chars: 10000,
        total_logged_seconds: 3600,
        sessions: [{ date_key: '2026-12-10', chars: 12450, seconds: 3600, notes: 'ch 3' }],
        logs: [{ date_key: '2026-12-09', chars: 10000, tadoku_status: 'pushed', tadoku_score_estimate: 25, notes: '' }],
      },
      {
        id: 2,
        title: 'Zero Pending Novel',
        series_key: '',
        pending_chars: 0,
        not_on_tadoku_chars: 0,
        tadoku_pushed_chars: 30000,
        position_chars: 30000,
        book_total_chars: 35000,
        speed_cph: 10000,
        sessions: [],
        logs: [],
      },
    ],
  };

  fetchHandler = async (url) => {
    if (url === '/api/hoshi/daily-settings') {
      return { ok: true, status: 200, async json() { return { auto_log_at_time_enabled: false, auto_log_at_hour: 4, timezone: 'UTC' }; } };
    }
    if (url === '/api/hoshi/reading') {
      attempt += 1;
      if (attempt === 1) {
        return { ok: false, status: 503, async json() { return {}; } };
      }
      return { ok: true, status: 200, async json() { return sampleDash; } };
    }
    return { ok: true, status: 200, async json() { return { ok: true }; } };
  };

  // Trigger bindReadingPanel (fires initial loadReading which fails with 503)
  ctx.bindReadingPanel();
  await new Promise(r => setImmediate(r));

  assert.equal(bucketList.getAttribute('aria-busy'), 'false');
  assert.ok(bucketList.innerHTML.includes('reading-error-banner'), 'Error banner must render on failure');
  assert.ok(bucketList.innerHTML.includes('role="alert"'), 'Error banner must have role=alert');
  assert.ok(bucketList.innerHTML.includes('HTTP 503'), 'Error detail should surface HTTP 503');
  const retryBtn = doc.getElementById('btn-reading-retry');
  assert.ok(retryBtn, 'Retry button must be present');

  // Click Retry -> succeeds and renders books, ETA, View logs, session-table-wrap, and no boilerplate
  retryBtn.click();
  // Immediately enters loading skeleton state with aria-busy=true
  assert.equal(bucketList.getAttribute('aria-busy'), 'true');
  assert.ok(bucketList.innerHTML.includes('reading-skeleton'), 'Retry should show loading skeleton while in flight');
  await new Promise(r => setImmediate(r));

  assert.equal(bucketList.getAttribute('aria-busy'), 'false');
  assert.ok(bucketList.innerHTML.includes('魔女の宅急便'));
  assert.ok(bucketList.innerHTML.includes('Zero Pending Novel'));
  assert.ok(bucketList.innerHTML.includes('~2.5 h left'), 'Book 1 ETA (~2.5 h left) should render');
  assert.ok(bucketList.innerHTML.includes('~30m left'), 'Book 2 ETA (~30m left) should render');
  assert.ok(bucketList.innerHTML.includes('/logs?series_key=book%3Akiki'), 'Book 1 should link by series_key');
  assert.ok(bucketList.innerHTML.includes('/logs?q=Zero%20Pending%20Novel'), 'Book 2 should link by title query');
  assert.ok(bucketList.innerHTML.includes('View logs →'));
  assert.ok(bucketList.innerHTML.includes('<div class="session-table-wrap">'));
  assert.ok(!bucketList.innerHTML.includes('Discard clears bad pending spikes'), 'Per-card boilerplate must be removed');

  // 5. #btn-log-all live pending count & empty-guard
  assert.equal(btnLogAll.disabled, false);
  assert.equal(btnLogAll.getAttribute('aria-disabled'), 'false');
  assert.equal(btnLogAll.textContent, 'Log all pending (12,450 chars)');

  ctx.paintSummary({ total_not_on_tadoku_chars: 0, buckets: [] });
  assert.equal(btnLogAll.disabled, true);
  assert.equal(btnLogAll.getAttribute('aria-disabled'), 'true');
  assert.equal(btnLogAll.textContent, 'Log all pending (0)');
  const callsBeforeZeroClick = fetchCalls.length;
  await ctx.logAllToTadoku();
  assert.equal(fetchCalls.length, callsBeforeZeroClick, 'logAllToTadoku must be a no-op when total pending == 0');

  // Restore non-zero pending state for busy lock test later
  ctx.paintSummary(sampleDash);
  assert.equal(btnLogAll.disabled, false);
  assert.equal(btnLogAll.textContent, 'Log all pending (12,450 chars)');

  // 6. Search + Pending-only filtering + Escape + Clear filter
  readingPendingOnly.click();
  assert.equal(readingPendingOnly.getAttribute('aria-pressed'), 'true');
  assert.ok(bucketList.innerHTML.includes('魔女の宅急便'));
  assert.ok(!bucketList.innerHTML.includes('Zero Pending Novel'), 'Pending only must hide 0-pending books');
  assert.equal(readingFilterCount.textContent, 'Showing 1 of 2');

  // Search for non-matching query -> empty-filter state with Clear filter button
  readingSearch.value = 'NoSuchBookTitle';
  readingSearch.dispatchEvent({ type: 'input', target: readingSearch });
  // Run debounced timer
  for (const t of pendingTimers.slice()) {
    if (!t.cleared && t.ms === 120) { t.cleared = true; t.fn(); }
  }
  assert.ok(bucketList.innerHTML.includes('No books match the current filter.'));
  const clearFilterBtn = doc.getElementById('btn-reading-clear-filter');
  assert.ok(clearFilterBtn, 'Clear filter button must render when nothing matches');

  // Click Clear filter -> resets both search and pending-only
  clearFilterBtn.click();
  assert.equal(readingSearch.value, '');
  assert.equal(readingPendingOnly.getAttribute('aria-pressed'), 'false');
  assert.ok(bucketList.innerHTML.includes('魔女の宅急便'));
  assert.ok(bucketList.innerHTML.includes('Zero Pending Novel'));
  assert.equal(readingFilterCount.textContent, '');

  // Search matching one book, then Escape clears immediately
  readingSearch.value = 'zero pending';
  readingSearch.dispatchEvent({ type: 'input', target: readingSearch });
  for (const t of pendingTimers.slice()) {
    if (!t.cleared && t.ms === 120) { t.cleared = true; t.fn(); }
  }
  assert.ok(!bucketList.innerHTML.includes('魔女の宅急便'));
  assert.ok(bucketList.innerHTML.includes('Zero Pending Novel'));

  let escPrevented = false;
  readingSearch.dispatchEvent({ type: 'keydown', key: 'Escape', preventDefault() { escPrevented = true; } });
  assert.equal(escPrevented, true);
  assert.equal(readingSearch.value, '');
  assert.ok(bucketList.innerHTML.includes('魔女の宅急便'));
  assert.ok(bucketList.innerHTML.includes('Zero Pending Novel'));

  // 7. min_submit_characters explicit validation (rejects 0 / negative / empty / float / alpha without falling back to 500)
  for (const badVal of ['0', '-50', '', 'abc', '12.5']) {
    const before = fetchCalls.length;
    prefThreshold.value = badVal;
    prefIdle.value = '30';
    btnSavePrefs.click();
    assert.equal(fetchCalls.length, before, `Invalid min_submit_characters=${JSON.stringify(badVal)} must NOT call fetch`);
    assert.equal(prefsErr.hidden, false, `Inline error must be visible for ${JSON.stringify(badVal)}`);
    assert.ok(prefsErr.textContent.length > 0);
  }

  // Valid min_submit_characters -> PATCH with exact integer + busy submit lock prevents double submit
  let resolvePrefsFetch;
  fetchHandler = async (url, opts) => {
    if (url === '/api/hoshi/settings') {
      return new Promise(res => {
        resolvePrefsFetch = () => res({ ok: true, status: 200, async json() { return { ok: true, min_submit_characters: 750 }; } });
      });
    }
    return { ok: true, status: 200, async json() { return sampleDash; } };
  };
  prefThreshold.value = '750';
  prefIdle.value = '15';
  const beforeValid = fetchCalls.length;
  btnSavePrefs.click();
  // Immediately busy
  assert.equal(btnSavePrefs.disabled, true);
  assert.equal(btnSavePrefs.getAttribute('aria-busy'), 'true');
  assert.equal(btnSavePrefs.textContent, 'Saving…');
  assert.equal(prefsErr.hidden, true);
  // Second click / direct call while in flight is ignored
  ctx.handleSavePrefsClick();
  assert.equal(fetchCalls.filter(c => c.url === '/api/hoshi/settings').length, 1, 'Duplicate PATCH must be blocked');
  const sentBody = JSON.parse(fetchCalls[beforeValid].opts.body);
  assert.deepEqual(sentBody, { min_submit_characters: 750, auto_submit_idle_minutes: 15 });
  resolvePrefsFetch();
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.equal(btnSavePrefs.disabled, false);
  assert.equal(btnSavePrefs.getAttribute('aria-busy'), null);
  assert.equal(btnSavePrefs.textContent, 'Save');

  // 7b. Clicking #pref-mode button locks mode buttons with aria-busy="true" WITHOUT hijacking #btn-save-prefs
  let resolveModePatch;
  fetchHandler = async (url, opts) => {
    if (url === '/api/hoshi/settings') {
      return new Promise(res => {
        resolveModePatch = () => res({ ok: true, status: 200, async json() { return { ok: true, log_mode: 'auto' }; } });
      });
    }
    return { ok: true, status: 200, async json() { return { ...sampleDash, log_mode: 'auto' }; } };
  };
  const settingsCallsBeforeMode = fetchCalls.filter(c => c.url === '/api/hoshi/settings').length;
  prefMode.dispatchEvent({ type: 'click', target: btnModeAuto, currentTarget: prefMode, preventDefault() {} });
  // Clicked mode button is busy+disabled, sibling mode button is disabled, #btn-save-prefs stays untouched!
  assert.equal(btnModeAuto.disabled, true);
  assert.equal(btnModeAuto.getAttribute('aria-busy'), 'true');
  assert.equal(btnModeAuto.textContent, 'Auto after min');
  assert.equal(btnModeManual.disabled, true);
  assert.equal(btnModeManual.getAttribute('aria-busy'), null);
  assert.equal(btnSavePrefs.disabled, false, '#btn-save-prefs must NOT be disabled when toggling #pref-mode');
  assert.equal(btnSavePrefs.getAttribute('aria-busy'), null, '#btn-save-prefs must NOT get aria-busy on mode toggle');
  assert.equal(btnSavePrefs.textContent, 'Save', '#btn-save-prefs must NEVER turn into "Saving…" on mode toggle');
  // Sibling click while in flight is ignored
  prefMode.dispatchEvent({ type: 'click', target: btnModeManual, currentTarget: prefMode, preventDefault() {} });
  assert.equal(fetchCalls.filter(c => c.url === '/api/hoshi/settings').length, settingsCallsBeforeMode + 1);
  const modeBody = JSON.parse(fetchCalls.filter(c => c.url === '/api/hoshi/settings').slice(-1)[0].opts.body);
  assert.deepEqual(modeBody, { log_mode: 'auto' });
  resolveModePatch();
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.equal(btnModeAuto.disabled, false);
  assert.equal(btnModeAuto.getAttribute('aria-busy'), null);
  assert.equal(btnModeAuto.getAttribute('aria-pressed'), 'true');
  assert.equal(btnModeManual.disabled, false);
  assert.equal(btnModeManual.getAttribute('aria-pressed'), 'false');
  assert.equal(btnSavePrefs.textContent, 'Save');

  // Mode toggle error restores both mode buttons cleanly without touching #btn-save-prefs
  let resolveModeErr;
  fetchHandler = async (url) => {
    if (url === '/api/hoshi/settings') {
      return new Promise(res => {
        resolveModeErr = () => res({ ok: false, status: 500, async json() { return { detail: 'mode save err' }; } });
      });
    }
    return { ok: true, status: 200, async json() { return sampleDash; } };
  };
  prefMode.dispatchEvent({ type: 'click', target: btnModeManual, currentTarget: prefMode, preventDefault() {} });
  assert.equal(btnModeManual.disabled, true);
  assert.equal(btnModeManual.getAttribute('aria-busy'), 'true');
  assert.equal(btnModeAuto.disabled, true);
  assert.equal(btnSavePrefs.textContent, 'Save');
  resolveModeErr();
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.equal(btnModeManual.disabled, false);
  assert.equal(btnModeManual.getAttribute('aria-busy'), null);
  assert.equal(btnModeAuto.disabled, false);
  assert.equal(btnSavePrefs.textContent, 'Save');

  // 8. Busy lock on #btn-save-daily and #btn-log-all and per-book submit button
  let resolveDaily;
  fetchHandler = async (url) => {
    if (url === '/api/hoshi/daily-settings') {
      return new Promise(res => {
        resolveDaily = () => res({ ok: true, status: 200, async json() { return { auto_log_at_time_enabled: true, auto_log_at_hour: 22, timezone: 'UTC' }; } });
      });
    }
    return { ok: true, status: 200, async json() { return sampleDash; } };
  };
  prefDailyEnabled.checked = true;
  prefDailyHour.value = '22';
  const dailyPromise = ctx.saveDailySettings();
  assert.equal(btnSaveDaily.disabled, true);
  assert.equal(btnSaveDaily.getAttribute('aria-busy'), 'true');
  assert.equal(btnSaveDaily.textContent, 'Saving…');
  await ctx.saveDailySettings(); // blocked while in flight
  assert.equal(fetchCalls.filter(c => c.url === '/api/hoshi/daily-settings' && c.opts.method === 'PATCH').length, 1);
  resolveDaily();
  await dailyPromise;
  assert.equal(btnSaveDaily.disabled, false);
  assert.equal(btnSaveDaily.textContent, 'Save daily dump');
  assert.ok(readingMsg.textContent.includes('10:00 PM'), 'Daily save feedback should format 12h time');

  // #btn-log-all: 1st click arms, 2nd click enters busy Logging… and then disables at (0)
  let resolveLogAll;
  fetchHandler = async (url) => {
    if (url === '/api/hoshi/log-all-to-tadoku') {
      return new Promise(res => {
        resolveLogAll = () => res({ ok: true, status: 200, async json() { return { ok: true, chars_logged: 12450, books: 1 }; } });
      });
    }
    if (url === '/api/hoshi/reading') {
      return { ok: true, status: 200, async json() { return { ...sampleDash, total_not_on_tadoku_chars: 0, buckets: [] }; } };
    }
    return { ok: true, status: 200, async json() { return { ok: true }; } };
  };
  await ctx.logAllToTadoku(); // arm
  assert.equal(btnLogAll.dataset.armed, '1');
  const badgeBeforeLogAll = navBadgeRefreshCalls;
  const logAllPromise = ctx.logAllToTadoku(); // confirm
  assert.equal(btnLogAll.disabled, true);
  assert.equal(btnLogAll.getAttribute('aria-busy'), 'true');
  assert.equal(btnLogAll.textContent, 'Logging…');
  await ctx.logAllToTadoku(); // blocked while in flight
  assert.equal(fetchCalls.filter(c => c.url === '/api/hoshi/log-all-to-tadoku').length, 1);
  resolveLogAll();
  await logAllPromise;
  assert.equal(btnLogAll.disabled, true, '#btn-log-all must stay disabled after pending drops to 0');
  assert.equal(btnLogAll.textContent, 'Log all pending (0)');
  assert.equal(btnLogAll.getAttribute('aria-busy'), null);
  assert.equal(navBadgeRefreshCalls, badgeBeforeLogAll + 1, 'logAllToTadoku must call window.refreshNavInboxBadge()');

  // Per-book submit button busy lock + Inbox badge refresh
  let resolveBookLog;
  fetchHandler = async (url) => {
    if (url === '/api/hoshi/buckets/1/log-to-tadoku') {
      return new Promise(res => {
        resolveBookLog = () => res({ ok: true, status: 200, async json() { return { ok: true, chars_logged: 500, failed: 0 }; } });
      });
    }
    return { ok: true, status: 200, async json() { return sampleDash; } };
  };
  const bookBtn = new FakeElement('BUTTON', 'book-1-log');
  bookBtn.textContent = 'Log to Tadoku · 500 chars';
  const badgeBeforeBookLog = navBadgeRefreshCalls;
  const bookLogPromise = ctx.logToTadoku(1, bookBtn);
  assert.equal(bookBtn.disabled, true);
  assert.equal(bookBtn.getAttribute('aria-busy'), 'true');
  assert.equal(bookBtn.textContent, 'Logging…');
  await ctx.logToTadoku(1, bookBtn); // duplicate prevented
  assert.equal(fetchCalls.filter(c => c.url === '/api/hoshi/buckets/1/log-to-tadoku').length, 1);
  resolveBookLog();
  await bookLogPromise;
  assert.equal(bookBtn.disabled, false);
  assert.equal(bookBtn.getAttribute('aria-busy'), null);
  assert.equal(bookBtn.textContent, 'Log to Tadoku · 500 chars');
  assert.equal(navBadgeRefreshCalls, badgeBeforeBookLog + 1, 'logToTadoku must call window.refreshNavInboxBadge()');

  // 9. Per-book logLocally busy lock + Inbox badge refresh & saveBookSettings validation + busy lock
  let resolveLocal;
  fetchHandler = async (url) => {
    if (url === '/api/hoshi/buckets/1/submit') {
      return new Promise(res => {
        resolveLocal = () => res({ ok: true, status: 200, async json() { return { ok: true, amount: 500, log_id: 9 }; } });
      });
    }
    return { ok: true, status: 200, async json() { return sampleDash; } };
  };
  const localBtn = new FakeElement('BUTTON', 'book-1-local');
  localBtn.textContent = 'Log locally · 500';
  const badgeBeforeLocal = navBadgeRefreshCalls;
  const localPromise = ctx.logLocally(1, localBtn);
  assert.equal(localBtn.disabled, true);
  assert.equal(localBtn.getAttribute('aria-busy'), 'true');
  assert.equal(localBtn.textContent, 'Logging…');
  await ctx.logLocally(1, localBtn);
  assert.equal(fetchCalls.filter(c => c.url === '/api/hoshi/buckets/1/submit').length, 1);
  resolveLocal();
  await localPromise;
  assert.equal(localBtn.disabled, false);
  assert.equal(localBtn.textContent, 'Log locally · 500');
  assert.equal(navBadgeRefreshCalls, badgeBeforeLocal + 1, 'logLocally must call window.refreshNavInboxBadge()');

  const bookTitleIn = new FakeElement('INPUT');
  bookTitleIn.value = '   ';
  const bookMinIn = new FakeElement('INPUT');
  bookMinIn.value = '500';
  const bookSaveBtn = new FakeElement('BUTTON');
  bookSaveBtn.textContent = 'Save book';
  const bookErrEl = new FakeElement('DIV');
  bookErrEl.hidden = true;
  const fakeForm = {
    querySelector(sel) {
      if (sel === 'input[name="title"]') return bookTitleIn;
      if (sel === 'input[name="min_submit_characters"]') return bookMinIn;
      if (sel === 'button[type="submit"]') return bookSaveBtn;
      if (sel === '.book-edit-err') return bookErrEl;
      return null;
    },
  };
  // Whitespace-only title must be rejected with inline error, aria-invalid="true", focus, and zero fetch
  const beforeBlankTitle = fetchCalls.length;
  const prevTitleFocus = bookTitleIn.focusedCount;
  await ctx.saveBookSettings(1, fakeForm);
  assert.equal(fetchCalls.length, beforeBlankTitle, 'Whitespace-only title must NOT send PATCH fetch');
  assert.equal(bookErrEl.hidden, false, 'Inline .book-edit-err must be visible for whitespace-only title');
  assert.equal(bookErrEl.textContent, 'Book title cannot be blank');
  assert.equal(bookTitleIn.getAttribute('aria-invalid'), 'true', 'titleInput must set aria-invalid="true"');
  assert.equal(bookTitleIn.focusedCount, prevTitleFocus + 1, 'titleInput must be focused on blank-title error');
  assert.equal(doc.activeElement, bookTitleIn);
  assert.ok(!readingMsg.textContent.includes('Book settings saved'), 'Must never report Book settings saved on blank title');
  assert.equal(readingMsg.textContent, 'Book title cannot be blank');

  // Typing into titleInput clears aria-invalid and hides inline error
  bookTitleIn.value = 'Renamed Book';
  bookTitleIn.dispatchEvent({ type: 'input', target: bookTitleIn });
  assert.equal(bookTitleIn.getAttribute('aria-invalid'), null, 'input event must clear aria-invalid');
  assert.equal(bookErrEl.hidden, true, 'input event must clear inline error');

  bookMinIn.value = '0';
  const beforeBookInvalid = fetchCalls.length;
  await ctx.saveBookSettings(1, fakeForm);
  assert.equal(fetchCalls.length, beforeBookInvalid, 'Per-book min_submit=0 must be rejected without fetch');
  assert.equal(bookErrEl.hidden, false);

  let resolveBookPatch;
  fetchHandler = async (url) => {
    if (url === '/api/hoshi/buckets/1') {
      return new Promise(res => {
        resolveBookPatch = () => res({ ok: true, status: 200, async json() { return { ok: true }; } });
      });
    }
    return { ok: true, status: 200, async json() { return sampleDash; } };
  };
  bookMinIn.value = '1200';
  const bookSavePromise = ctx.saveBookSettings(1, fakeForm);
  assert.equal(bookSaveBtn.disabled, true);
  assert.equal(bookSaveBtn.getAttribute('aria-busy'), 'true');
  assert.equal(bookSaveBtn.textContent, 'Saving…');
  assert.equal(bookErrEl.hidden, true);
  resolveBookPatch();
  await bookSavePromise;
  assert.equal(bookSaveBtn.disabled, false);
  assert.equal(bookSaveBtn.textContent, 'Save book');

  // 10. Armed destructive discard preserved & background-poll edit guard preserved
  const discBtn = new FakeElement('BUTTON', 'book-1-discard');
  discBtn.textContent = 'Discard pending';
  discBtn.dataset.chars = '500';
  const beforeArm = fetchCalls.length;
  await ctx.discardPending(1, discBtn);
  assert.equal(fetchCalls.length, beforeArm, '1st discard click only arms button');
  assert.equal(discBtn.dataset.armed, '1');
  assert.ok(discBtn.classList.contains('is-armed'));

  // Background poll must skip while armed element is active inside host
  const origQuerySelector = pageHost.querySelector.bind(pageHost);
  pageHost.querySelector = (sel) => sel.includes('.is-armed') ? discBtn : origQuerySelector(sel);
  const beforeBgPoll = fetchCalls.length;
  await ctx.loadReading({ background: true });
  assert.equal(fetchCalls.length, beforeBgPoll, 'Background poll must skip while armed discard is active');
  pageHost.querySelector = origQuerySelector;

  fetchHandler = async (url) => {
    if (url === '/api/hoshi/buckets/1/discard') {
      return { ok: true, status: 200, async json() { return { ok: true }; } };
    }
    return { ok: true, status: 200, async json() { return sampleDash; } };
  };
  const badgeBeforeDiscard = navBadgeRefreshCalls;
  await ctx.discardPending(1, discBtn);
  assert.equal(fetchCalls.filter(c => c.url === '/api/hoshi/buckets/1/discard').length, 1);
  assert.equal(navBadgeRefreshCalls, badgeBeforeDiscard + 1, 'discardPending must call window.refreshNavInboxBadge()');

  console.log('ALL_OK');
}

runAsyncTests().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
    with tempfile.NamedTemporaryFile(
        "w", suffix=".js", delete=False, encoding="utf-8"
    ) as rf:
        rf.write(READING_JS)
        reading_path = Path(rf.name)
    with tempfile.NamedTemporaryFile(
        "w", suffix=".js", delete=False, encoding="utf-8"
    ) as hf:
        hf.write(harness)
        harness_path = Path(hf.name)
    try:
        res = subprocess.run(
            ["node", str(harness_path), str(reading_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert (
            res.returncode == 0
        ), f"Node VM behavioral test failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        assert res.stdout.strip() == "ALL_OK"
    finally:
        reading_path.unlink(missing_ok=True)
        harness_path.unlink(missing_ok=True)
