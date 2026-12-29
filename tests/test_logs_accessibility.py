"""WCAG accessibility tests for /logs: sortable header buttons, mobile sort control, and Duplicates drawer focus trap."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.db.models import LogEntry
from app.db.session import get_engine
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
    """trapDrawerTab delegates cleanly to window.litTrapFocus without duplicating focusable scanning."""
    start = LOGS_JS.index("function trapDrawerTab(ev, container){")
    end = LOGS_JS.index("document.addEventListener('keydown'", start)
    helper_js = LOGS_JS[start:end]

    assert "window.litTrapFocus(container, ev)" in helper_js
    assert "FOCUSABLE_SELECTOR" not in helper_js
    assert "querySelectorAll" not in helper_js
    assert "offsetParent" not in helper_js
    assert "getComputedStyle" not in helper_js

    shell_js_path = Path(__file__).resolve().parent.parent / "app" / "web" / "static" / "shell.js"
    shell_js_code = shell_js_path.read_text(encoding="utf-8")

    script = (
        helper_js
        + r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');

// 1. Delegates directly to window.litTrapFocus(container, ev) on Tab
let delegated = null;
global.window = {
  litTrapFocus(c, e) {
    delegated = { c, e };
  },
};
const container = { id: 'dup-body' };
const tabEv = { key: 'Tab', shiftKey: false, preventDefault() {} };
trapDrawerTab(tabEv, container);
assert.ok(delegated, 'expected delegation to window.litTrapFocus');
assert.equal(delegated.c, container);
assert.equal(delegated.e, tabEv);

// 2. Ignores non-Tab keys and null container without calling litTrapFocus
delegated = null;
trapDrawerTab({ key: 'Enter' }, container);
assert.equal(delegated, null);
trapDrawerTab(tabEv, null);
assert.equal(delegated, null);

// 3. No-ops safely if window.litTrapFocus is unavailable
global.window = {};
assert.doesNotThrow(() => trapDrawerTab(tabEv, container));

// 4. End-to-end integration with real shell.js window.litTrapFocus
function makeBtn(name, { disabled = false, display = 'block', visibility = 'visible' } = {}) {
  return {
    name,
    disabled,
    _style: { display, visibility },
    hasAttribute(attr) { return attr === 'disabled' && this.disabled; },
    getAttribute() { return null; },
    closest() { return null; },
    getClientRects() { return this._style.display === 'none' ? [] : [{ width: 40, height: 24 }]; },
    focus() { global.document.activeElement = this; },
  };
}
global.getComputedStyle = (el) => el._style || { display: 'block', visibility: 'visible' };
const first = makeBtn('close');
const disabledBtn = makeBtn('disabled', { disabled: true });
const hiddenBtn = makeBtn('hidden', { display: 'none' });
const last = makeBtn('merge');
const realContainer = {
  querySelectorAll() { return [first, disabledBtn, hiddenBtn, last]; },
  contains(el) { return el === first || el === last; },
};
global.document = { activeElement: last };
global.window = global;
vm.runInThisContext("""
        + json.dumps(shell_js_code)
        + r""");

let prevented = false;
trapDrawerTab({ key: 'Tab', shiftKey: false, preventDefault() { prevented = true; } }, realContainer);
assert.equal(prevented, true);
assert.equal(document.activeElement, first);

prevented = false;
trapDrawerTab({ key: 'Tab', shiftKey: true, preventDefault() { prevented = true; } }, realContainer);
assert.equal(prevented, true);
assert.equal(document.activeElement, last);
"""
    )

    res = subprocess.run(
        ["node", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"trapDrawerTab behavioral test failed:\n{res.stderr}"


def test_api_logs_server_side_multipage_sort_and_aggregate_headers(client):
    """GET /api/logs sorts across all pages with deterministic id tiebreaker and emits filtered total headers."""
    base = datetime(2026, 5, 1, 12, 0, 0, tzinfo=timezone.utc)
    with Session(get_engine()) as db:
        entries = [
            LogEntry(
                timestamp=base + timedelta(hours=1),
                content_type="anime",
                title="zeta Show",
                source="plex",
                source_ref="sort:1",
                amount=30.0,
                unit="minutes",
                language="ja",
                activity="listening",
                tadoku_mode="pending",
                tadoku_status="pending",
                tadoku_score_estimate=12.0,
            ),
            LogEntry(
                timestamp=base + timedelta(hours=2),
                content_type="book",
                title="Alpha Novel",
                source="hoshi",
                source_ref="sort:2",
                amount=50.0,
                unit="pages",
                language="ja",
                activity="reading",
                tadoku_mode="auto",
                tadoku_status="pushed",
                tadoku_score_estimate=50.0,
            ),
            LogEntry(
                timestamp=base + timedelta(hours=3),
                content_type="podcast",
                title="beta Cast",
                source="spotify",
                source_ref="sort:3",
                amount=30.0,  # ties with sort:1 on amount
                unit="minutes_high_density",
                language="ja",
                activity="listening",
                tadoku_mode="pending",
                tadoku_status="failed",
                tadoku_score_estimate=12.0,
            ),
            LogEntry(
                timestamp=base + timedelta(hours=4),
                content_type="manga",
                title="Gamma Comic",
                source="fushi",
                source_ref="sort:4",
                amount=100.0,
                unit="comic_pages",
                language="ja",
                activity="reading",
                tadoku_mode="pending",
                tadoku_status="ready",
                tadoku_score_estimate=20.0,
            ),
            LogEntry(
                timestamp=base + timedelta(hours=5),
                content_type="anime",
                title="delta Clip",
                source="mpv",
                source_ref="sort:5",
                amount=15.0,
                unit="minutes",
                language="ja",
                activity="listening",
                tadoku_mode="never",
                tadoku_status="skipped",
                tadoku_score_estimate=6.0,
            ),
        ]
        db.add_all(entries)
        db.commit()
        ids = {e.source_ref: e.id for e in entries}

    # Default sort remains timestamp DESC, id DESC
    r_def = client.get("/api/logs", params={"limit": 10})
    assert r_def.status_code == 200
    assert [row["source_ref"] for row in r_def.json()] == [
        "sort:5",
        "sort:4",
        "sort:3",
        "sort:2",
        "sort:1",
    ]
    assert r_def.headers["X-Total-Count"] == "5"
    assert float(r_def.headers["X-Total-Score"]) == 100.0
    # Minute-based rows only: 30 + 30 + 15 = 75 minutes (excludes pages/comic_pages)
    assert float(r_def.headers["X-Total-Minutes"]) == 75.0

    # Multi-page sort by amount DESC (with id DESC tiebreaker for amount=30.0)
    p1 = client.get("/api/logs", params={"sort_by": "amount", "sort_dir": "desc", "limit": 2, "offset": 0})
    p2 = client.get("/api/logs", params={"sort_by": "amount", "sort_dir": "desc", "limit": 2, "offset": 2})
    p3 = client.get("/api/logs", params={"sort_by": "amount", "sort_dir": "desc", "limit": 2, "offset": 4})
    assert p1.status_code == p2.status_code == p3.status_code == 200
    # Totals reflect ALL matching rows even on a 2-row page
    assert p1.headers["X-Total-Count"] == "5"
    assert float(p1.headers["X-Total-Score"]) == 100.0
    assert float(p1.headers["X-Total-Minutes"]) == 75.0
    all_desc = p1.json() + p2.json() + p3.json()
    assert [row["source_ref"] for row in all_desc] == [
        "sort:4",  # 100
        "sort:2",  # 50
        "sort:3",  # 30 (higher id)
        "sort:1",  # 30 (lower id)
        "sort:5",  # 15
    ]
    assert ids["sort:3"] > ids["sort:1"]

    # Multi-page sort by amount ASC (with id ASC tiebreaker for amount=30.0)
    a1 = client.get("/api/logs", params={"sort_by": "amount", "sort_dir": "asc", "limit": 3, "offset": 0})
    a2 = client.get("/api/logs", params={"sort_by": "amount", "sort_dir": "asc", "limit": 3, "offset": 3})
    assert [row["source_ref"] for row in (a1.json() + a2.json())] == [
        "sort:5",
        "sort:1",
        "sort:3",
        "sort:2",
        "sort:4",
    ]

    # Case-insensitive title ASC sort
    r_title = client.get("/api/logs", params={"sort_by": "title", "sort_dir": "asc", "limit": 10})
    assert [row["title"] for row in r_title.json()] == [
        "Alpha Novel",
        "beta Cast",
        "delta Clip",
        "Gamma Comic",
        "zeta Show",
    ]

    # Other whitelisted sort columns: content_type, tadoku_score_estimate, source, tadoku_status
    r_score = client.get("/api/logs", params={"sort_by": "tadoku_score_estimate", "sort_dir": "desc"})
    assert [row["source_ref"] for row in r_score.json()][0] == "sort:2"  # 50 pts

    r_src = client.get("/api/logs", params={"sort_by": "source", "sort_dir": "asc"})
    assert [row["source"] for row in r_src.json()] == ["fushi", "hoshi", "mpv", "plex", "spotify"]

    r_status = client.get("/api/logs", params={"sort_by": "tadoku_status", "sort_dir": "asc"})
    assert [row["tadoku_status"] for row in r_status.json()] == [
        "failed",
        "pending",
        "pushed",
        "ready",
        "skipped",
    ]

    r_ct = client.get("/api/logs", params={"sort_by": "content_type", "sort_dir": "asc"})
    assert [row["content_type"] for row in r_ct.json()][:2] == ["anime", "anime"]

    # Filtered totals reflect active filter (manga-only has 0 minutes, 20.0 score)
    r_manga = client.get("/api/logs", params={"content_type": "manga"})
    assert r_manga.headers["X-Total-Count"] == "1"
    assert float(r_manga.headers["X-Total-Score"]) == 20.0
    assert float(r_manga.headers["X-Total-Minutes"]) == 0.0

    # Unknown / unsafe sort_by falls back cleanly to default timestamp DESC
    r_bad = client.get("/api/logs", params={"sort_by": "DROP TABLE log_entries", "sort_dir": "desc"})
    assert r_bad.status_code == 200
    assert [row["source_ref"] for row in r_bad.json()] == [
        "sort:5",
        "sort:4",
        "sort:3",
        "sort:2",
        "sort:1",
    ]


def test_bulk_set_type_syncs_activity_and_recomputes_score(client):
    """POST /api/logs/bulk set_type syncs activity alongside content_type and recalculates score."""
    now = datetime(2026, 5, 2, 10, 0, 0, tzinfo=timezone.utc)
    with Session(get_engine()) as db:
        anime_log = LogEntry(
            timestamp=now,
            content_type="anime",
            title="Show One",
            source="plex",
            source_ref="bulk-act:1",
            amount=30.0,
            unit="minutes",
            language="ja",
            activity="listening",
            tadoku_mode="pending",
            tadoku_status="pending",
            tadoku_score_estimate=12.0,
        )
        book_log = LogEntry(
            timestamp=now + timedelta(minutes=10),
            content_type="book",
            title="Book One",
            source="manual",
            source_ref="bulk-act:2",
            amount=20.0,
            unit="pages",
            language="ja",
            activity="reading",
            tadoku_mode="pending",
            tadoku_status="pending",
            tadoku_score_estimate=20.0,
        )
        db.add_all([anime_log, book_log])
        db.commit()
        anime_id, book_id = anime_log.id, book_log.id

    # anime (listening, 30 min = 12.0 pts) -> study (study, 30 min = 15.0 pts)
    r1 = client.post(
        "/api/logs/bulk",
        json={"ids": [anime_id], "action": "set_type", "content_type": "study"},
    )
    assert r1.status_code == 200
    assert r1.json()["updated"] == 1
    row1 = client.get(f"/api/logs/{anime_id}").json()
    assert row1["content_type"] == "study"
    assert row1["activity"] == "study"
    assert row1["tadoku_score_estimate"] == 15.0

    # study -> manga syncs activity -> reading
    r2 = client.post(
        "/api/logs/bulk",
        json={"ids": [anime_id], "action": "set_type", "content_type": "manga"},
    )
    assert r2.status_code == 200
    row2 = client.get(f"/api/logs/{anime_id}").json()
    assert row2["content_type"] == "manga"
    assert row2["activity"] == "reading"

    # book (reading) -> podcast syncs activity -> listening
    r3 = client.post(
        "/api/logs/bulk",
        json={"ids": [book_id], "action": "set_type", "content_type": "podcast"},
    )
    assert r3.status_code == 200
    row3 = client.get(f"/api/logs/{book_id}").json()
    assert row3["content_type"] == "podcast"
    assert row3["activity"] == "listening"


def test_logs_page_html_hooks_sources_targets_and_drawer_semantics(client):
    """GET /logs includes all Explorer UI hooks, complete sources, dialog semantics, and WCAG 2.2 target sizes."""
    r = client.get("/logs")
    assert r.status_code == 200
    html = r.text

    # Progress stays hidden from topbar per AGENTS.md
    assert 'href="/progress"' not in html

    # Clear filters button, error banner, catalog datalist, edit form, pushed-delete dialog, duplicates tuning
    for hook in (
        'id="btn-clear-filters"',
        'id="logs-error-banner" class="logs-error-banner" role="alert" hidden',
        'id="logs-series-datalist"',
        'id="bulk-series-key" type="text" list="logs-series-datalist"',
        'id="ed-series" list="logs-series-datalist"',
        '<form id="edit-form"',
        'id="edit-body" role="dialog" aria-modal="true" aria-labelledby="edit-drawer-title"',
        'id="dup-body" role="dialog" aria-modal="true" aria-labelledby="dup-drawer-title"',
        '<dialog id="pushed-delete-dialog"',
        'aria-labelledby="pushed-delete-title"',
        'id="dup-window-hours"',
        'id="dup-cross-source-only"',
        'id="btn-dup-rescan"',
    ):
        assert hook in html, f"missing expected /logs hook: {hook}"

    # Complete source options in both HTML dropdown and JS SOURCES list
    for src in ("fushi", "spotify", "mpv"):
        assert f'<option value="{src}">{src}</option>' in html
        assert f"'{src}'" in LOGS_JS

    # Row-click hijack (tr.is-link) removed; explicit links & cross-filter badges remain
    assert "tr.is-link" not in LOGS_JS
    assert "openTadokuLog(" not in LOGS_JS
    assert "filter-chip-btn" in LOGS_JS
    assert "window.litEsc" in LOGS_JS

    # setBackgroundInert inerts #global-toast and sibling overlays
    assert "'#global-toast'" in LOGS_JS
    assert "'#edit-overlay'" in LOGS_JS
    assert "'#dup-overlay'" in LOGS_JS

    # WCAG 2.2 SC 2.5.8 target sizing: >= 24px desktop, var(--hit) on mobile/coarse
    actions_rule = re.search(r"table\.logs-table\s+\.col-actions\s+button\s*\{([^}]+)\}", LOGS_CSS)
    assert actions_rule, "Missing desktop target-size rule for row action buttons"
    assert "min-width: 24px;" in actions_rule.group(1)
    assert "min-height: 24px;" in actions_rule.group(1)

    chk_rule = re.search(
        r'table\.logs-table\s+td\.col-check\s+input\[type="checkbox"\],\s*'
        r'table\.logs-table\s+th\.col-check\s+input\[type="checkbox"\]\s*\{([^}]+)\}',
        LOGS_CSS,
    )
    assert chk_rule, "Missing desktop target-size rule for row checkboxes"
    assert "min-width: 24px;" in chk_rule.group(1)
    assert "min-height: 24px;" in chk_rule.group(1)

    coarse_block = LOGS_CSS[LOGS_CSS.index("@media (max-width: 768px), (pointer: coarse)") :]
    coarse_body = coarse_block[coarse_block.index("{") + 1 :]
    assert 'input[type="checkbox"]' in coarse_body
    assert "min-width: var(--hit);" in coarse_body
    assert "min-height: var(--hit);" in coarse_body
    # Mobile/coarse iOS anti-zoom (font-size: 16px) covers bulk toolbar & duplicates selects too
    zoom_rule = re.search(r"([^{}]+)\{[^{}]*font-size:\s*16px;[^{}]*\}", coarse_body)
    assert zoom_rule, "Missing font-size: 16px rule inside coarse/mobile media query"
    zoom_selectors = zoom_rule.group(1)
    assert ".bulk-toolbar select" in zoom_selectors
    assert ".dup-ctrl-field select" in zoom_selectors


_VM_DOM_PREAMBLE = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');

function createHarness(initialUrl = 'http://localhost/logs') {
  const byId = new Map();
  const windowListeners = new Map();
  const docListeners = new Map();
  const historyLog = [];
  let currentHref = initialUrl;
  let timers = [];
  let nextTimerId = 1;

  function makeClassList(initial = '') {
    const set = new Set(String(initial || '').split(/\s+/).filter(Boolean));
    return {
      add(...cls) { for (const c of cls) set.add(c); },
      remove(...cls) { for (const c of cls) set.delete(c); },
      toggle(c, force) {
        if (force === undefined) { if (set.has(c)) { set.delete(c); return false; } set.add(c); return true; }
        if (force) set.add(c); else set.delete(c);
        return !!force;
      },
      contains(c) { return set.has(c); },
      toString() { return [...set].join(' '); },
    };
  }

  function makeEl(tag, id = '', opts = {}) {
    const listeners = new Map();
    const attrs = new Map(Object.entries(opts.attrs || {}));
    const el = {
      tagName: tag.toUpperCase(),
      id,
      value: opts.value ?? '',
      checked: !!opts.checked,
      indeterminate: false,
      disabled: false,
      hidden: !!opts.hidden,
      inert: false,
      open: false,
      tabIndex: 0,
      isConnected: true,
      style: {},
      dataset: { ...(opts.dataset || {}) },
      classList: makeClassList(opts.className || ''),
      children: [],
      options: opts.options || [],
      parentNode: null,
      _innerHTML: '',
      _textContent: '',
      focused: false,
      get innerHTML() { return this._innerHTML; },
      set innerHTML(v) {
        this._innerHTML = String(v ?? '');
        if (opts.onInnerHTML) opts.onInnerHTML(this, this._innerHTML);
      },
      get textContent() { return this._textContent; },
      set textContent(v) { this._textContent = String(v ?? ''); },
      setAttribute(k, v) {
        attrs.set(k, String(v));
        if (k === 'open') this.open = true;
      },
      getAttribute(k) { return attrs.has(k) ? attrs.get(k) : null; },
      removeAttribute(k) {
        attrs.delete(k);
        if (k === 'open') this.open = false;
      },
      hasAttribute(k) { return attrs.has(k); },
      addEventListener(type, fn) {
        if (!listeners.has(type)) listeners.set(type, []);
        listeners.get(type).push(fn);
      },
      removeEventListener(type, fn) {
        const arr = listeners.get(type);
        if (!arr) return;
        const idx = arr.indexOf(fn);
        if (idx >= 0) arr.splice(idx, 1);
      },
      dispatch(type, ev = {}) {
        const event = {
          target: ev.target || this,
          type,
          key: ev.key,
          shiftKey: !!ev.shiftKey,
          defaultPrevented: false,
          propagationStopped: false,
          preventDefault() { this.defaultPrevented = true; },
          stopPropagation() { this.propagationStopped = true; },
          ...ev,
        };
        const arr = [...(listeners.get(type) || [])];
        for (const fn of arr) fn(event);
        return event;
      },
      appendChild(child) {
        child.parentNode = this;
        this.children.push(child);
        if (this.tagName === 'SELECT' && child.tagName === 'OPTION') this.options.push(child);
        return child;
      },
      remove() { this.isConnected = false; },
      focus() { this.focused = true; document.activeElement = this; },
      closest(sel) {
        if (opts.closestMap && opts.closestMap[sel]) return opts.closestMap[sel];
        if (sel.startsWith('#') && this.id === sel.slice(1)) return this;
        return null;
      },
      contains(other) { return other === this || this.children.includes(other); },
      querySelector(sel) {
        if (opts.querySelector) return opts.querySelector(sel, this);
        if (sel.startsWith('#')) return byId.get(sel.slice(1)) || null;
        return null;
      },
      querySelectorAll(sel) {
        if (opts.querySelectorAll) return opts.querySelectorAll(sel, this);
        return [];
      },
      showModal() { this.open = true; this.setAttribute('open', 'open'); },
      close() { this.open = false; this.removeAttribute('open'); },
    };
    if (id) byId.set(id, el);
    return el;
  }

  function makeSelect(id, optValues, initial = '') {
    const options = optValues.map(v => makeEl('option', '', { value: v }));
    return makeEl('select', id, { value: initial, options });
  }

  // Core DOM skeleton mirroring logs_page()
  const mainEl = makeEl('main', 'main');
  const headerEl = makeEl('header', 'topbar-el');
  const fabEl = makeEl('button', 'fab-log');
  const toastEl = makeEl('div', 'global-toast');
  const tabRecent = makeEl('button', 'tab-recent', { dataset: { tab: 'recent' }, className: 'logs-tab active', attrs: { 'aria-controls': 'logs-panel', 'aria-selected': 'true' } });
  const tabAll = makeEl('button', 'tab-all', { dataset: { tab: 'all' }, className: 'logs-tab', attrs: { 'aria-controls': 'logs-panel', 'aria-selected': 'false' } });
  const tabsHost = makeEl('div', 'logs-tabs', {
    querySelectorAll: () => [tabRecent, tabAll],
  });
  tabsHost.children.push(tabRecent, tabAll);
  const logsPanel = makeEl('div', 'logs-panel', { attrs: { role: 'tabpanel', 'aria-labelledby': 'tab-recent' } });

  const fq = makeEl('input', 'f-q');
  const fType = makeSelect('f-type', ['', 'anime', 'manga', 'book', 'podcast', 'study']);
  const fActivity = makeSelect('f-activity', ['', 'listening', 'reading', 'writing', 'speaking', 'study']);
  const fStatus = makeSelect('f-status', ['', 'pending', 'ready', 'pushed', 'failed', 'skipped', 'n/a']);
  const fSource = makeSelect('f-source', ['', 'manual', 'plex', 'fushi', 'spotify', 'mpv', 'hoshi']);
  const fLang = makeEl('input', 'f-language');
  const fDateFrom = makeEl('input', 'f-date-from');
  const fDateTo = makeEl('input', 'f-date-to');
  const fLimit = makeSelect('f-limit', ['50', '100', '200', '500'], '200');
  const fLimitWrap = makeEl('div', 'f-limit-wrap');
  const fSortMobile = makeSelect('f-sort-mobile', ['timestamp:desc', 'timestamp:asc', 'amount:desc', 'amount:asc', 'title:asc'], 'timestamp:desc');
  const clearFiltersBtn = makeEl('button', 'btn-clear-filters', { hidden: true });
  const seriesBanner = makeEl('div', 'series-filter-banner', { hidden: true });
  const dateBanner = makeEl('div', 'date-filter-banner', { hidden: true });
  const seriesDatalist = makeEl('datalist', 'logs-series-datalist');
  const bulkToolbar = makeEl('div', 'bulk-toolbar', { hidden: true });
  const bulkCount = makeEl('span', 'bulk-count');
  const bulkSeriesKey = makeEl('input', 'bulk-series-key');
  const bulkType = makeSelect('bulk-type', ['anime', 'manga', 'book', 'study'], 'anime');
  const bulkStatus = makeSelect('bulk-status', ['pending', 'ready', 'pushed', 'failed', 'skipped', 'n/a'], 'pending');
  const bulkRelinkBtn = makeEl('button', 'bulk-relink-btn');
  bulkRelinkBtn.textContent = 'Relink';
  const bulkTypeBtn = makeEl('button', 'bulk-type-btn');
  bulkTypeBtn.textContent = 'Set type';
  const bulkStatusBtn = makeEl('button', 'bulk-status-btn');
  bulkStatusBtn.textContent = 'Set status';
  const bulkDeleteBtn = makeEl('button', 'bulk-delete-btn');
  bulkDeleteBtn.textContent = 'Delete selected';
  const chkSelectAll = makeEl('input', 'chk-select-all');
  const logsMeta = makeEl('p', 'logs-meta');
  const logsMsg = makeEl('div', 'logs-msg');
  const logsTbody = makeEl('tbody', 'logs-tbody');
  const logsPagination = makeEl('div', 'logs-pagination');
  const logsPageInfo = makeEl('span', 'logs-page-info');
  const prevPageBtn = makeEl('button', 'btn-prev-page');
  const nextPageBtn = makeEl('button', 'btn-next-page');

  let retryBtnRef = null;
  const logsErrorBanner = makeEl('div', 'logs-error-banner', {
    hidden: true,
    onInnerHTML(el, html) {
      if (html.includes('id="btn-logs-retry"')) {
        retryBtnRef = makeEl('button', 'btn-logs-retry');
      } else {
        retryBtnRef = null;
        byId.delete('btn-logs-retry');
      }
    },
    querySelector(sel) {
      if (sel === '#btn-logs-retry') return retryBtnRef;
      return null;
    },
  });

  // Dynamic edit form elements created when openEdit() sets edit-body.innerHTML
  const editOverlay = makeEl('div', 'edit-overlay');
  const editBody = makeEl('div', 'edit-body', {
    onInnerHTML(el, html) {
      if (!html.includes('id="edit-form"')) return;
      makeEl('form', 'edit-form');
      const ids = ['ed-title','ed-type','ed-source','ed-season','ed-episode','ed-amount','ed-unit','ed-activity','ed-series','ed-status','ed-mode','ed-ts','ed-lang','ed-notes','ed-tags'];
      for (const fid of ids) {
        const m = html.match(new RegExp(`id="${fid}"[^>]*value="([^"]*)"`));
        let val = m ? m[1] : '';
        if (!m) {
          const sm = html.match(new RegExp(`<select id="${fid}"[^>]*>([\\s\\S]*?)</select>`));
          if (sm) {
            const selM = sm[1].match(/<option value="([^"]*)" selected>/);
            val = selM ? selM[1] : '';
          }
        }
        makeEl('input', fid, { value: val });
      }
      makeEl('div', 'edit-drawer-msg');
      const saveB = makeEl('button', 'ed-save-btn');
      saveB.textContent = 'Save';
      const cancelB = makeEl('button', 'ed-cancel-btn');
      cancelB.textContent = 'Cancel';
      const delB = makeEl('button', 'ed-delete-btn');
      delB.textContent = 'Delete';
    },
  });

  const dupOverlay = makeEl('div', 'dup-overlay');
  const dupCloseBtn = makeEl('button', 'dup-close-btn', { className: 'drawer-close' });
  const dupWindowHours = makeSelect('dup-window-hours', ['6', '24', '48', '72', '168'], '24');
  const dupCrossSource = makeEl('input', 'dup-cross-source-only', { checked: false });
  const dupDrawerMsg = makeEl('div', 'dup-drawer-msg');
  const dupList = makeEl('div', 'dup-list');
  const dupBody = makeEl('div', 'dup-body', {
    querySelector(sel) {
      if (sel === '.drawer-close') return dupCloseBtn;
      return null;
    },
  });

  const pushedDlg = makeEl('dialog', 'pushed-delete-dialog');
  const pushedTitle = makeEl('h2', 'pushed-delete-title');
  const pushedBody = makeEl('div', 'pushed-delete-body');
  const pushedCancel = makeEl('button', 'pushed-delete-cancel');
  const pushedConfirm = makeEl('button', 'pushed-delete-confirm');
  const pushedX = makeEl('button', 'pushed-delete-x');
  pushedDlg.children.push(pushedX, pushedCancel, pushedConfirm);

  // Sort header buttons
  const sortBtns = ['id', 'timestamp', 'amount', 'title'].map(k => {
    const th = makeEl('th');
    const ind = makeEl('span', '', { className: 'sort-ind' });
    const btn = makeEl('button', '', {
      attrs: { 'data-sort': k },
      closestMap: { th },
      querySelector: (s) => s === '.sort-ind' ? ind : null,
    });
    btn._th = th;
    btn._ind = ind;
    return btn;
  });

  const document = {
    activeElement: null,
    body: { style: {}, appendChild() {} },
    getElementById(id) { return byId.get(id) || null; },
    createElement(tag) { return makeEl(tag); },
    querySelector(sel) {
      if (sel === 'main#main') return mainEl;
      if (sel === 'header.topbar') return headerEl;
      if (sel === '#fab-log') return fabEl;
      if (sel === '#global-toast') return toastEl;
      if (sel === '#edit-overlay') return editOverlay;
      if (sel === '#dup-overlay') return dupOverlay;
      return null;
    },
    querySelectorAll(sel) {
      if (sel === 'table.logs-table th .th-sort-btn[data-sort]') return sortBtns;
      return [];
    },
    addEventListener(type, fn) {
      if (!docListeners.has(type)) docListeners.set(type, []);
      docListeners.get(type).push(fn);
    },
    dispatch(type, ev) {
      const arr = [...(docListeners.get(type) || [])];
      for (const fn of arr) fn(ev);
    },
  };

  let trapCalls = [];
  let badgeRefreshCalls = 0;
  const history = {
    pushState(_s, _t, url) {
      currentHref = new URL(url, 'http://localhost').href;
      historyLog.push({ method: 'pushState', url });
    },
    replaceState(_s, _t, url) {
      currentHref = new URL(url, 'http://localhost').href;
      historyLog.push({ method: 'replaceState', url });
    },
  };

  const fetchCalls = [];
  let fetchHandler = async () => ({
    ok: true,
    status: 200,
    headers: { get: () => null },
    async json() { return []; },
  });

  const windowObj = {
    get location() {
      const u = new URL(currentHref);
      return { href: u.href, pathname: u.pathname, search: u.search, hash: u.hash };
    },
    history,
    document,
    litEsc(s) {
      return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    },
    litTrapFocus(container, ev) {
      trapCalls.push({ container, key: ev.key });
      ev.preventDefault();
    },
    refreshNavInboxBadge() {
      badgeRefreshCalls += 1;
    },
    addEventListener(type, fn) {
      if (!windowListeners.has(type)) windowListeners.set(type, []);
      windowListeners.get(type).push(fn);
    },
    dispatchWindow(type, ev = {}) {
      for (const fn of [...(windowListeners.get(type) || [])]) fn(ev);
    },
    setUrl(url) {
      currentHref = new URL(url, 'http://localhost').href;
    },
  };

  const sandbox = {
    window: windowObj,
    document,
    history,
    URL,
    URLSearchParams,
    Date,
    Number,
    String,
    Array,
    Set,
    Map,
    Math,
    JSON,
    Promise,
    Error,
    RegExp,
    parseInt,
    isNaN,
    encodeURIComponent,
    console,
    fetch: async (url, init = {}) => {
      fetchCalls.push({ url: String(url), init });
      return fetchHandler(String(url), init);
    },
    setTimeout(fn, ms) {
      const id = nextTimerId++;
      timers.push({ id, fn, ms, cleared: false });
      return id;
    },
    clearTimeout(id) {
      const t = timers.find(x => x.id === id);
      if (t) t.cleared = true;
    },
    flushTimers(minMs = 0) {
      const pending = timers.filter(t => !t.cleared && t.ms >= minMs);
      timers = timers.filter(t => t.cleared || t.ms < minMs);
      for (const t of pending) t.fn();
    },
    setFetchHandler(fn) { fetchHandler = fn; },
    getFetchCalls() { return fetchCalls; },
    getHistoryLog() { return historyLog; },
    getTrapCalls() { return trapCalls; },
    getBadgeRefreshCalls() { return badgeRefreshCalls; },
    els: {
      mainEl, headerEl, fabEl, toastEl, tabRecent, tabAll, tabsHost, logsPanel,
      fq, fType, fActivity, fStatus, fSource, fLang,
      fDateFrom, fDateTo, fLimit, fSortMobile, clearFiltersBtn, seriesDatalist,
      bulkToolbar, bulkSeriesKey, bulkRelinkBtn, bulkTypeBtn, bulkStatusBtn, bulkDeleteBtn,
      logsMeta, logsMsg, logsTbody,
      logsErrorBanner, editOverlay, editBody, dupOverlay, dupBody, dupWindowHours,
      dupCrossSource, dupDrawerMsg, dupList, pushedDlg, pushedTitle, pushedBody,
      pushedCancel, pushedConfirm, pushedX, sortBtns,
    },
  };

  return sandbox;
}
"""


def test_logs_js_vm_url_sync_popstate_search_and_honest_error_retry():
    """Node VM behavioral tests for server sort + totals, full URL sync + popstate, live search, and honest error Retry."""
    code_json = json.dumps(LOGS_JS)
    script = (
        _VM_DOM_PREAMBLE
        + rf"""
const LOGS_JS = {code_json};

async function run() {{
  const sb = createHarness('http://localhost/logs?tadoku_status=failed&source=plex');
  const sampleRows = [
    {{ id: 10, timestamp: '2026-05-01T10:00:00Z', content_type: 'anime', title: 'Frieren', series_key: 'anime:frieren', amount: 24, unit: 'minutes', activity: 'listening', source: 'plex', tadoku_status: 'failed', tadoku_mode: 'pending', tadoku_score_estimate: 9.6 }},
  ];
  let failMode = false;
  sb.setFetchHandler(async (url) => {{
    if (url.startsWith('/api/title-identification/settings')) {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ auto_suggest_enabled: false }}; }} }};
    }}
    if (failMode && url.startsWith('/api/logs')) {{
      return {{ ok: false, status: 503, headers: {{ get: () => null }}, async json() {{ return {{ detail: 'db busy' }}; }} }};
    }}
    if (url.startsWith('/api/logs')) {{
      return {{
        ok: true,
        status: 200,
        headers: {{
          get(k) {{
            if (k === 'X-Total-Count') return '142';
            if (k === 'X-Total-Score') return '384.5';
            if (k === 'X-Total-Minutes') return '1092';
            return null;
          }},
        }},
        async json() {{ return sampleRows; }},
      }};
    }}
    return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return []; }} }};
  }});

  vm.runInNewContext(LOGS_JS + '\nglobalThis.__state = state;', sb);
  const st = sb.__state;
  await new Promise(r => setImmediate(r));

  // 1. Initial load reads URL params, sends sort_by/sort_dir, renders server filtered totals
  const logFetches = () => sb.getFetchCalls().filter(c => c.url.startsWith('/api/logs?'));
  assert.equal(logFetches().length, 1);
  assert.match(logFetches()[0].url, /tadoku_status=failed/);
  assert.match(logFetches()[0].url, /source=plex/);
  assert.match(logFetches()[0].url, /sort_by=timestamp/);
  assert.match(logFetches()[0].url, /sort_dir=desc/);
  assert.match(sb.els.logsMeta.innerHTML, /142 entries · 384\.5 pts · 18\.2h/);
  assert.equal(sb.els.clearFiltersBtn.hidden, false);

  // 2. Server-side sort resets offset=0, sends sort_by=amount&sort_dir=desc, pushes URL
  st.offset = 50;
  sb.toggleSort('amount');
  await new Promise(r => setImmediate(r));
  assert.equal(st.offset, 0);
  const lastSortFetch = logFetches().at(-1).url;
  assert.match(lastSortFetch, /sort_by=amount/);
  assert.match(lastSortFetch, /sort_dir=desc/);
  assert.doesNotMatch(lastSortFetch, /offset=50/);
  assert.match(sb.window.location.search, /sort=amount/);
  assert.match(sb.window.location.search, /dir=desc/);
  assert.equal(sb.getHistoryLog().at(-1).method, 'pushState');

  // 3. Clearing filters deletes ?tadoku_status=failed and source=plex from URL
  sb.clearAllFilters();
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.fStatus.value, '');
  assert.equal(sb.els.fSource.value, '');
  assert.equal(sb.els.clearFiltersBtn.hidden, true);
  assert.doesNotMatch(sb.window.location.search, /tadoku_status=/);
  assert.doesNotMatch(sb.window.location.search, /source=/);

  // 4. Full URL sync covers tab, offset, limit, content_type, activity, date_from, date_to, q
  st.tab = 'all';
  sb.els.fLimit.value = '100';
  sb.els.fType.value = 'manga';
  sb.els.fActivity.value = 'reading';
  sb.els.fDateFrom.value = '2026-04-01';
  sb.els.fDateTo.value = '2026-04-30';
  sb.els.fq.value = 'yotsuba';
  st.offset = 100;
  sb.loadLogs({{ pushHistory: true }});
  await new Promise(r => setImmediate(r));
  const syncedSearch = sb.window.location.search;
  for (const needle of ['tab=all', 'limit=100', 'offset=100', 'content_type=manga', 'activity=reading', 'date_from=2026-04-01', 'date_to=2026-04-30', 'q=yotsuba']) {{
    assert.ok(syncedSearch.includes(needle), `Missing ${{needle}} in synced URL: ${{syncedSearch}}`);
  }}

  // 5. popstate restores URL filters/sort/tab/offset without pushing history
  const histLenBefore = sb.getHistoryLog().length;
  sb.window.setUrl('http://localhost/logs?source=spotify&sort=title&dir=asc&tab=all&offset=50');
  sb.window.dispatchWindow('popstate');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.fSource.value, 'spotify');
  assert.equal(sb.els.fType.value, ''); // cleared previous manga filter!
  assert.equal(st.sortKey, 'title');
  assert.equal(st.sortDir, 'asc');
  assert.equal(st.offset, 50);
  assert.equal(sb.getHistoryLog().length, histLenBefore);
  assert.match(logFetches().at(-1).url, /source=spotify/);
  assert.match(logFetches().at(-1).url, /sort_by=title&sort_dir=asc/);

  // 6. Debounced live search on #f-q (250ms debounce) + native 'search' clear
  const countBeforeType = logFetches().length;
  sb.els.fq.value = 'fr';
  sb.els.fq.dispatch('input');
  assert.equal(sb.els.clearFiltersBtn.hidden, false);
  sb.els.fq.value = 'frieren';
  sb.els.fq.dispatch('input');
  // Not fetched yet before 250ms timer fires
  assert.equal(logFetches().length, countBeforeType);
  sb.flushTimers(200);
  await new Promise(r => setImmediate(r));
  assert.equal(logFetches().length, countBeforeType + 1);
  assert.match(logFetches().at(-1).url, /q=frieren/);

  // Native search clear (×) immediately reloads with empty q
  sb.els.fq.value = '';
  sb.els.fq.dispatch('search');
  await new Promise(r => setImmediate(r));
  assert.equal(logFetches().length, countBeforeType + 2);
  assert.doesNotMatch(logFetches().at(-1).url, /q=/);

  // 7. Honest error state + Retry button (must NOT wipe rows into "Nothing here. Adjust filters...")
  const rowsHtmlBeforeError = sb.els.logsTbody.innerHTML;
  assert.ok(rowsHtmlBeforeError.includes('Frieren'));
  failMode = true;
  await sb.loadLogs({{ skipUrlSync: true }});
  assert.equal(sb.els.logsErrorBanner.hidden, false);
  assert.match(sb.els.logsErrorBanner.innerHTML, /Could not load logs/);
  assert.match(sb.els.logsErrorBanner.innerHTML, /id="btn-logs-retry"/);
  assert.doesNotMatch(sb.els.logsTbody.innerHTML, /Nothing here\. Adjust filters/);
  assert.equal(sb.els.logsTbody.innerHTML, rowsHtmlBeforeError);

  // Clicking Retry succeeds and hides error banner
  failMode = false;
  const retryBtn = sb.els.logsErrorBanner.querySelector('#btn-logs-retry');
  assert.ok(retryBtn, 'Expected Retry button in error banner');
  retryBtn.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.logsErrorBanner.hidden, true);
  console.log('OK');
}}

