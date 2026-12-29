"""Operational health, manual sync hub, runtime settings, outbound alerts, and local AI settings."""

SETTINGS_CSS = """
.ai-settings .settings-card {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  padding: 1rem 1.15rem;
  margin: 0.9rem 0;
  scroll-margin-top: calc(var(--topbar-h, 0px) + 0.9rem);
  transition: border-color 140ms ease;
}
.ai-settings .settings-card:target {
  border-color: var(--accent);
}
.ai-settings .settings-jump-nav {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
  margin: 0.2rem 0 0.85rem;
}
.ai-settings .settings-jump-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  min-width: 24px;
  padding: 0.24rem 0.65rem;
  border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--panel);
  color: var(--ink-soft);
  font-family: var(--mono);
  font-size: var(--text-xs);
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
  transition: border-color 120ms ease, color 120ms ease, background 120ms ease;
}
.ai-settings .settings-jump-link:hover,
.ai-settings .settings-jump-link:focus-visible {
  border-color: var(--accent);
  color: var(--accent);
  background: rgba(45, 212, 191, 0.12);
  text-decoration: none;
}
.ai-settings .settings-card:has(form.is-dirty) {
  border-color: rgba(251, 191, 36, 0.55);
}
.ai-settings .settings-card h2 {
  margin: 0 0 0.65rem;
  font-size: 1rem;
  letter-spacing: -0.01em;
}
.ai-settings .settings-fold > summary {
  list-style: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.65rem;
  cursor: pointer;
  min-height: 24px;
  padding: 0.1rem 0;
}
.ai-settings .settings-fold > summary::-webkit-details-marker { display: none; }
.ai-settings .settings-fold > summary h2 { margin: 0; }
.ai-settings .settings-fold-meta {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-family: var(--mono);
  font-size: var(--text-xs);
  font-weight: 600;
  color: var(--muted);
}
.ai-settings .settings-fold-chev {
  display: inline-block;
  font-size: 0.72rem;
  color: var(--muted);
  transition: transform 140ms ease;
}
.ai-settings .settings-fold[open] > summary .settings-fold-chev {
  transform: rotate(90deg);
}
.ai-settings .settings-fold-body {
  margin-top: 0.65rem;
}
.ai-settings .card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.85rem;
  margin-bottom: 0.65rem;
}
.ai-settings .card-head h2 { margin: 0; }
.ai-settings label { display: block; margin: 0.65rem 0 0.25rem; }
.ai-settings .switch {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  margin: 0.35rem 0;
  min-height: var(--hit);
  text-transform: none;
  letter-spacing: 0;
  font-size: var(--text-md);
  font-weight: 500;
  color: var(--ink);
  cursor: pointer;
}
.ai-settings .switch input { width: 1.15rem; height: 1.15rem; min-width: 1.15rem; min-height: 1.15rem; margin: 0; }
.ai-settings fieldset {
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  padding: 0.85rem 1rem;
  margin: 0.85rem 0;
  background: var(--paper-2);
}
.ai-settings fieldset:disabled { opacity: 0.55; }
.ai-settings legend {
  font-size: var(--text-xs);
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted);
  padding: 0 0.35rem;
}
.ai-settings .hint { font-size: var(--text-sm); color: var(--muted); margin: 0.25rem 0 0.75rem; }
.ai-settings .form-msg {
  font-size: var(--text-sm);
  color: var(--muted);
  margin: 0;
  line-height: 1.4;
  overflow-wrap: anywhere;
}
.ai-settings .form-msg:empty { display: none; }
.ai-settings .form-msg.ok {
  color: var(--green);
  background: var(--green-bg);
  border: 1px solid rgba(52, 211, 153, 0.35);
  border-radius: var(--radius-inner);
  padding: 0.28rem 0.6rem;
  font-weight: 500;
}
.ai-settings .form-msg.err {
  color: var(--red);
  background: var(--red-bg);
  border: 1px solid rgba(251, 113, 133, 0.45);
  border-radius: var(--radius-inner);
  padding: 0.28rem 0.6rem;
  font-weight: 600;
}
.ai-settings .form-msg.warn {
  color: var(--amber);
  background: var(--amber-bg);
  border: 1px solid rgba(251, 191, 36, 0.4);
  border-radius: var(--radius-inner);
  padding: 0.28rem 0.6rem;
  font-weight: 500;
}
.ai-settings .form-msg a {
  color: inherit;
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 2px;
  margin-left: 0.35rem;
  white-space: nowrap;
}
.ai-settings input[aria-invalid="true"],
.ai-settings select[aria-invalid="true"] {
  border-color: var(--red);
  box-shadow: 0 0 0 2px rgba(251, 113, 133, 0.22);
}
.ai-settings .ops-feedback { margin: 0 0 0.65rem; }
.ai-settings .dirty-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  font-family: var(--mono);
  font-size: var(--text-xs);
  font-weight: 700;
  padding: 0.18rem 0.55rem;
  border-radius: 999px;
  color: var(--amber);
  background: var(--amber-bg);
  border: 1px solid rgba(251, 191, 36, 0.42);
  white-space: nowrap;
}
.ai-settings .dirty-badge[hidden] { display: none; }
.ai-settings form.is-dirty .dirty-badge:not([hidden]) { display: inline-flex; }
.ai-settings .tz-preview {
  display: block;
  margin-top: 0.28rem;
  font-family: var(--mono);
  font-size: var(--text-xs);
  color: var(--muted);
  line-height: 1.35;
}
.ai-settings .tz-preview.ok { color: var(--green); }
.ai-settings .tz-preview.err { color: var(--red); font-weight: 600; }
.ai-settings .tz-invalid-announce {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
.ai-settings .settings-row { display: flex; flex-wrap: wrap; align-items: center; gap: 0.65rem 0.85rem; margin: 0.5rem 0; }
.ai-settings .field-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 0.35rem 1rem;
}
.ai-settings .field-grid label { margin-top: 0.35rem; }
.ai-settings .field-grid input,
.ai-settings .field-grid select { width: 100%; margin-top: 0.2rem; }
.ai-settings .ops-summary-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-family: var(--mono);
  font-size: var(--text-xs);
  font-weight: 700;
  padding: 0.2rem 0.55rem;
  border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--paper-2);
  color: var(--ink-soft);
}
.ai-settings .ops-summary-pill.ok {
  color: var(--green);
  background: var(--green-bg);
  border-color: rgba(52, 211, 153, 0.35);
}
.ai-settings .ops-summary-pill.err {
  color: var(--red);
  background: var(--red-bg);
  border-color: rgba(251, 113, 133, 0.4);
}
.ai-settings .ops-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.75rem;
  margin: 0 0 0.6rem;
}
.ai-settings .ops-filter-btn {
  padding: 0.28rem 0.7rem;
  min-height: 2rem;
  font-size: var(--text-xs);
  font-weight: 600;
}
.ai-settings .ops-filter-btn[aria-pressed="true"] {
  border-color: var(--accent);
  color: var(--accent);
  background: rgba(45, 212, 191, 0.14);
}
.ai-settings .ops-filter-count {
  font-family: var(--mono);
  font-size: var(--text-xs);
  color: var(--muted);
}
.ai-settings .ops-table-wrap {
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
}
.ai-settings .ops-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-sm);
}
.ai-settings .ops-table th,
.ai-settings .ops-table td {
  padding: 0.55rem 0.65rem;
  text-align: left;
  border-bottom: 1px solid var(--line);
  vertical-align: middle;
}
.ai-settings .ops-table tr:last-child td { border-bottom: 0; }
.ai-settings .ops-table th {
  font-family: var(--mono);
  font-size: var(--text-xs);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  background: var(--panel-2);
}
.ai-settings .ops-source-name { font-weight: 600; color: var(--ink); display: block; }
.ai-settings .ops-source-sub { font-family: var(--mono); font-size: var(--text-xs); color: var(--muted); }
.ai-settings .ops-badge {
  display: inline-flex;
  align-items: center;
  font-family: var(--mono);
  font-size: var(--text-xs);
  font-weight: 700;
  padding: 0.14rem 0.48rem;
  border-radius: 999px;
  white-space: nowrap;
}
.ai-settings .ops-badge.healthy { color: var(--green); background: var(--green-bg); }
.ai-settings .ops-badge.warning { color: var(--amber); background: var(--amber-bg); }
.ai-settings .ops-badge.error { color: var(--red); background: var(--red-bg); }
.ai-settings .ops-badge.disabled,
.ai-settings .ops-badge.unconfigured { color: var(--muted); background: rgba(148, 163, 184, 0.14); }
.ai-settings .ops-time { font-family: var(--mono); font-size: var(--text-xs); color: var(--muted); white-space: nowrap; }
.ai-settings .ops-detail { font-size: var(--text-xs); color: var(--ink-soft); max-width: 24rem; overflow-wrap: anywhere; }
.ai-settings .ops-detail.err { color: var(--red); }
.ai-settings .ops-sync-btn,
.ai-settings .ops-copy-btn {
  padding: 0.28rem 0.65rem;
  min-height: 2rem;
  min-width: 24px;
  font-size: var(--text-xs);
  white-space: nowrap;
}
.ai-settings .ops-link-btn {
  display: inline-flex;
  align-items: center;
  min-height: 2rem;
  padding: 0.2rem 0.45rem;
  border-radius: var(--radius-inner);
  font-family: var(--mono);
  font-size: var(--text-xs);
  color: var(--blue);
  white-space: nowrap;
}
.ai-settings .ops-link-btn:hover { background: var(--panel-2); }
.ai-settings .ops-actions-group {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 0.4rem;
}
.ai-settings .ops-action-cell { white-space: nowrap; text-align: right; }
.ai-settings .activity { list-style: none; padding: 0; margin: 0.5rem 0 0; max-height: 320px; overflow: auto; }
.ai-settings .activity li { padding: 0.55rem 0; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; font-size: var(--text-sm); }
.ai-settings .activity li:last-child { border-bottom: 0; }
.ai-settings .activity small { display: block; font-family: var(--mono); color: var(--muted); font-size: var(--text-xs); margin-bottom: 0.12rem; }
.ai-settings #ai-worker-state { font-family: var(--mono); font-size: var(--text-sm); font-weight: 600; color: var(--ink); margin: 0 0 0.35rem; }
.ai-settings .settings-links { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.65rem; }
.ai-settings .settings-link-card {
  display: flex; flex-direction: column; gap: 0.2rem;
  padding: 0.75rem 0.85rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
  color: var(--ink);
  text-decoration: none;
  transition: border-color 120ms ease, background 120ms ease;
}
.ai-settings .settings-link-card:hover { border-color: var(--accent); background: var(--paper-2); text-decoration: none; }
.ai-settings .settings-link-card strong { font-size: var(--text-sm); }
.ai-settings .settings-link-card span { font-size: var(--text-xs); color: var(--muted); font-family: var(--mono); }
.ai-settings .yt-chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin: 0.35rem 0 0.55rem;
}
.ai-settings .yt-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.25rem 0.55rem;
  border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--panel-2);
  font-size: var(--text-xs);
  color: var(--ink);
  max-width: 100%;
}
.ai-settings .yt-chip.is-blocked { border-color: rgba(251, 113, 133, 0.4); background: var(--red-bg); }
.ai-settings .yt-chip.is-trusted { border-color: rgba(52, 211, 153, 0.35); background: var(--green-bg); }
.ai-settings .yt-chip-label { font-weight: 600; overflow-wrap: anywhere; }
.ai-settings .yt-chip-id { font-family: var(--mono); color: var(--muted); font-size: 0.72rem; }
.ai-settings .yt-chip-act {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0.2rem 0.55rem;
  min-height: 24px;
  min-width: 24px;
  font-size: 0.72rem;
  border-radius: 999px;
  line-height: 1.3;
}
.ai-settings .yt-inline-add {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  align-items: center;
  margin-top: 0.35rem;
}
.ai-settings .yt-inline-add input { flex: 1 1 10rem; min-width: 8rem; }
.ai-settings .yt-block-note { margin: 0.45rem 0 0; font-size: var(--text-xs); color: var(--amber); }
.ai-settings .yt-block-btn.is-armed {
  border-color: rgba(251, 113, 133, 0.7);
  background: var(--red-bg);
  color: var(--red);
  font-weight: 700;
}
.ai-settings .yt-empty { font-size: var(--text-xs); color: var(--muted); margin: 0.2rem 0 0.4rem; }
@media (max-width: 768px), (pointer: coarse) {
  .ai-settings input:not([type="checkbox"]),
  .ai-settings select { font-size: 16px; min-height: var(--hit); }
  .ai-settings .yt-chip-act { min-height: var(--hit); min-width: var(--hit); padding: 0.35rem 0.75rem; }
  .ai-settings .ops-filter-btn,
  .ai-settings .ops-sync-btn,
  .ai-settings .ops-copy-btn,
  .ai-settings .ops-link-btn,
  .ai-settings .settings-jump-link { min-height: var(--hit); }
  .ai-settings .settings-jump-link { padding: 0.35rem 0.78rem; }
  .ai-settings .settings-card { padding: 0.85rem 0.9rem; }
}
@media (max-width: 700px) {
  .ai-settings .ops-table-wrap {
    border: 0;
    background: transparent;
    overflow-x: visible;
  }
  .ai-settings .ops-table,
  .ai-settings .ops-table tbody,
  .ai-settings .ops-table tr,
  .ai-settings .ops-table td {
    display: block;
    width: 100%;
  }
  .ai-settings .ops-table thead { display: none; }
  .ai-settings .ops-table tr {
    border: 1px solid var(--line-strong);
    border-radius: var(--radius-inner);
    background: var(--paper-2);
    padding: 0.65rem 0.75rem;
    margin-bottom: 0.6rem;
  }
  .ai-settings .ops-table tr:last-child { margin-bottom: 0; }
  .ai-settings .ops-table td {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem 0.75rem;
    padding: 0.32rem 0;
    border-bottom: 1px solid var(--line);
    text-align: right;
  }
  .ai-settings .ops-table td:last-child {
    border-bottom: 0;
    padding-top: 0.5rem;
  }
  .ai-settings .ops-table td[data-label]::before {
    content: attr(data-label);
    font-family: var(--mono);
    font-size: var(--text-xs);
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    text-align: left;
    flex-shrink: 0;
  }
  .ai-settings .ops-table td[colspan] {
    display: block;
    text-align: left;
    border-bottom: 0;
  }
  .ai-settings .ops-table td[colspan]::before { content: none; }
  .ai-settings .ops-table td.ops-name-cell {
    flex-direction: column;
    align-items: flex-start;
    text-align: left;
  }
  .ai-settings .ops-table td.ops-name-cell::before { display: none; }
  .ai-settings .ops-detail { max-width: none; text-align: right; }
  .ai-settings .ops-action-cell { white-space: normal; text-align: left; justify-content: flex-end; }
  .ai-settings .ops-actions-group { width: 100%; justify-content: flex-end; }
}
"""

