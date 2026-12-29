"""HTML page builders for Immersion Tracker UI."""

from __future__ import annotations

from html import escape

from app import __version__
from app.core.config import get_settings
from app.web.icons import icon
from app.web.logs_ui import logs_page as _logs_page_html
from app.web.momentum_ui import MOMENTUM_CSS, MOMENTUM_JS
from app.web.progress_ui import progress_page as _progress_page_html
from app.web.queue_ui import QUEUE_JS
from app.web.reading_ui import (
    READING_CSS,
    READING_JS,
    reading_fold_html,
    reading_page as _reading_page_html,
)
from app.web.styles import ASSET_VERSION, nav_html


def _tool_urls() -> dict[str, str]:
    s = get_settings()
    sheets = s.yaml_config.sheets
    tadoku = s.yaml_config.tadoku
    contest = tadoku.contest
    sheet_url = ""
    if sheets.spreadsheet_id:
        sheet_url = (
            f"https://docs.google.com/spreadsheets/d/{sheets.spreadsheet_id}/edit"
        )
    from app.tadoku.upstream import (
        TADOKU_ORIGIN,
        contest_leaderboard_page_url,
        manual_log_url,
    )

    # tadoku.app 404s bare /contests/{id}; leaderboard page is the public entry.
    contest_url = TADOKU_ORIGIN
    if contest and contest.contest_id:
        contest_url = contest_leaderboard_page_url(contest.contest_id)
    # Configured contest leaderboard (same as tadoku_contest when set)
    club_url = contest_url
    try:
        from app.api.ops_health import get_runtime_tool_urls

        rt_urls = get_runtime_tool_urls()
    except Exception:  # noqa: BLE001
        rt_urls = {
            "plex_url": "http://127.0.0.1:32400/web",
            "jellyfin_url": (s.jellyfin_url or "").strip() or "http://127.0.0.1:8096",
            "tautulli_url": "http://127.0.0.1:8181",
        }
    return {
        "tautulli": rt_urls["tautulli_url"],
        "plex": rt_urls["plex_url"],
        "jellyfin": rt_urls["jellyfin_url"],
        "tadoku": TADOKU_ORIGIN,
        "tadoku_contest": contest_url,
        "tadoku_club": club_url,
        "tadoku_manual": manual_log_url(),
        "sheets": sheet_url,
        "contest_name": (contest.name if contest else "") or "",
        "youtube": "https://www.youtube.com",
    }


_OPS_BANNER_CSS = """
.ops-health-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.9rem;
  margin: 0.65rem auto 0;
  max-width: var(--page-max-wide);
  padding: 0.55rem 0.9rem;
  border: 1px solid rgba(251, 113, 133, 0.45);
  border-radius: var(--radius);
  background: var(--red-bg);
  color: var(--ink);
  font-size: var(--text-sm);
}
.ops-health-banner[hidden] { display: none; }
.ops-health-banner .ops-hb-msg { display: flex; align-items: center; gap: 0.5rem; min-width: 0; flex: 1 1 260px; overflow-wrap: anywhere; }
.ops-health-banner .ops-hb-dot { width: 8px; height: 8px; border-radius: 999px; background: var(--red); flex: 0 0 8px; }
.ops-health-banner .ops-hb-actions { display: flex; align-items: center; gap: 0.55rem; flex: 0 0 auto; }
.ops-health-banner a { color: var(--ink); font-weight: 600; text-decoration: underline; }
@media (max-width: 768px), (pointer: coarse) {
  .ops-health-banner a,
  .ops-health-banner button { display: inline-flex; align-items: center; min-height: var(--hit); }
}
.ops-health-banner button {
  background: transparent;
  border: 1px solid var(--line-strong);
  color: var(--ink-soft);
  border-radius: var(--radius-inner);
  padding: 0.18rem 0.5rem;
  min-height: 1.75rem;
  font-size: var(--text-xs);
  cursor: pointer;
}
.ops-health-banner button:hover { border-color: var(--ink); color: var(--ink); }
"""

_OPS_BANNER_HTML = """
<div id="ops-health-banner" class="ops-health-banner" role="alert" hidden>
  <span class="ops-hb-msg"><span class="ops-hb-dot" aria-hidden="true"></span><span id="ops-hb-text"></span></span>
  <span class="ops-hb-actions">
    <a href="/settings">Open Settings</a>
    <button type="button" id="ops-hb-dismiss" aria-label="Dismiss operational alert for this session">Dismiss</button>
  </span>
</div>
<script>
(function(){
  const bar=document.getElementById('ops-health-banner');
  const txt=document.getElementById('ops-hb-text');
  const btn=document.getElementById('ops-hb-dismiss');
  if(!bar||!txt)return;
  const KEY='opsHealthBannerDismissed';
  let currentFp='';
  if(btn){
    btn.addEventListener('click',()=>{
      bar.hidden=true;
      try{if(currentFp)sessionStorage.setItem(KEY,currentFp);}catch(e){}
    });
  }
  fetch('/api/health/integrations').then(r=>r.ok?r.json():null).then(data=>{
    if(!data||!Number(data.unhealthy_count))return;
    const alerts=Array.isArray(data.alerts)?data.alerts:[];
    const fp=alerts.map(a=>`${a.source}:${a.message}`).sort().join('|')||String(data.unhealthy_count);
    currentFp=fp;
    try{if(sessionStorage.getItem(KEY)===fp)return;}catch(e){}
    if(alerts.length===1){
      const a=alerts[0];
      txt.textContent=`Integration issue (${a.label||a.source}): ${a.message}`;
    }else if(alerts.length>1){
      const names=alerts.slice(0,3).map(a=>a.label||a.source).join(', ');
      txt.textContent=`${alerts.length} integrations need attention (${names}${alerts.length>3?'…':''}).`;
    }else{
      txt.textContent=`${data.unhealthy_count} integration(s) need attention.`;
    }
    bar.hidden=false;
  }).catch(()=>{});
})();
</script>
"""


def _shell(title: str, body: str, active: str = "", extra_css: str = "", *, parent_active: str = "") -> str:
    urls = _tool_urls()
    nav = nav_html(
        active,
        parent_active=parent_active,
        tautulli=escape(urls["tautulli"], quote=True),
        tadoku=escape(urls["tadoku"], quote=True),
        sheets=escape(urls["sheets"], quote=True),
        plex=escape(urls["plex"], quote=True),
        jellyfin=escape(urls["jellyfin"], quote=True),
    )
    show_ops_banner = active in ("home", "queue")
    banner_css = _OPS_BANNER_CSS if show_ops_banner else ""
    banner_html = _OPS_BANNER_HTML if show_ops_banner else ""
    # Optional fonts — fall back to system stacks in CSS if blocked offline
    fonts = (
        '<link rel="preconnect" href="https://fonts.googleapis.com"/>'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>'
        '<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600;700'
        '&family=IBM+Plex+Sans:wght@400;600;700'
        '&display=swap" rel="stylesheet"/>'
    )
    inline_css = f"{banner_css}{extra_css}"
    inline_style_tag = f"\n  <style>{inline_css}</style>" if inline_css else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"/>
  <meta name="color-scheme" content="dark"/>
  <meta name="theme-color" content="#0b0e14"/>
  <title>{escape(title)}</title>
  <link rel="icon" type="image/png" sizes="32x32" href="/static/brand/favicon-32.png"/>
  <link rel="icon" type="image/png" sizes="16x16" href="/static/brand/favicon-16.png"/>
  <link rel="apple-touch-icon" href="/static/brand/icon-128.png"/>
  {fonts}
  <link rel="stylesheet" href="/static/app.css?v={ASSET_VERSION}"/>
  <script src="/static/shell.js?v={ASSET_VERSION}"></script>{inline_style_tag}
</head>
<body>
{nav}
{banner_html}
{body}
</body>
</html>"""


def _queue_chrome(
    urls: dict[str, str],
    *,
    mode: str = "embed",
) -> str:
    """Queue UI chrome for Home embed (details) or /queue page (section).

    Preserves QUEUE_JS IDs: #queue-fold, #q-count, #q-sub, #session-banner,
    #contest, #msg, #auto-chip, #groups.
    """
    toolbar = f"""
    <p class="contest-line" id="contest"></p>
    <div id="session-banner" class="session-banner hidden" role="status"></div>
    <div class="fold-toolbar">
      <div class="inbox-ops-bar">
        <div class="process-cluster">
          <button class="primary process" type="button" onclick="processAll()">Submit ready now</button>
          <span class="auto-chip" id="auto-chip" title="Next automatic submit">auto …</span>
        </div>
        <span class="msg" id="msg" role="status" aria-live="polite"></span>
      </div>
      <span class="links">
        <a href="{escape(urls['tadoku_contest'])}" target="_blank" rel="noopener">Contest ↗</a>
      </span>
    </div>
    <div id="groups"></div>
"""
    if mode == "page":
        return f"""
<section class="queue-page-chrome inbox-section" id="queue-fold" aria-label="Media queue">
  <div class="fold-body" style="padding:0">
    {toolbar}
  </div>
</section>
"""
    return f"""
<details class="fold" id="queue-fold" open>
  <summary>
    <span class="chev">▶</span>
    Media queue
    <span class="count-badge zero" id="q-count">0</span>
    <span class="sub" id="q-sub">loading…</span>
  </summary>
  <div class="fold-body">
    {toolbar}
  </div>
</details>
"""


def _queue_fold_html(urls: dict[str, str]) -> str:
    """Back-compat wrapper → embed mode."""
    return _queue_chrome(urls, mode="embed")


def _recent_logs_fold_html(*, default_open: bool = False) -> str:
    """Recently submitted logs from local DB."""
    open_attr = " open" if default_open else ""
    return f"""
<details class="fold fold-recent fold-quiet" id="recent-logs-fold"{open_attr}>
  <summary>
    <span class="chev">▶</span>
    Recent Tadoku logs
    <span class="count-badge zero" id="recent-count">0</span>
    <span class="sub" id="recent-sub">local · no tadoku query</span>
  </summary>
  <div class="fold-body">
    <p class="contest-line">What this tracker recently marked as submitted (status=pushed). Local database only. Click a row to open its log on tadoku.app.</p>
    <div id="recent-logs"></div>
  </div>
</details>
"""


def _abs_fold_html(*, default_open: bool = False) -> str:
    """Audiobookshelf rolling minutes → Tadoku (mirrors GSM fold shape)."""
    open_attr = " open" if default_open else ""
    hour_parts: list[str] = []
    for h in range(24):
        sel = " selected" if h == 4 else ""
        hour_parts.append(
            f'<option value="{h}"{sel}>{_abs_hour_label(h)}</option>'
        )
    hour_opts = "".join(hour_parts)
    return f"""
<details class="fold fold-gsm fold-quiet fold-abs" id="abs-fold"{open_attr}>
  <summary>
    <span class="chev">▶</span>
    <span class="fold-title">Audiobookshelf</span>
    <span class="count-badge zero" id="abs-count">0</span>
    <span class="sub" id="abs-sub">minutes → Tadoku</span>
  </summary>
  <div class="fold-body abs-body">
    <div id="abs-banner" class="gsm-banner abs-banner" role="status">Checking Audiobookshelf…</div>

    <div class="abs-timeline" id="abs-timeline" hidden>
      <div class="abs-timeline-labels">
        <div class="abs-tl-side">
          <span class="abs-tl-k">Last logged</span>
          <span class="abs-tl-v" id="abs-last-logged">—</span>
        </div>
        <div class="abs-tl-side abs-tl-right">
          <span class="abs-tl-k">Now</span>
          <span class="abs-tl-v" id="abs-now">—</span>
        </div>
      </div>
      <div class="abs-bar-legend" id="abs-bar-legend">
        <span><i class="abs-dot logged"></i> Already logged</span>
        <span><i class="abs-dot pending"></i> To log</span>
        <span><i class="abs-dot empty"></i> Remaining</span>
        <span class="abs-bar-total" id="abs-leg-total">0 items</span>
      </div>
    </div>

    <div class="gsm-actions abs-actions" id="abs-actions" hidden>
      <button type="button" class="primary process" id="abs-submit-btn" disabled>Log selected</button>
      <button type="button" class="secondary" id="abs-log-all-btn">Log all</button>
    </div>
    <div id="abs-msg" class="gsm-msg" aria-live="polite"></div>

    <div class="abs-list-wrap" id="abs-table-wrap" hidden>
      <div class="abs-list-head">
        <label class="abs-select-all" title="Select all">
          <input type="checkbox" id="abs-select-all"/>
          <span>Select</span>
        </label>
        <span class="abs-list-hint" id="abs-list-hint"></span>
      </div>
      <div class="abs-list-scroll">
        <table class="abs-table">
          <colgroup>
            <col class="abs-col-check"/>
            <col class="abs-col-cover"/>
            <col class="abs-col-main"/>
            <col class="abs-col-bar"/>
            <col class="abs-col-mins"/>
            <col class="abs-col-log"/>
          </colgroup>
          <tbody id="abs-preview-rows"></tbody>
        </table>
      </div>
    </div>

    <details class="gsm-adv gsm-adv-auto" id="abs-auto">
      <summary>Auto logging</summary>
      <div class="gsm-adv-body gsm-settings">
        <p class="gsm-hint">
          Rolling listen time from Audiobookshelf sessions. Manual submit anytime;
          Auto waits for min minutes + idle; Daily dump ignores idle.
        </p>
        <section class="gsm-section">
          <div class="gsm-field-grid gsm-field-grid-cont">
            <div class="gsm-field gsm-field-mode">
              <span class="gsm-field-label" id="abs-mode-label">Mode</span>
              <div class="gsm-pref-mode" id="abs-pref-mode" role="group" aria-labelledby="abs-mode-label">
                <button type="button" data-mode="manual">Manual</button>
                <button type="button" data-mode="auto">Auto</button>
              </div>
            </div>
            <label class="gsm-field" for="abs-pref-min">
              <span class="gsm-field-label">Min minutes</span>
              <input type="number" min="0.1" step="0.5" id="abs-pref-min" value="5"/>
            </label>
            <label class="gsm-field" for="abs-pref-idle">
              <span class="gsm-field-label">Idle minutes</span>
              <input type="number" min="0" step="1" id="abs-pref-idle" value="30"/>
            </label>
          </div>
        </section>
        <section class="gsm-section">
          <div class="gsm-field-grid gsm-field-grid-daily">
            <label class="gsm-toggle gsm-toggle-compact" for="abs-pref-daily">
              <input type="checkbox" id="abs-pref-daily"/>
              <span class="gsm-toggle-text">
                <span class="gsm-toggle-title">Daily dump</span>
              </span>
            </label>
            <label class="gsm-field" for="abs-pref-hour">
              <span class="gsm-field-label">Time (local)</span>
              <select id="abs-pref-hour" aria-label="Daily auto-log hour">{hour_opts}</select>
            </label>
            <p class="gsm-tz" id="abs-tz-label"></p>
          </div>
        </section>
        <div class="gsm-settings-footer">
          <button type="button" class="secondary" id="abs-auto-save">Save auto logging</button>
        </div>
      </div>
    </details>
  </div>
</details>
"""


def _abs_hour_label(h: int) -> str:
    if h == 0:
        return "12:00 AM"
    if h < 12:
        return f"{h}:00 AM"
    if h == 12:
        return "12:00 PM"
    return f"{h - 12}:00 PM"


def _gsm_fold_html(*, default_open: bool = False) -> str:
    """GameSentenceMiner character export — Queue/Home panel (not a separate page)."""
    open_attr = " open" if default_open else ""
    return f"""
<details class="fold fold-gsm fold-quiet" id="gsm-fold"{open_attr}>
  <summary>
    <span class="chev">▶</span>
    GSM
    <span class="count-badge zero" id="gsm-count">0</span>
    <span class="sub" id="gsm-sub">characters → Tadoku</span>
  </summary>
  <div class="fold-body">
    <div id="gsm-banner" class="gsm-banner" role="status">Checking GameSentenceMiner…</div>
    <p class="gsm-hint"><button type="button" class="secondary" onclick="openGsmMatches()">Match / ignore GSM titles</button></p>

    <div class="gsm-stats" id="gsm-stats" hidden>
      <div class="gsm-stat">
        <div class="k">Ready to log</div>
        <div class="v" id="gsm-stat-chars">—</div>
        <div class="s" id="gsm-stat-games">—</div>
      </div>
      <div class="gsm-stat">
        <div class="k">Auto</div>
        <div class="v" id="gsm-stat-auto">—</div>
        <div class="s" id="gsm-stat-auto-sub">—</div>
      </div>
    </div>

    <div class="gsm-actions" id="gsm-actions" hidden>
      <button type="button" class="primary process" id="gsm-submit-btn"
        title="Create logs and submit them to tadoku.app now">Log to Tadoku</button>
    </div>
    <div id="gsm-msg" class="gsm-msg" aria-live="polite"></div>

    <div class="gsm-count-meta" id="gsm-count-meta" hidden aria-live="polite"></div>

    <div class="gsm-table-wrap" id="gsm-table-wrap" hidden>
      <table class="gsm-table">
        <thead>
          <tr>
            <th class="gsm-col-check">
              <label><input type="checkbox" id="gsm-select-all" checked
                title="Select / deselect all games" aria-label="Select all games"/></label>
            </th>
            <th>Game</th>
            <th style="text-align:right">Characters</th>
            <th style="text-align:right">Status</th>
          </tr>
        </thead>
        <tbody id="gsm-preview-rows"></tbody>
      </table>
    </div>

    <details class="gsm-adv" id="gsm-counting">
      <summary>Counting settings</summary>
      <div class="gsm-adv-body gsm-settings">
        <p class="gsm-hint">
          Rules for the <b>Ready to log</b> total — used by manual Log to Tadoku
          and both auto modes. Preview updates as you toggle; save to keep.
        </p>

        <div class="gsm-toggle-list" role="group" aria-label="Character counting options">
          <label class="gsm-toggle" for="gsm-pref-strip-punct">
            <input type="checkbox" id="gsm-pref-strip-punct" checked/>
            <span class="gsm-toggle-text">
              <span class="gsm-toggle-title">Strip punctuation</span>
              <span class="gsm-toggle-desc">Match GSM stats — remove punctuation, spaces, and symbols.</span>
            </span>
          </label>
          <label class="gsm-toggle" for="gsm-pref-collapse-blocks">
            <input type="checkbox" id="gsm-pref-collapse-blocks" checked/>
            <span class="gsm-toggle-text">
              <span class="gsm-toggle-title">Collapse repeated blocks</span>
              <span class="gsm-toggle-desc">Cut phrase spam inside a single line (hooks, mail loops).</span>
            </span>
          </label>
          <label class="gsm-toggle" for="gsm-pref-require-jp">
            <input type="checkbox" id="gsm-pref-require-jp" checked/>
            <span class="gsm-toggle-text">
              <span class="gsm-toggle-title">Japanese lines only</span>
              <span class="gsm-toggle-desc">Ignore clipboard URLs, code, and English (agent/clipboard noise).</span>
            </span>
          </label>
          <label class="gsm-toggle" for="gsm-pref-dedupe">
            <input type="checkbox" id="gsm-pref-dedupe"/>
            <span class="gsm-toggle-text">
              <span class="gsm-toggle-title">Skip repeated lines</span>
              <span class="gsm-toggle-desc">Count each exact line only once after the first.</span>
            </span>
          </label>
        </div>

        <p class="gsm-live-effect" id="gsm-count-effect" aria-live="polite">
          Toggle options to preview Ready to log, then save.
        </p>

        <div class="gsm-settings-footer">
          <button type="button" class="secondary" id="gsm-pref-save">Save counting</button>
          <button type="button" class="skip gsm-skip-history" id="gsm-mark-btn">
            Skip history — start from now
          </button>
        </div>
      </div>
    </details>

    <details class="gsm-adv gsm-adv-auto" id="gsm-auto">
      <summary>Auto logging</summary>
      <div class="gsm-adv-body gsm-settings">
        <p class="gsm-hint">
          Automatic Tadoku logs use the same counting rules as above.
        </p>

        <section class="gsm-section" aria-labelledby="gsm-cont-heading">
          <div class="gsm-section-head">
            <h3 class="gsm-section-title" id="gsm-cont-heading">After idle</h3>
            <p class="gsm-section-desc">
              When Auto is on, log a game once it hits the min characters and no
              new lines arrive for the idle period.
            </p>
          </div>
          <div class="gsm-field-grid gsm-field-grid-cont">
            <div class="gsm-field gsm-field-mode">
              <span class="gsm-field-label" id="gsm-mode-label">Mode</span>
              <div class="gsm-pref-mode" id="gsm-pref-mode" role="group" aria-labelledby="gsm-mode-label">
                <button type="button" data-mode="manual">Manual</button>
                <button type="button" data-mode="auto">Auto</button>
              </div>
            </div>
            <label class="gsm-field" for="gsm-pref-min">
              <span class="gsm-field-label">Min characters</span>
              <input type="number" min="1" id="gsm-pref-min" value="10000"/>
            </label>
            <label class="gsm-field" for="gsm-pref-idle">
              <span class="gsm-field-label">Idle minutes</span>
              <input type="number" min="0" step="1" id="gsm-pref-idle" value="30"/>
            </label>
          </div>
        </section>

        <section class="gsm-section" aria-labelledby="gsm-daily-heading">
          <div class="gsm-section-head">
            <h3 class="gsm-section-title" id="gsm-daily-heading">Daily dump</h3>
            <p class="gsm-section-desc">
              Once a day at the chosen local hour, log every game over the min
              (idle is ignored). Off by default.
            </p>
          </div>
          <div class="gsm-field-grid gsm-field-grid-daily">
            <label class="gsm-toggle gsm-toggle-compact" for="gsm-pref-daily">
              <input type="checkbox" id="gsm-pref-daily"/>
              <span class="gsm-toggle-text">
                <span class="gsm-toggle-title">Enabled</span>
              </span>
            </label>
            <label class="gsm-field" for="gsm-pref-hour">
              <span class="gsm-field-label">Time (local)</span>
              <select id="gsm-pref-hour" aria-label="Daily auto-log hour">
                <option value="0">12:00 AM</option>
                <option value="1">1:00 AM</option>
                <option value="2">2:00 AM</option>
                <option value="3">3:00 AM</option>
                <option value="4" selected>4:00 AM</option>
                <option value="5">5:00 AM</option>
                <option value="6">6:00 AM</option>
                <option value="7">7:00 AM</option>
                <option value="8">8:00 AM</option>
                <option value="9">9:00 AM</option>
                <option value="10">10:00 AM</option>
                <option value="11">11:00 AM</option>
                <option value="12">12:00 PM</option>
                <option value="13">1:00 PM</option>
                <option value="14">2:00 PM</option>
                <option value="15">3:00 PM</option>
                <option value="16">4:00 PM</option>
                <option value="17">5:00 PM</option>
                <option value="18">6:00 PM</option>
                <option value="19">7:00 PM</option>
                <option value="20">8:00 PM</option>
                <option value="21">9:00 PM</option>
                <option value="22">10:00 PM</option>
                <option value="23">11:00 PM</option>
              </select>
            </label>
            <p class="gsm-tz" id="gsm-tz-label"></p>
          </div>
        </section>

        <div class="gsm-settings-footer">
          <button type="button" class="secondary" id="gsm-auto-save">Save auto logging</button>
        </div>
      </div>
    </details>
  </div>