run().catch(err => {{ console.error(err); process.exit(1); }});
"""
    )
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"Node VM URL/search/error test failed:\n{res.stderr}"
    assert res.stdout.strip() == "OK"


def test_logs_js_vm_cross_filter_edit_drawer_pushed_delete_and_duplicates():
    """Node VM behavioral tests for cross-filtering, Edit drawer craft, pushed-delete dialog, and Duplicates drawer."""
    code_json = json.dumps(LOGS_JS)
    script = (
        _VM_DOM_PREAMBLE
        + rf"""
const LOGS_JS = {code_json};

async function run() {{
  const sb = createHarness('http://localhost/logs');
  const pushedUuid = '11111111-2222-3333-4444-555555555555';
  const rows = [
    {{
      id: 101,
      timestamp: '2026-05-01T10:00:00Z',
      content_type: 'anime',
      title: 'Frieren',
      series_key: 'anime:frieren',
      amount: 24,
      unit: 'minutes',
      activity: 'listening',
      source: 'plex',
      tadoku_status: 'pushed',
      tadoku_mode: 'auto',
      tadoku_remote_id: pushedUuid,
      tadoku_score_estimate: 9.6,
    }},
    {{
      id: 102,
      timestamp: '2026-05-01T11:00:00Z',
      content_type: 'manga',
      title: 'Yotsubato',
      series_key: 'manga:yotsubato',
      amount: 32,
      unit: 'comic_pages',
      activity: 'reading',
      source: 'fushi',
      tadoku_status: 'pending',
      tadoku_mode: 'pending',
      tadoku_remote_id: null,
      tadoku_score_estimate: 6.4,
    }},
  ];
  const dupPairs = [
    {{
      log_a: rows[0],
      log_b: {{ ...rows[0], id: 103, source: 'mpv', tadoku_status: 'pending', tadoku_remote_id: null }},
      suggested_keep_id: 101,
      suggested_drop_id: 103,
      cross_source: true,
      reason: 'cross-source (plex vs mpv)',
      time_diff_minutes: 10,
    }},
    {{
      log_a: rows[1],
      log_b: {{ ...rows[1], id: 104, source: 'mokuro' }},
      suggested_keep_id: 102,
      suggested_drop_id: 104,
      cross_source: true,
      reason: 'cross-source (fushi vs mokuro)',
      time_diff_minutes: 25,
    }},
  ];

  sb.setFetchHandler(async (url, init) => {{
    if (url.startsWith('/api/title-identification/settings')) {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ auto_suggest_enabled: false }}; }} }};
    }}
    if (url === '/api/catalog') {{
      return {{
        ok: true,
        status: 200,
        headers: {{ get: () => null }},
        async json() {{
          return [
            {{ series_key: 'anime:frieren', display_title: 'Sousou no Frieren' }},
            {{ series_key: 'manga:yotsubato', display_title: 'Yotsubato!' }},
          ];
        }},
      }};
    }}
    if (url.startsWith('/api/logs/duplicates')) {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ pairs: dupPairs, total: dupPairs.length }}; }} }};
    }}
    if (url === '/api/logs/merge' && init.method === 'POST') {{
      const body = JSON.parse(init.body);
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ id: body.keep_id, tadoku_status: 'pushed' }}; }} }};
    }}
    if (url === '/api/logs/bulk' && init.method === 'POST') {{
      const body = JSON.parse(init.body);
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ ok: true, action: body.action, matched: body.ids.length, updated: 0, deleted: body.ids.length }}; }} }};
    }}
    if (/^\/api\/logs\/\d+$/.test(url) && init.method === 'PATCH') {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ id: 102, tadoku_status: 'pending', tadoku_mode: 'pending' }}; }} }};
    }}
    if (/^\/api\/logs\/\d+$/.test(url) && init.method === 'DELETE') {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ ok: true }}; }} }};
    }}
    if (url.startsWith('/api/logs?')) {{
      return {{
        ok: true,
        status: 200,
        headers: {{ get: (k) => k === 'X-Total-Count' ? String(rows.length) : null }},
        async json() {{ return rows; }},
      }};
    }}
    return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return []; }} }};
  }});

  vm.runInNewContext(LOGS_JS + '\nglobalThis.__state = state;', sb);
  const st = sb.__state;
  await new Promise(r => setImmediate(r));

  // 1. Rendered table has cross-filter badges (Type, Source, Series) and NO tr.is-link row hijack
  const html = sb.els.logsTbody.innerHTML;
  assert.doesNotMatch(html, /class="[^"]*is-link/);
  assert.match(html, /aria-label="Filter by type anime"/);
  assert.match(html, /aria-label="Filter by source fushi"/);
  assert.match(html, /aria-label="Filter by series anime:frieren"/);
  assert.match(html, new RegExp(`href="https://tadoku\\.app/logs/${{pushedUuid}}"`));

  // Cross-filtering sets filter + resets offset + fetches
  const logFetches = () => sb.getFetchCalls().filter(c => c.url.startsWith('/api/logs?'));
  st.offset = 50;
  sb.applyCrossFilter('content_type', 'manga');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.fType.value, 'manga');
  assert.equal(st.offset, 0);
  assert.match(logFetches().at(-1).url, /content_type=manga/);

  sb.applyCrossFilter('source', 'fushi');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.fSource.value, 'fushi');
  assert.match(logFetches().at(-1).url, /source=fushi/);

  sb.applyCrossFilter('series_key', 'anime:frieren');
  await new Promise(r => setImmediate(r));
  assert.equal(st.filter.series_key, 'anime:frieren');
  assert.equal(st.tab, 'all');
  assert.match(logFetches().at(-1).url, /series_key=anime%3Afrieren/);

  // 2. Edit Drawer: inerting #global-toast & sibling #dup-overlay, catalog datalist lazy load, dirty-close guard, Enter submit
  const openerBtn = sb.document.createElement('button');
  openerBtn.focus();
  sb.openEdit(102);
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.mainEl.inert, true);
  assert.equal(sb.els.toastEl.inert, true);
  assert.equal(sb.els.dupOverlay.inert, true);
  assert.equal(sb.els.editOverlay.inert, false);
  assert.match(sb.els.seriesDatalist.innerHTML, /value="anime:frieren"/);
  assert.match(sb.els.seriesDatalist.innerHTML, /value="manga:yotsubato"/);
  assert.equal(sb.getFetchCalls().filter(c => c.url === '/api/catalog').length, 1);

  // Clean form closes immediately on first closeEdit()
  assert.equal(sb.closeEdit(), true);
  assert.equal(sb.els.editOverlay.classList.contains('open'), false);
  assert.equal(sb.els.toastEl.inert, false);
  assert.equal(sb.document.activeElement, openerBtn);

  // Reopen & make form dirty -> first close arms discard; second closes
  sb.openEdit(102);
  await new Promise(r => setImmediate(r));
  // Catalog NOT re-fetched a second time (cached for session)
  assert.equal(sb.getFetchCalls().filter(c => c.url === '/api/catalog').length, 1);
  sb.document.getElementById('ed-title').value = 'Yotsubato! Edited';
  assert.equal(sb.isEditFormDirty(), true);
  assert.equal(sb.closeEdit(), false);
  assert.equal(sb.els.editOverlay.classList.contains('open'), true);
  assert.match(sb.document.getElementById('edit-drawer-msg').textContent, /Unsaved changes/);
  assert.equal(sb.document.getElementById('ed-cancel-btn').textContent, 'Discard changes');
  // Second attempt discards & closes
  assert.equal(sb.closeEdit(), true);
  assert.equal(sb.els.editOverlay.classList.contains('open'), false);

  // Submitting <form id="edit-form"> (Enter key) sends PATCH, closes, and syncs #nav-inbox-badge
  const badgeBeforeSave = sb.getBadgeRefreshCalls();
  sb.openEdit(102);
  await new Promise(r => setImmediate(r));
  sb.document.getElementById('ed-title').value = 'Yotsubato! Vol 1';
  sb.document.getElementById('edit-form').dispatch('submit');
  await new Promise(r => setImmediate(r));
  const patchCalls = sb.getFetchCalls().filter(c => c.init.method === 'PATCH');
  assert.equal(patchCalls.length, 1);
  assert.equal(patchCalls[0].url, '/api/logs/102');
  assert.equal(sb.els.editOverlay.classList.contains('open'), false);
  assert.equal(sb.getBadgeRefreshCalls(), badgeBeforeSave + 1, 'saveEdit must call window.refreshNavInboxBadge()');

  // 3. Pushed-log delete safety <dialog> on single row, Edit drawer, and bulk delete
  const rowDelOpener = sb.document.createElement('button');
  rowDelOpener.dataset.logId = '101';
  rowDelOpener.focus();
  sb.armOrDeleteLogRow(rowDelOpener);
  assert.equal(sb.els.pushedDlg.open, true);
  assert.equal(sb.document.activeElement, sb.els.pushedCancel); // Cancel focused by default
  assert.match(sb.els.pushedBody.innerHTML, /re-import on the next Tadoku pull/);
  assert.match(sb.els.pushedBody.innerHTML, new RegExp(`https://tadoku\\.app/logs/${{pushedUuid}}`));
  // Focus trap delegates to window.litTrapFocus
  sb.els.pushedDlg.dispatch('keydown', {{ key: 'Tab' }});
  assert.equal(sb.getTrapCalls().length, 1);
  assert.equal(sb.getTrapCalls()[0].container, sb.els.pushedDlg);
  // Cancel closes dialog, returns focus to opener, sends 0 DELETE calls
  sb.els.pushedCancel.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.pushedDlg.open, false);
  assert.equal(sb.document.activeElement, rowDelOpener);
  assert.equal(sb.getFetchCalls().filter(c => c.init.method === 'DELETE').length, 0);

  // Confirming deletes the pushed row and refreshes #nav-inbox-badge
  const badgeBeforeRowDel = sb.getBadgeRefreshCalls();
  sb.armOrDeleteLogRow(rowDelOpener);
  sb.els.pushedConfirm.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.getFetchCalls().filter(c => c.init.method === 'DELETE').length, 1);
  assert.equal(sb.getFetchCalls().filter(c => c.init.method === 'DELETE')[0].url, '/api/logs/101');
  assert.equal(sb.getBadgeRefreshCalls(), badgeBeforeRowDel + 1, 'deleteLogRow must call window.refreshNavInboxBadge()');

  // Edit drawer delete on pushed log opens <dialog>, Escape closes dialog ONLY (edit drawer stays open)
  sb.openEdit(101);
  await new Promise(r => setImmediate(r));
  const edDelBtn = sb.document.getElementById('ed-delete-btn');
  const edDelPromise = sb.deleteEdit(edDelBtn);
  assert.equal(sb.els.pushedDlg.open, true);
  const escEv = sb.els.pushedDlg.dispatch('keydown', {{ key: 'Escape' }});
  assert.equal(escEv.propagationStopped, true);
  await edDelPromise;
  assert.equal(sb.els.pushedDlg.open, false);
  assert.equal(sb.els.editOverlay.classList.contains('open'), true);
  // Confirming deleteEdit refreshes #nav-inbox-badge
  const badgeBeforeEditDel = sb.getBadgeRefreshCalls();
  const edDelConfirmP = sb.deleteEdit(edDelBtn);
  sb.els.pushedConfirm.dispatch('click');
  await edDelConfirmP;
  assert.equal(sb.els.editOverlay.classList.contains('open'), false);
  assert.equal(sb.getBadgeRefreshCalls(), badgeBeforeEditDel + 1, 'deleteEdit must call window.refreshNavInboxBadge()');

  // Bulk delete containing >=1 pushed log opens <dialog> before POST /api/logs/bulk and refreshes #nav-inbox-badge
  st.selectedIds.add(101);
  st.selectedIds.add(102);
  sb.armOrBulkDelete(sb.els.bulkDeleteBtn);
  assert.equal(sb.els.pushedDlg.open, true);
  assert.match(sb.els.pushedTitle.textContent, /1 pushed to Tadoku/);
  assert.equal(sb.getFetchCalls().filter(c => c.url === '/api/logs/bulk').length, 0);
  const badgeBeforeBulk = sb.getBadgeRefreshCalls();
  sb.els.pushedConfirm.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.getFetchCalls().filter(c => c.url === '/api/logs/bulk').length, 1);
  assert.equal(sb.getBadgeRefreshCalls(), badgeBeforeBulk + 1, 'runBulkAction must call window.refreshNavInboxBadge()');

  // 4. Duplicates drawer: tuning controls, 2-click merge arming, and session Dismiss
  await sb.openDuplicatesModal();
  assert.equal(sb.els.toastEl.inert, true);
  assert.equal(sb.els.editOverlay.inert, true);
  assert.equal(sb.els.dupOverlay.inert, false);
  const dupFetches = () => sb.getFetchCalls().filter(c => c.url.startsWith('/api/logs/duplicates'));
  assert.match(dupFetches().at(-1).url, /window_hours=24/);
  assert.match(dupFetches().at(-1).url, /cross_source_only=false/);
  assert.match(sb.els.dupDrawerMsg.textContent, /Found 2 candidate pair/);

  // Tuning controls wire window_hours & cross_source_only to /api/logs/duplicates
  sb.els.dupWindowHours.value = '48';
  sb.els.dupCrossSource.checked = true;
  await sb.scanDuplicates();
  assert.match(dupFetches().at(-1).url, /window_hours=48/);
  assert.match(dupFetches().at(-1).url, /cross_source_only=true/);

  // Dismiss hides pair for session & updates visible count
  sb.dismissDuplicatePair(1);
  assert.match(sb.els.dupDrawerMsg.textContent, /Found 1 candidate pair\(s\) \(1 dismissed\)/);

  // 2-click inline arming on Merge shows keep vs drop IDs; only second click calls /api/logs/merge + refreshes badge
  const mergeBtn = sb.document.createElement('button');
  mergeBtn.textContent = 'Merge (keep #101)';
  sb.armOrMergeDuplicatePair(0, mergeBtn);
  assert.equal(mergeBtn.dataset.armed, '1');
  assert.match(mergeBtn.textContent, /Confirm merge\? Keep #101, drop #103/);
  assert.equal(sb.getFetchCalls().filter(c => c.url === '/api/logs/merge').length, 0);

  const badgeBeforeMerge = sb.getBadgeRefreshCalls();
  sb.armOrMergeDuplicatePair(0, mergeBtn);
  await new Promise(r => setImmediate(r));
  assert.equal(sb.getFetchCalls().filter(c => c.url === '/api/logs/merge').length, 1);
  assert.equal(sb.getBadgeRefreshCalls(), badgeBeforeMerge + 1, 'mergeDuplicatePair must call window.refreshNavInboxBadge()');
  console.log('OK');
}}

