"""Game matching workbench using the tracker's existing shell and controls."""


def game_matches_page(embedded=False):
    from app.web.pages import _shell
    embedded_flag = 'true' if embedded else 'false'
    body = r'''
<main id="main" class="page page-wide" tabindex="-1">
  <div class="mast">
    <h1>Match GSM games</h1>
    <div class="meta">Map GSM source names to shared games</div>
  </div>
  <div class="gm-toolbar">
    <label>Show
      <select id="gm-filter">
        <option value="review">Needs review</option>
        <option value="all">All</option>
        <option value="saved">Matched</option>
        <option value="ignored">Ignored</option>
      </select>
    </label>
    <label class="gm-search-field">Filter sources
      <input id="gm-search" type="search" aria-label="Filter recorded GSM sources" placeholder="Search recorded names…" autocomplete="off">
    </label>
    <button type="button" class="secondary" id="gm-reload">Refresh</button>
    <span id="gm-message" class="gm-status" role="status" aria-live="polite"></span>
  </div>
  <div id="gm-error" class="gm-error form-msg err" role="alert" hidden>
    <span id="gm-error-text"></span>
    <button type="button" class="secondary" id="gm-retry">Retry</button>
  </div>
  <details class="help-fold">
    <summary>Add a missing game</summary>
    <div class="help-body">
      <form id="gm-new-game" class="gm-toolbar" style="margin:0">
        <label>Title <input name="title" required maxlength="200"></label>
        <label>Kind <select name="type"><option>Visual Novel</option><option>Game</option></select></label>
        <label>VNDB ID <input name="vndb_id" placeholder="v123 (optional)"></label>
        <button type="submit" class="primary">Add game</button>
      </form>
    </div>
  </details>
  <details class="help-fold">
    <summary>How matching &amp; ignore work</summary>
    <div class="help-body">
      <p class="faint" style="margin:0">Preview a match before saving to group shared history and future uploads under one game. Optional local AI compares against stored games only (no external APIs). Ignore excludes a title and future arrivals; Discard also removes this tracker’s local copies without touching PC history.</p>
    </div>
  </details>
  <datalist id="gm-games-datalist"></datalist>
  <div class="gm-head" aria-hidden="true"><span>Name recorded by GSM</span><span></span><span>Shared game</span></div>
  <div id="gm-rows" aria-busy="true">
    <p class="gm-loading empty-state">Loading recorded GSM sources…</p>
  </div>
</main>
<script>
const GM_EMBEDDED=__GM_EMBEDDED__;
let gmData={games:[],sources:[]};
let gmGameLabelToId=new Map();
let gmCreatingGame=false;
const gmMessage=document.getElementById('gm-message');
const gmErrorBox=document.getElementById('gm-error');
const gmErrorText=document.getElementById('gm-error-text');
const gmRetryBtn=document.getElementById('gm-retry');
const gmSearchInput=document.getElementById('gm-search');
const gmFilterSelect=document.getElementById('gm-filter');

function gmGameLabel(game){
  return game.title+' · '+(game.type||'unclassified')+' · '+(game.vndb_id||game.id.slice(0,8));
}
function gmClearError(){
  if(!gmErrorBox)return;
  gmErrorBox.hidden=true;
  if(gmErrorText)gmErrorText.textContent='';
}
function gmShowError(message,showRetry){
  if(!gmErrorBox)return;
  if(gmErrorText)gmErrorText.textContent=message||'Request failed. Please try again.';
  if(gmRetryBtn)gmRetryBtn.hidden=!showRetry;
  gmErrorBox.hidden=false;
}
function gmStatus(text){if(gmMessage)gmMessage.textContent=text||'';}

async function gmRequest(path,body){
  let response;
  try{
    response=await fetch('/api/gsm/game-matches'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  }catch(_netErr){
    throw new Error('Could not reach the server. Check your connection and try again.');
  }
  let value=null;
  try{value=await response.json();}catch(_e){}
  if(!response.ok){
    let detail='';
    if(value&&typeof value.detail==='string')detail=value.detail;
    else if(value&&Array.isArray(value.detail)&&value.detail.length){
      detail=value.detail.map(item=>(item&&item.msg)?item.msg:String(item)).join('; ');
    }
    throw new Error(detail||('Request failed (HTTP '+response.status+')'));
  }
  return value;
}

function gmMatchesFilter(s,filter){
  if(filter==='all')return true;
  if(filter==='ignored')return Boolean(s.ignored);
  if(s.ignored)return false;
  if(filter==='saved')return Boolean(s.explicit);
  return !s.game_id||(s.suggestions||[]).some(g=>g.id!==s.game_id&&g.score>=0.85);
}

function gmUpdateFilterCounts(){
  if(!gmFilterSelect)return;
  const counts={review:0,all:gmData.sources.length,saved:0,ignored:0};
  for(const s of gmData.sources){
    if(gmMatchesFilter(s,'review'))counts.review++;
    if(gmMatchesFilter(s,'saved'))counts.saved++;
    if(gmMatchesFilter(s,'ignored'))counts.ignored++;
  }
  const labels={
    review:`Needs review (${counts.review})`,
    all:`All (${counts.all})`,
    saved:`Matched (${counts.saved})`,
    ignored:`Ignored (${counts.ignored})`,
  };
  for(const opt of gmFilterSelect.options){
    if(labels[opt.value])opt.textContent=labels[opt.value];
  }
}

function gmRebuildDatalist(){
  const dl=document.getElementById('gm-games-datalist');
  gmGameLabelToId=new Map();
  if(!dl)return;
  dl.replaceChildren();
  for(const game of gmData.games){
    const label=gmGameLabel(game);
    gmGameLabelToId.set(label.toLowerCase(),game.id);
    const opt=document.createElement('option');
    opt.value=label;
    dl.append(opt);
  }
}

function gmPopulateSelect(select,filterText,selectedId){
  const q=(filterText||'').trim().toLowerCase();
  select.replaceChildren();
  select.append(new Option('Choose a game…',''));
  let count=0;
  for(const game of gmData.games){
    const label=gmGameLabel(game);
    const matches=!q||label.toLowerCase().includes(q)||(game.names||[]).some(n=>String(n).toLowerCase().includes(q));
    if(matches||game.id===selectedId){
      select.append(new Option(label,game.id));
      count++;
    }
  }
  if(selectedId)select.value=selectedId;
  return count;
}

function gmRestoreFocus(triggerEl,fallbackEl){
  let target=triggerEl;
  if(target&&typeof target.closest==='function'){
    const closedMore=target.closest('details.gm-more:not([open])');
    if(closedMore)target=closedMore.querySelector('summary');
  }
  if(target&&target.isConnected&&!target.disabled&&typeof target.focus==='function'){
    target.focus();
    return;
  }
  if(fallbackEl&&fallbackEl.isConnected&&!fallbackEl.disabled&&typeof fallbackEl.focus==='function'){
    fallbackEl.focus();
  }
}

function gmRender(){
  const holder=document.getElementById('gm-rows');
  holder.replaceChildren();
  const filter=gmFilterSelect.value;
  const query=(gmSearchInput?.value||'').trim().toLowerCase();
  const sources=gmData.sources.filter(s=>{
    if(!gmMatchesFilter(s,filter))return false;
    if(!query)return true;
    const hay=[s.name||'',s.title||'',s.origin||''].join(' ').toLowerCase();
    return hay.includes(query);
  });
  if(!sources.length){
    const empty=document.createElement('p');
    empty.className='empty-state';
    if(query){
      empty.textContent=`No recorded names match “${gmSearchInput.value.trim()}”.`;
    }else if(filter==='review'){
      empty.textContent='No unmatched names. Choose All to adjust an existing association.';
    }else{
      empty.textContent='No names in this view.';
    }
    holder.append(empty);
  }
  for(const source of sources){
    const row=document.createElement('section');row.className='gm-row';
    row.innerHTML='<div class="gm-source"><strong></strong><span class="muted"></span></div><span class="gm-arrow" aria-hidden="true">→</span><div class="gm-target"><div class="gm-picker"><label class="gm-picker-search">Search shared games<input type="search" class="gm-game-filter" list="gm-games-datalist" placeholder="Type to filter or pick a game…" autocomplete="off"></label><label>Shared game<select></select></label></div><div class="gm-actions"><button type="button" class="secondary gm-preview-button">Preview match</button><button type="button" class="primary gm-accept" hidden>Accept suggestion</button><button type="button" class="secondary gm-ai">Local AI</button><details class="gm-more"><summary>More ▾</summary><div class="gm-more-menu"><button type="button" class="secondary gm-remove">Remove saved match</button><button type="button" class="secondary gm-ignore">Ignore title</button><button type="button" class="danger gm-discard">Discard local history</button></div></details></div></div><div class="gm-preview" hidden tabindex="-1"></div>';
    const displayName=source.name||'(unnamed source)';
    row.querySelector('strong').textContent=displayName;
    const previewBtn=row.querySelector('.gm-preview-button');
    if(!source.name||source.ignored)previewBtn.disabled=true;
    row.querySelector('.gm-source span').textContent=source.lines.toLocaleString()+' lines · '+(source.ignored?'ignored':source.explicit?'saved match':source.title?'linked to '+source.title:'not matched');
    const origin=document.createElement('small');origin.className='muted';origin.textContent=source.origin||'Shared GSM history';row.querySelector('.gm-source').append(origin);

    const gameFilter=row.querySelector('.gm-game-filter');
    gameFilter.setAttribute('aria-label','Search shared games for '+displayName);
    gameFilter.disabled=source.ignored;
    const select=row.querySelector('select');
    select.setAttribute('aria-label','Shared game for '+displayName);
    const initialGameId=source.game_id||(source.suggestions[0]?.id||'');
    gmPopulateSelect(select,'',initialGameId);
    select.disabled=source.ignored;

    const preview=row.querySelector('.gm-preview');
    const more=row.querySelector('.gm-more');
    let previewTrigger=null;

    function closePreview(restoreFocus){
      preview.hidden=true;
      preview.replaceChildren();
      if(restoreFocus)gmRestoreFocus(previewTrigger,previewBtn);
      previewTrigger=null;
    }

    preview.addEventListener('keydown',ev=>{
      if(ev.key==='Escape'&&!preview.hidden){
        ev.preventDefault();
        ev.stopPropagation();
        closePreview(true);
      }
    });

    gameFilter.addEventListener('input',()=>{
      const raw=gameFilter.value.trim();
      const exactId=gmGameLabelToId.get(raw.toLowerCase());
      if(exactId){
        gmPopulateSelect(select,'',exactId);
        closePreview(false);
        return;
      }
      gmPopulateSelect(select,raw,select.value);
    });
    gameFilter.addEventListener('keydown',ev=>{
      if(ev.key==='Escape'&&gameFilter.value){
        ev.preventDefault();
        ev.stopPropagation();
        gameFilter.value='';
        gmPopulateSelect(select,'',select.value);
      }
    });
    select.addEventListener('change',()=>{closePreview(false);});

    async function showPreview(gameId,triggerEl){
      gmClearError();
      try{
        const value=await gmRequest('/preview',{name:source.name,game_id:gameId});
        previewTrigger=triggerEl||previewBtn;
        preview.replaceChildren();preview.hidden=false;
        const title=document.createElement('strong');title.textContent=source.name+' → '+value.target;preview.append(title);
        const counts=document.createElement('p');counts.textContent=value.changed_lines.toLocaleString()+' of '+value.lines.toLocaleString()+' lines will change game association.'+(value.already_skipped?' Previously skipped lines stay excluded.':'');preview.append(counts);
        for(const sample of value.samples){const line=document.createElement('blockquote');line.textContent=sample;preview.append(line);}
        const bar=document.createElement('div');bar.className='gm-actions';bar.style.marginTop='0.5rem';
        if(value.export_pending){
          const warning=document.createElement('p');warning.textContent='Finish or skip the pending GSM export first, then preview this match again.';preview.append(warning);
          const closeBtn=document.createElement('button');closeBtn.type='button';closeBtn.className='secondary';closeBtn.textContent='Close';
          closeBtn.addEventListener('click',()=>closePreview(true));
          bar.append(closeBtn);preview.append(bar);
          closeBtn.focus();
          return;
        }
        const apply=document.createElement('button');apply.type='button';apply.className='primary';apply.textContent=gameId?'Save match':'Remove match';
        const cancel=document.createElement('button');cancel.type='button';cancel.className='secondary';cancel.textContent='Cancel';
        cancel.addEventListener('click',()=>closePreview(true));
        apply.addEventListener('click',async()=>{
          apply.disabled=true;
          try{
            await gmRequest('/apply',{name:source.name,game_id:gameId,revision:value.revision});
            await gmLoad();
            gmStatus(gameId?'Match saved for existing history and future syncs.':'Original game associations restored.');
          }catch(error){
            gmShowError(error.message,false);
            gmStatus(error.message);
            apply.disabled=false;
          }
        });
        bar.append(apply,cancel);
        preview.append(bar);
        cancel.focus();
      }catch(error){
        gmShowError(error.message,false);
        gmStatus(error.message);
      }
    }

    async function sourcePolicy(action,triggerEl){
      gmClearError();
      try{
        const value=await gmRequest('/source-preview',{name:source.name,action});
        if(value.export_pending){gmStatus('Finish or skip the pending GSM export first.');return;}
        previewTrigger=triggerEl||more.querySelector('summary');
        const message=action==='discard'?`Discard ${value.lines} local history lines for “${displayName}” and ignore future arrivals? Original PC history is unchanged.`:
          action==='ignore'?`Ignore “${displayName}”? Its ${value.lines} local lines will be excluded and future arrivals skipped.`:
          `Enable future arrivals for “${displayName}” again? Discarded history will not be restored.`;
        preview.replaceChildren();preview.hidden=false;
        const p=document.createElement('p');p.style.margin='0 0 0.65rem';p.textContent=message;
        const bar=document.createElement('div');bar.className='gm-actions';bar.style.marginTop='0';
        const ok=document.createElement('button');ok.type='button';ok.className=action==='restore'?'primary':'danger';
        ok.textContent=action==='discard'?'Confirm discard':action==='ignore'?'Confirm ignore':'Confirm restore';
        const cancel=document.createElement('button');cancel.type='button';cancel.className='secondary';cancel.textContent='Cancel';
        cancel.onclick=()=>closePreview(true);
        ok.onclick=async()=>{
          ok.disabled=true;
          try{
            await gmRequest('/source-policy',{name:source.name,action,revision:value.revision});
            await gmLoad();gmStatus(action==='restore'?'Source enabled again.':action==='discard'?'Local history discarded; future arrivals ignored.':'Title ignored; existing local history retained.');
          }catch(error){gmShowError(error.message,false);gmStatus(error.message);ok.disabled=false;}
        };
        bar.append(ok,cancel);preview.append(p,bar);
        cancel.focus();
      }catch(error){
        gmShowError(error.message,false);
        gmStatus(error.message);
      }
    }

    const ignore=row.querySelector('.gm-ignore');ignore.textContent=source.ignored?'Stop ignoring':'Ignore title';ignore.onclick=()=>sourcePolicy(source.ignored?'restore':'ignore',ignore);
    const discard=row.querySelector('.gm-discard');discard.hidden=!source.lines;discard.onclick=()=>sourcePolicy('discard',discard);
    const exact=source.suggestions.filter(s=>s.exact===true);
    const accept=row.querySelector('.gm-accept');accept.hidden=source.ignored||source.explicit||exact.length!==1;
    accept.onclick=async()=>{
      gmClearError();
      accept.disabled=true;
      try{
        const body={name:source.name,game_id:exact[0].id};
        await gmRequest('/accept-suggestion',body);await gmLoad();gmStatus('Exact-name match saved for existing history and future uploads.');
      }catch(error){gmShowError(error.message,false);gmStatus(error.message);accept.disabled=false;}
    };
    if(exact.length===1&&!source.ignored){const hint=document.createElement('p');hint.className='muted';hint.style.margin='0';hint.textContent='Suggested: '+exact[0].title+' (matching stored game name)';row.querySelector('.gm-source').append(hint);}
    const ai=row.querySelector('.gm-ai');ai.disabled=!source.name||source.ignored;
    ai.onclick=async()=>{
      gmClearError();
      ai.disabled=true;gmStatus('Comparing the source name with stored games locally…');
      try{
        const value=await gmRequest('/suggestions',{name:source.name});
        if(!value.available){gmStatus('Local comparison unavailable: '+value.reason);return;}
        const candidates=value.suggestions||[];
        if(!candidates.length){gmStatus('Local model has no strong suggestion. Choose a game manually.');return;}
        previewTrigger=ai;
        preview.replaceChildren();preview.hidden=false;
        const note=document.createElement('p');note.textContent='Local AI suggestions from stored games. Review a match before saving.';preview.append(note);
        const bar=document.createElement('div');bar.className='gm-actions';bar.style.marginTop='0.4rem';
        let firstBtn=null;
        for(const candidate of candidates){
          const button=document.createElement('button');button.type='button';button.className='secondary';button.textContent='Review '+candidate.display_title;
          button.onclick=()=>{gameFilter.value='';gmPopulateSelect(select,'',candidate.series_key);showPreview(candidate.series_key,ai);};
          if(!firstBtn)firstBtn=button;
          bar.append(button);
        }
        const cancelBtn=document.createElement('button');cancelBtn.type='button';cancelBtn.className='secondary';cancelBtn.textContent='Close';
        cancelBtn.onclick=()=>closePreview(true);
        bar.append(cancelBtn);
        preview.append(bar);
        (firstBtn||cancelBtn).focus();
        gmStatus('Local comparison complete; no game association was changed.');
      }catch(error){gmShowError(error.message,false);gmStatus(error.message);}finally{ai.disabled=false;}
    };
    previewBtn.addEventListener('click',()=>{if(select.value)showPreview(select.value,previewBtn);else gmStatus('Choose the shared game first.');});
    const remove=row.querySelector('.gm-remove');remove.hidden=!source.explicit||source.ignored;remove.addEventListener('click',()=>{more.open=false;showPreview(null,remove);});
    more.querySelectorAll('button').forEach(b=>b.addEventListener('click',()=>{more.open=false;}));
    more.addEventListener('toggle',()=>{
      if(!more.open)return;
      const menu=more.querySelector('.gm-more-menu');
      if(!menu)return;
      menu.classList.remove('align-left');
      menu.style.transform='';
      let r=menu.getBoundingClientRect();
      if(r.left<8){
        menu.classList.add('align-left');
        r=menu.getBoundingClientRect();
      }
      if(r.right>window.innerWidth-8){
        const shift=Math.max(8-r.left, window.innerWidth-8-r.right);
        menu.style.transform=`translateX(${Math.round(shift)}px)`;
      }
    });
    more.addEventListener('keydown',ev=>{if(ev.key==='Escape'){ev.preventDefault();ev.stopPropagation();more.open=false;more.querySelector('summary')?.focus();}});
    holder.append(row);
  }
  holder.setAttribute('aria-busy','false');
}

async function gmLoad(){
  const holder=document.getElementById('gm-rows');
  const reloadBtn=document.getElementById('gm-reload');
  gmClearError();
  holder.setAttribute('aria-busy','true');
  if(!gmData.sources.length){
    holder.replaceChildren();
    const loading=document.createElement('p');
    loading.className='gm-loading empty-state';
    loading.textContent='Loading recorded GSM sources…';
    holder.append(loading);
  }
  if(reloadBtn){reloadBtn.disabled=true;}
  try{
    gmData=await gmRequest('');
    gmRebuildDatalist();
    gmUpdateFilterCounts();
    gmRender();
    gmStatus(gmData.sources.length+' recorded names · '+gmData.games.length+' shared games');
  }catch(error){
    holder.replaceChildren();
    holder.setAttribute('aria-busy','false');
    gmShowError(error.message,true);
    gmStatus('Failed to load GSM game matches.');
  }finally{
    if(reloadBtn){reloadBtn.disabled=false;}
  }
}

gmFilterSelect.addEventListener('change',gmRender);
gmSearchInput.addEventListener('input',gmRender);
gmSearchInput.addEventListener('keydown',ev=>{
  if(ev.key==='Escape'&&gmSearchInput.value){
    ev.preventDefault();
    ev.stopPropagation();
    gmSearchInput.value='';
    gmRender();
  }
});
document.getElementById('gm-reload').addEventListener('click',gmLoad);
if(gmRetryBtn)gmRetryBtn.addEventListener('click',gmLoad);
document.addEventListener('click',ev=>{
  document.querySelectorAll('details.gm-more[open]').forEach(d=>{if(!d.contains(ev.target))d.open=false;});
});
document.addEventListener('keydown',ev=>{
  if(!GM_EMBEDDED||ev.key!=='Escape'||ev.defaultPrevented)return;
  const openMore=document.querySelector('details.gm-more[open]');
  if(openMore){openMore.open=false;openMore.querySelector('summary')?.focus();return;}
  const ae=document.activeElement;
  if(ae&&(ae.tagName==='INPUT'||ae.tagName==='TEXTAREA')&&String(ae.value||'').length>0)return;
  if(ae&&ae.tagName==='SELECT')return;
  if(window.parent&&window.parent!==window&&typeof window.parent.postMessage==='function'){
    window.parent.postMessage({type:'gsm-matches-close'},window.location.origin);
  }
});
document.getElementById('gm-new-game').addEventListener('submit',async event=>{
  event.preventDefault();
  if(gmCreatingGame)return;
  const form=event.currentTarget;
  const submitBtn=form.querySelector('button[type="submit"]');
  const origLabel=submitBtn?submitBtn.textContent:'Add game';
  gmCreatingGame=true;
  gmClearError();
  if(submitBtn){submitBtn.disabled=true;submitBtn.setAttribute('aria-busy','true');submitBtn.textContent='Creating…';}
  const fields=new FormData(form);
  try{
    await gmRequest('/game',{title:fields.get('title'),type:fields.get('type'),vndb_id:fields.get('vndb_id')||null});
    form.reset();
    await gmLoad();
    gmStatus('Game added. Choose it next to the recorded name and preview the match.');
  }catch(error){
    gmShowError(error.message,false);
    gmStatus(error.message);
  }finally{
    gmCreatingGame=false;
    if(submitBtn){submitBtn.disabled=false;submitBtn.removeAttribute('aria-busy');submitBtn.textContent=origLabel;}
  }
});
gmLoad();
</script>'''.replace('__GM_EMBEDDED__', embedded_flag)
    css = '''
    .gm-toolbar{display:flex;flex-wrap:wrap;align-items:end;gap:0.85rem;margin:0.85rem 0}
    .gm-toolbar label,.gm-target label{display:grid;gap:.3rem;margin:0}
    .gm-search-field{flex:1 1 13rem;min-width:11rem}
    .gm-status{font-family:var(--mono);font-size:0.8rem;color:var(--muted)}
    .gm-error{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.65rem;margin:0.5rem 0 0.85rem;border-radius:var(--radius-inner)}
    .gm-error[hidden]{display:none}
    .gm-head,.gm-row{display:grid;grid-template-columns:minmax(0,1fr) 2rem minmax(0,1.5fr);gap:1rem}
    .gm-head{font-size:.75rem;font-weight:700;text-transform:uppercase;letter-spacing:.05em;padding:.75rem 0 .5rem;color:var(--muted)}
    .gm-row{padding:1.1rem 0;border-top:1px solid var(--line)}
    .gm-source{display:grid;align-content:start;gap:.35rem;overflow-wrap:anywhere}
    .gm-arrow{padding-top:1.3rem;font-size:1.25rem;color:var(--muted)}
    .gm-picker{display:grid;gap:0.45rem}
    .gm-target select,.gm-target input.gm-game-filter{max-width:100%;width:100%}
    .gm-actions{display:flex;gap:.45rem;flex-wrap:wrap;align-items:center;margin-top:.55rem}
    .gm-more{position:relative}
    .gm-more > summary{list-style:none;cursor:pointer;padding:.4rem .65rem;border:1px solid var(--line-strong);border-radius:var(--radius-inner);background:var(--panel-2);color:var(--ink-soft);font-size:.8rem;font-weight:700;min-height:2rem;display:inline-flex;align-items:center}
    .gm-more > summary::-webkit-details-marker{display:none}
    .gm-more > summary:hover{border-color:var(--accent);color:var(--ink)}
    .gm-more-menu{position:absolute;right:0;top:calc(100% + 4px);z-index:10;min-width:12.5rem;max-width:calc(100vw - 1.5rem);padding:.35rem;border:1px solid var(--line-strong);border-radius:var(--radius);background:var(--panel);box-shadow:var(--sheet-shadow);display:flex;flex-direction:column;gap:.3rem}
    .gm-more-menu.align-left{right:auto;left:0}
    .gm-more-menu button{width:100%;text-align:left}
    .gm-more-menu button[hidden]{display:none}
    .gm-preview{grid-column:1/-1;padding:.85rem 1rem;border-left:3px solid var(--accent);border-radius:var(--radius-inner);background:var(--panel-2)}
    .gm-preview[hidden]{display:none}.gm-preview blockquote{margin:.55rem 0;padding-left:.85rem;border-left:2px solid var(--line-strong);color:var(--ink-soft);line-height:1.5;overflow-wrap:anywhere}
    @media(max-width:700px){.gm-head{display:none}.gm-row{grid-template-columns:minmax(0,1fr)}.gm-arrow{padding:0}.gm-preview{grid-column:1}}
    @media(max-width:768px),(pointer:coarse){.gm-more > summary{min-height:var(--hit);padding:.45rem .75rem}.gm-toolbar input,.gm-toolbar select,.gm-target select,.gm-target input.gm-game-filter{font-size:16px;min-height:var(--hit)}}
    '''
    if embedded:
        css += 'header.topbar,.skip-link,#fab-log,.mast{display:none!important}body{padding:0!important}main.page{width:100%;max-width:none;margin:0;border:0;border-radius:0;box-shadow:none;background:var(--paper)}'
    return _shell('Match GSM games · Immersion Tracker', body, active='gsm', extra_css=css)