</details>
"""


def home_page() -> str:
    """Dashboard: pulse → Inbox CTA, rollups/streaks/goals, mix, active works, charts."""
    urls = _tool_urls()
    contest_name = escape(urls["contest_name"]) if urls["contest_name"] else "Tadoku contest"

    home_css = """
/* ── Dashboard: rollups, streaks, goals, immersion mix, active works ── */
a.ledger-cell {
  display: block;
  text-decoration: none;
  color: inherit;
  transition: border-color 0.15s ease, background 0.15s ease;
}
a.ledger-cell:hover {
  border-color: var(--accent);
  text-decoration: none;
}
a.ledger-cell:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.ledger-cell.ledger-alltime {
  border-style: dashed;
  background: var(--paper-2);
}
.dash-cta[hidden] { display: none; }
a.immersion-card {
  display: block;
  text-decoration: none;
  color: inherit;
  transition: background 0.15s ease, border-color 0.15s ease;
}
a.immersion-card:hover {
  background: var(--panel-2);
  text-decoration: none;
}
a.immersion-card:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
  z-index: 1;
}
.dash-section {
  margin-top: 1.05rem;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--panel);
  padding: 0.9rem 1rem;
}
.dash-section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.45rem 0.75rem;
  margin-bottom: 0.7rem;
}
.dash-section-head h2 {
  margin: 0;
  font-size: var(--text-md);
  font-weight: 700;
  letter-spacing: 0.01em;
  color: var(--ink);
}
.dash-head-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem;
  font-size: var(--text-xs);
  color: var(--muted);
}
.dash-tz-pill {
  font-family: var(--mono);
  font-size: var(--text-xs);
  color: var(--muted);
  background: var(--panel-2);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 0.14rem 0.55rem;
}
.dash-rollups {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
  gap: 0.65rem;
}
.rollup-card {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  padding: 0.72rem 0.82rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
  text-decoration: none;
  color: inherit;
  transition: border-color 0.15s ease;
}
a.rollup-card:hover {
  border-color: var(--accent);
  text-decoration: none;
}
a.rollup-card:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.rollup-card.contest-card-split {
  gap: 0.42rem;
}
.rollup-card-main {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  text-decoration: none;
  color: inherit;
}
.rollup-card-main:hover {
  text-decoration: none;
}
.rollup-card-main:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
  border-radius: 4px;
}
.contest-race-cta {
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0.12rem 0.5rem;
  border-radius: 999px;
  border: 1px solid rgba(56, 189, 248, 0.45);
  background: rgba(56, 189, 248, 0.12);
  color: var(--blue);
  font-family: var(--mono);
  font-size: 0.7rem;
  font-weight: 700;
  text-decoration: none;
}
.contest-race-cta:hover,
.contest-race-cta:focus-visible {
  background: var(--blue);
  color: var(--paper);
  text-decoration: none;
}
.rollup-card .rk {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.35rem;
  font-size: var(--text-xs);
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
}
.rollup-card .rv {
  font-family: var(--mono);
  font-size: 1.32rem;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.2;
}
.rollup-card .rs {
  font-family: var(--mono);
  font-size: 0.74rem;
  color: var(--muted);
  line-height: 1.35;
}
.rollup-card.streak-card .rv { color: var(--accent); }
.rollup-card.contest-card { border-color: rgba(56, 189, 248, 0.35); }
.rollup-card.contest-card .rv { color: var(--blue); }
.streak-pill {
  display: inline-flex;
  align-items: center;
  font-family: var(--mono);
  font-size: 0.66rem;
  font-weight: 700;
  padding: 0.1rem 0.42rem;
  border-radius: 999px;
  text-transform: none;
  letter-spacing: 0;
}
.streak-pill.ok { background: var(--green-bg); color: var(--green); }
.streak-pill.warn { background: var(--amber-bg); color: var(--amber); }
.streak-pill.idle { background: rgba(148, 163, 184, 0.14); color: var(--muted); }

/* Goals strip */
.dash-goals-wrap {
  margin-top: 0.85rem;
  padding-top: 0.8rem;
  border-top: 1px solid var(--line);
}
.dash-goals-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.55rem;
}
.dash-goals-title {
  font-size: var(--text-sm);
  font-weight: 700;
  color: var(--ink-soft);
}
.dash-goals-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
  gap: 0.6rem;
}
.goal-bar-card {
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  padding: 0.6rem 0.72rem;
}
.goal-bar-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.45rem;
  font-size: 0.78rem;
  margin-bottom: 0.35rem;
}
.goal-bar-label { font-weight: 700; color: var(--ink); }
.goal-bar-num { font-family: var(--mono); font-size: 0.74rem; color: var(--muted); }
.goal-track {
  height: 7px;
  border-radius: 999px;
  background: var(--panel-2);
  border: 1px solid var(--line);
  overflow: hidden;
}
.goal-fill {
  height: 100%;
  border-radius: 999px;
  background: var(--accent);
  transition: width 0.25s ease;
}
.goal-fill.met { background: var(--green); }
.goal-fill.behind { background: var(--amber); }
.goal-bar-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.3rem;
  margin-top: 0.32rem;
  font-size: 0.71rem;
  color: var(--faint);
  font-family: var(--mono);
}
.goal-pace-tag {
  font-weight: 700;
  padding: 0.05rem 0.36rem;
  border-radius: 4px;
}
.goal-pace-tag.ok { background: var(--green-bg); color: var(--green); }
.goal-pace-tag.warn { background: var(--amber-bg); color: var(--amber); }
.dash-empty-note {
  font-size: var(--text-sm);
  color: var(--muted);
  padding: 0.35rem 0;
}

/* Consistency & Pace insights */
.consistency-badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
}
.consistency-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 700;
  padding: 0.16rem 0.54rem;
  border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--panel-2);
  color: var(--ink-soft);
}
.pace-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.22rem;
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 700;
  padding: 0.16rem 0.54rem;
  border-radius: 999px;
}
.pace-pill.up { background: var(--green-bg); color: var(--green); }
.pace-pill.down { background: var(--amber-bg); color: var(--amber); }
.pace-pill.steady { background: rgba(148, 163, 184, 0.14); color: var(--muted); }
.consistency-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
  gap: 0.85rem;
  align-items: stretch;
}
@media (max-width: 820px) {
  .consistency-grid { grid-template-columns: 1fr; }
}
.consistency-summary {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 0.65rem;
}
.consistency-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.5rem;
}
@media (max-width: 520px) {
  .consistency-stats { grid-template-columns: 1fr; }
}
.consistency-stat {
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  padding: 0.5rem 0.62rem;
}
.consistency-stat .ck {
  font-size: 0.68rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
}
.consistency-stat .cv {
  font-family: var(--mono);
  font-size: 0.96rem;
  font-weight: 700;
  color: var(--ink);
  margin-top: 0.12rem;
}
.consistency-stat .cs {
  font-family: var(--mono);
  font-size: 0.69rem;
  color: var(--faint);
  margin-top: 0.08rem;
}
.consistency-note {
  font-size: 0.82rem;
  line-height: 1.45;
  color: var(--ink-soft);
  background: var(--paper-2);
  border: 1px solid var(--line);
  border-left: 3px solid var(--accent);
  border-radius: var(--radius-inner);
  padding: 0.52rem 0.72rem;
}
.consistency-dow-wrap {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 0.45rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  padding: 0.58rem 0.72rem;
}
.consistency-dow-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.35rem;
  font-size: 0.75rem;
  font-weight: 700;
  color: var(--ink-soft);
}
.consistency-dow-controls {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem;
}
.consistency-dow-tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  font-family: var(--mono);
  font-size: 0.69rem;
  font-weight: 600;
  color: var(--muted);
}
.dow-bars {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 0.38rem;
  align-items: end;
  padding-top: 0.25rem;
}
.dow-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.24rem;
}
.dow-val {
  font-family: var(--mono);
  font-size: 0.66rem;
  color: var(--faint);
  line-height: 1;
}
.dow-bar-track {
  width: 100%;
  max-width: 28px;
  height: 54px;
  border-radius: 5px;
  background: var(--panel-2);
  border: 1px solid var(--line);
  display: flex;
  align-items: flex-end;
  overflow: hidden;
}
.dow-bar-fill {
  width: 100%;
  border-radius: 3px 3px 0 0;
  background: rgba(45, 212, 191, 0.48);
  transition: height 0.22s ease;
}
.dow-col.best .dow-bar-fill { background: var(--accent); }
.dow-col.best .dow-val { color: var(--accent); font-weight: 700; }
.dow-col.slump .dow-bar-fill { background: rgba(251, 191, 36, 0.45); }
.dow-lbl {
  font-family: var(--mono);
  font-size: 0.69rem;
  font-weight: 600;
  color: var(--muted);
}
.dow-col.best .dow-lbl { color: var(--ink); }

/* Two-column row: Immersion Mix + Currently Immersing */
.dash-two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.9rem;
  margin-top: 1.05rem;
}
@media (max-width: 900px) {
  .dash-two-col { grid-template-columns: 1fr; }
}
.dash-two-col .dash-section { margin-top: 0; }

/* Immersion Mix */
.mix-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem;
}
.mix-chip-group {
  display: inline-flex;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  overflow: hidden;
  background: var(--paper-2);
}
.mix-chip {
  appearance: none;
  border: none;
  border-right: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 700;
  min-height: 24px;
  min-width: 24px;
  padding: 0.28rem 0.56rem;
  cursor: pointer;
  margin: 0;
  border-radius: 0;
}
.mix-chip:last-child { border-right: none; }
.mix-chip:hover { color: var(--ink); background: var(--panel-2); }
.mix-chip.active {
  background: rgba(45, 212, 191, 0.16);
  color: var(--accent);
}
.mix-bar-stack {
  display: flex;
  height: 10px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--paper-2);
  border: 1px solid var(--line);
  margin: 0.35rem 0 0.75rem;
}
.mix-bar-seg {
  height: 100%;
  min-width: 3px;
  transition: width 0.2s ease;
}
.mix-list {
  display: flex;
  flex-direction: column;
  gap: 0.42rem;
}
.mix-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 0.55rem;
  font-size: 0.82rem;
  padding: 0.34rem 0.48rem;
  border-radius: 6px;
  background: var(--paper-2);
  border: 1px solid var(--line);
}
a.mix-row {
  text-decoration: none;
  color: inherit;
  transition: border-color 0.15s ease, background 0.15s ease;
}
a.mix-row:hover {
  border-color: var(--accent);
  background: var(--panel-2);
  text-decoration: none;
}
a.mix-row:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.mix-row-label {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  min-width: 0;
  font-weight: 600;
  color: var(--ink);
}
.mix-dot {
  width: 9px;
  height: 9px;
  border-radius: 999px;
  flex: 0 0 auto;
}
.mix-row-vol {
  font-family: var(--mono);
  font-size: 0.74rem;
  color: var(--muted);
  white-space: nowrap;
}
.mix-row-pct {
  font-family: var(--mono);
  font-size: 0.76rem;
  font-weight: 700;
  color: var(--ink-soft);
  min-width: 3.1rem;
  text-align: right;
}

/* Currently Immersing (Active Works) */
.active-works-list {
  display: flex;
  flex-direction: column;
  gap: 0.48rem;
}
.active-work-row {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.52rem 0.65rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  color: inherit;
  transition: border-color 0.15s ease;
}
.active-work-row:hover {
  border-color: var(--accent);
}
.active-work-link {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.24rem;
  text-decoration: none;
  color: inherit;
}
.active-work-link:hover {
  text-decoration: none;
}
.active-work-log-btn {
  flex: 0 0 auto;
  padding: 0.3rem 0.6rem;
  min-height: 2rem;
  border: 1px solid rgba(45, 212, 191, 0.45);
  border-radius: var(--radius-inner);
  background: rgba(45, 212, 191, 0.12);
  color: var(--accent);
  font-family: var(--mono);
  font-size: 0.74rem;
  font-weight: 700;
  white-space: nowrap;
  cursor: pointer;
  transition: background 120ms ease, color 120ms ease, border-color 120ms ease;
}
.active-work-log-btn:hover {
  background: var(--accent);
  color: var(--accent-ink);
  border-color: var(--accent);
}
.active-work-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}
.active-work-title {
  font-weight: 700;
  font-size: 0.86rem;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.active-work-type {
  flex: 0 0 auto;
  font-family: var(--mono);
  font-size: 0.67rem;
  font-weight: 700;
  text-transform: uppercase;
  padding: 0.08rem 0.4rem;
  border-radius: 4px;
  background: var(--panel-2);
  border: 1px solid var(--line-strong);
  color: var(--muted);
}
.active-work-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.35rem 0.65rem;
  font-family: var(--mono);
  font-size: 0.74rem;
  color: var(--muted);
}
.active-work-hoshi {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem;
  font-family: var(--mono);
  font-size: 0.71rem;
  color: var(--accent);
}
.active-work-bar {
  height: 4px;
  border-radius: 999px;
  background: var(--panel-2);
  overflow: hidden;
  margin-top: 0.12rem;
}
.active-work-bar > span {
  display: block;
  height: 100%;
  background: var(--accent);
}

/* Timeline year switcher */
.timeline-year-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.45rem;
  padding: 0.55rem 0.8rem 0.25rem;
}
.timeline-year-btns {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 0.3rem;
}
.year-chip {
  appearance: none;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  color: var(--muted);
  font-family: var(--mono);
  font-size: 0.75rem;
  font-weight: 700;
  padding: 0.24rem 0.6rem;
  cursor: pointer;
}
.year-chip:hover { color: var(--ink); border-color: var(--accent); }
.year-chip.active {
  background: rgba(45, 212, 191, 0.16);
  border-color: var(--accent);
  color: var(--accent);
}
.heat-cell[data-date] { cursor: pointer; }
.heat-cell.is-selected {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
  z-index: 2;
  position: relative;
}
.heat-selected-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.45rem 0.75rem;
  margin-top: 0.5rem;
  padding: 0.45rem 0.7rem;
  border: 1px solid rgba(45, 212, 191, 0.35);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  font-family: var(--mono);
  font-size: 0.76rem;
  color: var(--ink-soft);
}
.heat-selected-bar[hidden] { display: none; }
.heat-selected-bar .heat-sel-info {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem;
}
.heat-selected-bar .heat-sel-date { font-weight: 700; color: var(--ink); }
.heat-selected-bar .heat-sel-link {
  display: inline-flex;
  align-items: center;
  min-height: 28px;
  padding: 0.18rem 0.58rem;
  border-radius: var(--radius-inner);
  border: 1px solid rgba(45, 212, 191, 0.45);
  background: rgba(45, 212, 191, 0.14);
  color: var(--accent);
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}
.heat-selected-bar .heat-sel-link:hover,
.heat-selected-bar .heat-sel-link:focus-visible {
  background: var(--accent);
  color: var(--accent-ink);
  text-decoration: none;
}
.series-chip-ytd {
  font-family: var(--mono);
  font-size: 0.69rem;
  font-weight: 600;
  color: var(--muted);
  margin-left: 0.15rem;
}
.series-chip.on .series-chip-ytd { color: var(--ink-soft); }
.chart-data-summary {
  margin-top: 0.6rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
}
.chart-data-summary > summary {
  cursor: pointer;
  padding: 0.45rem 0.7rem;
  font-size: 0.76rem;
  font-weight: 600;
  color: var(--muted);
}
.chart-data-summary[open] > summary {
  border-bottom: 1px solid var(--line);
  color: var(--ink-soft);
}
.chart-data-table-wrap {
  overflow-x: auto;
  padding: 0.45rem 0.65rem 0.6rem;
}
.chart-data-table {
  width: 100%;
  border-collapse: collapse;
  font-family: var(--mono);
  font-size: 0.74rem;
}
.chart-data-table th,
.chart-data-table td {
  padding: 0.3rem 0.48rem;
  border-bottom: 1px solid var(--line);
  text-align: right;
  white-space: nowrap;
}
.chart-data-table th:first-child,
.chart-data-table td:first-child {
  text-align: left;
}
.chart-data-table thead th {
  color: var(--muted);
  font-weight: 700;
}
.chart-data-table tfoot td {
  font-weight: 700;
  color: var(--ink);
  border-top: 1px solid var(--line-strong);
  border-bottom: none;
}
.chart-data-table a {
  color: var(--accent);
  text-decoration: none;
  font-weight: 600;
}
.chart-data-table a:hover,
.chart-data-table a:focus-visible {
  text-decoration: underline;
}
.goals-modal-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.7rem;
}
.goals-modal-hint {
  font-size: 0.76rem;
  color: var(--muted);
}
.goals-form-field input[aria-invalid="true"] {
  border-color: var(--red);
  box-shadow: 0 0 0 1px rgba(251, 113, 133, 0.35);
}

/* Goals modal */
.goals-modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 120;
  background: rgba(5, 8, 14, 0.72);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
}
.goals-modal-backdrop[hidden] { display: none; }
.goals-modal-card {
  width: 100%;
  max-width: 480px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  box-shadow: var(--sheet-shadow);
  padding: 1rem 1.15rem;
}
.goals-modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.75rem;
}
.goals-modal-head h3 {
  margin: 0;
  font-size: var(--text-lg);
  color: var(--ink);
}
.goals-form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.65rem;
}
@media (max-width: 520px) {
  .goals-form-grid { grid-template-columns: 1fr; }
}
.goals-form-grid .full { grid-column: 1 / -1; }
.goals-form-field label {
  display: block;
  font-size: 0.76rem;
  font-weight: 600;
  color: var(--muted);
  margin: 0 0 0.22rem;
}
.goals-form-field input {
  width: 100%;
  font-family: var(--mono);
  font-size: 0.86rem;
  padding: 0.42rem 0.55rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  color: var(--ink);
}
.goals-modal-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.5rem;
  margin-top: 0.9rem;
}
.goals-modal-msg {
  margin-right: auto;
  font-size: 0.78rem;
  color: var(--muted);
}
.goals-modal-msg.err { color: var(--red); }
.timeline-error-banner,
.dash-error-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.8rem;
  margin: 0.65rem 0;
  padding: 0.6rem 0.85rem;
  border: 1px solid rgba(251, 113, 133, 0.45);
  border-radius: var(--radius);
  background: var(--red-bg);
  color: var(--ink);
  font-size: var(--text-sm);
}
.timeline-error-banner[hidden],
.dash-error-banner[hidden] { display: none; }
.immersion-grid .dash-error-banner {
  grid-column: 1 / -1;
  margin: 0;
}
"""

    body_html = f"""
