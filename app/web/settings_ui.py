"""Focused app settings and transparent local-model activity."""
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
    <div class="meta">Local AI · provider lookup · integration shortcuts</div>
  </div>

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
