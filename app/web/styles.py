"""Shared CSS + nav — Yoru Studio aesthetic.

Nocturnal media command center: left media rail, deep indigo-slate surfaces,
crisp off-white typography, and electric teal primary actions.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.web.icons import icon

_STATIC_DIR = Path(__file__).resolve().parent / "static"
_APP_CSS_PATH = _STATIC_DIR / "app.css"
_SHELL_JS_PATH = _STATIC_DIR / "shell.js"

SHARED_CSS: str = _APP_CSS_PATH.read_text(encoding="utf-8")


def _compute_asset_version() -> str:
    h = hashlib.sha256()
    h.update(_APP_CSS_PATH.read_bytes())
    h.update(_SHELL_JS_PATH.read_bytes())
    return h.hexdigest()[:10]


ASSET_VERSION: str = _compute_asset_version()


def nav_html(
    active: str = "",
    *,
    tautulli: str = "http://127.0.0.1:8181",
    tadoku: str = "https://tadoku.app",
    sheets: str = "",
    plex: str = "http://127.0.0.1:32400/web",
    jellyfin: str = "http://127.0.0.1:8096",
) -> str:
    def cls(name: str) -> str:
        return ' class="active"' if active == name else ""

    # Progress stays available at /progress but remains hidden from topbar/nav.
    more_names = {"gsm"}
    more_cls = ' class="nav-more active"' if active in more_names else ' class="nav-more"'
    tools_toggle_cls = ' class="topbar-tools-toggle active"' if active in more_names else ' class="topbar-tools-toggle"'

    sheets_btn = ""
    if sheets:
        sheets_btn = f"""
    <a class="tool-btn sheets" href="{sheets}" target="_blank" rel="noopener" title="Google Sheets">
      <span class="ico">{icon("sheets")}</span><span class="tool-label">Sheets</span>
    </a>"""

    brand_cls = ' class="topbar-brand active"' if active in ("queue", "inbox") else ' class="topbar-brand"'

    def current(name: str) -> str:
        return ' aria-current="page"' if active == name else ""

    queue_active = active in ("queue", "inbox")
    queue_cls = ' class="active"' if queue_active else ""
    queue_cur = ' aria-current="page"' if queue_active else ""

    try:
        from app.media.local_ai import enabled as _local_ai_enabled
        ai_btn_html = (
            '<div class="fab-ai-row">'
            '<button type="button" class="secondary" id="fab-ql-ai-find">Find similar titles</button>'
            '<button type="button" class="secondary" id="fab-ql-ai-cancel" hidden>Cancel</button>'
            '<span id="fab-ql-ai-msg" class="msg" role="status" aria-live="polite"></span>'
            '</div>'
            if _local_ai_enabled() else ""
        )
    except Exception:
        ai_btn_html = ""

    return f"""
<a class="skip-link" href="#main">Skip to content</a>
<header class="topbar" id="app-topbar">
  <div class="topbar-head">
    <a{brand_cls} href="/queue" title="Lucid Immersion Tracker — Inbox">
      <span class="mark" aria-hidden="true">
        <img src="/static/brand/icon-64.png" width="34" height="34" alt="" decoding="async"/>
      </span>
      <span class="brand-text">
        <strong>Lucid Immersion</strong>
        <span>Tracker</span>
      </span>
    </a>
    <div class="topbar-head-actions">
      <button type="button" class="sw-mini-pill" id="sw-mini-pill" title="Session stopwatch" hidden>⏱ <span id="sw-mini-time">00:00</span></button>
      <span class="health-chip ok" id="shell-health" role="status" aria-live="polite" title="Server health" hidden>
        <span class="status-dot" id="shell-health-dot"></span>
        <span id="shell-health-text"></span>
      </span>
      <button type="button"{tools_toggle_cls} id="topbar-tools-toggle" aria-expanded="false" aria-controls="topbar-tools-drawer">Tools ▾</button>
    </div>
  </div>
  <span class="rail-section-label">Workspace</span>
  <nav class="topbar-nav" id="topbar-nav" aria-label="App">
    <a href="/queue"{queue_cls}{queue_cur}>Inbox</a>
    <a href="/"{cls("home")}{current("home")}>Dashboard</a>
    <a href="/logs"{cls("logs")}{current("logs")}>Logs</a>
    <a href="/race"{cls("race")}{current("race")}>Race</a>
    <a href="/reading"{cls("reading")}{current("reading")}>Reading</a>
    <a href="/catalog"{cls("catalog")}{current("catalog")}>Catalog</a>
    <a href="/settings"{cls("settings")}{current("settings")}>Settings</a>
    <details{more_cls}>
      <summary>Utilities</summary>
      <div class="nav-more-menu">
        <a href="/gsm-games"{cls("gsm")}{current("gsm")}>GSM Games</a>
        <a href="/api/backup" download>Backup DB</a>
        <a href="/docs" target="_blank" rel="noopener">API docs ↗</a>
      </div>
    </details>
  </nav>
  <span class="rail-section-label">Media &amp; Tools</span>
  <nav class="topbar-tools" id="topbar-tools-drawer" aria-label="Utilities and external tools">
    <span class="topbar-drawer-group-label">Utilities</span>
    <div class="topbar-drawer-links">
      <a href="/gsm-games"{cls("gsm")}{current("gsm")}>GSM Games</a>
      <a href="/api/backup" download>Backup DB</a>
      <a href="/docs" target="_blank" rel="noopener">API docs ↗</a>
    </div>
    <span class="topbar-drawer-group-label">Media &amp; Tools</span>
    <div class="topbar-ext-grid">
      <a class="tool-btn plex" href="{plex}" target="_blank" rel="noopener" title="Plex Web">
        <span class="ico">{icon("plex")}</span><span class="tool-label">Plex</span>
      </a>
      <a class="tool-btn jellyfin" href="{jellyfin}" target="_blank" rel="noopener" title="Jellyfin">
        <span class="ico">{icon("jellyfin")}</span><span class="tool-label">Jellyfin</span>
      </a>
      <a class="tool-btn tautulli" href="{tautulli}" target="_blank" rel="noopener" title="Tautulli">
        <span class="ico">{icon("tautulli")}</span><span class="tool-label">Tautulli</span>
      </a>
      <a class="tool-btn tadoku" href="{tadoku}" target="_blank" rel="noopener" title="Tadoku">
        <span class="ico">{icon("tadoku")}</span><span class="tool-label">Tadoku</span>
      </a>
      {sheets_btn}
    </div>
    <div class="sw-widget" id="sw-widget" aria-label="Session stopwatch">
      <div class="sw-head">
        <span class="sw-label">Stopwatch</span>
        <span class="sw-time" id="sw-display" aria-live="off">00:00</span>
      </div>
      <div class="sw-controls">
        <button type="button" class="secondary sw-btn" id="sw-toggle">Start</button>
        <button type="button" class="secondary sw-btn" id="sw-reset" title="Reset stopwatch">Reset</button>
        <button type="button" class="primary sw-btn sw-log-btn" id="sw-log" title="Stop and open Quick Log with elapsed minutes" disabled>Log elapsed</button>
      </div>
    </div>
    <button type="button" class="rail-ql-btn" id="rail-ql-btn" title="Quick log (Shift+L)">+ Quick Log</button>
  </nav>