<main id="main" class="page page-wide" tabindex="-1">
  <div class="mast">
    <h1>Dashboard</h1>
    <div class="meta">
      <span id="stats-age">loading…</span>
      · <span id="dash-tz-badge" class="dash-tz-pill" title="Active dashboard timezone">UTC</span>
      · v{escape(__version__)}
      · <a href="{escape(urls['tadoku_club'])}" target="_blank" rel="noopener" title="{contest_name}">Tadoku contest ↗</a>
    </div>
  </div>

  <div class="ledger ledger-queue" aria-label="Tadoku queue pulse">
    <a class="ledger-cell priority" id="cell-pending" href="/queue" title="Open Inbox to review pending items">
      <div class="k">Pending review</div>
      <div class="v" id="s-pending">—</div>
      <div class="s">needs approve / skip · Inbox →</div>
    </a>
    <a class="ledger-cell priority ready-cell" id="cell-ready" href="/queue" title="Open Inbox to submit ready items">
      <div class="k">Ready</div>
      <div class="v" id="s-ready">—</div>
      <div class="s">can submit · Inbox →</div>
    </a>
    <a class="ledger-cell ledger-alltime" id="cell-score" href="/logs" title="Open all immersion logs">
      <div class="k">All-time score</div>
      <div class="v" id="s-score">—</div>
      <div class="s">Tadoku est. · open logs →</div>
    </a>
  </div>

  <div class="dash-cta" id="dash-cta" hidden>
    <a class="primary dash-cta-btn" href="/queue" id="dash-inbox-link">Triage Inbox →</a>
    <span class="dash-cta-hint" id="dash-cta-hint">Approve pending media, GSM, ABS, and reading logs</span>
  </div>

  <section class="dash-section" id="dash-pulse-section" aria-label="Today, streaks, and immersion goals">
    <div class="dash-section-head">
      <h2>Daily Pulse &amp; Goals</h2>
      <div class="dash-head-meta">
        <span id="dash-today-label">today</span>
        <button type="button" class="secondary" id="btn-edit-goals">Edit Goals</button>
      </div>
    </div>
    <div class="dash-rollups" id="dash-rollups">
      <div class="rollup-card"><div class="rk">Today</div><div class="rv">—</div><div class="rs">loading…</div></div>
      <div class="rollup-card"><div class="rk">Last 7 days</div><div class="rv">—</div><div class="rs">loading…</div></div>
      <div class="rollup-card"><div class="rk">Last 30 days</div><div class="rv">—</div><div class="rs">loading…</div></div>
      <div class="rollup-card streak-card"><div class="rk">Streak</div><div class="rv">—</div><div class="rs">loading…</div></div>
    </div>
    <div class="dash-goals-wrap" id="dash-goals-wrap">
      <div class="dash-goals-head">
        <span class="dash-goals-title">Goal Progress</span>
        <span class="dash-head-meta" id="dash-goals-hint">daily &amp; monthly targets</span>
      </div>
      <div class="dash-goals-grid" id="dash-goals-bars">
        <div class="dash-empty-note">Loading goals…</div>
      </div>
    </div>
  </section>

  <section class="dash-section consistency-panel" id="dash-consistency-section" aria-label="Consistency and pace insights">
    <div class="dash-section-head">
      <h2>Consistency &amp; Pace</h2>
      <div class="consistency-badges" id="consistency-badges">
        <span class="consistency-pill" id="consistency-rate-pill">—/30 days</span>
        <span class="pace-pill steady" id="consistency-pace-pill">● Steady</span>
      </div>
    </div>
    <div class="consistency-grid" id="dash-consistency-body">
      <div class="dash-empty-note">Loading consistency insights…</div>
    </div>
  </section>

  <div class="dash-two-col">
    <section class="dash-section mix-panel" id="dash-mix-section" aria-label="Immersion mix">
      <div class="dash-section-head">
        <h2>Immersion Mix</h2>
        <div class="mix-controls">
          <div class="mix-chip-group" id="mix-window-chips" role="group" aria-label="Mix window">
            <button type="button" class="mix-chip" data-win="7d" aria-pressed="false">7d</button>
            <button type="button" class="mix-chip active" data-win="30d" aria-pressed="true">30d</button>
            <button type="button" class="mix-chip" data-win="year" aria-pressed="false">Year</button>
            <button type="button" class="mix-chip" data-win="all" aria-pressed="false">All</button>
          </div>
          <div class="mix-chip-group" id="mix-mode-chips" role="group" aria-label="Mix grouping">
            <button type="button" class="mix-chip active" data-mode="content_type" aria-pressed="true">By type</button>
            <button type="button" class="mix-chip" data-mode="source" aria-pressed="false">By source</button>
          </div>
        </div>
      </div>
      <div class="mix-bar-stack" id="mix-bar-stack" aria-hidden="true"></div>
      <div class="mix-list" id="mix-list">
        <div class="dash-empty-note">Loading immersion mix…</div>
      </div>
    </section>

    <section class="dash-section active-works-panel" id="dash-active-works-section" aria-label="Currently immersing">
      <div class="dash-section-head">
        <h2>Currently Immersing</h2>
        <span class="dash-head-meta" id="active-works-sub">recent 30 days</span>
      </div>
      <div class="active-works-list" id="active-works-list">
        <div class="dash-empty-note">Loading active works…</div>
      </div>
    </section>
  </div>

  <section class="immersion-panel" aria-label="Immersion totals">
    <div class="immersion-head">
      <h2>Immersion</h2>
      <span class="immersion-sub" id="immersion-sub">all-time totals</span>
    </div>
    <div class="immersion-grid" id="immersion-grid">
      <div class="immersion-card skeleton">
        <div class="ik">Listening</div>
        <div class="iv">—</div>
        <div class="iu">hours</div>
      </div>
      <div class="immersion-card skeleton">
        <div class="ik">Characters</div>
        <div class="iv">—</div>
        <div class="iu">chars</div>
      </div>
      <div class="immersion-card skeleton">
        <div class="ik">Pages</div>
        <div class="iv">—</div>
        <div class="iu">pages</div>
      </div>
    </div>
  </section>

  <details class="home-insight" id="home-insight-fold" open>
    <summary>
      <span class="chev">▶</span>
      <span id="home-insight-title">This year</span>
      <span class="faint" style="font-weight:500;margin-left:auto">heat map · year chart</span>
    </summary>
    <div>
      <div class="timeline-year-bar">
        <div class="timeline-year-btns" id="timeline-year-switcher" role="group" aria-label="Select timeline year"></div>
        <span class="dash-head-meta" id="timeline-tz-hint">click any day cell to view logs</span>
      </div>
      <div class="timeline-error-banner" id="timeline-error" role="alert" hidden></div>
      <details class="immersion-chart-fold" id="immersion-heat-fold" open>
        <summary>
          <span class="chev">▶</span>
          <span class="chart-title">Activity heat map</span>
          <span class="chart-sub" id="heat-year-sub">daily · this year</span>
        </summary>
        <div class="immersion-chart-body">
          <div class="immersion-chart-toolbar" id="heat-metric-toggles" aria-label="Heat map metric">
            <span class="hint" id="heat-metric-hint">cell intensity by selected metric · click day to inspect</span>
          </div>
          <div class="immersion-heat-wrap">
            <div class="immersion-heat" id="immersion-heat" role="group" aria-label="Daily immersion heat map"></div>
            <div class="immersion-chart-tip" id="immersion-heat-tip"></div>
            <div class="immersion-chart-empty" id="immersion-heat-empty">No logs yet for this year</div>
          </div>
          <div class="heat-selected-bar" id="heat-selected-bar" role="status" aria-live="polite" hidden></div>
          <div class="immersion-heat-legend" id="immersion-heat-legend">
            <span>Less</span>
            <span class="heat-swatch l0"></span>
            <span class="heat-swatch l1"></span>
            <span class="heat-swatch l2"></span>
            <span class="heat-swatch l3"></span>
            <span class="heat-swatch l4"></span>
            <span>More</span>
          </div>
        </div>
      </details>
      <details class="immersion-chart-fold" id="immersion-chart-fold">
        <summary>
          <span class="chev">▶</span>
          <span class="chart-title">Year progress</span>
          <span class="chart-sub" id="chart-year-sub">cumulative · this year</span>
        </summary>
        <div class="immersion-chart-body">
          <div class="immersion-chart-toolbar" id="chart-series-toggles" aria-label="Series toggles">
            <span class="hint" id="chart-scale-hint">lines scaled independently · click chart to view day logs</span>
          </div>
          <div class="immersion-chart-wrap">
            <canvas id="immersion-canvas" aria-label="Immersion over time"></canvas>
            <div class="immersion-chart-tip" id="immersion-chart-tip"></div>
            <div class="immersion-chart-empty" id="immersion-chart-empty">No logs yet for this year</div>
          </div>
          <details class="chart-data-summary" id="chart-accessible-summary">
            <summary>Accessible data table (monthly &amp; YTD totals)</summary>
            <div class="chart-data-table-wrap" id="chart-accessible-table">
              <div class="dash-empty-note">Open chart to load yearly totals.</div>
            </div>
          </details>
        </div>
      </details>
    </div>
  </details>

  <details class="help-fold">
    <summary>How this works</summary>
    <div class="help-body">
      <ul class="tips">
        <li><b>Inbox</b> is where daily triage happens — media queue, GSM, ABS, and Hoshi reading.</li>
        <li><b>Pending</b> → Approve → <b>Ready</b> → Submit ready now.</li>
        <li>Plex/Jellyfin watches land automatically; YouTube arrives via the browser extension.</li>
        <li>Map English titles in <b>Catalog</b> and edit full history in <b>Logs</b>.</li>
      </ul>
    </div>
  </details>
</main>

<div class="goals-modal-backdrop" id="goals-modal" hidden role="dialog" aria-modal="true" aria-labelledby="goals-modal-title">
  <div class="goals-modal-card">
    <div class="goals-modal-head">
      <h3 id="goals-modal-title">Edit Immersion Goals</h3>
      <button type="button" class="secondary" id="goals-modal-close" aria-label="Close">Close</button>
    </div>
    <form id="goals-form" novalidate>
      <div class="goals-modal-toolbar">
        <span class="goals-modal-hint">Leave blank to clear a goal. Values must be &gt; 0.</span>
        <button type="button" class="secondary" id="btn-goals-use-30d">Use 30d avg</button>
      </div>
      <div class="goals-form-grid">
        <div class="goals-form-field">
          <label for="goal-daily-minutes">Daily minutes</label>
          <input type="text" inputmode="decimal" autocomplete="off" id="goal-daily-minutes" placeholder="e.g. 60"/>
        </div>
        <div class="goals-form-field">
          <label for="goal-daily-characters">Daily characters</label>
          <input type="text" inputmode="decimal" autocomplete="off" id="goal-daily-characters" placeholder="e.g. 10000"/>
        </div>
        <div class="goals-form-field">
          <label for="goal-daily-score">Daily Tadoku score</label>
          <input type="text" inputmode="decimal" autocomplete="off" id="goal-daily-score" placeholder="e.g. 30"/>
        </div>
        <div class="goals-form-field">
          <label for="goal-monthly-score">Monthly Tadoku score</label>
          <input type="text" inputmode="decimal" autocomplete="off" id="goal-monthly-score" placeholder="e.g. 1000"/>
        </div>
        <div class="goals-form-field">
          <label for="goal-monthly-minutes">Monthly minutes</label>
          <input type="text" inputmode="decimal" autocomplete="off" id="goal-monthly-minutes" placeholder="e.g. 1800"/>
        </div>
        <div class="goals-form-field">
          <label for="goal-monthly-characters">Monthly characters</label>
          <input type="text" inputmode="decimal" autocomplete="off" id="goal-monthly-characters" placeholder="e.g. 300000"/>
        </div>
        <div class="goals-form-field full">
          <label for="goal-timezone">Timezone (IANA, e.g. America/Los_Angeles)</label>
          <input type="text" id="goal-timezone" list="tz-suggestions" placeholder="America/Los_Angeles"/>
          <datalist id="tz-suggestions">
            <option value="America/Los_Angeles"></option>
            <option value="America/Denver"></option>
            <option value="America/Chicago"></option>
            <option value="America/New_York"></option>
            <option value="Asia/Tokyo"></option>
            <option value="Europe/London"></option>
            <option value="Europe/Berlin"></option>
            <option value="Australia/Sydney"></option>
            <option value="UTC"></option>
          </datalist>
        </div>
      </div>
      <div class="goals-modal-actions">
        <span class="goals-modal-msg" id="goals-modal-msg" role="status" aria-live="polite"></span>
        <button type="button" class="secondary" id="goals-modal-cancel">Cancel</button>
        <button type="submit" class="primary" id="goals-modal-save">Save Goals</button>
      </div>
    </form>
  </div>
</div>
"""

    home_js = """
function escHtml(v) {
  return typeof window.litEsc === 'function' ? window.litEsc(v) : String(v == null ? '' : v);
}

function fmtNum(n, d) {
  if (n == null || Number.isNaN(Number(n))) return '—';
  return Number(n).toLocaleString(undefined, { maximumFractionDigits: d == null ? 1 : d });
}

function isoDateShift(isoDate, deltaDays) {
  if (!isoDate || !/^\\d{4}-\\d{2}-\\d{2}$/.test(String(isoDate))) return '';
  const parts = String(isoDate).split('-').map(Number);
  const dt = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
  dt.setUTCDate(dt.getUTCDate() + Number(deltaDays || 0));
  return dt.toISOString().slice(0, 10);
}

function isCoarsePointer() {
  return Boolean(typeof window.matchMedia === 'function' && window.matchMedia('(pointer: coarse)').matches);
}

const metricsState = {
  data: null,
  lastDigest: null,
  pendingData: null,
  pendingDigest: null,
};

const pollGuardState = {
  heatHovered: false,
  chartHovered: false,
};

function isDashboardDomRebuildDeferred(scope) {
  const active = document.activeElement;
  const modal = document.getElementById('goals-modal');
  if (modal && !modal.hidden) return true;
  if (modal && active && typeof modal.contains === 'function' && modal.contains(active)) return true;

  const heatEl = document.getElementById('immersion-heat') || document.getElementById('immersion-heatmap');
  if (heatEl && active && typeof heatEl.contains === 'function' && heatEl.contains(active)) return true;
  const heatBar = document.getElementById('heat-selected-bar');
  if (heatBar && !heatBar.hidden && active && typeof heatBar.contains === 'function' && heatBar.contains(active)) return true;

  const heatTip = document.getElementById('immersion-heat-tip');
  if (heatTip && heatTip.style && heatTip.style.display === 'block') return true;
  const chartTip = document.getElementById('immersion-chart-tip');
  if (chartTip && chartTip.style && chartTip.style.display === 'block') return true;
  if (pollGuardState.heatHovered || pollGuardState.chartHovered) return true;

  if (scope === 'summary' && active && active !== document.body) {
    const guardedIds = ['dash-pulse-section', 'dash-consistency-section', 'dash-mix-section', 'dash-active-works-section'];
    for (const id of guardedIds) {
      const el = document.getElementById(id);
      if (el && typeof el.contains === 'function' && el.contains(active)) return true;
    }
  }
  return false;
}

function applyMetricsPayload(m, digest) {
  metricsState.data = m;
  metricsState.lastDigest = digest;
  metricsState.pendingData = null;
  metricsState.pendingDigest = null;
  const fmt = (n, d=1) => n != null ? Number(n).toLocaleString(undefined, {maximumFractionDigits: d}) : '—';
  const pendingN = Number(m.tadoku_pending ?? 0);
  const readyN = Number(m.tadoku_ready ?? 0);
  const failedN = Number(m.tadoku_failed ?? 0);
  const elP = document.getElementById('s-pending');
  const elR = document.getElementById('s-ready');
  const elS = document.getElementById('s-score');
  if (elP) elP.textContent = m.tadoku_pending ?? '—';
  if (elR) elR.textContent = m.tadoku_ready ?? '—';
  const cellP = document.getElementById('cell-pending');
  const cellR = document.getElementById('cell-ready');
  if (cellP) cellP.classList.toggle('has-work', pendingN > 0);
  if (cellR) cellR.classList.toggle('has-work', readyN > 0);
  if (elS) elS.textContent = fmt(m.tadoku_score_estimate);
  const cta = document.getElementById('dash-cta');
  const hint = document.getElementById('dash-cta-hint');
  const link = document.getElementById('dash-inbox-link');
  const hasWork = (pendingN + readyN + failedN) > 0;
  if (cta) cta.hidden = !hasWork;
  if (hasWork) {
    if (link) link.textContent = 'Triage Inbox →';
    if (hint) {
      if (pendingN === 0 && readyN === 0 && failedN > 0) {
        hint.textContent = `Retry ${failedN} failed Tadoku submission${failedN === 1 ? '' : 's'} in Inbox`;
      } else {
        const baseHint = pendingN > 0 && readyN > 0
          ? 'Approve pending items and submit ready logs in Inbox'
          : (pendingN > 0 ? 'Approve or skip pending items in Inbox' : 'Submit ready logs to Tadoku from Inbox');
        hint.textContent = failedN > 0 ? `${baseHint} (${failedN} failed)` : baseHint;
      }
    }
  }
  renderImmersion(m);
  const ageEl = document.getElementById('stats-age');
  if (ageEl) ageEl.textContent = 'updated just now';
}

function applySummaryPayload(data, digest) {
  summaryState.data = data;
  summaryState.lastDigest = digest;
  summaryState.pendingData = null;
  summaryState.pendingDigest = null;
  renderRollupsAndStreak(data);
  renderGoalsProgress(data);
  renderConsistencyInsights(data);
  renderImmersionMix();
  renderActiveWorks(data);
}

function applyTimelinePayload(data, digest) {
  chartState.data = data;
  chartState.lastDigest = digest;
  chartState.pendingData = null;
  chartState.pendingDigest = null;
  chartState.selectedYear = data.year;
  chartState.loaded = true;
  chartState.error = null;
  renderTimelineError();
  updateTimelineSubs(data);
  renderTimelineYearSwitcher();
  renderSeriesChips();
  renderHeatMetricChips();
  renderChartAccessibleSummary(data);
  const chartFold = document.getElementById('immersion-chart-fold');
  const heatFold = document.getElementById('immersion-heat-fold');
  if (!chartFold || chartFold.open) drawImmersionChart();
  if (!heatFold || heatFold.open) drawImmersionHeatmap();
}

function flushDeferredDashboardUpdates() {
  if (metricsState.pendingData && !isDashboardDomRebuildDeferred('metrics')) {
    applyMetricsPayload(metricsState.pendingData, metricsState.pendingDigest);
  }
  if (summaryState.pendingData && !isDashboardDomRebuildDeferred('summary')) {
    applySummaryPayload(summaryState.pendingData, summaryState.pendingDigest);
  }
  if (chartState.pendingData && !isDashboardDomRebuildDeferred('visuals')) {
    applyTimelinePayload(chartState.pendingData, chartState.pendingDigest);
  }
}

function fmtBucketSummary(b) {
  if (!b) return { main: '0 pts', sub: '0 logs' };
  const parts = [];
  if (b.minutes > 0) {
    const hrs = b.minutes / 60;
    parts.push(hrs >= 1 ? `${fmtNum(hrs, 1)} h` : `${fmtNum(b.minutes, 0)} min`);
  }
  if (b.characters > 0) parts.push(`${fmtNum(b.characters, 0)} chars`);
  if (b.pages > 0) parts.push(`${fmtNum(b.pages, 1)} pages`);
  if (b.comic_pages > 0) parts.push(`${fmtNum(b.comic_pages, 0)} comic`);
  const scoreTxt = `${fmtNum(b.score || 0, 1)} pts`;
  const logsTxt = `${b.logs || 0} log${(b.logs || 0) === 1 ? '' : 's'}`;
  const main = (b.score > 0 || !parts.length) ? scoreTxt : parts[0];
  const subBits = parts.slice();
  if (b.score > 0 && main !== scoreTxt) subBits.push(scoreTxt);
  subBits.push(logsTxt);
  return { main, sub: subBits.join(' · ') };
}

async function refreshMetrics(opts) {
  const isBg = Boolean(opts && opts.background);
  const forceRender = Boolean(opts && opts.forceRender);
  try {
    const r = await fetch('/api/metrics');
    if (!r.ok) throw new Error('metrics ' + r.status);
    const m = await r.json();
    const digest = JSON.stringify(m);
    if (!forceRender && digest === metricsState.lastDigest) {
      return false;
    }
    if (isBg && isDashboardDomRebuildDeferred('metrics')) {
      metricsState.pendingData = m;
      metricsState.pendingDigest = digest;
      return 'deferred';
    }
    applyMetricsPayload(m, digest);
    return true;
  } catch (e) {
    const ageEl = document.getElementById('stats-age');
    if (ageEl) ageEl.textContent = 'metrics unavailable';
    if (!metricsState.lastDigest) {
      const grid = document.getElementById('immersion-grid');
      if (grid) {
        grid.innerHTML = `<div class="dash-error-banner" id="metrics-error" role="alert">
          <span>Could not load immersion totals.</span>
          <button type="button" class="secondary" id="btn-metrics-retry">Retry</button>
        </div>`;
        const retryBtn = document.getElementById('btn-metrics-retry');
        if (retryBtn) {
          retryBtn.addEventListener('click', async () => {
            retryBtn.disabled = true;
            retryBtn.setAttribute('aria-busy', 'true');
            retryBtn.textContent = 'Retrying…';
            try {
              await refreshMetrics({ forceRender: true });
            } finally {
              if (retryBtn.isConnected !== false) {
                retryBtn.disabled = false;
                retryBtn.removeAttribute('aria-busy');
                retryBtn.textContent = 'Retry';
              }
            }
          });
        }
      }
    }
    return false;
  }
}

function unitSum(bucket, keys) {
  if (!bucket || typeof bucket !== 'object') return 0;
  let sum = 0;
  for (const k of keys) sum += Number(bucket[k] || 0);
  return sum;
}
function activityUnitSum(byAct, act, keys) {
  if (!byAct || typeof byAct !== 'object') return 0;
  return unitSum(byAct[act], keys);
}

function renderImmersion(m) {
  const byAct = m.by_activity || {};
  const byUnit = m.by_unit || {};
  const minuteKeys = ['minutes', 'minutes_high_density'];
  const pageKeys = ['pages', 'two_column_pages'];
  const fmtInt = (n) => Number(n).toLocaleString(undefined, {maximumFractionDigits: 0});
  const fmtHrs = (mins) => (mins / 60).toLocaleString(undefined, {maximumFractionDigits: 1, minimumFractionDigits: 0});

  const hasActivityData = Object.keys(byAct).length > 0;
  const listenFromAct = activityUnitSum(byAct, 'listening', minuteKeys);
  const listenMins = hasActivityData ? listenFromAct : unitSum(byUnit, minuteKeys);
  const speakMins = activityUnitSum(byAct, 'speaking', minuteKeys);
  const studyMins = activityUnitSum(byAct, 'study', minuteKeys);
  const writeChars = activityUnitSum(byAct, 'writing', ['characters']);
  const totalChars = unitSum(byUnit, ['characters']);
  const readCharsAct = activityUnitSum(byAct, 'reading', ['characters']);
  const readChars = readCharsAct > 0
    ? readCharsAct
    : Math.max(0, totalChars - writeChars);
  const readPagesAct = activityUnitSum(byAct, 'reading', pageKeys);
  const readPages = readPagesAct > 0 ? readPagesAct : unitSum(byUnit, pageKeys);
  const comicPages = unitSum(byUnit, ['comic_pages']);
  const sentences = unitSum(byUnit, ['sentences']);
  let otherMins = 0;
  if (hasActivityData) {
    for (const [act, units] of Object.entries(byAct)) {
      if (['listening', 'speaking', 'study'].includes(act)) continue;
      otherMins += unitSum(units, minuteKeys);
    }
  }

  const cards = [
    {
      key: 'listening', tone: 'listen', href: '/logs?activity=listening',
      label: 'Listening', value: fmtHrs(listenMins), unit: 'hours',
      detail: listenMins ? `${fmtInt(listenMins)} min` : '',
      show: true,
    },
    {
      key: 'chars', tone: 'chars', href: '/logs?activity=reading',
      label: 'Characters', value: fmtInt(readChars), unit: 'chars',
      detail: writeChars > 0 && readCharsAct > 0 ? 'reading' : '',
      show: true,
    },
    {
      key: 'pages', tone: 'pages', href: '/logs?activity=reading',
      label: 'Pages', value: fmtInt(readPages), unit: 'pages',
      detail: '',
      show: true,
    },
    {
      key: 'comic', tone: 'comic', href: '/logs?content_type=manga',
      label: 'Comic pages', value: fmtInt(comicPages), unit: 'pages',
      detail: 'manga / comics',
      show: comicPages > 0,
    },
    {
      key: 'sentences', tone: 'sent', href: '/logs',
      label: 'Sentences', value: fmtInt(sentences), unit: 'sentences',
      detail: '',
      show: sentences > 0,
    },
    {
      key: 'writing', tone: 'write', href: '/logs?activity=writing',
      label: 'Writing', value: fmtInt(writeChars), unit: 'chars',
      detail: 'characters written',
      show: writeChars > 0,
    },
    {
      key: 'speaking', tone: 'speak', href: '/logs?activity=speaking',
      label: 'Speaking', value: fmtHrs(speakMins), unit: 'hours',
      detail: speakMins ? `${fmtInt(speakMins)} min` : '',
      show: speakMins > 0,
    },
    {
      key: 'study', tone: 'study', href: '/logs?activity=study',
      label: 'Study', value: fmtHrs(studyMins), unit: 'hours',
      detail: studyMins ? `${fmtInt(studyMins)} min` : '',
      show: studyMins > 0,
    },
    {
      key: 'other-time', tone: 'other', href: '/logs',
      label: 'Other time', value: fmtHrs(otherMins), unit: 'hours',
      detail: otherMins ? `${fmtInt(otherMins)} min` : '',
      show: otherMins > 0,
    },
  ].filter(c => c.show);

  const grid = document.getElementById('immersion-grid');
  if (!grid) return;
  grid.innerHTML = cards.map(c => `
    <a class="immersion-card tone-${c.tone}" data-key="${c.key}" href="${escHtml(c.href)}" title="Open ${escHtml(c.label)} logs">
      <div class="ik">${c.label}</div>
      <div class="iv">${c.value}</div>
      <div class="iu">${c.unit}${c.detail ? ` · ${c.detail}` : ''}</div>
    </a>
  `).join('');

  const hours = m.total_hours != null
    ? Number(m.total_hours).toLocaleString(undefined, {maximumFractionDigits: 1})
    : fmtHrs(unitSum(byUnit, minuteKeys));
  const sub = document.getElementById('immersion-sub');
  if (sub) sub.textContent = `${hours} h total time · ${m.total_logs ?? 0} logs`;
}

