"""Small, touch-friendly staging UI; no local storage or HTML interpolation of facts."""


def fushi_staging_page():
    return '''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="dark">
  <meta name="theme-color" content="#0b0e14">
  <title>Fushi staging · Immersion Tracker</title>
  <style>
    :root{--paper:#0b0e14;--paper-2:#101520;--panel:#141a26;--panel-2:#1b2333;--ink:#eef2f7;--ink-soft:#cbd5e1;--muted:#8b9bb4;--line:#232d40;--line-strong:#313f59;--accent:#2dd4bf;--accent-hover:#14b8a6;--accent-ink:#042f2e;--blue:#38bdf8;--amber:#fbbf24;--amber-bg:rgba(245,158,11,.14);--radius:10px;--radius-inner:7px}
    *,*::before,*::after{box-sizing:border-box}
    body{font:16px/1.5 "IBM Plex Sans",system-ui,sans-serif;margin:0;padding:1.25rem;background:var(--paper);color:var(--ink)}
    main{max-width:960px;margin:0 auto;padding:1.25rem 1.4rem 1.75rem;background:rgba(20,26,38,.72);border:1px solid var(--line);border-radius:14px}
    a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}
    header{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:.5rem 1rem;padding-bottom:.75rem;margin-bottom:1rem;border-bottom:1px solid var(--line)}
    h1{margin:0;font-size:1.45rem;letter-spacing:-.02em}
    h2{margin:0 0 .5rem;font-size:1.05rem}
    h3{margin:1rem 0 .4rem;font-size:.92rem;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
    .nav-links{font-size:.85rem;color:var(--muted);display:flex;gap:.75rem;flex-wrap:wrap}
    .notice{padding:.65rem .85rem;border:1px solid rgba(251,191,36,.35);background:var(--amber-bg);color:#fde68a;border-radius:var(--radius-inner);font-size:.9rem;margin:0 0 1rem}
    section.card{background:var(--panel);border:1px solid var(--line-strong);border-radius:var(--radius);padding:1rem;margin:1rem 0}
    label{display:block;font-size:.78rem;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin-top:.85rem}
    label:first-child{margin-top:0}
    label.check{display:flex;align-items:center;gap:.55rem;text-transform:none;letter-spacing:0;font-size:.92rem;font-weight:500;color:var(--ink-soft);cursor:pointer}
    input:not([type=checkbox]),select,textarea{display:block;width:100%;margin-top:.3rem;padding:.5rem .65rem;background:var(--paper-2);color:var(--ink);border:1px solid var(--line-strong);border-radius:var(--radius-inner);font:inherit;min-height:42px}
    input[type=checkbox]{width:18px;height:18px;accent-color:var(--accent);flex-shrink:0;cursor:pointer}
    textarea{min-height:5rem;font-family:ui-monospace,Consolas,monospace;font-size:.86rem}
    .actions{display:flex;flex-wrap:wrap;gap:.5rem;margin-top:.85rem}
    button{min-height:42px;padding:.45rem .95rem;border-radius:var(--radius-inner);border:1px solid var(--line-strong);background:var(--panel-2);color:var(--ink);font:inherit;font-weight:700;font-size:.88rem;cursor:pointer}
    button:hover{border-color:var(--accent)}
    button.primary{background:var(--accent);color:var(--accent-ink);border-color:rgba(45,212,191,.45)}
    button.primary:hover{background:var(--accent-hover)}
    button:disabled{opacity:.48;cursor:not-allowed}
    button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
    .hint{font-size:.85rem;color:var(--muted);margin:.4rem 0 0}
    pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--paper-2);padding:.9rem;color:var(--ink);border:1px solid var(--line);border-radius:var(--radius-inner);margin:.4rem 0 0;font-size:.82rem;max-height:26rem;overflow:auto}
    details{border:1px solid var(--line-strong);border-radius:var(--radius);background:var(--panel);overflow:hidden;margin:1rem 0}
    summary{cursor:pointer;padding:.65rem .9rem;font-weight:600;color:var(--ink-soft);background:var(--panel-2)}
    details .inner{padding:1rem}
    #message,#plan-message{font-family:ui-monospace,Consolas,monospace;font-size:.86rem;color:var(--ink-soft);min-height:1.2em;margin:.75rem 0}
  </style>
</head>
<body>
<main>
  <header>
    <h1>Fushi staging</h1>
    <nav class="nav-links" aria-label="Navigation">
      <a href="/fushi-preview">Stateless preview</a>
      <a href="/queue">Inbox</a>
      <a href="#manual-review">Manual manga plan</a>
    </nav>
  </header>
  <p class="notice"><strong>No reading credit is created.</strong> Separate observation inbox only — no Tadoku, Sheets, Anki, or Hoshi writes.</p>

  <section class="card">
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
      <button id="refresh" type="button">Refresh status</button>
    </div>
  </section>

  <section class="card">
    <h2>2. Review initial history</h2>
    <p class="hint" style="margin-top:0">Import every initial device export before confirming. Confirmation marks all currently staged segments (including suppressed ones) as baseline history excluded from future credit.</p>
    <label class="check"><input id="ack" type="checkbox"> I reviewed these initial exports and want all staged history excluded from credit.</label>
    <div class="actions">
      <button id="confirm" type="button" class="primary" disabled>Confirm initial baseline (no credit)</button>
    </div>
  </section>

  <p id="message" role="status" aria-live="polite"></p>

  <section class="card">
    <h2>Observation inbox</h2>
    <pre id="summary"></pre>
    <div class="actions">
      <button id="previous" type="button">Previous 100</button>
      <button id="next" type="button">Next 100</button>
    </div>
    <h3>Segments</h3>
    <pre id="rows"></pre>
    <h3>Deletion scopes</h3>
    <pre id="tombs"></pre>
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
async function refresh(){state=await api('?offset='+offset+'&limit=100');
el('summary').textContent=JSON.stringify({revision:state.revision,baselineConfirmed:state.baselineConfirmed,summary:state.summary,warnings:state.warnings},null,2);
el('rows').textContent=JSON.stringify(state.segments,null,2);el('tombs').textContent=JSON.stringify(state.tombstones,null,2);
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
</body>
</html>'''