</header>
<button type="button" class="fab-log" id="fab-log" title="Quick log (Shift+L)" aria-label="Quick log">+</button>
<dialog class="fab-log-dialog" id="fab-log-dialog" aria-labelledby="fab-ql-heading">
  <div class="fab-log-head">
    <span class="fab-head-title"><span id="fab-ql-heading">Quick log</span><span class="ql-kbd-hint" aria-hidden="true">Shift+L</span></span>
    <span class="fab-head-actions">
      <button type="button" class="secondary ql-repeat-btn" id="ql-repeat-last" hidden aria-label="Repeat last log">↻ Repeat last</button>
      <button type="button" class="secondary" id="fab-ql-close" aria-label="Close">×</button>
    </span>
  </div>
  <div class="ql-mode-tabs" role="tablist" aria-label="Quick log mode">
    <button type="button" class="ql-mode-tab is-active" id="fab-ql-tab-manual" role="tab" aria-selected="true" aria-controls="fab-ql-form">Manual</button>
    <button type="button" class="ql-mode-tab" id="fab-ql-tab-yt" role="tab" aria-selected="false" aria-controls="fab-ql-yt-form">YouTube URL</button>
  </div>
  <form class="fab-log-body" id="fab-ql-form" autocomplete="off">
    <input type="hidden" id="fab-ql-series" value=""/>
    <div class="ql-presets-bar" id="fab-ql-presets">
      <div class="ql-presets-head">
        <span class="ql-presets-label">Presets</span>
        <button type="button" class="secondary ql-preset-save-btn" id="fab-ql-save-preset">Save as preset</button>
      </div>
      <div class="ql-preset-save-row" id="fab-ql-preset-save-row" hidden>
        <input id="fab-ql-preset-name" type="text" maxlength="120" placeholder="Preset name (e.g. iTalki 60m)" aria-label="Preset name"/>
        <select id="fab-ql-preset-mode" aria-label="Preset submit mode" title="Mode for 1-click preset log">
          <option value="pending">Queue</option>
          <option value="auto">Submit</option>
          <option value="never">Local</option>
        </select>
        <button type="button" class="primary ql-preset-save-btn" id="fab-ql-preset-confirm">Save</button>
        <button type="button" class="secondary ql-preset-save-btn" id="fab-ql-preset-cancel">Cancel</button>
      </div>
      <div class="ql-preset-list" id="fab-ql-preset-list" aria-label="Saved Quick Log presets"></div>
    </div>
    <div class="fab-row">
      <label>Type
        <select id="fab-ql-type">
          <option value="anime">Anime</option>
          <option value="manga">Manga</option>
          <option value="book">Book</option>
          <option value="audiobook">Audiobook</option>
          <option value="visual_novel">VN</option>
          <option value="show">Show</option>
          <option value="movie">Movie</option>
          <option value="game">Game</option>
          <option value="youtube">YouTube</option>
          <option value="podcast">Podcast</option>
          <option value="study">Study</option>
        </select>
      </label>
      <label id="fab-ql-amount-wrap"><span id="fab-ql-amount-label">Amount (minutes)</span>
        <input id="fab-ql-amount" type="number" step="any" min="0" placeholder="24" required/>
      </label>
    </div>
    <div class="ql-dur-chips" id="fab-ql-dur-chips" role="group" aria-label="Quick add minutes">
      <span class="ql-dur-label">Add min</span>
      <button type="button" class="ql-dur-chip" data-add-min="15" aria-label="Add 15 minutes">+15m</button>
      <button type="button" class="ql-dur-chip" data-add-min="24" aria-label="Add 24 minutes (anime episode)" title="1 anime episode">+24m</button>
      <button type="button" class="ql-dur-chip" data-add-min="30" aria-label="Add 30 minutes">+30m</button>
      <button type="button" class="ql-dur-chip" data-add-min="60" aria-label="Add 60 minutes">+60m</button>
    </div>
    <div class="fab-row">
      <label>Unit
        <select id="fab-ql-unit">
          <option value="minutes">Minutes</option>
          <option value="minutes_high_density">Minutes (high density)</option>
          <option value="characters">Characters</option>
          <option value="pages">Pages</option>
          <option value="comic_pages">Comic pages</option>
          <option value="two_column_pages">Two-column pages</option>
          <option value="sentences">Sentences</option>
        </select>
      </label>
      <label>Activity
        <select id="fab-ql-activity">
          <option value="listening">Listening</option>
          <option value="reading">Reading</option>
          <option value="speaking">Speaking</option>
          <option value="writing">Writing</option>
          <option value="study">Study</option>
        </select>
      </label>
    </div>
    <div class="fab-title-wrap">
      <label for="fab-ql-title">Title</label>
      <input id="fab-ql-title" type="text" autocomplete="off" placeholder="Search catalog or enter work title…" required
        role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="fab-ql-suggest"/>
      <div id="fab-ql-suggest" class="ql-suggest" hidden role="listbox" aria-label="Catalog suggestions"></div>
    </div>
    {ai_btn_html}
    <div class="fab-row">
      <label>Date / Time <span class="faint" style="display:inline;font-weight:500">(blank = now)</span>
        <div class="fab-ts-row">
          <input id="fab-ql-timestamp" type="datetime-local" aria-label="Date and time (local)"/>
          <button type="button" class="secondary fab-ts-now" id="fab-ql-ts-now" title="Clear to use current time">Now</button>
        </div>
      </label>
      <label>Language
        <select id="fab-ql-language">
          <option value="ja" selected>Japanese (ja)</option>
          <option value="en">English (en)</option>
          <option value="ko">Korean (ko)</option>
          <option value="zh">Chinese (zh)</option>
          <option value="es">Spanish (es)</option>
          <option value="fr">French (fr)</option>
          <option value="de">German (de)</option>
        </select>
      </label>
    </div>
    <div class="fab-row">
      <div id="fab-ql-pos-wrap">
        <label id="fab-ql-pos-label" for="fab-ql-episode">Season / Episode</label>
        <div class="fab-pos-inputs">
          <input id="fab-ql-season" type="number" step="1" placeholder="S" aria-label="Season"/>
          <input id="fab-ql-episode" type="number" step="1" placeholder="E" aria-label="Episode"/>
        </div>
      </div>
      <label>Notes <span class="faint" style="display:inline;font-weight:500">(optional)</span>
        <input id="fab-ql-notes" type="text" placeholder="Optional note"/>
      </label>
    </div>
    <p class="field-hint" id="fab-ql-hint" style="margin:0"></p>
    <div id="fab-ql-err" class="form-msg err" role="alert" aria-live="assertive" style="margin:0;border-radius:var(--radius-inner)" hidden></div>
    <div class="fab-log-actions">
      <button type="submit" class="primary" id="fab-ql-submit">Log &amp; submit</button>
      <button type="button" class="secondary" id="fab-ql-queue">Queue only</button>
      <button type="button" class="secondary" id="fab-ql-local" title="Save locally without queuing for Tadoku">Save locally (skip Tadoku)</button>
    </div>
  </form>
  <form class="fab-log-body" id="fab-ql-yt-form" autocomplete="off" hidden>
    <label for="fab-ql-yt-url">YouTube URL or Share text
      <input id="fab-ql-yt-url" type="text" autocomplete="off" placeholder="Paste YouTube URL or Share text (youtu.be, watch, shorts, live)…" required/>
    </label>
    <div class="fab-row">
      <label for="fab-ql-yt-minutes">Minutes override <span class="faint" style="display:inline;font-weight:500">(blank = full video)</span>
        <input id="fab-ql-yt-minutes" type="number" step="any" min="0" placeholder="Full video duration"/>
      </label>
      <label for="fab-ql-yt-notes">Notes <span class="faint" style="display:inline;font-weight:500">(optional)</span>
        <input id="fab-ql-yt-notes" type="text" placeholder="Optional note"/>
      </label>
    </div>
    <div class="ql-yt-checks">
      <label class="ql-yt-check"><input type="checkbox" id="fab-ql-yt-use-ts"/> Use ?t= timestamp as minutes</label>
      <label class="ql-yt-check"><input type="checkbox" id="fab-ql-yt-rewatch"/> Allow rewatch today</label>
    </div>
    <p class="ql-yt-info" id="fab-ql-yt-info" role="status" aria-live="polite" hidden></p>
    <div id="fab-ql-yt-err" class="form-msg err" role="alert" aria-live="assertive" style="margin:0;border-radius:var(--radius-inner)" hidden></div>
    <div class="fab-log-actions">
      <button type="submit" class="primary" id="fab-ql-yt-submit">Log &amp; submit</button>
      <button type="button" class="secondary" id="fab-ql-yt-queue">Queue only</button>
      <button type="button" class="secondary" id="fab-ql-yt-local" title="Save locally without queuing for Tadoku">Save locally</button>
    </div>
    <details class="ql-shortcut-fold" id="fab-ql-yt-shortcut">
      <summary>iPad / Android Shortcut setup</summary>
      <div class="ql-shortcut-body">
        <span>In Apple Shortcuts (<em>Get Contents of URL</em>) or Android Share Sheet, POST the shared YouTube text with your <code>WEBHOOK_SECRET</code>:</span>
        <pre class="ql-shortcut-code" id="fab-ql-yt-snippet">POST /api/webhooks/youtube-url
Header: X-Webhook-Secret: &lt;YOUR_WEBHOOK_SECRET&gt;
Header: Content-Type: application/json
Body: {{"url": "&lt;Shared Text&gt;"}}</pre>
        <div class="ql-shortcut-foot">
          <span class="faint">Optional: <code>"mode": "pending"|"auto"|"never"</code>, <code>"partial_minutes": 30</code></span>
          <button type="button" class="secondary ql-shortcut-copy" id="fab-ql-yt-copy">Copy snippet</button>
        </div>
      </div>
    </details>
  </form>
</dialog>
<div class="global-toast hidden" id="global-toast" role="status" aria-live="polite">
  <span class="toast-msg"></span>
  <button type="button" class="skip toast-undo">Undo</button>
  <button type="button" class="secondary toast-dismiss" aria-label="Dismiss">×</button>
