"""Operational health, manual sync hub, runtime settings, outbound alerts, and local AI settings."""

SETTINGS_CSS = """
.ai-settings .settings-card {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  padding: 1rem 1.15rem;
  margin: 0.9rem 0;
}
.ai-settings .settings-card h2 {
  margin: 0 0 0.65rem;
  font-size: 1rem;
  letter-spacing: -0.01em;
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
.ai-settings .switch input { width: 1.15rem; height: 1.15rem; min-width: 1.15rem; min-height: 0; margin: 0; }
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
.ai-settings .settings-row { display: flex; flex-wrap: wrap; align-items: center; gap: 0.65rem 1rem; margin: 0.5rem 0; }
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
.ai-settings .ops-sync-btn {
  padding: 0.28rem 0.65rem;
  min-height: 2rem;
  font-size: var(--text-xs);
  white-space: nowrap;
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
@media (max-width: 768px), (pointer: coarse) {
  .ai-settings input:not([type="checkbox"]),
  .ai-settings select { font-size: 16px; min-height: var(--hit); }
  .ai-settings .settings-card { padding: 0.85rem 0.9rem; }
}
"""

SETTINGS_BODY = """
<main id="main" class="page page-narrow ai-settings" tabindex="-1">
  <div class="mast">
    <h1>Settings</h1>
    <div class="meta">Operational health · manual sync · runtime settings · failure alerts · local AI</div>
  </div>

  <section class="settings-card" aria-labelledby="ops-health-heading">
    <div class="card-head">
      <h2 id="ops-health-heading">Operational Health &amp; Manual Sync Hub</h2>
      <div class="settings-row" style="margin:0">
        <span id="ops-health-summary" class="ops-summary-pill" role="status">Checking integrations…</span>
        <button type="button" class="secondary" id="ops-health-refresh">Refresh status</button>
      </div>
    </div>
    <p class="hint" id="ops-sync-feedback" role="status" aria-live="polite" style="margin-top:0">Live status across Tadoku, Google Sheets, and all configured integrations. Trigger an on-demand sync for any poll source below.</p>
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

  <section class="settings-card" aria-labelledby="runtime-settings-heading">
    <h2 id="runtime-settings-heading">Runtime Settings &amp; Remote Tool Links</h2>
    <p class="hint">Set Tailscale or LAN URLs for sidebar links and choose your local IANA timezone for Dashboard rollups &amp; streaks. Changes apply immediately without restarting Docker; leave a URL blank to use its default.</p>
    <form id="runtime-settings-form">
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
          <input type="text" name="app_timezone" list="tz-suggestions" maxlength="128" placeholder="America/Los_Angeles">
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
        </label>
      </div>
      <div class="settings-row">
        <button type="submit" class="primary" id="runtime-save-btn">Save settings</button>
        <span id="runtime-settings-message" class="hint" style="margin:0" role="status" aria-live="polite"></span>
      </div>
    </form>
  </section>

  <section class="settings-card" aria-labelledby="alerts-settings-heading">
    <h2 id="alerts-settings-heading">Outbound Failure Alerts</h2>
    <p class="hint">Get notified via Discord webhook, ntfy topic, or a generic JSON webhook when scheduled jobs, Tadoku auth, or upstream canaries fail. Duplicate failures are deduplicated within the cooldown window.</p>
    <form id="alerts-settings-form">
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
        <span id="alerts-settings-message" class="hint" style="margin:0" role="status" aria-live="polite"></span>
      </div>
    </form>
  </section>

  <section class="settings-card" aria-labelledby="local-ai-heading">
    <h2 id="local-ai-heading">Local AI &amp; Title Matching</h2>
    <details class="help-fold" style="margin:0 0 0.85rem">
      <summary>How Provider lookup &amp; local matching work</summary>
      <div class="help-body">
        <ul class="tips">
          <li><b>Provider lookup:</b> sends a search title to AniList (anime/manga) or Jiten (other supported media) to compare provider titles and aliases. Automatic queue suggestions use this step.</li>
          <li><b>Optional local comparison:</b> when requested, the installed embedding encoder compares candidates locally without web access or chat inference.</li>
          <li><b>GSM matching:</b> compares source names with stored game names locally; accepted aliases apply to future uploads.</li>
          <li><b>Acceptance:</b> saves a source-title mapping for unsent and future exports without altering already-sent Tadoku logs.</li>
        </ul>
      </div>
    </details>
    <form id="ai-settings-form">
      <label class="switch"><input type="checkbox" name="local_ai_enabled"> Enable local AI comparison</label>
      <label class="switch"><input type="checkbox" name="web_enabled"> Enable title provider lookup</label>
      <p class="hint">Sends search title and medium to AniList or Jiten.</p>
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
        <span id="ai-settings-message" class="hint" style="margin:0" role="status" aria-live="polite"></span>
      </div>
    </form>
  </section>

  <section class="settings-card" aria-labelledby="ai-activity-heading">
    <h2 id="ai-activity-heading">Recent activity</h2>
    <p id="ai-worker-state" role="status">Checking native worker…</p>
    <p class="hint">The model runs only for requested comparisons and unloads afterward.</p>
    <div class="settings-row">
      <button type="button" class="secondary" id="ai-refresh">Refresh activity</button>
      <label class="switch" style="margin:0"><input type="checkbox" id="ai-live" checked> Live updates</label>
    </div>
    <p class="hint" id="ai-activity-scope"></p>
    <ul class="activity" id="ai-activity" aria-label="Recent provider and local model work"></ul>
  </section>

  <section class="settings-card" aria-labelledby="integrations-heading">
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
      <a class="settings-link-card" href="/api/backup" download>
        <strong>Download SQLite backup</strong>
        <span>Snapshot local immersion database</span>
      </a>
    </div>
  </section>
</main>
"""

