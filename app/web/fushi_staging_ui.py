"""Touch-friendly Fushi staging UI using shared shell; no browser persistence or HTML interpolation of facts."""


def fushi_staging_page():
    from app.web.pages import _shell

    css = """
    .fushi-page .fushi-nav-links {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem 0.85rem;
      font-size: var(--text-sm);
    }
    .fushi-page .notice {
      padding: 0.65rem 0.85rem;
      border: 1px solid rgba(251, 191, 36, 0.35);
      background: var(--amber-bg);
      color: #fde68a;
      border-radius: var(--radius-inner);
      font-size: var(--text-sm);
      margin: 0 0 1rem;
    }
    .fushi-page section.fushi-card {
      background: var(--panel);
      border: 1px solid var(--line-strong);
      border-radius: var(--radius);
      padding: 1rem;
      margin: 1rem 0;
    }
    .fushi-page section.fushi-card h2 { margin: 0 0 0.5rem; font-size: 1.05rem; }
    .fushi-page h3 {
      margin: 1rem 0 0.45rem;
      font-size: 0.86rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    .fushi-page label.check {
      display: flex;
      align-items: center;
      gap: 0.55rem;
      text-transform: none;
      letter-spacing: 0;
      font-size: var(--text-md);
      font-weight: 500;
      color: var(--ink-soft);
      cursor: pointer;
      min-height: var(--hit);
    }
    .fushi-page textarea {
      min-height: 5rem;
      font-family: var(--mono);
      font-size: 0.86rem;
    }
    .fushi-page .actions { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.85rem; }
    .fushi-page .hint { font-size: var(--text-sm); color: var(--muted); margin: 0.4rem 0 0; }
    .fushi-page pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: var(--paper-2);
      padding: 0.85rem;
      color: var(--ink);
      border: 1px solid var(--line);
      border-radius: var(--radius-inner);
      margin: 0.4rem 0 0;
      font-size: 0.82rem;
      max-height: min(50dvh, 24rem);
      overflow: auto;
    }
    .fushi-page #message,
    .fushi-page #plan-message {
      font-family: var(--mono);
      font-size: 0.86rem;
      color: var(--ink-soft);
      min-height: 1.2em;
      margin: 0.75rem 0;
    }
    .fushi-stat-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
      gap: 0.5rem;
      margin: 0.55rem 0 0.75rem;
    }
    .fushi-stat {
      background: var(--paper-2);
      border: 1px solid var(--line);
      border-radius: var(--radius-inner);
      padding: 0.55rem 0.7rem;
      min-width: 0;
    }
    .fushi-stat .k {
      font-size: 0.68rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
    }
    .fushi-stat .v {
      font-family: var(--mono);
      font-size: 1.05rem;
      font-weight: 700;
      color: var(--ink);
      margin-top: 0.15rem;
      overflow-wrap: anywhere;
    }
    .fushi-list {
      display: grid;
      gap: 0.5rem;
      margin: 0.45rem 0 0;
    }
    .fushi-item {
      background: var(--paper-2);
      border: 1px solid var(--line);
      border-radius: var(--radius-inner);
      padding: 0.65rem 0.75rem;
      display: grid;
      gap: 0.25rem;
      min-width: 0;
    }
    .fushi-item-head {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: 0.35rem 0.75rem;
    }
    .fushi-item-title {
      font-weight: 700;
      color: var(--ink);
      overflow-wrap: anywhere;
    }
    .fushi-item-metrics {
      font-family: var(--mono);
      font-size: var(--text-xs);
      color: var(--accent);
      white-space: nowrap;
    }
    .fushi-item-meta {
      font-family: var(--mono);
      font-size: var(--text-xs);
      color: var(--muted);
      overflow-wrap: anywhere;
    }
    .fushi-page #manual-review > details {
      border: 1px solid var(--line-strong);
      border-radius: var(--radius);
      background: var(--panel);
      overflow: hidden;
      margin: 1rem 0;
    }
    .fushi-page #manual-review > details > summary {
      cursor: pointer;
      padding: 0.7rem 0.9rem;
      min-height: var(--hit);
      display: flex;
      align-items: center;
      font-weight: 600;
      color: var(--ink-soft);
      background: var(--panel-2);
    }
    .fushi-page #manual-review > details[open] > summary {
      border-bottom: 1px solid var(--line);
      color: var(--ink);
    }
    .fushi-page #manual-review > details > .inner { padding: 1rem; }
    @media (max-width: 768px), (pointer: coarse) {
      .fushi-page textarea,
      .fushi-page input:not([type="checkbox"]),
      .fushi-page select { font-size: 16px; min-height: var(--hit); }
      .fushi-page section.fushi-card { padding: 0.85rem; }
    }
    """
    body = r'''
<main id="main" class="page page-narrow fushi-page" tabindex="-1">
  <div class="mast">
    <h1>Fushi staging</h1>
    <nav class="fushi-nav-links" aria-label="Fushi views">
      <a href="/fushi-preview">Stateless preview</a>
      <a href="#manual-review">Manual manga plan</a>
    </nav>
  </div>
  <p class="notice"><strong>No reading credit is created.</strong> Separate observation inbox only — no Tadoku, Sheets, Anki, or Hoshi writes.</p>

  <section class="fushi-card">
    <h2>1. Stage exports</h2>
    <p class="hint" style="margin-top:0">Upload decoded v1 Fushi aggregate JSON (1–8 files, up to 4 MiB total; ZIP/encrypted backups unsupported).</p>
    <label>Export origin (your assertion)
      <select id="source"><option value="ipad">iPad</option><option value="windows">Windows</option><option value="manual">Manual / unknown device</option></select>
    </label>
    <label>Aggregate JSON files
      <input id="files" type="file" accept=".json,.fushiaggregate,application/json" multiple>
    </label>
    <div class="actions">
      <button id="upload" type="button" class="primary">Stage selected exports</button>
      <button id="refresh" type="button" class="secondary">Refresh status</button>
    </div>
  </section>

  <section class="fushi-card">
    <h2>2. Review initial history</h2>
    <p class="hint" style="margin-top:0">Import every initial device export before confirming. Confirmation marks all currently staged segments (including suppressed ones) as baseline history excluded from future credit.</p>
    <label class="check"><input id="ack" type="checkbox"> I reviewed these initial exports and want all staged history excluded from credit.</label>
    <div class="actions">
      <button id="confirm" type="button" class="primary" disabled>Confirm initial baseline (no credit)</button>
    </div>
  </section>

  <p id="message" role="status" aria-live="polite"></p>

  <section class="fushi-card">
    <h2>Observation inbox</h2>
    <div id="summary-cards" class="fushi-stat-grid"></div>
    <div class="actions">
      <button id="previous" type="button" class="secondary">Previous 100</button>
      <button id="next" type="button" class="secondary">Next 100</button>
    </div>
    <h3>Segments</h3>
    <div id="rows-list" class="fushi-list"></div>
    <h3>Deletion scopes</h3>
    <div id="tombs-list" class="fushi-list"></div>
    <details class="help-fold" style="margin-top:0.85rem">
      <summary>Raw JSON payloads</summary>
      <div class="help-body">
        <h3 style="margin-top:0">Summary JSON</h3>
        <pre id="summary"></pre>
        <h3>Segments JSON</h3>
        <pre id="rows"></pre>
        <h3>Deletion scopes JSON</h3>
        <pre id="tombs"></pre>
      </div>
    </details>
  </section>

  <section id="manual-review">
  <details><summary>3. Manual Fushi + Mokuro manga review — not an actual reading log</summary>
    <div class="inner">
      <p class="hint" style="margin-top:0">Copy the exact identity from a staged book/manga observation above. No title matching or automatic linking; nothing is saved.</p>
      <form id="plan-form" autocomplete="off">
        <label>Staged segment UID <input id="plan-uid" required maxlength="1024"></label>
        <label>Exact profile name (leave blank only for a blank staged profile) <input id="plan-profile" maxlength="1024"></label>
        <label>Exact Fushi media key <input id="plan-key" required maxlength="1024"></label>
        <p class="hint">Media kind must be book and staged format must be manga.</p>
        <label>Exact Mokuro volume UUID <input id="plan-volume" required maxlength="36"></label>
        <label>Edition page count <input id="plan-count" required type="number" min="1" max="100000" step="1"></label>
        <label>SHA-256 of identical ordered page manifest <input id="plan-sha" required minlength="64" maxlength="64" pattern="[0-9a-f]{64}"></label>
        <p class="hint">Supply an independently obtained manifest fingerprint; covers, spreads, and page order must match.</p>
        <label class="check"><input id="plan-edition" type="checkbox"> I confirm identical edition and page order in both readers.</label>
        <label>Actual-read ranges (JSON, zero-based half-open; e.g. [[0,10],[15,20]])
          <textarea id="plan-read" required maxlength="50000">[]</textarea>
        </label>
        <label>All already-credited ranges in same coordinates (JSON; [] only if none)
          <textarea id="plan-credited" required maxlength="50000">[]</textarea>
        </label>
        <p class="hint">[0,10] means page indices 0–9. Include existing Mokuro and other tracker credit.</p>
        <label class="check"><input id="plan-coverage" type="checkbox"> I confirm these actual-read and already-credited ranges, not bookmark/count assumptions.</label>
        <div class="actions">
          <button id="plan-submit" type="submit" class="primary">Inspect uncovered-range plan (no writes)</button>
        </div>
      </form>
      <p id="plan-message" role="status" aria-live="polite"></p>
      <pre id="plan-result"></pre>
    </div>
  </details>
  </section>
</main>
<script>
let state=null,offset=0,busy=false;
const el=id=>document.getElementById(id);
function controls(){for(const field of el('plan-form').elements)field.disabled=busy;el('upload').disabled=busy;el('confirm').disabled=busy||!el('ack').checked||!state||state.baselineConfirmed;}
async function api(path,body){const options={credentials:'same-origin',cache:'no-store'};
if(body!==undefined){options.method='POST';options.headers={'Content-Type':'application/json','X-Fushi-CSRF':state?.csrfToken||''};options.body=JSON.stringify(body);
if(new TextEncoder().encode(options.body).length>4*1024*1024)throw Error('Combined request exceeds 4 MiB');}
const r=await fetch('/api/fushi/staging'+path,options);let data;try{data=await r.json();}catch{throw Error('Request failed: '+r.status);}
if(!r.ok)throw Error(data.detail||('Request failed: '+r.status));return data;}
function renderCards(){
  const sWrap=el('summary-cards'); sWrap.replaceChildren();
  const s=state.summary||{};
  const stats=[
    ['Revision', String(state.revision ?? '—')],
    ['Baseline', state.baselineConfirmed ? 'Confirmed' : 'Unconfirmed'],
    ['Active segments', String(s.activeSegments ?? (state.segments||[]).length)],
    ['Pages / Chars', `${s.pages ?? 0}p · ${s.chars ?? 0}c`],
  ];
  for(const [k,v] of stats){
    const card=document.createElement('div'); card.className='fushi-stat';
    const kd=document.createElement('div'); kd.className='k'; kd.textContent=k;
    const vd=document.createElement('div'); vd.className='v'; vd.textContent=v;
    card.append(kd,vd); sWrap.append(card);
  }
  const rWrap=el('rows-list'); rWrap.replaceChildren();
  const segs=state.segments||[];
  if(!segs.length){const p=document.createElement('p');p.className='empty-state';p.textContent='No staged segments in this slice.';rWrap.append(p);}
  for(const seg of segs){
    const item=document.createElement('div'); item.className='fushi-item';
    const head=document.createElement('div'); head.className='fushi-item-head';
    const title=document.createElement('span'); title.className='fushi-item-title';
    title.textContent=seg.title||seg.mediaKey||seg.uid||'(unnamed segment)';
    const met=document.createElement('span'); met.className='fushi-item-metrics';
    const mins=seg.durationMs?((seg.durationMs/60000).toFixed(1)+'m'):'0m';
    met.textContent=`${seg.pages??0}p · ${seg.chars??0}c · ${mins}`;
    head.append(title,met);
    const meta=document.createElement('div'); meta.className='fushi-item-meta';
    meta.textContent=[seg.dateKey,seg.mediaKind,seg.format,seg.profileName?('profile: '+seg.profileName):'',seg.uid?('uid: '+seg.uid):''].filter(Boolean).join(' · ');
    item.append(head,meta); rWrap.append(item);
  }
  const tWrap=el('tombs-list'); tWrap.replaceChildren();
  const tombs=state.tombstones||[];
  if(!tombs.length){const p=document.createElement('p');p.className='empty-state';p.textContent='No deletion scopes.';tWrap.append(p);}
  for(const tb of tombs){
    const item=document.createElement('div'); item.className='fushi-item';
    const meta=document.createElement('div'); meta.className='fushi-item-meta';
    meta.textContent=[tb.scopeKind||tb.kind,tb.mediaKey,tb.profileName,tb.deletedAt].filter(Boolean).join(' · ')||JSON.stringify(tb);
    item.append(meta); tWrap.append(item);
  }
}
async function refresh(){state=await api('?offset='+offset+'&limit=100');
el('summary').textContent=JSON.stringify({revision:state.revision,baselineConfirmed:state.baselineConfirmed,summary:state.summary,warnings:state.warnings},null,2);
el('rows').textContent=JSON.stringify(state.segments,null,2);el('tombs').textContent=JSON.stringify(state.tombstones,null,2);
renderCards();
el('previous').disabled=offset===0;el('next').disabled=state.segments.length<100&&state.tombstones.length<100;controls();}
async function run(fn){if(busy)return;busy=true;controls();try{await fn();el('message').textContent='Ready. No credit written.';}
catch(e){el('message').textContent=e.message;}finally{busy=false;controls();}}
el('upload').onclick=()=>run(async()=>{const files=[...el('files').files];if(!files.length||files.length>8)throw Error('Select 1–8 files');
if(files.reduce((n,f)=>n+f.size,0)>4*1024*1024)throw Error('Selected files exceed 4 MiB');
if(!state)await refresh();const snapshots=[];for(const f of files)snapshots.push(JSON.parse(await f.text()));
await api('/import',{source:el('source').value,snapshots});offset=0;await refresh();});
el('confirm').onclick=()=>run(async()=>{await api('/confirm-baseline',{revision:state.revision,confirmation:'Exclude all staged history from credit'});await refresh();});
el('plan-form').onsubmit=e=>{e.preventDefault();el('plan-result').textContent='';el('plan-message').textContent='';run(async()=>{
try{if(!state)await refresh();const result=await api('/plan-manga',{
segmentUid:el('plan-uid').value,profileName:el('plan-profile').value,mediaKind:'book',mediaKey:el('plan-key').value,
mokuroVolumeId:el('plan-volume').value,pageCount:Number(el('plan-count').value),pageManifestSha256:el('plan-sha').value,
editionConfirmed:el('plan-edition').checked,coverageConfirmed:el('plan-coverage').checked,
confirmedReadRanges:JSON.parse(el('plan-read').value),alreadyCreditedRanges:JSON.parse(el('plan-credited').value)});
el('plan-message').textContent=result.blocker?'Blocked: '+result.blocker:'Manual review only: '+result.eligiblePages+' uncovered pages, '+result.overlapPages+' overlapping pages. No credit or mapping saved.';
el('plan-result').textContent=JSON.stringify(result,null,2);
}catch(error){el('plan-message').textContent=error.message;throw error;}});};
el('plan-form').oninput=()=>{el('plan-message').textContent='Inputs changed; inspect again.';el('plan-result').textContent='';};
el('ack').onchange=controls;el('refresh').onclick=()=>run(refresh);
el('previous').onclick=()=>run(async()=>{offset=Math.max(0,offset-100);await refresh();});
el('next').onclick=()=>run(async()=>{offset+=100;await refresh();});run(refresh);
</script>
'''
    return _shell("Fushi staging · Immersion Tracker", body, active="reading", extra_css=css)