/* ── Dashboard Summary: Rollups, Streaks, Goals, Mix, Active Works ── */
const MIX_WINDOW_KEY = 'immersion.mix.window';
const MIX_MODE_KEY = 'immersion.mix.mode';
const MIX_COLORS = [
  '#2dd4bf', '#38bdf8', '#c084fc', '#34d399', '#fbbf24',
  '#fb7185', '#60a5fa', '#a78bfa', '#f97316', '#94a3b8',
];
const summaryState = {
  data: null,
  lastDigest: null,
  pendingData: null,
  pendingDigest: null,
  mixWindow: '30d',
  mixMode: 'content_type',
  consistencyMetric: null,
};

function loadMixPrefs() {
  try {
    const w = localStorage.getItem(MIX_WINDOW_KEY);
    if (w && ['7d', '30d', 'year', 'all'].includes(w)) summaryState.mixWindow = w;
    const m = localStorage.getItem(MIX_MODE_KEY);
    if (m && ['content_type', 'source'].includes(m)) summaryState.mixMode = m;
  } catch (e) { /* ignore */ }
}

function syncMixChipButtons() {
  document.querySelectorAll('#mix-window-chips .mix-chip').forEach(btn => {
    const active = btn.dataset.win === summaryState.mixWindow;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-pressed', active ? 'true' : 'false');
  });
  document.querySelectorAll('#mix-mode-chips .mix-chip').forEach(btn => {
    const active = btn.dataset.mode === summaryState.mixMode;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-pressed', active ? 'true' : 'false');
  });
}

function renderRollupsAndStreak(s) {
  const host = document.getElementById('dash-rollups');
  if (!host || !s) return;
  const tzBadge = document.getElementById('dash-tz-badge');
  if (tzBadge && s.timezone) tzBadge.textContent = s.timezone;
  const todayLabel = document.getElementById('dash-today-label');
  if (todayLabel && s.today_date) todayLabel.textContent = `${s.today_date} (${s.timezone || 'UTC'})`;

  const t = fmtBucketSummary(s.today);
  const w7 = fmtBucketSummary(s.last_7d);
  const w30 = fmtBucketSummary(s.last_30d);
  const st = s.streaks || { current_days: 0, longest_days: 0, active_today: false, last_active_date: null };
  const streakClass = st.active_today ? 'ok' : (st.current_days > 0 ? 'warn' : 'idle');
  const streakBadge = st.active_today
    ? 'active today'
    : (st.current_days > 0 ? 'log today' : 'start today');
  const streakSub = `Best ${st.longest_days || 0}d` + (st.last_active_date ? ` · last ${st.last_active_date}` : '');
  const todayHref = s.today_date ? `/logs?date=${encodeURIComponent(s.today_date)}` : '/logs';
  const start7d = isoDateShift(s.today_date, -6);
  const start30d = isoDateShift(s.today_date, -29);
  const href7d = (start7d && s.today_date)
    ? `/logs?date_from=${encodeURIComponent(start7d)}&date_to=${encodeURIComponent(s.today_date)}`
    : '/logs';
  const href30d = (start30d && s.today_date)
    ? `/logs?date_from=${encodeURIComponent(start30d)}&date_to=${encodeURIComponent(s.today_date)}`
    : '/logs';
  const streakHref = st.last_active_date
    ? `/logs?date=${encodeURIComponent(st.last_active_date)}`
    : '/logs';

  let html = `
    <a class="rollup-card" href="${todayHref}" title="Open today's logs">
      <div class="rk"><span>Today</span><span>${escHtml(s.today_date || '')}</span></div>
      <div class="rv">${escHtml(t.main)}</div>
      <div class="rs">${escHtml(t.sub)}</div>
    </a>
    <a class="rollup-card" href="${href7d}" title="Open last 7 days logs">
      <div class="rk"><span>Last 7 days</span></div>
      <div class="rv">${escHtml(w7.main)}</div>
      <div class="rs">${escHtml(w7.sub)}</div>
    </a>
    <a class="rollup-card" href="${href30d}" title="Open last 30 days logs">
      <div class="rk"><span>Last 30 days</span></div>
      <div class="rv">${escHtml(w30.main)}</div>
      <div class="rs">${escHtml(w30.sub)}</div>
    </a>
    <a class="rollup-card streak-card" href="${streakHref}" title="Open latest active day logs">
      <div class="rk"><span>Streak</span><span class="streak-pill ${streakClass}">${streakBadge}</span></div>
      <div class="rv">${st.current_days || 0}d</div>
      <div class="rs">${escHtml(streakSub)}</div>
    </a>
  `;

  if (s.active_contest) {
    const c = s.active_contest;
    const cs = fmtBucketSummary(c);
    const remTxt = c.ended ? 'ended' : `${c.days_remaining}d left`;
    if (c.start_date) {
      const cLogsHref = `/logs?date_from=${encodeURIComponent(c.start_date)}`
        + (c.end_date ? `&date_to=${encodeURIComponent(c.end_date)}` : '');
      html += `
        <div class="rollup-card contest-card contest-card-split">
          <a class="rollup-card-main" href="${cLogsHref}" title="Open contest period logs">
            <div class="rk"><span>${escHtml(c.contest_name || 'Active Contest')}</span><span>${escHtml(remTxt)}</span></div>
            <div class="rv">${escHtml(cs.main)}</div>
            <div class="rs">${escHtml(cs.sub)} · ${escHtml(c.start_date)}→${escHtml(c.end_date)}</div>
          </a>
          <a class="contest-race-cta" href="/race">Open Race →</a>
        </div>
      `;
    } else {
      html += `
        <a class="rollup-card contest-card" href="/race" title="Open Race standings">
          <div class="rk"><span>${escHtml(c.contest_name || 'Active Contest')}</span><span>${escHtml(remTxt)}</span></div>
          <div class="rv">${escHtml(cs.main)}</div>
          <div class="rs">${escHtml(cs.sub)}</div>
        </a>
      `;
    }
  }
  host.innerHTML = html;
}

function fmtGoalMetric(metric, val) {
  if (metric === 'minutes') return `${fmtNum(val, 0)} min`;
  if (metric === 'characters') return `${fmtNum(val, 0)} chars`;
  return `${fmtNum(val, 1)} pts`;
}

function renderGoalsProgress(s) {
  const host = document.getElementById('dash-goals-bars');
  if (!host || !s || !s.goals) return;
  const dp = s.goals.today_progress || {};
  const mp = s.goals.month_progress || {};
  const cards = [];

  const dailyLabels = { minutes: 'Today · Minutes', characters: 'Today · Characters', score: 'Today · Score' };
  for (const metric of ['minutes', 'characters', 'score']) {
    const p = dp[metric];
    if (!p) continue;
    const width = Math.min(100, Math.max(0, Number(p.pct || 0)));
    const cls = p.met ? 'met' : '';
    const footLeft = p.met
      ? '<span class="goal-pace-tag ok">Goal met</span>'
      : `${fmtGoalMetric(metric, p.remaining)} remaining`;
    cards.push(`
      <div class="goal-bar-card">
        <div class="goal-bar-top">
          <span class="goal-bar-label">${dailyLabels[metric]}</span>
          <span class="goal-bar-num">${fmtGoalMetric(metric, p.actual)} / ${fmtGoalMetric(metric, p.target)} (${fmtNum(p.pct, 0)}%)</span>
        </div>
        <div class="goal-track"><div class="goal-fill ${cls}" style="width:${width}%"></div></div>
        <div class="goal-bar-foot"><span>${footLeft}</span><span>daily target</span></div>
      </div>
    `);
  }

  const monthLabels = { score: 'This Month · Score', minutes: 'This Month · Minutes', characters: 'This Month · Characters' };
  for (const metric of ['score', 'minutes', 'characters']) {
    const p = mp[metric];
    if (!p) continue;
    const width = Math.min(100, Math.max(0, Number(p.pct || 0)));
    const fillCls = p.met ? 'met' : (p.on_pace ? '' : 'behind');
    const paceBadge = p.met
      ? '<span class="goal-pace-tag ok">Goal met</span>'
      : (p.on_pace
        ? '<span class="goal-pace-tag ok">On pace</span>'
        : '<span class="goal-pace-tag warn">Behind pace</span>');
    cards.push(`
      <div class="goal-bar-card">
        <div class="goal-bar-top">
          <span class="goal-bar-label">${monthLabels[metric]}</span>
          <span class="goal-bar-num">${fmtGoalMetric(metric, p.actual)} / ${fmtGoalMetric(metric, p.target)} (${fmtNum(p.pct, 0)}%)</span>
        </div>
        <div class="goal-track"><div class="goal-fill ${fillCls}" style="width:${width}%"></div></div>
        <div class="goal-bar-foot">
          ${paceBadge}
          <span>pace ${fmtGoalMetric(metric, p.projected)} (${fmtNum(p.projected_pct, 0)}%)</span>
        </div>
      </div>
    `);
  }

  if (!cards.length) {
    host.innerHTML = '<div class="dash-empty-note">No daily or monthly goals set yet — click <b>Edit Goals</b> to set targets and track pace.</div>';
    return;
  }
  host.innerHTML = cards.join('');
}

function mixRowHref(itemKey) {
  const params = new URLSearchParams();
  const keyStr = String(itemKey || 'other');
  params.set(summaryState.mixMode === 'source' ? 'source' : 'content_type', keyStr);
  const todayIso = (summaryState.data && summaryState.data.today_date) || activeTodayDateStr();
  if (summaryState.mixWindow === '7d') {
    const df = isoDateShift(todayIso, -6);
    if (df) params.set('date_from', df);
    if (todayIso) params.set('date_to', todayIso);
  } else if (summaryState.mixWindow === '30d') {
    const df = isoDateShift(todayIso, -29);
    if (df) params.set('date_from', df);
    if (todayIso) params.set('date_to', todayIso);
  } else if (summaryState.mixWindow === 'year' && todayIso) {
    params.set('date_from', todayIso.slice(0, 4) + '-01-01');
    params.set('date_to', todayIso);
  }
  return '/logs?' + params.toString();
}

function renderImmersionMix() {
  const stack = document.getElementById('mix-bar-stack');
  const list = document.getElementById('mix-list');
  if (!stack || !list) return;
  syncMixChipButtons();
  const s = summaryState.data;
  const winObj = s && s.mix ? s.mix[summaryState.mixWindow] : null;
  const slices = winObj
    ? (summaryState.mixMode === 'source' ? (winObj.by_source || []) : (winObj.by_content_type || []))
    : [];

  if (!slices.length) {
    stack.innerHTML = '';
    list.innerHTML = '<div class="dash-empty-note">No immersion logs in this window.</div>';
    return;
  }

  stack.innerHTML = slices.map((item, idx) => {
    const color = MIX_COLORS[idx % MIX_COLORS.length];
    const w = Math.max(0.5, Number(item.share_pct || 0));
    return `<span class="mix-bar-seg" style="width:${w}%;background:${color}" title="${escHtml(item.key)}: ${fmtNum(item.share_pct, 1)}%"></span>`;
  }).join('');

  list.innerHTML = slices.slice(0, 8).map((item, idx) => {
    const color = MIX_COLORS[idx % MIX_COLORS.length];
    const label = String(item.key || 'other').replace(/_/g, ' ');
    const href = mixRowHref(item.key);
    const volBits = [];
    if (item.minutes > 0) volBits.push(`${fmtNum(item.minutes / 60, 1)} h`);
    if (item.characters > 0) volBits.push(`${fmtNum(item.characters, 0)} chars`);
    if (item.pages > 0) volBits.push(`${fmtNum(item.pages, 1)} p`);
    if (item.comic_pages > 0) volBits.push(`${fmtNum(item.comic_pages, 0)} cp`);
    if (item.score > 0) volBits.push(`${fmtNum(item.score, 1)} pts`);
    return `
      <a class="mix-row" href="${escHtml(href)}" title="Open ${escHtml(label)} logs">
        <span class="mix-row-label"><span class="mix-dot" style="background:${color}"></span><span>${escHtml(label)}</span></span>
        <span class="mix-row-vol">${escHtml(volBits.join(' · ') || `${item.logs} logs`)}</span>
        <span class="mix-row-pct">${fmtNum(item.share_pct, 1)}%</span>
      </a>
    `;
  }).join('');
}

function renderActiveWorks(s) {
  const list = document.getElementById('active-works-list');
  const sub = document.getElementById('active-works-sub');
  if (!list) return;
  const works = (s && s.active_works) || [];
  if (sub) sub.textContent = works.length ? `${works.length} active · last 30d` : 'recent 30 days';
  if (!works.length) {
    list.innerHTML = '<div class="dash-empty-note">No works logged in the last 30 days.</div>';
    return;
  }
  list.innerHTML = works.map((w, idx) => {
    const href = w.series_key
      ? `/logs?series_key=${encodeURIComponent(w.series_key)}`
      : `/logs?q=${encodeURIComponent(w.display_title)}`;
    const volBits = [];
    if (w.hours > 0) volBits.push(`${fmtNum(w.hours, 1)} h`);
    if (w.characters > 0) volBits.push(`${fmtNum(w.characters, 0)} chars`);
    if (w.pages > 0) volBits.push(`${fmtNum(w.pages, 1)} pages`);
    if (w.comic_pages > 0) volBits.push(`${fmtNum(w.comic_pages, 0)} comic`);
    if (!volBits.length) volBits.push(`${w.logs || 0} logs`);

    let hoshiHtml = '';
    if (w.chars_per_hour != null || w.estimated_remaining_hours != null || w.percent_complete != null) {
      const hBits = [];
      if (w.chars_per_hour != null) hBits.push(`${fmtNum(w.chars_per_hour, 0)} chars/h`);
      if (w.estimated_remaining_hours != null) hBits.push(`~${fmtNum(w.estimated_remaining_hours, 1)} h left`);
      if (w.percent_complete != null) hBits.push(`${fmtNum(w.percent_complete, 1)}%`);
      hoshiHtml = `<div class="active-work-hoshi">${escHtml(hBits.join(' · '))}</div>`;
      if (w.percent_complete != null) {
        const pct = Math.min(100, Math.max(0, Number(w.percent_complete)));
        hoshiHtml += `<div class="active-work-bar"><span style="width:${pct}%"></span></div>`;
      }
    }
    return `
      <div class="active-work-row">
        <a class="active-work-link" href="${href}">
          <div class="active-work-top">
            <span class="active-work-title" title="${escHtml(w.display_title)}">${escHtml(w.display_title)}</span>
            <span class="active-work-type">${escHtml(String(w.content_type || '').replace(/_/g, ' '))}</span>
          </div>
          <div class="active-work-meta">
            <span>${escHtml(volBits.join(' · '))}</span>
            <span>last ${escHtml(w.last_logged_date || '')}</span>
          </div>
          ${hoshiHtml}
        </a>
        <button type="button" class="active-work-log-btn" data-work-idx="${idx}" aria-label="Log another session for ${escHtml(w.display_title)}" title="Continue immersing: log another session">+ Log</button>
      </div>
    `;
  }).join('');
  list.querySelectorAll('.active-work-log-btn').forEach(btn => {
    btn.addEventListener('click', (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      const w = works[Number(btn.dataset.workIdx)];
      if (!w || typeof window.openQuickLog !== 'function') return;
      const prefill = {
        title: w.display_title || '',
        content_type: w.content_type || 'anime',
        series_key: w.series_key || '',
        auto_next: true,
      };
      if (w.last_season != null) prefill.season_number = w.last_season;
      else if (w.season_number != null) prefill.season_number = w.season_number;
      if (w.next_episode != null) prefill.episode_number = w.next_episode;
      else if (w.episode_number != null) prefill.episode_number = Number(w.episode_number) + 1;
      if (w.last_amount != null) prefill.amount = w.last_amount;
      if (w.last_unit) prefill.unit = w.last_unit;
      window.openQuickLog(prefill);
    });
  });
}

function resolveConsistencyMetric(c) {
  if (summaryState.consistencyMetric === 'points' || summaryState.consistencyMetric === 'minutes') {
    return summaryState.consistencyMetric;
  }
  const dow = (c && Array.isArray(c.day_of_week)) ? c.day_of_week : [];
  const hasPts = dow.some(item => Number(item.avg_points || 0) > 0);
  const hasMins = dow.some(item => Number(item.avg_minutes || 0) > 0);
  if (!hasPts && hasMins) return 'minutes';
  return 'points';
}

function renderConsistencyInsights(s) {
  const body = document.getElementById('dash-consistency-body');
  const ratePill = document.getElementById('consistency-rate-pill');
  const pacePill = document.getElementById('consistency-pace-pill');
  if (!body) return;
  const c = s && s.consistency ? s.consistency : null;
  if (!c) {
    body.innerHTML = '<div class="dash-empty-note">Consistency insights unavailable.</div>';
    return;
  }

  const metric = resolveConsistencyMetric(c);
  const isMins = metric === 'minutes';
  const unitShort = isMins ? 'min' : 'pts';
  const winDays = Number(c.window_days || 30);
  const active30 = Number(c.active_days_30d || 0);
  const active7 = Number(c.active_days_7d || 0);
  const rate30 = Number(c.active_rate_30d || 0);
  const pace7 = Number(isMins ? (c.pace_7d_minutes_avg || 0) : (c.pace_7d_avg || 0));
  const pace30 = Number(isMins ? (c.pace_30d_minutes_avg || 0) : (c.pace_30d_avg || 0));
  const delta = isMins ? c.pace_minutes_delta_pct : c.pace_delta_pct;

  if (ratePill) {
    ratePill.textContent = `${active30}/${winDays} days · ${fmtNum(rate30, 0)}%`;
  }
  if (pacePill) {
    let cls = 'steady';
    let txt = '● Steady';
    if (delta == null) {
      cls = 'steady';
      txt = '● Building baseline';
    } else if (delta >= 5) {
      cls = 'up';
      txt = `▲ +${fmtNum(delta, 0)}% vs 30d`;
    } else if (delta <= -5) {
      cls = 'down';
      txt = `▼ ${fmtNum(delta, 0)}% vs 30d`;
    } else {
      cls = 'steady';
      txt = `● Steady (${delta >= 0 ? '+' : ''}${fmtNum(delta, 0)}%)`;
    }
    pacePill.className = `pace-pill ${cls}`;
    pacePill.textContent = txt;
  }

  const dow = Array.isArray(c.day_of_week) ? c.day_of_week : [];
  const bestDay = isMins ? c.best_day_minutes : c.best_day;
  const slumpDay = isMins ? c.slump_day_minutes : c.slump_day;
  const avgVal = (item) => Number(isMins ? (item.avg_minutes || 0) : (item.avg_points || 0));
  const maxAvg = dow.reduce((m, item) => Math.max(m, avgVal(item)), 0);
  const ariaParts = dow.map(item => `${item.day} ${fmtNum(avgVal(item), 1)} ${unitShort}`);
  let ariaSummary = ariaParts.length
    ? `Day-of-week average ${isMins ? 'minutes' : 'points'} over the last 28 days: ${ariaParts.join(', ')}.`
    : 'Day-of-week pattern over the last 28 days: no activity yet.';
  if (bestDay) ariaSummary += ` Highest on ${bestDay}.`;
  if (slumpDay) ariaSummary += ` Lightest on ${slumpDay}.`;

  const dowTags = [];
  if (bestDay) dowTags.push(`Best: ${bestDay}`);
  if (slumpDay) dowTags.push(`Lightest: ${slumpDay}`);

  const barsHtml = dow.map(item => {
    const avg = avgVal(item);
    const pct = maxAvg > 0 ? Math.max(avg > 0 ? 8 : 0, Math.round((avg / maxAvg) * 100)) : 0;
    const isBest = bestDay && item.day === bestDay;
    const isSlump = slumpDay && item.day === slumpDay;
    const colCls = isBest ? 'dow-col best' : (isSlump ? 'dow-col slump' : 'dow-col');
    const tip = `${item.day}: ${fmtNum(avg, 1)} ${unitShort}/day avg · active ${item.active_weeks || 0}/${item.total_weeks || 4} weeks`;
    const valTxt = avg > 0 ? fmtNum(avg, avg >= 10 ? 0 : 1) : '0';
    return `
      <div class="${colCls}" title="${escHtml(tip)}">
        <span class="dow-val">${escHtml(valTxt)}</span>
        <div class="dow-bar-track"><div class="dow-bar-fill" style="height:${pct}%"></div></div>
        <span class="dow-lbl">${escHtml(item.day)}</span>
      </div>
    `;
  }).join('');

  body.innerHTML = `
    <div class="consistency-summary">
      <div class="consistency-stats">
        <div class="consistency-stat">
          <div class="ck">30d Active</div>
          <div class="cv">${active30}/${winDays}d</div>
          <div class="cs">${fmtNum(rate30, 1)}% active rate</div>
        </div>
        <div class="consistency-stat">
          <div class="ck">Last 7d</div>
          <div class="cv">${active7}/7d</div>
          <div class="cs">${fmtNum(pace7, 1)} ${unitShort}/day avg</div>
        </div>
        <div class="consistency-stat">
          <div class="ck">30d Baseline</div>
          <div class="cv">${fmtNum(pace30, 1)} ${unitShort}/d</div>
          <div class="cs">${delta == null ? 'no baseline yet' : `${delta >= 0 ? '+' : ''}${fmtNum(delta, 1)}% 7d delta`}</div>
        </div>
      </div>
      <div class="consistency-note" id="consistency-recovery-note">${escHtml(c.recovery_note || '')}</div>
    </div>
    <div class="consistency-dow-wrap">
      <div class="consistency-dow-head">
        <span>Day-of-Week Pattern (28d avg)</span>
        <span class="consistency-dow-controls">
          <span class="consistency-dow-tags">${escHtml(dowTags.join(' · ') || '4-week sample')}</span>
          <span class="mix-chip-group" id="consistency-metric-chips" role="group" aria-label="Consistency metric">
            <button type="button" class="mix-chip${!isMins ? ' active' : ''}" data-cmetric="points" aria-pressed="${!isMins ? 'true' : 'false'}">Points</button>
            <button type="button" class="mix-chip${isMins ? ' active' : ''}" data-cmetric="minutes" aria-pressed="${isMins ? 'true' : 'false'}">Minutes</button>
          </span>
        </span>
      </div>
      <div class="dow-bars" id="consistency-dow-bars" role="img" aria-label="${escHtml(ariaSummary)}">
        ${barsHtml}
      </div>
    </div>
  `;

  body.querySelectorAll('#consistency-metric-chips .mix-chip').forEach(btn => {
    btn.addEventListener('click', () => {
      const nextMetric = btn.dataset.cmetric === 'minutes' ? 'minutes' : 'points';
      if (resolveConsistencyMetric(c) === nextMetric && summaryState.consistencyMetric === nextMetric) return;
      summaryState.consistencyMetric = nextMetric;
      renderConsistencyInsights(summaryState.data || s);
    });
  });
}

