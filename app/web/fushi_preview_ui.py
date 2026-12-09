"""Standalone touch-friendly UI. No local storage or third-party assets."""


def fushi_preview_page():
    return '''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fushi activity preview</title><style>
body{font:17px system-ui;margin:0 auto;padding:20px;max-width:900px;line-height:1.5}
label{display:block;margin-top:20px}input,textarea,button{font:inherit;max-width:100%;box-sizing:border-box}
input,button{min-height:48px}textarea{width:100%;min-height:130px}button{margin:20px 0;padding:10px 24px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#141a26;padding:16px;color:#eef2f7;border:1px solid #232d40;border-radius:8px}a{color:#38bdf8}
</style></head><body><a href="/">Tracker home</a>
<h1>Fushi activity preview</h1>
<p><strong>Preview only — nothing is saved or submitted.</strong> G1 activity inspection / G2 explicit identity linking.
Cross-source reconciliation is not solved. Do not add these totals to Mokuro logs.</p>
<p>Choose a private copy of decoded Fushi aggregate JSON (.fushiaggregate or .json) from a verified export or accessible sync backend.
Current Google Drive sync uses hidden app storage, not an ordinary folder in iPad Files; a standalone iPad export path is not yet verified. ZIP backups are unsupported.
You may choose up to 8 files total including baseline. No always-on iPad host is needed.</p>
<label>Current aggregate exports <input id="current" type="file" multiple accept=".fushiaggregate,.json,application/json"></label>
<label>Optional prior exports (baseline) <input id="baseline" type="file" multiple accept=".fushiaggregate,.json,application/json"></label>
<p>A baseline compares UIDs, not reading dates. First-seen segments may be imported history, not new reading.
Legacy statistics are ignored. Pages, characters, and time remain separate. All media kinds are shown, not just manga.</p>
<label>Optional explicit Mokuro links (JSON array; exact keys only, no fuzzy title matching)
<textarea id="links" spellcheck="false" placeholder='[{"profileName":"","mediaKind":"book","mediaKey":"exact Fushi key","mokuroVolumeId":"exact Mokuro volume UUID"}]'>[]</textarea></label>
<p>Links are unverified user assertions for this preview only. They do not merge sessions, progress, or bookmarks.</p>
<p>Files are decoded by the browser before upload; duplicate JSON keys in source files are not detected.</p>
<button id="run" type="button">Preview files</button><p id="status" role="status" aria-live="polite"></p>
<section id="summary" hidden><h2>Summary</h2><p id="counts"></p><ul id="warnings"></ul></section>
<details id="details" hidden><summary>Raw inspection details and identity fields</summary><pre id="result"></pre></details>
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
</script></body></html>'''
