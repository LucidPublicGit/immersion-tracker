"""Tests for Improvement #5: /race functional fixes, unified unsubmitted points, and WCAG 2.2 accessibility."""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.api.race_context import compute_race_context
from app.core.config import AppYamlConfig
from app.db.session import get_engine, init_db, reset_engine
from app.web.momentum_ui import MOMENTUM_CSS, MOMENTUM_JS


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


def test_race_context_exposes_scoring_rates_and_respects_config(client, tmp_path, monkeypatch):
    resp = client.get("/api/contest/race-context")
    assert resp.status_code == 200
    body = resp.json()

    assert "scoring_rates" in body
    rates = body["scoring_rates"]
    assert rates["listening_minutes"] == pytest.approx(0.4)
    assert rates["reading_characters"] == pytest.approx(0.0025)
    assert rates["manga_pages"] == pytest.approx(0.2)
    assert rates["reading_pages"] == pytest.approx(1.0)
    assert rates["audiobook_minutes"] == pytest.approx(0.4)
    # Existing fields preserved
    assert "unsubmitted" in body
    assert "total_unsubmitted_score" in body["unsubmitted"]

    # Custom tadoku_scores overrides flow through rules.estimate_score cleanly
    db_path = tmp_path / "rates_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    reset_engine()
    init_db()
    from sqlalchemy.orm import sessionmaker

    SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        custom_cfg = AppYamlConfig(
            tadoku_scores={
                "listening": {"minutes": 0.5},
                "reading": {"characters": 0.005, "comic_pages": 0.3, "pages": 1.2},
            }
        )
        ctx = compute_race_context(
            db,
            now=datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc),
            cfg=custom_cfg,
        )
        cr = ctx["scoring_rates"]
        assert cr["listening_minutes"] == pytest.approx(0.5)
        assert cr["audiobook_minutes"] == pytest.approx(0.5)
        assert cr["reading_characters"] == pytest.approx(0.005)
        assert cr["manga_pages"] == pytest.approx(0.3)
        assert cr["reading_pages"] == pytest.approx(1.2)
    finally:
        db.close()
        reset_engine()