async function refreshDashboardSummary(opts) {
  const isBg = Boolean(opts && opts.background);
  const forceRender = Boolean(opts && opts.forceRender);
  try {
    const r = await fetch('/api/dashboard/summary');
    if (!r.ok) throw new Error('summary ' + r.status);
    const data = await r.json();
    const digest = JSON.stringify(data);
    if (!forceRender && digest === summaryState.lastDigest) {
      return false;
    }
    if (isBg && isDashboardDomRebuildDeferred('summary')) {
      summaryState.pendingData = data;
      summaryState.pendingDigest = digest;
      return 'deferred';
    }
    applySummaryPayload(data, digest);
    return true;
  } catch (e) {
    if (!summaryState.data) {
      const rHost = document.getElementById('dash-rollups');
      if (rHost) {
        rHost.innerHTML = `
          <div class="rollup-card"><div class="rk">Today</div><div class="rv">—</div><div class="rs">unavailable</div></div>
          <div class="rollup-card"><div class="rk">Last 7 days</div><div class="rv">—</div><div class="rs">unavailable</div></div>
          <div class="rollup-card"><div class="rk">Last 30 days</div><div class="rv">—</div><div class="rs">unavailable</div></div>
          <div class="rollup-card streak-card"><div class="rk">Streak</div><div class="rv">—</div><div class="rs">unavailable</div></div>
        `;
      }
      const g = document.getElementById('dash-goals-bars');
      if (g) g.innerHTML = '<div class="dash-empty-note">Summary unavailable</div>';
      const c = document.getElementById('dash-consistency-body');
      if (c) {
        c.innerHTML = `
          <div class="timeline-error-banner" id="summary-error" role="alert">
            <span>Dashboard summary unavailable.</span>
            <button type="button" class="secondary" id="btn-summary-retry">Retry</button>
          </div>
        `;
        const retryBtn = document.getElementById('btn-summary-retry');
        if (retryBtn) {
          retryBtn.addEventListener('click', () => {
            retryBtn.disabled = true;
            retryBtn.textContent = 'Retrying…';
            refreshDashboardSummary();
          });
        }
      }
      const mStack = document.getElementById('mix-bar-stack');
      if (mStack) mStack.innerHTML = '';
      const mList = document.getElementById('mix-list');
      if (mList) mList.innerHTML = '<div class="dash-empty-note">Immersion mix unavailable.</div>';
      const wList = document.getElementById('active-works-list');
      if (wList) wList.innerHTML = '<div class="dash-empty-note">Active works unavailable.</div>';
    }
    return false;
  }
}

/* ── Edit Goals modal ── */
const GOAL_FIELD_SPECS = [
  { id: 'goal-daily-minutes', key: 'daily_minutes', label: 'Daily minutes' },
  { id: 'goal-daily-characters', key: 'daily_characters', label: 'Daily characters' },
  { id: 'goal-daily-score', key: 'daily_score', label: 'Daily Tadoku score' },
  { id: 'goal-monthly-score', key: 'monthly_score', label: 'Monthly Tadoku score' },
  { id: 'goal-monthly-minutes', key: 'monthly_minutes', label: 'Monthly minutes' },
  { id: 'goal-monthly-characters', key: 'monthly_characters', label: 'Monthly characters' },
];

function setGoalInputValue(id, val) {
  const el = document.getElementById(id);
  if (el) {
    el.value = (val != null && val !== '') ? String(val) : '';
    el.removeAttribute('aria-invalid');
  }
}

function parseGoalInputValue(id) {
  const el = typeof id === 'string' ? document.getElementById(id) : id;
  if (!el) return { ok: true, value: null };
  if (el.validity && el.validity.badInput) {
    return { ok: false, value: null, error: 'Enter a valid positive number (leave blank to clear).' };
  }
  const raw = String(el.value == null ? '' : el.value).trim();
  if (!raw) return { ok: true, value: null };
  const n = Number(raw);
  if (!Number.isFinite(n)) {
    return { ok: false, value: null, error: 'Enter a valid number without letters or commas.' };
  }
  if (n <= 0) {
    return { ok: false, value: null, error: 'Goal must be greater than 0 (leave blank to clear).' };
  }
  return { ok: true, value: n };
}

function validateGoalTimezone(tzRaw) {
  const tz = String(tzRaw == null ? '' : tzRaw).trim();
  if (!tz) return { ok: true, value: null };
  if (/\\s/.test(tz) || /^-?\\d+(\\.\\d+)?$/.test(tz)) {
    return { ok: false, value: null, error: 'Enter a valid IANA timezone (e.g. America/Los_Angeles or UTC).' };
  }
  try {
    Intl.DateTimeFormat(undefined, { timeZone: tz });
    return { ok: true, value: tz };
  } catch (e) {
    return { ok: false, value: null, error: `Unknown IANA timezone "${tz}" (e.g. America/Los_Angeles, Asia/Tokyo, UTC).` };
  }
}

function apply30dAvgGoals() {
  const msg = document.getElementById('goals-modal-msg');
  const b30 = summaryState.data && summaryState.data.last_30d;
  if (!b30) {
    if (msg) {
      msg.textContent = '30-day history is not loaded yet.';
      msg.classList.remove('err');
    }
    return false;
  }
  const mins30 = Number(b30.minutes || 0);
  const chars30 = Number(b30.characters || 0);
  const score30 = Number(b30.score || 0);
  let filled = 0;
  if (mins30 > 0) {
    setGoalInputValue('goal-daily-minutes', Math.max(1, Math.round(mins30 / 30)));
    setGoalInputValue('goal-monthly-minutes', Math.max(1, Math.round(mins30)));
    filled += 1;
  }
  if (chars30 > 0) {
    const dailyC = chars30 / 30;
    const dailyRounded = dailyC >= 1000 ? Math.round(dailyC / 100) * 100 : Math.max(1, Math.round(dailyC));
    const monthRounded = chars30 >= 10000 ? Math.round(chars30 / 1000) * 1000 : Math.max(1, Math.round(chars30));
    setGoalInputValue('goal-daily-characters', dailyRounded);
    setGoalInputValue('goal-monthly-characters', monthRounded);
    filled += 1;
  }
  if (score30 > 0) {
    const dailyS = Math.max(0.5, Math.round((score30 / 30) * 10) / 10);
    const monthS = Math.max(1, Math.round(score30));
    setGoalInputValue('goal-daily-score', dailyS);
    setGoalInputValue('goal-monthly-score', monthS);
    filled += 1;
  }
  if (msg) {
    msg.classList.remove('err');
    msg.textContent = filled > 0
      ? 'Filled from your last 30 days average — adjust and save.'
      : 'No activity in the last 30 days yet — enter custom targets above.';
  }
  return filled > 0;
}

let _goalsModalReturnFocus = null;

async function openGoalsModal() {
  const modal = document.getElementById('goals-modal');
  const msg = document.getElementById('goals-modal-msg');
  if (!modal) return;
  _goalsModalReturnFocus = (document.activeElement instanceof HTMLElement && document.activeElement !== document.body)
    ? document.activeElement
    : document.getElementById('btn-edit-goals');
  if (msg) { msg.textContent = ''; msg.classList.remove('err'); }

  let targets = summaryState.data && summaryState.data.goals && summaryState.data.goals.targets;
  if (!targets) {
    try {
      const r = await fetch('/api/goals');
      if (r.ok) targets = await r.json();
    } catch (e) { /* ignore */ }
  }
  targets = targets || {};
  setGoalInputValue('goal-daily-minutes', targets.daily_minutes);
  setGoalInputValue('goal-daily-characters', targets.daily_characters);
  setGoalInputValue('goal-daily-score', targets.daily_score);
  setGoalInputValue('goal-monthly-score', targets.monthly_score);
  setGoalInputValue('goal-monthly-minutes', targets.monthly_minutes);
  setGoalInputValue('goal-monthly-characters', targets.monthly_characters);
  setGoalInputValue('goal-timezone', targets.timezone || (summaryState.data && summaryState.data.timezone) || '');
  modal.hidden = false;
  const first = document.getElementById('goal-daily-minutes') || document.getElementById('goals-modal-close');
  if (first) first.focus();
}

function closeGoalsModal() {
  const modal = document.getElementById('goals-modal');
  if (modal) modal.hidden = true;
  const returnEl = _goalsModalReturnFocus || document.getElementById('btn-edit-goals');
  _goalsModalReturnFocus = null;
  if (returnEl && typeof returnEl.focus === 'function' && returnEl.isConnected) {
    returnEl.focus();
  }
  setTimeout(flushDeferredDashboardUpdates, 0);
}

function bindGoalsAndMixUI() {
  document.querySelectorAll('#mix-window-chips .mix-chip').forEach(btn => {
    btn.addEventListener('click', () => {
      summaryState.mixWindow = btn.dataset.win || '30d';
      try { localStorage.setItem(MIX_WINDOW_KEY, summaryState.mixWindow); } catch (e) {}
      renderImmersionMix();
    });
  });
  document.querySelectorAll('#mix-mode-chips .mix-chip').forEach(btn => {
    btn.addEventListener('click', () => {
      summaryState.mixMode = btn.dataset.mode || 'content_type';
      try { localStorage.setItem(MIX_MODE_KEY, summaryState.mixMode); } catch (e) {}
      renderImmersionMix();
    });
  });

  const openBtn = document.getElementById('btn-edit-goals');
  const closeBtn = document.getElementById('goals-modal-close');
  const cancelBtn = document.getElementById('goals-modal-cancel');
  const use30dBtn = document.getElementById('btn-goals-use-30d');
  const modal = document.getElementById('goals-modal');
  const form = document.getElementById('goals-form');
  if (openBtn) openBtn.addEventListener('click', openGoalsModal);
  if (closeBtn) closeBtn.addEventListener('click', closeGoalsModal);
  if (cancelBtn) cancelBtn.addEventListener('click', closeGoalsModal);
  if (use30dBtn) use30dBtn.addEventListener('click', apply30dAvgGoals);
  if (modal) {
    modal.addEventListener('click', (ev) => {
      if (ev.target === modal) closeGoalsModal();
    });
  }
  GOAL_FIELD_SPECS.forEach(spec => {
    const el = document.getElementById(spec.id);
    if (el) el.addEventListener('input', () => el.removeAttribute('aria-invalid'));
  });
  const tzInput = document.getElementById('goal-timezone');
  if (tzInput) tzInput.addEventListener('input', () => tzInput.removeAttribute('aria-invalid'));

  document.addEventListener('keydown', (ev) => {
    if (!modal || modal.hidden) return;
    if (ev.key === 'Escape') {
      closeGoalsModal();
    } else if (ev.key === 'Tab' && typeof window.litTrapFocus === 'function') {
      window.litTrapFocus(modal, ev);
    }
  });
  if (form) {
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const msg = document.getElementById('goals-modal-msg');
      const saveBtn = document.getElementById('goals-modal-save');
      const payload = {};
      let firstInvalidEl = null;
      let firstErrorMsg = '';

      for (const spec of GOAL_FIELD_SPECS) {
        const el = document.getElementById(spec.id);
        if (el) el.removeAttribute('aria-invalid');
        const parsed = parseGoalInputValue(spec.id);
        if (!parsed.ok) {
          if (el) el.setAttribute('aria-invalid', 'true');
          if (!firstInvalidEl) {
            firstInvalidEl = el;
            firstErrorMsg = `${spec.label}: ${parsed.error}`;
          }
        } else {
          payload[spec.key] = parsed.value;
        }
      }

      const tzEl = document.getElementById('goal-timezone');
      if (tzEl) tzEl.removeAttribute('aria-invalid');
      const tzRes = validateGoalTimezone(tzEl ? tzEl.value : '');
      if (!tzRes.ok) {
        if (tzEl) tzEl.setAttribute('aria-invalid', 'true');
        if (!firstInvalidEl) {
          firstInvalidEl = tzEl;
          firstErrorMsg = tzRes.error;
        }
      } else {
        payload.timezone = tzRes.value;
      }

      if (firstErrorMsg) {
        if (msg) {
          msg.textContent = firstErrorMsg;
          msg.classList.add('err');
        }
        if (firstInvalidEl && typeof firstInvalidEl.focus === 'function') {
          firstInvalidEl.focus();
        }
        return;
      }

      if (msg) { msg.textContent = 'Saving…'; msg.classList.remove('err'); }
      if (saveBtn) saveBtn.disabled = true;
      try {
        const r = await fetch('/api/goals', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (!r.ok) {
          let detail = 'Save failed (' + r.status + ')';
          try {
            const errBody = await r.json();
            if (errBody && errBody.detail) detail = String(errBody.detail);
          } catch (e) {}
          throw new Error(detail);
        }
        closeGoalsModal();
        if (typeof window.showAppToast === 'function') {
          window.showAppToast('Goals saved');
        }
        await Promise.all([
          refreshDashboardSummary({ forceRender: true }),
          refreshImmersionVisuals(true, { forceRender: true }),
        ]);
      } catch (e) {
        if (msg) {
          msg.textContent = e && e.message ? e.message : 'Save failed';
          msg.classList.add('err');
        }
      } finally {
        if (saveBtn) saveBtn.disabled = false;
      }
    });
  }
}

/* ── Year immersion chart + heat map (shared timeline) ── */
const CHART_OPEN_KEY = 'immersion.chart.open';
const CHART_SERIES_KEY = 'immersion.chart.series';
const HEAT_OPEN_KEY = 'immersion.heat.open';
const HEAT_METRIC_KEY = 'immersion.heat.metric';
const CHART_SERIES = [
  { key: 'hours', label: 'Listening', color: '#38bdf8', unit: 'h', fmt: (v) => v.toLocaleString(undefined, {maximumFractionDigits: 1}) + ' h' },
  { key: 'characters', label: 'Characters', color: '#2dd4bf', unit: 'chars', fmt: (v) => Math.round(v).toLocaleString() + ' chars' },
  { key: 'pages', label: 'Pages', color: '#34d399', unit: 'pages', fmt: (v) => v.toLocaleString(undefined, {maximumFractionDigits: 1}) + ' pages' },
  { key: 'comic_pages', label: 'Comic', color: '#c084fc', unit: 'pages', fmt: (v) => v.toLocaleString(undefined, {maximumFractionDigits: 1}) + ' comic' },
];
const HEAT_METRICS = [
  { key: 'score', label: 'Score', fmt: (v) => v.toLocaleString(undefined, {maximumFractionDigits: 2}) + ' pts' },
  { key: 'hours', label: 'Listening', fmt: (v) => v.toLocaleString(undefined, {maximumFractionDigits: 1}) + ' h' },
  { key: 'characters', label: 'Characters', fmt: (v) => Math.round(v).toLocaleString() + ' chars' },
  { key: 'pages', label: 'Pages', fmt: (v) => v.toLocaleString(undefined, {maximumFractionDigits: 1}) + ' pages' },
  { key: 'logs', label: 'Logs', fmt: (v) => Math.round(v).toLocaleString() + ' logs' },
];
const chartState = {
  data: null,
  lastDigest: null,
  pendingData: null,
  pendingDigest: null,
  selectedYear: null,
  enabled: { hours: true, characters: true, pages: true, comic_pages: true },
  loaded: false,
  error: null,
};
const heatState = {
  metric: 'score',
  activeDate: null,
  selectedDate: null,
  lastPointerType: '',
};

function loadChartPrefs() {
  try {
    const raw = localStorage.getItem(CHART_SERIES_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        for (const k of Object.keys(chartState.enabled)) {
          if (typeof parsed[k] === 'boolean') chartState.enabled[k] = parsed[k];
        }
      }
    }
  } catch (e) { /* ignore */ }
  try {
    const hm = localStorage.getItem(HEAT_METRIC_KEY);
    if (hm && HEAT_METRICS.some(m => m.key === hm)) heatState.metric = hm;
  } catch (e) { /* ignore */ }

  const chartFold = document.getElementById('immersion-chart-fold');
  if (chartFold) {
    const openPref = localStorage.getItem(CHART_OPEN_KEY);
    chartFold.open = (openPref === '1');
    chartFold.addEventListener('toggle', () => {
      try { localStorage.setItem(CHART_OPEN_KEY, chartFold.open ? '1' : '0'); } catch (e) {}
      if (chartFold.open) {
        ensureTimeline().then(() => drawImmersionChart());
      }
    });
  }

  const heatFold = document.getElementById('immersion-heat-fold');
  if (heatFold) {
    const heatPref = localStorage.getItem(HEAT_OPEN_KEY);
    if (heatPref !== null) heatFold.open = (heatPref === '1');
    heatFold.addEventListener('toggle', () => {
      try { localStorage.setItem(HEAT_OPEN_KEY, heatFold.open ? '1' : '0'); } catch (e) {}
      if (heatFold.open) {
        ensureTimeline().then(() => drawImmersionHeatmap());
      }
    });
  }
}

function saveSeriesPrefs() {
  try { localStorage.setItem(CHART_SERIES_KEY, JSON.stringify(chartState.enabled)); } catch (e) {}
}

function renderTimelineYearSwitcher() {
  const host = document.getElementById('timeline-year-switcher');
  if (!host) return;
  const data = chartState.data;
  const curYear = (data && data.year) || new Date().getFullYear();
  const yearsRaw = (data && Array.isArray(data.available_years) && data.available_years.length)
    ? data.available_years.slice()
    : [curYear];
  if (!yearsRaw.includes(curYear)) yearsRaw.push(curYear);
  const years = Array.from(new Set(yearsRaw)).sort((a, b) => b - a);

  host.innerHTML = '';
  for (const y of years) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'year-chip' + (y === curYear ? ' active' : '');
    btn.setAttribute('aria-pressed', y === curYear ? 'true' : 'false');
    btn.dataset.year = String(y);
    btn.textContent = String(y);
    btn.addEventListener('click', async () => {
      if (chartState.selectedYear === y && chartState.data && chartState.data.year === y) return;
      chartState.selectedYear = y;
      heatState.selectedDate = null;
      const selBar = document.getElementById('heat-selected-bar');
      if (selBar) { selBar.hidden = true; selBar.innerHTML = ''; }
      const wrapEl = document.querySelector('.immersion-heat-wrap');
      if (wrapEl) wrapEl._scrolledLatest = false;
      await refreshImmersionVisuals(true, { forceRender: true });
    });
    host.appendChild(btn);
  }
}

function renderSeriesChips() {
  const host = document.getElementById('chart-series-toggles');
  if (!host) return;
  const hint = host.querySelector('.hint');
  host.querySelectorAll('.series-chip').forEach(el => el.remove());
  const totals = (chartState.data && chartState.data.totals) || {};
  for (const s of CHART_SERIES) {
    const total = Number(totals[s.key] || 0);
    if (s.key === 'comic_pages' && chartState.loaded && total <= 0) continue;
    const on = chartState.enabled[s.key] !== false;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'series-chip ' + (on ? 'on' : 'off');
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    btn.dataset.key = s.key;
    const ytdHtml = chartState.loaded
      ? ` <span class="series-chip-ytd">${escHtml(s.fmt(total))}</span>`
      : '';
    btn.innerHTML = `<span class="dot" style="background:${s.color}"></span><span>${escHtml(s.label)}</span>${ytdHtml}`;
    if (total > 0) btn.title = s.fmt(total) + ' in ' + ((chartState.data && chartState.data.year) || '');
    btn.addEventListener('click', () => {
      chartState.enabled[s.key] = !chartState.enabled[s.key];
      saveSeriesPrefs();
      renderSeriesChips();
      drawImmersionChart();
    });
    host.insertBefore(btn, hint || null);
  }
}

function updateTimelineSubs(data) {
  if (!data) return;
  const t = data.totals || {};
  const bits = [];
  if (t.hours) bits.push(Number(t.hours).toLocaleString(undefined, {maximumFractionDigits: 1}) + ' h');
  if (t.characters) bits.push(Math.round(t.characters).toLocaleString() + ' chars');
  if (t.pages) bits.push(Number(t.pages).toLocaleString(undefined, {maximumFractionDigits: 0}) + ' pages');
  const titleEl = document.getElementById('home-insight-title');
  if (titleEl && data.year) titleEl.textContent = `${data.year} Activity`;
  const tzHint = document.getElementById('timeline-tz-hint');
  if (tzHint) {
    const actionHint = isCoarsePointer()
      ? 'tap a day to inspect, tap again to open logs'
      : 'click any day cell to view logs';
    tzHint.textContent = (data.timezone ? `${data.timezone} · ` : '') + actionHint;
  }
  const chartSub = document.getElementById('chart-year-sub');
  if (chartSub) {
    chartSub.textContent = data.year + ' cumulative' + (bits.length ? ' · ' + bits.join(' · ') : '');
  }
  const heatSub = document.getElementById('heat-year-sub');
  if (heatSub) {
    const activeDays = (data.days || []).filter(d => (d.logs || 0) > 0 || (d.score || 0) > 0).length;
    heatSub.textContent = data.year + ' daily' + (activeDays ? ' · ' + activeDays + ' active days' : '');
  }
}

function renderTimelineError() {
  const box = document.getElementById('timeline-error');
  if (!box) return;
  if (!chartState.error) {
    box.hidden = true;
    box.innerHTML = '';
    return;
  }
  const yearLabel = chartState.selectedYear ? ` for ${escHtml(chartState.selectedYear)}` : '';
  box.innerHTML = `
    <span>Could not load timeline${yearLabel} (${escHtml(chartState.error)}).</span>
    <button type="button" class="secondary" id="btn-timeline-retry">Retry</button>
  `;
  box.hidden = false;
  const retryBtn = document.getElementById('btn-timeline-retry');
  if (retryBtn) {
    retryBtn.addEventListener('click', async () => {
      retryBtn.disabled = true;
      retryBtn.textContent = 'Retrying…';
      chartState.error = null;
      await refreshImmersionVisuals(true);
    });
  }
}

