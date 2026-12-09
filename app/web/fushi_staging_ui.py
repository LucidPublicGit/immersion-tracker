"""Small, touch-friendly staging UI; no local storage or HTML interpolation of facts."""


def fushi_staging_page():
    return '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Fushi staging</title>
<style>body{font:17px system-ui;margin:1rem auto;padding:0 1rem;max-width:58rem;line-height:1.5}
textarea{font:inherit;width:95%;min-height:5rem}button,input,select{font:inherit;min-height:44px;margin:.4rem 0}button{padding:.4rem .8rem}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#141a26;padding:1rem;color:#eef2f7;border:1px solid #232d40;border-radius:8px}
section{border-top:1px solid #232d40;margin-top:1rem}label{display:block}button:disabled{opacity:.5}</style>
<h1>Fushi staging</h1><p><a href="/fushi-preview">Stateless preview</a> · <a href="/inbox">Tracker inbox</a> · <a href="#manual-review">Manual manga plan (not a log)</a></p>
<p><strong>No reading credit is created.</strong> This is a separate observation inbox, not formal logs.
Anki is unchanged; Hoshi is excluded. No Sheets or Tadoku writes.</p>
<p>Select a private copy of decoded version-1 Fushi aggregate JSON from a verified export or accessible sync backend.
Current Google Drive sync uses hidden app storage, not an ordinary iPad Files folder; a standalone iPad export path is not yet verified.
ZIP/encrypted/full backups are unsupported. Use your existing authenticated private connection.</p>
<section><h2>1. Stage exports</h2><label>Export origin (your assertion, not verified)
<select id="source"><option value="ipad">iPad</option><option value="windows">Windows</option><option value="manual">Manual / unknown device</option></select></label>
<label>Aggregate JSON files (up to 8, combined request up to 4 MiB)
<input id="files" type="file" accept=".json,.fushiaggregate,application/json" multiple></label>
<button id="upload">Stage selected exports</button><button id="refresh">Refresh status</button></section>
<section><h2>2. Review initial history</h2><p>Import every initial device export before confirming.
Confirmation marks <em>all currently staged segments</em>, including suppressed ones, as baseline history excluded from future credit.
It does not assert that any later upload is newly read. Ancient or imported history remains possible under new UIDs.</p>
<label><input id="ack" type="checkbox"> I reviewed these initial exports and want all staged history excluded from credit.</label>
<button id="confirm" disabled>Confirm initial baseline (no credit)</button></section>
<p id="message" role="status" aria-live="polite"></p><h2>Observation inbox</h2><pre id="summary"></pre>
<button id="previous">Previous 100</button><button id="next">Next 100</button>
<h3>Segments</h3><pre id="rows"></pre><h3>Deletion scopes</h3><pre id="tombs"></pre>
<section id="manual-review"><details><summary>3. Manual Fushi + Mokuro manga review — not an actual reading log</summary>
<p>Copy the exact identity from one staged book/manga observation above. There is no title matching or automatic linking.
All entries are your assertions, not independently verified. No mapping is saved; form values remain only in this page's memory.</p>
<form id="plan-form" autocomplete="off">
<label>Staged segment UID <input id="plan-uid" required maxlength="1024"></label>
<label>Exact profile name (leave blank only for a blank staged profile) <input id="plan-profile" maxlength="1024"></label>
<label>Exact Fushi media key <input id="plan-key" required maxlength="1024"></label>
<p>Media kind must be book and staged format must be manga.</p>
<label>Exact Mokuro volume UUID <input id="plan-volume" required maxlength="36"></label>
<label>Edition page count <input id="plan-count" required type="number" min="1" max="100000" step="1"></label>
<label>SHA-256 of the identical ordered page manifest <input id="plan-sha" required minlength="64" maxlength="64" pattern="[0-9a-f]{64}"></label>
<p>Supply an independently obtained manifest fingerprint; this page cannot compute it from a title or counters.
UUID existence and fingerprint identity are not verified here. Covers, spreads and page order must match.</p>
<label><input id="plan-edition" type="checkbox"> I confirm identical edition and page order in both readers.</label>
<label>Actual-read ranges (JSON, zero-based half-open; e.g. [[0,10],[15,20]])
<textarea id="plan-read" required maxlength="50000">[]</textarea></label>
<label>All already-credited ranges in the same coordinates (JSON; [] only if none)
<textarea id="plan-credited" required maxlength="50000">[]</textarea></label>
<p>[0,10] means page indices 0 through 9. Never derive these ranges from bookmarks, page counts,
UIDs or imported history. Include existing Mokuro and other tracker credit; nothing is looked up automatically.</p>
<label><input id="plan-coverage" type="checkbox"> I confirm these actual-read and already-credited ranges, not bookmark/count assumptions.</label>
<button id="plan-submit" type="submit">Inspect uncovered-range plan (no writes)</button></form>
<p id="plan-message" role="status" aria-live="polite"></p><pre id="plan-result"></pre>
</details></section><script>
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
</script></html>'''