def test_race_page_html_wcag_and_scripts_pass_node_check(client, tmp_path):
    resp = client.get("/race")
    assert resp.status_code == 200
    html = resp.text

    # Standing rule: /progress stays hidden from topbar
    assert 'href="/progress"' not in html
    assert "href='/progress'" not in html

    # AC-3 & AC-4 required landmarks / ARIA attributes
    assert re.search(
        r'<input[^>]*id="race-search"[^>]*aria-label="Filter runners"', html
    ), "#race-search must have aria-label"
    assert re.search(
        r'<div[^>]*id="race-error"[^>]*role="alert"', html
    ), "#race-error must have role='alert'"
    assert 'id="race-chart-summary"' in html
    assert 'id="race-chart-summary-body"' in html
    assert html.index('id="race-canvas"') < html.index('id="race-chart-summary"')

    # AC-2 Inbox link, medium selector, chart mode toggle buttons with aria-pressed
    assert "Open Inbox" in html
    assert 'id="race-inbox-link"' in html
    assert 'href="/queue"' in html
    assert 'id="target-medium-select"' in html
    assert 'data-chart-mode="top5" aria-pressed="true"' in html
    assert 'data-chart-mode="top12" aria-pressed="false"' in html

    # AC-4: NO nested interactive <tr tabindex="0"> wrapping .btn-pin-me
    assert 'tabindex="0"' not in re.findall(r"<tr[^>]*>", MOMENTUM_JS)
    assert '<tr class="${rowCls}" data-uid="${uid}" tabindex="0">' not in MOMENTUM_JS
    assert 'class="race-runner-btn' in MOMENTUM_JS

    # AC-4: .btn-pin-me must NOT have min-height: 0 regression in MOMENTUM_CSS
    pin_rule = re.search(r"\.btn-pin-me\s*\{([^}]+)\}", MOMENTUM_CSS)
    assert pin_rule, "Missing .btn-pin-me CSS rule"
    pin_css = pin_rule.group(1)
    assert "min-height: 0" not in pin_css
    assert "min-height: 24px" in pin_css
    assert "min-width: 24px" in pin_css

    # Every inline script in GET /race must pass node --check
    scripts = _extract_inline_scripts(html)
    assert scripts, "Expected inline scripts on /race"
    for idx, body in enumerate(scripts):
        script_file = tmp_path / f"race_script_{idx}.js"
        script_file.write_text(body, encoding="utf-8")
        proc = subprocess.run(
            ["node", "--check", str(script_file)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"node --check failed for /race script #{idx}: {proc.stderr}"


def _run_node_harness(script_body: str, tmp_path: Path) -> str:
    js_path = tmp_path / "momentum.js"
    js_path.write_text(MOMENTUM_JS, encoding="utf-8")
    harness_path = tmp_path / "harness.js"
    harness_path.write_text(script_body, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(harness_path), str(js_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Node VM test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout


_SHARED_DOM_HARNESS_PRELUDE = r"""
const fs = require('fs');
const jsPath = process.argv[2];
const src = fs.readFileSync(jsPath, 'utf8');

const store = new Map();
global.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
};
global.CSS = { escape: (s) => String(s) };
global.requestAnimationFrame = (fn) => fn();

const elems = new Map();
const allRegistered = [];

function parseRenderedNodes(html, container) {
  // Lightweight HTML element parser for rendered buttons/rows/trs with attributes
  const nodes = [];
  const tagRe = /<(div|button|tr|a|select|option)\b([^>]*)>([\s\S]*?)(?:<\/\1>|(?=<(?:div|button|tr)\b))/gi;
  let m;
  while ((m = tagRe.exec(String(html || '')))) {
    const tag = m[1].toUpperCase();
    const attrStr = m[2] || '';
    const attrs = new Map();
    const aRe = /([a-zA-Z0-9_-]+)(?:="([^"]*)")?/g;
    let am;
    while ((am = aRe.exec(attrStr))) {
      attrs.set(am[1], am[2] !== undefined ? am[2] : '');
    }
    const clsSet = new Set(String(attrs.get('class') || '').split(/\s+/).filter(Boolean));
    const node = {
      tagName: tag,
      id: attrs.get('id') || '',
      innerHTML: m[3] || '',
      textContent: String(m[3] || '').replace(/<[^>]+>/g, ''),
      _attrs: attrs,
      _classes: clsSet,
      _listeners: new Map(),
      _parent: container,
      classList: {
        toggle: (c, on) => {
          if (on === undefined) {
            if (clsSet.has(c)) clsSet.delete(c);
            else clsSet.add(c);
          } else if (on) clsSet.add(c);
          else clsSet.delete(c);
        },
        add: (c) => clsSet.add(c),
        remove: (c) => clsSet.delete(c),
        contains: (c) => clsSet.has(c),
      },
      setAttribute(k, v) { attrs.set(k, String(v)); },
      getAttribute(k) { return attrs.has(k) ? attrs.get(k) : null; },
      removeAttribute(k) { attrs.delete(k); },
      addEventListener(ev, fn) {
        if (!this._listeners.has(ev)) this._listeners.set(ev, []);
        this._listeners.get(ev).push(fn);
      },
      closest(sel) {
        const parts = sel.split(',').map(s => s.trim());
        for (const p of parts) {
          if (matchesSimple(node, p)) return node;
        }
        return null;
      },
    };
    nodes.push(node);
  }
  return nodes;
}

function matchesSimple(el, sel) {
  if (!el || !sel) return false;
  // Support tag.class[attr="val"] or .class[attr] or #id or [attr]
  let rest = sel.trim();
  if (rest.startsWith('#')) {
    return el.id === rest.slice(1);
  }
  const attrMatches = [];
  rest = rest.replace(/\[([^\]=]+)(?:="([^"]*)")?\]/g, (_, k, v) => {
    attrMatches.push([k.trim(), v]);
    return '';
  });
  const classMatches = [];
  rest = rest.replace(/\.([a-zA-Z0-9_-]+)/g, (_, c) => {
    classMatches.push(c);
    return '';
  });
  const tagWanted = rest.trim().toUpperCase();
  if (tagWanted && el.tagName !== tagWanted) return false;
  for (const c of classMatches) {
    if (!el.classList || !el.classList.contains(c)) return false;
  }
  for (const [k, v] of attrMatches) {
    const actual = el.getAttribute ? el.getAttribute(k) : null;
    if (actual === null) return false;
    if (v !== undefined && actual !== v) return false;
  }
  return true;
}

function makeEl(id, tag = 'div', extraAttrs = {}) {
  const attrs = new Map(Object.entries(extraAttrs));
  const clsSet = new Set(String(extraAttrs.class || '').split(/\s+/).filter(Boolean));
  let _innerHTML = '';
  let _parsed = [];
  const el = {
    id,
    tagName: tag.toUpperCase(),
    get innerHTML() { return _innerHTML; },
    set innerHTML(v) {
      _innerHTML = String(v || '');
      _parsed = parseRenderedNodes(_innerHTML, el);
    },
    _getParsed() { return _parsed; },
    textContent: '',
    value: '',
    checked: false,
    disabled: false,
    hidden: false,
    open: false,
    title: '',
    style: {},
    children: [],
    parentNode: null,
    nextSibling: null,
    _attrs: attrs,
    _classes: clsSet,
    _listeners: new Map(),
    classList: {
      toggle: (c, on) => {
        if (on === undefined) {
          if (clsSet.has(c)) clsSet.delete(c);
          else clsSet.add(c);
        } else if (on) clsSet.add(c);
        else clsSet.delete(c);
      },
      add: (c) => clsSet.add(c),
      remove: (c) => clsSet.delete(c),
      contains: (c) => clsSet.has(c),
    },
    setAttribute(k, v) { attrs.set(k, String(v)); },
    getAttribute(k) { return attrs.has(k) ? attrs.get(k) : null; },
    removeAttribute(k) { attrs.delete(k); },
    closest(sel) {
      const parts = sel.split(',').map(s => s.trim());
      for (const p of parts) {
        if (matchesSimple(el, p)) return el;
      }
      return null;
    },
    addEventListener(ev, fn) {
      if (!this._listeners.has(ev)) this._listeners.set(ev, []);
      this._listeners.get(ev).push(fn);
    },
    dispatch(ev, payload) {
      const fns = this._listeners.get(ev) || [];
      fns.forEach(fn => fn(payload || { target: el, preventDefault() {}, stopPropagation() {} }));
    },
    querySelectorAll(sel) {
      return _parsed.filter(n => sel.split(',').some(p => matchesSimple(n, p)));
    },
    querySelector(sel) {
      return this.querySelectorAll(sel)[0] || null;
    },
    appendChild(child) {
      child.parentNode = this;
      if (this.children.length) this.children[this.children.length - 1].nextSibling = child;
      this.children.push(child);
      if (child.id) elems.set(child.id, child);
      const ids = String(child.innerHTML || '').match(/id="([^"]+)"/g) || [];
      ids.forEach(m => {
        const cid = m.slice(4, -1);
        if (!elems.has(cid)) elems.set(cid, makeEl(cid));
      });
      return child;
    },
    insertBefore(child) { return this.appendChild(child); },
    getBoundingClientRect() { return { width: 640, height: 300, left: 0, top: 0 }; },
    parentElement: { getBoundingClientRect() { return { width: 640, height: 300 }; } },
    getContext() {
      return {
        setTransform() {}, clearRect() {}, fillRect() {}, beginPath() {},
        moveTo() {}, lineTo() {}, stroke() {}, fillText() {}, setLineDash() {},
        arc() {}, fill() {}, measureText: (t) => ({ width: String(t).length * 6 }),
      };
    },
  };
  if (id) elems.set(id, el);
  allRegistered.push(el);
  return el;
}

const sbSection = makeEl('', 'section', { class: 'race-scoreboard' });
const raceMain = makeEl('race-main', 'div');
raceMain.appendChild(sbSection);
[
  'race-error', 'race-loading', 'btn-refresh', 'race-title', 'race-sub',
  'stat-days', 'stat-runners', 'stat-asof', 'race-pulse-line',
  'race-hl-bar', 'race-scoreboard', 'race-you-line', 'cache-meta',
  'band-heating', 'band-cooling', 'band-catching',
  'proj-summary', 'proj-podium', 'proj-movers',
  'chart-mode-group', 'chart-legend', 'race-chart-summary', 'race-chart-summary-body',
  'race-tbody', 'race-canvas', 'chart-tip', 'race-chart-fold', 'race-table-fold',
].forEach(id => makeEl(id));
elems.get('race-chart-fold').open = false;
elems.get('race-table-fold').open = false;
elems.get('race-hl-bar').hidden = true;

// Populate chart mode buttons in chart-mode-group
const modeButtons = [
  makeEl('', 'button', { class: 'chart-mode-btn on', 'data-chart-mode': 'top5', 'aria-pressed': 'true' }),
  makeEl('', 'button', { class: 'chart-mode-btn', 'data-chart-mode': 'top12', 'aria-pressed': 'false' }),
  makeEl('', 'button', { class: 'chart-mode-btn', 'data-chart-mode': 'heating', 'aria-pressed': 'false' }),
  makeEl('', 'button', { class: 'chart-mode-btn', 'data-chart-mode': 'all', 'aria-pressed': 'false' }),
];

function collectAllNodes() {
  const out = [...allRegistered, ...modeButtons];
  for (const el of allRegistered) {
    for (const n of el._getParsed()) out.push(n);
  }
  return out;
}

let litEscCalls = 0;
global.document = {
  getElementById: (id) => elems.get(id) || null,
  createElement: (tag) => makeEl('', tag),
  querySelector: (sel) => {
    if (sel === '.race-scoreboard') return sbSection;
    return collectAllNodes().find(n => sel.split(',').some(p => matchesSimple(n, p))) || null;
  },
  querySelectorAll: (sel) => {
    const parts = sel.split(',').map(s => s.trim());
    return collectAllNodes().filter(n => parts.some(p => matchesSimple(n, p)));
  },
  addEventListener: () => {},
  activeElement: null,
};
global.window = {
  RACE_ME: { username: '' },
  addEventListener: () => {},
  devicePixelRatio: 1,
  litEsc: (s) => {
    litEscCalls += 1;
    return String(s ?? '').replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  },
};
Date.now = () => Date.parse('2026-06-20T23:59:59Z');
"""


def test_race_top5_legend_and_unsubmitted_consistency_via_node(tmp_path):
    script = _SHARED_DOM_HARNESS_PRELUDE + r"""
const momentumPayload = {
  contest: { id: 'c1', title: 'June Race', start: '2026-06-01', end: '2026-06-30' },
  summary: { participant_count: 8, total_score: 2600, as_of: '2026-06-20' },
  cache: { hit: true, age_seconds: 15, refreshing: false },
  users: [
    { user_id: 'u1', display_name: 'One', rank: 1, score: 500, velocity_7d: 20, velocity_30d: 18, acceleration: 2, momentum: 'steady', color: '#c45c26', sparkline: [1] },
    { user_id: 'u2', display_name: 'Two', rank: 2, score: 450, velocity_7d: 15, velocity_30d: 15, acceleration: 0, momentum: 'steady', color: '#2a5278', sparkline: [1] },
    { user_id: 'u3', display_name: 'Three', rank: 3, score: 400, velocity_7d: 12, velocity_30d: 12, acceleration: 0, momentum: 'steady', color: '#2f6b3a', sparkline: [1] },
    { user_id: 'u4', display_name: 'Four', rank: 4, score: 350, velocity_7d: 10, velocity_30d: 10, acceleration: 0, momentum: 'steady', color: '#8b3a62', sparkline: [1] },
    { user_id: 'u5', display_name: 'Five', rank: 5, score: 300, velocity_7d: 9, velocity_30d: 9, acceleration: 0, momentum: 'steady', color: '#9a6b12', sparkline: [1] },
    { user_id: 'u6', display_name: 'Six', rank: 6, score: 260, velocity_7d: 8, velocity_30d: 8, acceleration: 0, momentum: 'steady', color: '#1a5c7a', sparkline: [1] },
    { user_id: 'u-me', display_name: 'Lucid', rank: 7, score: 240, velocity_7d: 20, velocity_30d: 10, acceleration: 10, momentum: 'heating', gap_above: 20, days_to_catch: 1.7, color: '#2dd4bf', sparkline: [1] },
    { user_id: 'u8', display_name: 'Eight', rank: 8, score: 120, velocity_7d: 2, velocity_30d: 10, acceleration: -8, momentum: 'cooling', color: '#a33a32', sparkline: [1] },
  ],
  chart: [
    { user_id: 'u1', series: [{ date: '2026-06-19', cumulative: 480 }, { date: '2026-06-20', cumulative: 500 }] },
    { user_id: 'u2', series: [{ date: '2026-06-19', cumulative: 435 }, { date: '2026-06-20', cumulative: 450 }] },
    { user_id: 'u3', series: [{ date: '2026-06-19', cumulative: 388 }, { date: '2026-06-20', cumulative: 400 }] },
    { user_id: 'u4', series: [{ date: '2026-06-19', cumulative: 340 }, { date: '2026-06-20', cumulative: 350 }] },
    { user_id: 'u5', series: [{ date: '2026-06-19', cumulative: 291 }, { date: '2026-06-20', cumulative: 300 }] },
    { user_id: 'u6', series: [{ date: '2026-06-19', cumulative: 252 }, { date: '2026-06-20', cumulative: 260 }] },
    { user_id: 'u-me', series: [{ date: '2026-06-19', cumulative: 220 }, { date: '2026-06-20', cumulative: 240 }] },
    { user_id: 'u8', series: [{ date: '2026-06-19', cumulative: 118 }, { date: '2026-06-20', cumulative: 120 }] },
  ],
  highlights: {
    heating: [{ user_id: 'u-me', display_name: 'Lucid', rank: 7, score: 240, acceleration: 10, velocity_7d: 20, avatar_url: '' }],
    cooling: [{ user_id: 'u8', display_name: 'Eight', rank: 8, score: 120, acceleration: -8, velocity_7d: 2, momentum: 'cooling', avatar_url: '' }],
    catching_up: [{ user_id: 'u-me', display_name: 'Lucid', rank: 7, score: 240, gap_above: 20, days_to_catch: 1.7, avatar_url: '' }],
  },
};

const raceContextPayload = {
  contest_id: 'c1',
  contest_end: '2026-06-30',
  contest_language: 'jpn',
  contest_active_today: true,
  me_user_id: null,
  scoring_rates: {
    listening_minutes: 0.4,
    reading_characters: 0.0025,
    manga_pages: 0.2,
    reading_pages: 1.0,
    audiobook_minutes: 0.4,
  },
  unsubmitted: {
    queue_score: 50,
    queue_count: 2,
    buffers: { included: true, gsm_score: 10, hoshi_score: 10, abs_score: 10, total_buffer_score: 30 },
    total_unsubmitted_score: 80,
  },
};

global.fetch = async (url) => ({
  ok: true,
  status: 200,
  json: async () => (url.includes('race-context') ? raceContextPayload : momentumPayload),
  text: async () => '',
});

eval(src);

setTimeout(() => {
  try {
    if (litEscCalls <= 0) throw new Error('Expected window.litEsc to be used for escaping');

    // Open chart fold so drawChart populates canvas._plot
    elems.get('race-chart-fold').open = true;
    window.Race.setMode('top5');

    // 1. Default top5 (no pinned me, no hl): legend MUST match plotted Top 5 ONLY
    const chipsTop5 = elems.get('chart-legend').querySelectorAll('button.legend-chip');
    if (chipsTop5.length !== 5) {
      throw new Error('Expected exactly 5 legend chips in top5 mode, got ' + chipsTop5.length);
    }
    const chipIdsTop5 = chipsTop5.map(c => c.getAttribute('data-uid'));
    if (chipIdsTop5.join(',') !== 'u1,u2,u3,u4,u5') {
      throw new Error('Unexpected top5 legend UIDs: ' + chipIdsTop5.join(','));
    }
    if (!chipsTop5.every(c => c.classList.contains('on') && c.getAttribute('aria-pressed') === 'true')) {
      throw new Error('All top5 legend chips should start .on with aria-pressed="true"');
    }
    // 1b. Hovering an existing legend chip highlights it in-place without destroying the button DOM node
    const chipU3Before = chipsTop5.find(c => c.getAttribute('data-uid') === 'u3');
    window.Race.hl('u3', false);
    const chipU3After = elems.get('chart-legend').querySelectorAll('button.legend-chip').find(c => c.getAttribute('data-uid') === 'u3');
    if (chipU3After !== chipU3Before) {
      throw new Error('Hover highlight tore down and recreated legend chip DOM node');
    }
    if (!chipU3After.classList.contains('hl')) {
      throw new Error('Hover highlight did not apply .hl class to existing legend chip');
    }
    window.Race.clearHl();
    const plotTop5 = elems.get('race-canvas')._plot.seriesList.map(s => s.u.user_id);
    if (plotTop5.join(',') !== 'u1,u2,u3,u4,u5') {
      throw new Error('Plotted series should match top5 legend exactly: ' + plotTop5.join(','));
    }

    // 2. Click legend chip u2 -> toggles .off, aria-pressed="false", removes from plotted series & summary table
    const chipU2 = chipsTop5.find(c => c.getAttribute('data-uid') === 'u2');
    elems.get('chart-legend').dispatch('click', { target: chipU2 });
    const chipsAfterHide = elems.get('chart-legend').querySelectorAll('button.legend-chip');
    const hiddenU2 = chipsAfterHide.find(c => c.getAttribute('data-uid') === 'u2');
    if (!hiddenU2.classList.contains('off') || hiddenU2.getAttribute('aria-pressed') !== 'false') {
      throw new Error('Clicking legend chip u2 did not toggle .off and aria-pressed="false"');
    }
    const plotAfterHide = elems.get('race-canvas')._plot.seriesList.map(s => s.u.user_id);
    if (plotAfterHide.includes('u2') || plotAfterHide.length !== 4) {
      throw new Error('u2 should be removed from plotted series: ' + plotAfterHide.join(','));
    }
    if (elems.get('race-chart-summary-body').innerHTML.includes('Two')) {
      throw new Error('Hidden runner u2 should not appear in accessible chart summary table');
    }

    // 3. Switch mode to 'all' via mode button -> syncs aria-pressed and shows all 8 runners
    const btnAll = modeButtons.find(b => b.getAttribute('data-chart-mode') === 'all');
    elems.get('chart-mode-group').dispatch('click', { target: btnAll });
    if (btnAll.getAttribute('aria-pressed') !== 'true' || modeButtons[0].getAttribute('aria-pressed') !== 'false') {
      throw new Error('Chart mode buttons did not sync aria-pressed');
    }
    if (elems.get('chart-legend').querySelectorAll('button.legend-chip').length !== 8) {
      throw new Error('All mode should show 8 legend chips');
    }

    // 4. Switch back to top5 and pin u-me (#7 outside Top 5) -> Top 5 + u-me = 6 in BOTH legend & chart
    window.Race.setMode('top5');
    window.Race.pinMe('u-me');
    const chipsWithMe = elems.get('chart-legend').querySelectorAll('button.legend-chip').map(c => c.getAttribute('data-uid'));
    if (chipsWithMe.join(',') !== 'u1,u2,u3,u4,u5,u-me') {
      throw new Error('Expected Top 5 + pinned me in legend, got: ' + chipsWithMe.join(','));
    }
    const plotWithMe = elems.get('race-canvas')._plot.seriesList.map(s => s.u.user_id);
    if (plotWithMe.join(',') !== 'u1,u2,u3,u4,u5,u-me') {
      throw new Error('Expected Top 5 + pinned me in chart, got: ' + plotWithMe.join(','));
    }

    // 5. Toggle #chk-include-unsubmitted ON (+80 pts -> u-me jumps #7 -> #5 with 320 pts)
    window.Race.setIncludeUnsubmitted(true);

    // Chart series for u-me must have latest point = 320 (240 + 80), and projected tail starting at 320
    const plotUnsub = elems.get('race-canvas')._plot.seriesList;
    const meSeries = plotUnsub.find(s => s.u.user_id === 'u-me');
    if (!meSeries) throw new Error('u-me missing from plotted chart after includeUnsubmitted');
    if (meSeries.u.rank !== 5 || meSeries.u.score !== 320) {
      throw new Error(`Expected u-me rank 5 / score 320 on chart, got #${meSeries.u.rank} / ${meSeries.u.score}`);
    }
    const lastHist = meSeries.pts[meSeries.pts.length - 1];
    if (lastHist.cumulative !== 320) {
      throw new Error('Expected latest chart point cumulative=320 with unsubmitted points, got ' + lastHist.cumulative);
    }
    const firstProj = meSeries.proj[0];
    if (firstProj.cumulative !== 340) {
      throw new Error('Expected projected tail to start from 320 + 20 = 340, got ' + firstProj.cumulative);
    }
    // Raw snapshot chart must NOT be mutated
    const rawMeLast = momentumPayload.chart.find(c => c.user_id === 'u-me').series[1].cumulative;
    if (rawMeLast !== 240) {
      throw new Error('Raw chart payload was mutated! Expected 240, got ' + rawMeLast);
    }

    // Legend must show u-me at #5 (and top5 pool now has u1,u2,u3,u4,u-me = 5 items!)
    const legendHtml = elems.get('chart-legend').innerHTML;
    if (!legendHtml.includes('#5 Lucid')) {
      throw new Error('Legend did not update u-me to effective rank #5: ' + legendHtml);
    }
    const legendUidsAfterJump = elems.get('chart-legend').querySelectorAll('button.legend-chip').map(c => c.getAttribute('data-uid'));
    if (legendUidsAfterJump.join(',') !== 'u1,u2,u3,u4,u-me') {
      throw new Error('Expected top5 legend after u-me jumps to #5 to be u1..u4,u-me, got: ' + legendUidsAfterJump.join(','));
    }

    // Highlights must ALSO reflect effectiveUsers() (#5 · 320 pts, gap 30, 3d catch-up vs #4)
    const heatingHtml = elems.get('band-heating').innerHTML;
    if (!heatingHtml.includes('#5 · 320 pts')) {
      throw new Error('Heating band did not reflect effectiveUsers() (#5 · 320 pts): ' + heatingHtml);
    }
    const catchingHtml = elems.get('band-catching').innerHTML;
    if (!catchingHtml.includes('#5 · 320 pts') || !catchingHtml.includes('gap 30') || !catchingHtml.includes('3d')) {
      throw new Error('Catching band did not update gap/days from effectiveUsers(): ' + catchingHtml);
    }

    // Accessible chart summary table must reflect effective #5 & 320
    const summaryHtml = elems.get('race-chart-summary-body').innerHTML;
    if (!summaryHtml.includes('#5 (↑2)') || !summaryHtml.includes('320 (+80)') && !summaryHtml.includes('320.0 (+80.0)') && !summaryHtml.includes('320')) {
      throw new Error('Accessible chart summary table missing updated unsubmitted row: ' + summaryHtml);
    }

    // 6. Toggling unsubmitted OFF restores 240 cleanly across chart & highlights
    window.Race.setIncludeUnsubmitted(false);
    const meSeriesOff = elems.get('race-canvas')._plot.seriesList.find(s => s.u.user_id === 'u-me');
    if (meSeriesOff.pts[meSeriesOff.pts.length - 1].cumulative !== 240) {
      throw new Error('Expected chart latest point restored to 240 after unchecking unsubmitted');
    }
    if (!elems.get('band-heating').innerHTML.includes('#7 · 240 pts')) {
      throw new Error('Expected Heating band restored to #7 · 240 pts');
    }

    console.log('TOP5_AND_UNSUB_OK');
  } catch (err) {
    console.error(err);
    process.exit(1);
  }
}, 50);
"""
    out = _run_node_harness(script, tmp_path)
    assert "TOP5_AND_UNSUB_OK" in out


def test_race_scoreboard_highlight_pin_inbox_mediums_refresh_and_error_retry_via_node(tmp_path):
    script = _SHARED_DOM_HARNESS_PRELUDE + r"""
let fetchCount = 0;
let nextMode = 'ok';
let pendingResolvers = [];

const momentumPayload = {
  contest: { id: 'c1', title: 'June Race', start: '2026-06-01', end: '2026-06-30' },
  summary: { participant_count: 3, total_score: 900, as_of: '2026-06-20' },
  cache: { hit: true, age_seconds: 10, refreshing: false },
  users: [
    { user_id: 'u1', display_name: 'Alpha', rank: 1, score: 400, velocity_7d: 15, velocity_30d: 12, acceleration: 3, momentum: 'steady', color: '#c45c26', sparkline: [1] },
    { user_id: 'u2', display_name: 'Beta', rank: 2, score: 300, velocity_7d: 10, velocity_30d: 10, acceleration: 0, momentum: 'steady', color: '#2a5278', sparkline: [1] },
    { user_id: 'u3', display_name: 'Gamma', rank: 3, score: 200, velocity_7d: 8, velocity_30d: 8, acceleration: 0, momentum: 'steady', color: '#2f6b3a', sparkline: [1] },
  ],
  chart: [
    { user_id: 'u1', series: [{ date: '2026-06-20', cumulative: 400 }] },
    { user_id: 'u2', series: [{ date: '2026-06-20', cumulative: 300 }] },
    { user_id: 'u3', series: [{ date: '2026-06-20', cumulative: 200 }] },
  ],
  highlights: { heating: [], cooling: [], catching_up: [] },
};

const raceContextPayload = {
  contest_id: 'c1',
  contest_end: '2026-06-30',
  contest_language: 'jpn',
  contest_active_today: true,
  me_user_id: null,
  scoring_rates: {
    listening_minutes: 0.5,
    reading_characters: 0.004,
    manga_pages: 0.25,
    reading_pages: 1.0,
    audiobook_minutes: 0.6,
  },
  unsubmitted: {
    queue_score: 20,
    queue_count: 3,
    buffers: { included: true, gsm_score: 0, hoshi_score: 0, abs_score: 0, total_buffer_score: 0 },
    total_unsubmitted_score: 20,
  },
};

global.fetch = (url) => {
  fetchCount += 1;
  if (nextMode === 'pending-refresh') {
    return new Promise((resolve) => {
      pendingResolvers.push(() => resolve({
        ok: true,
        status: 200,
        json: async () => (url.includes('race-context') ? raceContextPayload : momentumPayload),
        text: async () => '',
      }));
    });
  }
  if (nextMode === 'fail' && url.includes('momentum')) {
    return Promise.resolve({
      ok: false,
      status: 503,
      text: async () => 'upstream down',
    });
  }
  return Promise.resolve({
    ok: true,
    status: 200,
    json: async () => (url.includes('race-context') ? raceContextPayload : momentumPayload),
    text: async () => '',
  });
};

eval(src);

setTimeout(async () => {
  try {
    // 1. Inbox link visible when queue_count > 0
    const inboxLink = elems.get('race-inbox-link');
    if (!inboxLink || inboxLink.hidden !== false) {
      throw new Error('Expected #race-inbox-link visible when pending items exist');
    }

    // 2. Unpinned Target Rank Calculator shows inline "Pin yourself" dropdown (#target-pin-select)
    const calcInitial = elems.get('target-calc-result').innerHTML;
    if (!calcInitial.includes('id="target-pin-select"') || !calcInitial.includes('Pin yourself')) {
      throw new Error('Expected inline Pin yourself selector when unpinned: ' + calcInitial);
    }

    // 3. Clicking a Scoreboard row expands #race-chart-fold, sets aria-pressed="true", shows highlight bar
    if (elems.get('race-chart-fold').open !== false) {
      throw new Error('Expected #race-chart-fold initially collapsed');
    }
    const sbRowU2 = elems.get('race-scoreboard').querySelectorAll('div.sb-row').find(r => r.getAttribute('data-uid') === 'u2');
    if (!sbRowU2) throw new Error('Missing sb-row for u2');
    elems.get('race-scoreboard').dispatch('click', { target: sbRowU2 });
    if (elems.get('race-chart-fold').open !== true) {
      throw new Error('Clicking Scoreboard row must automatically expand #race-chart-fold');
    }
    if (sbRowU2.getAttribute('aria-pressed') !== 'true') {
      throw new Error('Clicked Scoreboard row must set aria-pressed="true"');
    }
    const hlBar = elems.get('race-hl-bar');
    if (hlBar.hidden !== false || !hlBar.innerHTML.includes('Beta') || !hlBar.innerHTML.includes('Clear highlight')) {
      throw new Error('Expected visible highlight bar with Clear highlight button: ' + hlBar.innerHTML);
    }

    // Clicking Clear highlight clears state and sets aria-pressed="false"
    const clearBtn = hlBar.querySelector('button.btn-hl-clear');
    hlBar.dispatch('click', { target: clearBtn });
    if (hlBar.hidden !== true) {
      throw new Error('Expected highlight bar hidden after Clear highlight');
    }
    if (sbRowU2.getAttribute('aria-pressed') !== 'false') {
      throw new Error('Expected aria-pressed="false" after clearing highlight');
    }

    // 4. Standings table has NO <tr tabindex="0">, uses .race-runner-btn sibling to .btn-pin-me
    const tbodyHtml = elems.get('race-tbody').innerHTML;
    if (/<tr[^>]*tabindex=/.test(tbodyHtml)) {
      throw new Error('Standings <tr> must NOT have tabindex attribute: ' + tbodyHtml);
    }
    if (!tbodyHtml.includes('class="race-runner-btn') || !tbodyHtml.includes('class="btn-pin-me')) {
      throw new Error('Standings must render .race-runner-btn and .btn-pin-me siblings');
    }
    // Clicking .race-runner-btn highlights runner and syncs aria-pressed="true"
    const runnerBtnU1 = elems.get('race-tbody').querySelectorAll('button.race-runner-btn').find(b => b.getAttribute('data-uid') === 'u1');
    if (!runnerBtnU1) throw new Error('Missing .race-runner-btn for u1');
    elems.get('race-tbody').dispatch('click', { target: runnerBtnU1 });
    if (runnerBtnU1.getAttribute('aria-pressed') !== 'true') {
      throw new Error('Clicking .race-runner-btn did not set aria-pressed="true"');
    }
    window.Race.clearHl();
    if (runnerBtnU1.getAttribute('aria-pressed') !== 'false') {
      throw new Error('Clearing highlight did not reset .race-runner-btn aria-pressed="false"');
    }

    // 5. Select runner via inline "Pin yourself" dropdown (u3: score 200, target #2 Beta=300, gap=100 over 10d = 10 pts/day)
    elems.get('race-target-calc').dispatch('change', { target: { id: 'target-pin-select', value: 'u3' } });
    if (localStorage.getItem('race.meUserId') !== 'u3') {
      throw new Error('Inline Pin yourself selector did not pin u3');
    }

    // Verify Target Rank Calculator uses returned scoring_rates across all 4 mediums:
    // ptsPerDay = 100 / 10 = 10 pts/day
    // anime (0.5/min) => 20 min/day anime (0.5/min)
    // book (0.004/char) => 2.5k chars/day reading (0.004/char)
    // manga (0.25/page) => 40 pages/day manga (0.25/page)
    // audiobook (0.6/min) => 17 min/day audiobook (0.6/min)
    const calcAnime = elems.get('target-calc-result').innerHTML;
    if (!calcAnime.includes('20 min/day anime (0.5/min)') || !calcAnime.includes('2.5k chars/day reading (0.004/char)')) {
      throw new Error('Anime mode did not use returned scoring_rates: ' + calcAnime);
    }
    window.Race.setTargetMedium('book');
    const calcBook = elems.get('target-calc-result').innerHTML;
    if (!calcBook.includes('2.5k chars/day reading (0.004/char)')) {
      throw new Error('Book mode did not use returned scoring_rates: ' + calcBook);
    }
    window.Race.setTargetMedium('manga');
    const calcManga = elems.get('target-calc-result').innerHTML;
    if (!calcManga.includes('40 pages/day manga (0.25/page)')) {
      throw new Error('Manga mode did not use returned scoring_rates: ' + calcManga);
    }
    window.Race.setTargetMedium('audiobook');
    const calcAb = elems.get('target-calc-result').innerHTML;
    if (!calcAb.includes('17 min/day audiobook (0.6/min)')) {
      throw new Error('Audiobook mode did not use returned scoring_rates: ' + calcAb);
    }

    // 6. Manual Refresh keeps board visible without flashing .race-skeleton, sets aria-busy & "Refreshing…"
    nextMode = 'pending-refresh';
    const btnRefresh = elems.get('btn-refresh');
    const loadingEl = elems.get('race-loading');
    const mainEl = elems.get('race-main');
    window.Race.refresh();

    if (loadingEl.style.display !== 'none') {
      throw new Error('Manual refresh must NOT flash .race-skeleton! Got display=' + loadingEl.style.display);
    }
    if (mainEl.style.display !== 'block') {
      throw new Error('Manual refresh must keep rendered board visible!');
    }
    if (!btnRefresh.disabled || btnRefresh.getAttribute('aria-busy') !== 'true' || btnRefresh.textContent !== 'Refreshing…') {
      throw new Error(`Expected disabled aria-busy="true" "Refreshing…", got disabled=${btnRefresh.disabled}, busy=${btnRefresh.getAttribute('aria-busy')}, text=${btnRefresh.textContent}`);
    }

    // Resolve both in-flight refresh fetches and verify button restores cleanly
    const toResolve = pendingResolvers.splice(0);
    toResolve.forEach(fn => fn());
    await new Promise(r => setTimeout(r, 30));
    if (btnRefresh.disabled || btnRefresh.getAttribute('aria-busy') === 'true' || btnRefresh.textContent !== 'Refresh') {
      throw new Error('Expected #btn-refresh restored after successful manual refresh');
    }

    // Trigger error state and verify role="alert" + Retry button
    const errEl = elems.get('race-error');
    nextMode = 'fail';
    window.Race.refresh();
    await new Promise(r => setTimeout(r, 30));

    if (errEl.style.display !== 'flex' || errEl.getAttribute('role') !== 'alert') {
      throw new Error(`Expected #race-error visible with role="alert", got display=${errEl.style.display}, role=${errEl.getAttribute('role')}`);
    }
    if (!errEl.innerHTML.includes('Retry') || !errEl.innerHTML.includes('id="btn-race-retry"')) {
      throw new Error('Expected Retry button inside #race-error: ' + errEl.innerHTML);
    }
    if (btnRefresh.disabled || btnRefresh.getAttribute('aria-busy') === 'true' || btnRefresh.textContent !== 'Refresh') {
      throw new Error('Expected #btn-refresh restored after failed refresh');
    }

    // 7. Click Retry -> recovers and hides #race-error; also verify inbox link hides when 0 unsubmitted
    raceContextPayload.unsubmitted.queue_count = 0;
    raceContextPayload.unsubmitted.queue_score = 0;
    raceContextPayload.unsubmitted.total_unsubmitted_score = 0;
    nextMode = 'ok';
    const callsBeforeRetry = fetchCount;
    const retryBtn = errEl.querySelector('#btn-race-retry');
    errEl.dispatch('click', { target: retryBtn });
    await new Promise(r => setTimeout(r, 30));

    if (fetchCount <= callsBeforeRetry) {
      throw new Error('Clicking Retry did not trigger a new fetch');
    }
    if (errEl.style.display !== 'none') {
      throw new Error('Expected #race-error hidden after successful Retry');
    }
    if (elems.get('race-inbox-link').hidden !== true) {
      throw new Error('Expected #race-inbox-link hidden when no unsubmitted items exist');
    }

    console.log('UX_ALL_PASSED');
  } catch (err) {
    console.error(err);
    process.exit(1);
  }
}, 50);
"""
    out = _run_node_harness(script, tmp_path)
    assert "UX_ALL_PASSED" in out