SETTINGS_JS = r"""
/* ── Operational Health & Manual Sync Hub ── */
function fmtOpsTime(iso){
  if(!iso)return '—';
  const d=new Date(iso);
  if(Number.isNaN(d.getTime()))return String(iso);
  return d.toLocaleString(undefined,{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'});
}
const OPS_BADGE_LABELS={healthy:'Healthy',warning:'Warning',error:'Error',disabled:'Disabled',unconfigured:'Unconfigured'};
async function triggerOpsSync(name,btn){
  const fb=document.getElementById('ops-sync-feedback');
  if(btn)btn.disabled=true;
  const orig=btn?btn.textContent:'Sync now';
  if(btn)btn.textContent='Syncing…';
  if(fb)fb.textContent=`Running sync for ${name}…`;
  try{
    const r=await fetch(`/api/ops/sync/${encodeURIComponent(name)}`,{method:'POST'});
    let j=null;try{j=await r.json();}catch(e){}
    if(!r.ok)throw new Error((j&&j.detail)?String(j.detail):`HTTP ${r.status}`);
    if(fb)fb.textContent=`${name}: ${j&&j.ok?'OK':'Failed'} — ${(j&&j.message)||''}`;
  }catch(err){
    if(fb)fb.textContent=`${name} sync error: ${err.message}`;
  }finally{
    if(btn){btn.disabled=false;btn.textContent=orig;}
    await refreshOpsHealth();
  }
}
async function refreshOpsHealth(){
  const summary=document.getElementById('ops-health-summary');
  const tbody=document.getElementById('ops-health-tbody');
  if(!tbody)return;
  try{
    const r=await fetch('/api/health/integrations');
    if(!r.ok)throw new Error(`HTTP ${r.status}`);
    const data=await r.json();
    const unhealthy=Number(data.unhealthy_count||0);
    if(summary){
      summary.className='ops-summary-pill '+(unhealthy>0?'err':'ok');
      summary.textContent=unhealthy>0?`${unhealthy} issue${unhealthy===1?'':'s'} need attention`:'All enabled sources healthy';
    }
    tbody.replaceChildren();
    const items=Array.isArray(data.integrations)?data.integrations:[];
    if(!items.length){
      const tr=document.createElement('tr'),td=document.createElement('td');
      td.colSpan=5;td.className='ops-time';td.textContent='No integrations reported.';
      tr.appendChild(td);tbody.appendChild(tr);return;
    }
    for(const item of items){
      const tr=document.createElement('tr');
      const tdName=document.createElement('td');
      const strong=document.createElement('span');strong.className='ops-source-name';strong.textContent=item.label||item.name;
      const sub=document.createElement('span');sub.className='ops-source-sub';sub.textContent=`${item.name} · ${item.category||'source'}`;
      tdName.append(strong,sub);

      const tdStatus=document.createElement('td');
      const badge=document.createElement('span');
      const st=String(item.status||'disabled');
      badge.className='ops-badge '+st;
      badge.textContent=OPS_BADGE_LABELS[st]||st;
      tdStatus.appendChild(badge);

      const tdTime=document.createElement('td');
      tdTime.className='ops-time';
      tdTime.textContent=fmtOpsTime(item.last_run_at);

      const tdDetail=document.createElement('td');
      tdDetail.className='ops-detail'+(item.last_error?' err':'');
      tdDetail.textContent=item.last_error||item.detail||'—';

      const tdAct=document.createElement('td');
      tdAct.className='ops-action-cell';
      if(item.can_sync){
        const btn=document.createElement('button');
        btn.type='button';
        btn.className='secondary ops-sync-btn';
        btn.textContent='Sync now';
        btn.disabled=!item.enabled&&item.name!=='tadoku_canary';
        btn.onclick=()=>triggerOpsSync(item.name,btn);
        tdAct.appendChild(btn);
      }else if(item.name==='tadoku_auth'){
        const a=document.createElement('a');
        a.href='/queue';
        a.className='ops-source-sub';
        a.textContent='Manage on Inbox →';
        tdAct.appendChild(a);
      }else{
        const sp=document.createElement('span');
        sp.className='ops-source-sub';
        sp.textContent='Webhook';
        tdAct.appendChild(sp);
      }
      tr.append(tdName,tdStatus,tdTime,tdDetail,tdAct);
      tbody.appendChild(tr);
    }
  }catch(err){
    if(summary){summary.className='ops-summary-pill err';summary.textContent='Health check unavailable';}
    tbody.replaceChildren();
    const tr=document.createElement('tr'),td=document.createElement('td');
    td.colSpan=5;td.className='ops-detail err';td.textContent=`Could not load operational health: ${err.message}`;
    tr.appendChild(td);tbody.appendChild(tr);
  }
}
const opsRefreshBtn=document.getElementById('ops-health-refresh');
if(opsRefreshBtn)opsRefreshBtn.onclick=()=>refreshOpsHealth();

/* ── Runtime Settings & Outbound Alerts ── */
const runtimeForm=document.getElementById('runtime-settings-form');
const alertsForm=document.getElementById('alerts-settings-form');

function fillRuntimeSettings(data){
  if(runtimeForm){
    const ov=data.overrides||{};
    const def=data.defaults||{};
    for(const field of ['plex_url','jellyfin_url','tautulli_url']){
      const el=runtimeForm.elements[field];
      if(!el)continue;
      el.value=ov[field]||'';
      if(def[field])el.placeholder=def[field];
    }
    if(runtimeForm.elements.app_timezone)runtimeForm.elements.app_timezone.value=data.app_timezone||'UTC';
  }
  if(alertsForm&&data.alerts){
    const a=data.alerts;
    if(alertsForm.elements.enabled)alertsForm.elements.enabled.checked=Boolean(a.enabled);
    if(alertsForm.elements.webhook_url)alertsForm.elements.webhook_url.value=a.webhook_url||'';
    if(alertsForm.elements.provider)alertsForm.elements.provider.value=a.provider||'auto';
    if(alertsForm.elements.cooldown_minutes)alertsForm.elements.cooldown_minutes.value=String(a.cooldown_minutes||60);
    for(const flag of ['notify_tadoku_auth','notify_tadoku_canary','notify_integrations','notify_submit_failures']){
      if(alertsForm.elements[flag])alertsForm.elements[flag].checked=a[flag]!==false;
    }
  }
  const stEl=document.getElementById('alerts-last-state');
  if(stEl&&data.alerts_state){
    const s=data.alerts_state;
    if(s.last_error)stEl.textContent=`Last alert error (${s.last_source||'alert'}): ${s.last_error}`;
    else if(s.last_sent_at)stEl.textContent=`Last alert delivered at ${fmtOpsTime(s.last_sent_at)} (${s.last_source||'ops'}).`;
    else stEl.textContent='No alerts sent yet.';
  }
}

async function loadRuntimeSettings(){
  try{
    const r=await fetch('/api/settings/runtime');
    if(!r.ok)throw new Error(`HTTP ${r.status}`);
    const data=await r.json();
    fillRuntimeSettings(data);
  }catch(err){
    const m=document.getElementById('runtime-settings-message');
    if(m)m.textContent=`Could not load runtime settings: ${err.message}`;
  }
}

if(runtimeForm){
  runtimeForm.onsubmit=async ev=>{
    ev.preventDefault();
    const btn=document.getElementById('runtime-save-btn');
    const msg=document.getElementById('runtime-settings-message');
    if(btn)btn.disabled=true;
    if(msg)msg.textContent='Saving…';
    const body={
      plex_url:(runtimeForm.elements.plex_url.value||'').trim(),
      jellyfin_url:(runtimeForm.elements.jellyfin_url.value||'').trim(),
      tautulli_url:(runtimeForm.elements.tautulli_url.value||'').trim(),
      app_timezone:(runtimeForm.elements.app_timezone.value||'').trim(),
    };
    try{
      const r=await fetch('/api/settings/runtime',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      const j=await r.json();
      if(!r.ok)throw new Error(typeof j.detail==='string'?j.detail:'Could not save runtime settings');
      fillRuntimeSettings(j);
      for(const [cls,key] of [['plex','plex_url'],['jellyfin','jellyfin_url'],['tautulli','tautulli_url']]){
        if(j[key])document.querySelectorAll(`.tool-btn.${cls}`).forEach(a=>{a.href=j[key];});
      }
      if(msg)msg.textContent='Saved. Sidebar links and timezone updated immediately.';
    }catch(err){
      if(msg)msg.textContent=err.message;
    }finally{
      if(btn)btn.disabled=false;
    }
  };
}

function collectAlertsPayload(){
  return {
    enabled:Boolean(alertsForm.elements.enabled.checked),
    webhook_url:(alertsForm.elements.webhook_url.value||'').trim(),
    provider:alertsForm.elements.provider.value||'auto',
    cooldown_minutes:Number(alertsForm.elements.cooldown_minutes.value||60),
    notify_tadoku_auth:Boolean(alertsForm.elements.notify_tadoku_auth.checked),
    notify_tadoku_canary:Boolean(alertsForm.elements.notify_tadoku_canary.checked),
    notify_integrations:Boolean(alertsForm.elements.notify_integrations.checked),
    notify_submit_failures:Boolean(alertsForm.elements.notify_submit_failures.checked),
  };
}

if(alertsForm){
  alertsForm.onsubmit=async ev=>{
    ev.preventDefault();
    const btn=document.getElementById('alerts-save-btn');
    const msg=document.getElementById('alerts-settings-message');
    if(btn)btn.disabled=true;
    if(msg)msg.textContent='Saving alerts…';
    try{
      const r=await fetch('/api/settings/runtime',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({alerts:collectAlertsPayload()})});
      const j=await r.json();
      if(!r.ok)throw new Error(typeof j.detail==='string'?j.detail:'Could not save alerts');
      fillRuntimeSettings(j);
      if(msg)msg.textContent='Alert settings saved.';
    }catch(err){
      if(msg)msg.textContent=err.message;
    }finally{
      if(btn)btn.disabled=false;
    }
  };
}

const alertsTestBtn=document.getElementById('alerts-test-btn');
if(alertsTestBtn){
  alertsTestBtn.onclick=async ()=>{
    const msg=document.getElementById('alerts-settings-message');
    alertsTestBtn.disabled=true;
    if(msg)msg.textContent='Saving & sending test alert…';
    try{
      if(alertsForm){
        const sr=await fetch('/api/settings/runtime',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({alerts:collectAlertsPayload()})});
        const sj=await sr.json();
        if(!sr.ok)throw new Error(typeof sj.detail==='string'?sj.detail:'Invalid alert settings');
        fillRuntimeSettings(sj);
      }
      const r=await fetch('/api/alerts/test',{method:'POST'});
      const j=await r.json();
      if(!r.ok||!j.ok)throw new Error((j&&(j.error||j.detail))||`Test alert failed (HTTP ${r.status})`);
      if(msg)msg.textContent=`Test alert sent via ${j.provider||'webhook'} (HTTP ${j.status_code||200}).`;
      await loadRuntimeSettings();
    }catch(err){
      if(msg)msg.textContent=err.message;
    }finally{
      alertsTestBtn.disabled=false;
    }
  };
}

refreshOpsHealth();
loadRuntimeSettings();

/* ── Local AI & Title Matching (existing behavior preserved) ── */
const aiForm=document.getElementById('ai-settings-form');
let aiState=null,aiFormDigest=null,aiLoading=false;
function fillAISettings(data){
  for(const [key,value] of Object.entries(data.options))aiForm.elements[key].checked=value;
  const worker=data.worker;aiFormDigest=worker.config_digest;
  document.getElementById('ai-model-fields').disabled=!worker.online||!worker.settings_supported||!worker.config;
  if(worker.config)for(const [key,value] of Object.entries(worker.config))if(aiForm.elements[key])aiForm.elements[key].value=value;
  document.getElementById('ai-model-help').textContent=worker.online&&worker.settings_supported?'Settings apply without an app restart; saving does not start a model job.':'Native worker offline or settings unavailable. You can still save app switches; model settings require the native worker.';
  aiForm.querySelector('button[type=submit]').disabled=false;
}
async function refreshAISettings(fill=false){
  if(aiLoading)return;aiLoading=true;
  try{
    const r=await fetch('/api/settings/local-ai');if(!r.ok)throw new Error('Could not load local AI settings');
    const data=await r.json();aiState=data;
    if(fill)fillAISettings(data);
    const w=data.worker;
    document.getElementById('ai-worker-state').textContent=!w.online?'Native worker offline':w.busy?'Native worker: comparing candidates':!w.enabled?'Native worker disabled':'Native worker idle — models unload after each job';
    document.getElementById('ai-activity-scope').textContent=data.activity_scope;
    const events=[...data.activity];
    for(const e of w.activity||[]){
      let text=e.available?`Completed local model job: ${e.suggestions} suggestions.`:`Local model job declined or stopped: ${e.reason||'unavailable'}.`;
      if(e.seconds!=null)text+=` ${Number(e.seconds).toFixed(1)}s.`;
      if(e.peak_rss_gib!=null)text+=` Peak memory ${Number(e.peak_rss_gib).toFixed(2)} GiB.`;
      events.push({at:e.at,kind:'native worker',message:text});
    }
    events.sort((a,b)=>b.at-a.at);
    const list=document.getElementById('ai-activity');list.replaceChildren();
    if(!events.length){const li=document.createElement('li');li.className='muted';li.textContent='No work recorded yet. Queue title lookups and requested model comparisons will appear here.';list.appendChild(li);}
    for(const event of events.slice(0,30)){
      const li=document.createElement('li'),meta=document.createElement('small'),message=document.createElement('span');
      meta.textContent=`${new Date(event.at*1000).toLocaleTimeString()} · ${event.kind}`;
      message.textContent=event.message;li.append(meta,message);list.appendChild(li);
    }
  }catch(err){document.getElementById('ai-settings-message').textContent=err.message;}
  finally{aiLoading=false;}
}
aiForm.onsubmit=async event=>{
  event.preventDefault();const button=aiForm.querySelector('button[type=submit]');button.disabled=true;
  const message=document.getElementById('ai-settings-message');message.textContent='Saving…';
  const body={};for(const key of ['local_ai_enabled','web_enabled','auto_suggest_enabled'])body[key]=aiForm.elements[key].checked;
  if(!document.getElementById('ai-model-fields').disabled){
    body.worker_config={};for(const key of ['model_path','query_prefix','document_prefix'])body.worker_config[key]=aiForm.elements[key].value;
    body.worker_config.minimum_similarity=Number(aiForm.elements.minimum_similarity.value);
    body.expected_worker_config=aiFormDigest;
  }
  try{
    const r=await fetch('/api/settings/local-ai',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const value=await r.json();if(!r.ok)throw new Error(typeof value.detail==='string'?value.detail:'Settings were rejected. Check the fields.');
    aiState=value;fillAISettings(value);message.textContent='Settings saved. Refresh an open queue tab to apply its automatic-suggestion option.';
    await refreshAISettings(false);
  }catch(err){message.textContent=err.message;}
  finally{button.disabled=false;}
};
document.getElementById('ai-refresh').onclick=()=>refreshAISettings(false);
setInterval(()=>{if(!document.hidden&&document.getElementById('ai-live').checked)refreshAISettings(false);},4000);
refreshAISettings(true);
fetch('/api/tadoku/settings').then(r=>r.ok?r.json():null).then(s=>{
  const el=document.getElementById('settings-tadoku-state');
  if(!el||!s)return;
  const st=(s.session_status==='ok'||s.session_status==='valid')?'Session active':s.session_status==='expired'?'Session expired — refresh on Inbox':'Configure on Inbox';
  el.textContent=`${st} · ${s.contest?.name||'No contest'}`;
}).catch(()=>{});
"""