</div>
<script>
(function(){{
  /* Shell health chip (error-only) */
  const chip = document.getElementById('shell-health');
  const dot = document.getElementById('shell-health-dot');
  const text = document.getElementById('shell-health-text');
  if (chip && dot && text) {{
    async function ping() {{
      if (document.hidden) return;
      try {{
        const r = await fetch('/api/health', {{ cache: 'no-store' }});
        if (r.ok) {{
          chip.className = 'health-chip ok';
          chip.hidden = true;
          text.textContent = '';
        }} else {{
          chip.className = 'health-chip warn';
          chip.hidden = false;
          text.textContent = 'degraded';
        }}
      }} catch (e) {{
        chip.className = 'health-chip bad';
        chip.hidden = false;
        text.textContent = 'offline';
      }}
    }}
    ping();
    setInterval(ping, 60000);
  }}
  /* Live --topbar-h measurement for sticky sub-bars & scroll-margin-top */
  const topbarEl = document.getElementById('app-topbar');
  function syncTopbarHeight() {{
    if (!topbarEl) return;
    if (window.innerWidth >= 960) {{
      document.documentElement.style.setProperty('--topbar-h', '0px');
      return;
    }}
    const h = Math.ceil(topbarEl.getBoundingClientRect().height);
    if (h > 0) document.documentElement.style.setProperty('--topbar-h', h + 'px');
  }}
  syncTopbarHeight();
  if (topbarEl && typeof ResizeObserver === 'function') {{
    new ResizeObserver(syncTopbarHeight).observe(topbarEl);
  }}
  window.addEventListener('resize', syncTopbarHeight, {{ passive: true }});

  /* Mobile horizontal nav: ensure active tab is visible + edge-fade scroll cues */
  const topbarNav = document.getElementById('topbar-nav');
  if (topbarNav) {{
    function syncNavScrollCue() {{
      if (window.innerWidth >= 960) {{
        topbarNav.classList.remove('can-scroll-left', 'can-scroll-right');
        return;
      }}
      const sl = topbarNav.scrollLeft;
      const max = topbarNav.scrollWidth - topbarNav.clientWidth;
      topbarNav.classList.toggle('can-scroll-left', sl > 6);
      topbarNav.classList.toggle('can-scroll-right', max - sl > 6);
    }}
    if (window.innerWidth < 960) {{
      const activeLink = topbarNav.querySelector('a.active');
      if (activeLink && typeof activeLink.scrollIntoView === 'function') {{
        activeLink.scrollIntoView({{ inline: 'center', block: 'nearest', behavior: 'auto' }});
      }}
    }}
    syncNavScrollCue();
    topbarNav.addEventListener('scroll', syncNavScrollCue, {{ passive: true }});
    window.addEventListener('resize', syncNavScrollCue, {{ passive: true }});
  }}

  /* Mobile Tools & Utilities popover toggle with keyboard focus management */
  const toolsToggle = document.getElementById('topbar-tools-toggle');
  const toolsDrawer = document.getElementById('topbar-tools-drawer');
  if (toolsToggle && toolsDrawer) {{
    function drawerFocusables() {{
      return [...toolsDrawer.querySelectorAll('a,button,[tabindex]:not([tabindex="-1"])')].filter(el => el.offsetParent !== null && !el.disabled);
    }}
    function setToolsOpen(open, moveFocus) {{
      toolsDrawer.classList.toggle('is-open', open);
      toolsToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open && moveFocus) {{
        const items = drawerFocusables();
        if (items.length) setTimeout(() => items[0].focus(), 10);
      }}
    }}
    toolsToggle.addEventListener('click', (ev) => {{
      ev.stopPropagation();
      const next = !toolsDrawer.classList.contains('is-open');
      setToolsOpen(next, next);
    }});
    toolsDrawer.addEventListener('keydown', (ev) => {{
      if (ev.key === 'Tab' && toolsDrawer.classList.contains('is-open')) {{
        const items = drawerFocusables();
        if (!items.length) return;
        const first = items[0], last = items[items.length - 1];
        if (ev.shiftKey && document.activeElement === first) {{
          ev.preventDefault();
          setToolsOpen(false, false);
          toolsToggle.focus();
        }} else if (!ev.shiftKey && document.activeElement === last) {{
          ev.preventDefault();
          setToolsOpen(false, false);
          toolsToggle.focus();
        }}
      }}
    }});
    document.addEventListener('click', (ev) => {{
      if (!toolsDrawer.classList.contains('is-open')) return;
      if (!toolsDrawer.contains(ev.target) && ev.target !== toolsToggle) setToolsOpen(false, false);
    }});
    document.addEventListener('keydown', (ev) => {{
      if (ev.key === 'Escape' && toolsDrawer.classList.contains('is-open')) {{
        setToolsOpen(false, false);
        toolsToggle.focus();
      }}
    }});
    window.addEventListener('resize', () => {{
      if (window.innerWidth >= 960 && toolsDrawer.classList.contains('is-open')) {{
        setToolsOpen(false, false);
      }}
    }}, {{ passive: true }});
  }}

  /* Utilities menu: close on outside click / Escape */
  document.querySelectorAll('details.nav-more').forEach((d) => {{
    document.addEventListener('click', (ev) => {{
      if (!d.open) return;
      if (!d.contains(ev.target)) d.open = false;
    }});
    d.addEventListener('keydown', (ev) => {{
      if (ev.key === 'Escape') {{
        d.open = false;
        const s = d.querySelector('summary');
        if (s) s.focus();
      }}
    }});
  }});

  /* Global toast + undo */
  let _toastTimer = null;
  window.showAppToast = function(msg, opts) {{
    opts = opts || {{}};
    const el = document.getElementById('global-toast');
    if (!el) return;
    const textEl = el.querySelector('.toast-msg');
    const undoBtn = el.querySelector('.toast-undo');
    if (textEl) textEl.textContent = msg || '';
    el.dataset.logId = opts.logId != null ? String(opts.logId) : '';
    if (undoBtn) undoBtn.hidden = !opts.logId;
    el.classList.remove('hidden');
    if (_toastTimer) clearTimeout(_toastTimer);
    _toastTimer = setTimeout(() => el.classList.add('hidden'), opts.ms || 12000);
  }};
  window.undoLogById = async function(id) {{
    if (!id) return;
    try {{
      const r = await fetch('/api/logs/' + id, {{ method: 'DELETE' }});
      if (!r.ok) {{
        window.showAppToast('Undo failed', {{ ms: 4000 }});
        return;
      }}
      window.showAppToast('Undid #' + id, {{ ms: 4000 }});
      if (typeof loadQueue === 'function') loadQueue();
      if (typeof loadRecentLogs === 'function') loadRecentLogs();
      if (typeof refreshMetrics === 'function') refreshMetrics();
      if (typeof loadLogs === 'function') loadLogs();
    }} catch (e) {{
      window.showAppToast('Undo failed (network)', {{ ms: 4000 }});
    }}
  }};
  window.undoLastLog = async function() {{
    try {{
      const r = await fetch('/api/logs/undo-last', {{ method: 'POST' }});
      let j = null; try {{ j = await r.json(); }} catch (e) {{}}
      if (!r.ok) {{
        window.showAppToast((j && j.detail) ? String(j.detail) : 'Nothing to undo', {{ ms: 4000 }});
        return;
      }}
      const d = j.deleted || {{}};
      window.showAppToast('Undid #' + (d.id || '') + (d.title ? (' · ' + d.title) : ''), {{ ms: 5000 }});
      if (typeof loadQueue === 'function') loadQueue();
      if (typeof loadRecentLogs === 'function') loadRecentLogs();
      if (typeof refreshMetrics === 'function') refreshMetrics();
      if (typeof loadLogs === 'function') loadLogs();
    }} catch (e) {{
      window.showAppToast('Undo failed (network)', {{ ms: 4000 }});
    }}
  }};
  const toast = document.getElementById('global-toast');
  if (toast) {{
    const undoBtn = toast.querySelector('.toast-undo');
    const dismiss = toast.querySelector('.toast-dismiss');
    if (undoBtn) undoBtn.addEventListener('click', () => {{
      const id = toast.dataset.logId;
      toast.classList.add('hidden');
      if (id) window.undoLogById(id);
    }});
    if (dismiss) dismiss.addEventListener('click', () => toast.classList.add('hidden'));
  }}

  /* Persistent Session Stopwatch (localStorage: it.stopwatch) */
  const SW_KEY = 'it.stopwatch';
  const swWidget = document.getElementById('sw-widget');
  const swDisplay = document.getElementById('sw-display');
  const swToggle = document.getElementById('sw-toggle');
  const swReset = document.getElementById('sw-reset');
  const swLogBtn = document.getElementById('sw-log');
  const swMiniPill = document.getElementById('sw-mini-pill');
  const swMiniTime = document.getElementById('sw-mini-time');
  let _swTimer = null;

  function swLoad() {{
    try {{
      const raw = localStorage.getItem(SW_KEY);
      if (raw) {{
        const p = JSON.parse(raw);
        if (p && typeof p === 'object') {{
          return {{
            running: Boolean(p.running),
            startedAtMs: typeof p.startedAtMs === 'number' && Number.isFinite(p.startedAtMs) ? p.startedAtMs : null,
            accumulatedMs: typeof p.accumulatedMs === 'number' && Number.isFinite(p.accumulatedMs) && p.accumulatedMs >= 0 ? p.accumulatedMs : 0,
          }};
        }}
      }}
    }} catch (e) {{}}
    return {{ running: false, startedAtMs: null, accumulatedMs: 0 }};
  }}
  function swSave(st) {{
    try {{ localStorage.setItem(SW_KEY, JSON.stringify(st)); }} catch (e) {{}}
  }}
  function swElapsedMs(st) {{
    const base = st.accumulatedMs || 0;
    if (st.running && st.startedAtMs != null) {{
      return base + Math.max(0, Date.now() - st.startedAtMs);
    }}
    return base;
  }}
  function swFormat(ms) {{
    const totalSec = Math.floor(Math.max(0, ms) / 1000);
    const hrs = Math.floor(totalSec / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    const secs = totalSec % 60;
    const mm = String(mins).padStart(2, '0');
    const ss = String(secs).padStart(2, '0');
    return hrs > 0 ? `${{hrs}}:${{mm}}:${{ss}}` : `${{mm}}:${{ss}}`;
  }}
  function swSyncTick(running) {{
    if (running && !_swTimer) {{
      _swTimer = setInterval(swRender, 500);
    }} else if (!running && _swTimer) {{
      clearInterval(_swTimer);
      _swTimer = null;
    }}
  }}
  function swRender() {{
    const st = swLoad();
    const ms = swElapsedMs(st);
    const formatted = swFormat(ms);
    if (swDisplay) swDisplay.textContent = formatted;
    if (swMiniTime) swMiniTime.textContent = formatted;
    if (swWidget) swWidget.classList.toggle('sw-running', st.running);
    if (swToggle) swToggle.textContent = st.running ? 'Pause' : (ms > 0 ? 'Resume' : 'Start');
    if (swLogBtn) swLogBtn.disabled = !(st.running || ms > 0);
    if (swMiniPill) swMiniPill.hidden = !(st.running || ms > 0);
    swSyncTick(st.running);
  }}
  function swStart() {{
    const st = swLoad();
    if (st.running) return;
    swSave({{ running: true, startedAtMs: Date.now(), accumulatedMs: st.accumulatedMs || 0 }});
    swRender();
  }}
  function swPause() {{
    const st = swLoad();
    if (!st.running) return;
    swSave({{ running: false, startedAtMs: null, accumulatedMs: swElapsedMs(st) }});
    swRender();
  }}
  function swDoReset() {{
    swSave({{ running: false, startedAtMs: null, accumulatedMs: 0 }});
    swRender();
  }}
  function swLogElapsed() {{
    const st = swLoad();
    const ms = swElapsedMs(st);
    if (st.running) {{
      swSave({{ running: false, startedAtMs: null, accumulatedMs: ms }});
      swRender();
    }}
    const mins = Math.max(1, Math.round(ms / 60000));
    if (typeof window.openQuickLog === 'function') {{
      window.openQuickLog({{ amount: mins, unit: 'minutes', fromStopwatch: true }});
    }}
  }}
  window.immersionStopwatch = {{
    load: swLoad,
    start: swStart,
    pause: swPause,
    reset: swDoReset,
    logElapsed: swLogElapsed,
    elapsedMs: () => swElapsedMs(swLoad()),
  }};
  if (swToggle) swToggle.addEventListener('click', () => {{
    const st = swLoad();
    if (st.running) swPause();
    else swStart();
  }});
  if (swReset) swReset.addEventListener('click', swDoReset);
  if (swLogBtn) swLogBtn.addEventListener('click', swLogElapsed);
  if (swMiniPill) swMiniPill.addEventListener('click', () => {{
    if (toolsToggle && toolsDrawer && window.innerWidth < 960) {{
      const open = !toolsDrawer.classList.contains('is-open');
      toolsDrawer.classList.toggle('is-open', open);
      toolsToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    }} else {{
      swLogElapsed();
    }}
  }});
  window.addEventListener('storage', (ev) => {{
    if (ev.key === SW_KEY) swRender();
  }});
  swRender();

  /* Unified Quick Log dialog (rail button + mobile FAB + Shift+L) */
  const fab = document.getElementById('fab-log');
  const railBtn = document.getElementById('rail-ql-btn');
  const dlg = document.getElementById('fab-log-dialog');
  const form = document.getElementById('fab-ql-form');
  if (dlg && form) {{
    const titleEl = document.getElementById('fab-ql-title');
    const typeEl = document.getElementById('fab-ql-type');
    const unitEl = document.getElementById('fab-ql-unit');
    const activityEl = document.getElementById('fab-ql-activity');
    const langEl = document.getElementById('fab-ql-language');
    const tsEl = document.getElementById('fab-ql-timestamp');
    const tsNowBtn = document.getElementById('fab-ql-ts-now');
    const seriesEl = document.getElementById('fab-ql-series');
    const amountEl = document.getElementById('fab-ql-amount');
    const amountLabel = document.getElementById('fab-ql-amount-label');
    const posWrap = document.getElementById('fab-ql-pos-wrap');
    const posLabel = document.getElementById('fab-ql-pos-label');
    const seasonEl = document.getElementById('fab-ql-season');
    const epEl = document.getElementById('fab-ql-episode');
    const notesEl = document.getElementById('fab-ql-notes');
    const suggestEl = document.getElementById('fab-ql-suggest');
    const aiFindBtn = document.getElementById('fab-ql-ai-find');
    const aiCancelBtn = document.getElementById('fab-ql-ai-cancel');
    const aiMsgEl = document.getElementById('fab-ql-ai-msg');
    const presetListEl = document.getElementById('fab-ql-preset-list');
    const savePresetBtn = document.getElementById('fab-ql-save-preset');
    const presetSaveRow = document.getElementById('fab-ql-preset-save-row');
    const presetNameEl = document.getElementById('fab-ql-preset-name');
    const presetModeEl = document.getElementById('fab-ql-preset-mode');
    const presetConfirmBtn = document.getElementById('fab-ql-preset-confirm');
    const presetCancelBtn = document.getElementById('fab-ql-preset-cancel');
    const TYPE_META = {{
      anime: {{ unit: 'minutes', activity: 'listening', pos: 'se', ph: '24', defAmt: 24 }},
      show: {{ unit: 'minutes', activity: 'listening', pos: 'se', ph: '45', defAmt: 24 }},
      movie: {{ unit: 'minutes', activity: 'listening', pos: 'none', ph: '110', defAmt: 90 }},
      youtube: {{ unit: 'minutes', activity: 'listening', pos: 'none', ph: '15' }},
      podcast: {{ unit: 'minutes', activity: 'listening', pos: 'none', ph: '30' }},
      game: {{ unit: 'minutes', activity: 'reading', pos: 'none', ph: '60' }},
      study: {{ unit: 'minutes', activity: 'study', pos: 'none', ph: '20' }},
      audiobook: {{ unit: 'minutes_high_density', activity: 'listening', pos: 'none', ph: '45' }},
      book: {{ unit: 'characters', activity: 'reading', pos: 'vol', ph: '10000' }},
      manga: {{ unit: 'pages', activity: 'reading', pos: 'vol', ph: '30' }},
      visual_novel: {{ unit: 'characters', activity: 'reading', pos: 'none', ph: '10000' }},
    }};
    const UNIT_META = {{
      minutes: {{ label: 'minutes', ph: '24' }},
      minutes_high_density: {{ label: 'minutes (dense)', ph: '45' }},
      characters: {{ label: 'characters', ph: '10000' }},
      pages: {{ label: 'pages', ph: '30' }},
      comic_pages: {{ label: 'comic pages', ph: '40' }},
      two_column_pages: {{ label: '2-col pages', ph: '15' }},
      sentences: {{ label: 'sentences', ph: '100' }},
    }};
    const VALID_ACTIVITIES = new Set(['reading', 'listening', 'speaking', 'writing', 'study']);
    const LAST_QL_KEY = 'lit:lastQuickLog';
    const durChipsEl = document.getElementById('fab-ql-dur-chips');
    const repeatLastBtn = document.getElementById('ql-repeat-last');
    const hintEl = document.getElementById('fab-ql-hint');
    let _catCache = null;
    let _progByKey = {{}};
    let _catPromise = null;
    let _presetsCache = null;
    let _suggestHits = [];
    let _activeIdx = -1;
    let _selectedKey = '';
    let _aiCtrl = null;
    let _aiSeq = 0;
    let _openedFromStopwatch = false;

    function esc(s) {{
      return typeof window.litEsc === 'function' ? window.litEsc(s) : String(s ?? '');
    }}
    function norm(s) {{
      return String(s || '').toLowerCase().normalize('NFKC').replace(/[\\s\\-_]+/g, ' ').trim();
    }}
    function localDatetimeToUtcIso(val) {{
      const s = String(val || '').trim();
      if (!s) return null;
      const m = /^(\\d{{4}})-(\\d{{2}})-(\\d{{2}})T(\\d{{2}}):(\\d{{2}})(?::(\\d{{2}}))?/.exec(s);
      if (m) {{
        const dt = new Date(
          Number(m[1]),
          Number(m[2]) - 1,
          Number(m[3]),
          Number(m[4]),
          Number(m[5]),
          m[6] ? Number(m[6]) : 0,
          0
        );
        if (!Number.isNaN(dt.getTime())) return dt.toISOString();
      }}
      const fallback = new Date(s);
      return Number.isNaN(fallback.getTime()) ? null : fallback.toISOString();
    }}
    function syncDurationChips() {{
      if (!durChipsEl) return;
      const u = (unitEl && unitEl.value) || 'minutes';
      const isMin = u === 'minutes' || u === 'minutes_high_density';
      durChipsEl.classList.toggle('is-non-min', !isMin);
    }}
    function syncAmountLabel() {{
      const ct = (typeEl && typeEl.value) || 'anime';
      const meta = TYPE_META[ct] || TYPE_META.anime;
      const u = (unitEl && unitEl.value) || meta.unit || 'minutes';
      const um = UNIT_META[u] || {{ label: u, ph: meta.ph || '24' }};
      if (amountLabel) amountLabel.textContent = 'Amount (' + um.label + ')';
      if (amountEl) amountEl.placeholder = (u === meta.unit && meta.ph) ? meta.ph : (um.ph || '24');
      syncDurationChips();
    }}
    if (durChipsEl) {{
      durChipsEl.querySelectorAll('.ql-dur-chip').forEach(btn => {{
        btn.addEventListener('click', () => {{
          const addMin = Number(btn.dataset.addMin);
          if (!(addMin > 0) || !amountEl) return;
          setQlError('');
          const curUnit = (unitEl && unitEl.value) || 'minutes';
          const wasMin = curUnit === 'minutes' || curUnit === 'minutes_high_density';
          if (!wasMin && unitEl) {{
            unitEl.value = 'minutes';
            syncAmountLabel();
          }}
          const curVal = wasMin ? Number(amountEl.value) : 0;
          const base = (Number.isFinite(curVal) && curVal > 0) ? curVal : 0;
          amountEl.value = String(base + addMin);
          amountEl.focus();
        }});
      }});
    }}
    function loadLastQuickLog() {{
      try {{
        const raw = localStorage.getItem(LAST_QL_KEY);
        if (!raw) return null;
        const p = JSON.parse(raw);
        if (p && typeof p === 'object' && p.title) return p;
      }} catch (e) {{}}
      return null;
    }}
    function saveLastQuickLog(entry) {{
      if (!entry || !entry.title) return;
      try {{
        localStorage.setItem(LAST_QL_KEY, JSON.stringify({{
          title: String(entry.title),
          content_type: String(entry.content_type || 'anime'),
          amount: entry.amount != null ? Number(entry.amount) : null,
          unit: String(entry.unit || 'minutes'),
          activity: entry.activity ? String(entry.activity) : '',
          language: entry.language ? String(entry.language) : 'ja',
          series_key: entry.series_key ? String(entry.series_key) : '',
          notes: entry.notes ? String(entry.notes) : '',
        }}));
      }} catch (e) {{}}
      syncRepeatLastBtn();
    }}
    function syncRepeatLastBtn() {{
      if (!repeatLastBtn) return;
      const last = loadLastQuickLog();
      if (!last) {{
        repeatLastBtn.hidden = true;
        return;
      }}
      repeatLastBtn.hidden = false;
      const summary = last.title + (last.amount != null ? (' · ' + last.amount + ' ' + (last.unit || '')) : '');
      repeatLastBtn.title = 'Repeat: ' + summary;
      repeatLastBtn.setAttribute('aria-label', 'Repeat last log: ' + last.title);
    }}
    if (repeatLastBtn) {{
      repeatLastBtn.addEventListener('click', () => {{
        const last = loadLastQuickLog();
        if (!last) {{
          syncRepeatLastBtn();
          return;
        }}
        window.openQuickLog({{
          title: last.title,
          content_type: last.content_type,
          amount: last.amount,
          unit: last.unit,
          activity: last.activity || undefined,
          language: last.language || undefined,
          series_key: last.series_key || '',
          notes: last.notes || '',
          hint: 'Repeated last log: ' + last.title,
        }});
      }});
    }}
    syncRepeatLastBtn();
    function syncTypeFields(opts) {{
      opts = opts || {{}};
      const ct = (typeEl && typeEl.value) || 'anime';
      const meta = TYPE_META[ct] || TYPE_META.anime;
      if (unitEl && !opts.keepUnit && UNIT_META[meta.unit]) {{
        unitEl.value = meta.unit;
      }}
      if (activityEl && !opts.keepActivity && VALID_ACTIVITIES.has(meta.activity)) {{
        activityEl.value = meta.activity;
      }}
      syncAmountLabel();
      if (posWrap) {{
        if (meta.pos === 'none') {{
          posWrap.hidden = true;
          if (seasonEl) seasonEl.value = '';
          if (epEl) epEl.value = '';
        }} else if (meta.pos === 'vol') {{
          posWrap.hidden = false;
          if (posLabel) posLabel.textContent = 'Volume';
          if (seasonEl) {{ seasonEl.hidden = true; seasonEl.value = ''; }}
          if (epEl) {{ epEl.hidden = false; epEl.placeholder = 'Vol'; epEl.setAttribute('aria-label', 'Volume'); }}
        }} else {{
          posWrap.hidden = false;
          if (posLabel) posLabel.textContent = 'Season / Episode';
          if (seasonEl) {{ seasonEl.hidden = false; seasonEl.placeholder = 'S'; }}
          if (epEl) {{ epEl.hidden = false; epEl.placeholder = 'E'; epEl.setAttribute('aria-label', 'Episode'); }}
        }}
      }}
    }}
    function setLanguageValue(code) {{
      if (!langEl || !code) return;
      const v = String(code).trim().toLowerCase();
      if (!v) return;
      const hasOpt = [...langEl.options].some(o => o.value === v);
      if (!hasOpt) {{
        const opt = document.createElement('option');
        opt.value = v;
        opt.textContent = v;
        langEl.appendChild(opt);
      }}
      langEl.value = v;
    }}
    const PRESET_MODE_LABEL = {{ auto: 'Log & submit', pending: 'Queue', never: 'Local only' }};
    function renderPresets(list) {{
      if (!presetListEl) return;
      const items = Array.isArray(list) ? list : [];
      if (!items.length) {{
        presetListEl.innerHTML = '<span class="ql-preset-empty">No presets yet — fill the form and click Save as preset.</span>';
        return;
      }}
      presetListEl.innerHTML = items.map((p, idx) => {{
        const mode = (p.tadoku_mode === 'auto' || p.tadoku_mode === 'never') ? p.tadoku_mode : 'pending';
        const modeLabel = PRESET_MODE_LABEL[mode] || 'Queue';
        return `
        <span class="ql-preset-chip" data-preset-id="${{esc(p.id)}}" data-mode="${{esc(mode)}}">
          <button type="button" class="ql-preset-apply" data-idx="${{idx}}" title="${{esc((p.title || '') + ' · ' + (p.amount || '') + ' ' + (p.unit || '') + ' (click to fill)')}}">${{esc(p.name || p.title || 'Preset')}}</button>
          <button type="button" class="ql-preset-run" data-idx="${{idx}}" aria-label="Log preset ${{esc(p.name || '')}} now (${{esc(modeLabel)}})" title="1-click log (${{esc(modeLabel)}})">▶</button>
          <button type="button" class="ql-preset-del" data-id="${{esc(p.id)}}" aria-label="Delete preset ${{esc(p.name || '')}}" title="Delete preset">×</button>
        </span>`;
      }}).join('');
      presetListEl.querySelectorAll('.ql-preset-apply').forEach(btn => {{
        btn.addEventListener('click', () => {{
          const p = items[Number(btn.dataset.idx)];
          if (p) applyPreset(p);
        }});
      }});
      presetListEl.querySelectorAll('.ql-preset-run').forEach(btn => {{
        btn.addEventListener('click', async (ev) => {{
          ev.stopPropagation();
          const p = items[Number(btn.dataset.idx)];
          if (!p) return;
          applyPreset(p);
          await fabSubmit(p.tadoku_mode || 'pending');
        }});
      }});
      presetListEl.querySelectorAll('.ql-preset-del').forEach(btn => {{
        btn.addEventListener('click', async (ev) => {{
          ev.stopPropagation();
          const pid = btn.dataset.id;
          if (!pid) return;
          btn.disabled = true;
          try {{
            const r = await fetch('/api/quick-log/presets/' + encodeURIComponent(pid), {{ method: 'DELETE' }});
            if (r.ok) {{
              _presetsCache = (_presetsCache || []).filter(x => x.id !== pid);
              renderPresets(_presetsCache);
            }} else {{
              setQlError('Could not delete preset');
            }}
          }} catch (e) {{
            setQlError('Could not delete preset (network)');
          }} finally {{
            btn.disabled = false;
          }}
        }});
      }});
    }}
    function applyPreset(p) {{
      setQlError('');
      const ct = (p.content_type && TYPE_META[p.content_type]) ? p.content_type : 'anime';
      if (typeEl && TYPE_META[ct]) typeEl.value = ct;
      syncTypeFields({{ keepUnit: true, keepActivity: true }});
      if (unitEl && p.unit && UNIT_META[p.unit]) unitEl.value = p.unit;
      else if (unitEl) unitEl.value = (TYPE_META[ct] || TYPE_META.anime).unit;
      if (activityEl && p.activity && VALID_ACTIVITIES.has(p.activity)) activityEl.value = p.activity;
      else if (activityEl) activityEl.value = (TYPE_META[ct] || TYPE_META.anime).activity;
      syncAmountLabel();
      if (titleEl) titleEl.value = p.title || '';
      _selectedKey = p.series_key || '';
      if (seriesEl) seriesEl.value = _selectedKey;
      if (amountEl && p.amount != null) amountEl.value = String(p.amount);
      if (p.language) setLanguageValue(p.language);
      if (notesEl) notesEl.value = p.notes || '';
      const pMode = (p.tadoku_mode === 'auto' || p.tadoku_mode === 'never') ? p.tadoku_mode : 'pending';
      if (presetModeEl) presetModeEl.value = pMode;
      if (hintEl) {{
        const parts = ['Preset: ' + (p.name || p.title || '')];
        if (p.activity) parts.push(p.activity);
        if (p.amount != null && p.unit) parts.push(`${{p.amount}} ${{p.unit}}`);
        parts.push(PRESET_MODE_LABEL[pMode] || pMode);
        hintEl.textContent = parts.join(' · ');
      }}
    }}
    async function loadPresets(force) {{
      if (_presetsCache && !force) {{
        renderPresets(_presetsCache);
        return _presetsCache;
      }}
      try {{
        const r = await fetch('/api/quick-log/presets', {{ cache: 'no-store' }});
        if (r.ok) {{
          const data = await r.json();
          _presetsCache = Array.isArray(data) ? data : [];
          renderPresets(_presetsCache);
          return _presetsCache;
        }}
      }} catch (e) {{}}
      _presetsCache = _presetsCache || [];
      renderPresets(_presetsCache);
      return _presetsCache;
    }}
    function closePresetSaveRow() {{
      if (presetSaveRow) presetSaveRow.hidden = true;
      if (presetNameEl) presetNameEl.value = '';
    }}
    async function saveCurrentAsPreset() {{
      setQlError('');
      const name = (presetNameEl && presetNameEl.value || '').trim();
      const title = (titleEl && titleEl.value || '').trim();
      const amount = Number(amountEl && amountEl.value);
      if (!name) {{ setQlError('Preset name required'); presetNameEl?.focus(); return; }}
      if (!title) {{ setQlError('Title required before saving preset'); titleEl?.focus(); return; }}
      if (!(amount > 0)) {{ setQlError('Amount must be > 0 before saving preset'); amountEl?.focus(); return; }}
      const ct = (typeEl && typeEl.value) || 'anime';
      const meta = TYPE_META[ct] || TYPE_META.anime;
      const modeVal = (presetModeEl && presetModeEl.value) || 'pending';
      const payload = {{
        name,
        title,
        content_type: ct,
        amount,
        unit: (unitEl && unitEl.value) || meta.unit || 'minutes',
        activity: (activityEl && activityEl.value) || meta.activity || 'listening',
        language: (langEl && langEl.value) || 'ja',
        tadoku_mode: (modeVal === 'auto' || modeVal === 'never') ? modeVal : 'pending',
      }};
      const notes = (notesEl && notesEl.value || '').trim();
      if (notes) payload.notes = notes;
      const sk = (seriesEl && seriesEl.value || '').trim();
      if (sk) payload.series_key = sk;
      if (presetConfirmBtn) presetConfirmBtn.disabled = true;
      try {{
        const r = await fetch('/api/quick-log/presets', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload),
        }});
        let j = null; try {{ j = await r.json(); }} catch (e) {{}}
        if (!r.ok) {{
          setQlError((j && j.detail) ? String(j.detail) : 'Could not save preset');
          return;
        }}
        closePresetSaveRow();
        await loadPresets(true);
        if (hintEl) hintEl.textContent = 'Saved preset: ' + name;
      }} catch (e) {{
        setQlError('Could not save preset (network)');
      }} finally {{
        if (presetConfirmBtn) presetConfirmBtn.disabled = false;
      }}
    }}
    if (savePresetBtn) savePresetBtn.addEventListener('click', () => {{
      if (!presetSaveRow) return;
      const show = presetSaveRow.hidden;
      presetSaveRow.hidden = !show;
      if (show && presetNameEl) {{
        if (!presetNameEl.value.trim() && titleEl && titleEl.value.trim()) {{
          presetNameEl.value = titleEl.value.trim();
        }}
        presetNameEl.focus();
        presetNameEl.select();
      }}
    }});
    if (presetCancelBtn) presetCancelBtn.addEventListener('click', closePresetSaveRow);
    if (presetConfirmBtn) presetConfirmBtn.addEventListener('click', saveCurrentAsPreset);
    if (presetNameEl) presetNameEl.addEventListener('keydown', (ev) => {{
      if (ev.key === 'Enter') {{ ev.preventDefault(); saveCurrentAsPreset(); }}
      else if (ev.key === 'Escape') {{ ev.stopPropagation(); closePresetSaveRow(); }}
    }});
    async function ensureCatalog() {{
      if (_catCache) return _catCache;
      if (_catPromise) return _catPromise;
      _catPromise = (async () => {{
        try {{
          const [catRes, progRes] = await Promise.all([
            fetch('/api/catalog'),
            fetch('/api/progress').catch(() => null),
          ]);
          const cat = catRes.ok ? await catRes.json() : [];
          _catCache = Array.isArray(cat) ? cat : [];
          _progByKey = {{}};
          if (progRes && progRes.ok) {{
            const prog = await progRes.json();
            for (const it of (prog && prog.items) || []) {{
              if (it && it.series_key) _progByKey[it.series_key] = it;
            }}
          }}
        }} catch (e) {{
          _catCache = _catCache || [];
        }} finally {{
          _catPromise = null;
        }}
        return _catCache;
      }})();
      return _catPromise;
    }}
    function nextPosition(p, ct) {{
      const meta = TYPE_META[ct] || TYPE_META.anime;
      if (!p || meta.pos === 'none') return {{ season: null, episode: null, label: '' }};
      const vol = meta.pos === 'vol';
      let s = vol ? null : p.progress_season;
      let e = p.progress_episode;
      if (e == null && p.max_episode != null) e = p.max_episode;
      if (e == null && p.episodes_logged) e = p.episodes_logged;
      if (e == null) {{
        if (vol) return {{ season: null, episode: 1, label: 'Vol 1' }};
        return {{ season: s != null ? s : 1, episode: 1, label: 'S01E01' }};
      }}
      e = Number(e) + 1;
      if (!vol && s != null) {{
        const tot = (p.season_totals && p.season_totals[String(s)]) || null;
        if (tot != null && e > Number(tot)) {{ s = Number(s) + 1; e = 1; }}
      }}
      const label = vol ? `Vol ${{e}}` : (s != null ? `S${{String(s).padStart(2,'0')}}E${{String(e).padStart(2,'0')}}` : `E${{String(e).padStart(2,'0')}}`);
      return {{ season: s, episode: e, label }};
    }}
    function closeSuggest() {{
      if (!suggestEl) return;
      suggestEl.hidden = true;
      suggestEl.innerHTML = '';
      _suggestHits = [];
      _activeIdx = -1;
      if (titleEl) {{
        titleEl.setAttribute('aria-expanded', 'false');
        titleEl.removeAttribute('aria-activedescendant');
      }}
    }}
    function paintSuggest(hits) {{
      if (!suggestEl) return;
      _suggestHits = hits.slice(0, 8);
      _activeIdx = -1;
      if (!_suggestHits.length) {{ closeSuggest(); return; }}
      suggestEl.innerHTML = _suggestHits.map((h, i) => `
        <button type="button" class="ql-opt" role="option" id="fab-ql-opt-${{i}}" aria-selected="false" data-idx="${{i}}">
          <span class="ql-opt-title">${{esc(h.display_title || h.series_key)}}${{h._ai ? ' · AI' : ''}}</span>
          <span class="ql-opt-sub">${{esc(h.content_type || '')}}${{h.default_unit ? (' · ' + esc(h.default_unit)) : ''}} · ${{esc(h.series_key || '')}}</span>
        </button>`).join('');
      suggestEl.hidden = false;
      if (titleEl) titleEl.setAttribute('aria-expanded', 'true');
      suggestEl.querySelectorAll('.ql-opt').forEach(btn => {{
        btn.addEventListener('pointerdown', (ev) => {{
          ev.preventDefault();
          pickSuggest(Number(btn.dataset.idx));
        }});
      }});
    }}
    function highlightSuggest(idx) {{
      if (!suggestEl || !_suggestHits.length) return;
      _activeIdx = ((idx % _suggestHits.length) + _suggestHits.length) % _suggestHits.length;
      suggestEl.querySelectorAll('.ql-opt').forEach((btn, i) => {{
        const on = i === _activeIdx;
        btn.classList.toggle('is-active', on);
        btn.setAttribute('aria-selected', on ? 'true' : 'false');
        if (on && titleEl) {{
          titleEl.setAttribute('aria-activedescendant', btn.id);
          btn.scrollIntoView({{ block: 'nearest' }});
        }}
      }});
    }}
    async function pickSuggest(idx) {{
      const h = _suggestHits[idx];
      if (!h) return;
      _selectedKey = h.series_key || '';
      if (titleEl) titleEl.value = h.display_title || h.series_key || '';
      if (seriesEl) seriesEl.value = _selectedKey;
      const ct = (h.content_type && TYPE_META[h.content_type]) ? h.content_type : ((typeEl && typeEl.value) || 'anime');
      if (typeEl && TYPE_META[ct]) {{
        typeEl.value = ct;
        syncTypeFields();
      }}
      const catUnit = (h.default_unit && UNIT_META[h.default_unit]) ? h.default_unit : '';
      if (unitEl && catUnit) {{
        unitEl.value = catUnit;
        syncAmountLabel();
      }}
      closeSuggest();
      const meta = TYPE_META[ct] || TYPE_META.anime;
      const p = _selectedKey ? _progByKey[_selectedKey] : null;
      const next = nextPosition(p, ct);
      if (meta.pos !== 'none') {{
        if (seasonEl) seasonEl.value = next.season != null ? String(next.season) : '';
        if (epEl) epEl.value = next.episode != null ? String(next.episode) : '';
      }}
      let lastLog = null;
      if (_selectedKey) {{
        try {{
          const lr = await fetch('/api/logs?series_key=' + encodeURIComponent(_selectedKey) + '&limit=1');
          if (lr.ok) {{
            const rows = await lr.json();
            if (Array.isArray(rows) && rows.length) lastLog = rows[0];
          }}
        }} catch (e) {{}}
      }}
      if (_selectedKey !== (h.series_key || '')) return;
      if (!catUnit && lastLog && lastLog.unit && UNIT_META[lastLog.unit] && unitEl) {{
        unitEl.value = lastLog.unit;
        syncAmountLabel();
      }}
      if (lastLog && lastLog.activity && VALID_ACTIVITIES.has(lastLog.activity) && activityEl) {{
        activityEl.value = lastLog.activity;
      }}
      if (lastLog && lastLog.language) {{
        setLanguageValue(lastLog.language);
      }}
      const amt = (lastLog && Number(lastLog.amount) > 0) ? lastLog.amount : meta.defAmt;
      if (amountEl && amt != null && !amountEl.value) amountEl.value = String(amt);
      else if (amountEl && amt != null && !_openedFromStopwatch) amountEl.value = String(amt);
      if (hintEl) {{
        const parts = [ct];
        if (catUnit) parts.push('unit: ' + catUnit);
        if (next.label) parts.push('next ' + next.label);
        if (lastLog && lastLog.amount != null) parts.push(`last ${{lastLog.amount}} ${{lastLog.unit || ''}}`.trim());
        hintEl.textContent = parts.join(' · ');
      }}
      if (amountEl) amountEl.focus();
    }}
    async function onTitleInput() {{
      _selectedKey = '';
      if (seriesEl) seriesEl.value = '';
      if (hintEl) hintEl.textContent = '';
      const q = norm(titleEl && titleEl.value);
      if (q.length < 1) {{ closeSuggest(); return; }}
      const cat = await ensureCatalog();
      const hits = cat.filter(c => norm([c.display_title, c.series_key, c.aliases].join(' ')).includes(q));
      paintSuggest(hits);
    }}
    if (titleEl) {{
      titleEl.addEventListener('input', onTitleInput);
      titleEl.addEventListener('focus', () => ensureCatalog());
      titleEl.addEventListener('blur', () => setTimeout(closeSuggest, 140));
      titleEl.addEventListener('keydown', (ev) => {{
        if (!suggestEl || suggestEl.hidden) return;
        if (ev.key === 'ArrowDown') {{ ev.preventDefault(); highlightSuggest(_activeIdx + 1); }}
        else if (ev.key === 'ArrowUp') {{ ev.preventDefault(); highlightSuggest(_activeIdx <= 0 ? _suggestHits.length - 1 : _activeIdx - 1); }}
        else if (ev.key === 'Enter' && _activeIdx >= 0) {{ ev.preventDefault(); pickSuggest(_activeIdx); }}
        else if (ev.key === 'Escape') {{ ev.stopPropagation(); closeSuggest(); }}
      }});
    }}
    function cancelAi() {{
      _aiSeq++;
      if (_aiCtrl) _aiCtrl.abort();
      _aiCtrl = null;
      if (aiFindBtn) aiFindBtn.disabled = false;
      if (aiCancelBtn) aiCancelBtn.hidden = true;
      if (aiMsgEl) aiMsgEl.textContent = '';
    }}
    if (aiCancelBtn) aiCancelBtn.addEventListener('click', cancelAi);
    if (aiFindBtn) {{
      aiFindBtn.addEventListener('click', async () => {{
        cancelAi();
        const query = (titleEl && titleEl.value || '').trim();
        const kind = (typeEl && typeEl.value) || '';
        if (query.length < 2) {{ if (aiMsgEl) aiMsgEl.textContent = 'Enter at least 2 characters.'; return; }}
        const seq = _aiSeq, ctrl = new AbortController();
        _aiCtrl = ctrl;
        aiFindBtn.disabled = true;
        if (aiCancelBtn) aiCancelBtn.hidden = false;
        if (aiMsgEl) aiMsgEl.textContent = 'Finding similar titles…';
        try {{
          const cat = await ensureCatalog();
          const r = await fetch('/api/catalog/suggestions', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify({{ query, content_type: kind }}),
            signal: ctrl.signal,
          }});
          if (!r.ok) throw new Error('unavailable');
          const data = await r.json();
          if (seq !== _aiSeq) return;
          if (data.available === false) {{
            if (aiMsgEl) aiMsgEl.textContent = data.reason === 'scope_unverified'
              ? 'Use normal search for a specific season or edition.'
              : 'Local AI unavailable. Normal title search still works.';
            return;
          }}
          const q = norm(query);
          const hits = cat.filter(c => norm([c.display_title, c.series_key, c.aliases].join(' ')).includes(q));
          const seen = new Set(hits.map(h => h.series_key));
          let added = 0;
          for (const row of data.suggestions || []) {{
            const c = cat.find(x => x.series_key === row.series_key && x.content_type === kind);
            if (c && !seen.has(c.series_key)) {{ hits.push({{ ...c, _ai: true }}); seen.add(c.series_key); added++; }}
          }}
          paintSuggest(hits);
          if (aiMsgEl) aiMsgEl.textContent = added ? `${{added}} similar title(s) added.` : 'No additional close matches.';
        }} catch (e) {{
          if (seq === _aiSeq && aiMsgEl) aiMsgEl.textContent = 'Lookup unavailable. Normal title search still works.';
        }} finally {{
          if (seq === _aiSeq) {{ _aiCtrl = null; aiFindBtn.disabled = false; if (aiCancelBtn) aiCancelBtn.hidden = true; }}
        }}
      }});
    }}
    let _qlReturnFocus = null;
    const qlErrEl = document.getElementById('fab-ql-err');
    function setQlError(msg) {{
      if (!qlErrEl) return;
      qlErrEl.textContent = msg || '';
      qlErrEl.hidden = !msg;
      if (msg && typeof qlErrEl.scrollIntoView === 'function') {{
        qlErrEl.scrollIntoView({{ block: 'nearest', behavior: 'auto' }});
      }}
    }}
    form.addEventListener('input', () => setQlError(''));
    if (tsNowBtn) tsNowBtn.addEventListener('click', () => {{
      if (tsEl) tsEl.value = '';
    }});
    const tabManualBtn = document.getElementById('fab-ql-tab-manual');
    const tabYtBtn = document.getElementById('fab-ql-tab-yt');
    const ytForm = document.getElementById('fab-ql-yt-form');
    const ytUrlEl = document.getElementById('fab-ql-yt-url');
    const ytMinEl = document.getElementById('fab-ql-yt-minutes');
    const ytNotesEl = document.getElementById('fab-ql-yt-notes');
    const ytUseTsEl = document.getElementById('fab-ql-yt-use-ts');
    const ytRewatchEl = document.getElementById('fab-ql-yt-rewatch');
    const ytInfoEl = document.getElementById('fab-ql-yt-info');
    const ytErrEl = document.getElementById('fab-ql-yt-err');
    const ytSubBtn = document.getElementById('fab-ql-yt-submit');
    const ytQueueBtn = document.getElementById('fab-ql-yt-queue');
    const ytLocalBtn = document.getElementById('fab-ql-yt-local');
    const ytSnippetEl = document.getElementById('fab-ql-yt-snippet');
    const ytCopyBtn = document.getElementById('fab-ql-yt-copy');

    function setYtInfo(msg) {{
      if (!ytInfoEl) return;
      ytInfoEl.textContent = msg || '';
      ytInfoEl.hidden = !msg;
    }}
    function setYtError(msg) {{
      if (!ytErrEl) return;
      ytErrEl.textContent = msg || '';
      ytErrEl.hidden = !msg;
      if (msg && typeof ytErrEl.scrollIntoView === 'function') {{
        ytErrEl.scrollIntoView({{ block: 'nearest', behavior: 'auto' }});
      }}
    }}
    function ytBuildSnippet() {{
      const origin = (window.location && window.location.origin && window.location.origin !== 'null')
        ? window.location.origin
        : '';
      return [
        'POST ' + origin + '/api/webhooks/youtube-url',
        'Header: X-Webhook-Secret: <YOUR_WEBHOOK_SECRET>',
        'Header: Content-Type: application/json',
        'Body: {{"url": "<Shared Text>"}}',
      ].join('\\n');
    }}
    function refreshYtSnippet() {{
      if (ytSnippetEl) ytSnippetEl.textContent = ytBuildSnippet();
    }}
    function setQlTab(tab, opts) {{
      opts = opts || {{}};
      const isYt = tab === 'youtube' && Boolean(ytForm);
      form.hidden = isYt;
      if (ytForm) ytForm.hidden = !isYt;
      if (tabManualBtn) {{
        tabManualBtn.classList.toggle('is-active', !isYt);
        tabManualBtn.setAttribute('aria-selected', !isYt ? 'true' : 'false');
      }}
      if (tabYtBtn) {{
        tabYtBtn.classList.toggle('is-active', isYt);
        tabYtBtn.setAttribute('aria-selected', isYt ? 'true' : 'false');
      }}
      if (isYt) {{
        setQlError('');
        refreshYtSnippet();
        if (opts.focus !== false && ytUrlEl) setTimeout(() => ytUrlEl.focus(), 30);
      }} else {{
        setYtError('');
        if (opts.focus !== false && titleEl) setTimeout(() => titleEl.focus(), 30);
      }}
    }}
    if (tabManualBtn) tabManualBtn.addEventListener('click', () => setQlTab('manual'));
    if (tabYtBtn) tabYtBtn.addEventListener('click', () => setQlTab('youtube'));
    if (ytForm) ytForm.addEventListener('input', () => setYtError(''));
    if (ytCopyBtn) ytCopyBtn.addEventListener('click', async () => {{
      const text = ytBuildSnippet();
      let copied = false;
      try {{
        if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {{
          await navigator.clipboard.writeText(text);
          copied = true;
        }}
      }} catch (e) {{}}
      if (!copied) {{
        try {{
          const ta = document.createElement('textarea');
          ta.value = text;
          ta.style.position = 'fixed';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.select();
          copied = document.execCommand('copy');
          document.body.removeChild(ta);
        }} catch (e) {{}}
      }}
      const prev = ytCopyBtn.textContent;
      ytCopyBtn.textContent = copied ? 'Copied!' : 'Select & copy above';
      setTimeout(() => {{ ytCopyBtn.textContent = prev || 'Copy snippet'; }}, 1800);
    }});
    async function ytSubmit(mode) {{
      const tadokuMode = (mode === 'auto' || mode === 'never') ? mode : 'pending';
      setYtError('');
      const rawUrl = (ytUrlEl && ytUrlEl.value || '').trim();
      if (!rawUrl) {{
        setYtError('Paste a YouTube URL or Share text');
        ytUrlEl?.focus();
        return;
      }}
      const body = {{ url: rawUrl, mode: tadokuMode }};
      const rawMin = (ytMinEl && ytMinEl.value || '').trim();
      if (rawMin !== '') {{
        const pm = Number(rawMin);
        if (!(pm > 0)) {{
          setYtError('Minutes override must be > 0');
          ytMinEl?.focus();
          return;
        }}
        body.partial_minutes = pm;
      }}
      if (ytUseTsEl && ytUseTsEl.checked) body.use_timestamp_as_partial = true;
      if (ytRewatchEl && ytRewatchEl.checked) body.allow_rewatch = true;
      const ytNotes = (ytNotesEl && ytNotesEl.value || '').trim();
      if (ytNotes) body.notes = ytNotes;
      if (ytSubBtn) ytSubBtn.disabled = true;
      if (ytQueueBtn) ytQueueBtn.disabled = true;
      if (ytLocalBtn) ytLocalBtn.disabled = true;
      try {{
        const r = await fetch('/api/quick-log/youtube-url', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(body),
        }});
        let j = null; try {{ j = await r.json(); }} catch (e) {{}}
        if (r.status === 422) {{
          const errCode = (j && (j.error || (j.detail && j.detail.error))) || '';
          if (errCode === 'duration_unavailable') {{
            const rTitle = (j && j.title) || (j && j.detail && j.detail.title) || '';
            const rChan = (j && j.channel_title) || (j && j.detail && j.detail.channel_title) || '';
            const label = rTitle ? (rChan ? (rTitle + ' — ' + rChan) : rTitle) : (j && j.video_id ? ('Video ' + j.video_id) : 'Video detected');
            setYtInfo('Resolved: ' + label);
            setYtError((j && j.message) || 'Could not detect video length — enter minutes to log');
            if (ytMinEl) {{ ytMinEl.focus(); ytMinEl.select(); }}
            return;
          }}
          const msg = (j && (j.message || (typeof j.detail === 'string' ? j.detail : ''))) || 'Could not parse YouTube URL';
          setYtError(msg);
          return;
        }}
        if (!r.ok) {{
          const msg = (j && (j.message || (typeof j.detail === 'string' ? j.detail : ''))) || ('YouTube log failed (HTTP ' + r.status + ')');
          setYtError(msg);
          return;
        }}
        if (j && j.accepted === false) {{
          setYtError(j.message || 'Already logged');
          if (j.reason === 'duplicate') {{
            setYtInfo('Already logged. Check "Allow rewatch today" to log a rewatch.');
          }}
          return;
        }}
        if (ytUrlEl) ytUrlEl.value = '';
        if (ytMinEl) ytMinEl.value = '';
        if (ytNotesEl) ytNotesEl.value = '';
        if (ytUseTsEl) ytUseTsEl.checked = false;
        if (ytRewatchEl) ytRewatchEl.checked = false;
        setYtInfo('');
        setYtError('');
        dlg.close();
        const toastMsg = (j && j.message) || ('Logged #' + ((j && j.log_id) || ''));
        window.showAppToast(toastMsg, {{ logId: j && j.log_id }});
        if (typeof loadQueue === 'function') loadQueue();
        if (typeof loadRecentLogs === 'function') loadRecentLogs();
        if (typeof refreshMetrics === 'function') refreshMetrics();
        if (typeof refreshDashboardSummary === 'function') refreshDashboardSummary();
        if (typeof refreshImmersionVisuals === 'function') refreshImmersionVisuals(true);
        if (typeof loadLogs === 'function') loadLogs();
      }} catch (e) {{
        setYtError('YouTube log failed (network)');
      }} finally {{
        if (ytSubBtn) ytSubBtn.disabled = false;
        if (ytQueueBtn) ytQueueBtn.disabled = false;
        if (ytLocalBtn) ytLocalBtn.disabled = false;
      }}
    }}
    if (ytForm) ytForm.addEventListener('submit', (ev) => {{ ev.preventDefault(); ytSubmit('auto'); }});
    if (ytQueueBtn) ytQueueBtn.addEventListener('click', () => ytSubmit('pending'));
    if (ytLocalBtn) ytLocalBtn.addEventListener('click', () => ytSubmit('never'));

    async function hydratePrefillFromSeries(seriesKey, ct, prefill) {{
      if (!seriesKey) return;
      const cat = await ensureCatalog();
      if (_selectedKey !== seriesKey) return;
      const meta = TYPE_META[ct] || TYPE_META.anime;
      const catItem = (cat || []).find(c => c.series_key === seriesKey);
      const catUnit = (catItem && catItem.default_unit && UNIT_META[catItem.default_unit]) ? catItem.default_unit : '';
      if (!prefill.unit && catUnit && unitEl) {{
        unitEl.value = catUnit;
        syncAmountLabel();
      }}
      const p = _progByKey[seriesKey] || null;
      const next = nextPosition(p, ct);
      const hasSeason = prefill.season_number != null || prefill.season != null;
      const hasEpisode = prefill.episode_number != null || prefill.episode != null;
      if (meta.pos !== 'none') {{
        if (!hasSeason && seasonEl && !seasonEl.value && next.season != null) {{
          seasonEl.value = String(next.season);
        }}
        if (!hasEpisode && epEl && !epEl.value && next.episode != null) {{
          epEl.value = String(next.episode);
        }}
      }}
      let lastLog = null;
      try {{
        const lr = await fetch('/api/logs?series_key=' + encodeURIComponent(seriesKey) + '&limit=1');
        if (lr.ok) {{
          const rows = await lr.json();
          if (Array.isArray(rows) && rows.length) lastLog = rows[0];
        }}
      }} catch (e) {{}}
      if (_selectedKey !== seriesKey) return;
      if (!prefill.unit && !catUnit && lastLog && lastLog.unit && UNIT_META[lastLog.unit] && unitEl) {{
        unitEl.value = lastLog.unit;
        syncAmountLabel();
      }}
      if (!prefill.activity && lastLog && lastLog.activity && VALID_ACTIVITIES.has(lastLog.activity) && activityEl) {{
        activityEl.value = lastLog.activity;
      }}
      if (!prefill.language && lastLog && lastLog.language) {{
        setLanguageValue(lastLog.language);
      }}
      if (prefill.amount == null && !_openedFromStopwatch && amountEl && !amountEl.value) {{
        const amt = (lastLog && Number(lastLog.amount) > 0) ? lastLog.amount : meta.defAmt;
        if (amt != null) amountEl.value = String(amt);
      }}
      if (hintEl && !prefill.hint && !prefill.fromStopwatch) {{
        const parts = [ct];
        if (next.label) parts.push('next ' + next.label);
        if (lastLog && lastLog.amount != null) parts.push(`last ${{lastLog.amount}} ${{lastLog.unit || ''}}`.trim());
        hintEl.textContent = parts.join(' · ');
      }}
    }}

    window.openQuickLog = function(prefill) {{
      prefill = (prefill && typeof prefill === 'object' && !(prefill instanceof Event)) ? prefill : {{}};
      const hasWorkPrefill = Boolean(prefill.title != null || prefill.series_key != null);
      if (!dlg.open) _qlReturnFocus = document.activeElement;
      _openedFromStopwatch = Boolean(prefill.fromStopwatch);
      setQlError('');
      setYtError('');
      setYtInfo('');
      closePresetSaveRow();
      const startTab = (prefill.tab === 'youtube' || prefill.youtubeUrl) ? 'youtube' : 'manual';
      if (prefill.youtubeUrl && ytUrlEl) {{
        ytUrlEl.value = String(prefill.youtubeUrl);
      }}
      if (prefill.content_type && typeEl && TYPE_META[prefill.content_type]) {{
        typeEl.value = prefill.content_type;
      }}
      syncTypeFields({{ keepUnit: Boolean(prefill.unit), keepActivity: Boolean(prefill.activity) }});
      if (prefill.unit && unitEl && UNIT_META[prefill.unit]) {{
        unitEl.value = prefill.unit;
      }}
      if (prefill.activity && activityEl && VALID_ACTIVITIES.has(prefill.activity)) {{
        activityEl.value = prefill.activity;
      }}
      syncAmountLabel();
      if (hasWorkPrefill) {{
        const sk = prefill.series_key != null ? String(prefill.series_key).trim() : '';
        _selectedKey = sk;
        if (seriesEl) seriesEl.value = sk;
        if (amountEl && prefill.amount == null && !_openedFromStopwatch) amountEl.value = '';
        if (seasonEl) seasonEl.value = '';
        if (epEl) epEl.value = '';
        if (notesEl) notesEl.value = '';
        if (hintEl) hintEl.textContent = '';
      }}
      if (prefill.amount != null && amountEl) {{
        amountEl.value = String(prefill.amount);
      }}
      if (prefill.title != null && titleEl) {{
        titleEl.value = String(prefill.title);
      }}
      if (prefill.language) {{
        setLanguageValue(prefill.language);
      }}
      const preSeason = prefill.season_number != null ? prefill.season_number : prefill.season;
      const preEp = prefill.episode_number != null ? prefill.episode_number : prefill.episode;
      const activeCt = (typeEl && typeEl.value) || 'anime';
      const activeMeta = TYPE_META[activeCt] || TYPE_META.anime;
      if (activeMeta.pos !== 'none') {{
        if (preSeason != null && seasonEl && activeMeta.pos === 'se') {{
          seasonEl.value = String(preSeason);
        }}
        if (preEp != null && epEl) {{
          epEl.value = String(preEp);
        }}
      }}
      if (prefill.notes != null && notesEl) {{
        notesEl.value = String(prefill.notes);
      }}
      if (prefill.hint && hintEl) {{
        hintEl.textContent = String(prefill.hint);
      }} else if (prefill.fromStopwatch && hintEl) {{
        hintEl.textContent = `Pre-filled ${{prefill.amount}} min from stopwatch`;
      }}
      closeSuggest();
      syncRepeatLastBtn();
      loadPresets(false);
      setQlTab(startTab, {{ focus: false }});
      if (_selectedKey && hasWorkPrefill) {{
        hydratePrefillFromSeries(_selectedKey, activeCt, prefill);
      }}
      if (!dlg.open) {{
        if (typeof dlg.showModal === 'function') dlg.showModal();
        else dlg.setAttribute('open', '');
      }}
      if (startTab === 'youtube' && ytUrlEl) setTimeout(() => ytUrlEl.focus(), 40);
      else if (prefill.title && amountEl) setTimeout(() => amountEl.focus(), 40);
      else if (titleEl) setTimeout(() => titleEl.focus(), 40);
    }};
    if (fab) fab.addEventListener('click', () => window.openQuickLog());
    if (railBtn) railBtn.addEventListener('click', () => window.openQuickLog());
    if (typeEl) typeEl.addEventListener('change', () => syncTypeFields());
    if (unitEl) unitEl.addEventListener('change', syncAmountLabel);
    const closeBtn = document.getElementById('fab-ql-close');
    if (closeBtn) closeBtn.addEventListener('click', () => dlg.close());
    dlg.addEventListener('close', () => {{
      cancelAi();
      closeSuggest();
      closePresetSaveRow();
      setQlError('');
      setYtError('');
      setYtInfo('');
      _openedFromStopwatch = false;
      if (_qlReturnFocus && typeof _qlReturnFocus.focus === 'function' && _qlReturnFocus.isConnected) {{
        _qlReturnFocus.focus();
      }}
      _qlReturnFocus = null;
    }});
    dlg.addEventListener('click', (ev) => {{ if (ev.target === dlg) dlg.close(); }});

    /* Global keyboard shortcut: Shift+L opens Quick Log outside form inputs */
    document.addEventListener('keydown', (ev) => {{
      if (!ev.shiftKey || ev.ctrlKey || ev.metaKey || ev.altKey) return;
      if (ev.key !== 'L' && ev.key !== 'l' && ev.code !== 'KeyL') return;
      const t = ev.target;
      const tag = t && t.tagName ? t.tagName.toUpperCase() : '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (t && (t.isContentEditable || (typeof t.closest === 'function' && t.closest('[contenteditable]')))) return;
      if (dlg.open) return;
      ev.preventDefault();
      window.openQuickLog();
    }});

    async function fabSubmit(mode) {{
      const tadokuMode = (mode === 'auto' || mode === 'never') ? mode : 'pending';
      const andApprove = tadokuMode === 'auto';
      setQlError('');
      const title = (titleEl && titleEl.value || '').trim();
      const amount = Number(amountEl && amountEl.value);
      if (!title) {{ setQlError('Title required'); titleEl?.focus(); return; }}
      if (!(amount > 0)) {{ setQlError('Amount must be > 0'); amountEl?.focus(); return; }}
      const ct = (typeEl && typeEl.value) || 'anime';
      const meta = TYPE_META[ct] || TYPE_META.anime;
      const chosenUnit = (unitEl && unitEl.value) || meta.unit || 'minutes';
      const chosenActivity = (activityEl && activityEl.value) || meta.activity || 'listening';
      const chosenLang = (langEl && langEl.value) || 'ja';
      const body = {{
        content_type: ct,
        title,
        amount,
        unit: chosenUnit,
        activity: chosenActivity,
        language: chosenLang,
        source: 'manual',
        tadoku_mode: tadokuMode,
      }};
      const rawTs = (tsEl && tsEl.value || '').trim();
      if (rawTs) {{
        const utcIso = localDatetimeToUtcIso(rawTs);
        if (!utcIso) {{ setQlError('Invalid date/time'); tsEl?.focus(); return; }}
        body.timestamp = utcIso;
      }}
      const sk = (seriesEl && seriesEl.value || '').trim();
      if (sk) body.series_key = sk;
      const notes = (notesEl && notesEl.value || '').trim();
      if (notes) body.notes = notes;
      if (meta.pos === 'se') {{
        const sv = seasonEl && seasonEl.value !== '' ? Number(seasonEl.value) : null;
        const ev = epEl && epEl.value !== '' ? Number(epEl.value) : null;
        if (sv != null && !Number.isNaN(sv)) body.season = sv;
        if (ev != null && !Number.isNaN(ev)) body.episode = ev;
      }} else if (meta.pos === 'vol') {{
        const ev = epEl && epEl.value !== '' ? Number(epEl.value) : null;
        if (ev != null && !Number.isNaN(ev)) body.episode = ev;
      }}
      const subBtn = document.getElementById('fab-ql-submit');
      const qBtn = document.getElementById('fab-ql-queue');
      const locBtn = document.getElementById('fab-ql-local');
      if (subBtn) subBtn.disabled = true;
      if (qBtn) qBtn.disabled = true;
      if (locBtn) locBtn.disabled = true;
      try {{
        const r = await fetch('/api/logs', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(body),
        }});
        let j = null; try {{ j = await r.json(); }} catch (e) {{}}
        if (!r.ok) {{
          setQlError((j && j.detail) ? String(j.detail) : 'Log failed');
          return;
        }}
        let toastLabel = (
          tadokuMode === 'auto' ? 'Submitted #'
          : tadokuMode === 'never' ? 'Saved locally #'
          : 'Queued #'
        ) + j.id + ' · ' + title;
        if (andApprove && j.id) {{
          const ar = await fetch('/api/logs/' + j.id + '/approve', {{ method: 'POST' }});
          if (!ar.ok) {{
            let aj = null; try {{ aj = await ar.json(); }} catch (e) {{}}
            toastLabel = 'Logged #' + j.id + ', but submit failed: ' + ((aj && aj.detail) ? String(aj.detail) : ('HTTP ' + ar.status));
          }}
        }}
        saveLastQuickLog({{
          title,
          content_type: ct,
          amount,
          unit: chosenUnit,
          activity: chosenActivity,
          language: chosenLang,
          series_key: sk || '',
          notes: notes || '',
        }});
        if (_openedFromStopwatch) {{
          swDoReset();
          _openedFromStopwatch = false;
        }}
        if (titleEl) titleEl.value = '';
        if (amountEl) amountEl.value = '';
        if (seasonEl) seasonEl.value = '';
        if (epEl) epEl.value = '';
        if (notesEl) notesEl.value = '';
        if (seriesEl) seriesEl.value = '';
        if (tsEl) tsEl.value = '';
        if (hintEl) hintEl.textContent = '';
        _selectedKey = '';
        dlg.close();
        window.showAppToast(toastLabel, {{ logId: j.id }});
        if (typeof loadQueue === 'function') loadQueue();
        if (typeof loadRecentLogs === 'function') loadRecentLogs();
        if (typeof refreshMetrics === 'function') refreshMetrics();
        if (typeof refreshDashboardSummary === 'function') refreshDashboardSummary();
        if (typeof refreshImmersionVisuals === 'function') refreshImmersionVisuals(true);
        if (typeof loadLogs === 'function') loadLogs();
      }} catch (e) {{
        setQlError('Log failed (network)');
      }} finally {{
        if (subBtn) subBtn.disabled = false;
        if (qBtn) qBtn.disabled = false;
        if (locBtn) locBtn.disabled = false;
      }}
    }}
    form.addEventListener('submit', (ev) => {{ ev.preventDefault(); fabSubmit('auto'); }});
    const qOnly = document.getElementById('fab-ql-queue');
    if (qOnly) qOnly.addEventListener('click', () => fabSubmit('pending'));
    const locOnly = document.getElementById('fab-ql-local');
    if (locOnly) locOnly.addEventListener('click', () => fabSubmit('never'));
  }}
}})();
</script>
"""
