"""Standalone touch-friendly UI. No local storage or third-party assets."""


def fushi_preview_page():
    return '''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="dark">
  <meta name="theme-color" content="#0b0e14">
  <title>Fushi activity preview · Immersion Tracker</title>
  <style>
    :root{--paper:#0b0e14;--paper-2:#101520;--panel:#141a26;--panel-2:#1b2333;--ink:#eef2f7;--ink-soft:#cbd5e1;--muted:#8b9bb4;--line:#232d40;--line-strong:#313f59;--accent:#2dd4bf;--accent-hover:#14b8a6;--accent-ink:#042f2e;--blue:#38bdf8;--amber:#fbbf24;--amber-bg:rgba(245,158,11,.14);--radius:10px;--radius-inner:7px}
    *,*::before,*::after{box-sizing:border-box}
    body{font:16px/1.5 "IBM Plex Sans",system-ui,sans-serif;margin:0;padding:1.25rem;background:var(--paper);color:var(--ink)}
    main{max-width:860px;margin:0 auto;padding:1.25rem 1.4rem 1.75rem;background:rgba(20,26,38,.72);border:1px solid var(--line);border-radius:14px}
    a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}
    header{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:.5rem 1rem;padding-bottom:.75rem;margin-bottom:1rem;border-bottom:1px solid var(--line)}
    h1{margin:0;font-size:1.45rem;letter-spacing:-.02em}
    h2{margin:0 0 .5rem;font-size:1.05rem}
    .nav-links{font-size:.85rem;color:var(--muted);display:flex;gap:.75rem}
    .notice{padding:.65rem .85rem;border:1px solid rgba(251,191,36,.35);background:var(--amber-bg);color:#fde68a;border-radius:var(--radius-inner);font-size:.9rem;margin:0 0 1rem}
    .card{background:var(--panel);border:1px solid var(--line-strong);border-radius:var(--radius);padding:1rem;margin:1rem 0}
    label{display:block;font-size:.78rem;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin-top:.85rem}
    label:first-child{margin-top:0}
    input,textarea,button{font:inherit;max-width:100%}
    input[type=file],textarea{display:block;width:100%;margin-top:.3rem;padding:.55rem .65rem;background:var(--paper-2);color:var(--ink);border:1px solid var(--line-strong);border-radius:var(--radius-inner)}
    input[type=file]{min-height:44px}
    textarea{min-height:110px;font-family:ui-monospace,Consolas,monospace;font-size:.86rem}
    .hint{font-size:.85rem;color:var(--muted);margin:.45rem 0 0}
    button{min-height:44px;margin-top:1rem;padding:.55rem 1.2rem;border-radius:var(--radius-inner);border:1px solid rgba(45,212,191,.45);background:var(--accent);color:var(--accent-ink);font-weight:700;cursor:pointer}
    button:hover{background:var(--accent-hover)}
    button:disabled{opacity:.5;cursor:not-allowed}
    button:focus-visible,input:focus-visible,textarea:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
    details{margin-top:1rem;border:1px solid var(--line);border-radius:var(--radius);background:var(--panel);overflow:hidden}
    summary{cursor:pointer;padding:.6rem .85rem;font-weight:600;color:var(--ink-soft);background:var(--panel-2)}
    details .inner{padding:.85rem}
    pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--paper-2);padding:.9rem;color:var(--ink);border:1px solid var(--line);border-radius:var(--radius-inner);margin:0;font-size:.84rem}
    #status{font-family:ui-monospace,Consolas,monospace;font-size:.86rem;color:var(--ink-soft);min-height:1.2em;margin:.75rem 0 0}
    #warnings{margin:.5rem 0 0;padding-left:1.25rem;color:var(--amber)}
  </style>
</head>
<body>
<main>
  <header>
    <h1>Fushi activity preview</h1>
    <nav class="nav-links" aria-label="Navigation">
      <a href="/queue">Inbox</a>
      <a href="/fushi-staging">Staging</a>
      <a href="/">Dashboard</a>
    </nav>
  </header>
  <p class="notice"><strong>Preview only — nothing is saved or submitted.</strong> Inspect decoded Fushi aggregate JSON without creating logs or merging into Mokuro totals.</p>
  <div class="card">
    <label>Current aggregate exports (.fushiaggregate or .json)
      <input id="current" type="file" multiple accept=".fushiaggregate,.json,application/json">
    </label>
    <label>Optional baseline exports (UID comparison only)
      <input id="baseline" type="file" multiple accept=".fushiaggregate,.json,application/json">
    </label>
    <label>Optional explicit Mokuro links (JSON array; exact keys only)
      <textarea id="links" spellcheck="false" placeholder='[{"profileName":"","mediaKind":"book","mediaKey":"exact Fushi key","mokuroVolumeId":"exact Mokuro volume UUID"}]'>[]</textarea>
    </label>
    <p class="hint">Up to 8 files and 4 MiB total. ZIP backups are unsupported. Decoded in browser before upload.</p>
    <button id="run" type="button">Preview files</button>
    <p id="status" role="status" aria-live="polite"></p>
  </div>
  <details>
    <summary>Notes &amp; limitations</summary>
    <div class="inner">
      <p class="hint" style="margin-top:0">Baseline compares UIDs rather than reading dates, so first-seen segments may reflect imported history. Legacy statistics are ignored; pages, characters, and time remain separate across all media kinds. Explicit Mokuro links are unverified preview assertions only and do not merge progress.</p>
    </div>
  </details>
  <section id="summary" class="card" hidden>
    <h2>Summary</h2>
    <p id="counts"></p>
    <ul id="warnings"></ul>
  </section>
  <details id="details" hidden>
    <summary>Raw inspection details and identity fields</summary>
    <div class="inner"><pre id="result"></pre></div>
  </details>
</main>
<script>
const byId=id=>document.getElementById(id);
byId('run').onclick=async()=>{
 const button=byId('run'), status=byId('status'), result=byId('result');
 button.disabled=true; byId('summary').hidden=true; byId('details').hidden=true;
 result.textContent=''; byId('warnings').replaceChildren(); status.textContent='Reading files…';
 try {
  const current=[...byId('current').files], baseline=[...byId('baseline').files], all=[...current,...baseline];
  if(!current.length) throw Error('Choose at least one current export.');
  if(all.length>8 || all.reduce((n,f)=>n+f.size,0)>4*1024*1024) throw Error('Limit: 8 files and 4 MiB total.');
  const load=files=>Promise.all(files.map(async f=>JSON.parse(await f.text())));
  const payload={snapshots:await load(current),baselineSnapshots:await load(baseline),mappings:JSON.parse(byId('links').value)};
  const body=JSON.stringify(payload);
  if(new TextEncoder().encode(body).length>4*1024*1024) throw Error('Preview envelope exceeds 4 MiB.');
  const response=await fetch('/api/fushi/preview',{method:'POST',headers:{'Content-Type':'application/json'},body});
  if(!response.ok){let msg='Preview failed ('+response.status+')';try{msg=(await response.json()).detail||msg}catch{}throw Error(msg)}
  const data=await response.json(), totals=data.summary;
  byId('counts').textContent=totals.activeSegments+' active segments · '+totals.pages+' pages · '+totals.chars+' characters · '+(totals.durationMs/60000).toFixed(1)+' minutes. These are total inspected facts, not newly credited reading.';
  for(const warning of data.warnings){const item=document.createElement('li');item.textContent=warning;byId('warnings').append(item)}
  byId('summary').hidden=false; byId('details').hidden=false;
  result.textContent=JSON.stringify(data,null,2);
  status.textContent='Preview complete. Nothing saved. Results disappear when you leave or refresh.';
 }catch(error){status.textContent=error.message}finally{button.disabled=false}
};
</script>
</body>
</html>'''