SETTINGS_BODY = """
<main id="main" class="page page-narrow ai-settings" tabindex="-1">
  <div class="mast">
    <h1>Settings</h1>
    <div class="meta">Operational health · manual sync · runtime settings · failure alerts · local AI</div>
  </div>

  <nav class="settings-jump-nav" aria-label="Settings sections">
    <a class="settings-jump-link" href="#settings-ops">Operational Health</a>
    <a class="settings-jump-link" href="#settings-runtime">Runtime &amp; Tools</a>
    <a class="settings-jump-link" href="#settings-alerts">Failure Alerts</a>
    <a class="settings-jump-link" href="#settings-youtube">YouTube Rules</a>
    <a class="settings-jump-link" href="#settings-local-ai">Local AI</a>
    <a class="settings-jump-link" href="#settings-ai-activity">AI Activity</a>
    <a class="settings-jump-link" href="#settings-tools">Other Tools &amp; Fushi</a>
  </nav>

  <section id="settings-ops" class="settings-card" aria-labelledby="ops-health-heading">
    <div class="card-head">
      <h2 id="ops-health-heading">Operational Health &amp; Manual Sync Hub</h2>
      <div class="settings-row" style="margin:0">
        <span id="ops-health-summary" class="ops-summary-pill" role="status">Checking integrations…</span>
        <button type="button" class="secondary" id="ops-sync-all-btn">Sync all enabled</button>
        <button type="button" class="secondary" id="ops-health-refresh">Refresh status</button>
      </div>
    </div>
    <p class="form-msg ops-feedback" id="ops-sync-feedback" role="status" aria-live="polite">Live status across Tadoku, Google Sheets, and all configured integrations. Trigger an on-demand sync for any poll source below.</p>
    <div class="ops-toolbar">
      <button type="button" class="secondary ops-filter-btn" id="ops-filter-active" aria-pressed="true">Enabled / Issues only</button>
      <span class="ops-filter-count" id="ops-filter-count" aria-live="polite"></span>
    </div>
    <div class="ops-table-wrap">
      <table class="ops-table" id="ops-health-table" aria-label="Integration operational health">
        <thead>
          <tr>
            <th>Integration</th>
            <th>Status</th>
            <th>Last run</th>
            <th>Detail / Last error</th>
            <th style="text-align:right">Action</th>
          </tr>
        </thead>
        <tbody id="ops-health-tbody">
          <tr><td colspan="5" class="ops-time">Loading integration health…</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <section id="settings-runtime" class="settings-card" aria-labelledby="runtime-settings-heading">
    <h2 id="runtime-settings-heading">Runtime Settings &amp; Remote Tool Links</h2>
    <p class="hint">Set Tailscale or LAN URLs for sidebar links and choose your local IANA timezone for Dashboard rollups &amp; streaks. Changes apply immediately without restarting Docker; leave a URL blank to use its default.</p>
    <form id="runtime-settings-form" novalidate>
      <div class="field-grid">
        <label>Plex URL
          <input type="url" name="plex_url" maxlength="2048" placeholder="http://127.0.0.1:32400/web">
        </label>
        <label>Jellyfin URL
          <input type="url" name="jellyfin_url" maxlength="2048" placeholder="http://127.0.0.1:8096">
        </label>
        <label>Tautulli URL
          <input type="url" name="tautulli_url" maxlength="2048" placeholder="http://127.0.0.1:8181">
        </label>
        <label>App Timezone (IANA)
          <input type="text" name="app_timezone" id="runtime-app-timezone" list="tz-suggestions" maxlength="128" placeholder="America/Los_Angeles" aria-describedby="tz-live-preview">
          <datalist id="tz-suggestions">
            <option value="America/Los_Angeles">
            <option value="America/Denver">
            <option value="America/Chicago">
            <option value="America/New_York">
            <option value="America/Toronto">
            <option value="Europe/London">
            <option value="Europe/Berlin">
            <option value="Europe/Paris">
            <option value="Asia/Tokyo">
            <option value="Asia/Seoul">
            <option value="Australia/Sydney">
            <option value="UTC">
          </datalist>
          <span id="tz-live-preview" class="tz-preview" aria-live="off"></span>
          <span id="tz-invalid-announce" class="tz-invalid-announce" role="status" aria-live="polite"></span>
        </label>
      </div>
      <div class="settings-row">
        <button type="submit" class="primary" id="runtime-save-btn">Save settings</button>
        <button type="button" class="secondary" id="runtime-reset-urls-btn">Reset URLs to defaults</button>
        <span class="dirty-badge" id="runtime-dirty-badge" hidden>Unsaved changes</span>
        <span id="runtime-settings-message" class="form-msg" role="status" aria-live="polite"></span>
      </div>
    </form>
  </section>

  <section id="settings-alerts" class="settings-card" aria-labelledby="alerts-settings-heading">
    <details class="settings-fold" id="fold-settings-alerts" open>
      <summary>
        <h2 id="alerts-settings-heading">Outbound Failure Alerts</h2>
        <span class="settings-fold-meta"><span id="fold-alerts-state"></span><span class="settings-fold-chev" aria-hidden="true">▸</span></span>
      </summary>
      <div class="settings-fold-body">
        <p class="hint">Get notified via Discord webhook, ntfy topic, or a generic JSON webhook when scheduled jobs, Tadoku auth, or upstream canaries fail. Duplicate failures are deduplicated within the cooldown window.</p>
        <form id="alerts-settings-form" novalidate>
          <label class="switch"><input type="checkbox" name="enabled"> Enable outbound failure alerts</label>
          <div class="field-grid">
            <label>Webhook URL (Discord / ntfy / generic)
              <input type="url" name="webhook_url" maxlength="2048" placeholder="https://discord.com/api/webhooks/... or https://ntfy.sh/topic">
            </label>
            <label>Provider
              <select name="provider">
                <option value="auto">Auto-detect (Discord / ntfy / Generic)</option>
                <option value="discord">Discord</option>
                <option value="ntfy">ntfy</option>
                <option value="generic">Generic JSON</option>
              </select>
            </label>
            <label>Cooldown (minutes)
              <input type="number" name="cooldown_minutes" min="1" max="10080" step="1" value="60">
            </label>
          </div>
          <fieldset>
            <legend>Alert triggers</legend>
            <label class="switch"><input type="checkbox" name="notify_tadoku_auth" checked> Tadoku session expired / auth failure</label>
            <label class="switch"><input type="checkbox" name="notify_tadoku_canary" checked> Tadoku upstream canary probe failure</label>
            <label class="switch"><input type="checkbox" name="notify_integrations" checked> Integration poll / sync errors (Sheets, Hoshi, Mokuro, Fushi, ABS, Steam, Anki, Spotify, mpv)</label>
            <label class="switch"><input type="checkbox" name="notify_submit_failures" checked> Scheduled Tadoku batch submit failures</label>
          </fieldset>
          <p class="hint" id="alerts-last-state" style="margin-bottom:0.5rem"></p>
          <div class="settings-row">
            <button type="submit" class="primary" id="alerts-save-btn">Save alerts</button>
            <button type="button" class="secondary" id="alerts-test-btn">Send test alert</button>
            <span class="dirty-badge" id="alerts-dirty-badge" hidden>Unsaved changes</span>
            <span id="alerts-settings-message" class="form-msg" role="status" aria-live="polite"></span>
          </div>
        </form>
      </div>
    </details>
  </section>

  <section id="settings-youtube" class="settings-card" aria-labelledby="youtube-rules-heading">
    <div class="card-head">
      <h2 id="youtube-rules-heading">YouTube Filters &amp; Channel Rules</h2>
      <div class="settings-row" style="margin:0">
        <button type="button" class="secondary" id="yt-rules-refresh">Refresh</button>
      </div>
    </div>
    <p class="hint" style="margin-top:0">Runtime channel trust/block lists and Japanese filter settings synced to the browser extension (<code>/api/youtube/extension-config</code>) without restarting Docker.</p>

    <form id="yt-rules-form">
      <label class="switch"><input type="checkbox" name="require_japanese"> Require Japanese language detection</label>
      <p class="hint">Reject YouTube videos whose detected spoken audio or ASR language is explicitly non-Japanese.</p>
      <label class="switch"><input type="checkbox" name="skip_music"> Skip Music category videos</label>
      <p class="hint">Skips videos categorized strictly as YouTube Music (preserves Japanese streams/zatsudan).</p>
      <label class="switch"><input type="checkbox" name="history_manual_auto_ready" checked> Auto-ready manually approved history imports</label>
      <p class="hint">Skips the second review click in Inbox when you approve videos from the extension History tab.</p>

      <div class="field-grid">
        <label>Default Tadoku mode for YouTube
          <select name="tadoku_default" id="yt-tadoku-default">
            <option value="">Use YAML default</option>
            <option value="pending">pending (review in Inbox)</option>
            <option value="auto">auto (submit automatically)</option>
            <option value="never">never (local only)</option>
          </select>
        </label>
        <label>Viewer account allowlist (comma-separated UC… or @handle)
          <input type="text" name="viewer_allowlist" placeholder="Leave empty to allow any signed-in YouTube account">
        </label>
      </div>

      <div class="settings-row">
        <button type="submit" class="primary" id="yt-rules-save-btn">Save YouTube rules</button>
        <span class="dirty-badge" id="yt-rules-dirty-badge" hidden>Unsaved changes</span>
        <span id="yt-rules-message" class="form-msg" role="status" aria-live="polite"></span>
      </div>
    </form>

    <fieldset>
      <legend>Trusted JP Channels</legend>
      <p class="hint" style="margin-top:0">Trusted channels are recognized as Japanese immersion across live tracking and history imports.</p>
      <div class="yt-chip-list" id="yt-trusted-list" aria-live="polite"></div>
      <div class="yt-inline-add">
        <input type="text" id="yt-add-trusted-id" aria-label="Trusted channel ID or handle" placeholder="Channel ID (UC… or @handle)" maxlength="128">
        <input type="text" id="yt-add-trusted-title" aria-label="Trusted channel display name (optional)" placeholder="Optional human name" maxlength="256">
        <button type="button" class="secondary" id="yt-add-trusted-btn">Trust channel</button>
      </div>
    </fieldset>

    <fieldset>
      <legend>Blocked Channels</legend>
      <p class="hint" style="margin-top:0">Blocked channels are ignored by the extension and skipped in Inbox.</p>
      <div class="yt-chip-list" id="yt-blocked-list" aria-live="polite"></div>
      <div class="yt-inline-add">
        <input type="text" id="yt-add-blocked-id" aria-label="Blocked channel ID or handle" placeholder="Channel ID (UC… or @handle)" maxlength="128">
        <input type="text" id="yt-add-blocked-title" aria-label="Blocked channel display name (optional)" placeholder="Optional human name" maxlength="256">
        <button type="button" class="secondary yt-block-btn" id="yt-add-blocked-btn">Block channel</button>
      </div>
      <p class="hint yt-block-note" id="yt-block-note">Blocking a channel also marks its pending Inbox videos as skipped (2-step confirmation).</p>
    </fieldset>

    <fieldset>
      <legend>Allowlisted Channels</legend>
      <p class="hint" style="margin-top:0">Leave empty to allow all non-blocked channels. When non-empty, only listed channels can log.</p>
      <div class="yt-chip-list" id="yt-allow-list" aria-live="polite"></div>
      <div class="yt-inline-add">
        <input type="text" id="yt-add-allow-id" aria-label="Allowlisted channel ID or handle" placeholder="Channel ID (UC… or @handle)" maxlength="128">
        <input type="text" id="yt-add-allow-title" aria-label="Allowlisted channel display name (optional)" placeholder="Optional human name" maxlength="256">
        <button type="button" class="secondary" id="yt-add-allow-btn">Allow channel</button>
      </div>
    </fieldset>

    <fieldset>
      <legend>Learned JP Channels (read-only)</legend>
      <p class="hint" style="margin-top:0">Automatically derived from canonical <code>UC…</code> channels with at least 2 pushed Japanese YouTube logs (excluding blocked channels).</p>
      <div class="yt-chip-list" id="yt-learned-list" aria-live="polite"></div>
    </fieldset>
  </section>

  <section id="settings-local-ai" class="settings-card" aria-labelledby="local-ai-heading">
    <details class="settings-fold" id="fold-settings-local-ai" open>
      <summary>
        <h2 id="local-ai-heading">Local AI &amp; Title Matching</h2>
        <span class="settings-fold-meta"><span id="fold-ai-state"></span><span class="settings-fold-chev" aria-hidden="true">▸</span></span>
      </summary>
      <div class="settings-fold-body">
        <details class="help-fold" style="margin:0 0 0.85rem">
          <summary>How Provider lookup &amp; local matching work</summary>
          <div class="help-body">
            <ul class="tips">
              <li><b>Provider lookup:</b> sends a search title to AniList (anime/manga), Jiten (other supported media), or Steam/Wikidata fallback (games) to compare provider titles and aliases. Automatic queue suggestions use this step.</li>
              <li><b>Optional local comparison:</b> when requested, the installed embedding encoder compares candidates locally without web access or chat inference.</li>
              <li><b>GSM matching:</b> compares source names with stored game names locally; accepted aliases apply to future uploads.</li>
              <li><b>Acceptance:</b> saves a source-title mapping for unsent and future exports without altering already-sent Tadoku logs.</li>
            </ul>
          </div>
        </details>
        <form id="ai-settings-form">
          <label class="switch"><input type="checkbox" name="local_ai_enabled"> Enable local AI comparison</label>
          <label class="switch"><input type="checkbox" name="web_enabled"> Enable title provider lookup</label>
          <p class="hint">Sends search title and medium to AniList, Jiten, or Steam/Wikidata (for games).</p>
          <label class="switch"><input type="checkbox" name="auto_suggest_enabled"> Automatically suggest titles on the queue</label>
          <p class="hint">Up to eight distinct titles per session via provider APIs (does not load the local model).</p>
          <fieldset id="ai-model-fields">
            <legend>Installed embedding model</legend>
            <label>Model folder on native worker host <input type="text" name="model_path" maxlength="1024"></label>
            <p class="hint">Pre-installed Sentence Transformers compatible encoder (no automatic downloads).</p>
            <label>Minimum match similarity <input type="number" name="minimum_similarity" min="-1" max="1" step="0.01"></label>
            <p class="hint">E5 default: 0.90. Higher thresholds return fewer suggestions.</p>
            <details class="help-fold" style="margin:0.5rem 0 0">
              <summary>Model-specific prefixes</summary>
              <div class="help-body">
                <label style="margin-top:0">Query prefix <input type="text" name="query_prefix" maxlength="100"></label>
                <label>Title prefix <input type="text" name="document_prefix" maxlength="100"></label>
                <p class="hint" style="margin-bottom:0">E5 uses “query: ” and “passage: ”.</p>
              </div>
            </details>
          </fieldset>
          <p class="hint" id="ai-model-help"></p>
          <div class="settings-row">
            <button type="submit" class="primary" disabled>Save settings</button>
            <span class="dirty-badge" id="ai-dirty-badge" hidden>Unsaved changes</span>
            <span id="ai-settings-message" class="form-msg" role="status" aria-live="polite"></span>
          </div>
        </form>
      </div>
    </details>
  </section>

  <section id="settings-ai-activity" class="settings-card" aria-labelledby="ai-activity-heading">
    <details class="settings-fold" id="fold-settings-ai-activity" open>
      <summary>
        <h2 id="ai-activity-heading">Recent activity</h2>
        <span class="settings-fold-meta"><span id="fold-activity-state"></span><span class="settings-fold-chev" aria-hidden="true">▸</span></span>
      </summary>
      <div class="settings-fold-body">
        <p id="ai-worker-state" role="status">Checking native worker…</p>
        <p class="hint">The model runs only for requested comparisons and unloads afterward.</p>
        <div class="settings-row">
          <button type="button" class="secondary" id="ai-refresh">Refresh activity</button>
          <label class="switch" style="margin:0"><input type="checkbox" id="ai-live" checked> Live updates</label>
        </div>
        <p class="hint" id="ai-activity-scope"></p>
        <ul class="activity" id="ai-activity" aria-label="Recent provider and local model work"></ul>
      </div>
    </details>
  </section>

  <section id="settings-tools" class="settings-card" aria-labelledby="integrations-heading">
    <h2 id="integrations-heading">Other configuration</h2>
    <div class="settings-links">
      <a class="settings-link-card" href="/queue">
        <strong>Tadoku session &amp; auto-logging</strong>
        <span id="settings-tadoku-state">Manage on Inbox · GSM · ABS · Hoshi</span>
      </a>
      <a class="settings-link-card" href="/catalog">
        <strong>Jellyfin auto-submit &amp; aliases</strong>
        <span>Japanese library defaults &amp; series keys</span>
      </a>
      <a class="settings-link-card" href="/gsm-games">
        <strong>GSM game matching</strong>
        <span>Map or ignore recorded game titles</span>
      </a>
      <a class="settings-link-card" href="/fushi-staging">
        <strong>Fushi manga staging</strong>
        <span>Review &amp; reconcile staged Fushi batches</span>
      </a>
      <a class="settings-link-card" href="/fushi-preview">
        <strong>Fushi stateless preview</strong>
        <span>Inspect Fushi ↔ Mokuro mapping before sync</span>
      </a>
      <a class="settings-link-card" href="/api/backup" download>
        <strong>Download SQLite backup</strong>
        <span>Snapshot local immersion database</span>
      </a>
    </div>
  </section>
</main>
"""

