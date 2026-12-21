"""Shared manual work identification for queue and logs."""

TITLE_IDENTITY_JS = r"""
const TITLE_IDENTITY_TYPES=['manga','anime','show','drama','movie','book','novel','nonfiction','web_novel','visual_novel','vn','game'];
const titlePreviewCache=new Map();
const titleAutoSeen=new Set();
const titleAcceptBusy=new Set();
let titleAutoRunning=false;
const titleAutoPending=new Map();
function titlePreviewKey(entry){return JSON.stringify([entry.source,entry.content_type,entry.title]);}
function cachedTitlePreview(entry){
  const saved=titlePreviewCache.get(titlePreviewKey(entry));
  return saved&&Date.now()-saved.at<300000?saved.data:null;
}
function normalizeTitleCmp(s){
  return String(s||'').normalize('NFKC').replace(/\s+/g,' ').trim().toLowerCase();
}
function titleAlreadyMatches(entry,candidate){
  if(!candidate||!candidate.title)return false;
  const suggested=normalizeTitleCmp(candidate.title);
  if(!suggested)return false;
  const raw=normalizeTitleCmp(entry.title);
  const current=normalizeTitleCmp(entry.tadoku_title||entry.title);
  return raw===suggested||current===suggested;
}
function paintTitlePreview(entry){
  const data=cachedTitlePreview(entry);if(!data)return;
  const exact=(data.candidates||[]).filter(c=>c.text_match);
  const singleExact=exact.length===1?exact[0]:null;
  const alreadyMatches=Boolean(singleExact&&titleAlreadyMatches(entry,singleExact));
  const text=alreadyMatches?`✓ Matches ${singleExact.provider_label||'catalog'}`:
    singleExact?`→ ${singleExact.title}`:
    data.candidates?.length?`${data.candidates.length} candidates`:'';
  for(const slot of document.querySelectorAll('[data-title-preview-key]')){
    if(slot.dataset.titlePreviewKey===titlePreviewKey(entry)){
      slot.textContent=text;
      slot.classList.toggle('matched',alreadyMatches);
      slot.title=alreadyMatches?`Title already matches “${singleExact.title}”.`:'';
      const existing=slot.parentElement.querySelector('[data-title-accept-key]');
      if(existing)existing.remove();
      if(data.available&&data.token&&singleExact&&!alreadyMatches){
        const accept=document.createElement('button');
        accept.type='button';accept.className='primary ti-btn';accept.textContent='Accept';
        accept.dataset.titleAcceptKey=titlePreviewKey(entry);
        accept.title=`Save “${singleExact.title}” for unsent logs and future imports with this source title. Already sent logs stay unchanged.`;
        accept.disabled=titleAcceptBusy.has(titlePreviewKey(entry));
        accept.onclick=()=>acceptTitleSuggestion(entry,data,singleExact);
        slot.after(accept);
      }
      const button=slot.parentElement.querySelector('button[onclick]');
      if(button){
        if(alreadyMatches)button.textContent='Link';
        else if(data.candidates?.length)button.textContent='Review';
      }
    }
  }
}
async function acceptTitleSuggestion(entry,preview,candidate){
  const key=titlePreviewKey(entry);
  if(titleAcceptBusy.has(key))return;
  const slots=()=>[...document.querySelectorAll('[data-title-preview-key]')].filter(s=>s.dataset.titlePreviewKey===key);
  const current=cachedTitlePreview(entry);
  if(!current||current.token!==preview.token){
    for(const slot of slots()){
      slot.textContent='Suggestion expired or changed. Identify the title again.';
      slot.parentElement.querySelector('[data-title-accept-key]')?.remove();
    }
    return;
  }
  titleAcceptBusy.add(key);
  for(const button of document.querySelectorAll('[data-title-accept-key]'))if(button.dataset.titleAcceptKey===key)button.disabled=true;
  try{
    const r=await fetch(`/api/logs/${entry.id}/title-identity`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:preview.token,provider_id:candidate.provider_id})});
    const saved=await r.json();if(!r.ok)throw new Error(saved.detail||'Could not accept suggestion');
    titlePreviewCache.delete(key);
    for(const slot of slots())slot.textContent=`Accepted: ${saved.title_identity.title}`;
    refreshTitleIdentityViews();
  }catch(err){
    for(const slot of slots())slot.textContent=`Could not accept: ${err.message}`;
  }finally{
    titleAcceptBusy.delete(key);
    for(const button of document.querySelectorAll('[data-title-accept-key]'))if(button.dataset.titleAcceptKey===key)button.disabled=false;
  }
}
async function autoSuggestQueueTitles(entries){
  for(const entry of entries){
    paintTitlePreview(entry);
    if(!entry.title_identity&&TITLE_IDENTITY_TYPES.includes(entry.content_type))titleAutoPending.set(titlePreviewKey(entry),entry);
  }
  if(titleAutoRunning)return;
  titleAutoRunning=true;
  try{
    const r=await fetch('/api/title-identification/settings');if(!r.ok)return;
    const settings=await r.json();if(!settings.auto_suggest_enabled)return;
    for(const entry of titleAutoPending.values()){
      if(entry.title_identity||!settings.supported_types.includes(entry.content_type))continue;
      const key=titlePreviewKey(entry);
      titleAutoPending.delete(key);
      if(titleAutoSeen.has(key))continue;
      if(titleAutoSeen.size>=8){titleAutoPending.clear();break;}
      titleAutoSeen.add(key);
      try{
        const r=await fetch(`/api/logs/${entry.id}/title-preview`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({use_local_ai:false})});
        if(!r.ok)continue;
        const data=await r.json();titlePreviewCache.set(key,{at:Date.now(),data});paintTitlePreview(entry);
      }catch(err){}
    }
  }finally{titleAutoRunning=false;}
}
function titleIdentityActionsHtml(entry){
  if(!TITLE_IDENTITY_TYPES.includes(entry.content_type))return '';
  return `<div class="title-identity-actions">
    ${!entry.title_identity?`<span class="ti-hint muted" data-title-preview-key="${escapeHtml(titlePreviewKey(entry))}"></span>`:''}
    <button type="button" class="secondary ti-btn" onclick="identifyTitle(${entry.id})">${entry.title_identity?'Change':'Identify'}</button>
    ${entry.title_identity?`<button type="button" class="secondary ti-btn" onclick="clearTitleIdentity(${entry.id}, this)">Remove</button>`:''}
  </div>`;
}
function refreshTitleIdentityViews(){
  if(typeof loadQueue==='function') loadQueue();
  if(typeof loadRecentLogs==='function') loadRecentLogs();
  if(typeof loadLogs==='function') loadLogs();
}
function tiNotify(text){
  if(typeof window.showAppToast==='function') window.showAppToast(text,{ms:5000});
  else if(typeof setMsg==='function') setMsg(text);
}
async function clearTitleIdentity(id, btn){
  if(btn && btn.dataset.armed!=='1'){
    btn.dataset.armed='1';
    const prev=btn.textContent;
    btn.textContent='Confirm remove?';
    btn.classList.add('is-armed');
    setTimeout(()=>{
      if(btn.isConnected && btn.dataset.armed==='1'){
        btn.dataset.armed='0';
        btn.textContent=prev;
        btn.classList.remove('is-armed');
      }
    },4500);
    return;
  }
  if(btn) btn.disabled=true;
  const r=await fetch(`/api/logs/${id}/title-identity`,{method:'DELETE'});
  if(!r.ok){
    tiNotify('Could not remove saved title mapping.');
    if(btn) btn.disabled=false;
    return;
  }
  tiNotify('Saved title mapping removed.');
  refreshTitleIdentityViews();
}
async function identifyTitle(id){
  let settings, entry;
  try{
    const sr=await fetch('/api/title-identification/settings');if(!sr.ok)throw new Error('Settings unavailable');
    settings=await sr.json();
    const er=await fetch(`/api/logs/${id}`);if(!er.ok)throw new Error('Log unavailable');
    entry=await er.json();
  }catch(err){tiNotify(err.message);return;}
  if(document.querySelector('dialog[data-title-identification]'))return;
  if(!settings.web_enabled){tiNotify('Title provider lookup is disabled — enable it in Settings.');return;}
  const provider=entry.content_type==='game'?'Jiten, Steam, or Wikidata':(settings.provider_by_type?.[entry.content_type]==='jiten'?'Jiten':'AniList');
  const refPlaceholder=entry.content_type==='game'?'Paste Jiten, Steam, or Wikidata URL or ID':'Paste known work URL or ID';
  const opener=document.activeElement;
  const dialog=document.createElement('dialog');
  dialog.dataset.titleIdentification='true';
  dialog.className='modal-dialog ti-dialog';
  dialog.setAttribute('aria-labelledby','ti-dialog-title');
  dialog.innerHTML=`
    <div class="modal-head">
      <h2 id="ti-dialog-title">Identify title</h2>
      <button type="button" class="secondary close-title" aria-label="Close">×</button>
    </div>
    <div class="modal-body">
      <p class="ti-orig">Original: <strong>${escapeHtml(entry.title)}</strong></p>
      <p class="muted" style="margin:0 0 0.75rem">Search ${provider} to map this source title to its exact Japanese work title for unsent and future logs.</p>
      <form class="ti-dialog-form">
        <label>Search title <input name="query" maxlength="160" placeholder="Leave blank to search base title" /></label>
        <label>${provider} link or ID (optional) <input name="provider_reference" maxlength="160" placeholder="${refPlaceholder}" /></label>
        <label class="check-label"><input type="checkbox" name="ai" ${settings.local_ai_enabled?'':'disabled'} /> Use local AI suggestions ${settings.local_ai_enabled?'':'(disabled)'}</label>
        <div class="btn-row" style="margin-top:0.75rem">
          <button type="submit" class="primary">Search</button>
          <button type="button" class="secondary close-title-btn">Close</button>
        </div>
      </form>
      <p class="title-status" role="status" aria-live="polite"></p>
      <div class="title-results"></div>
    </div>`;
  document.body.appendChild(dialog);dialog.showModal();
  const form=dialog.querySelector('form'), status=dialog.querySelector('.title-status'), results=dialog.querySelector('.title-results');
  setTimeout(()=>form.elements.query?.focus(),30);
  let controller, generation=0;
  dialog.querySelector('.close-title').onclick=()=>dialog.close();
  dialog.querySelector('.close-title-btn').onclick=()=>dialog.close();
  dialog.addEventListener('click',ev=>{if(ev.target===dialog)dialog.close();});
  dialog.addEventListener('close',()=>{
    generation++;if(controller)controller.abort();dialog.remove();
    if(opener&&typeof opener.focus==='function'&&opener.isConnected)opener.focus();
  });
  const invalidate=()=>{
    generation++;if(controller)controller.abort();results.replaceChildren();
    status.textContent='Search again with the updated options.';
    form.querySelector('button[type="submit"]').disabled=false;
  };
  form.elements.query.addEventListener('input',invalidate);
  form.elements.ai.addEventListener('change',invalidate);
  form.elements.provider_reference.addEventListener('input',invalidate);
  const showPreview=data=>{
    results.replaceChildren();
    const aiMessage=data.ai_reason==='not_requested'?'':
      data.suggested_ids.length?' · Local AI marked suggestions.':
      ` · Local AI: ${data.ai_reason||'no suggestion'}.`;
    const lookup=data.lookup_mode==='provider_id'?`${provider} ID ${data.provider_id}`:`“${data.query}”`;
    status.textContent=data.candidates.length?`${data.candidates.length} candidate(s) for ${lookup}${aiMessage}`:
      `No matching ${entry.content_type} work with a Japanese title was found. Try another query or paste a ${provider} link/ID.`;
    for(const c of data.candidates){
      const row=document.createElement('div');row.className='ti-result-row';
      row.innerHTML=`<div class="ti-result-head"><strong>${escapeHtml(c.title)}</strong>${data.suggested_ids.includes(c.provider_id)?' <span class="badge">AI</span>':''}</div>
        ${c.text_match?`<div class="ti-result-match">${c.text_match==='native_exact'?'Exact Japanese title match':c.text_match==='alias_normalized'?'Normalized alias match':'Exact alias match'}</div>`:''}
        ${c.shared_title_prefix?'<p class="ti-result-warn">Shared title prefix — verify exact work and staff before selecting.</p>':''}
        ${c.aliases.length?`<div class="muted">${escapeHtml(c.aliases.join(' / '))}</div>`:''}
        <div class="faint">${escapeHtml(c.format)}${c.staff.filter(Boolean).length?' · '+escapeHtml(c.staff.filter(Boolean).join(' / ')):''}</div>
        <div class="ti-result-foot"><a href="${escapeHtml(c.provider_url)}" target="_blank" rel="noopener">Open ${escapeHtml(c.provider_label||provider)} ${escapeHtml(c.provider_id)} ↗</a> <button type="button" class="primary ti-btn">Use this title</button></div>`;
      row.querySelector('button').onclick=async()=>{
        for(const b of results.querySelectorAll('button'))b.disabled=true;
        try{
          const saved=await fetch(`/api/logs/${id}/title-identity`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:data.token,provider_id:c.provider_id})});
          const value=await saved.json();if(!saved.ok)throw new Error(value.detail||'Save failed');
          dialog.close();refreshTitleIdentityViews();
        }catch(err){status.textContent=err.message;for(const b of results.querySelectorAll('button'))b.disabled=false;}
      };
      results.appendChild(row);
    }
  };
  form.onsubmit=async ev=>{
    ev.preventDefault();if(controller)controller.abort();controller=new AbortController();const current=++generation;
    status.textContent='Searching…';results.replaceChildren();form.querySelector('button[type="submit"]').disabled=true;
    try{
      const r=await fetch(`/api/logs/${id}/title-preview`,{method:'POST',headers:{'Content-Type':'application/json'},signal:controller.signal,
        body:JSON.stringify({query:form.elements.query.value,provider_reference:form.elements.provider_reference.value,use_local_ai:form.elements.ai.checked})});
      const data=await r.json();if(current!==generation||!dialog.isConnected)return;
      if(!r.ok)throw new Error(data.detail||'Search failed');
      if(!data.available){status.textContent=`Lookup unavailable: ${data.reason}. Your logs are unchanged.`;return;}
      titlePreviewCache.set(titlePreviewKey(entry),{at:Date.now(),data});
      showPreview(data);
    }catch(err){if(current===generation&&err.name!=='AbortError')status.textContent=err.message;}
    finally{if(current===generation&&dialog.isConnected)form.querySelector('button[type="submit"]').disabled=false;}
  };
  const saved=cachedTitlePreview(entry);
  if(saved?.available){form.elements.query.value=saved.query;showPreview(saved);}
  else if(settings.auto_suggest_enabled)form.requestSubmit();
}
"""