async function ensureTimeline(force, opts) {
  const isBg = Boolean(opts && opts.background);
  const forceRender = Boolean(opts && opts.forceRender);
  if (!force && chartState.loaded && chartState.data) {
    return { data: chartState.data, changed: false, deferred: false };
  }
  try {
    const qs = chartState.selectedYear ? ('?year=' + encodeURIComponent(chartState.selectedYear)) : '';
    const r = await fetch('/api/metrics/timeline' + qs);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const nextData = await r.json();
    const digest = JSON.stringify(nextData);
    const unchanged = chartState.loaded && digest === chartState.lastDigest;
    if (unchanged && !forceRender) {
      if (chartState.error) {
        chartState.error = null;
        renderTimelineError();
      }
      return { data: chartState.data, changed: false, deferred: false };
    }
    if (isBg && isDashboardDomRebuildDeferred('visuals')) {
      chartState.pendingData = nextData;
      chartState.pendingDigest = digest;
      return { data: chartState.data, changed: false, deferred: true };
    }
    chartState.data = nextData;
    chartState.lastDigest = digest;
    chartState.pendingData = null;
    chartState.pendingDigest = null;
    chartState.selectedYear = nextData.year;
    chartState.loaded = true;
    chartState.error = null;
    renderTimelineError();
    updateTimelineSubs(chartState.data);
    renderTimelineYearSwitcher();
    renderSeriesChips();
    renderHeatMetricChips();
    renderChartAccessibleSummary(chartState.data);
    return { data: chartState.data, changed: true, deferred: false };
  } catch (e) {
    if (!isBg || !chartState.data) {
      chartState.loaded = false;
      chartState.data = null;
      chartState.lastDigest = null;
      chartState.error = (e && e.message) ? String(e.message) : 'Network error';
      renderTimelineError();
      renderChartAccessibleSummary(null);
    }
    return { data: null, changed: false, deferred: false };
  }
}

function saveHeatMetricPref() {
  try { localStorage.setItem(HEAT_METRIC_KEY, heatState.metric); } catch (e) {}
}

function renderHeatMetricChips() {
  const host = document.getElementById('heat-metric-toggles');
  if (!host) return;
  const hint = host.querySelector('.hint');
  host.querySelectorAll('.series-chip').forEach(el => el.remove());
  for (const m of HEAT_METRICS) {
    const on = heatState.metric === m.key;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'series-chip ' + (on ? 'on' : 'off');
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    btn.dataset.key = m.key;
    btn.innerHTML = `<span class="dot" style="background:${on ? '#2dd4bf' : '#313f59'}"></span>${m.label}`;
    btn.addEventListener('click', () => {
      heatState.metric = m.key;
      saveHeatMetricPref();
      renderHeatMetricChips();
      drawImmersionHeatmap();
    });
    host.insertBefore(btn, hint || null);
  }
}

function heatLevel(value, max) {
  if (!(value > 0) || !(max > 0)) return 0;
  const t = Math.sqrt(value / max);
  if (t < 0.25) return 1;
  if (t < 0.5) return 2;
  if (t < 0.75) return 3;
  return 4;
}

function heatMetricValue(row, key) {
  if (!row) return 0;
  return Number(row[key]) || 0;
}

function activeTodayDateStr() {
  if (summaryState.data && summaryState.data.today_date) return summaryState.data.today_date;
  const today = new Date();
  return new Date(Date.UTC(today.getFullYear(), today.getMonth(), today.getDate())).toISOString().slice(0, 10);
}

function renderHeatSelectedBar(ds, row) {
  const bar = document.getElementById('heat-selected-bar');
  if (!bar) return;
  if (!ds) {
    bar.hidden = true;
    bar.innerHTML = '';
    return;
  }
  const pts = row ? Number(row.score || 0) : 0;
  const mins = row ? Math.round(Number(row.hours || 0) * 60) : 0;
  const bits = [`${fmtNum(pts, 1)} pts`, `${fmtNum(mins, 0)} min`];
  if (row && Number(row.characters || 0) > 0) bits.push(`${fmtNum(row.characters, 0)} chars`);
  if (row && Number(row.pages || 0) > 0) bits.push(`${fmtNum(row.pages, 1)} pages`);
  if (row && Number(row.comic_pages || 0) > 0) bits.push(`${fmtNum(row.comic_pages, 0)} comic`);
  const logsHref = '/logs?date=' + encodeURIComponent(ds);
  bar.innerHTML = `
    <span class="heat-sel-info">
      <span class="heat-sel-date">${escHtml(ds)}</span>
      <span>· ${escHtml(bits.join(' · '))}</span>
    </span>
    <a class="heat-sel-link" href="${escHtml(logsHref)}">Open logs →</a>
  `;
  bar.hidden = false;
}

function drawImmersionHeatmap() {
  const host = document.getElementById('immersion-heat');
  const empty = document.getElementById('immersion-heat-empty');
  const tip = document.getElementById('immersion-heat-tip');
  if (!host) return;
  const fold = document.getElementById('immersion-heat-fold');
  if (fold && !fold.open) return;

  if (chartState.error) {
    if (empty) empty.classList.remove('show');
    host.innerHTML = '';
    if (tip) tip.style.display = 'none';
    return;
  }

  const data = chartState.data;
  const year = (data && data.year) || new Date().getFullYear();
  const metric = HEAT_METRICS.find(m => m.key === heatState.metric) || HEAT_METRICS[0];
  const byDate = new Map((data && data.days || []).map(d => [d.date, d]));

  const jan1 = new Date(Date.UTC(year, 0, 1));
  const dec31 = new Date(Date.UTC(year, 11, 31));
  const todayIso = activeTodayDateStr();
  const todayYear = Number(todayIso.slice(0, 4)) || new Date().getFullYear();
  const todayStr = todayYear === year
    ? todayIso
    : (todayYear < year ? '0000-00-00' : '9999-99-99');

  const startDow = jan1.getUTCDay();
  const gridStart = new Date(jan1);
  gridStart.setUTCDate(gridStart.getUTCDate() - startDow);

  const endDow = dec31.getUTCDay();
  const gridEnd = new Date(dec31);
  gridEnd.setUTCDate(gridEnd.getUTCDate() + (6 - endDow));

  const cells = [];
  for (let d = new Date(gridStart); d <= gridEnd; d.setUTCDate(d.getUTCDate() + 1)) {
    const ds = d.toISOString().slice(0, 10);
    const inYear = d.getUTCFullYear() === year;
    const future = inYear && ds > todayStr;
    const row = byDate.get(ds);
    const value = inYear && !future ? heatMetricValue(row, metric.key) : 0;
    cells.push({
      date: inYear ? ds : null,
      inYear,
      future,
      value,
      row,
      dow: d.getUTCDay(),
      month: d.getUTCMonth(),
    });
  }

  const values = cells.filter(c => c.inYear && !c.future && c.value > 0).map(c => c.value);
  const max = values.length ? Math.max(...values) : 0;
  const hasAny = max > 0;

  if (!hasAny) {
    if (empty) empty.classList.add('show');
    host.innerHTML = '';
    if (tip) tip.style.display = 'none';
    return;
  }
  if (empty) empty.classList.remove('show');

  const weeks = [];
  for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7));

  const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const monthLabels = [];
  let lastMonth = -1;
  weeks.forEach((week, wi) => {
    for (const c of week) {
      if (!c.inYear || c.date == null) continue;
      if (c.month !== lastMonth) {
        monthLabels.push({ month: c.month, weekIndex: wi });
        lastMonth = c.month;
      }
      break;
    }
  });

  const dowLabels = ['Sun', '', 'Tue', '', 'Thu', '', 'Sat'];
  const wrapEl = host.closest('.immersion-heat-wrap');
  const avail = wrapEl ? Math.max(240, wrapEl.clientWidth - 36) : 720;
  const ideal = Math.floor(avail / Math.max(weeks.length, 1)) - 3;
  const cellPx = Math.max(9, Math.min(13, ideal));
  const gapPx = cellPx <= 10 ? 2 : 3;
  const weekW = cellPx + gapPx;
  host.style.setProperty('--heat-cell', cellPx + 'px');
  host.style.setProperty('--heat-gap', gapPx + 'px');

  const monthsHtml = monthLabels.map(m => {
    const left = m.weekIndex * weekW;
    return `<span style="left:${left}px">${months[m.month]}</span>`;
  }).join('');

  const weeksHtml = weeks.map(week => {
    const cellsHtml = week.map(c => {
      if (!c.inYear) {
        return `<span class="heat-cell future" aria-hidden="true"></span>`;
      }
      if (c.future) {
        return `<span class="heat-cell future" title="${c.date}" aria-hidden="true"></span>`;
      }
      const level = heatLevel(c.value, max);
      const title = c.date + (c.value > 0 ? ': ' + metric.fmt(c.value) : ': none') + ' — click to view logs';
      return `<button type="button" class="heat-cell l${level}" data-date="${c.date}" data-value="${c.value}" tabindex="-1" title="${title}" aria-label="${title}"></button>`;
    }).join('');
    return `<div class="heat-week">${cellsHtml}</div>`;
  }).join('');

  const dowsHtml = dowLabels.map(l =>
    l ? `<span>${l}</span>` : `<span class="blank">·</span>`
  ).join('');

  host.innerHTML = `
    <div class="heat-dows">${dowsHtml}</div>
    <div class="heat-main">
      <div class="heat-months">${monthsHtml}</div>
      <div class="heat-weeks">${weeksHtml}</div>
    </div>
  `;

  if (wrapEl && wrapEl.scrollWidth > wrapEl.clientWidth + 4 && !wrapEl._scrolledLatest) {
    wrapEl.scrollLeft = wrapEl.scrollWidth;
    wrapEl._scrolledLatest = true;
  }

  const dayCells = Array.from(host.querySelectorAll('.heat-cell[data-date]'));
  const setActiveHeatCell = (targetEl, shouldFocus) => {
    if (!targetEl) return;
    dayCells.forEach(c => c.setAttribute('tabindex', c === targetEl ? '0' : '-1'));
    heatState.activeDate = targetEl.dataset.date || null;
    if (shouldFocus) targetEl.focus();
  };
  if (dayCells.length) {
    const initialCell = (heatState.activeDate && dayCells.find(c => c.dataset.date === heatState.activeDate))
      || dayCells[dayCells.length - 1];
    setActiveHeatCell(initialCell, false);
  }
  if (!host._rovingBound) {
    host._rovingBound = true;
    host.addEventListener('mouseenter', () => { pollGuardState.heatHovered = true; });
    host.addEventListener('mouseleave', () => {
      pollGuardState.heatHovered = false;
      setTimeout(flushDeferredDashboardUpdates, 0);
    });
    host.addEventListener('focusout', () => {
      setTimeout(flushDeferredDashboardUpdates, 0);
    });
    host.addEventListener('keydown', (ev) => {
      heatState.lastPointerType = '';
      const target = ev.target && ev.target.closest ? ev.target.closest('.heat-cell[data-date]') : null;
      if (!target) return;
      const all = Array.from(host.querySelectorAll('.heat-cell[data-date]'));
      const idx = all.indexOf(target);
      if (idx < 0) return;
      let nextIdx = -1;
      if (ev.key === 'ArrowDown') nextIdx = Math.min(all.length - 1, idx + 1);
      else if (ev.key === 'ArrowUp') nextIdx = Math.max(0, idx - 1);
      else if (ev.key === 'ArrowRight') nextIdx = Math.min(all.length - 1, idx + 7);
      else if (ev.key === 'ArrowLeft') nextIdx = Math.max(0, idx - 7);
      else if (ev.key === 'Home') nextIdx = 0;
      else if (ev.key === 'End') nextIdx = all.length - 1;
      else return;
      ev.preventDefault();
      all.forEach((c, i) => c.setAttribute('tabindex', i === nextIdx ? '0' : '-1'));
      const nextEl = all[nextIdx];
      if (nextEl) {
        heatState.activeDate = nextEl.dataset.date || null;
        nextEl.focus();
      }
    });
  }

  if (heatState.selectedDate) {
    const selCell = dayCells.find(c => c.dataset.date === heatState.selectedDate);
    if (selCell) {
      selCell.classList.add('is-selected');
      renderHeatSelectedBar(heatState.selectedDate, byDate.get(heatState.selectedDate));
    } else {
      heatState.selectedDate = null;
      renderHeatSelectedBar(null, null);
    }
  }

  dayCells.forEach(el => {
    const showTip = () => {
      if (!tip) return;
      const ds = el.dataset.date;
      const row = byDate.get(ds);
      const bits = [];
      if (row) {
        if (row.score) bits.push(`Score: ${Number(row.score).toLocaleString(undefined, {maximumFractionDigits: 2})}`);
        if (row.hours) bits.push(`Listening: ${Number(row.hours).toLocaleString(undefined, {maximumFractionDigits: 1})} h`);
        if (row.characters) bits.push(`Chars: ${Math.round(row.characters).toLocaleString()}`);
        if (row.pages) bits.push(`Pages: ${Number(row.pages).toLocaleString(undefined, {maximumFractionDigits: 1})}`);
        if (row.comic_pages) bits.push(`Comic: ${Number(row.comic_pages).toLocaleString(undefined, {maximumFractionDigits: 1})}`);
        if (row.logs) bits.push(`Logs: ${row.logs}`);
      }
      const body = bits.length
        ? bits.map(b => `<div class="row">${b}</div>`).join('')
        : `<div class="row">No immersion</div>`;
      const actionLine = isCoarsePointer() ? 'Tap again to open logs →' : 'Click to open logs →';
      tip.innerHTML = `<strong>${escHtml(ds)}</strong>${body}<div class="row" style="opacity:0.75;margin-top:2px">${actionLine}</div>`;
      tip.style.display = 'block';
      const wrap = host.closest('.immersion-heat-wrap') || host;
      const wr = wrap.getBoundingClientRect();
      const er = el.getBoundingClientRect();
      const tipW = tip.offsetWidth || 160;
      const tipH = tip.offsetHeight || 60;
      let left = er.left - wr.left + wrap.scrollLeft + er.width / 2 - tipW / 2;
      let top = er.top - wr.top - tipH - 8;
      if (left < wrap.scrollLeft + 4) left = wrap.scrollLeft + 4;
      if (left + tipW > wrap.scrollLeft + wr.width - 4) left = wrap.scrollLeft + wr.width - tipW - 4;
      if (top < 4) top = er.top - wr.top + er.height + 8;
      tip.style.left = left + 'px';
      tip.style.top = top + 'px';
    };
    const hideTip = () => {
      if (tip) tip.style.display = 'none';
      setTimeout(flushDeferredDashboardUpdates, 0);
    };
    el.addEventListener('pointerdown', (ev) => {
      heatState.lastPointerType = ev && ev.pointerType ? String(ev.pointerType) : '';
    });
    el.addEventListener('mouseenter', () => {
      if (!isCoarsePointer()) showTip();
    });
    el.addEventListener('focus', () => {
      setActiveHeatCell(el, false);
      if (!isCoarsePointer()) showTip();
    });
    el.addEventListener('click', (ev) => {
      const ds = el.dataset.date;
      if (!ds) return;
      const isKeyboard = ev && ev.detail === 0;
      const isTouch = !isKeyboard && (isCoarsePointer() || heatState.lastPointerType === 'touch');
      if (isTouch && heatState.selectedDate !== ds) {
        heatState.selectedDate = ds;
        dayCells.forEach(c => c.classList.toggle('is-selected', c === el));
        setActiveHeatCell(el, false);
        renderHeatSelectedBar(ds, byDate.get(ds));
        if (tip) tip.style.display = 'none';
        return;
      }
      window.location.href = '/logs?date=' + encodeURIComponent(ds);
    });
    el.addEventListener('mouseleave', hideTip);
    el.addEventListener('blur', hideTip);
  });
}

function buildYearAxis(year, sparseDays) {
  const start = new Date(Date.UTC(year, 0, 1));
  const yearEnd = new Date(Date.UTC(year, 11, 31));
  const todayIso = activeTodayDateStr();
  const todayYear = Number(todayIso.slice(0, 4)) || new Date().getFullYear();
  let end = yearEnd;
  if (year === todayYear) {
    const parts = todayIso.split('-').map(Number);
    const todayUtc = new Date(Date.UTC(parts[0], (parts[1] || 1) - 1, parts[2] || 1));
    end = todayUtc < yearEnd ? todayUtc : yearEnd;
  } else if (year > todayYear) {
    end = start;
  }
  const dates = [];
  for (let d = new Date(start); d <= end; d.setUTCDate(d.getUTCDate() + 1)) {
    dates.push(d.toISOString().slice(0, 10));
  }
  if (!dates.length) dates.push(start.toISOString().slice(0, 10));

  const byDate = new Map((sparseDays || []).map(x => [x.date, x]));
  const daily = { hours: [], characters: [], pages: [], comic_pages: [] };
  for (const ds of dates) {
    const row = byDate.get(ds);
    daily.hours.push(row ? Number(row.hours) || 0 : 0);
    daily.characters.push(row ? Number(row.characters) || 0 : 0);
    daily.pages.push(row ? Number(row.pages) || 0 : 0);
    daily.comic_pages.push(row ? Number(row.comic_pages) || 0 : 0);
  }
  const cum = {};
  for (const k of Object.keys(daily)) {
    let run = 0;
    cum[k] = daily[k].map(v => { run += v; return run; });
  }
  return { dates, cum, daily };
}

function renderChartAccessibleSummary(data) {
  const host = document.getElementById('chart-accessible-table');
  if (!host) return;
  if (chartState.error) {
    host.innerHTML = '<div class="dash-empty-note">Timeline unavailable.</div>';
    return;
  }
  const days = (data && Array.isArray(data.days)) ? data.days : [];
  const year = (data && data.year) || new Date().getFullYear();
  if (!days.length) {
    host.innerHTML = `<div class="dash-empty-note">No logs recorded in ${escHtml(year)}.</div>`;
    return;
  }
  const monthNames = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const byMonth = new Map();
  for (const row of days) {
    const ds = String(row.date || '');
    if (ds.length < 7) continue;
    const ym = ds.slice(0, 7);
    let slot = byMonth.get(ym);
    if (!slot) {
      slot = { ym, hours: 0, characters: 0, pages: 0, comic_pages: 0, score: 0, logs: 0 };
      byMonth.set(ym, slot);
    }
    slot.hours += Number(row.hours || 0);
    slot.characters += Number(row.characters || 0);
    slot.pages += Number(row.pages || 0);
    slot.comic_pages += Number(row.comic_pages || 0);
    slot.score += Number(row.score || 0);
    slot.logs += Number(row.logs || 0);
  }
  const ordered = Array.from(byMonth.values()).sort((a, b) => a.ym.localeCompare(b.ym));
  const totals = (data && data.totals) || {};
  const totalLogs = ordered.reduce((acc, m) => acc + m.logs, 0);
  const totalScore = ordered.reduce((acc, m) => acc + m.score, 0);
  const showComic = Number(totals.comic_pages || 0) > 0 || ordered.some(m => m.comic_pages > 0);

  const rowsHtml = ordered.map(m => {
    const mIdx = parseInt(m.ym.slice(5, 7), 10) - 1;
    const mYear = parseInt(m.ym.slice(0, 4), 10) || year;
    const lastDay = new Date(Date.UTC(mYear, mIdx + 1, 0)).getUTCDate();
    const dFrom = `${m.ym}-01`;
    const dTo = `${m.ym}-${String(lastDay).padStart(2, '0')}`;
    const href = `/logs?date_from=${encodeURIComponent(dFrom)}&date_to=${encodeURIComponent(dTo)}`;
    const mLabel = `${monthNames[mIdx] || m.ym.slice(5)} ${mYear}`;
    return `
      <tr>
        <td><a href="${escHtml(href)}">${escHtml(mLabel)}</a></td>
        <td>${escHtml(fmtNum(m.hours, 1))} h</td>
        <td>${escHtml(fmtNum(m.characters, 0))}</td>
        <td>${escHtml(fmtNum(m.pages, 1))}</td>
        ${showComic ? `<td>${escHtml(fmtNum(m.comic_pages, 0))}</td>` : ''}
        <td>${escHtml(fmtNum(m.score, 1))}</td>
        <td>${escHtml(fmtNum(m.logs, 0))}</td>
      </tr>
    `;
  }).join('');

  const ytdHref = `/logs?date_from=${encodeURIComponent(year + '-01-01')}&date_to=${encodeURIComponent(year + '-12-31')}`;
  host.innerHTML = `
    <table class="chart-data-table" aria-label="Monthly and year-to-date immersion totals for ${escHtml(year)}">
      <thead>
        <tr>
          <th scope="col">Month</th>
          <th scope="col">Listening</th>
          <th scope="col">Characters</th>
          <th scope="col">Pages</th>
          ${showComic ? '<th scope="col">Comic</th>' : ''}
          <th scope="col">Score</th>
          <th scope="col">Logs</th>
        </tr>
      </thead>
      <tbody>${rowsHtml}</tbody>
      <tfoot>
        <tr>
          <td><a href="${escHtml(ytdHref)}">YTD Total</a></td>
          <td>${escHtml(fmtNum(totals.hours || 0, 1))} h</td>
          <td>${escHtml(fmtNum(totals.characters || 0, 0))}</td>
          <td>${escHtml(fmtNum(totals.pages || 0, 1))}</td>
          ${showComic ? `<td>${escHtml(fmtNum(totals.comic_pages || 0, 0))}</td>` : ''}
          <td>${escHtml(fmtNum(totals.score != null ? totals.score : totalScore, 1))}</td>
          <td>${escHtml(fmtNum(totalLogs, 0))}</td>
        </tr>
      </tfoot>
    </table>
  `;
}

