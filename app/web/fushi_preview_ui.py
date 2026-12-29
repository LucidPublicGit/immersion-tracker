"""Touch-friendly Fushi activity preview UI using the shared app shell."""


def fushi_preview_page():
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
    .fushi-page .fushi-card {
      background: var(--panel);
      border: 1px solid var(--line-strong);
      border-radius: var(--radius);
      padding: 1rem;
      margin: 1rem 0;
    }
    .fushi-page .fushi-card h2 { margin: 0 0 0.5rem; font-size: 1.05rem; }
    .fushi-page textarea {
      min-height: 110px;
      font-family: var(--mono);
      font-size: 0.86rem;
    }
    .fushi-page .hint { font-size: var(--text-sm); color: var(--muted); margin: 0.45rem 0 0; }
    .fushi-page .fushi-file-meta { font-family: var(--mono); font-size: var(--text-xs); color: var(--ink-soft); min-height: 1.1em; }
    .fushi-page .fushi-file-meta.err { color: var(--red); }
    .fushi-page .fushi-actions { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.9rem; }
    .fushi-page pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: var(--paper-2);
      padding: 0.9rem;
      color: var(--ink);
      border: 1px solid var(--line);
      border-radius: var(--radius-inner);
      margin: 0;
      font-size: 0.84rem;
      max-height: min(55dvh, 26rem);
      overflow: auto;
    }
    .fushi-page #status {
      border-radius: var(--radius-inner);
      margin: 0.75rem 0 0;
    }
    .fushi-page #warnings { margin: 0.5rem 0 0; padding-left: 1.25rem; color: var(--amber); }
    .fushi-stat-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
      gap: 0.5rem;
      margin: 0.55rem 0 0.7rem;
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
    @media (max-width: 768px), (pointer: coarse) {
      .fushi-page textarea,
      .fushi-page input[type="file"] { font-size: 16px; min-height: var(--hit); }
      .fushi-page .fushi-card { padding: 0.85rem; }
    }
    """
    body = r'''
<main id="main" class="page page-narrow fushi-page" tabindex="-1">
  <div class="mast">
    <h1>Fushi activity preview</h1>
    <nav class="fushi-nav-links" aria-label="Fushi views">
      <a href="/fushi-staging">Staging</a>
      <a href="/reading">Reading</a>
    </nav>
  </div>
  <p class="notice"><strong>Preview only — nothing is saved or submitted.</strong> Inspect decoded Fushi aggregate JSON without creating logs or merging into Mokuro totals.</p>
  <div class="fushi-card">
    <label>Current aggregate exports (.fushiaggregate or .json)
      <input id="current" type="file" multiple accept=".fushiaggregate,.json,application/json">
    </label>
    <label>Optional baseline exports (UID comparison only)
      <input id="baseline" type="file" multiple accept=".fushiaggregate,.json,application/json">
    </label>
    <label>Optional explicit Mokuro links (JSON array; exact keys only)
      <textarea id="links" spellcheck="false" placeholder='[{"profileName":"","mediaKind":"book","mediaKey":"exact Fushi key","mokuroVolumeId":"exact Mokuro volume UUID"}]'>[]</textarea>
    </label>
    <p id="files-meta" class="hint fushi-file-meta" aria-live="polite"></p>
    <p class="hint">Up to 8 files and 4 MiB total. ZIP backups are unsupported. Decoded in browser before upload.</p>
    <div class="fushi-actions">
      <button id="run" type="button" class="primary">Preview files</button>
    </div>
    <p id="status" class="form-msg" role="status" aria-live="polite"></p>
  </div>
  <details class="help-fold">
    <summary>Notes &amp; limitations</summary>
    <div class="help-body">
      <p class="hint" style="margin-top:0">Baseline compares UIDs rather than reading dates, so first-seen segments may reflect imported history. Legacy statistics are ignored; pages, characters, and time remain separate across all media kinds. Explicit Mokuro links are unverified preview assertions only and do not merge progress.</p>
    </div>
  </details>
  <section id="summary" class="fushi-card" hidden>
    <h2>Summary</h2>
    <div id="summary-cards" class="fushi-stat-grid"></div>
    <p id="counts" class="hint" style="margin-top:0"></p>
    <ul id="warnings"></ul>
  </section>
  <details id="details" class="help-fold" hidden>
    <summary>Raw inspection details and identity fields</summary>
    <div class="help-body"><pre id="result"></pre></div>
  </details>
</main>
<script>
const byId=id=>document.getElementById(id);
function formatBytes(bytes){
 const n=Math.max(0,Number(bytes)||0);
 if(n<1024)return n+' B';
 if(n<1024*1024)return (n<10*1024?(n/1024).toFixed(1):Math.round(n/1024))+' KB';
 return (n/(1024*1024)).toFixed(2)+' MB';
}
function setStatus(text,kind){
 const status=byId('status');
 if(!status)return;
 status.textContent=text||'';
 status.className='form-msg'+(kind?' '+kind:'');
 if(kind==='err'){status.setAttribute('role','alert');status.setAttribute('aria-live','assertive');}
 else{status.setAttribute('role','status');status.setAttribute('aria-live','polite');}
}
function updateFilesMeta(){
 const meta=byId('files-meta');
 if(!meta)return;
 const current=[...(byId('current')?.files||[])], baseline=[...(byId('baseline')?.files||[])];
 const all=[...current,...baseline];
 if(!all.length){meta.textContent='';meta.className='hint fushi-file-meta';return;}
 const totalBytes=all.reduce((sum,f)=>sum+(Number(f.size)||0),0);
 const over=all.length>8||totalBytes>4*1024*1024;
 const split=baseline.length?` (${current.length} current, ${baseline.length} baseline)`:'';
 meta.textContent=`${all.length} file${all.length===1?'':'s'}${split} · ${formatBytes(totalBytes)}`+(over?' — exceeds limit (max 8 files, 4 MiB)':'');
 meta.className='hint fushi-file-meta'+(over?' err':'');
}
async function parseJsonFile(file){
 const text=await file.text();
 try{return JSON.parse(text);}
 catch(_err){throw Error(`File '${file.name}' is not valid JSON (if you exported a .zip, extract the JSON first).`);}
}
function parseLinksJson(raw){
 try{return JSON.parse(raw);}
 catch(_err){throw Error('Optional explicit Mokuro links is not valid JSON (expected a JSON array, e.g. []).');}
}
byId('current').addEventListener('change',updateFilesMeta);
byId('baseline').addEventListener('change',updateFilesMeta);
updateFilesMeta();
byId('run').onclick=async()=>{
 const button=byId('run'), result=byId('result');
 button.disabled=true; byId('summary').hidden=true; byId('details').hidden=true;
 result.textContent=''; byId('warnings').replaceChildren(); setStatus('Reading files…','');
 try {
  const current=[...byId('current').files], baseline=[...byId('baseline').files], all=[...current,...baseline];
  if(!current.length) throw Error('Choose at least one current export.');
  if(all.length>8 || all.reduce((n,f)=>n+f.size,0)>4*1024*1024) throw Error('Limit: 8 files and 4 MiB total.');
  const load=files=>Promise.all(files.map(parseJsonFile));
  const payload={snapshots:await load(current),baselineSnapshots:await load(baseline),mappings:parseLinksJson(byId('links').value)};
  const body=JSON.stringify(payload);
  if(new TextEncoder().encode(body).length>4*1024*1024) throw Error('Preview envelope exceeds 4 MiB.');
  const response=await fetch('/api/fushi/preview',{method:'POST',headers:{'Content-Type':'application/json'},body});
  if(!response.ok){let msg='Preview failed ('+response.status+')';try{msg=(await response.json()).detail||msg}catch{}throw Error(msg)}
  const data=await response.json(), totals=data.summary;
  const mins=(totals.durationMs/60000).toFixed(1);
  const cards=byId('summary-cards'); cards.replaceChildren();
  for(const [k,v] of [['Active segments',totals.activeSegments],['Pages',totals.pages],['Characters',totals.chars],['Minutes',mins]]){
    const card=document.createElement('div'); card.className='fushi-stat';
    const kd=document.createElement('div'); kd.className='k'; kd.textContent=k;
    const vd=document.createElement('div'); vd.className='v'; vd.textContent=typeof v==='number'?v.toLocaleString():String(v);
    card.append(kd,vd); cards.append(card);
  }
  byId('counts').textContent='Total inspected facts, not newly credited reading.';
  for(const warning of data.warnings){const item=document.createElement('li');item.textContent=warning;byId('warnings').append(item)}
  byId('summary').hidden=false; byId('details').hidden=false;
  result.textContent=JSON.stringify(data,null,2);
  setStatus('Preview complete. Nothing saved. Results disappear when you leave or refresh.','ok');
 }catch(error){setStatus(error.message||'Preview failed.','err')}finally{button.disabled=false}
};
</script>
'''
    return _shell("Fushi activity preview · Immersion Tracker", body, active="", parent_active="reading", extra_css=css)