run().catch(err => {{ console.error(err); process.exit(1); }});
"""
    )
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"Node VM drawer/dialog/dup test failed:\n{res.stderr}"
    assert res.stdout.strip() == "OK"


def test_logs_tabs_apg_aria_and_mutation_busy_locks(client):
    """GET /logs wires WAI-ARIA APG tabs -> #logs-panel tabpanel and locks bulk/edit mutations cleanly."""
    r = client.get("/logs")
    assert r.status_code == 200
    html = r.text

    # APG tablist / tab / tabpanel wiring in SSR HTML
    assert 'id="logs-tabs" role="tablist"' in html
    assert (
        'role="tab" data-tab="recent" aria-selected="true" aria-controls="logs-panel" '
        'tabindex="0" id="tab-recent"'
    ) in html
    assert (
        'role="tab" data-tab="all" aria-selected="false" aria-controls="logs-panel" '
        'tabindex="-1" id="tab-all"'
    ) in html
    assert '<div id="logs-panel" role="tabpanel" aria-labelledby="tab-recent">' in html
    panel_start = html.index('id="logs-panel" role="tabpanel"')
    assert html.index('id="logs-tbody"') > panel_start
    assert html.index('id="logs-pagination"') > panel_start

    # Behavioral Node VM checks for dynamic tabpanel aria-labelledby + busy locks on runBulkAction/saveEdit/deleteEdit
    code_json = json.dumps(LOGS_JS)
    script = (
        _VM_DOM_PREAMBLE
        + rf"""
const LOGS_JS = {code_json};

function deferred() {{
  let resolve, reject;
  const promise = new Promise((res, rej) => {{ resolve = res; reject = rej; }});
  return {{ promise, resolve, reject }};
}}

async function run() {{
  const sb = createHarness('http://localhost/logs');
  const rows = [
    {{
      id: 201,
      timestamp: '2026-05-01T10:00:00Z',
      content_type: 'anime',
      title: 'Frieren',
      series_key: 'anime:frieren',
      amount: 24,
      unit: 'minutes',
      activity: 'listening',
      source: 'plex',
      tadoku_status: 'pushed',
      tadoku_mode: 'auto',
      tadoku_remote_id: '11111111-2222-3333-4444-555555555555',
      tadoku_score_estimate: 9.6,
    }},
    {{
      id: 202,
      timestamp: '2026-05-01T11:00:00Z',
      content_type: 'manga',
      title: 'Yotsubato',
      series_key: 'manga:yotsubato',
      amount: 32,
      unit: 'comic_pages',
      activity: 'reading',
      source: 'fushi',
      tadoku_status: 'pending',
      tadoku_mode: 'pending',
      tadoku_remote_id: null,
      tadoku_score_estimate: 6.4,
    }},
  ];

  let nextBulkDeferred = null;
  let nextPatchDeferred = null;
  let nextDeleteDeferred = null;

  sb.setFetchHandler(async (url, init) => {{
    if (url.startsWith('/api/title-identification/settings')) {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ auto_suggest_enabled: false }}; }} }};
    }}
    if (url === '/api/catalog') {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return []; }} }};
    }}
    if (url === '/api/logs/bulk' && init.method === 'POST') {{
      if (nextBulkDeferred) {{
        const d = nextBulkDeferred;
        nextBulkDeferred = null;
        return d.promise;
      }}
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ ok: true, matched: 1, updated: 1, deleted: 1 }}; }} }};
    }}
    if (/^\/api\/logs\/\d+$/.test(url) && init.method === 'PATCH') {{
      if (nextPatchDeferred) {{
        const d = nextPatchDeferred;
        nextPatchDeferred = null;
        return d.promise;
      }}
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ id: 202, tadoku_status: 'pending', tadoku_mode: 'pending' }}; }} }};
    }}
    if (/^\/api\/logs\/\d+$/.test(url) && init.method === 'DELETE') {{
      if (nextDeleteDeferred) {{
        const d = nextDeleteDeferred;
        nextDeleteDeferred = null;
        return d.promise;
      }}
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return {{ ok: true }}; }} }};
    }}
    if (url.startsWith('/api/logs?')) {{
      return {{
        ok: true,
        status: 200,
        headers: {{ get: (k) => k === 'X-Total-Count' ? String(rows.length) : null }},
        async json() {{ return rows; }},
      }};
    }}
    return {{ ok: true, status: 200, headers: {{ get: () => null }}, async json() {{ return []; }} }};
  }});

  vm.runInNewContext(LOGS_JS + '\nglobalThis.__state = state;', sb);
  const st = sb.__state;
  await new Promise(r => setImmediate(r));

  // 1. Tabpanel aria-labelledby updates dynamically on tab switch
  assert.equal(sb.els.logsPanel.getAttribute('aria-labelledby'), 'tab-recent');
  sb.setTab('all');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.tabAll.getAttribute('aria-selected'), 'true');
  assert.equal(sb.els.tabRecent.getAttribute('aria-selected'), 'false');
  assert.equal(sb.els.logsPanel.getAttribute('aria-labelledby'), 'tab-all');
  sb.setTab('recent');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.logsPanel.getAttribute('aria-labelledby'), 'tab-recent');

  // 2. runBulkAction busy lock, re-entrancy guard, and finally restore on HTTP error
  st.selectedIds.add(202);
  sb.els.bulkSeriesKey.value = 'manga:yotsubato';
  const bulkErrDef = deferred();
  nextBulkDeferred = bulkErrDef;
  const bulkCallsBefore = sb.getFetchCalls().filter(c => c.url === '/api/logs/bulk').length;
  const bulkP = sb.runBulkAction('relink', sb.els.bulkRelinkBtn);
  assert.equal(sb.els.bulkRelinkBtn.disabled, true);
  assert.equal(sb.els.bulkRelinkBtn.getAttribute('aria-busy'), 'true');
  assert.equal(sb.els.bulkRelinkBtn.textContent, 'Applying…');
  assert.equal(sb.els.bulkDeleteBtn.disabled, true);
  // Re-entrant call ignored while in flight
  await sb.runBulkAction('relink', sb.els.bulkRelinkBtn);
  assert.equal(sb.getFetchCalls().filter(c => c.url === '/api/logs/bulk').length, bulkCallsBefore + 1);
  bulkErrDef.resolve({{ ok: false, status: 500, async json() {{ return {{ detail: 'bulk db error' }}; }} }});
  await bulkP;
  assert.equal(sb.els.bulkRelinkBtn.disabled, false);
  assert.equal(sb.els.bulkRelinkBtn.getAttribute('aria-busy'), null);
  assert.equal(sb.els.bulkRelinkBtn.textContent, 'Relink');
  assert.equal(sb.els.bulkDeleteBtn.disabled, false);

  // 3. Bulk pushed-delete cancel leaves button unlocked & disarmed; confirm uses Deleting… and restores cleanly
  st.selectedIds.clear();
  st.selectedIds.add(201);
  sb.armOrBulkDelete(sb.els.bulkDeleteBtn);
  assert.equal(sb.els.pushedDlg.open, true);
  sb.els.pushedCancel.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.bulkDeleteBtn.disabled, false);
  assert.equal(sb.els.bulkDeleteBtn.getAttribute('aria-busy'), null);
  assert.equal(sb.els.bulkDeleteBtn.textContent, 'Delete selected');

  const bulkDelDef = deferred();
  nextBulkDeferred = bulkDelDef;
  sb.armOrBulkDelete(sb.els.bulkDeleteBtn);
  sb.els.pushedConfirm.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.bulkDeleteBtn.disabled, true);
  assert.equal(sb.els.bulkDeleteBtn.getAttribute('aria-busy'), 'true');
  assert.equal(sb.els.bulkDeleteBtn.textContent, 'Deleting…');
  bulkDelDef.resolve({{ ok: true, status: 200, async json() {{ return {{ ok: true, deleted: 1 }}; }} }});
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));
  assert.equal(sb.els.bulkDeleteBtn.disabled, false);
  assert.equal(sb.els.bulkDeleteBtn.getAttribute('aria-busy'), null);
  assert.equal(sb.els.bulkDeleteBtn.textContent, 'Delete selected');

  // 4. saveEdit busy lock, re-entrancy guard, and finally restore on HTTP error
  sb.openEdit(202);
  await new Promise(r => setImmediate(r));
  const saveBtn = sb.document.getElementById('ed-save-btn');
  const delBtn = sb.document.getElementById('ed-delete-btn');
  const patchDef = deferred();
  nextPatchDeferred = patchDef;
  const patchBefore = sb.getFetchCalls().filter(c => c.init.method === 'PATCH').length;
  const saveP = sb.saveEdit();
  assert.equal(saveBtn.disabled, true);
  assert.equal(saveBtn.getAttribute('aria-busy'), 'true');
  assert.equal(saveBtn.textContent, 'Saving…');
  assert.equal(delBtn.disabled, true);
  await sb.saveEdit();
  assert.equal(sb.getFetchCalls().filter(c => c.init.method === 'PATCH').length, patchBefore + 1);
  patchDef.resolve({{ ok: false, status: 422, async json() {{ return {{ detail: 'bad payload' }}; }} }});
  await saveP;
  assert.equal(saveBtn.disabled, false);
  assert.equal(saveBtn.getAttribute('aria-busy'), null);
  assert.equal(saveBtn.textContent, 'Save');
  assert.equal(delBtn.disabled, false);
  sb.closeEdit({{ force: true }});

  // 5. deleteEdit: cancelled pushed dialog restores cleanly; confirmed network failure restores in finally
  sb.openEdit(201);
  await new Promise(r => setImmediate(r));
  const edDelBtn = sb.document.getElementById('ed-delete-btn');
  const edSaveBtn = sb.document.getElementById('ed-save-btn');
  const cancelDelP = sb.deleteEdit(edDelBtn);
  assert.equal(sb.els.pushedDlg.open, true);
  sb.els.pushedCancel.dispatch('click');
  await cancelDelP;
  assert.equal(edDelBtn.disabled, false);
  assert.equal(edDelBtn.getAttribute('aria-busy'), null);
  assert.equal(edDelBtn.textContent, 'Delete');

  const delNetDef = deferred();
  nextDeleteDeferred = delNetDef;
  const delNetP = sb.deleteEdit(edDelBtn);
  assert.equal(sb.els.pushedDlg.open, true);
  sb.els.pushedConfirm.dispatch('click');
  await new Promise(r => setImmediate(r));
  assert.equal(edDelBtn.disabled, true);
  assert.equal(edDelBtn.getAttribute('aria-busy'), 'true');
  assert.equal(edDelBtn.textContent, 'Deleting…');
  assert.equal(edSaveBtn.disabled, true);
  delNetDef.reject(new Error('offline'));
  await delNetP;
  assert.equal(edDelBtn.disabled, false);
  assert.equal(edDelBtn.getAttribute('aria-busy'), null);
  assert.equal(edDelBtn.textContent, 'Delete');
  assert.equal(edSaveBtn.disabled, false);

  console.log('OK');
}}

run().catch(err => {{ console.error(err); process.exit(1); }});
"""
    )
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"Logs tabs/busy-lock VM test failed:\n{res.stderr}"
    assert res.stdout.strip() == "OK"