function drawImmersionChart() {
  const canvas = document.getElementById('immersion-canvas');
  const empty = document.getElementById('immersion-chart-empty');
  const tip = document.getElementById('immersion-chart-tip');
  if (!canvas) return;
  const fold = document.getElementById('immersion-chart-fold');
  if (fold && !fold.open) return;

  if (chartState.error) {
    if (empty) empty.classList.remove('show');
    canvas._plot = null;
    if (tip) tip.style.display = 'none';
    const ctx = canvas.getContext('2d');
    if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
    return;
  }

  const data = chartState.data;
  const year = (data && data.year) || new Date().getFullYear();
  const { dates, cum } = buildYearAxis(year, (data && data.days) || []);
  const active = CHART_SERIES.filter(s => chartState.enabled[s.key] !== false);
  const hasAny = active.some(s => (cum[s.key] || []).some(v => v > 0));

  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.parentElement.getBoundingClientRect();
  const W = Math.max(280, rect.width);
  const H = Math.max(200, rect.height);
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  canvas.style.width = W + 'px';
  canvas.style.height = H + 'px';
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);
  ctx.fillStyle = '#141a26';
  ctx.fillRect(0, 0, W, H);

  if (!hasAny) {
    if (empty) empty.classList.add('show');
    canvas._plot = null;
    if (tip) tip.style.display = 'none';
    return;
  }
  if (empty) empty.classList.remove('show');

  const pad = { t: 14, r: 16, b: 32, l: 44 };
  const plotW = W - pad.l - pad.r;
  const plotH = H - pad.t - pad.b;

  const seriesDrawn = active.map(s => {
    const vals = cum[s.key] || dates.map(() => 0);
    const max = Math.max(...vals, 0);
    return { ...s, vals, max };
  }).filter(s => s.max > 0);

  const xAt = (i) => pad.l + (i / Math.max(dates.length - 1, 1)) * plotW;
  const yAt = (v, max) => pad.t + plotH - (max > 0 ? (v / max) * plotH : 0);

  ctx.strokeStyle = 'rgba(148, 163, 184, 0.16)';
  ctx.lineWidth = 1;
  ctx.font = '600 10px IBM Plex Mono, monospace';
  ctx.fillStyle = '#a0b2cb';
  ctx.textAlign = 'right';
  for (let g = 0; g <= 4; g++) {
    const y = pad.t + plotH - (plotH / 4) * g;
    ctx.beginPath();
    ctx.moveTo(pad.l, y);
    ctx.lineTo(pad.l + plotW, y);
    ctx.stroke();
    ctx.fillText((g * 25) + '%', pad.l - 6, y + 3);
  }

  ctx.textAlign = 'center';
  const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  let lastMonth = '';
  let lastLabelX = -999;
  const minLabelGap = W < 440 ? 44 : 34;
  dates.forEach((d, i) => {
    const m = d.slice(5, 7);
    if (m === lastMonth && i !== dates.length - 1) return;
    if (d.slice(8, 10) !== '01' && i !== 0 && i !== dates.length - 1) return;
    const tx = xAt(i);
    if (tx - lastLabelX < minLabelGap && i !== 0) return;
    lastMonth = m;
    lastLabelX = tx;
    ctx.fillText(months[parseInt(m, 10) - 1] || d.slice(5), tx, H - 10);
  });

  ctx.strokeStyle = '#313f59';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(pad.l, pad.t);
  ctx.lineTo(pad.l, pad.t + plotH);
  ctx.lineTo(pad.l + plotW, pad.t + plotH);
  ctx.stroke();

  seriesDrawn.forEach((s) => {
    ctx.strokeStyle = s.color;
    ctx.lineWidth = 2.2;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.globalAlpha = 0.92;
    ctx.beginPath();
    s.vals.forEach((v, i) => {
      const x = xAt(i), y = yAt(v, s.max);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
    const last = s.vals[s.vals.length - 1] || 0;
    const x = xAt(s.vals.length - 1);
    const y = yAt(last, s.max);
    ctx.globalAlpha = 1;
    ctx.fillStyle = s.color;
    ctx.beginPath();
    ctx.arc(x, y, 3.5, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.globalAlpha = 1;

  canvas._plot = { pad, plotW, plotH, dates, seriesDrawn, W, H, xAt, yAt };
  renderChartAccessibleSummary(data);
}

function chartHitAtClientX(canvas, clientX) {
  const plot = canvas && canvas._plot;
  if (!plot || !plot.seriesDrawn.length) return null;
  const rect = canvas.getBoundingClientRect();
  const x = clientX - rect.left;
  const { pad, plotW, dates } = plot;
  if (x < pad.l || x > pad.l + plotW) return null;
  const t = (x - pad.l) / Math.max(plotW, 1);
  const i = Math.round(t * Math.max(dates.length - 1, 1));
  const idx = Math.max(0, Math.min(dates.length - 1, i));
  return { idx, date: dates[idx], x, rect, plot };
}

function bindImmersionChartHover() {
  const canvas = document.getElementById('immersion-canvas');
  const tip = document.getElementById('immersion-chart-tip');
  if (!canvas || !tip || canvas._bound) return;
  canvas._bound = true;
  function showAt(clientX, clientY) {
    const hit = chartHitAtClientX(canvas, clientX);
    if (!hit) { tip.style.display = 'none'; return null; }
    const { idx, date: d, x, rect, plot } = hit;
    const { seriesDrawn, xAt } = plot;
    pollGuardState.chartHovered = true;
    const rows = seriesDrawn.map(s => {
      const v = s.vals[idx] || 0;
      return `<div class="row"><span class="dot" style="background:${s.color}"></span>${escHtml(s.label)}: ${escHtml(s.fmt(v))}</div>`;
    }).join('');
    const actionLine = isCoarsePointer() ? 'Tap again to open logs →' : 'Click to open logs →';
    tip.innerHTML = `<strong>${escHtml(d)}</strong>${rows}<div class="row" style="opacity:0.75;margin-top:2px">${actionLine}</div>`;
    tip.style.display = 'block';
    const tipW = tip.offsetWidth || 160;
    const tipH = tip.offsetHeight || 60;
    let left = x + 12;
    let top = (clientY - rect.top) - tipH - 8;
    if (left + tipW > rect.width - 4) left = Math.max(4, x - tipW - 12);
    if (top < 4) top = Math.min(rect.height - tipH - 4, (clientY - rect.top) + 14);
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';

    drawImmersionChart();
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const gx = xAt(idx);
    ctx.strokeStyle = 'rgba(238, 242, 247, 0.35)';
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(gx, plot.pad.t);
    ctx.lineTo(gx, plot.pad.t + plot.plotH);
    ctx.stroke();
    ctx.setLineDash([]);
    return d;
  }
  function clearTip() {
    tip.style.display = 'none';
    pollGuardState.chartHovered = false;
    canvas._lastTapDate = null;
    drawImmersionChart();
    setTimeout(flushDeferredDashboardUpdates, 0);
  }
  canvas.addEventListener('mousemove', (ev) => showAt(ev.clientX, ev.clientY));
  canvas.addEventListener('pointerdown', (ev) => {
    canvas._lastPointerType = ev && ev.pointerType ? String(ev.pointerType) : '';
    if (ev.pointerType !== 'mouse') showAt(ev.clientX, ev.clientY);
  });
  canvas.addEventListener('pointermove', (ev) => {
    if (ev.pointerType !== 'mouse' && ev.buttons > 0) showAt(ev.clientX, ev.clientY);
  });
  canvas.addEventListener('click', (ev) => {
    const hit = chartHitAtClientX(canvas, ev.clientX);
    if (!hit || !hit.date) return;
    const isTouch = isCoarsePointer() || canvas._lastPointerType === 'touch';
    if (isTouch && canvas._lastTapDate !== hit.date) {
      canvas._lastTapDate = hit.date;
      showAt(ev.clientX, ev.clientY);
      return;
    }
    window.location.href = '/logs?date=' + encodeURIComponent(hit.date);
  });
  canvas.addEventListener('mouseleave', clearTip);
  document.addEventListener('pointerdown', (ev) => {
    if (ev.target !== canvas && tip.style.display === 'block') clearTip();
  });
}

async function refreshImmersionVisuals(force, opts) {
  const chartFold = document.getElementById('immersion-chart-fold');
  const heatFold = document.getElementById('immersion-heat-fold');
  const needData = (chartFold && chartFold.open) || (heatFold && heatFold.open);
  if (!needData && !force) return false;
  const res = await ensureTimeline(!!force, opts);
  if (!res || res.deferred) return 'deferred';
  if (!res.changed && !(opts && opts.forceRender)) return false;
  if (!chartFold || chartFold.open) drawImmersionChart();
  if (!heatFold || heatFold.open) drawImmersionHeatmap();
  return true;
}

loadChartPrefs();
loadMixPrefs();
syncMixChipButtons();
bindGoalsAndMixUI();
renderSeriesChips();
renderHeatMetricChips();
bindImmersionChartHover();
document.addEventListener('focusout', () => {
  setTimeout(flushDeferredDashboardUpdates, 0);
});
refreshMetrics();
refreshDashboardSummary().then(() => refreshImmersionVisuals(true, { forceRender: true }));
setInterval(() => {
  if (!document.hidden) {
    refreshMetrics({ background: true });
    refreshDashboardSummary({ background: true });
    refreshImmersionVisuals(true, { background: true });
  }
}, 30000);
window.addEventListener('resize', () => {
  if (chartState.data) {
    drawImmersionChart();
    drawImmersionHeatmap();
  }
});
"""

    body = body_html + "<script>\n" + home_js + "\n</script>"
    return _shell("Immersion Tracker", body, active="home", extra_css=home_css)


def queue_page() -> str:
    """Unified Inbox: media queue + GSM + Hoshi reading + recent."""
    urls = _tool_urls()
    body = f"""
<main id="main" class="page page-wide page-inbox" tabindex="-1">
  <div class="mast">
    <h1>Inbox</h1>
    <div class="meta">
      <span class="count-badge zero" id="q-count">0</span>
      <span id="q-sub">loading…</span>
      · Media · GSM · ABS · Reading → Tadoku
    </div>
    <div class="inbox-sync-bar" role="group" aria-label="Sync sources">
      <button type="button" class="secondary" id="btn-mokuro-sync" onclick="pollMokuro()"
        title="Fetch Mokuro Reader progress from Drive now">Sync Mokuro</button>
      <button type="button" class="secondary" id="btn-poll"
        title="Fetch Hoshi Reader progress from Drive now">Sync Hoshi</button>
      <button type="button" class="secondary" id="gsm-refresh-btn"
        title="Reload GameSentenceMiner pending characters">Sync GSM</button>
      <button type="button" class="secondary" id="abs-refresh-btn"
        title="Reload Audiobookshelf pending minutes">Sync ABS</button>
    </div>
  </div>
  <details class="help-fold inbox-how">
    <summary>How this page works</summary>
    <div class="help-body">
      <p class="inbox-lede" style="margin:0">
        <b>1.</b> Approve or skip media ·
        <b>2.</b> Submit ready ·
        <b>3.</b> Log GSM / ABS / Reading gaps.
        Mode is the dropdown on each row.
        Auto waits until a manga volume with a known page count is finished.
        Approve sends the current pages now.
      </p>
    </div>
  </details>
  <div class="inbox-split">
    <div class="inbox-split-main">
      {_queue_chrome(urls, mode="page")}
    </div>
    <aside class="inbox-split-side" aria-label="Source feeds">
      {_gsm_fold_html(default_open=False)}
      {_abs_fold_html(default_open=False)}
      {reading_fold_html(default_open=False)}
    </aside>
  </div>
  <div class="inbox-recent-full">
    {_recent_logs_fold_html(default_open=False)}
  </div>
</main>
<script>
{QUEUE_JS}
{READING_JS}
loadSettings();
loadQueue();
loadRecentLogs();
bindGsmPanel();
if (typeof bindAbsPanel === 'function') bindAbsPanel();
if (typeof bindReadingPanel === 'function') bindReadingPanel();
setInterval(() => {{
  if (document.hidden) return;
  loadQueue({{ background: true }});
  loadRecentLogs({{ background: true }});
  if (typeof loadGsmPanel === 'function') loadGsmPanel({{ background: true }});
  if (typeof loadAbsPanel === 'function') loadAbsPanel({{ background: true }});
  if (typeof loadReading === 'function') loadReading({{ background: true }});
}}, 15000);
</script>
"""
    return _shell(
        "Inbox · Immersion Tracker",
        body,
        active="queue",
        extra_css=READING_CSS,
    )


def logs_page() -> str:
    """Full logs browser: sort, filter, edit."""
    return _logs_page_html()


def reading_page() -> str:
    """Hoshi reading buckets: pending chars per book, session fragments, submit."""
    return _reading_page_html()


def progress_page() -> str:
    """Per-work progress: list/grid, category filters, Tadoku pull, jiten cache."""
    urls = _tool_urls()
    return _progress_page_html(contest_url=urls["tadoku_club"])


def catalog_page() -> str:
    urls = _tool_urls()
    sheets_link = ""
    if urls["sheets"]:
        sheets_link = (
            f' · <a href="{escape(urls["sheets"])}" target="_blank" rel="noopener">'
            f"Sheets · Catalog ↗</a>"
        )
    body = f"""
<main id="main" class="page page-wide page-catalog" tabindex="-1">
  <div class="mast">
    <h1>Catalog &amp; aliases</h1>
    <div class="meta">Series keys · Japanese display titles · Tadoku mode overrides{sheets_link}</div>
  </div>

  <div class="card-form">
    <div class="catalog-list-head">
      <div>
        <h2 class="card-h" style="margin:0">Catalog rows</h2>
        <p class="field-hint" style="margin:0.25rem 0 0">
          <b>Save</b> updates SQLite + Sheets. <b>Relink</b> also rewrites unsent past logs.
        </p>
      </div>
      <div class="catalog-filter-wrap">
        <label for="cat_filter">Filter</label>
        <input id="cat_filter" type="search" placeholder="Search key, title, alias…" oninput="filterCatalog()" autocomplete="off"/>
      </div>
    </div>
    <div id="msg" class="form-msg" role="status" aria-live="polite"></div>
    <div id="list"></div>
  </div>

  <details class="help-fold" id="cat-link-fold">
    <summary>Link a Plex / Jellyfin title → series</summary>
    <div class="help-body">
      <div class="card-form" style="border:0;margin:0;padding:0;background:transparent">
        <div class="row">
          <div>
            <label for="lk_key">series_key</label>
            <input id="lk_key" placeholder="anime:konosuba" autocomplete="off"/>
          </div>
          <div>
            <label for="lk_title">Display title</label>
            <input id="lk_title" placeholder="この素晴らしい世界に祝福を" autocomplete="off"/>
          </div>
        </div>
        <div class="row">
          <div>
            <label for="lk_type">Content type</label>
            <select id="lk_type">
              <option value="anime">anime</option>
              <option value="show">show</option>
              <option value="movie">movie</option>
              <option value="youtube">youtube</option>
              <option value="book">book</option>
              <option value="audiobook">audiobook</option>
              <option value="manga">manga</option>
              <option value="visual_novel">visual_novel</option>
              <option value="game">game</option>
              <option value="podcast">podcast</option>
              <option value="study">study</option>
            </select>
          </div>
          <div>
            <label for="lk_tadoku">Tadoku mode (override)</label>
            <select id="lk_tadoku">
              <option value="">— inherit type default —</option>
              <option value="auto">auto — submit without approve</option>
              <option value="pending">pending — approve first</option>
              <option value="never">never — skip Tadoku</option>
            </select>
          </div>
        </div>
        <div class="row">
          <div>
            <label for="lk_alias">Source title alias</label>
            <input id="lk_alias" placeholder="Exact show name from Plex / Jellyfin" autocomplete="off"/>
          </div>
          <div>
            <label for="lk_aliases">Extra aliases <span class="faint">(optional, pipe-separated)</span></label>
            <input id="lk_aliases" placeholder="KonoSuba | このすば" autocomplete="off"/>
          </div>
        </div>
        <div class="form-actions">
          <label class="check-label">
            <input type="checkbox" id="lk_relink" checked/>
            Relink matching past logs (title, series_key, tadoku mode)
          </label>
          <div class="btn-row">
            <button type="button" class="primary process" id="btn-link-alias" onclick="linkAlias(this)">Save link</button>
            <button type="button" class="secondary" onclick="clearLinkForm()">Clear</button>
          </div>
        </div>
      </div>
    </div>
  </details>

  <div class="card-form">
    <h2 class="card-h">Jellyfin · Japanese libraries</h2>
    <label class="check-label" for="jf_auto_japanese">
      <input type="checkbox" id="jf_auto_japanese" onchange="saveJellyfinPreference()"/>
      Automatically submit new watches from Japanese libraries to Tadoku
    </label>
    <p class="field-hint">Applies to Anime and JPDrama libraries. Per-series Tadoku overrides above take precedence; existing logs stay unchanged.</p>
    <div id="jf_pref_msg" class="form-msg" role="status" aria-live="polite"></div>
  </div>

  <details class="help-fold">
    <summary>How aliases &amp; relinking work</summary>
    <div class="help-body">
      <ol class="how-steps">
        <li><b>Plex / Jellyfin</b> send the library show title (often English).</li>
        <li>Add that exact title in <b>aliases</b> to map it to your <b>series_key</b>.</li>
        <li>Logs use your <b>display title</b> (e.g. JP name) in Inbox, Sheets, and Tadoku.</li>
        <li><b>Relink</b> updates matching unsent past logs without reopening pushed or skipped entries.</li>
      </ol>
    </div>
  </details>
</main>
<script>
const CAT_TYPES=['anime','show','movie','youtube','book','audiobook','manga','visual_novel','game','podcast','study'];
const CAT_UNITS=['','minutes','minutes_high_density','pages','two_column_pages','comic_pages','characters','sentences'];
let _catalogCache = [];
let _catalogLoadError = '';
let _catSort = {{ key: 'series_key', dir: 'asc' }};
function escapeHtml(s){{return typeof window.litEsc==='function'?window.litEsc(s):String(s??'');}}
function msg(t, kind){{
  const el=document.getElementById('msg');
  if(!el) return;
  el.textContent=t||'';
  el.className='form-msg'+(kind?(' '+kind):'');
  if(kind==='err'){{
    el.setAttribute('role','alert');
    el.setAttribute('aria-live','assertive');
  }}else{{
    el.setAttribute('role','status');
    el.setAttribute('aria-live','polite');
  }}
}}
async function readApiError(r, fallback){{
  let detail='';
  try{{
    const txt=typeof r.text==='function'?await r.text():'';
    if(txt){{
      try{{
        const j=JSON.parse(txt);
        if(j&&typeof j.detail==='string') detail=j.detail;
        else if(j&&j.detail!=null) detail=JSON.stringify(j.detail);
        else detail=txt;
      }}catch(_){{ detail=txt; }}
    }}else if(typeof r.json==='function'){{
      const j=await r.json();
      if(j&&typeof j.detail==='string') detail=j.detail;
      else if(j&&j.detail!=null) detail=JSON.stringify(j.detail);
    }}
  }}catch(_){{}}
  return detail||(fallback+` (HTTP ${{r.status}})`);
}}
function setJfPrefMsg(t, kind){{
  const el=document.getElementById('jf_pref_msg');
  if(!el) return;
  el.textContent=t||'';
  el.className='form-msg'+(kind?(' '+kind):'');
  if(kind==='err'){{
    el.setAttribute('role','alert');
    el.setAttribute('aria-live','assertive');
  }}else{{
    el.setAttribute('role','status');
    el.setAttribute('aria-live','polite');
  }}
}}
async function loadJellyfinPreference(opts){{
  const box=document.getElementById('jf_auto_japanese');
  if(!box) return false;
  try{{
    const r=await fetch('/api/jellyfin/preferences');
    if(!r.ok) throw new Error();
    box.checked=Boolean((await r.json()).auto_japanese);
    box.disabled=false;
    if(!(opts&&opts.preserveMessage)) setJfPrefMsg('');
    return true;
  }}catch(e){{
    box.disabled=true;
    setJfPrefMsg('Could not load Jellyfin setting. Refresh to try again.','err');
    return false;
  }}
}}
async function saveJellyfinPreference(){{
  const box=document.getElementById('jf_auto_japanese');
  if(!box) return;
  box.disabled=true;
  let canEnable=true;
  try{{
    const r=await fetch('/api/jellyfin/preferences',{{
      method:'PATCH',headers:{{'Content-Type':'application/json'}},
      body:JSON.stringify({{auto_japanese:box.checked}})
    }});
    if(!r.ok) throw new Error();
    setJfPrefMsg('Jellyfin setting saved for future watches.','ok');
  }}catch(e){{
    setJfPrefMsg('Could not save Jellyfin setting. Please try again.','err');
    canEnable=await loadJellyfinPreference({{preserveMessage:true}});
  }}finally{{
    box.disabled=!canEnable;
  }}
}}
function tadokuSelect(key, selected, title){{
  const opts=[
    ['','inherit'],
    ['auto','auto'],
    ['pending','pending'],
    ['never','never'],
  ];
  const sel=selected||'';
  const lbl=escapeHtml(title||key||'row');
  return `<select data-k="${{escapeHtml(key)}}" data-f="tadoku_override" aria-label="Tadoku mode for ${{lbl}}">`+
    opts.map(([v,l])=>`<option value="${{v}}"${{v===sel?' selected':''}}>${{l}}</option>`).join('')+
    `</select>`;
}}
function typeSelect(key, selected, title){{
  const sel=selected||'anime';
  const lbl=escapeHtml(title||key||'row');
  return `<select data-k="${{escapeHtml(key)}}" data-f="content_type" aria-label="Content type for ${{lbl}}">`+
    CAT_TYPES.map(v=>`<option value="${{v}}"${{v===sel?' selected':''}}>${{v}}</option>`).join('')+
    `</select>`;
}}
function unitSelect(key, selected, title){{
  const sel=selected||'';
  const lbl=escapeHtml(title||key||'row');
  return `<select data-k="${{escapeHtml(key)}}" data-f="default_unit" aria-label="Default unit for ${{lbl}}">`+
    CAT_UNITS.map(v=>`<option value="${{v}}"${{v===sel?' selected':''}}>${{v||'— default —'}}</option>`).join('')+
    `</select>`;
}}
function filteredRows(data){{
  const filterEl=document.getElementById('cat_filter');
  const q=(filterEl&&filterEl.value||'').trim().toLowerCase();
  let rows=q?data.filter(c=>{{
    const blob=[c.series_key,c.display_title,c.content_type,c.aliases,c.tadoku_override,c.notes,c.default_unit].join(' ').toLowerCase();
    return blob.includes(q);
  }}):data.slice();
  const k=_catSort.key, dir=_catSort.dir==='asc'?1:-1;
  rows.sort((a,b)=>{{
    const va=(a[k]==null?'':String(a[k])).toLowerCase();
    const vb=(b[k]==null?'':String(b[k])).toLowerCase();
    const c=va.localeCompare(vb);
    return c===0?String(a.series_key).localeCompare(String(b.series_key)):c*dir;
  }});
  return rows;
}}
function sortInd(key){{
  if(_catSort.key!==key) return '';
  return `<span class="sort-ind">${{_catSort.dir==='asc'?'▲':'▼'}}</span>`;
}}
function thSort(key, label){{
  const isSorted=_catSort.key===key;
  const on=isSorted?' sorted':'';
  const ariaSort=isSorted?(_catSort.dir==='asc'?'ascending':'descending'):'none';
  return `<th data-sort="${{key}}" class="${{on.trim()}}" aria-sort="${{ariaSort}}"><button type="button" class="th-sort-btn" onclick="toggleCatSort('${{key}}')">${{label}}${{sortInd(key)}}</button></th>`;
}}
function toggleCatSort(key){{
  if(_catSort.key===key) _catSort.dir=_catSort.dir==='asc'?'desc':'asc';
  else {{ _catSort.key=key; _catSort.dir='asc'; }}
  renderList(_catalogCache);
}}
function renderCatalogError(errMsg){{
  const root=document.getElementById('list');
  if(!root) return;
  const detail=String(errMsg||'Could not reach server.');
  root.innerHTML=`<div class="catalog-error" role="alert">`+
    `<div class="catalog-error-body"><strong>Could not load catalog</strong><span>${{escapeHtml(detail)}}</span></div>`+
    `<button type="button" class="secondary" id="btn-catalog-retry" onclick="load()">Retry</button>`+
    `</div>`;
}}
function renderList(data){{
  const root=document.getElementById('list');
  if(!root) return;
  const rows=filteredRows(data);
  if(!data.length){{
    root.innerHTML='<p class="empty-q">No catalog rows yet. Link a title below, or log something so a row is auto-created.</p>';
    return;
  }}
  if(!rows.length){{
    root.innerHTML='<p class="empty-q">No rows match that filter.</p>';
    return;
  }}
  let html=`<div class="catalog-table-wrap"><table class="catalog-table data-table"><thead><tr>
    ${{thSort('series_key','series_key')}}
    ${{thSort('display_title','Display title')}}
    ${{thSort('content_type','Type')}}
    ${{thSort('tadoku_override','Tadoku')}}
    ${{thSort('default_unit','Unit')}}
    ${{thSort('aliases','Aliases (Plex names)')}}
    <th>Notes</th>
    <th></th>
  </tr></thead><tbody>`;
  for(const c of rows){{
    const id=escapeHtml(c.series_key);
    const labelTitle=(c.display_title||'').trim()||c.series_key;
    const rawKey=escapeHtml(JSON.stringify(c.series_key));
    const logsHref=escapeHtml('/logs?series_key='+encodeURIComponent(c.series_key));
    html+=`<tr data-row-key="${{id}}">
      <td class="col-key" data-label="Series key"><code title="${{id}}">${{id}}</code></td>
      <td class="col-title" data-label="Display title"><input data-k="${{id}}" data-f="display_title" value="${{escapeHtml(c.display_title||'')}}" aria-label="display title for ${{id}}"/></td>
      <td class="col-type" data-label="Type">${{typeSelect(c.series_key, c.content_type||'anime', labelTitle)}}</td>
      <td class="col-tadoku" data-label="Tadoku">${{tadokuSelect(c.series_key, c.tadoku_override||'', labelTitle)}}</td>
      <td class="col-unit" data-label="Unit">${{unitSelect(c.series_key, c.default_unit||'', labelTitle)}}</td>
      <td class="col-aliases" data-label="Aliases (Plex names)"><input data-k="${{id}}" data-f="aliases" value="${{escapeHtml(c.aliases||'')}}" placeholder="Plex Name | Other" aria-label="aliases for ${{id}}"/></td>
      <td class="col-notes" data-label="Notes"><input data-k="${{id}}" data-f="notes" value="${{escapeHtml(c.notes||'')}}" placeholder="—" aria-label="notes for ${{id}}"/></td>
      <td class="col-actions">
        <a class="cat-logs-link" href="${{logsHref}}" aria-label="View logs for ${{escapeHtml(labelTitle)}}">Logs →</a>
        <button type="button" class="secondary" data-action="save" title="Save row to DB / Sheets" onclick='saveRow(${{rawKey}}, this)'>Save</button>
        <button type="button" class="process" data-action="relink" title="Rewrite matching past logs" onclick='relink(${{rawKey}}, this)'>Relink</button>
      </td>
    </tr>`;
  }}
  html+='</tbody></table></div>';
  root.innerHTML=html;
}}
function filterCatalog(){{
  if(_catalogLoadError) return;
  renderList(_catalogCache);
}}
async function load(){{
  const retryBtn=document.getElementById('btn-catalog-retry');
  if(retryBtn){{
    retryBtn.disabled=true;
    retryBtn.setAttribute('aria-busy','true');
    retryBtn.textContent='Retrying…';
  }}
  try{{
    const r=await fetch('/api/catalog');
    if(!r.ok){{
      throw new Error(await readApiError(r,'Failed to load catalog'));
    }}
    const data=await r.json();
    if(!Array.isArray(data)){{
      throw new Error('Unexpected catalog response');
    }}
    _catalogLoadError='';
    _catalogCache=data;
    renderList(_catalogCache);
  }}catch(e){{
    _catalogLoadError=(e&&e.message)||'Failed to load catalog.';
    renderCatalogError(_catalogLoadError);
  }}
}}
function field(key,f){{
  const nodes=[...document.querySelectorAll('[data-k][data-f]')];
  const el=nodes.find(e=>e.dataset.k===key&&e.dataset.f===f);
  return el?el.value:'';
}}
function findRowActionBtn(key, action){{
  const rows=[...document.querySelectorAll('tr[data-row-key]')];
  const tr=rows.find(r=>r.dataset.rowKey===key);
  return tr?tr.querySelector(`button[data-action="${{action}}"]`):null;
}}
function clearLinkForm(){{
  ['lk_key','lk_title','lk_alias','lk_aliases'].forEach(id=>{{document.getElementById(id).value='';}});
  document.getElementById('lk_type').value='anime';
  document.getElementById('lk_tadoku').value='';
  document.getElementById('lk_relink').checked=true;
  msg('');
}}
function rowBody(key){{
  return {{
    display_title:field(key,'display_title'),
    content_type:field(key,'content_type')||undefined,
    aliases:field(key,'aliases')||null,
    tadoku_override:field(key,'tadoku_override')||null,
    default_unit:field(key,'default_unit')||null,
    notes:field(key,'notes')||null,
  }};
}}
async function saveRow(key, btn){{
  const targetBtn=btn||findRowActionBtn(key,'save');
  if(targetBtn&&targetBtn.disabled) return;
  const origText=(targetBtn&&targetBtn.textContent)||'Save';
  if(targetBtn){{
    targetBtn.disabled=true;
    targetBtn.setAttribute('aria-busy','true');
    targetBtn.textContent='Saving…';
  }}
  try{{
    const body=rowBody(key);
    const r=await fetch('/api/catalog/'+encodeURIComponent(key)+'?relink_logs=false',{{
      method:'PATCH',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(body)}});
    if(!r.ok){{
      msg(await readApiError(r,`Could not save ${{key}}`), 'err');
      return;
    }}
    msg(`Saved ${{key}} (row only — use Relink to update past logs)`, 'ok');
    await load();
  }}catch(e){{
    msg(`Failed to save ${{key}}: ${{(e&&e.message)||'network error'}}`, 'err');
  }}finally{{
    if(targetBtn){{
      targetBtn.disabled=false;
      targetBtn.removeAttribute('aria-busy');
      targetBtn.textContent=origText;
    }}
  }}
}}
async function relink(key, btn){{
  const targetBtn=btn||findRowActionBtn(key,'relink');
  if(targetBtn&&targetBtn.disabled) return;
  const origText=(targetBtn&&targetBtn.textContent)||'Relink';
  if(targetBtn){{
    targetBtn.disabled=true;
    targetBtn.setAttribute('aria-busy','true');
    targetBtn.textContent='Relinking…';
  }}
  try{{
    const body=rowBody(key);
    const save=await fetch('/api/catalog/'+encodeURIComponent(key)+'?relink_logs=false',{{
      method:'PATCH',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(body)}});
    if(!save.ok){{
      msg(await readApiError(save,`Could not save ${{key}} before relinking`), 'err');
      return;
    }}
    const r=await fetch('/api/catalog/'+encodeURIComponent(key)+'/relink',{{method:'POST'}});
    if(!r.ok){{
      msg(await readApiError(r,`Could not relink ${{key}}`), 'err');
      return;
    }}
    const j=await r.json().catch(()=>({{}}));
    const n=j.updated||0;
    const t=j.tadoku_updated||0;
    msg(`Relinked ${{key}}: ${{n}} log(s) updated`+(t?` · tadoku mode on ${{t}}`:'')+' (pushed/skipped left alone)', 'ok');
    await load();
  }}catch(e){{
    msg(`Failed to relink ${{key}}: ${{(e&&e.message)||'network error'}}`, 'err');
  }}finally{{
    if(targetBtn){{
      targetBtn.disabled=false;
      targetBtn.removeAttribute('aria-busy');
      targetBtn.textContent=origText;
    }}
  }}
}}
async function linkAlias(btn){{
  const targetBtn=btn||document.getElementById('btn-link-alias');
  if(targetBtn&&targetBtn.disabled) return;
  const body={{
    series_key:document.getElementById('lk_key').value.trim(),
    display_title:document.getElementById('lk_title').value.trim(),
    content_type:document.getElementById('lk_type').value,
    alias:document.getElementById('lk_alias').value.trim()||null,
    aliases:document.getElementById('lk_aliases').value.trim()||null,
    tadoku_override:document.getElementById('lk_tadoku').value||null,
    relink_logs:document.getElementById('lk_relink').checked,
  }};
  if(!body.series_key||!body.display_title){{msg('series_key and display title are required','err');return;}}
  if(!body.alias&&!body.aliases){{msg('Add at least one Plex title alias (or extra aliases)','err');return;}}
  const origText=(targetBtn&&targetBtn.textContent)||'Save link';
  if(targetBtn){{
    targetBtn.disabled=true;
    targetBtn.setAttribute('aria-busy','true');
    targetBtn.textContent='Linking…';
  }}
  try{{
    const r=await fetch('/api/catalog/link',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(body)}});
    if(!r.ok){{
      msg(await readApiError(r,`Could not link ${{body.series_key}}`), 'err');
      return;
    }}
    const j=await r.json().catch(()=>({{}}));
    const rel=j.relink||{{}};
    const parts=[
      j.created?'created':'updated',
      body.relink_logs?`${{rel.updated||0}} log(s) relinked`:'no relink',
    ];
    if(rel.tadoku_updated) parts.push(`tadoku on ${{rel.tadoku_updated}}`);
    msg(`Linked ${{body.series_key}} (${{parts.join(' · ')}})`, 'ok');
    await load();
  }}catch(e){{
    msg(`Failed to link ${{body.series_key}}: ${{(e&&e.message)||'network error'}}`, 'err');
  }}finally{{
    if(targetBtn){{
      targetBtn.disabled=false;
      targetBtn.removeAttribute('aria-busy');
      targetBtn.textContent=origText;
    }}
  }}
}}
load();
loadJellyfinPreference();
</script>
"""
    catalog_css = """
.catalog-table .cat-logs-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  min-width: 24px;
  padding: 0.22rem 0.5rem;
  margin-right: 0.25rem;
  border-radius: var(--radius-inner);
  font-family: var(--mono);
  font-size: var(--text-xs);
  font-weight: 600;
  color: var(--blue);
  text-decoration: none;
  white-space: nowrap;
}
.catalog-table .cat-logs-link:hover {
  background: var(--panel-2);
  text-decoration: underline;
}
.catalog-error {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.65rem 1rem;
  padding: 0.75rem 0.9rem;
  border: 1px solid rgba(251, 113, 133, 0.45);
  border-radius: var(--radius-inner);
  background: var(--red-bg);
  color: var(--red);
}
.catalog-error-body {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  font-size: var(--text-sm);
}
.catalog-error-body strong { font-weight: 700; }
.catalog-error-body span { color: var(--ink-soft); }
@media (max-width: 768px), (pointer: coarse) {
  .catalog-table .cat-logs-link { min-height: var(--hit); }
}
"""
    return _shell("Catalog · Immersion Tracker", body, active="catalog", extra_css=catalog_css)


def race_page() -> str:
    """Contest momentum — scoreboard-first race board."""
    urls = _tool_urls()
    contest_name = escape(urls["contest_name"]) if urls["contest_name"] else "Contest"
    me_user = ""
    try:
        from app.tadoku.credentials import saved_username

        me_user = (saved_username() or "").strip()
    except Exception:
        me_user = ""
    me_js = (
        me_user.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace("<", "")
        .replace(">", "")
    )
    body = f"""
<main id="main" class="page page-wide page-race" tabindex="-1">
  <div id="race-error" class="race-error" role="alert" style="display:none"></div>

  <div class="race-stamp">
    <div class="race-stamp-top">
      <div>
        <p class="race-stamp-kicker">Race</p>
        <h1 id="race-title">{contest_name}</h1>
        <p class="race-sub" id="race-sub">Loading contest…</p>
      </div>
      <div class="race-actions">
        <button type="button" class="primary btn-refresh" id="btn-refresh">Refresh</button>
        <span class="cache-meta" id="cache-meta">…</span>
        <a class="quiet" href="{escape(urls['tadoku_contest'])}" target="_blank" rel="noopener">tadoku ↗</a>
      </div>
    </div>
    <div class="race-stamp-meta" id="race-stamp-meta">
      <span><b id="stat-days">—</b> days left</span>
      <span><b id="stat-runners">—</b> runners</span>
      <span>as of <b id="stat-asof">—</b></span>
      <span id="race-pulse-line">—</span>
    </div>
  </div>

  <div id="race-loading" class="race-loading race-skeleton" aria-live="polite">
    <div class="sk-row"></div><div class="sk-row"></div><div class="sk-row"></div>
    <div class="sk-row"></div><div class="sk-row"></div>
    <p class="sk-label"><span class="spin"></span>Building scoreboard…</p>
  </div>

  <div id="race-main" style="display:none">
    <section class="race-scoreboard" aria-label="Top of the board">
      <div class="race-scoreboard-head">
        <h2>Scoreboard</h2>
        <span class="hint" id="scoreboard-hint">Top 5 · click a row to highlight on chart</span>
      </div>
      <div id="race-hl-bar" class="race-hl-bar" role="status" aria-live="polite" hidden></div>
      <div id="race-local-bar" class="race-local-bar">
        <label class="race-local-toggle">
          <input type="checkbox" id="chk-include-unsubmitted"/>
          <span>Include my unsubmitted local points (<b class="race-local-pts" id="local-unsub-pts">+0.0 pts</b>)</span>
        </label>
        <div class="race-local-right">
          <span class="race-local-breakdown" id="local-unsub-breakdown"></span>
          <a id="race-inbox-link" class="race-inbox-link" href="/queue" hidden>Open Inbox →</a>
        </div>
      </div>
      <div class="race-you-line" id="race-you-line" hidden></div>
      <div id="race-scoreboard" class="race-scoreboard-body"></div>
    </section>

    <section id="race-target-calc" class="race-target-calc" aria-label="Target Rank Calculator">
      <div class="target-calc-head">
        <h2>Target Rank Calculator</h2>
        <span class="hint">daily pace needed by contest end</span>
      </div>
      <div class="target-calc-controls">
        <label>Target rank <select id="target-rank-select"></select></label>
        <label>Beat <select id="target-score-mode">
          <option value="current">Target's current score</option>
          <option value="projected">Target's projected score (contest end)</option>
        </select></label>
        <label>Medium <select id="target-medium-select" aria-label="Immersion medium">
          <option value="anime" selected>Anime / Listening min</option>
          <option value="book">Book chars</option>
          <option value="manga">Manga pages</option>
          <option value="audiobook">Audiobook min</option>
        </select></label>
        <span class="target-calc-days" id="target-calc-days"></span>
      </div>
      <div class="target-calc-result" id="target-calc-result"></div>
    </section>

    <div class="band-grid band-grid-compact">
      <section class="band heating">
        <div class="band-head">
          <h2>Heating up</h2>
          <span class="hint">Faster last 7d than 30d</span>
        </div>
        <div class="band-body" id="band-heating"></div>
      </section>
      <section class="band catching">
        <div class="band-head">
          <h2>Catching up</h2>
          <span class="hint">Days to pass rank above</span>
        </div>
        <div class="band-body" id="band-catching"></div>
      </section>
      <section class="band cooling">
        <div class="band-head">
          <h2>Cooling / idle</h2>
          <span class="hint">Slower pace or idle</span>
        </div>
        <div class="band-body" id="band-cooling"></div>
      </section>
    </div>

    <details class="race-panel-fold" id="race-project-fold">
      <summary>Project the race <span class="hint">pace → future places</span></summary>
      <div class="fold-inner">
        <section class="project-panel" aria-label="Pace projection" style="border:0;margin:0">
          <div class="project-toolbar">
            <label>Horizon
              <select id="proj-horizon" title="How far to project at current pace">
                <option value="7">+7 days</option>
                <option value="14">+14 days</option>
                <option value="30" selected>+30 days</option>
                <option value="60">+60 days</option>
                <option value="90">+90 days</option>
                <option value="end">Contest end</option>
                <option value="custom">Custom…</option>
              </select>
            </label>
            <label style="display:none" id="proj-custom-wrap">Days
              <input type="number" id="proj-custom-days" min="0" max="400" step="1" value="30"/>
            </label>
            <label>Pace model
              <select id="proj-model">
                <option value="velocity" selected>7-day pace</option>
                <option value="baseline">30-day pace</option>
                <option value="accel">Accel trend</option>
              </select>
            </label>
            <span class="proj-summary" id="proj-summary">…</span>
          </div>
          <div class="project-body">
            <div class="project-podium">
              <p class="podium-head">Projected top 5</p>
              <div id="proj-podium"></div>
            </div>
            <div class="project-movers">
              <p class="podium-head">Biggest place movers</p>
              <div id="proj-movers"></div>
            </div>
          </div>
        </section>
      </div>
    </details>

    <details class="race-panel-fold" id="race-chart-fold">
      <summary>Point growth <span class="hint">solid = history · dashed = projected</span></summary>
      <div class="fold-inner">
        <section class="chart-panel" style="border:0;margin:0">
          <div class="chart-toolbar">
            <div class="chart-mode-group" id="chart-mode-group" role="group" aria-label="Chart runners">
              <button type="button" class="chart-mode-btn on" data-chart-mode="top5" aria-pressed="true">Top 5</button>
              <button type="button" class="chart-mode-btn" data-chart-mode="top12" aria-pressed="false">Top 12</button>
              <button type="button" class="chart-mode-btn" data-chart-mode="heating" aria-pressed="false">Heating pack</button>
              <button type="button" class="chart-mode-btn" data-chart-mode="all" aria-pressed="false">All</button>
            </div>
            <span class="spacer"></span>
            <span class="hint" style="font-size:0.75rem;color:var(--muted);font-weight:600">Click legend chips to toggle</span>
          </div>
          <div class="chart-wrap">
            <canvas id="race-canvas" aria-label="Cumulative score chart with projection"></canvas>
            <div class="chart-tip" id="chart-tip"></div>
          </div>
          <div class="chart-legend" id="chart-legend"></div>
          <details id="race-chart-summary" class="race-chart-summary">
            <summary>Chart data summary <span class="hint">accessible table of plotted runners</span></summary>
            <div class="race-chart-summary-wrap">
              <table class="race-summary-table" aria-label="Plotted runners summary">
                <thead>
                  <tr>
                    <th scope="col">Rank</th>
                    <th scope="col">Runner</th>
                    <th scope="col">Current pts</th>
                    <th scope="col">7d pace</th>
                    <th scope="col">Gap to ↑</th>
                    <th scope="col">Projected pts</th>
                  </tr>
                </thead>
                <tbody id="race-chart-summary-body"></tbody>
              </table>
            </div>
          </details>
        </section>
      </div>
    </details>

    <details class="race-panel-fold" id="race-table-fold">
      <summary>Standings <span class="hint">filter &amp; sort</span></summary>
      <div class="fold-inner">
        <section class="table-panel" style="border:0;margin:0">
          <div class="table-toolbar">
            <input type="search" id="race-search" aria-label="Filter runners" placeholder="Filter runners…" autocomplete="off"/>
          </div>
          <div class="table-scroll">
            <table class="race-table">
              <thead>
                <tr>
                  <th data-sort="rank" aria-sort="ascending" title="Current rank"><button type="button" class="th-sort-btn">Now #</button></th>
                  <th class="proj-col" data-sort="projected_rank" id="th-proj-rank" aria-sort="none" title="Projected rank"><button type="button" class="th-sort-btn">Proj place</button></th>
                  <th class="proj-col" data-sort="rank_delta" id="th-rank-delta" aria-sort="none" title="Place change"><button type="button" class="th-sort-btn">Place Δ</button></th>
                  <th data-sort="display_name" aria-sort="none"><button type="button" class="th-sort-btn">Runner</button></th>
                  <th data-sort="score" aria-sort="none"><button type="button" class="th-sort-btn">Score now</button></th>
                  <th class="proj-col" data-sort="projected_score" id="th-proj-score" aria-sort="none"><button type="button" class="th-sort-btn">Score then</button></th>
                  <th data-sort="velocity_7d" aria-sort="none"><button type="button" class="th-sort-btn">7d pace</button></th>
                  <th data-sort="velocity_30d" aria-sort="none"><button type="button" class="th-sort-btn">30d pace</button></th>
                  <th data-sort="acceleration" aria-sort="none"><button type="button" class="th-sort-btn">Accel</button></th>
                  <th data-sort="momentum" aria-sort="none"><button type="button" class="th-sort-btn">Band</button></th>
                  <th data-sort="gap_above" aria-sort="none"><button type="button" class="th-sort-btn">Gap to ↑</button></th>
                  <th data-sort="days_to_catch" aria-sort="none"><button type="button" class="th-sort-btn">Catch-up</button></th>
                  <th>28d spark</th>
                </tr>
              </thead>
              <tbody id="race-tbody"></tbody>
            </table>
          </div>
        </section>
      </div>
    </details>

    <details class="help-fold">
      <summary>How to read this board</summary>
      <div class="help-body">
        <p class="faint" style="margin:0">
          <b>Scoreboard</b> = top 5 by score (bars relative to #1).
          <b>Heating</b> = 7d pace faster than 30d.
          <b>Catching</b> = days to pass rank above at current paces.
          <b>Accel</b> = 7d − 30d pace (pts/day).
          Cache TTL 15 min · force Refresh anytime.
        </p>
      </div>
    </details>
  </div>
</main>
<script>
window.RACE_ME = {{ username: '{me_js}' }};
{MOMENTUM_JS}
</script>
"""
    return _shell(
        "Contest Race · Immersion Tracker",
        body,
        active="race",
        extra_css=MOMENTUM_CSS,
    )



def settings_page() -> str:
    from app.web.settings_ui import SETTINGS_BODY, SETTINGS_CSS, SETTINGS_JS
    return _shell('Settings · Immersion Tracker', SETTINGS_BODY+'<script>'+SETTINGS_JS+'</script>', active='settings', extra_css=SETTINGS_CSS)