SETTINGS_JS = r"""
/* ── Shared Status Feedback & Dirty-State Protection ── */
function setFormMsg(target, text, tone = '', opts = null) {
  const el = typeof target === 'string' ? document.getElementById(target) : target;
  if (!el) return;
  if (typeof el.replaceChildren === 'function') el.replaceChildren();
  const baseText = text || '';
  if (opts && opts.link && opts.link.href && opts.link.text) {
    el.textContent = baseText ? `${baseText} ` : '';
    const a = document.createElement('a');
    a.href = opts.link.href;
    a.textContent = opts.link.text;
    el.appendChild(a);
  } else {
    el.textContent = baseText;
  }
  el.classList.add('form-msg');
  el.classList.remove('ok', 'err', 'warn');
  if (tone === 'ok' || tone === 'err' || tone === 'warn') {
    el.classList.add(tone);
  }
  if (tone === 'err') {
    el.setAttribute('role', 'alert');
    el.setAttribute('aria-live', 'assertive');
  } else {
    el.setAttribute('role', 'status');
    el.setAttribute('aria-live', 'polite');
  }
}

function clearFieldInvalid(el) {
  if (!el) return;
  if (typeof el.removeAttribute === 'function') el.removeAttribute('aria-invalid');
  else if (el.attrs) delete el.attrs['aria-invalid'];
}

function setFieldInvalid(el) {
  if (!el) return;
  if (typeof el.setAttribute === 'function') el.setAttribute('aria-invalid', 'true');
}

function bindClearInvalidOnInput(form) {
  if (!form) return;
  const clearTarget = ev => {
    if (ev && ev.target) clearFieldInvalid(ev.target);
  };
  form.addEventListener('input', clearTarget);
  form.addEventListener('change', clearTarget);
}

function beginButtonBusy(btn, busyText = 'Saving…', fallbackLabel = 'Save') {
  if (!btn) return () => {};
  const origText = btn.textContent || fallbackLabel;
  btn.disabled = true;
  btn.setAttribute('aria-busy', 'true');
  btn.textContent = busyText;
  return () => {
    btn.disabled = false;
    if (typeof btn.removeAttribute === 'function') btn.removeAttribute('aria-busy');
    else if (btn.attrs) delete btn.attrs['aria-busy'];
    btn.textContent = origText;
  };
}

function validateHttpUrl(raw, { required = false, label = 'URL' } = {}) {
  const val = String(raw || '').trim();
  if (!val) {
    if (required) return { ok: false, error: `${label} is required.` };
    return { ok: true, value: '' };
  }
  if (val.length > 2048) {
    return { ok: false, error: `${label} is too long (max 2048 characters).` };
  }
  if (/[\x00-\x20\x7f]/.test(val)) {
    return { ok: false, error: `${label} cannot contain spaces or control characters.` };
  }
  try {
    if (typeof URL === 'function') {
      const parsed = new URL(val);
      if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
        return { ok: false, error: `${label} must start with http:// or https://.` };
      }
      if (!parsed.hostname) {
        return { ok: false, error: `${label} must include a hostname.` };
      }
    } else if (!/^https?:\/\/[^/\s]+/i.test(val)) {
      return { ok: false, error: `${label} must be a valid http:// or https:// URL.` };
    }
  } catch (e) {
    return { ok: false, error: `${label} must be a valid http:// or https:// URL.` };
  }
  return { ok: true, value: val };
}

function validateIanaTimezone(raw) {
  const val = String(raw || '').trim();
  if (!val) {
    return { ok: false, error: 'App Timezone is required (e.g. America/Los_Angeles, Asia/Tokyo, UTC).' };
  }
  try {
    new Intl.DateTimeFormat(undefined, { timeZone: val });
    return { ok: true, value: val };
  } catch (e) {
    return { ok: false, error: `App Timezone "${val}" is not a valid IANA timezone.` };
  }
}

const _dirtySnapshots = new Map();
const _dirtyForms = new Set();

function snapshotForm(form) {
  if (!form) return '';
  const entries = [];
  for (const el of Array.from(form.elements)) {
    if (!el.name) continue;
    if (el.type === 'checkbox' || el.type === 'radio') {
      entries.push([el.name, el.type, Boolean(el.checked)]);
    } else {
      entries.push([el.name, el.type || el.tagName, String(el.value == null ? '' : el.value)]);
    }
  }
  return JSON.stringify(entries);
}

function updateFormDirty(form) {
  if (!form) return false;
  const base = _dirtySnapshots.get(form);
  const dirty = base !== undefined && snapshotForm(form) !== base;
  form.classList.toggle('is-dirty', dirty);
  if (dirty) _dirtyForms.add(form);
  else _dirtyForms.delete(form);
  const badge = form.querySelector('.dirty-badge');
  if (badge) badge.hidden = !dirty;
  return dirty;
}

function markFormClean(form) {
  if (!form) return;
  _dirtySnapshots.set(form, snapshotForm(form));
  updateFormDirty(form);
}

function isFormDirty(form) {
  return Boolean(form && _dirtyForms.has(form));
}

function hasAnyDirtyForm() {
  return _dirtyForms.size > 0;
}

function bindDirtyTracking(form) {
  if (!form) return;
  markFormClean(form);
  form.addEventListener('input', () => updateFormDirty(form));
  form.addEventListener('change', () => updateFormDirty(form));
}

window.addEventListener('beforeunload', ev => {
  if (!hasAnyDirtyForm()) return;
  ev.preventDefault();
  ev.returnValue = '';
});

/* ── Operational Health & Manual Sync Hub ── */
function fmtOpsTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

const OPS_BADGE_LABELS = {
  healthy: 'Healthy',
  warning: 'Warning',
  error: 'Error',
  disabled: 'Disabled',
  unconfigured: 'Unconfigured',
};

const OPS_DEEP_LINKS = {
  tadoku_auth: { href: '/queue', label: 'Manage on Inbox →' },
  gsm: { href: '/gsm-games', label: 'GSM games' },
  hoshi: { href: '/reading', label: 'Reading' },
  mokuro: { href: '/reading', label: 'Reading' },
  fushi: { href: '/fushi-staging', label: 'Fushi staging' },
  jellyfin: { href: '/catalog', label: 'Catalog' },
  audiobookshelf: { href: '/queue', label: 'Inbox' },
};

const OPS_WEBHOOK_PATHS = {
  plex: '/api/webhooks/plex',
  jellyfin: '/api/webhooks/jellyfin',
  youtube: '/api/webhooks/youtube',
  asbplayer: '/api/webhooks/asbplayer',
  mpv: '/api/webhooks/mpv',
};

let opsIntegrations = [];
let opsFilterActiveOnly = true;
let opsSyncAllBusy = false;

async function copyWebhookUrl(path, btn) {
  const fullUrl = `${window.location.origin}${path}`;
  let copied = false;
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      await navigator.clipboard.writeText(fullUrl);
      copied = true;
    }
  } catch (e) {}
  if (!copied) {
    try {
      const ta = document.createElement('textarea');
      ta.value = fullUrl;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      copied = Boolean(document.execCommand && document.execCommand('copy'));
      document.body.removeChild(ta);
    } catch (e) {}
  }
  if (copied) {
    if (btn) {
      const orig = btn.dataset.origLabel || btn.textContent;
      btn.dataset.origLabel = orig;
      btn.textContent = 'Copied!';
      setTimeout(() => { if (btn) btn.textContent = orig; }, 1800);
    }
    setFormMsg('ops-sync-feedback', `Copied webhook URL: ${fullUrl}`, 'ok');
  } else {
    setFormMsg('ops-sync-feedback', `Webhook endpoint: ${fullUrl}`, 'warn');
  }
}

function opsMatchesFilter(item) {
  if (!opsFilterActiveOnly) return true;
  const st = String(item.status || '');
  return Boolean(item.enabled) || st === 'error' || st === 'warning';
}

function renderOpsHealthTable() {
  const tbody = document.getElementById('ops-health-tbody');
  const countEl = document.getElementById('ops-filter-count');
  if (!tbody) return;
  tbody.replaceChildren();
  const total = opsIntegrations.length;
  const visible = opsIntegrations.filter(opsMatchesFilter);
  if (countEl) {
    const hiddenCount = total - visible.length;
    countEl.textContent = total
      ? (hiddenCount > 0 ? `Showing ${visible.length} of ${total} (${hiddenCount} disabled hidden)` : `Showing all ${total} integrations`)
      : '';
  }
  if (!total) {
    const tr = document.createElement('tr');
    const td = document.createElement('td');
    td.colSpan = 5;
    td.className = 'ops-time';
    td.textContent = 'No integrations reported.';
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }
  if (!visible.length) {
    const tr = document.createElement('tr');
    const td = document.createElement('td');
    td.colSpan = 5;
    td.className = 'ops-time';
    td.textContent = 'No enabled integrations or issues match the filter. Toggle "Enabled / Issues only" off to view all integrations.';
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }
  for (const item of visible) {
    const tr = document.createElement('tr');
    const webhookPath = OPS_WEBHOOK_PATHS[item.name] || '';
    const deepLink = OPS_DEEP_LINKS[item.name] || null;

    const tdName = document.createElement('td');
    tdName.className = 'ops-name-cell';
    tdName.setAttribute('data-label', 'Integration');
    const strong = document.createElement('span');
    strong.className = 'ops-source-name';
    strong.textContent = item.label || item.name;
    const sub = document.createElement('span');
    sub.className = 'ops-source-sub';
    sub.textContent = webhookPath
      ? `${item.name} · ${webhookPath}`
      : `${item.name} · ${item.category || 'source'}`;
    tdName.append(strong, sub);

    const tdStatus = document.createElement('td');
    tdStatus.setAttribute('data-label', 'Status');
    const badge = document.createElement('span');
    const st = String(item.status || 'disabled');
    badge.className = 'ops-badge ' + st;
    badge.textContent = OPS_BADGE_LABELS[st] || st;
    tdStatus.appendChild(badge);

    const tdTime = document.createElement('td');
    tdTime.className = 'ops-time';
    tdTime.setAttribute('data-label', 'Last run');
    tdTime.textContent = fmtOpsTime(item.last_run_at);

    const tdDetail = document.createElement('td');
    tdDetail.className = 'ops-detail' + (item.last_error ? ' err' : '');
    tdDetail.setAttribute('data-label', 'Detail');
    tdDetail.textContent = item.last_error || item.detail || '—';

    const tdAct = document.createElement('td');
    tdAct.className = 'ops-action-cell';
    tdAct.setAttribute('data-label', 'Action');
    const actGroup = document.createElement('div');
    actGroup.className = 'ops-actions-group';

    if (deepLink) {
      const a = document.createElement('a');
      a.href = deepLink.href;
      a.className = 'ops-link-btn';
      a.textContent = deepLink.label;
      actGroup.appendChild(a);
    }
    if (webhookPath) {
      const copyBtn = document.createElement('button');
      copyBtn.type = 'button';
      copyBtn.className = 'secondary ops-copy-btn';
      copyBtn.textContent = 'Copy webhook';
      copyBtn.title = `Copy ${webhookPath}`;
      copyBtn.setAttribute('aria-label', `Copy webhook URL for ${item.label || item.name}`);
      copyBtn.onclick = () => copyWebhookUrl(webhookPath, copyBtn);
      actGroup.appendChild(copyBtn);
    }
    if (item.can_sync) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'secondary ops-sync-btn';
      btn.textContent = 'Sync now';
      btn.disabled = opsSyncAllBusy || (!item.enabled && item.name !== 'tadoku_canary');
      btn.onclick = () => triggerOpsSync(item.name, btn, item.label || item.name);
      actGroup.appendChild(btn);
    } else if (!deepLink && !webhookPath) {
      const sp = document.createElement('span');
      sp.className = 'ops-source-sub';
      sp.textContent = 'Webhook';
      actGroup.appendChild(sp);
    }

    tdAct.appendChild(actGroup);
    tr.append(tdName, tdStatus, tdTime, tdDetail, tdAct);
    tbody.appendChild(tr);
  }
}

async function triggerOpsSync(name, btn, label) {
  if (opsSyncAllBusy) return;
  const display = label || name;
  const restoreBtn = beginButtonBusy(btn, 'Syncing…', 'Sync now');
  setFormMsg('ops-sync-feedback', `Running sync for ${display}…`, '');
  try {
    const r = await fetch(`/api/ops/sync/${encodeURIComponent(name)}`, { method: 'POST' });
    let j = null;
    try { j = await r.json(); } catch (e) {}
    if (!r.ok) throw new Error((j && j.detail) ? String(j.detail) : `HTTP ${r.status}`);
    if (j && j.ok) {
      setFormMsg('ops-sync-feedback', `${display}: OK — ${j.message || 'Synced'}`, 'ok');
    } else {
      setFormMsg('ops-sync-feedback', `${display}: Failed — ${(j && j.message) || 'Sync failed'}`, 'err');
    }
  } catch (err) {
    setFormMsg('ops-sync-feedback', `${display} sync error: ${err.message}`, 'err');
  } finally {
    restoreBtn();
    await refreshOpsHealth();
  }
}

async function triggerSyncAllEnabled() {
  if (opsSyncAllBusy) return;
  const allBtn = document.getElementById('ops-sync-all-btn');
  const refreshBtn = document.getElementById('ops-health-refresh');
  if (!opsIntegrations.length) {
    await refreshOpsHealth();
  }
  const targets = opsIntegrations.filter(item => item.can_sync && item.enabled);
  if (!targets.length) {
    setFormMsg('ops-sync-feedback', 'No enabled syncable integrations to sync.', 'warn');
    return;
  }
  opsSyncAllBusy = true;
  if (allBtn) {
    allBtn.disabled = true;
    allBtn.textContent = `Syncing 0/${targets.length}…`;
  }
  if (refreshBtn) refreshBtn.disabled = true;
  document.querySelectorAll('.ops-sync-btn').forEach(b => { b.disabled = true; });

  let succeeded = 0;
  const failed = [];
  try {
    for (let i = 0; i < targets.length; i++) {
      const item = targets[i];
      const display = item.label || item.name;
      if (allBtn) allBtn.textContent = `Syncing ${i + 1}/${targets.length}…`;
      setFormMsg('ops-sync-feedback', `Syncing ${i + 1}/${targets.length}: ${display}…`, '');
      try {
        const r = await fetch(`/api/ops/sync/${encodeURIComponent(item.name)}`, { method: 'POST' });
        let j = null;
        try { j = await r.json(); } catch (e) {}
        if (r.ok && j && j.ok) {
          succeeded += 1;
        } else {
          const reason = (j && (j.message || j.detail)) || `HTTP ${r.status}`;
          failed.push(`${display} (${reason})`);
        }
      } catch (err) {
        failed.push(`${display} (${err.message || 'network error'})`);
      }
    }
  } finally {
    opsSyncAllBusy = false;
    if (allBtn) {
      allBtn.disabled = false;
      allBtn.textContent = 'Sync all enabled';
    }
    if (refreshBtn) refreshBtn.disabled = false;
    await refreshOpsHealth();
  }

  if (failed.length === 0) {
    setFormMsg(
      'ops-sync-feedback',
      `Sync all complete: ${succeeded} succeeded, 0 failed.`,
      'ok'
    );
  } else {
    setFormMsg(
      'ops-sync-feedback',
      `Sync all finished: ${succeeded} succeeded, ${failed.length} failed — ${failed.join('; ')}.`,
      'err'
    );
  }
}

async function refreshOpsHealth() {
  const summary = document.getElementById('ops-health-summary');
  const tbody = document.getElementById('ops-health-tbody');
  if (!tbody) return;
  try {
    const r = await fetch('/api/health/integrations');
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const data = await r.json();
    const unhealthy = Number(data.unhealthy_count || 0);
    if (summary) {
      summary.className = 'ops-summary-pill ' + (unhealthy > 0 ? 'err' : 'ok');
      summary.textContent = unhealthy > 0
        ? `${unhealthy} issue${unhealthy === 1 ? '' : 's'} need attention`
        : 'All enabled sources healthy';
    }
    opsIntegrations = Array.isArray(data.integrations) ? data.integrations : [];
    renderOpsHealthTable();
  } catch (err) {
    if (summary) {
      summary.className = 'ops-summary-pill err';
      summary.textContent = 'Health check unavailable';
    }
    opsIntegrations = [];
    tbody.replaceChildren();
    const tr = document.createElement('tr');
    const td = document.createElement('td');
    td.colSpan = 5;
    td.className = 'ops-detail err';
    td.textContent = `Could not load operational health: ${err.message}`;
    tr.appendChild(td);
    tbody.appendChild(tr);
    setFormMsg('ops-sync-feedback', `Could not load operational health: ${err.message}`, 'err');
  }
}

const opsRefreshBtn = document.getElementById('ops-health-refresh');
if (opsRefreshBtn) opsRefreshBtn.onclick = () => refreshOpsHealth();

const opsSyncAllBtn = document.getElementById('ops-sync-all-btn');
if (opsSyncAllBtn) opsSyncAllBtn.onclick = () => triggerSyncAllEnabled();

const opsFilterBtn = document.getElementById('ops-filter-active');
if (opsFilterBtn) {
  opsFilterBtn.onclick = () => {
    opsFilterActiveOnly = !opsFilterActiveOnly;
    opsFilterBtn.setAttribute('aria-pressed', opsFilterActiveOnly ? 'true' : 'false');
    renderOpsHealthTable();
  };
}

/* ── Runtime Settings & Outbound Alerts ── */
const runtimeForm = document.getElementById('runtime-settings-form');
const alertsForm = document.getElementById('alerts-settings-form');

bindDirtyTracking(runtimeForm);
bindDirtyTracking(alertsForm);
bindClearInvalidOnInput(runtimeForm);
bindClearInvalidOnInput(alertsForm);
if (alertsForm && alertsForm.elements.enabled && alertsForm.elements.webhook_url) {
  alertsForm.elements.enabled.addEventListener('change', () => {
    if (!alertsForm.elements.enabled.checked && !(alertsForm.elements.webhook_url.value || '').trim()) {
      clearFieldInvalid(alertsForm.elements.webhook_url);
    }
  });
}

let _lastInvalidTzAnnounced = '';

function setInvalidTzAnnouncement(msg) {
  const el = document.getElementById('tz-invalid-announce');
  if (!el) return;
  if (el.textContent !== msg) el.textContent = msg;
}

function updateTimezonePreview(opts) {
  const fromTick = Boolean(opts && opts.fromTick);
  const preview = document.getElementById('tz-live-preview');
  const input = runtimeForm && runtimeForm.elements && runtimeForm.elements.app_timezone;
  if (!preview || !input) return;
  const tz = (input.value || '').trim();
  if (!tz) {
    preview.className = 'tz-preview';
    preview.textContent = 'Enter an IANA timezone (e.g. America/Los_Angeles, Asia/Tokyo, UTC).';
    if (_lastInvalidTzAnnounced) {
      _lastInvalidTzAnnounced = '';
      setInvalidTzAnnouncement('');
    }
    return;
  }
  try {
    const fmt = new Intl.DateTimeFormat(undefined, {
      timeZone: tz,
      weekday: 'short',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      timeZoneName: 'short',
    });
    preview.className = 'tz-preview ok';
    preview.textContent = `Local time: ${fmt.format(new Date())}`;
    if (_lastInvalidTzAnnounced) {
      _lastInvalidTzAnnounced = '';
      setInvalidTzAnnouncement('');
    }
  } catch (e) {
    const errText = `Invalid IANA timezone: "${tz}"`;
    preview.className = 'tz-preview err';
    preview.textContent = errText;
    if (!fromTick && _lastInvalidTzAnnounced !== tz) {
      _lastInvalidTzAnnounced = tz;
      setInvalidTzAnnouncement(errText);
    }
  }
}

if (runtimeForm && runtimeForm.elements.app_timezone) {
  runtimeForm.elements.app_timezone.addEventListener('input', () => updateTimezonePreview({ fromTick: false }));
  runtimeForm.elements.app_timezone.addEventListener('change', () => updateTimezonePreview({ fromTick: false }));
}
setInterval(() => {
  if (!document.hidden) updateTimezonePreview({ fromTick: true });
}, 1000);

function fillAlertsLastState(data) {
  const stEl = document.getElementById('alerts-last-state');
  if (!stEl || !data || !data.alerts_state) return;
  const s = data.alerts_state;
  if (s.last_error) stEl.textContent = `Last alert error (${s.last_source || 'alert'}): ${s.last_error}`;
  else if (s.last_sent_at) stEl.textContent = `Last alert delivered at ${fmtOpsTime(s.last_sent_at)} (${s.last_source || 'ops'}).`;
  else stEl.textContent = 'No alerts sent yet.';
}

function fillRuntimeSettings(data, opts = {}) {
  const applyRuntime = opts.runtime !== false;
  const applyAlerts = opts.alerts !== false;
  if (applyRuntime && runtimeForm) {
    const ov = data.overrides || {};
    const def = data.defaults || {};
    for (const field of ['plex_url', 'jellyfin_url', 'tautulli_url']) {
      const el = runtimeForm.elements[field];
      if (!el) continue;
      el.value = ov[field] || '';
      if (def[field]) el.placeholder = def[field];
    }
    if (runtimeForm.elements.app_timezone) {
      runtimeForm.elements.app_timezone.value = data.app_timezone || 'UTC';
    }
    updateTimezonePreview();
    markFormClean(runtimeForm);
  }
  if (applyAlerts && alertsForm && data.alerts) {
    const a = data.alerts;
    if (alertsForm.elements.enabled) alertsForm.elements.enabled.checked = Boolean(a.enabled);
    if (alertsForm.elements.webhook_url) alertsForm.elements.webhook_url.value = a.webhook_url || '';
    if (alertsForm.elements.provider) alertsForm.elements.provider.value = a.provider || 'auto';
    if (alertsForm.elements.cooldown_minutes) alertsForm.elements.cooldown_minutes.value = String(a.cooldown_minutes || 60);
    for (const flag of ['notify_tadoku_auth', 'notify_tadoku_canary', 'notify_integrations', 'notify_submit_failures']) {
      if (alertsForm.elements[flag]) alertsForm.elements[flag].checked = a[flag] !== false;
    }
    markFormClean(alertsForm);
    syncSettingsFold('fold-settings-alerts', 'fold-alerts-state', Boolean(a.enabled), a.enabled ? 'Enabled' : 'Disabled');
  }
  fillAlertsLastState(data);
}

async function loadRuntimeSettings() {
  try {
    const r = await fetch('/api/settings/runtime');
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const data = await r.json();
    fillRuntimeSettings(data, { runtime: true, alerts: true });
  } catch (err) {
    setFormMsg('runtime-settings-message', `Could not load runtime settings: ${err.message}`, 'err');
  }
}

async function refreshAlertsStateOnly() {
  try {
    const r = await fetch('/api/settings/runtime');
    if (!r.ok) return;
    const data = await r.json();
    fillAlertsLastState(data);
  } catch (e) {}
}

const runtimeResetUrlsBtn = document.getElementById('runtime-reset-urls-btn');
if (runtimeResetUrlsBtn && runtimeForm) {
  runtimeResetUrlsBtn.onclick = () => {
    let anyChanged = false;
    for (const field of ['plex_url', 'jellyfin_url', 'tautulli_url']) {
      const el = runtimeForm.elements[field];
      if (el) clearFieldInvalid(el);
      if (el && el.value !== '') {
        el.value = '';
        anyChanged = true;
      }
    }
    const dirty = updateFormDirty(runtimeForm);
    if (anyChanged || dirty) {
      setFormMsg(
        'runtime-settings-message',
        'URL fields reset to defaults — click Save settings to apply.',
        'warn'
      );
    } else {
      setFormMsg('runtime-settings-message', 'URLs are already set to defaults.', '');
    }
  };
}

if (runtimeForm) {
  runtimeForm.onsubmit = async ev => {
    ev.preventDefault();
    const btn = document.getElementById('runtime-save-btn');
    if (btn && btn.disabled) return;
    const urlFields = [
      ['plex_url', 'Plex URL'],
      ['jellyfin_url', 'Jellyfin URL'],
      ['tautulli_url', 'Tautulli URL'],
    ];
    let firstInvalidEl = null;
    let firstError = '';
    const body = {};
    for (const [name, label] of urlFields) {
      const el = runtimeForm.elements[name];
      clearFieldInvalid(el);
      const check = validateHttpUrl(el ? el.value : '', { required: false, label });
      if (!check.ok) {
        setFieldInvalid(el);
        if (!firstInvalidEl) {
          firstInvalidEl = el;
          firstError = check.error;
        }
      } else {
        body[name] = check.value;
      }
    }
    const tzEl = runtimeForm.elements.app_timezone;
    clearFieldInvalid(tzEl);
    const tzCheck = validateIanaTimezone(tzEl ? tzEl.value : '');
    if (!tzCheck.ok) {
      setFieldInvalid(tzEl);
      if (!firstInvalidEl) {
        firstInvalidEl = tzEl;
        firstError = tzCheck.error;
      }
    } else {
      body.app_timezone = tzCheck.value;
    }
    if (firstError) {
      setFormMsg('runtime-settings-message', firstError, 'err');
      if (firstInvalidEl && typeof firstInvalidEl.focus === 'function') firstInvalidEl.focus();
      return;
    }
    const restoreBtn = beginButtonBusy(btn, 'Saving…', 'Save settings');
    setFormMsg('runtime-settings-message', 'Saving…', '');
    try {
      const r = await fetch('/api/settings/runtime', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const j = await r.json();
      if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : 'Could not save runtime settings');
      fillRuntimeSettings(j, { runtime: true, alerts: false });
      for (const [cls, key] of [['plex', 'plex_url'], ['jellyfin', 'jellyfin_url'], ['tautulli', 'tautulli_url']]) {
        if (j[key]) document.querySelectorAll(`.tool-btn.${cls}`).forEach(a => { a.href = j[key]; });
      }
      setFormMsg('runtime-settings-message', 'Saved. Sidebar links and timezone updated immediately.', 'ok');
    } catch (err) {
      setFormMsg('runtime-settings-message', err.message || 'Could not save runtime settings', 'err');
    } finally {
      restoreBtn();
    }
  };
}

function collectAlertsPayload() {
  return {
    enabled: Boolean(alertsForm.elements.enabled.checked),
    webhook_url: (alertsForm.elements.webhook_url.value || '').trim(),
    provider: alertsForm.elements.provider.value || 'auto',
    cooldown_minutes: Number(alertsForm.elements.cooldown_minutes.value || 60),
    notify_tadoku_auth: Boolean(alertsForm.elements.notify_tadoku_auth.checked),
    notify_tadoku_canary: Boolean(alertsForm.elements.notify_tadoku_canary.checked),
    notify_integrations: Boolean(alertsForm.elements.notify_integrations.checked),
    notify_submit_failures: Boolean(alertsForm.elements.notify_submit_failures.checked),
  };
}

if (alertsForm) {
  alertsForm.onsubmit = async ev => {
    ev.preventDefault();
    const btn = document.getElementById('alerts-save-btn');
    if (btn && btn.disabled) return;
    const enabled = Boolean(alertsForm.elements.enabled && alertsForm.elements.enabled.checked);
    const whEl = alertsForm.elements.webhook_url;
    const cdEl = alertsForm.elements.cooldown_minutes;
    clearFieldInvalid(whEl);
    clearFieldInvalid(cdEl);
    let firstInvalidEl = null;
    let firstError = '';
    const whCheck = validateHttpUrl(whEl ? whEl.value : '', { required: enabled, label: 'Webhook URL' });
    if (!whCheck.ok) {
      setFieldInvalid(whEl);
      firstInvalidEl = whEl;
      firstError = enabled && !(whEl && (whEl.value || '').trim())
        ? 'Webhook URL is required when outbound failure alerts are enabled.'
        : whCheck.error;
    }
    const cdRaw = (cdEl && cdEl.value != null ? String(cdEl.value) : '').trim();
    const cdNum = Number(cdRaw);
    if (!cdRaw || !Number.isInteger(cdNum) || cdNum < 1 || cdNum > 10080) {
      setFieldInvalid(cdEl);
      if (!firstInvalidEl) {
        firstInvalidEl = cdEl;
        firstError = 'Cooldown must be a whole number between 1 and 10080 minutes.';
      }
    }
    if (firstError) {
      setFormMsg('alerts-settings-message', firstError, 'err');
      if (firstInvalidEl && typeof firstInvalidEl.focus === 'function') firstInvalidEl.focus();
      return;
    }
    const restoreBtn = beginButtonBusy(btn, 'Saving…', 'Save alerts');
    setFormMsg('alerts-settings-message', 'Saving alerts…', '');
    try {
      const r = await fetch('/api/settings/runtime', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ alerts: collectAlertsPayload() }),
      });
      const j = await r.json();
      if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : 'Could not save alerts');
      fillRuntimeSettings(j, { runtime: false, alerts: true });
      setFormMsg('alerts-settings-message', 'Alert settings saved.', 'ok');
    } catch (err) {
      setFormMsg('alerts-settings-message', err.message || 'Could not save alerts', 'err');
    } finally {
      restoreBtn();
    }
  };
}

const alertsTestBtn = document.getElementById('alerts-test-btn');
if (alertsTestBtn) {
  alertsTestBtn.onclick = async () => {
    if (alertsTestBtn.disabled) return;
    const restoreBtn = beginButtonBusy(alertsTestBtn, 'Sending…', 'Send test alert');
    const dirty = isFormDirty(alertsForm);
    setFormMsg(
      'alerts-settings-message',
      dirty ? 'Sending test alert with unsaved values…' : 'Sending test alert…',
      ''
    );
    try {
      const reqInit = { method: 'POST' };
      if (alertsForm && dirty) {
        reqInit.headers = { 'Content-Type': 'application/json' };
        reqInit.body = JSON.stringify({ alerts: collectAlertsPayload() });
      }
      const r = await fetch('/api/alerts/test', reqInit);
      let j = null;
      try { j = await r.json(); } catch (e) {}
      if (!r.ok || !j || !j.ok) {
        throw new Error((j && (j.error || j.detail)) || `Test alert failed (HTTP ${r.status})`);
      }
      const baseMsg = `Test alert sent via ${j.provider || 'webhook'} (HTTP ${j.status_code || 200}).`;
      const finalMsg = dirty
        ? `${baseMsg} Tested unsaved values — click Save alerts to persist.`
        : baseMsg;
      setFormMsg('alerts-settings-message', finalMsg, 'ok');
      if (!dirty) {
        await refreshAlertsStateOnly();
      }
    } catch (err) {
      setFormMsg('alerts-settings-message', err.message || 'Test alert failed', 'err');
    } finally {
      restoreBtn();
    }
  };
}

refreshOpsHealth();
loadRuntimeSettings();

/* ── YouTube Filters & Channel Rules ── */
const ytRulesForm = document.getElementById('yt-rules-form');
bindDirtyTracking(ytRulesForm);

function ytLabelLookup(labels, cid) {
  if (!labels || !cid) return '';
  const low = String(cid).toLowerCase();
  for (const [k, v] of Object.entries(labels)) {
    if (String(k).toLowerCase() === low && v) return String(v);
  }
  return '';
}

function ytSetMsg(text, tone = '', opts = null) {
  setFormMsg('yt-rules-message', text, tone, opts);
}

async function ytMutateChannel(payload, btn) {
  if (btn) {
    btn.disabled = true;
    btn.setAttribute('aria-busy', 'true');
  }
  ytSetMsg('Updating channel rule…', '');
  try {
    const r = await fetch('/api/settings/youtube-channel-rule', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const j = await r.json();
    if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : `HTTP ${r.status}`);
    if (j.rules) renderYoutubeRules(j.rules, { updateForm: false });
    const label = j.channel_title || j.channel_id || payload.channel_id;
    if (payload.action === 'block') {
      const skipped = Number(j.skipped_count || 0);
      const skipNote = skipped === 1
        ? '1 pending Inbox video skipped'
        : `${skipped} pending Inbox videos skipped`;
      const msgOpts = skipped > 0 ? { link: { href: '/queue', text: 'Review Inbox →' } } : null;
      ytSetMsg(`Blocked ${label} · ${skipNote}.`, 'ok', msgOpts);
    } else {
      const verb = { trust: 'Trusted', allow: 'Allowlisted', clear: 'Removed' }[payload.action] || 'Updated';
      ytSetMsg(`${verb} ${label}.`, 'ok');
    }
    return true;
  } catch (err) {
    ytSetMsg(err.message || 'Could not update channel rule', 'err');
    return false;
  } finally {
    if (btn) {
      btn.disabled = false;
      if (typeof btn.removeAttribute === 'function') btn.removeAttribute('aria-busy');
      else if (btn.attrs) delete btn.attrs['aria-busy'];
    }
  }
}

function makeYtChip({ channelId, title, chipClass, actionLabel, onAction, extraText }) {
  const chip = document.createElement('span');
  chip.className = 'yt-chip' + (chipClass ? ` ${chipClass}` : '');
  if (title && title !== channelId) {
    const lbl = document.createElement('span');
    lbl.className = 'yt-chip-label';
    lbl.textContent = title;
    chip.appendChild(lbl);
  }
  const idEl = document.createElement('span');
  idEl.className = 'yt-chip-id';
  idEl.textContent = channelId;
  chip.appendChild(idEl);
  if (extraText) {
    const meta = document.createElement('span');
    meta.className = 'yt-chip-id';
    meta.textContent = `· ${extraText}`;
    chip.appendChild(meta);
  }
  if (actionLabel && onAction) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'secondary yt-chip-act';
    btn.textContent = actionLabel;
    btn.onclick = () => onAction(btn);
    chip.appendChild(btn);
  }
  return chip;
}

function renderYoutubeRules(data, opts = {}) {
  if (!data) return;
  const updateForm = opts.updateForm !== false;
  if (updateForm && ytRulesForm) {
    if (ytRulesForm.elements.require_japanese) ytRulesForm.elements.require_japanese.checked = Boolean(data.require_japanese);
    if (ytRulesForm.elements.skip_music) ytRulesForm.elements.skip_music.checked = Boolean(data.skip_music);
    if (ytRulesForm.elements.history_manual_auto_ready) ytRulesForm.elements.history_manual_auto_ready.checked = data.history_manual_auto_ready !== false;
    const sel = ytRulesForm.elements.tadoku_default;
    if (sel) {
      const yamlDef = (data.yaml_defaults && data.yaml_defaults.tadoku_default) || 'pending';
      const firstOpt = sel.querySelector('option[value=""]');
      if (firstOpt) firstOpt.textContent = `Use YAML default (${yamlDef})`;
      sel.value = typeof data.tadoku_default_override === 'string' ? data.tadoku_default_override : '';
    }
    if (ytRulesForm.elements.viewer_allowlist) {
      ytRulesForm.elements.viewer_allowlist.value = Array.isArray(data.viewer_allowlist) ? data.viewer_allowlist.join(', ') : '';
    }
    markFormClean(ytRulesForm);
  }
  const labels = data.channel_labels || {};
  const trusted = Array.isArray(data.trusted_channels) ? data.trusted_channels : [];
  const trustedSet = new Set(trusted.map(t => String(t.channel_id || '').toLowerCase()));
  const blocked = Array.isArray(data.channel_blocklist) ? data.channel_blocklist : [];
  const allowed = Array.isArray(data.channel_allowlist) ? data.channel_allowlist : [];
  const learnedDetails = Array.isArray(data.learned_jp_channel_details)
    ? data.learned_jp_channel_details
    : (Array.isArray(data.learned_jp_channels) ? data.learned_jp_channels.map(cid => ({ channel_id: cid, title: ytLabelLookup(labels, cid), pushed_count: 0 })) : []);

  const trustedRoot = document.getElementById('yt-trusted-list');
  if (trustedRoot) {
    trustedRoot.replaceChildren();
    if (!trusted.length) {
      const p = document.createElement('span'); p.className = 'yt-empty'; p.textContent = 'No trusted channels yet.'; trustedRoot.appendChild(p);
    } else {
      for (const tc of trusted) {
        const cid = String(tc.channel_id || '');
        const title = String(tc.title || '') || ytLabelLookup(labels, cid);
        trustedRoot.appendChild(makeYtChip({
          channelId: cid,
          title,
          chipClass: 'is-trusted',
          actionLabel: 'Remove',
          onAction: btn => ytMutateChannel({ channel_id: cid, action: 'clear' }, btn),
        }));
      }
    }
  }

  const blockedRoot = document.getElementById('yt-blocked-list');
  if (blockedRoot) {
    blockedRoot.replaceChildren();
    if (!blocked.length) {
      const p = document.createElement('span'); p.className = 'yt-empty'; p.textContent = 'No blocked channels.'; blockedRoot.appendChild(p);
    } else {
      for (const cid of blocked) {
        const title = ytLabelLookup(labels, cid);
        blockedRoot.appendChild(makeYtChip({
          channelId: cid,
          title,
          chipClass: 'is-blocked',
          actionLabel: 'Unblock',
          onAction: btn => ytMutateChannel({ channel_id: cid, action: 'clear' }, btn),
        }));
      }
    }
  }

  const allowRoot = document.getElementById('yt-allow-list');
  if (allowRoot) {
    allowRoot.replaceChildren();
    if (!allowed.length) {
      const p = document.createElement('span'); p.className = 'yt-empty'; p.textContent = 'Empty (all non-blocked channels allowed).'; allowRoot.appendChild(p);
    } else {
      for (const cid of allowed) {
        const title = ytLabelLookup(labels, cid);
        allowRoot.appendChild(makeYtChip({
          channelId: cid,
          title,
          actionLabel: 'Remove',
          onAction: btn => ytMutateChannel({ channel_id: cid, action: 'clear' }, btn),
        }));
      }
    }
  }

  const learnedRoot = document.getElementById('yt-learned-list');
  if (learnedRoot) {
    learnedRoot.replaceChildren();
    if (!learnedDetails.length) {
      const p = document.createElement('span'); p.className = 'yt-empty'; p.textContent = 'No learned JP channels yet (push 2+ Japanese YouTube logs from a channel).'; learnedRoot.appendChild(p);
    } else {
      for (const item of learnedDetails) {
        const cid = String(item.channel_id || '');
        const title = String(item.title || '') || ytLabelLookup(labels, cid);
        const alreadyTrusted = trustedSet.has(cid.toLowerCase());
        const countLabel = item.pushed_count ? `${item.pushed_count} pushed` : '';
        learnedRoot.appendChild(makeYtChip({
          channelId: cid,
          title,
          chipClass: alreadyTrusted ? 'is-trusted' : '',
          extraText: alreadyTrusted ? (countLabel ? `${countLabel} · Trusted` : 'Trusted') : countLabel,
          actionLabel: alreadyTrusted ? null : 'Promote to Trusted',
          onAction: alreadyTrusted ? null : (btn => ytMutateChannel({ channel_id: cid, channel_title: title, action: 'trust' }, btn)),
        }));
      }
    }
  }
}

async function loadYoutubeRules() {
  try {
    const r = await fetch('/api/settings/youtube-rules');
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const data = await r.json();
    renderYoutubeRules(data, { updateForm: true });
  } catch (err) {
    ytSetMsg(`Could not load YouTube rules: ${err.message}`, 'err');
  }
}

if (ytRulesForm) {
  ytRulesForm.onsubmit = async ev => {
    ev.preventDefault();
    const btn = document.getElementById('yt-rules-save-btn');
    if (btn && btn.disabled) return;
    const restoreBtn = beginButtonBusy(btn, 'Saving…', 'Save YouTube rules');
    ytSetMsg('Saving YouTube rules…', '');
    const rawViewers = (ytRulesForm.elements.viewer_allowlist.value || '').split(/[\n,]+/).map(s => s.trim()).filter(Boolean);
    const body = {
      require_japanese: Boolean(ytRulesForm.elements.require_japanese.checked),
      skip_music: Boolean(ytRulesForm.elements.skip_music.checked),
      history_manual_auto_ready: Boolean(ytRulesForm.elements.history_manual_auto_ready.checked),
      tadoku_default: ytRulesForm.elements.tadoku_default.value || '',
      viewer_allowlist: rawViewers,
    };
    try {
      const r = await fetch('/api/settings/youtube-rules', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const j = await r.json();
      if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : `HTTP ${r.status}`);
      renderYoutubeRules(j, { updateForm: true });
      ytSetMsg('YouTube rules saved.', 'ok');
    } catch (err) {
      ytSetMsg(err.message || 'Could not save YouTube rules', 'err');
    } finally {
      restoreBtn();
    }
  };
}

const ytRefreshBtn = document.getElementById('yt-rules-refresh');
if (ytRefreshBtn) ytRefreshBtn.onclick = () => loadYoutubeRules();

for (const [btnId, idInputId, titleInputId, action] of [
  ['yt-add-trusted-btn', 'yt-add-trusted-id', 'yt-add-trusted-title', 'trust'],
  ['yt-add-allow-btn', 'yt-add-allow-id', 'yt-add-allow-title', 'allow'],
]) {
  const btn = document.getElementById(btnId);
  if (btn) {
    btn.onclick = async () => {
      const idEl = document.getElementById(idInputId);
      const titleEl = document.getElementById(titleInputId);
      const cid = (idEl && idEl.value || '').trim();
      const title = (titleEl && titleEl.value || '').trim();
      if (!cid) {
        ytSetMsg('Enter a channel ID (UC… or @handle).', 'err');
        if (idEl) idEl.focus();
        return;
      }
      const ok = await ytMutateChannel({ channel_id: cid, channel_title: title, action, skip_pending: false }, btn);
      if (ok) {
        if (idEl) idEl.value = '';
        if (titleEl) titleEl.value = '';
      }
    };
  }
}

/* 2-step arming for blocking a YouTube channel (also skips pending Inbox videos) */
let _ytBlockArmedCid = '';
let _ytBlockArmTimer = null;
const ytBlockBtn = document.getElementById('yt-add-blocked-btn');
const ytBlockIdEl = document.getElementById('yt-add-blocked-id');
const ytBlockTitleEl = document.getElementById('yt-add-blocked-title');

function resetYtBlockArm() {
  _ytBlockArmedCid = '';
  if (_ytBlockArmTimer) {
    clearTimeout(_ytBlockArmTimer);
    _ytBlockArmTimer = null;
  }
  if (ytBlockBtn) {
    ytBlockBtn.classList.remove('is-armed');
    ytBlockBtn.textContent = 'Block channel';
  }
}

if (ytBlockIdEl) {
  ytBlockIdEl.addEventListener('input', () => {
    if (_ytBlockArmedCid && (ytBlockIdEl.value || '').trim() !== _ytBlockArmedCid) {
      resetYtBlockArm();
    }
  });
}

if (ytBlockBtn) {
  ytBlockBtn.onclick = async () => {
    const cid = (ytBlockIdEl && ytBlockIdEl.value || '').trim();
    const title = (ytBlockTitleEl && ytBlockTitleEl.value || '').trim();
    if (!cid) {
      resetYtBlockArm();
      ytSetMsg('Enter a channel ID (UC… or @handle).', 'err');
      if (ytBlockIdEl) ytBlockIdEl.focus();
      return;
    }
    if (_ytBlockArmedCid !== cid) {
      resetYtBlockArm();
      _ytBlockArmedCid = cid;
      ytBlockBtn.classList.add('is-armed');
      ytBlockBtn.textContent = 'Confirm block & skip pending';
      ytSetMsg(
        `Blocking "${title || cid}" will also skip any pending Inbox videos from this channel. Click again to confirm.`,
        'warn'
      );
      _ytBlockArmTimer = setTimeout(() => resetYtBlockArm(), 8000);
      return;
    }
    resetYtBlockArm();
    const ok = await ytMutateChannel(
      { channel_id: cid, channel_title: title, action: 'block', skip_pending: true },
      ytBlockBtn
    );
    if (ok) {
      if (ytBlockIdEl) ytBlockIdEl.value = '';
      if (ytBlockTitleEl) ytBlockTitleEl.value = '';
    }
  };
}

loadYoutubeRules();

/* ── Local AI & Title Matching (existing behavior preserved) ── */
const aiForm = document.getElementById('ai-settings-form');
bindDirtyTracking(aiForm);

let aiState = null, aiFormDigest = null, aiLoading = false;

function fillAISettings(data) {
  for (const [key, value] of Object.entries(data.options)) aiForm.elements[key].checked = value;
  const worker = data.worker;
  aiFormDigest = worker.config_digest;
  document.getElementById('ai-model-fields').disabled = !worker.online || !worker.settings_supported || !worker.config;
  if (worker.config) {
    for (const [key, value] of Object.entries(worker.config)) {
      if (aiForm.elements[key]) aiForm.elements[key].value = value;
    }
  }
  document.getElementById('ai-model-help').textContent = worker.online && worker.settings_supported
    ? 'Settings apply without an app restart; saving does not start a model job.'
    : 'Native worker offline or settings unavailable. You can still save app switches; model settings require the native worker.';
  aiForm.querySelector('button[type=submit]').disabled = false;
  markFormClean(aiForm);
  const aiAnyActive = Boolean(
    (data.options && (data.options.local_ai_enabled || data.options.web_enabled || data.options.auto_suggest_enabled))
    || (worker && worker.online)
  );
  syncSettingsFold('fold-settings-local-ai', 'fold-ai-state', aiAnyActive, aiAnyActive ? 'Active' : 'Disabled');
}

async function refreshAISettings(fill = false) {
  if (aiLoading) return;
  aiLoading = true;
  try {
    const r = await fetch('/api/settings/local-ai');
    if (!r.ok) throw new Error('Could not load local AI settings');
    const data = await r.json();
    aiState = data;
    if (fill) fillAISettings(data);
    const w = data.worker;
    document.getElementById('ai-worker-state').textContent = !w.online
      ? 'Native worker offline'
      : w.busy
        ? 'Native worker: comparing candidates'
        : !w.enabled
          ? 'Native worker disabled'
          : 'Native worker idle — models unload after each job';
    document.getElementById('ai-activity-scope').textContent = data.activity_scope;
    const events = [...data.activity];
    for (const e of w.activity || []) {
      let text = e.available
        ? `Completed local model job: ${e.suggestions} suggestions.`
        : `Local model job declined or stopped: ${e.reason || 'unavailable'}.`;
      if (e.seconds != null) text += ` ${Number(e.seconds).toFixed(1)}s.`;
      if (e.peak_rss_gib != null) text += ` Peak memory ${Number(e.peak_rss_gib).toFixed(2)} GiB.`;
      events.push({ at: e.at, kind: 'native worker', message: text });
    }
    events.sort((a, b) => b.at - a.at);
    const list = document.getElementById('ai-activity');
    list.replaceChildren();
    syncSettingsFold('fold-settings-ai-activity', 'fold-activity-state', events.length > 0 || Boolean(w && w.busy), events.length ? `${events.length} event${events.length === 1 ? '' : 's'}` : 'Idle');
    if (!events.length) {
      const li = document.createElement('li');
      li.className = 'muted';
      li.textContent = 'No work recorded yet. Queue title lookups and requested model comparisons will appear here.';
      list.appendChild(li);
    }
    for (const event of events.slice(0, 30)) {
      const li = document.createElement('li');
      const meta = document.createElement('small');
      const message = document.createElement('span');
      meta.textContent = `${new Date(event.at * 1000).toLocaleTimeString()} · ${event.kind}`;
      message.textContent = event.message;
      li.append(meta, message);
      list.appendChild(li);
    }
  } catch (err) {
    setFormMsg('ai-settings-message', err.message || 'Could not load local AI settings', 'err');
  } finally {
    aiLoading = false;
  }
}

aiForm.onsubmit = async event => {
  event.preventDefault();
  const button = aiForm.querySelector('button[type=submit]');
  if (button && button.disabled) return;
  const restoreBtn = beginButtonBusy(button, 'Saving…', 'Save settings');
  setFormMsg('ai-settings-message', 'Saving…', '');
  const body = {};
  for (const key of ['local_ai_enabled', 'web_enabled', 'auto_suggest_enabled']) {
    body[key] = aiForm.elements[key].checked;
  }
  if (!document.getElementById('ai-model-fields').disabled) {
    body.worker_config = {};
    for (const key of ['model_path', 'query_prefix', 'document_prefix']) {
      body.worker_config[key] = aiForm.elements[key].value;
    }
    body.worker_config.minimum_similarity = Number(aiForm.elements.minimum_similarity.value);
    body.expected_worker_config = aiFormDigest;
  }
  try {
    const r = await fetch('/api/settings/local-ai', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const value = await r.json();
    if (!r.ok) throw new Error(typeof value.detail === 'string' ? value.detail : 'Settings were rejected. Check the fields.');
    aiState = value;
    fillAISettings(value);
    if (button) button.disabled = true;
    setFormMsg('ai-settings-message', 'Settings saved. Refresh an open queue tab to apply its automatic-suggestion option.', 'ok');
    await refreshAISettings(false);
  } catch (err) {
    setFormMsg('ai-settings-message', err.message || 'Could not save settings', 'err');
  } finally {
    restoreBtn();
  }
};

const _settingsFoldInitDone = new Set();
function syncSettingsFold(foldId, stateId, shouldOpen, label) {
  const stEl = document.getElementById(stateId);
  if (stEl) stEl.textContent = label || '';
  const fold = document.getElementById(foldId);
  if (!fold || _settingsFoldInitDone.has(foldId)) return;
  _settingsFoldInitDone.add(foldId);
  const hash = (typeof window !== 'undefined' && window.location && window.location.hash) ? window.location.hash.slice(1) : '';
  const targetSectionId = foldId.replace(/^fold-/, '');
  if (hash && hash === targetSectionId) {
    fold.open = true;
    return;
  }
  fold.open = Boolean(shouldOpen);
}
function openSettingsFoldForHash(hashStr) {
  const targetId = String(hashStr || '').replace(/^#/, '');
  if (!targetId) return;
  const fold = document.getElementById('fold-' + targetId);
  if (fold) fold.open = true;
}
if (typeof document !== 'undefined' && typeof document.querySelectorAll === 'function') {
  document.querySelectorAll('.settings-jump-link').forEach(link => {
    if (typeof link.addEventListener === 'function') {
      link.addEventListener('click', () => openSettingsFoldForHash(link.getAttribute('href')));
    }
  });
}
if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
  window.addEventListener('hashchange', () => openSettingsFoldForHash(window.location && window.location.hash));
}

document.getElementById('ai-refresh').onclick = () => refreshAISettings(false);
setInterval(() => {
  if (!document.hidden && document.getElementById('ai-live').checked) refreshAISettings(false);
}, 4000);
refreshAISettings(true);

fetch('/api/tadoku/settings').then(r => r.ok ? r.json() : null).then(s => {
  const el = document.getElementById('settings-tadoku-state');
  if (!el || !s) return;
  const st = (s.session_status === 'ok' || s.session_status === 'valid')
    ? 'Session active'
    : s.session_status === 'expired'
      ? 'Session expired — refresh on Inbox'
      : 'Configure on Inbox';
  el.textContent = `${st} · ${s.contest?.name || 'No contest'}`;
}).catch(() => {});
"""