def test_catalog_page_hardening_html_aria_retry_and_vm_behaviors(client, tmp_path):
    """GET /catalog renders hardened JS passing node --check, aria-labels, /logs drill-down, honest error+Retry, and mutation busy locks."""
    r = client.get("/catalog")
    assert r.status_code == 200
    html = r.text

    # AGENTS.md: /progress stays hidden from topbar; zero duplicated inline regex HTML escaper
    assert 'href="/progress"' not in html
    assert "window.litEsc(s)" in html
    assert ".replace(/[&<>\"']/g" not in html

    # Expected markup / JS hooks
    for needle in (
        'aria-label="Tadoku mode for ',
        'aria-label="Content type for ',
        'aria-label="Default unit for ',
        'class="cat-logs-link"',
        "/logs?series_key=",
        'id="btn-catalog-retry"',
        'role="alert"',
        "aria-busy",
        "Saving…",
        "Relinking…",
        "Linking…",
        "try{",
        "catch(e)",
        "finally{",
    ):
        assert needle in html, f"missing expected /catalog hook: {needle}"

    scripts = [
        body
        for attrs, body in re.findall(r"<script([^>]*)>([\s\S]*?)</script>", html, flags=re.I)
        if not re.search(r"\bsrc\s*=", attrs, flags=re.I) and body.strip()
    ]
    assert scripts, "Expected inline <script> block in /catalog"
    for idx, body in enumerate(scripts):
        p = tmp_path / f"catalog_script_{idx}.js"
        p.write_text(body, encoding="utf-8")
        chk = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True, check=False)
        assert chk.returncode == 0, f"/catalog script #{idx} failed node --check:\n{chk.stderr}"

    # Execute catalog script in Node VM to verify runtime behavior
    cat_script_json = json.dumps(scripts[-1])
    vm_harness = rf"""
const assert = require('node:assert/strict');
const vm = require('node:vm');

function deferred() {{
  let resolve, reject;
  const promise = new Promise((res, rej) => {{ resolve = res; reject = rej; }});
  return {{ promise, resolve, reject }};
}}

function makeEl(id, opts = {{}}) {{
  const attrs = new Map();
  return {{
    id,
    value: opts.value ?? '',
    checked: !!opts.checked,
    disabled: false,
    className: '',
    textContent: opts.textContent ?? '',
    innerHTML: '',
    dataset: {{ ...(opts.dataset || {{}}) }},
    setAttribute(k, v) {{ attrs.set(k, String(v)); }},
    getAttribute(k) {{ return attrs.has(k) ? attrs.get(k) : null; }},
    removeAttribute(k) {{ attrs.delete(k); }},
  }};
}}

const byId = new Map();
const reg = (id, opts) => {{ const el = makeEl(id, opts); byId.set(id, el); return el; }};

const listEl = reg('list');
const msgEl = reg('msg');
const catFilter = reg('cat_filter');
const jfBox = reg('jf_auto_japanese');
const jfMsg = reg('jf_pref_msg');
const lkKey = reg('lk_key', {{ value: 'anime:konosuba' }});
const lkTitle = reg('lk_title', {{ value: 'このすば' }});
const lkType = reg('lk_type', {{ value: 'anime' }});
const lkTadoku = reg('lk_tadoku', {{ value: '' }});
const lkAlias = reg('lk_alias', {{ value: 'KonoSuba' }});
const lkAliases = reg('lk_aliases', {{ value: '' }});
const lkRelink = reg('lk_relink', {{ checked: true }});
const linkBtn = reg('btn-link-alias', {{ textContent: 'Save link' }});

const fieldEls = [
  makeEl('', {{ value: '葬送のフリーレン', dataset: {{ k: 'anime:frieren', f: 'display_title' }} }}),
  makeEl('', {{ value: 'anime', dataset: {{ k: 'anime:frieren', f: 'content_type' }} }}),
  makeEl('', {{ value: 'auto', dataset: {{ k: 'anime:frieren', f: 'tadoku_override' }} }}),
  makeEl('', {{ value: 'minutes', dataset: {{ k: 'anime:frieren', f: 'default_unit' }} }}),
  makeEl('', {{ value: 'Frieren', dataset: {{ k: 'anime:frieren', f: 'aliases' }} }}),
  makeEl('', {{ value: '', dataset: {{ k: 'anime:frieren', f: 'notes' }} }}),
];

let catalogFail = true;
let nextPatchDef = null;
let nextRelinkDef = null;
let nextLinkDef = null;
const fetchCalls = [];

async function mockFetch(url, init = {{}}) {{
  const method = (init && init.method) || 'GET';
  fetchCalls.push({{ url: String(url), method }});
  if (url === '/api/jellyfin/preferences') {{
    return {{ ok: true, status: 200, async json() {{ return {{ auto_japanese: true }}; }} }};
  }}
  if (url === '/api/catalog' && method === 'GET') {{
    if (catalogFail) {{
      return {{
        ok: false,
        status: 503,
        async text() {{ return JSON.stringify({{ detail: 'catalog db offline' }}); }},
        async json() {{ return {{ detail: 'catalog db offline' }}; }},
      }};
    }}
    return {{
      ok: true,
      status: 200,
      async json() {{
        return [
          {{
            series_key: 'anime:frieren',
            display_title: '葬送のフリーレン',
            content_type: 'anime',
            tadoku_override: 'auto',
            default_unit: 'minutes',
            aliases: 'Frieren',
            notes: '',
          }},
        ];
      }},
    }};
  }}
  if (url.startsWith('/api/catalog/') && method === 'PATCH') {{
    if (nextPatchDef) {{ const d = nextPatchDef; nextPatchDef = null; return d.promise; }}
    return {{ ok: true, status: 200, async text() {{ return '{{}}'; }}, async json() {{ return {{}}; }} }};
  }}
  if (url.endsWith('/relink') && method === 'POST') {{
    if (nextRelinkDef) {{ const d = nextRelinkDef; nextRelinkDef = null; return d.promise; }}
    return {{ ok: true, status: 200, async json() {{ return {{ updated: 2, tadoku_updated: 1 }}; }} }};
  }}
  if (url === '/api/catalog/link' && method === 'POST') {{
    if (nextLinkDef) {{ const d = nextLinkDef; nextLinkDef = null; return d.promise; }}
    return {{ ok: true, status: 200, async json() {{ return {{ created: true, relink: {{ updated: 1 }} }}; }} }};
  }}
  return {{ ok: false, status: 404, async text() {{ return 'not found'; }} }};
}}

const sandbox = {{
  window: {{
    litEsc(s) {{
      return String(s ?? '').replace(/[&<>"']/g, c => ({{ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }}[c]));
    }},
  }},
  document: {{
    getElementById(id) {{ return byId.get(id) || null; }},
    querySelectorAll(sel) {{
      if (sel === '[data-k][data-f]') return fieldEls;
      return [];
    }},
  }},
  fetch: mockFetch,
  encodeURIComponent,
  JSON,
  Array,
  String,
  Error,
  Promise,
  console,
}};

async function run() {{
  vm.runInNewContext({cat_script_json}, sandbox);
  await new Promise(r => setImmediate(r));
  await new Promise(r => setImmediate(r));

  // 1. Non-OK /api/catalog response renders honest role="alert" + #btn-catalog-retry (NOT empty state!)
  assert.match(listEl.innerHTML, /role="alert"/);
  assert.match(listEl.innerHTML, /catalog db offline/);
  assert.match(listEl.innerHTML, /id="btn-catalog-retry"/);
  assert.doesNotMatch(listEl.innerHTML, /No catalog rows yet/);

  // Typing filter during load error must NOT clobber error banner into empty state
  sandbox.filterCatalog();
  assert.match(listEl.innerHTML, /id="btn-catalog-retry"/);

  // 2. Retrying load() after server recovers renders table with select aria-labels & /logs?series_key= link
  catalogFail = false;
  await sandbox.load();
  assert.match(listEl.innerHTML, /aria-label="Content type for 葬送のフリーレン"/);
  assert.match(listEl.innerHTML, /aria-label="Tadoku mode for 葬送のフリーレン"/);
  assert.match(listEl.innerHTML, /aria-label="Default unit for 葬送のフリーレン"/);
  assert.match(listEl.innerHTML, /<a class="cat-logs-link" href="\/logs\?series_key=anime%3Afrieren"[^>]*>Logs →<\/a>/);

  // 3. saveRow: busy lock, re-entrancy guard, HTTP error + network error finally recovery
  const saveBtn = makeEl('', {{ textContent: 'Save' }});
  const patchDef = deferred();
  nextPatchDef = patchDef;
  const patchBefore = fetchCalls.filter(c => c.method === 'PATCH').length;
  const saveP = sandbox.saveRow('anime:frieren', saveBtn);
  assert.equal(saveBtn.disabled, true);
  assert.equal(saveBtn.getAttribute('aria-busy'), 'true');
  assert.equal(saveBtn.textContent, 'Saving…');
  await sandbox.saveRow('anime:frieren', saveBtn);
  assert.equal(fetchCalls.filter(c => c.method === 'PATCH').length, patchBefore + 1);
  patchDef.resolve({{ ok: false, status: 500, async text() {{ return JSON.stringify({{ detail: 'sheets error' }}); }} }});
  await saveP;
  assert.equal(saveBtn.disabled, false);
  assert.equal(saveBtn.getAttribute('aria-busy'), null);
  assert.equal(saveBtn.textContent, 'Save');
  assert.match(msgEl.textContent, /sheets error/);
  assert.equal(msgEl.getAttribute('role'), 'alert');

  // 4. relink: busy lock + network error recovery in finally
  const relinkBtn = makeEl('', {{ textContent: 'Relink' }});
  const relinkPatchDef = deferred();
  nextPatchDef = relinkPatchDef;
  const relinkP = sandbox.relink('anime:frieren', relinkBtn);
  assert.equal(relinkBtn.disabled, true);
  assert.equal(relinkBtn.getAttribute('aria-busy'), 'true');
  assert.equal(relinkBtn.textContent, 'Relinking…');
  relinkPatchDef.reject(new Error('timeout'));
  await relinkP;
  assert.equal(relinkBtn.disabled, false);
  assert.equal(relinkBtn.getAttribute('aria-busy'), null);
  assert.equal(relinkBtn.textContent, 'Relink');
  assert.match(msgEl.textContent, /timeout/);

  // 5. linkAlias: busy lock + HTTP error recovery in finally
  const linkDef = deferred();
  nextLinkDef = linkDef;
  const linkP = sandbox.linkAlias(linkBtn);
  assert.equal(linkBtn.disabled, true);
  assert.equal(linkBtn.getAttribute('aria-busy'), 'true');
  assert.equal(linkBtn.textContent, 'Linking…');
  linkDef.resolve({{ ok: false, status: 400, async text() {{ return JSON.stringify({{ detail: 'duplicate alias' }}); }} }});
  await linkP;
  assert.equal(linkBtn.disabled, false);
  assert.equal(linkBtn.getAttribute('aria-busy'), null);
  assert.equal(linkBtn.textContent, 'Save link');
  assert.match(msgEl.textContent, /duplicate alias/);
  assert.equal(msgEl.getAttribute('role'), 'alert');

  console.log('CATALOG_VM_OK');
}}

run().catch(err => {{ console.error(err); process.exit(1); }});
"""
    res = subprocess.run(["node", "-e", vm_harness], capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"/catalog VM test failed:\n{res.stderr}"
    assert res.stdout.strip() == "CATALOG_VM_OK"

