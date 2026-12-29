"""Shared Tadoku queue JS used by home embed and /queue page."""

from app.web.title_identity_ui import TITLE_IDENTITY_JS

# Single source of truth for queue list + approve/skip actions.
QUEUE_JS = TITLE_IDENTITY_JS + r"""
function escapeHtml(s){if(typeof window!=='undefined'&&typeof window.litEsc==='function')return window.litEsc(s);return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function epLabel(e){
  const ct=(e.content_type||'').toLowerCase();
  const s=e.season, ep=e.episode;
  // Movies are single works — never S00E00 (Plex often sends 0/0).
  if(ct==='movie'||ct==='film') return '—';
  if((ct==='manga'||ct==='book'||ct==='comic') && ep!=null && (s==null||s==='')) return `Vol ${ep}`;
  const sn=(s===''||s==null)?null:Number(s);
  const en=(ep===''||ep==null)?null:Number(ep);
  if(sn===0 && en===0) return '—';
  if(sn!=null && !Number.isNaN(sn) && en!=null && !Number.isNaN(en)){
    if(sn===0 && en===0) return '—';
    return `S${String(sn).padStart(2,'0')}E${String(en).padStart(2,'0')}`;
  }
  if(sn!=null && !Number.isNaN(sn) && sn!==0) return `S${String(sn).padStart(2,'0')}`;
  if(en!=null && !Number.isNaN(en) && en!==0) return `E${String(en).padStart(2,'0')}`;
  return '—';
}
function isYouTube(e){
  const ct=(e.content_type||'').toLowerCase();
  const src=(e.source||'').toLowerCase();
  return ct==='youtube' || src==='youtube';
}
function groupKey(e){
  // All YouTube logs share one queue group (manual review / batch approve)
  if(isYouTube(e)) return 'yt:all';
  if(e.series_key) return 'sk:'+e.series_key;
  return 't:'+(e.content_type||'')+'|'+(e.title||'');
}
function groupTitle(e){
  if(isYouTube(e)) return 'YouTube';
  if(e.series_key) return e.title || e.series_key;
  return e.title || '(untitled)';
}
function sortEp(a,b){
  const as=a.season==null?9999:a.season, bs=b.season==null?9999:b.season;
  if(as!==bs) return as-bs;
  const ae=a.episode==null?9999:a.episode, be=b.episode==null?9999:b.episode;
  if(ae!==be) return ae-be;
  return a.id-b.id;
}
function sortYouTube(a,b){
  const ta=a.timestamp||'', tb=b.timestamp||'';
  if(ta!==tb) return ta<tb?-1:1;
  return a.id-b.id;
}
function setMsg(t){
  const el=document.getElementById('msg');
  if(el) el.textContent=t||'';
}
function pendingCompletion(e){
  const notes=String(e.notes||'');
  const m=notes.match(/pages\s+(\d+)\s*(?:→|->)\s*(\d+)\s*\(\+(\d+)\)/i);
  const totalM=notes.match(/(?:^|[;\s])total=(\d+)/i);
  const doneNote=/\bcompleted\b/i.test(notes);
  const current=Math.max(0,Number(e.amount)||0);
  const already=Math.max(0,Number(e.mokuro_logged_pages)||0);
  const end=m?Number(m[2]):0;
  const total=totalM?Number(totalM[1]):(doneNote?end:0);
  const src=(e.source||'').toLowerCase();
  // Mobile/TV watch-history rows often lack percentDurationWatched: never treat as finished.
  if(/(?:^|[;\s])progress=unknown\b/i.test(notes)){
    return { finished: false, label: 'Unfinished', detail: 'mobile · progress unknown' };
  }
  if(src==='mokuro' || src==='fushi' || total>0 || m){
    const finished=doneNote || (total>0 && (end>=total || already+current>=total));
    const reached=Math.max(end, already+current);
    const pct=total>0?Math.min(100, Math.round((reached/total)*100)):null;
    const detail=total>0?`${reached}/${total} (${pct}%)`:(doneNote?'complete':'');
    return { finished, label: finished?'Finished':'Unfinished', detail };
  }
  if(e.watch_ratio!=null && Number(e.watch_ratio)<0.85){
    const pct=Math.round(Number(e.watch_ratio)*100);
    return { finished: false, label: 'Unfinished', detail: `${pct}% watched` };
  }
  return { finished: true, label: 'Finished', detail: '' };
}
function mokuroPagesHtml(e){
  const src=(e.source||'').toLowerCase();
  const notes=String(e.notes||'');
  const m=notes.match(/pages\s+(\d+)\s*→\s*(\d+)\s*\(\+(\d+)\)/i);
  const totalM=notes.match(/(?:^|[;\s])total=(\d+)/i);
  if(src!=='mokuro' && !(src==='fushi' && (m||totalM))) return `${e.amount} ${escapeHtml(e.unit||'')}`;
  const done=/\bcompleted\b/i.test(notes);
  const current=Math.max(0,Number(e.amount)||0);
  const already=src==='mokuro'?Math.max(0,Number(e.mokuro_logged_pages)||0):(m?Math.max(0,Number(m[1])):0);
  const end=m?Number(m[2]):0;
  const total=totalM?Number(totalM[1]):(done?end:0);
  const ok=done||(total>0 && (end>=total || already+current>=total));
  const check=ok?' <span class="mokuro-ok" aria-label="complete">✓</span>':'';
  const amountLabel=e.tadoku_status==='pushed'?'Pages submitted by this log':'Pages to submit with this log';
  return `<span class="mokuro-pages" aria-label="${already} prior pages, ${current} pages in this log, ${total||'unknown'} volume pages${ok?', complete':''}"><span class="mokuro-logged" title="Prior pages">${already}</span> + <span class="mokuro-current" title="${amountLabel}">${current}</span> / <span class="mokuro-total${ok?' done':''}" title="Volume pages${ok?' — complete':''}">${total||'?'}${check}</span></span>`;
}
/** Last [tadoku] … line from log notes (submit failure detail). */
function tadokuFailFromNotes(notes){
  if(!notes) return '';
  const lines=String(notes).split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
  let last='';
  for(const line of lines){
    if(/^\[tadoku\]/i.test(line)) last=line.replace(/^\[tadoku\]\s*/i,'');
  }
  return last;
}
function formatProcessFailures(results){
  if(!results||!results.length) return '';
  const fails=results.filter(r=>r&&(r.status==='failed'||r.error));
  if(!fails.length) return '';
  return ' · ' + fails.slice(0,5).map(r=>{
    const err=(r.error||r.note||'failed').toString().replace(/\s+/g,' ').slice(0,160);
    return `#${r.id}: ${err}`;
  }).join(' | ');
}
function numOrNull(v){
  if(v===''||v==null) return null;
  const n=Number(v);
  return Number.isFinite(n)?n:null;
}

function qlIsReadingVol(ct){
  ct=(ct||'').toLowerCase();
  return ct==='manga'||ct==='book';
}
function setQueueCount(shown, total){
  const effective=(total!=null && Number.isFinite(Number(total)))?Number(total):Number(shown||0);
  const b=document.getElementById('q-count');
  if(!b) return;
  b.textContent=String(effective);
  b.classList.toggle('zero', effective===0);
  const sub=document.getElementById('q-sub');
  if(sub){
    if(!effective) sub.textContent='queue clear';
    else if(total!=null && effective>Number(shown||0)) sub.textContent=`${effective} item(s) need attention (showing ${Number(shown||0)})`;
    else sub.textContent=`${effective} item(s) need attention`;
  }
}
function syncNavInboxBadge(){
  if(typeof window!=='undefined' && typeof window.refreshNavInboxBadge==='function'){
    try{ window.refreshNavInboxBadge(); }catch(e){}
  }
}
function showQueueUndoToast(msg, onUndo, undoLabel){
  if(typeof window!=='undefined' && typeof window.showAppToast==='function'){
    window.showAppToast(msg, { onUndo, undoLabel: undoLabel||'Undo', ms: 10000 });
  }
}
function setQueueBtnBusy(btn, busy, workingLabel){
  if(!btn) return;
  if(busy){
    if(btn.dataset && !btn.dataset.busyOrigLabel){
      btn.dataset.busyOrigLabel=btn.textContent||'';
    }
    btn.disabled=true;
    if(typeof btn.setAttribute==='function') btn.setAttribute('aria-busy','true');
    if(workingLabel) btn.textContent=workingLabel;
  }else{
    btn.disabled=false;
    if(typeof btn.removeAttribute==='function') btn.removeAttribute('aria-busy');
    if(btn.dataset && btn.dataset.busyOrigLabel!=null && btn.dataset.busyOrigLabel!==''){
      btn.textContent=btn.dataset.busyOrigLabel;
      delete btn.dataset.busyOrigLabel;
    }
  }
}
function snapshotQueueEntryForUndo(entryOrId){
  if(entryOrId!=null && typeof entryOrId==='object'){
    const id=Number(entryOrId.id);
    if(!Number.isFinite(id) || id<=0) return null;
    const st=String(entryOrId.tadoku_status||'').trim().toLowerCase();
    const mode=String(entryOrId.tadoku_mode||'').trim().toLowerCase();
    const snap={ id, tadoku_status: st || 'pending' };
    if(mode) snap.tadoku_mode=mode;
    return snap;
  }
  const id=Number(entryOrId);
  if(!Number.isFinite(id) || id<=0) return null;
  return { id, tadoku_status: 'pending' };
}
function snapshotQueueEntriesByIds(ids){
  const out=[];
  const seen=new Set();
  const all=_queueAllEntries||[];
  for(const rawId of (ids||[])){
    const id=Number(rawId);
    if(!Number.isFinite(id) || id<=0 || seen.has(id)) continue;
    seen.add(id);
    const found=_queueEntriesById.get(id) || all.find(e=>Number(e&&e.id)===id);
    out.push(found ? snapshotQueueEntryForUndo(found) : { id, tadoku_status: 'pending' });
  }
  return out.filter(Boolean);
}
async function restoreSkippedLogs(entriesOrIds){
  const items=[];
  const seen=new Set();
  for(const raw of (entriesOrIds||[])){
    const snap=snapshotQueueEntryForUndo(raw);
    if(!snap || seen.has(snap.id)) continue;
    seen.add(snap.id);
    const payload={ id: snap.id, tadoku_status: snap.tadoku_status || 'pending' };
    if(snap.tadoku_mode) payload.tadoku_mode=snap.tadoku_mode;
    items.push(payload);
  }
  if(!items.length) return false;
  const r=await fetch('/api/queue/restore',{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({ entries: items }),
  });
  let j=null; try{ j=await r.json(); }catch(e){}
  if(!r.ok){
    const detail=(j && j.detail) ? String(j.detail) : `HTTP ${r.status}`;
    throw new Error(detail);
  }
  return true;
}

/* Next automatic process_ready (scheduler) */
let _autoNextAt=null;   // Date or null
let _autoEnabled=true;
let _autoTickTimer=null;
let _autoRefreshTimer=null;

function fmtQueueCountdown(sec){
  if(sec<=0) return '0:00';
  const m=Math.floor(sec/60);
  const s=sec%60;
  return `${m}:${String(s).padStart(2,'0')}`;
}
function paintAutoChip(){
  const el=document.getElementById('auto-chip');
  if(!el) return;
  el.classList.remove('off','soon');
  if(!_autoEnabled){
    el.textContent='auto off';
    el.classList.add('off');
    el.title='Scheduler disabled';
    return;
  }
  if(!_autoNextAt){
    el.textContent='auto …';
    el.title='Waiting for schedule';
    return;
  }
  const sec=Math.max(0, Math.ceil((_autoNextAt.getTime()-Date.now())/1000));
  if(sec<=0){
    el.textContent='auto ·';
    el.title='Submitting…';
    return;
  }
  el.textContent=`auto ${fmtQueueCountdown(sec)}`;
  el.title=`Next automatic submit in ${fmtQueueCountdown(sec)}`;
  if(sec<=15) el.classList.add('soon');
}
function startAutoChip(){
  if(_autoTickTimer) return;
  _autoTickTimer=setInterval(()=>{
    paintAutoChip();
    // After fire time, re-fetch next_run (job may have rescheduled)
    if(_autoNextAt && Date.now()>=_autoNextAt.getTime()){
      refreshAutoSchedule();
    }
  },1000);
  if(!_autoRefreshTimer){
    // Drift-correct next_run from server occasionally
    _autoRefreshTimer=setInterval(refreshAutoSchedule, 60000);
  }
}
async function refreshAutoSchedule(){
  try{
    const s=await (await fetch('/api/tadoku/settings')).json();
    applyAutoSchedule(s.auto_process);
  }catch(e){}
}
function applyAutoSchedule(ap){
  if(!ap){
    _autoEnabled=false;
    _autoNextAt=null;
    paintAutoChip();
    return;
  }
  _autoEnabled=!!ap.enabled;
  if(ap.next_process_at){
    const d=new Date(ap.next_process_at);
    _autoNextAt=isNaN(d.getTime())?null:d;
  }else{
    _autoNextAt=null;
  }
  paintAutoChip();
  startAutoChip();
}
function sessionLabel(s){
  const st=s.session_status||(s.session_cookie_configured?'unknown':'missing');
  const map={
    ok:'session ✓',
    missing:'session MISSING',
    expired:'session EXPIRED',
    error:'session ERROR',
    skipped:'session (dry-run)',
    disabled:'session (live off)',
    unknown:s.session_cookie_configured?'session ?':'session MISSING',
  };
  return map[st]||('session '+st);
}
function authLabel(s){
  if(s.tadoku_credentials_configured) return 'login ✓';
  if(s.tadoku_password_configured||s.tadoku_username) return 'login partial';
  return 'login MISSING';
}
let _tadokuLastSettings=null;
let _tadokuContestsState=null;
let _tadokuRegistrations=[];
let _tadokuRegsMessage='';
let _tadokuDrawerUserClosed=false;
let _queueEntriesById=new Map();

function ensureTadokuPullToolbarButton(){
  const cluster=document.querySelector('#queue-fold .process-cluster');
  if(!cluster || document.getElementById('btn-tadoku-pull-bar')) return;
  const btn=document.createElement('button');
  btn.type='button';
  btn.className='secondary';
  btn.id='btn-tadoku-pull-bar';
  btn.textContent='Pull from Tadoku';
  btn.title='Import logs submitted directly on tadoku.app into local tracker';
  btn.onclick=()=>pullFromTadoku(btn);
  cluster.appendChild(btn);
}

function ensureTadokuDrawer(){
  ensureTadokuPullToolbarButton();
  let panel=document.getElementById('tadoku-account-panel');
  if(panel) return panel;
  const anchor=document.getElementById('session-banner')||document.getElementById('contest');
  if(!anchor || !anchor.parentNode) return null;
  panel=document.createElement('details');
  panel.id='tadoku-account-panel';
  panel.className='tadoku-panel';
  panel.innerHTML=`
    <summary>
      <span class="td-chev">▶</span>
      <span>Tadoku account &amp; contests</span>
      <span id="tadoku-panel-pills" style="display:inline-flex;gap:0.35rem;flex-wrap:wrap;align-items:center"></span>
    </summary>
    <div class="tadoku-panel-body">
      <div id="tadoku-account-section"></div>
      <div id="tadoku-contests-section"></div>
      <div id="tadoku-modes-section"></div>
    </div>`;
  panel.addEventListener('toggle',()=>{
    if(!panel.open) _tadokuDrawerUserClosed=true;
    else if(!_tadokuRegistrations.length && !_tadokuRegsMessage){
      loadTadokuRegistrations({silent:true});
    }
  });
  anchor.parentNode.insertBefore(panel, anchor.nextSibling);
  return panel;
}

function parseUtcIsoMs(raw){
  if(raw==null) return NaN;
  let s=String(raw).trim();
  if(!s) return NaN;
  if(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}/.test(s)) s=s.replace(' ', 'T');
  if(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/.test(s)) s+='Z';
  return Date.parse(s);
}

function isLogOlderThan24h(e, nowMs){
  if(!e || !e.timestamp) return false;
  const t=parseUtcIsoMs(e.timestamp);
  if(!Number.isFinite(t)) return false;
  const ref=Number.isFinite(nowMs)?nowMs:Date.now();
  return (ref-t) > 24*60*60*1000;
}

function qPad2(n){
  return String(n).padStart(2,'0');
}

function fmtQueueWhen(raw){
  if(!raw) return '—';
  const ms=parseUtcIsoMs(raw);
  if(!Number.isFinite(ms)) return String(raw).slice(0,16).replace('T',' ');
  const d=new Date(ms);
  return `${d.getFullYear()}-${qPad2(d.getMonth()+1)}-${qPad2(d.getDate())} ${qPad2(d.getHours())}:${qPad2(d.getMinutes())}`;
}

function showTadokuConfirmDialog(opts){
  return new Promise((resolve)=>{
    const opener=(typeof document!=='undefined')?document.activeElement:null;
    const prev=document.querySelector('dialog.tadoku-warn-dialog');
    if(prev) prev.remove();
    const dlg=document.createElement('dialog');
    dlg.className='modal-dialog tadoku-warn-dialog';
    const titleId='td-confirm-title';
    if(typeof dlg.setAttribute==='function') dlg.setAttribute('aria-labelledby', titleId);
    const title=escapeHtml(opts.title||'Confirm action');
    const bodyHtml=opts.bodyHtml||'';
    const okLabel=escapeHtml(opts.confirmLabel||'Continue');
    const okCls=opts.danger?'danger':'approve';
    const cancelLabel=escapeHtml(opts.cancelLabel||'Cancel');
    dlg.innerHTML=`
      <div class="modal-head">
        <h2 id="${titleId}">${title}</h2>
        <button type="button" class="secondary td-dlg-x" aria-label="Close">×</button>
      </div>
      <div class="td-dlg-body">${bodyHtml}</div>
      <div class="td-dlg-actions">
        <button type="button" class="secondary td-dlg-cancel">${cancelLabel}</button>
        <button type="button" class="${okCls} td-dlg-ok">${okLabel}</button>
      </div>`;
    let done=false;
    const finish=(val)=>{
      if(done) return;
      done=true;
      try{ if(dlg.open) dlg.close(); }catch(e){}
      dlg.remove();
      if(opener && typeof opener.focus==='function' && opener.isConnected!==false){
        try{ opener.focus(); }catch(e){}
      }
      resolve(val);
    };
    dlg.querySelector('.td-dlg-x')?.addEventListener('click',()=>finish(false));
    dlg.querySelector('.td-dlg-cancel')?.addEventListener('click',()=>finish(false));
    dlg.querySelector('.td-dlg-ok')?.addEventListener('click',()=>finish(true));
    dlg.addEventListener('cancel',(ev)=>{ ev.preventDefault(); finish(false); });
    dlg.addEventListener('click',(ev)=>{ if(ev.target===dlg) finish(false); });
    dlg.addEventListener('keydown',(ev)=>{
      if(typeof window!=='undefined' && typeof window.litTrapFocus==='function') window.litTrapFocus(dlg, ev);
    });
    document.body.appendChild(dlg);
    if(typeof dlg.showModal==='function') dlg.showModal();
    else dlg.setAttribute('open','open');
    const cancelBtn=dlg.querySelector('.td-dlg-cancel');
    if(cancelBtn && typeof cancelBtn.focus==='function'){
      try{ cancelBtn.focus(); }catch(e){}
    }
  });
}

function paintTadokuPanelPills(){
  const pills=document.getElementById('tadoku-panel-pills');
  if(!pills) return;
  const bits=[];
  const s=_tadokuLastSettings;
  if(s){
    const st=s.session_status||'';
    const cls=(st==='ok'||st==='disabled'||st==='skipped')?'ok':((st==='expired'||st==='missing')?'ended':'warn');
    bits.push(`<span class="tadoku-badge ${cls}">${escapeHtml(sessionLabel(s))}</span>`);
  }
  const c=_tadokuContestsState;
  if(c){
    const activeN=(c.active_registration_ids||[]).length;
    const endedN=(c.ended_registration_ids||[]).length;
    if(activeN>0) bits.push(`<span class="tadoku-badge ok">${activeN} contest${activeN===1?'':'s'}</span>`);
    else bits.push(`<span class="tadoku-badge warn">no active contest</span>`);
    if(endedN>0) bits.push(`<span class="tadoku-badge ended">${endedN} ended</span>`);
  }
  pills.innerHTML=bits.join('');
}

function paintContestLine(){
  const el=document.getElementById('contest');
  if(!el || !_tadokuLastSettings) return;
  const s=_tadokuLastSettings;
  const c=_tadokuContestsState;
  const yamlC=s.contest||{};
  const activeIds=c?(c.active_registration_ids||[]):(yamlC.registration_id?[yamlC.registration_id]:[]);
  const endedIds=c?(c.ended_registration_ids||[]):[];
  let contestName=(c&&c.race_contest_name)||yamlC.name||'No contest';
  if(activeIds.length>1) contestName=`${contestName} (+${activeIds.length-1} more)`;
  const reg=activeIds.length
    ?`reg ✓ (${activeIds.length})`
    :(endedIds.length?'reg ENDED':'reg MISSING');
  const endedTxt=endedIds.length?` · ${endedIds.length} ENDED`:'';
  const cook=sessionLabel(s);
  const auth=authLabel(s);
  const src=s.session_cookie_source&&s.session_cookie_source!=='none'
    ?` (${s.session_cookie_source})`:'';
  el.textContent=
    `${contestName} · ${reg}${endedTxt} · ${auth} · ${cook}${src} · ${s.auto_submit_on_approve?'auto-submit on':'manual submit'}`;
}

function paintSessionAlertBanner(s){
  if(!s) return;
  const panel=ensureTadokuDrawer();
  const ban=document.getElementById('session-banner');
  const st=s.session_status||'';
  const credsOk=!!s.tadoku_credentials_configured;
  const healthy=(st==='ok'||st==='disabled'||st==='skipped')&&credsOk;
  const detail=escapeHtml(s.session_detail||'');
  const endedWarn=(_tadokuContestsState&&_tadokuContestsState.warnings&&_tadokuContestsState.warnings.length)
    ?_tadokuContestsState.warnings
    :[];
  if(ban){
    ban.classList.remove('warn','bad','ok','hidden');
    if(healthy && !endedWarn.length){
      ban.classList.add('hidden');
      ban.innerHTML='';
    }else if(!healthy){
      if(st==='expired'||st==='missing'||!credsOk) ban.classList.add('bad');
      else ban.classList.add('warn');
      ban.innerHTML=`<div class="session-banner-text"><b>${escapeHtml(sessionLabel(s))}</b>
        · ${escapeHtml(authLabel(s))}${detail?` — ${detail}`:''}
        ${endedWarn.length?`<br>${endedWarn.map(escapeHtml).join('<br>')}`:''}</div>`;
      if(panel && !_tadokuDrawerUserClosed) panel.open=true;
    }else{
      ban.classList.add('warn');
      ban.innerHTML=`<div class="session-banner-text"><b>Ended contest selected:</b> ${endedWarn.map(escapeHtml).join(' · ')}
        <button type="button" class="secondary" style="margin-left:0.5rem" onclick="const p=document.getElementById('tadoku-account-panel');if(p)p.open=true;">Update contests</button></div>`;
    }
  }
  paintTadokuPanelPills();
  paintContestLine();
}

function paintSessionBanner(s){
  _tadokuLastSettings=s;
  ensureTadokuDrawer();
  const detail=escapeHtml(s.session_detail||'');
  const user=escapeHtml(s.tadoku_username||'');
  const pwHint=s.tadoku_password_configured
    ?'Password saved (leave blank to keep)'
    :'Tadoku password';
  const how=`Save your <a href="https://tadoku.app" target="_blank" rel="noopener">tadoku.app</a>
    email address and password. The app signs in automatically and reuses a 30-day session cookie
    (never shown here). Old Kratos cookies no longer work. Save credentials before using
    <b>Refresh Tadoku login</b>; avoid repeated refreshes (Tadoku limits sign-in attempts).`;

  // Always render account & login controls inside the Tadoku panel (even when session_status === 'ok')
  const accSec=document.getElementById('tadoku-account-section');
  if(accSec){
    accSec.innerHTML=`
      <div class="tadoku-sec-title">Account &amp; session</div>
      <div class="session-banner-text" style="margin-bottom:0.45rem">
        <b>${escapeHtml(sessionLabel(s))}</b> · ${escapeHtml(authLabel(s))}
        ${detail?` — ${detail}`:''}<br><span class="faint">${how}</span>
      </div>
      <form class="session-banner-form" id="tadoku-login-form" autocomplete="on"
        onsubmit="return saveTadokuCredentials(event)">
        <input type="text" id="tadoku-username" name="username" autocomplete="username"
          spellcheck="false" placeholder="Tadoku email address" value="${user}" />
        <input type="password" id="tadoku-password" name="password"
          autocomplete="current-password" spellcheck="false"
          placeholder="${escapeHtml(pwHint)}" />
        <button type="submit" class="approve" id="btn-save-tadoku-login">Save login</button>
        <button type="button" class="approve" id="btn-refresh-tadoku-login"
          onclick="refreshTadokuLogin()">Refresh Tadoku login</button>
        <button type="button" class="secondary" onclick="probeSession()">Re-check</button>
        <button type="button" class="secondary" id="btn-clear-tadoku-login" onclick="clearTadokuLogin(this)">Clear login</button>
        <span id="tadoku-auth-status" class="faint" role="status" aria-live="polite" style="font-size:0.78rem"></span>
      </form>`;
  }
  paintSessionAlertBanner(s);
}

function paintTadokuContestsSection(){
  const sec=document.getElementById('tadoku-contests-section');
  const modeSec=document.getElementById('tadoku-modes-section');
  const st=_tadokuContestsState;
  if(!sec) return;
  if(!st){
    sec.innerHTML=`<div class="tadoku-sec-title">Contests &amp; Pull</div>
      <div class="faint">Loading contests…</div>`;
    return;
  }
  const selectedSet=new Set(st.registration_ids||[]);
  const raceId=String(st.race_contest_id||'');
  const regsById=new Map();
  for(const r of (_tadokuRegistrations||[])){
    if(r && r.registration_id) regsById.set(r.registration_id, r);
  }
  // Ensure any currently saved registration_id is visible even when offline
  for(const rid of selectedSet){
    if(!regsById.has(rid)){
      const m=(st.contests_meta&&st.contests_meta[rid])||{};
      regsById.set(rid, {
        registration_id: rid,
        contest_id: m.contest_id||'',
        contest_name: m.contest_name||rid,
        contest_start: m.contest_start||'',
        contest_end: m.contest_end||'',
        ended: (st.ended_registration_ids||[]).includes(rid),
        selected: true,
        offline_only: true,
      });
    }
  }
  const rows=[...regsById.values()];
  const warnHtml=(st.warnings&&st.warnings.length)
    ?`<div class="tadoku-warn-box bad">${st.warnings.map(escapeHtml).join('<br>')}</div>`
    :'';
  const msgHtml=_tadokuRegsMessage
    ?`<div class="faint" style="font-size:0.78rem;margin-bottom:0.3rem">${escapeHtml(_tadokuRegsMessage)}</div>`
    :'';
  let listHtml='';
  if(rows.length){
    listHtml='<div class="tadoku-contest-list">'+rows.map(r=>{
      const rid=String(r.registration_id||'');
      const cid=String(r.contest_id||'');
      const name=String(r.contest_name||rid);
      const checked=selectedSet.has(rid)?' checked':'';
      const ended=!!r.ended;
      const start=(r.contest_start||'').slice(0,10);
      const end=(r.contest_end||'').slice(0,10);
      const dateStr=(start||end)?`${start||'?'} → ${end||'?'}`:'';
      const raceChecked=(cid && raceId && cid===raceId)?' checked':'';
      return `<div class="tadoku-contest-row${ended?' is-ended':''}">
        <label class="td-c-check">
          <input type="checkbox" class="td-contest-cb" value="${escapeHtml(rid)}"
            data-contest-id="${escapeHtml(cid)}" data-contest-name="${escapeHtml(name)}"
            data-contest-start="${escapeHtml(r.contest_start||'')}"
            data-contest-end="${escapeHtml(r.contest_end||'')}"${checked}/>
          <span><b>${escapeHtml(name)}</b>${ended?' <span class="tadoku-badge ended">ENDED</span>':''}</span>
        </label>
        ${dateStr?`<span class="tadoku-contest-dates">${escapeHtml(dateStr)}</span>`:''}
        ${cid?`<label style="font-size:0.74rem;color:var(--muted);cursor:pointer;display:inline-flex;align-items:center;gap:0.25rem;margin:0" title="Primary contest for /race leaderboard">
          <input type="radio" name="td-race-contest" class="td-race-radio" value="${escapeHtml(cid)}" data-name="${escapeHtml(name)}"${raceChecked}/>
          /race
        </label>`:''}
      </div>`;
    }).join('')+'</div>';
  }else{
    listHtml='<div class="faint" style="font-size:0.8rem;margin:0.3rem 0">No ongoing registrations loaded yet. Click <b>Refresh contests</b> after signing in, or enter registration UUID(s) below.</div>';
  }
  const manualVal=(st.registration_ids||[]).join(', ');
  sec.innerHTML=`
    <div class="tadoku-sec-title">Active contests (multi-contest) &amp; Pull</div>
    ${warnHtml}${msgHtml}${listHtml}
    <div class="tadoku-actions-row">
      <button type="button" class="approve" id="btn-save-tadoku-contests" onclick="saveTadokuContests()">Save contests</button>
      <button type="button" class="secondary" id="btn-refresh-tadoku-contests" onclick="loadTadokuRegistrations({silent:false})">Refresh contests</button>
      <button type="button" class="secondary" id="btn-tadoku-pull" onclick="pullFromTadoku(this)">Pull from Tadoku</button>
      <span id="tadoku-pull-status" class="faint" style="font-size:0.78rem"></span>
    </div>
    <details style="margin-top:0.4rem">
      <summary class="faint" style="cursor:pointer;font-size:0.75rem">Manual registration UUIDs (offline fallback)</summary>
      <div class="tadoku-actions-row" style="margin-top:0.35rem">
        <input type="text" id="tadoku-manual-reg-ids" style="flex:1 1 16rem;font-family:var(--mono,monospace);font-size:0.76rem"
          placeholder="Comma-separated registration UUIDs" value="${escapeHtml(manualVal)}"/>
        <button type="button" class="secondary" id="btn-apply-tadoku-manual-uuids" onclick="saveTadokuContests({manual:true})">Apply UUIDs</button>
      </div>
    </details>`;

  if(modeSec){
    const modes=st.effective_source_modes||{};
    const keys=Object.keys(modes);
    if(keys.length){
      const anyAuto=keys.some(k=>(modes[k]&&modes[k].mode)==='auto');
      const chips=keys.map(k=>{
        const m=modes[k]||{};
        const mode=String(m.mode||'pending');
        const cls=mode==='auto'?'auto':(mode==='never'?'never':'pending');
        const tip=`${k} (${m.content_type||''}) → ${mode} via ${m.origin||'default'}`;
        return `<span class="tadoku-mode-chip${mode==='auto'?' is-auto':''}" title="${escapeHtml(tip)}">
          <span>${escapeHtml(k)}</span>
          <span class="tadoku-badge ${cls}">${escapeHtml(mode)}</span>
        </span>`;
      }).join('');
      modeSec.innerHTML=`
        <div class="tadoku-sec-title">Effective per-source Tadoku modes${anyAuto?' <span class="tadoku-badge auto">auto active</span>':''}</div>
        <div class="tadoku-modes-grid">${chips}</div>
        <div class="faint" style="font-size:0.74rem;margin-top:0.3rem">Precedence: Catalog override &gt; per-source <code>tadoku_default</code> &gt; content-type default &gt; <code>pending</code>.</div>`;
    }else{
      modeSec.innerHTML='';
    }
  }
  paintTadokuPanelPills();
  paintContestLine();
  if(_tadokuLastSettings) paintSessionAlertBanner(_tadokuLastSettings);
}

async function loadTadokuContests(){
  try{
    const r=await fetch('/api/tadoku/contests',{cache:'no-store'});
    if(!r.ok) return;
    _tadokuContestsState=await r.json();
    paintTadokuContestsSection();
  }catch(e){}
}

async function loadTadokuRegistrations(opts){
  const silent=!!(opts&&opts.silent);
  const btn=document.getElementById('btn-refresh-tadoku-contests');
  if(btn && !silent){ btn.disabled=true; btn.textContent='Refreshing…'; }
  try{
    const r=await fetch('/api/tadoku/registrations',{cache:'no-store'});
    if(!r.ok){
      await loadTadokuContests();
      return;
    }
    const j=await r.json();
    _tadokuContestsState=j;
    _tadokuRegistrations=Array.isArray(j.registrations)?j.registrations:[];
    _tadokuRegsMessage=j.message||'';
    paintTadokuContestsSection();
    if(!silent) setMsg(j.message||'Contests refreshed');
  }catch(e){
    if(!silent) setMsg('Could not refresh Tadoku contests');
  }finally{
    if(btn && !silent){ btn.disabled=false; btn.textContent='Refresh contests'; }
  }
}

let _tadokuContestsSaving=false;
async function saveTadokuContests(opts){
  if(_tadokuContestsSaving) return;
  const manual=!!(opts&&opts.manual);
  const saveBtn=document.getElementById(manual?'btn-apply-tadoku-manual-uuids':'btn-save-tadoku-contests');
  let regIds=[];
  const meta={};
  let raceId=null;
  let raceName=null;
  if(manual){
    const raw=String(document.getElementById('tadoku-manual-reg-ids')?.value||'');
    regIds=raw.split(/[,\s]+/).map(s=>s.trim()).filter(Boolean);
  }else{
    const cbs=[...document.querySelectorAll('#tadoku-contests-section .td-contest-cb')];
    for(const cb of cbs){
      if(!cb.checked) continue;
      const rid=String(cb.value||'').trim();
      if(!rid) continue;
      regIds.push(rid);
      meta[rid]={
        registration_id: rid,
        contest_id: cb.dataset.contestId||'',
        contest_name: cb.dataset.contestName||'',
        contest_start: cb.dataset.contestStart||'',
        contest_end: cb.dataset.contestEnd||'',
      };
    }
    const selRadio=document.querySelector('#tadoku-contests-section input.td-race-radio:checked');
    if(selRadio){
      raceId=selRadio.value||'';
      raceName=selRadio.dataset.name||'';
    }
  }
  const body={registration_ids: regIds};
  if(Object.keys(meta).length) body.contests_meta=meta;
  if(raceId!==null){ body.race_contest_id=raceId; body.race_contest_name=raceName||''; }
  _tadokuContestsSaving=true;
  setQueueBtnBusy(saveBtn, true, 'Saving…');
  setMsg('Saving Tadoku contests…');
  try{
    const r=await fetch('/api/tadoku/contests',{
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body),
    });
    const j=await r.json().catch(()=>({}));
    if(!r.ok){
      setMsg(j.detail||'Failed to save contests');
      return;
    }
    _tadokuContestsState=j;
    paintTadokuContestsSection();
    const n=(j.active_registration_ids||[]).length;
    setMsg(`Saved ${n} active contest${n===1?'':'s'}`+(j.ended_registration_ids&&j.ended_registration_ids.length?` (${j.ended_registration_ids.length} ended excluded)`:''));
  }catch(e){
    setMsg('Failed to save contests (network)');
  }finally{
    _tadokuContestsSaving=false;
    if(saveBtn && saveBtn.isConnected!==false) setQueueBtnBusy(saveBtn, false);
  }
}

async function pullFromTadoku(btn){
  const statusEl=document.getElementById('tadoku-pull-status');
  const prev=btn?btn.textContent:'Pull from Tadoku';
  if(btn){ btn.disabled=true; btn.textContent='Pulling…'; }
  if(statusEl) statusEl.textContent='Fetching logs from tadoku.app…';
  setMsg('Pulling logs from Tadoku…');
  try{
    const r=await fetch('/api/tadoku/pull',{method:'POST'});
    const j=await r.json().catch(()=>({}));
    if(!r.ok || j.ok===false){
      const err=j.error||j.detail||'Tadoku pull failed';
      setMsg('Pull failed: '+err);
      if(statusEl) statusEl.textContent=err;
      return;
    }
    const summary=`Pulled ${j.imported||0} new · ${j.already_local||0} already local (${j.remote_total||0} remote)`;
    setMsg(summary);
    if(statusEl) statusEl.textContent=summary;
    loadQueue();
    loadRecentLogs();
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
  }catch(e){
    setMsg('Pull failed (network)');
    if(statusEl) statusEl.textContent='Network error';
  }finally{
    if(btn){ btn.disabled=false; btn.textContent=prev; }
  }
}

async function loadSettings(forceCheck){
  try{
    const q=forceCheck?'?check_session=1':'';
    const s=await (await fetch('/api/tadoku/settings'+q)).json();
    paintSessionBanner(s);
    applyAutoSchedule(s.auto_process);
    loadTadokuRegistrations({silent:true});
  }catch(e){}
}
async function probeSession(){
  setMsg('Checking session…');
  await loadSettings(true);
  setMsg('Session re-checked');
}
let _tadokuCredsSaving=false;
async function saveTadokuCredentials(ev){
  if(ev&&ev.preventDefault) ev.preventDefault();
  if(_tadokuCredsSaving) return false;
  const userEl=document.getElementById('tadoku-username');
  const passEl=document.getElementById('tadoku-password');
  const saveBtn=document.getElementById('btn-save-tadoku-login');
  const username=(userEl&&userEl.value||'').trim();
  const password=passEl?passEl.value:'';
  if(!username){ setMsg('Enter Tadoku email address'); return false; }
  _tadokuCredsSaving=true;
  setQueueBtnBusy(saveBtn, true, 'Saving…');
  setMsg('Saving login…');
  const body={username};
  // Blank password = keep previously saved password (do not send empty wipe)
  if(password) body.password=password;
  else body.password='';
  try{
    const r=await fetch('/api/tadoku/credentials',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body),
    });
    const rawText=await r.text().catch(()=>'');
    let j=null;
    if(rawText){
      try{ j=JSON.parse(rawText); }catch(e){}
    }
    if(!r.ok){
      setMsg((j&&j.detail)?String(j.detail):(rawText||('HTTP '+r.status)));
      return false;
    }
    if(passEl) passEl.value='';
    setMsg(j&&j.tadoku_credentials_configured
      ?'Login saved (password encrypted). Use Refresh Tadoku login to verify.'
      :'Login saved');
    await loadSettings(false);
    return false;
  }catch(e){
    setMsg('Failed to save login (network)');
    return false;
  }finally{
    _tadokuCredsSaving=false;
    if(saveBtn && saveBtn.isConnected!==false) setQueueBtnBusy(saveBtn, false);
  }
}
async function refreshTadokuLogin(){
  const btn=document.getElementById('btn-refresh-tadoku-login');
  const prev=btn?btn.textContent:'Refresh Tadoku login';
  if(btn){ btn.disabled=true; btn.textContent='Refreshing…'; }
  setMsg('Refreshing Tadoku login…');
  try{
    const r=await fetch('/api/tadoku/auth/refresh',{method:'POST'});
    let j=null;
    try{ j=await r.json(); }catch(e){}
    if(!r.ok){
      setMsg(j&&j.detail?String(j.detail):'Refresh failed');
      return;
    }
    setMsg(j&&j.authenticated
      ?'Tadoku login refreshed · session saved'
      :`Refresh finished · status=${j&&j.session_status||'?'}`);
    await loadSettings(false);
  }catch(e){
    setMsg('Refresh failed (network)');
  }finally{
    if(btn){ btn.disabled=false; btn.textContent=prev; }
  }
}
function armButtonConfirm(btn, confirmText){
  if(!btn) return true;
  if(btn.dataset.armed==='1'){
    btn.dataset.armed='';
    btn.classList.remove('is-armed');
    if(btn.dataset.prevLabel) btn.textContent=btn.dataset.prevLabel;
    if(btn._armTimer){ clearTimeout(btn._armTimer); btn._armTimer=null; }
    return true;
  }
  btn.dataset.armed='1';
  btn.dataset.prevLabel=btn.textContent;
  btn.textContent=confirmText||'Confirm?';
  btn.classList.add('is-armed');
  if(btn._armTimer) clearTimeout(btn._armTimer);
  btn._armTimer=setTimeout(()=>{
    if(btn.isConnected && btn.dataset.armed==='1'){
      btn.dataset.armed='';
      btn.classList.remove('is-armed');
      btn.textContent=btn.dataset.prevLabel||btn.textContent;
    }
    btn._armTimer=null;
  },4500);
  return false;
}
let _tadokuClearInFlight=false;
async function clearTadokuLogin(btn){
  const targetBtn=btn || (typeof document!=='undefined'?document.getElementById('btn-clear-tadoku-login'):null);
  if(_tadokuClearInFlight) return;
  if(!armButtonConfirm(targetBtn,'Confirm clear?')) return;
  _tadokuClearInFlight=true;
  const statusEl=(typeof document!=='undefined')?document.getElementById('tadoku-auth-status'):null;
  setQueueBtnBusy(targetBtn, true, 'Clearing…');
  setMsg('Clearing login…');
  if(statusEl) statusEl.textContent='Clearing login…';
  try{
    const r=await fetch('/api/tadoku/credentials',{method:'DELETE'});
    let j=null;
    try{ j=await r.json(); }catch(e){}
    if(!r.ok){
      const err=j&&j.detail?String(j.detail):`Clear failed (HTTP ${r.status})`;
      setMsg(err);
      if(statusEl) statusEl.textContent=err;
      return;
    }
    setMsg('Tadoku login cleared');
    if(statusEl) statusEl.textContent='Tadoku login cleared';
    await loadSettings(false);
  }catch(e){
    const msg='Clear failed (network)';
    setMsg(msg);
    if(statusEl) statusEl.textContent=msg;
  }finally{
    _tadokuClearInFlight=false;
    if(targetBtn && targetBtn.isConnected!==false) setQueueBtnBusy(targetBtn, false);
  }
}
function openGsmMatches(){
  if(document.querySelector('dialog.gsm-matches-dialog')) return;
  const opener=document.activeElement;
  const dialog=document.createElement('dialog');
  dialog.className='modal-dialog gsm-matches-dialog';
  dialog.setAttribute('aria-labelledby','gsm-matches-title');
  const head=document.createElement('div');head.className='modal-head';
  const title=document.createElement('h2');title.id='gsm-matches-title';title.textContent='Match GSM games';
  const close=document.createElement('button');close.type='button';close.className='secondary';close.textContent='×';close.setAttribute('aria-label','Close');close.onclick=()=>dialog.close();
  head.append(title,close);
  const frame=document.createElement('iframe');frame.src='/gsm-games?embedded=true';frame.title='Match or ignore GSM source titles';
  dialog.append(head,frame);document.body.appendChild(dialog);
  const onMessage=(ev)=>{
    if(!ev || !ev.data || ev.data.type!=='gsm-matches-close') return;
    const expectedOrigin=(typeof window!=='undefined' && window.location && window.location.origin)?window.location.origin:'';
    if(expectedOrigin && ev.origin!==expectedOrigin) return;
    if(dialog.open!==false && typeof dialog.close==='function') dialog.close();
  };
  if(typeof window!=='undefined' && typeof window.addEventListener==='function'){
    window.addEventListener('message', onMessage);
  }
  dialog.addEventListener('keydown',(ev)=>{
    if(typeof window!=='undefined' && typeof window.litTrapFocus==='function') window.litTrapFocus(dialog, ev);
  });
  dialog.addEventListener('click',(ev)=>{ if(ev.target===dialog) dialog.close(); });
  dialog.addEventListener('close',()=>{
    if(typeof window!=='undefined' && typeof window.removeEventListener==='function'){
      window.removeEventListener('message', onMessage);
    }
    dialog.remove();
    if(opener && typeof opener.focus==='function' && opener.isConnected!==false) opener.focus();
    loadGsmPanel();
  });
  dialog.showModal();
  frame.addEventListener('load',()=>{ try{ frame.contentWindow?.document.getElementById('gm-filter')?.focus(); }catch(e){} });
  setTimeout(()=>{ try{ frame.focus(); }catch(e){} }, 30);
}
let _lastQueueDigest='';
let _queueAllEntries=[];
const QUEUE_FETCH_LIMIT=200;
let _queueLoadedOnce=false;
let _queueTruncated=false;
let _queueTotalCount=null;
let _queueLoadMoreInFlight=false;
const _actInFlightIds=new Set();
const _batchInFlightIds=new Set();
const _inlineEditSavingIds=new Set();
let _processAllInFlight=false;
const QUEUE_CONTENT_TYPES=['anime','show','movie','youtube','book','audiobook','manga','visual_novel','game','podcast','study'];
const QUEUE_UNITS=['minutes','minutes_high_density','pages','two_column_pages','comic_pages','characters','sentences'];
const QUEUE_TYPE_ACTIVITY={
  book:'reading',
  manga:'reading',
  comic:'reading',
  visual_novel:'reading',
  game:'reading',
  anime:'listening',
  show:'listening',
  movie:'listening',
  film:'listening',
  youtube:'listening',
  podcast:'listening',
  audiobook:'listening',
  study:'study',
};
const _queueUiState={
  editingRowId:null,
  statusFilter:'all',
  sourceFilter:'',
  searchQuery:'',
  activeRowId:null,
  activeRowIndex:-1,
  shortcutsHelpOpen:false,
};
function isApproveAllFinishedEligible(e){
  if(!e) return false;
  const st=String(e.tadoku_status||'').toLowerCase();
  if(st!=='pending' && st!=='ready') return false;
  if(e.watch_ratio!=null && Number(e.watch_ratio)<0.85) return false;
  if(/(?:^|[;\s])progress=unknown\b/i.test(String(e.notes||''))) return false;
  const comp=pendingCompletion(e);
  if(!comp || !comp.finished) return false;
  return true;
}
function matchesQueueFilter(e, uiState){
  if(!e) return false;
  const st=uiState||_queueUiState;
  const sf=String(st.statusFilter||'all').toLowerCase();
  const comp=pendingCompletion(e);
  const isFailed=String(e.tadoku_status||'').toLowerCase()==='failed';
  if(sf==='finished' && !comp.finished) return false;
  if(sf==='unfinished' && comp.finished) return false;
  if(sf==='failed' && !isFailed) return false;
  const srcFilter=String(st.sourceFilter||'').trim().toLowerCase();
  if(srcFilter && String(e.source||'').trim().toLowerCase()!==srcFilter) return false;
  const q=String(st.searchQuery||'').trim().toLowerCase();
  if(q){
    const hay=[
      e.title||'',
      e.tadoku_title||'',
      e.series_key||'',
      e.notes||'',
      e.source||'',
      e.content_type||'',
    ].join('\n').toLowerCase();
    if(!hay.includes(q)) return false;
  }
  return true;
}
function getFilteredQueueEntries(entries, uiState){
  return (entries||[]).filter(e=>matchesQueueFilter(e, uiState));
}
function getApprovableFinishedEntries(entries, uiState){
  return getFilteredQueueEntries(entries, uiState).filter(isApproveAllFinishedEligible);
}
function queueInteractionActive(root){
  if(_queueUiState.editingRowId!=null) return true;
  if(typeof document!=='undefined'){
    if(document.querySelector('dialog[open]')) return true;
    if(document.querySelector('.inline-edit-form')) return true;
  }
  if(!root) return false;
  if(root.querySelector && root.querySelector('.inline-edit-form,.is-armed,[data-armed="1"]')) return true;
  const ae=typeof document!=='undefined'?document.activeElement:null;
  if(ae && root.contains && root.contains(ae) && /^(SELECT|INPUT|TEXTAREA|BUTTON)$/i.test(ae.tagName)) return true;
  return false;
}
function ensureQueueTriageControls(){
  const root=document.getElementById('groups');
  if(!root || !root.parentNode) return null;
  let bar=document.getElementById('queue-filter-bar');
  if(bar) return bar;
  bar=document.createElement('div');
  bar.id='queue-filter-bar';
  bar.className='q-filter-bar';
  bar.setAttribute('aria-label','Inbox filters and bulk triage');
  bar.innerHTML=`
    <div class="q-filter-row">
      <div class="q-chips" role="group" aria-label="Filter queue by status">
        <button type="button" class="q-chip active" data-q-status="all" aria-pressed="true">All <span class="q-chip-n">0</span></button>
        <button type="button" class="q-chip" data-q-status="finished" aria-pressed="false">Finished <span class="q-chip-n">0</span></button>
        <button type="button" class="q-chip" data-q-status="unfinished" aria-pressed="false">Unfinished <span class="q-chip-n">0</span></button>
        <button type="button" class="q-chip is-failed" data-q-status="failed" aria-pressed="false">Failed <span class="q-chip-n">0</span></button>
      </div>
      <select id="q-filter-source" class="q-filter-source" aria-label="Filter by source">
        <option value="">All sources</option>
      </select>
      <input type="search" id="q-filter-search" class="q-filter-search"
        placeholder="Search title, series, notes…" aria-label="Search queue" autocomplete="off"/>
      <button type="button" class="secondary q-filter-clear" id="btn-q-clear-filters" hidden>Clear</button>
    </div>
    <div class="q-triage-row">
      <button type="button" class="approve" id="btn-approve-all-finished" disabled>Approve all finished (0)</button>
      <button type="button" class="danger" id="btn-retry-all-failed" hidden disabled>Retry all failed (0)</button>
      <span id="q-filter-summary" class="faint q-filter-summary"></span>
      <button type="button" class="secondary q-shortcuts-btn" id="btn-queue-shortcuts"
        aria-haspopup="dialog" aria-expanded="false" aria-controls="q-shortcuts-dialog"
        title="Keyboard shortcuts (?)">? Shortcuts</button>
    </div>
    <div id="q-shortcuts-dialog" class="q-shortcuts-popover" role="dialog" aria-modal="false" aria-labelledby="q-shortcuts-title" hidden>
      <div class="q-shortcuts-head">
        <strong id="q-shortcuts-title">Keyboard shortcuts</strong>
        <button type="button" class="secondary q-shortcuts-close" id="btn-queue-shortcuts-close" aria-label="Close shortcuts help">×</button>
      </div>
      <ul class="q-shortcuts-list">
        <li><kbd>j</kbd> / <kbd>↓</kbd> <span>Next item</span></li>
        <li><kbd>k</kbd> / <kbd>↑</kbd> <span>Previous item</span></li>
        <li><kbd>a</kbd> <span>Approve</span></li>
        <li><kbd>s</kbd> <span>Skip</span></li>
        <li><kbd>e</kbd> <span>Edit</span></li>
        <li><kbd>Esc</kbd> <span>Cancel / Clear</span></li>
        <li><kbd>?</kbd> <span>Toggle help</span></li>
      </ul>
    </div>`;
  root.parentNode.insertBefore(bar, root);
  bar.querySelectorAll('.q-chip[data-q-status]').forEach(btn=>{
    btn.addEventListener('click',()=>{
      _queueUiState.statusFilter=btn.dataset.qStatus||'all';
      _queueUiState.editingRowId=null;
      renderQueueView();
    });
  });
  const srcSel=bar.querySelector('#q-filter-source');
  if(srcSel){
    srcSel.addEventListener('change',()=>{
      _queueUiState.sourceFilter=srcSel.value||'';
      _queueUiState.editingRowId=null;
      renderQueueView();
    });
  }
  const searchInp=bar.querySelector('#q-filter-search');
  if(searchInp){
    searchInp.addEventListener('input',()=>{
      _queueUiState.searchQuery=searchInp.value||'';
      _queueUiState.editingRowId=null;
      renderQueueView();
    });
  }
  bar.querySelector('#btn-q-clear-filters')?.addEventListener('click',resetQueueFilters);
  bar.querySelector('#btn-approve-all-finished')?.addEventListener('click',function(){ approveAllFinished(this); });
  bar.querySelector('#btn-retry-all-failed')?.addEventListener('click',function(){ retryAllFailed(this); });
  bar.querySelector('#btn-queue-shortcuts')?.addEventListener('click',()=>{ toggleQueueShortcutsHelp(); });
  bar.querySelector('#btn-queue-shortcuts-close')?.addEventListener('click',()=>{ toggleQueueShortcutsHelp(false); });
  return bar;
}
function isEditableTarget(el){
  if(!el) return false;
  const tag=String(el.tagName||'').toUpperCase();
  if(tag==='INPUT' || tag==='TEXTAREA' || tag==='SELECT') return true;
  if(el.isContentEditable) return true;
  if(typeof el.getAttribute==='function'){
    const ce=el.getAttribute('contenteditable');
    if(ce==='' || ce==='true' || ce==='plaintext-only') return true;
  }
  if(typeof el.closest==='function'){
    if(el.closest('input,textarea,select,[contenteditable=""],[contenteditable="true"],[contenteditable="plaintext-only"]')) return true;
  }
  return false;
}
function isQueueShortcutsDialogOpen(){
  if(_queueUiState.shortcutsHelpOpen) return true;
  if(typeof document!=='undefined' && typeof document.getElementById==='function'){
    const dlg=document.getElementById('q-shortcuts-dialog');
    if(dlg && !dlg.hidden) return true;
  }
  return false;
}
function isQueueShortcutBaseBlocked(ev){
  if(!ev || ev.defaultPrevented) return true;
  if(ev.metaKey || ev.ctrlKey || ev.altKey) return true;
  if(typeof document!=='undefined' && typeof document.querySelector==='function'){
    if(document.querySelector('dialog[open]')) return true;
  }
  const target=ev.target || (typeof document!=='undefined'?document.activeElement:null);
  if(isEditableTarget(target)) return true;
  const ae=typeof document!=='undefined'?document.activeElement:null;
  if(ae && ae!==target && isEditableTarget(ae)) return true;
  return false;
}
function isQueueShortcutBlocked(ev){
  if(isQueueShortcutBaseBlocked(ev)) return true;
  if(isQueueShortcutsDialogOpen()) return true;
  return false;
}
function getQueueTriageRows(){
  const root=document.getElementById('groups');
  if(!root || typeof root.querySelectorAll!=='function') return [];
  return Array.from(root.querySelectorAll('tr[data-log-id]'));
}
function applyActiveQueueRow(opts){
  const scroll=!(opts&&opts.scroll===false);
  const rows=getQueueTriageRows();
  if(!rows.length){
    _queueUiState.activeRowId=null;
    _queueUiState.activeRowIndex=-1;
    return null;
  }
  let target=null;
  let idx=-1;
  if(_queueUiState.activeRowId!=null){
    idx=rows.findIndex(r=>Number(r.dataset&&r.dataset.logId)===Number(_queueUiState.activeRowId));
    if(idx>=0){
      target=rows[idx];
    }else if(_queueUiState.activeRowIndex>=0){
      idx=Math.min(_queueUiState.activeRowIndex, rows.length-1);
      target=rows[idx];
      _queueUiState.activeRowId=Number(target.dataset&&target.dataset.logId);
    }else{
      _queueUiState.activeRowId=null;
    }
  }
  _queueUiState.activeRowIndex=idx;
  for(const r of rows){
    const isOn=(r===target);
    if(r.classList && typeof r.classList.toggle==='function'){
      r.classList.toggle('kbd-active', isOn);
    }
    if(typeof r.setAttribute==='function'){
      if(isOn) r.setAttribute('aria-current','true');
      else if(typeof r.removeAttribute==='function') r.removeAttribute('aria-current');
    }
  }
  if(target && scroll && typeof target.scrollIntoView==='function'){
    try{ target.scrollIntoView({behavior:'smooth', block:'nearest'}); }catch(e){
      try{ target.scrollIntoView(); }catch(e2){}
    }
  }
  return target;
}
function moveQueueSelection(delta){
  const rows=getQueueTriageRows();
  if(!rows.length) return null;
  const curIdx=_queueUiState.activeRowId!=null
    ?rows.findIndex(r=>Number(r.dataset&&r.dataset.logId)===Number(_queueUiState.activeRowId))
    :-1;
  let nextIdx;
  if(curIdx<0){
    nextIdx=delta>=0?0:(rows.length-1);
  }else{
    nextIdx=Math.max(0, Math.min(rows.length-1, curIdx+delta));
  }
  const target=rows[nextIdx];
  _queueUiState.activeRowId=Number(target.dataset&&target.dataset.logId);
  _queueUiState.activeRowIndex=nextIdx;
  return applyActiveQueueRow({scroll:true});
}
function clearQueueSelection(){
  _queueUiState.activeRowId=null;
  _queueUiState.activeRowIndex=-1;
  applyActiveQueueRow({scroll:false});
}
function toggleQueueShortcutsHelp(force){
  ensureQueueTriageControls();
  const dlg=document.getElementById('q-shortcuts-dialog');
  const btn=document.getElementById('btn-queue-shortcuts');
  const wasOpen=isQueueShortcutsDialogOpen();
  const next=typeof force==='boolean'?force:!wasOpen;
  _queueUiState.shortcutsHelpOpen=next;
  if(dlg) dlg.hidden=!next;
  if(btn && typeof btn.setAttribute==='function'){
    btn.setAttribute('aria-expanded', next?'true':'false');
  }
  if(next){
    const closeBtn=document.getElementById('btn-queue-shortcuts-close');
    if(closeBtn && typeof closeBtn.focus==='function') closeBtn.focus();
  }else if(wasOpen){
    if(btn && btn.isConnected!==false && typeof btn.focus==='function') btn.focus();
  }
  return next;
}
function handleQueueKeydown(ev){
  if(!document.getElementById('groups')) return;
  if(isQueueShortcutBaseBlocked(ev)) return;
  const key=ev.key;
  const isHelp=(key==='?' || (key==='/' && ev.shiftKey));
  if(isHelp){
    ev.preventDefault();
    toggleQueueShortcutsHelp();
    return;
  }
  if(key==='Escape'){
    if(isQueueShortcutsDialogOpen()){
      ev.preventDefault();
      toggleQueueShortcutsHelp(false);
      return;
    }
    if(_queueUiState.editingRowId!=null){
      ev.preventDefault();
      closeInlineEdit();
      return;
    }
    if(_queueUiState.activeRowId!=null){
      ev.preventDefault();
      clearQueueSelection();
    }
    return;
  }
  if(isQueueShortcutBlocked(ev)) return;
  if(_queueUiState.editingRowId!=null){
    if(key==='e' || key==='E'){
      ev.preventDefault();
      closeInlineEdit();
    }
    return;
  }
  if(key==='j' || key==='ArrowDown'){
    if(getQueueTriageRows().length){
      ev.preventDefault();
      moveQueueSelection(1);
    }
    return;
  }
  if(key==='k' || key==='ArrowUp'){
    if(getQueueTriageRows().length){
      ev.preventDefault();
      moveQueueSelection(-1);
    }
    return;
  }
  if(key==='a' || key==='s' || key==='e'){
    const activeRow=applyActiveQueueRow({scroll:false});
    if(!activeRow) return;
    const id=Number(activeRow.dataset&&activeRow.dataset.logId);
    if(!Number.isFinite(id)) return;
    ev.preventDefault();
    if(key==='a') act(id,'approve');
    else if(key==='s') act(id,'skip');
    else if(key==='e') toggleInlineEdit(id);
  }
}
let _queueKeyboardBound=false;
function bindQueueKeyboardTriage(){
  if(_queueKeyboardBound) return;
  if(typeof document==='undefined' || typeof document.addEventListener!=='function') return;
  _queueKeyboardBound=true;
  document.addEventListener('keydown', handleQueueKeydown);
}
function resetQueueFilters(){
  _queueUiState.statusFilter='all';
  _queueUiState.sourceFilter='';
  _queueUiState.searchQuery='';
  _queueUiState.editingRowId=null;
  const srcSel=document.getElementById('q-filter-source');
  if(srcSel) srcSel.value='';
  const searchInp=document.getElementById('q-filter-search');
  if(searchInp) searchInp.value='';
  renderQueueView();
}
function syncQueueFilterBar(){
  const bar=ensureQueueTriageControls();
  if(!bar) return;
  const all=_queueAllEntries||[];
  const finTotal=all.filter(e=>pendingCompletion(e).finished).length;
  const unfinTotal=all.length-finTotal;
  const failedTotal=all.filter(e=>String(e.tadoku_status||'').toLowerCase()==='failed').length;
  const counts={all:all.length,finished:finTotal,unfinished:unfinTotal,failed:failedTotal};
  bar.querySelectorAll('.q-chip[data-q-status]').forEach(btn=>{
    const st=btn.dataset.qStatus||'all';
    const isActive=_queueUiState.statusFilter===st;
    btn.classList.toggle('active', isActive);
    if(typeof btn.setAttribute==='function') btn.setAttribute('aria-pressed', isActive?'true':'false');
    const nEl=btn.querySelector('.q-chip-n');
    if(nEl) nEl.textContent=String(counts[st]??0);
  });
  const srcSel=document.getElementById('q-filter-source');
  if(srcSel){
    const sources=[...new Set(all.map(e=>String(e.source||'').trim()).filter(Boolean))].sort((a,b)=>a.localeCompare(b));
    const cur=_queueUiState.sourceFilter||'';
    if(cur && !sources.includes(cur)) sources.push(cur);
    const opts=['<option value="">All sources</option>'].concat(
      sources.map(s=>`<option value="${escapeHtml(s)}"${s===cur?' selected':''}>${escapeHtml(s)}</option>`)
    );
    srcSel.innerHTML=opts.join('');
    srcSel.value=cur;
  }
  const hasFilter=(_queueUiState.statusFilter!=='all') || !!_queueUiState.sourceFilter || !!String(_queueUiState.searchQuery||'').trim();
  const clearBtn=document.getElementById('btn-q-clear-filters');
  if(clearBtn) clearBtn.hidden=!hasFilter;

  const filtered=getFilteredQueueEntries(all, _queueUiState);
  const approvable=filtered.filter(isApproveAllFinishedEligible);
  const apBtn=document.getElementById('btn-approve-all-finished');
  if(apBtn){
    apBtn.textContent=`Approve all finished (${approvable.length})`;
    apBtn.disabled=approvable.length===0;
    apBtn.title=approvable.length
      ?`Approve ${approvable.length} completed pending/ready item(s) matching current filters (never approves unfinished items)`
      :'No completed pending/ready items match current filters';
  }
  const retryBtn=document.getElementById('btn-retry-all-failed');
  if(retryBtn){
    retryBtn.textContent=`Retry all failed (${failedTotal})`;
    retryBtn.hidden=failedTotal===0;
    retryBtn.disabled=failedTotal===0;
    retryBtn.title=`Reset ${failedTotal} failed log(s) to ready and retry Tadoku submission`;
  }
  const sumEl=document.getElementById('q-filter-summary');
  if(sumEl){
    const totalSuffix=(_queueTotalCount!=null && _queueTotalCount>all.length)?` (${_queueTotalCount} total)`:'';
    if(!all.length) sumEl.textContent='';
    else if(hasFilter) sumEl.textContent=`Showing ${filtered.length} of ${all.length}${totalSuffix}`;
    else if(_queueTotalCount!=null && _queueTotalCount>all.length) sumEl.textContent=`Showing ${all.length} of ${_queueTotalCount} · ${finTotal} finished · ${unfinTotal} unfinished${failedTotal?` · ${failedTotal} failed`:''}`;
    else sumEl.textContent=`${finTotal} finished · ${unfinTotal} unfinished${failedTotal?` · ${failedTotal} failed`:''}`;
  }
}
function buildInlineEditFormHtml(e){
  const curType=String(e.content_type||'anime');
  const types=QUEUE_CONTENT_TYPES.includes(curType)?QUEUE_CONTENT_TYPES:[...QUEUE_CONTENT_TYPES,curType];
  const curUnit=String(e.unit||'minutes');
  const units=QUEUE_UNITS.includes(curUnit)?QUEUE_UNITS:[...QUEUE_UNITS,curUnit];
  const typeOpts=types.map(t=>`<option value="${escapeHtml(t)}"${t===curType?' selected':''}>${escapeHtml(t)}</option>`).join('');
  const unitOpts=units.map(u=>`<option value="${escapeHtml(u)}"${u===curUnit?' selected':''}>${escapeHtml(u)}</option>`).join('');
  const seasonVal=e.season==null?'':String(e.season);
  const epVal=e.episode==null?'':String(e.episode);
  const amtVal=e.amount==null?'':String(e.amount);
  const notesVal=String(e.notes||'');
  const pfx=`ie-${e.id}-`;
  return `<form class="inline-edit-form" data-log-id="${e.id}" onsubmit="return saveInlineEdit(event,${e.id})">
    <div class="inline-edit-grid">
      <div class="inline-edit-field span-2">
        <label class="ie-lbl" for="${pfx}title">Title</label>
        <input id="${pfx}title" type="text" name="title" required value="${escapeHtml(e.title||'')}" autocomplete="off"/>
      </div>
      <div class="inline-edit-field">
        <label class="ie-lbl" for="${pfx}content-type">Content type</label>
        <select id="${pfx}content-type" name="content_type">${typeOpts}</select>
      </div>
      <div class="inline-edit-field">
        <label class="ie-lbl" for="${pfx}amount">Amount</label>
        <input id="${pfx}amount" type="number" name="amount" step="any" min="0.01" required value="${escapeHtml(amtVal)}"/>
      </div>
      <div class="inline-edit-field">
        <label class="ie-lbl" for="${pfx}unit">Unit</label>
        <select id="${pfx}unit" name="unit">${unitOpts}</select>
      </div>
      <div class="inline-edit-field">
        <label class="ie-lbl" for="${pfx}season">Season</label>
        <input id="${pfx}season" type="number" name="season" step="1" placeholder="—" value="${escapeHtml(seasonVal)}"/>
      </div>
      <div class="inline-edit-field">
        <label class="ie-lbl" for="${pfx}episode">Episode / Vol</label>
        <input id="${pfx}episode" type="number" name="episode" step="1" placeholder="—" value="${escapeHtml(epVal)}"/>
      </div>
      <div class="inline-edit-field span-full">
        <label class="ie-lbl" for="${pfx}notes">Notes</label>
        <textarea id="${pfx}notes" name="notes" rows="2" placeholder="Optional notes…">${escapeHtml(notesVal)}</textarea>
      </div>
    </div>
    <div class="inline-edit-actions">
      <button type="submit" class="approve q-edit-save">Save</button>
      <button type="button" class="primary q-edit-save-approve" onclick="saveInlineEdit(event,${e.id},{approve:true})">Save &amp; Approve</button>
      <button type="button" class="secondary q-edit-cancel" onclick="closeInlineEdit({restoreFocus:true})">Cancel</button>
      <span class="q-edit-err" role="alert"></span>
      <span class="faint" style="font-size:0.74rem;margin-left:auto">Auto-refresh paused while editing</span>
    </div>
  </form>`;
}
function restoreInlineEditFocus(rowId){
  if(typeof document==='undefined') return;
  if(rowId!=null && typeof document.querySelector==='function'){
    const editBtn=document.querySelector(`#groups button.q-edit-btn[data-edit-id="${Number(rowId)}"]`);
    if(editBtn && editBtn.isConnected!==false && typeof editBtn.focus==='function'){
      editBtn.focus();
      return;
    }
    const row=document.querySelector(`#groups tr[data-log-id="${Number(rowId)}"]`);
    if(row && row.isConnected!==false){
      const rowBtn=row.querySelector && row.querySelector('button.q-edit-btn');
      if(rowBtn && typeof rowBtn.focus==='function'){
        rowBtn.focus();
        return;
      }
      if(typeof row.focus==='function'){
        if(typeof row.setAttribute==='function') row.setAttribute('tabindex','-1');
        row.focus();
        return;
      }
    }
  }
  const activeRow=applyActiveQueueRow({scroll:false});
  if(activeRow){
    const activeEditBtn=activeRow.querySelector && activeRow.querySelector('button.q-edit-btn');
    if(activeEditBtn && typeof activeEditBtn.focus==='function'){
      activeEditBtn.focus();
      return;
    }
    if(typeof activeRow.focus==='function'){
      if(typeof activeRow.setAttribute==='function') activeRow.setAttribute('tabindex','-1');
      activeRow.focus();
    }
  }
}
function closeInlineEdit(opts){
  const prevId=_queueUiState.editingRowId;
  const shouldRestore=!(opts && opts.restoreFocus===false);
  _queueUiState.editingRowId=null;
  document.querySelectorAll('#groups tr.inline-edit-row').forEach(r=>r.remove());
  document.querySelectorAll('#groups tr.is-editing').forEach(r=>r.classList.remove('is-editing'));
  if(shouldRestore && prevId!=null){
    restoreInlineEditFocus(prevId);
  }
}
function openInlineEdit(id){
  const numId=Number(id);
  const entry=_queueEntriesById.get(numId);
  if(!entry) return;
  const tr=document.querySelector(`#groups tr[data-log-id="${numId}"]`);
  if(!tr) return;
  closeInlineEdit({restoreFocus:false});
  _queueUiState.editingRowId=numId;
  tr.classList.add('is-editing');
  const editTr=document.createElement('tr');
  editTr.className='inline-edit-row';
  editTr.dataset.editFor=String(numId);
  editTr.innerHTML=`<td colspan="8">${buildInlineEditFormHtml(entry)}</td>`;
  tr.insertAdjacentElement('afterend', editTr);
  editTr.addEventListener('keydown',(ev)=>{
    if(ev.key==='Escape'){ ev.preventDefault(); ev.stopPropagation(); closeInlineEdit({restoreFocus:true}); }
  });
  const titleInp=editTr.querySelector('input[name="title"]');
  if(titleInp) titleInp.focus();
}
function toggleInlineEdit(id){
  const numId=Number(id);
  if(_queueUiState.editingRowId===numId){
    closeInlineEdit({restoreFocus:true});
    return;
  }
  openInlineEdit(numId);
}
function updateCachedQueueEntry(updated){
  if(!updated || updated.id==null) return;
  const uid=Number(updated.id);
  let found=false;
  _queueAllEntries=(_queueAllEntries||[]).map(item=>{
    if(Number(item.id)===uid){ found=true; return updated; }
    return item;
  });
  if(!found) _queueAllEntries.push(updated);
  _queueEntriesById.set(uid, updated);
  _lastQueueDigest=JSON.stringify({totalCount:_queueTotalCount, items:_queueAllEntries});
}
async function saveInlineEdit(ev, id, opts){
  if(ev&&ev.preventDefault) ev.preventDefault();
  const numId=Number(id);
  const approveAfter=!!(opts && opts.approve);
  if(_inlineEditSavingIds.has(numId)) return false;
  const form=(ev&&ev.target&&ev.target.tagName==='FORM')
    ?ev.target
    :((ev&&ev.target&&typeof ev.target.closest==='function'?ev.target.closest('form.inline-edit-form'):null)
      || document.querySelector(`#groups form.inline-edit-form[data-log-id="${numId}"]`));
  if(!form) return false;
  const errEl=form.querySelector('.q-edit-err');
  const saveBtn=form.querySelector('.q-edit-save');
  const saveApproveBtn=form.querySelector('.q-edit-save-approve');
  if(errEl) errEl.textContent='';

  const title=String(form.elements.title?.value||'').trim();
  const content_type=String(form.elements.content_type?.value||'').trim();
  const unit=String(form.elements.unit?.value||'').trim();
  const amount=Number(form.elements.amount?.value);
  const seasonNum=numOrNull(form.elements.season?.value);
  const epNum=numOrNull(form.elements.episode?.value);
  const notes=String(form.elements.notes?.value??'');

  if(!title){
    if(errEl) errEl.textContent='Title is required.';
    return false;
  }
  if(!Number.isFinite(amount) || amount<=0){
    if(errEl) errEl.textContent='Amount must be greater than 0.';
    return false;
  }
  const payload={
    title,
    season:seasonNum==null?null:Math.trunc(seasonNum),
    episode:epNum==null?null:Math.trunc(epNum),
    amount,
    unit,
    content_type,
    notes,
  };
  const prevEntry=_queueEntriesById.get(numId);
  const prevType=String(prevEntry?.content_type||'').trim().toLowerCase();
  const nextType=content_type.toLowerCase();
  if(nextType && nextType!==prevType && QUEUE_TYPE_ACTIVITY[nextType]){
    payload.activity=QUEUE_TYPE_ACTIVITY[nextType];
  }
  _inlineEditSavingIds.add(numId);
  if(saveBtn){ saveBtn.disabled=true; }
  if(saveApproveBtn){ saveApproveBtn.disabled=true; }
  if(approveAfter){
    setQueueBtnBusy(saveApproveBtn, true, 'Saving & approving…');
    setMsg(`Saving & approving #${numId}…`);
  }else{
    setQueueBtnBusy(saveBtn, true, 'Saving…');
    setMsg(`Saving #${numId}…`);
  }
  try{
    const r=await fetch(`/api/logs/${numId}`,{
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify(payload),
    });
    const j=await r.json().catch(()=>({}));
    if(!r.ok){
      const detail=j&&j.detail?String(j.detail):`HTTP ${r.status}`;
      if(errEl) errEl.textContent=detail;
      setMsg(`Save failed #${numId}: ${detail}`);
      return false;
    }
    updateCachedQueueEntry(j);
    if(approveAfter){
      const ok=await confirmBeforeApprove([numId]);
      if(!ok){
        _queueUiState.editingRowId=null;
        renderQueueView();
        restoreInlineEditFocus(numId);
        setMsg(`Saved #${numId} (approval cancelled)`);
        if(typeof refreshMetrics==='function') refreshMetrics();
        syncNavInboxBadge();
        return false;
      }
      if(saveApproveBtn && saveApproveBtn.isConnected!==false) saveApproveBtn.textContent='Approving…';
      setMsg(`Saved #${numId} · approving…`);
      const ar=await fetch(`/api/logs/${numId}/approve`,{method:'POST'});
      const abody=ar.ok?await ar.json().catch(()=>({})):null;
      if(!ar.ok){
        const aErr=await ar.text().catch(()=>`HTTP ${ar.status}`);
        setMsg(`Saved #${numId}, but approve failed: ${aErr}`);
      }else{
        const st=(abody&&abody.tadoku_status)||'';
        const fail=st==='failed'?tadokuFailFromNotes(abody&&abody.notes):'';
        setMsg(
          `Saved & approved #${numId} → ${st}${abody&&abody.tadoku_remote_id?' ('+abody.tadoku_remote_id+')':''}`
          +(fail?` · ${fail}`:'')
        );
      }
      _queueUiState.editingRowId=null;
      _lastQueueDigest='';
      await loadQueue();
      loadRecentLogs();
      if(typeof refreshMetrics==='function') refreshMetrics();
      syncNavInboxBadge();
      restoreInlineEditFocus(numId);
      return false;
    }
    _queueUiState.editingRowId=null;
    renderQueueView();
    restoreInlineEditFocus(numId);
    const scoreTxt=j.tadoku_score_estimate!=null?` (~${Number(j.tadoku_score_estimate).toFixed(2)} pts)`:'';
    setMsg(`Saved #${numId} · ${j.amount} ${j.unit}${scoreTxt}`);
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
  }catch(e){
    if(errEl) errEl.textContent='Network error while saving.';
    setMsg(`Save failed #${numId} (network)`);
  }finally{
    _inlineEditSavingIds.delete(numId);
    if(saveBtn && saveBtn.isConnected!==false){ setQueueBtnBusy(saveBtn, false); }
    if(saveApproveBtn && saveApproveBtn.isConnected!==false){ setQueueBtnBusy(saveApproveBtn, false); }
  }
  return false;
}
async function retryAllFailed(btn){
  const prev=btn?btn.textContent:'Retry all failed';
  if(btn){
    btn.disabled=true;
    if(typeof btn.setAttribute==='function') btn.setAttribute('aria-busy','true');
    btn.textContent='Retrying…';
  }
  setMsg('Retrying failed Tadoku logs…');
  let refreshed=false;
  try{
    const r=await fetch('/api/tadoku/retry-failed',{method:'POST'});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){
      setMsg('Retry failed: '+(j.detail||r.statusText));
      return;
    }
    const retried=Number(j.retried)||0;
    const pushed=Number(j.pushed)||0;
    const failed=Number(j.failed)||0;
    if(retried===0){
      setMsg('No failed logs to retry');
    }else{
      setMsg(`Retry failed: retried=${retried} pushed=${pushed} failed=${failed}${formatProcessFailures(j.results)}`);
    }
    await loadQueue();
    refreshed=true;
    loadRecentLogs();
    if(typeof refreshMetrics==='function') refreshMetrics();
    if(typeof loadGsmPanel==='function') loadGsmPanel();
    syncNavInboxBadge();
  }catch(e){
    setMsg('Retry failed (network)');
  }finally{
    if(btn && btn.isConnected && typeof btn.removeAttribute==='function') btn.removeAttribute('aria-busy');
    if(!refreshed && btn && btn.isConnected){ btn.disabled=false; btn.textContent=prev; }
  }
}
async function approveAllFinished(btn){
  const eligible=getApprovableFinishedEntries(_queueAllEntries, _queueUiState);
  if(!eligible.length){
    setMsg('No completed pending/ready items to approve');
    return;
  }
  const ids=eligible.map(e=>e.id);
  const totalScore=eligible.reduce((s,e)=>s+(Number(e.tadoku_score_estimate)||0),0);
  const filtered=getFilteredQueueEntries(_queueAllEntries, _queueUiState);
  const unfinishedCount=filtered.filter(e=>!pendingCompletion(e).finished).length;
  const oldEntries=eligible.filter(isLogOlderThan24h);
  const endedWarns=(_tadokuContestsState&&Array.isArray(_tadokuContestsState.warnings))
    ?_tadokuContestsState.warnings
    :[];
  const sample=eligible.slice(0,5).map(e=>`#${e.id} ${escapeHtml(e.title||e.tadoku_title||'')} (${e.amount} ${escapeHtml(e.unit||'')})`).join('<br>');
  const more=eligible.length>5?`<br>…and ${eligible.length-5} more`:'';
  const blocks=[
    `<p style="margin:0">Approve <b>${eligible.length}</b> finished item${eligible.length===1?'':'s'} (~${totalScore.toFixed(2)} pts)?</p>`,
    `<div class="faint" style="font-size:0.8rem">${sample}${more}</div>`,
  ];
  if(unfinishedCount>0){
    blocks.push(`<div class="faint" style="font-size:0.8rem">${unfinishedCount} unfinished item${unfinishedCount===1?'':'s'} will remain untouched in Inbox.</div>`);
  }
  if(oldEntries.length){
    const oldSample=oldEntries.slice(0,4).map(e=>`#${e.id} ${escapeHtml(e.title||'')} (${escapeHtml(fmtQueueWhen(e.timestamp))})`).join('<br>');
    const oldMore=oldEntries.length>4?`<br>…and ${oldEntries.length-4} more`:'';
    blocks.push(`<div class="tadoku-warn-box"><b>Older than 24 hours (${oldEntries.length} log${oldEntries.length===1?'':'s'}):</b> Tadoku stamps submitted logs with the current time, not the original log date.</div>
      <div class="faint" style="font-size:0.8rem">${oldSample}${oldMore}</div>`);
  }
  if(endedWarns.length){
    blocks.push(`<div class="tadoku-warn-box bad"><b>Ended contest selected:</b><br>${endedWarns.map(escapeHtml).join('<br>')}</div>`);
  }
  const ok=await showTadokuConfirmDialog({
    title:`Approve ${eligible.length} finished item${eligible.length===1?'':'s'}?`,
    bodyHtml:blocks.join(''),
    confirmLabel:`Approve ${eligible.length} finished`,
    cancelLabel:'Cancel',
    danger:false,
  });
  if(!ok) return;

  const prev=btn?btn.textContent:`Approve all finished (${eligible.length})`;
  if(btn){
    btn.disabled=true;
    if(typeof btn.setAttribute==='function') btn.setAttribute('aria-busy','true');
    btn.textContent='Approving…';
  }
  setMsg(`Approving ${eligible.length} finished item(s)…`);
  let refreshed=false;
  try{
    const r=await fetch('/api/logs/batch/approve',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ids}),
    });
    const j=await r.json().catch(()=>({}));
    setMsg(r.ok
      ?`approve finished: pushed=${j.pushed} failed=${j.failed} skipped=${j.skipped}${formatProcessFailures(j.results)}`
      :(j.detail||JSON.stringify(j)));
    await loadQueue();
    refreshed=true;
    loadRecentLogs();
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
  }catch(e){
    setMsg('Approve finished failed (network)');
  }finally{
    if(btn && btn.isConnected && typeof btn.removeAttribute==='function') btn.removeAttribute('aria-busy');
    if(!refreshed && btn && btn.isConnected){ btn.disabled=false; btn.textContent=prev; }
  }
}
function renderQueueView(){
  const root=document.getElementById('groups');
  if(!root) return;
  _queueUiState.editingRowId=null;
  const all=_queueAllEntries||[];
  setQueueCount(all.length, _queueTotalCount);
  syncQueueFilterBar();
  const visible=getFilteredQueueEntries(all, _queueUiState);
  const map=new Map();
  for(const e of visible){
    const k=groupKey(e);
    if(!map.has(k)) map.set(k,[]);
    map.get(k).push(e);
  }
  const keys=[...map.keys()].sort((a,b)=>{
    const aFin=map.get(a).some(x=>pendingCompletion(x).finished)?0:1;
    const bFin=map.get(b).some(x=>pendingCompletion(x).finished)?0:1;
    if(aFin!==bFin) return aFin-bFin;
    if(a==='yt:all') return -1;
    if(b==='yt:all') return 1;
    const ta=groupTitle(map.get(a)[0]).toLowerCase();
    const tb=groupTitle(map.get(b)[0]).toLowerCase();
    return ta.localeCompare(tb);
  });
  root.innerHTML='';
  if(!all.length){
    root.innerHTML='<div class="empty-q empty-state">Nothing to review. New Plex/YouTube/Hoshi items will appear here.</div>';
    applyActiveQueueRow({scroll:false});
    return;
  }
  if(!keys.length){
    root.innerHTML='<div class="empty-q empty-state">No queue items match the current filters. <button type="button" class="secondary" style="margin-left:0.5rem" onclick="resetQueueFilters()">Clear filters</button></div>';
    applyActiveQueueRow({scroll:false});
    return;
  }
  for(const k of keys){
    const yt=k==='yt:all';
    const baseSort=yt?sortYouTube:sortEp;
    const items=map.get(k).slice().sort((a,b)=>{
      const af=pendingCompletion(a).finished?0:1;
      const bf=pendingCompletion(b).finished?0:1;
      if(af!==bf) return af-bf;
      return baseSort(a,b);
    });
    const head=items[0];
    const allIds=items.map(e=>e.id);
    const eligibleApproveIds=items.filter(isApproveAllFinishedEligible).map(e=>e.id);
    const hasUnfinishedInGroup=items.some(e=>!pendingCompletion(e).finished);
    const hasPartialEligible=eligibleApproveIds.length>0 && eligibleApproveIds.length<items.length;
    let approveGroupLabel='Approve group';
    let approveGroupTitle='Approve all finished items in this group';
    if(eligibleApproveIds.length===0){
      approveGroupLabel=hasUnfinishedInGroup?'Approve finished (0)':'Approve group';
      approveGroupTitle=hasUnfinishedInGroup
        ?'No finished items in this group — unfinished items are excluded from group approve (approve individually if intended)'
        :'No eligible pending/ready items in this group';
    }else if(hasPartialEligible){
      approveGroupLabel=`Approve finished (${eligibleApproveIds.length})`;
      approveGroupTitle=`Approve ${eligibleApproveIds.length} finished item(s) only; unfinished/failed items remain in Inbox`;
    }
    const scoreSum=items.reduce((s,e)=>s+(e.tadoku_score_estimate||0),0);
    const amountSum=items.reduce((s,e)=>s+(e.amount||0),0);
    const unit=items[0].unit||'';
    let metaBits;
    if(yt){
      const channels=new Set(items.map(e=>(e.series_key||'').replace(/^yt:/,'')).filter(Boolean));
      metaBits=`${items.length} video(s)${channels.size?` · ${channels.size} channel(s)`:''}`;
    }else{
      const epSummary=items.map(epLabel).filter(x=>x!=='—').join(', ') || 'no position';
      metaBits=`${items.length} · ${epSummary}`;
    }
    const typeLabel=yt?'youtube':(head.content_type||'');
    const skLabel=yt?'':(head.series_key?` · ${escapeHtml(head.series_key)}`:'');
    const posHead=yt?'Channel':(qlIsReadingVol(head.content_type)?'Vol':'Pos');
    const div=document.createElement('div');
    const finCount=items.filter(x=>pendingCompletion(x).finished).length;
    const groupStateCls=finCount===0?' group-unfinished':'';
    // Only badge exceptions (unfinished / partial) — finished is the clean default
    const groupPill=finCount===items.length
      ?''
      :(finCount===0
        ?'<span class="q-state-pill unfinished">Unfinished</span>'
        :`<span class="q-state-pill mixed">${finCount}/${items.length} finished</span>`);
    div.className='group'+(yt?' group-youtube':'')+groupStateCls;
    const gCover=!yt?(items.find(x=>x.cover_url)?.cover_url||''):'';
    const gKey=!yt?(head.series_key||''):'';
    const coverHtml=yt?'':`<div class="group-cover" data-cover-key="${escapeHtml(gKey)}">${
      gCover
        ? `<img src="${escapeHtml(gCover)}" alt="" loading="lazy" decoding="async" onerror="this.remove()"/>`
        : `<span class="group-cover-fallback">${escapeHtml((typeLabel||'?').slice(0,2).toUpperCase())}</span>`
    }</div>`;
    div.innerHTML=`
      <div class="group-head">
        ${coverHtml}
        <div class="group-head-info">
        <h2>${escapeHtml(groupTitle(head))}
          ${groupPill}
          <span class="muted"> · ${escapeHtml(typeLabel)}${skLabel}</span>
        </h2>
        <div class="group-meta">${escapeHtml(metaBits)} · Σ ${amountSum} ${escapeHtml(unit)} · ~${scoreSum.toFixed(2)}</div>
        </div>
        <div class="group-actions">
          <button type="button" class="approve-group" ${eligibleApproveIds.length?'':'disabled'}
            title="${escapeHtml(approveGroupTitle)}"
            onclick='batchApprove(${JSON.stringify(eligibleApproveIds)},this)'>${escapeHtml(approveGroupLabel)}</button>
          <button type="button" class="skip-group" ${allIds.length?'':'disabled'}
            onclick='batchSkip(${JSON.stringify(allIds)},this)'>Skip group</button>
        </div>
      </div>
      <div class="queue-table-wrap">
      <table class="queue-table">
        <thead><tr>
          <th>ID</th><th>When</th><th>Title</th><th>${posHead}</th><th>Amt</th><th>Score</th>
          <th class="col-mode">Mode</th>
          <th class="col-actions-q">Review</th>
        </tr></thead>
        <tbody></tbody>
      </table>
      </div>`;
    const tb=div.querySelector('tbody');
    for(const e of items){
      const tr=document.createElement('tr');
      const tt=e.title_identity?e.tadoku_title:(e.title||e.tadoku_title||'');
      const mid=yt
        ? ytChannelCellHtml(e)
        : escapeHtml(epLabel(e));
      const modeSel=modeSelectHtml(e.id, e.tadoku_mode);
      const failDetail=tadokuFailFromNotes(e.notes);
      const isFailed=(e.tadoku_status||'')==='failed';
      const comp=pendingCompletion(e);
      if(!comp.finished) tr.classList.add('row-unfinished');
      if(isFailed) tr.classList.add('row-failed');
      const stateBadge=!comp.finished
        ?`<div class="q-title-row"><span class="q-state-pill unfinished">Unfinished${comp.detail?` · ${escapeHtml(comp.detail)}`:''}</span></div>`
        :(comp.detail?`<div class="q-title-row"><span class="q-state-pill finished">${escapeHtml(comp.detail)}</span></div>`:'');
      tr.dataset.logId=String(e.id);
      const failHtml=isFailed
        ? `<div class="q-fail" title="${escapeHtml(failDetail||'Submit failed')}">${escapeHtml(failDetail||'Submit failed — open Logs for full notes')}</div>`
        : '';
      const isOld=isLogOlderThan24h(e);
      const oldBadge=isOld
        ?'<span class="q-old-badge" title="Tadoku stamps submitted logs with the current time, not the original log date">&gt;24h</span>'
        :'';
      const hdNote=(String(e.unit||'').toLowerCase()==='minutes_high_density')
        ?'<div class="q-hd-note" title="Tadoku accepts duration_seconds only for timed listening (0.4 pts/min)">Tadoku: 0.4/min (duration only)</div>'
        :'';
      const rawTs=String(e.timestamp||'').trim();
      const whenDisplay=fmtQueueWhen(rawTs);
      const whenTitleAttr=rawTs?` title="${escapeHtml(rawTs)}"`:'';
      tr.innerHTML=`
        <td class="row-id" data-label="ID">#${e.id}</td>
        <td data-label="When"${whenTitleAttr}>${escapeHtml(whenDisplay)}${oldBadge}</td>
        <td class="q-cell-title" title="${escapeHtml(e.tadoku_title||tt)}"><div class="q-title-cell">${yt&&e.cover_url?`<img class="yt-thumb" src="${escapeHtml(e.cover_url)}" alt="" loading="lazy" decoding="async" onerror="this.remove()"/>`:''}<div class="q-title-body">${stateBadge}<div>${escapeHtml(tt)}</div>${e.title_identity?`<div class="muted">Original: ${escapeHtml(e.title)} · <a href="${escapeHtml(e.title_identity.url)}" target="_blank" rel="noopener">${escapeHtml(e.title_identity.provider)} ${escapeHtml(e.title_identity.provider_id)}</a></div>`:''}${failHtml}${titleIdentityActionsHtml(e)}</div></div></td>
        <td class="ep" data-label="${escapeHtml(posHead)}">${mid}</td>
        <td data-label="Amount">${mokuroPagesHtml(e)}</td>
        <td data-label="Score">${e.tadoku_score_estimate!=null?Number(e.tadoku_score_estimate).toFixed(2):'—'}${hdNote}</td>
        <td class="col-mode"><span class="m-label">Mode</span>${modeSel}</td>
        <td class="col-actions-q">
          <div class="row-review">
            <button type="button" class="secondary q-edit-btn" data-edit-id="${e.id}" onclick="toggleInlineEdit(${e.id})">Edit</button>
            <button type="button" class="approve" onclick="act(${e.id},'approve',this)">Approve</button>
            <button type="button" class="skip" onclick="act(${e.id},'skip',this)">Skip</button>
          </div>
        </td>`;
      if(yt){
        tr.querySelectorAll('.yt-ch-btn').forEach(btn=>{
          btn.addEventListener('click', ev=>{
            ev.preventDefault();
            ev.stopPropagation();
            ytChannelRuleAction(btn);
          });
        });
      }
      tb.appendChild(tr);
    }
    root.appendChild(div);
  }
  if(_queueTruncated){
    const notice=document.createElement('div');
    notice.id='q-truncation-notice';
    notice.className='q-truncation-notice';
    notice.setAttribute('role','status');
    const hasTotal=(_queueTotalCount!=null && _queueTotalCount>all.length);
    const remaining=hasTotal?(_queueTotalCount-all.length):null;
    const text=hasTotal
      ?`Showing ${all.length} of ${_queueTotalCount} pending items — approve, skip, or load more.`
      :`Showing first ${QUEUE_FETCH_LIMIT} queued items — approve or skip items to load more.`;
    const span=document.createElement('span');
    span.className='q-truncation-text';
    span.textContent=text;
    const moreBtn=document.createElement('button');
    moreBtn.type='button';
    moreBtn.id='btn-queue-load-more';
    moreBtn.className='secondary q-load-more-btn';
    moreBtn.textContent=hasTotal?`Load more (${remaining} remaining)`:'Load more';
    moreBtn.addEventListener('click',()=>loadMoreQueue(moreBtn));
    notice.appendChild(span);
    notice.appendChild(moreBtn);
    root.appendChild(notice);
  }
  applyActiveQueueRow({scroll:false});
}
const _ytTrustedSessionChannels=new Set();
function ytChannelId(e){
  const sk=String((e&&e.series_key)||'').trim();
  if(!sk || !/^yt:/i.test(sk)) return '';
  const rest=sk.slice(3).trim();
  if(!rest || /^video:/i.test(rest)) return '';
  return rest;
}
function ytParsedChannelTitle(e){
  const raw=String((e&&e.title)||'');
  const sep=' — ';
  const idx=raw.lastIndexOf(sep);
  if(idx<0) return '';
  return raw.slice(idx+sep.length).trim();
}
function ytChannelName(e){
  const parsed=ytParsedChannelTitle(e);
  if(parsed) return parsed;
  const fallback=String((e&&e.series_key)||'').replace(/^yt:/i,'').trim();
  return fallback || '—';
}
function ytChannelCellHtml(e){
  const cid=ytChannelId(e);
  const parsedTitle=ytParsedChannelTitle(e);
  const displayName=ytChannelName(e);
  const tip=cid && displayName!==cid ? `${displayName} (${cid})` : displayName;
  if(!cid){
    return `<div class="yt-ch-cell"><span class="yt-ch-name" title="${escapeHtml(tip)}">${escapeHtml(displayName)}</span></div>`;
  }
  const isTrusted=_ytTrustedSessionChannels.has(cid.toLowerCase());
  const trustLbl=isTrusted?'Trusted ✓':'Trust ch';
  const trustCls=isTrusted?'yt-ch-btn yt-trust-btn is-trusted':'yt-ch-btn yt-trust-btn';
  return `<div class="yt-ch-cell">
    <span class="yt-ch-name" title="${escapeHtml(tip)}">${escapeHtml(displayName)}</span>
    <div class="yt-ch-actions">
      <button type="button" class="${trustCls}" data-yt-action="trust" data-channel-id="${escapeHtml(cid)}" data-channel-title="${escapeHtml(parsedTitle)}" title="Trust channel for Japanese immersion">${trustLbl}</button>
      <button type="button" class="yt-ch-btn yt-block-btn" data-yt-action="block" data-channel-id="${escapeHtml(cid)}" data-channel-title="${escapeHtml(parsedTitle)}" title="Block channel and skip all pending videos from this channel">Block ch</button>
    </div>
  </div>`;
}
async function ytChannelRuleAction(btn){
  if(!btn || btn.disabled) return;
  const action=btn.dataset.ytAction||'';
  const channelId=(btn.dataset.channelId||'').trim();
  const channelTitle=(btn.dataset.channelTitle||'').trim();
  if(!action || !channelId) return;
  const label=channelTitle||channelId;
  if(action==='block'){
    if(btn.dataset.armed!=='1' && typeof document!=='undefined' && typeof document.querySelectorAll==='function'){
      document.querySelectorAll('.yt-block-btn.is-armed').forEach(b=>{
        if(b===btn) return;
        b.dataset.armed='';
        b.classList.remove('is-armed');
        if(b.dataset.prevLabel) b.textContent=b.dataset.prevLabel;
        if(b._armTimer){ clearTimeout(b._armTimer); b._armTimer=null; }
      });
    }
    const pendingIds=getPendingYouTubeChannelIds(channelId);
    const confirmTxt=pendingIds.length>0
      ?`Confirm block (${pendingIds.length} pending)?`
      :'Confirm block?';
    if(!armButtonConfirm(btn, confirmTxt)) return;
  }
  const localEntriesToRestore=action==='block'?getPendingYouTubeChannelEntries(channelId):[];
  const wasTrustedLocally=_ytTrustedSessionChannels.has(channelId.toLowerCase());
  const box=(typeof btn.closest==='function')?btn.closest('.yt-ch-actions'):null;
  const rowBtns=box?Array.from(box.querySelectorAll('button')):[btn];
  rowBtns.forEach(b=>{b.disabled=true;});
  const origText=btn.textContent;
  if(typeof btn.setAttribute==='function') btn.setAttribute('aria-busy','true');
  btn.textContent=action==='block'?'Blocking…':'Trusting…';
  setMsg(`${action==='block'?'Blocking':'Trusting'} ${label}…`);
  try{
    const r=await fetch('/api/settings/youtube-channel-rule',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({
        channel_id: channelId,
        channel_title: channelTitle,
        action,
        skip_pending: action==='block',
      }),
    });
    let j=null;
    try{ j=await r.json(); }catch(err){}
    if(!r.ok){
      const detail=(j&&j.detail)?String(j.detail):`HTTP ${r.status}`;
      setMsg(`Channel rule failed: ${detail}`);
      if(typeof btn.removeAttribute==='function') btn.removeAttribute('aria-busy');
      btn.textContent=origText;
      rowBtns.forEach(b=>{b.disabled=false;});
      return;
    }
    if(action==='block'){
      _ytTrustedSessionChannels.delete(channelId.toLowerCase());
      const prevState=(j && j.previous_state && typeof j.previous_state==='object')?j.previous_state:null;
      const serverSkippedEntries=(j && Array.isArray(j.skipped_entries))
        ?j.skipped_entries
        :(j && Array.isArray(j.skipped_log_ids)
          ?j.skipped_log_ids.map(id=>{
              const loc=localEntriesToRestore.find(x=>Number(x.id)===Number(id));
              return loc || Number(id);
            })
          :null);
      const entriesToRestore=serverSkippedEntries!==null ? serverSkippedEntries : localEntriesToRestore;
      const n=Number((j&&j.skipped_count!=null)?j.skipped_count:entriesToRestore.length);
      setMsg(`Blocked ${label} (${channelId}) · skipped ${n} pending video${n===1?'':'s'}`);
      showQueueUndoToast(
        `Blocked ${label} · skipped ${n} pending video${n===1?'':'s'}`,
        async()=>{
          const restoreRuleTitle=(prevState && prevState.label)?String(prevState.label):channelTitle;
          const restoreActions=[];
          if(prevState){
            if(prevState.trusted) restoreActions.push('trust');
            if(prevState.allowlisted) restoreActions.push('allow');
            if(!prevState.trusted && !prevState.allowlisted && !prevState.blocked){
              restoreActions.push('unblock');
            }
          }else if(wasTrustedLocally){
            restoreActions.push('trust');
          }else{
            restoreActions.push('unblock');
          }
          for(const undoAction of restoreActions){
            const cr=await fetch('/api/settings/youtube-channel-rule',{
              method:'POST',
              headers:{'Content-Type':'application/json'},
              body:JSON.stringify({
                channel_id: channelId,
                channel_title: restoreRuleTitle,
                action: undoAction,
                skip_pending: false,
              }),
            });
            if(!cr.ok) throw new Error(`HTTP ${cr.status}`);
          }
          if(restoreActions.includes('trust')){
            _ytTrustedSessionChannels.add(channelId.toLowerCase());
          }
          if(entriesToRestore.length){
            await restoreSkippedLogs(entriesToRestore);
          }
          const restoredCount=entriesToRestore.length;
          const ruleUndoDesc=restoreActions.includes('trust') && restoreActions.includes('allow')
            ?'Restored trust & allowlist for '
            :(restoreActions.includes('trust')
              ?'Restored trust for '
              :(restoreActions.includes('allow')
                ?'Restored allowlist for '
                :'Unblocked '));
          setMsg(`${ruleUndoDesc}${label}${restoredCount?` · restored ${restoredCount} video${restoredCount===1?'':'s'}`:''}`);
          _lastQueueDigest='';
          await loadQueue();
          if(typeof refreshMetrics==='function') refreshMetrics();
          syncNavInboxBadge();
        }
      );
      _lastQueueDigest='';
      await loadQueue();
      if(typeof refreshMetrics==='function') refreshMetrics();
      syncNavInboxBadge();
    }else{
      _ytTrustedSessionChannels.add(channelId.toLowerCase());
      if(typeof btn.removeAttribute==='function') btn.removeAttribute('aria-busy');
      document.querySelectorAll('.yt-trust-btn').forEach(tb=>{
        if((tb.dataset.channelId||'').toLowerCase()===channelId.toLowerCase()){
          tb.textContent='Trusted ✓';
          tb.classList.add('is-trusted');
        }
      });
      setMsg(`Trusted ${label} (${channelId})`);
      rowBtns.forEach(b=>{b.disabled=false;});
      syncNavInboxBadge();
    }
  }catch(err){
    setMsg('Channel rule failed (network)');
    if(typeof btn.removeAttribute==='function') btn.removeAttribute('aria-busy');
    btn.textContent=origText;
    rowBtns.forEach(b=>{b.disabled=false;});
  }
}
function getPendingYouTubeChannelIds(channelId){
  const want=String(channelId||'').trim().toLowerCase();
  if(!want) return [];
  return (_queueAllEntries||[])
    .filter(e=>isYouTube(e) && ytChannelId(e).toLowerCase()===want)
    .map(e=>Number(e.id))
    .filter(n=>Number.isFinite(n));
}
function getPendingYouTubeChannelEntries(channelId){
  const want=String(channelId||'').trim().toLowerCase();
  if(!want) return [];
  return (_queueAllEntries||[])
    .filter(e=>isYouTube(e) && ytChannelId(e).toLowerCase()===want)
    .map(e=>snapshotQueueEntryForUndo(e))
    .filter(Boolean);
}
function setQueueLoadingIndicator(show){
  const root=document.getElementById('groups');
  if(!root || !root.parentNode) return;
  let el=document.getElementById('q-loading');
  if(show){
    if(!el){
      el=document.createElement('div');
      el.id='q-loading';
      el.className='q-loading';
      el.setAttribute('role','status');
      el.setAttribute('aria-live','polite');
      el.textContent='Loading queued items…';
      root.parentNode.insertBefore(el, root);
    }
    el.hidden=false;
  }else if(el){
    el.hidden=true;
  }
}
function renderQueueError(errMsg){
  const root=document.getElementById('groups');
  if(!root) return;
  const detail=String(errMsg||'Could not load queue');
  const sub=document.getElementById('q-sub');
  if(sub) sub.textContent='failed to load';
  root.innerHTML=`<div class="q-error-banner" role="alert">
    <div class="q-error-body">
      <strong>Could not load Inbox queue</strong>
      <div class="q-error-detail">${escapeHtml(detail)}</div>
    </div>
    <button type="button" class="secondary q-retry-btn" id="btn-queue-retry">Retry</button>
  </div>`;
  const retryBtn=root.querySelector('#btn-queue-retry');
  if(retryBtn && typeof retryBtn.addEventListener==='function'){
    retryBtn.addEventListener('click',()=>{ loadQueue({background:false}); });
  }
  setMsg('Failed to load queue: '+detail);
}
function parseQueueTotalCount(r, data){
  const hdrTotal=(r && r.headers && typeof r.headers.get==='function')
    ?r.headers.get('X-Total-Count')
    :null;
  if(hdrTotal!=null && String(hdrTotal).trim()!==''){
    const parsed=Number(hdrTotal);
    if(Number.isFinite(parsed) && parsed>=0) return parsed;
  }
  if(data && !Array.isArray(data) && data.total!=null && Number.isFinite(Number(data.total))){
    return Number(data.total);
  }
  return null;
}
async function loadQueue(opts){
  const root=document.getElementById('groups');
  if(!root) return;
  const bg=!!(opts&&opts.background);
  if(bg && queueInteractionActive(root)) return;
  const hasErr=!!(root.querySelector && root.querySelector('.q-error-banner'));
  const showLoading=!bg && (!_queueLoadedOnce || hasErr);
  if(showLoading) setQueueLoadingIndicator(true);
  try{
    const fetchLimit=Math.min(
      500,
      Math.max(QUEUE_FETCH_LIMIT, _queueAllEntries.length>QUEUE_FETCH_LIMIT?_queueAllEntries.length:QUEUE_FETCH_LIMIT)
    );
    const r=await fetch(`/api/queue?limit=${fetchLimit}&offset=0`);
    if(!r.ok){
      let detail=`HTTP ${r.status}${r.statusText?' '+r.statusText:''}`;
      try{
        const errBody=await r.json();
        if(errBody && errBody.detail) detail=`${detail}: ${errBody.detail}`;
      }catch(_){}
      throw new Error(detail);
    }
    const data=await r.json();
    // Re-check after async fetch so opening an inline editor mid-request is never clobbered.
    if(bg && queueInteractionActive(root)) return;
    const items=Array.isArray(data)?data:(Array.isArray(data&&data.items)?data.items:null);
    if(!items) throw new Error('Invalid queue response');
    const totalCount=parseQueueTotalCount(r, data);
    const digest=JSON.stringify({totalCount, items});
    if(bg && _queueLoadedOnce && digest===_lastQueueDigest) return;
    _queueLoadedOnce=true;
    _lastQueueDigest=digest;
    _queueAllEntries=items;
    _queueTotalCount=totalCount;
    _queueTruncated=(totalCount!=null)
      ?(totalCount>items.length)
      :(items.length>=QUEUE_FETCH_LIMIT);
    _queueEntriesById=new Map();
    for(const e of _queueAllEntries){
      _queueEntriesById.set(Number(e.id), e);
    }
    renderQueueView();
    syncNavInboxBadge();
    autoSuggestQueueTitles(_queueAllEntries);
    hydrateQueueCovers(_queueAllEntries);
  }catch(err){
    const errMsg=(err&&err.message)?err.message:String(err||'Network error');
    if(!bg || !_queueLoadedOnce){
      renderQueueError(errMsg);
    }else{
      setMsg('Background queue refresh failed: '+errMsg);
    }
  }finally{
    if(showLoading) setQueueLoadingIndicator(false);
  }
}
async function loadMoreQueue(btn){
  if(_queueLoadMoreInFlight) return;
  _queueLoadMoreInFlight=true;
  const targetBtn=btn || (typeof document!=='undefined'?document.getElementById('btn-queue-load-more'):null);
  setQueueBtnBusy(targetBtn, true, 'Loading more…');
  try{
    const offset=_queueAllEntries.length;
    const r=await fetch(`/api/queue?limit=${QUEUE_FETCH_LIMIT}&offset=${offset}`);
    if(!r.ok) throw new Error(`HTTP ${r.status}`);
    const data=await r.json();
    const more=Array.isArray(data)?data:(Array.isArray(data&&data.items)?data.items:[]);
    const totalCount=parseQueueTotalCount(r, data);
    const seen=new Set(_queueAllEntries.map(e=>Number(e.id)));
    let added=0;
    for(const item of more){
      const nid=Number(item&&item.id);
      if(!Number.isFinite(nid) || seen.has(nid)) continue;
      seen.add(nid);
      _queueAllEntries.push(item);
      _queueEntriesById.set(nid, item);
      added++;
    }
    if(totalCount!=null) _queueTotalCount=totalCount;
    _queueTruncated=(_queueTotalCount!=null)
      ?(_queueTotalCount>_queueAllEntries.length && more.length>0)
      :(more.length>=QUEUE_FETCH_LIMIT);
    _lastQueueDigest=JSON.stringify({totalCount:_queueTotalCount, items:_queueAllEntries});
    renderQueueView();
    autoSuggestQueueTitles(more);
    hydrateQueueCovers(more);
    if(added>0){
      setMsg(`Loaded ${added} more queued item${added===1?'':'s'} (${_queueAllEntries.length}${_queueTotalCount!=null?' of '+_queueTotalCount:''})`);
    }else{
      setMsg('No additional queued items to load');
    }
  }catch(err){
    setMsg('Load more failed: '+((err&&err.message)?err.message:'network error'));
  }finally{
    _queueLoadMoreInFlight=false;
    if(targetBtn && targetBtn.isConnected!==false) setQueueBtnBusy(targetBtn, false);
  }
}
let queueCoverFetched=false;
async function hydrateQueueCovers(entries){
  if(queueCoverFetched) return;
  const needs=entries.some(e=>!e.cover_url&&e.series_key&&e.source!=='youtube'&&e.content_type!=='youtube'&&e.content_type!=='study');
  if(!needs) return;
  queueCoverFetched=true;
  try{
    const r=await fetch('/api/queue/covers',{method:'POST'});
    if(!r.ok) return;
    const j=await r.json();
    const covers=j.covers||{};
    for(const [k,url] of Object.entries(covers)){
      if(!url) continue;
      for(const box of document.querySelectorAll('[data-cover-key]')){
        if(box.dataset.coverKey===k && !box.querySelector('img')){
          const img=document.createElement('img');
          img.src=url;img.alt='';img.loading='lazy';img.decoding='async';
          img.onerror=()=>img.remove();
          box.replaceChildren(img);
        }
      }
    }
  }catch(err){}
}
const QUEUE_MODES=['auto','pending','never'];
function modeSelectHtml(id, selected){
  const sel=selected||'pending';
  const opts=QUEUE_MODES.map(s=>
    `<option value="${s}"${s===sel?' selected':''}>${s}</option>`).join('');
  return `<select class="mode-select badge-select"
    data-log-id="${id}" data-field="tadoku_mode" data-last="${escapeHtml(sel)}"
    aria-label="Mode"
    onfocus="this.dataset.last=this.value"
    onchange="patchQueueField(${id},'tadoku_mode',this.value,this)"
    title="Tadoku mode for this log + series catalog (future episodes inherit)">${opts}</select>`;
}
async function patchQueueField(id, field, value, el){
  const prev=el?el.dataset.last:null;
  if(el) el.disabled=true;
  setMsg(`Saving #${id} ${field}…`);
  try{
    const body={[field]:value};
    const r=await fetch(`/api/logs/${id}`,{
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body),
    });
    let j=null;
    try{ j=await r.json(); }catch(e){}
    if(!r.ok){
      const detail=j&&j.detail?String(j.detail):(await r.text());
      setMsg(`Save failed #${id}: ${detail}`);
      if(el&&prev!=null){ el.value=prev; }
      return;
    }
    if(el) el.dataset.last=value;
    setMsg(`#${id} → ${j.tadoku_status} / ${j.tadoku_mode}${j.tadoku_remote_id?' · '+j.tadoku_remote_id:''}`);
    // Refresh so groups update (e.g. pushed/skipped leave the queue)
    loadQueue();
    loadRecentLogs();
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
  }catch(e){
    setMsg(`Save failed #${id} (network)`);
    if(el&&prev!=null) el.value=prev;
  }finally{
    if(el) el.disabled=false;
  }
}
function setRecentCount(n){
  const b=document.getElementById('recent-count');
  if(!b) return;
  b.textContent=String(n);
  b.classList.toggle('zero', n===0);
  const sub=document.getElementById('recent-sub');
  if(sub) sub.textContent=n?`${n} recently submitted`:'none yet · local only';
}
function tadokuLogPageUrl(remoteId){
  // Live tadoku.app log pages use UUID remote ids from the immersion API.
  const rid=String(remoteId||'').trim();
  if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(rid)) return '';
  return 'https://tadoku.app/logs/'+encodeURIComponent(rid);
}
function openTadokuLog(href){
  if(!href) return;
  window.open(href,'_blank','noopener,noreferrer');
}
let _lastRecentDigest='';
let _recentLogsInFlight=false;
async function loadRecentLogs(opts){
  const root=document.getElementById('recent-logs');
  if(!root) return;
  const bg=!!(opts&&opts.background);
  if(bg && queueInteractionActive(root)) return;
  const retryBtn=(opts&&opts.retryBtn)||null;
  if(_recentLogsInFlight && retryBtn) return;
  _recentLogsInFlight=true;
  if(retryBtn) setQueueBtnBusy(retryBtn, true, 'Retrying…');
  let data=[];
  try{
    const r=await fetch('/api/tadoku/recent?limit=30');
    if(!r.ok) throw new Error('recent '+r.status);
    data=await r.json();
  }catch(e){
    if(!bg){
      _lastRecentDigest='';
      const detail=(e&&e.message)?String(e.message):'Network error';
      root.innerHTML=`<div class="q-error-banner" role="alert">
        <div class="q-error-body">
          <strong>Could not load recent logs.</strong>
          <div class="q-error-detail">${escapeHtml(detail)}</div>
        </div>
        <button type="button" class="secondary" id="btn-recent-retry" onclick="loadRecentLogs({retryBtn:this})">Retry</button>
      </div>`;
      setRecentCount(0);
    }
    return;
  }finally{
    _recentLogsInFlight=false;
    if(retryBtn && retryBtn.isConnected!==false) setQueueBtnBusy(retryBtn, false);
  }
  if(!Array.isArray(data)) data=[];
  const digest=JSON.stringify(data);
  if(bg && digest===_lastRecentDigest) return;
  _lastRecentDigest=digest;
  setRecentCount(data.length);
  if(!data.length){
    root.innerHTML='<div class="empty-q">No pushed logs yet. Approve or auto-submit something and it will show up here.</div>';
    return;
  }
  let html=`<div class="recent-table-wrap"><table class="recent-table">
    <thead><tr>
      <th>ID</th><th>Sent</th><th>Logged</th><th>Title</th><th>Pos</th><th>Amt</th><th>Score</th><th>Remote</th><th class="col-actions-q"> </th>
    </tr></thead><tbody>`;
  for(const e of data){
    const tt=e.title||e.tadoku_title||'';
    const tip=e.tadoku_title||tt;
    const rawSent=String(e.updated_at||'').trim();
    const rawLogged=String(e.timestamp||'').trim();
    const sent=fmtQueueWhen(rawSent);
    const logged=fmtQueueWhen(rawLogged);
    const sentTitleAttr=rawSent?` title="${escapeHtml(rawSent)}"`:'';
    const loggedTitleAttr=rawLogged?` title="${escapeHtml(rawLogged)}"`:'';
    const rid=(e.tadoku_remote_id||'').trim();
    const ridShort=rid.length>14?rid.slice(0,8)+'…'+rid.slice(-4):rid;
    const href=tadokuLogPageUrl(rid);
    const rowClass=href?'recent-row is-link':'recent-row';
    const rowAttrs=href
      ?` data-href="${escapeHtml(href)}"`
      :' title="No tadoku.app page (missing remote id)"';
    const titleCell=href
      ?`<a class="tadoku-log-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(tip)}">${escapeHtml(tt)}</a>
        <span class="muted"> · ${escapeHtml(e.content_type||'')}</span>`
      :`<span title="${escapeHtml(tip)}">${escapeHtml(tt)}</span>
        <span class="muted"> · ${escapeHtml(e.content_type||'')}</span>`;
    const remoteCell=href
      ?`<a class="tadoku-log-link remote-id" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(rid)}">${escapeHtml(ridShort)}</a>`
      :`<span class="remote-id" title="${escapeHtml(rid)}">${escapeHtml(ridShort||'—')}</span>`;
    const delLabel=escapeHtml(tip||('#'+e.id));
    const hdNote=(String(e.unit||'').toLowerCase()==='minutes_high_density')
      ?'<div class="q-hd-note" title="Tadoku accepts duration_seconds only for timed listening (0.4 pts/min)">Tadoku: 0.4/min (duration only)</div>'
      :'';
    html+=`<tr class="${rowClass}"${rowAttrs} data-log-id="${e.id}">
      <td class="row-id" data-label="ID">#${e.id}</td>
      <td class="sent-at" data-label="Sent"${sentTitleAttr}>${escapeHtml(sent)}</td>
      <td data-label="Logged"${loggedTitleAttr}>${escapeHtml(logged)}</td>
      <td>${titleCell}${e.title_identity?`<div class="muted">Saved for future exports: ${escapeHtml(e.title_identity.title)}</div>`:''}${titleIdentityActionsHtml(e)}</td>
      <td class="ep" data-label="Pos">${escapeHtml(epLabel(e))}</td>
      <td data-label="Amount">${mokuroPagesHtml(e)}</td>
      <td data-label="Score">${e.tadoku_score_estimate!=null?Number(e.tadoku_score_estimate).toFixed(2):'—'}${hdNote}</td>
      <td data-label="Remote">${remoteCell}</td>
      <td class="col-actions-q">
        <button type="button" class="danger log-del-btn" data-log-id="${e.id}"
          data-pushed="1" data-remote-id="${escapeHtml(rid)}" data-tadoku-url="${escapeHtml(href)}"
          data-label="${delLabel}" title="Delete this local log">Delete</button>
      </td>
    </tr>`;
  }
  html+='</tbody></table></div>';
  root.innerHTML=html;
  root.querySelectorAll('tr.recent-row.is-link').forEach(tr=>{
    tr.addEventListener('click', (ev)=>{
      if(ev && ev.target && ev.target.closest && ev.target.closest('a,button,.log-del-btn')) return;
      openTadokuLog(tr.dataset.href);
    });
  });
  root.querySelectorAll('.log-del-btn').forEach(btn=>{
    btn.addEventListener('click', (ev)=>{ ev.preventDefault(); ev.stopPropagation(); armOrDeleteLog(btn); });
  });
  autoSuggestQueueTitles(data);
}
/** Warn explicitly before deleting pushed Tadoku logs; arm-confirm for non-pushed. */
async function armOrDeleteLog(btn){
  if(!btn) return;
  const id=Number(btn.dataset.logId||btn.getAttribute('data-log-id'));
  if(!id) return;
  if(btn.dataset.pushed==='1'){
    const label=btn.dataset.label||('#'+id);
    const tadokuUrl=(btn.dataset.tadokuUrl||'').trim();
    const remoteId=(btn.dataset.remoteId||'').trim();
    const linkHtml=tadokuUrl
      ?`<p style="margin:0"><a class="tadoku-log-link" href="${escapeHtml(tadokuUrl)}" target="_blank" rel="noopener noreferrer">Open log on tadoku.app (${escapeHtml(remoteId)}) ↗</a></p>`
      :'';
    const ok=await showTadokuConfirmDialog({
      title: `Delete local log #${id}?`,
      bodyHtml: `<p style="margin:0"><b>${escapeHtml(label)}</b></p>
        <div class="tadoku-warn-box bad">Deleting here removes only the local log; delete it on tadoku.app too or it may re-import on pull.</div>
        ${linkHtml}`,
      confirmLabel: 'Delete local log',
      cancelLabel: 'Cancel',
      danger: true,
    });
    if(ok) deleteLogById(id, btn);
    return;
  }
  if(btn.dataset.armed==='1'){
    deleteLogById(id, btn);
    return;
  }
  document.querySelectorAll('.log-del-btn.is-armed').forEach(b=>{
    if(b===btn) return;
    b.dataset.armed='';
    b.classList.remove('is-armed');
    b.textContent='Delete';
    b.disabled=false;
  });
  btn.dataset.armed='1';
  btn.classList.add('is-armed');
  btn.textContent='Confirm?';
  if(btn._armTimer) clearTimeout(btn._armTimer);
  btn._armTimer=setTimeout(()=>{
    if(btn.dataset.armed==='1'){
      btn.dataset.armed='';
      btn.classList.remove('is-armed');
      btn.textContent='Delete';
    }
  }, 4000);
}
async function deleteLogById(id, btn){
  if(btn){ btn.disabled=true; btn.textContent='…'; }
  try{
    const r=await fetch('/api/logs/'+id,{method:'DELETE'});
    if(!r.ok){
      setMsg('Delete #'+id+' failed');
      if(btn){ btn.disabled=false; btn.dataset.armed=''; btn.classList.remove('is-armed'); btn.textContent='Delete'; }
      return;
    }
    setMsg('Deleted #'+id);
    if(typeof loadRecentLogs==='function') loadRecentLogs();
    if(typeof loadQueue==='function') loadQueue();
    if(typeof refreshMetrics==='function') refreshMetrics();
    if(typeof loadLogs==='function') loadLogs();
    syncNavInboxBadge();
  }catch(e){
    setMsg('Delete #'+id+' failed (network)');
    if(btn){ btn.disabled=false; btn.dataset.armed=''; btn.classList.remove('is-armed'); btn.textContent='Delete'; }
  }
}
async function confirmBeforeApprove(ids, opts){
  const list=(ids||[]).map(n=>_queueEntriesById.get(Number(n))).filter(Boolean);
  const oldEntries=list.filter(isLogOlderThan24h);
  const unfinishedEntries=(opts&&opts.warnUnfinished)
    ?list.filter(e=>!pendingCompletion(e).finished)
    :[];
  const endedWarns=(_tadokuContestsState&&Array.isArray(_tadokuContestsState.warnings))
    ?_tadokuContestsState.warnings
    :[];
  if(!oldEntries.length && !endedWarns.length && !unfinishedEntries.length) return true;
  const blocks=[];
  if(unfinishedEntries.length){
    const uSample=unfinishedEntries.slice(0,4).map(e=>`#${e.id} ${escapeHtml(e.title||'')} (${escapeHtml(pendingCompletion(e).detail||'unfinished')})`).join('<br>');
    const uMore=unfinishedEntries.length>4?`<br>…and ${unfinishedEntries.length-4} more`:'';
    blocks.push(`<div class="tadoku-warn-box"><b>Unfinished items (${unfinishedEntries.length} log${unfinishedEntries.length===1?'':'s'}):</b> These episodes/volumes appear incomplete.</div>
      <div class="faint" style="font-size:0.8rem">${uSample}${uMore}</div>`);
  }
  if(oldEntries.length){
    const sample=oldEntries.slice(0,4).map(e=>`#${e.id} ${escapeHtml(e.title||'')} (${escapeHtml(fmtQueueWhen(e.timestamp))})`).join('<br>');
    const more=oldEntries.length>4?`<br>…and ${oldEntries.length-4} more`:'';
    blocks.push(`<div class="tadoku-warn-box"><b>Older than 24 hours (${oldEntries.length} log${oldEntries.length===1?'':'s'}):</b> Tadoku stamps submitted logs with the current time, not the original log date.</div>
      <div class="faint" style="font-size:0.8rem">${sample}${more}</div>`);
  }
  if(endedWarns.length){
    blocks.push(`<div class="tadoku-warn-box bad"><b>Ended contest selected:</b><br>${endedWarns.map(escapeHtml).join('<br>')}</div>`);
  }
  return await showTadokuConfirmDialog({
    title: unfinishedEntries.length
      ?'Approve unfinished item(s) to Tadoku?'
      :(oldEntries.length?'Approve older log(s) to Tadoku?':'Confirm Tadoku submission'),
    bodyHtml: blocks.join(''),
    confirmLabel: 'Approve & submit anyway',
    cancelLabel: 'Cancel',
    danger: false,
  });
}
async function act(id,kind,btn){
  const numId=Number(id);
  if(!Number.isFinite(numId) || _actInFlightIds.has(numId)) return;
  _actInFlightIds.add(numId);
  const tr=(typeof document!=='undefined' && typeof document.querySelector==='function')
    ?document.querySelector(`#groups tr[data-log-id="${numId}"]`)
    :null;
  const rowBtns=(tr && typeof tr.querySelectorAll==='function')
    ?Array.from(tr.querySelectorAll('.row-review button'))
    :[];
  const activeBtn=btn || (tr && typeof tr.querySelector==='function'
    ?tr.querySelector(kind==='approve'?'.row-review button.approve':'.row-review button.skip')
    :null);
  const workingLabel=kind==='approve'?'Approving…':'Skipping…';
  let busyApplied=false;
  try{
    if(kind==='approve'){
      const ok=await confirmBeforeApprove([numId]);
      if(!ok) return;
    }
    const entrySnapshot=_queueEntriesById.get(numId) || (_queueAllEntries||[]).find(e=>Number(e&&e.id)===numId);
    const undoSnapshot=entrySnapshot
      ?snapshotQueueEntryForUndo(entrySnapshot)
      :{ id: numId, tadoku_status: 'pending' };
    busyApplied=true;
    rowBtns.forEach(b=>{ b.disabled=true; });
    setQueueBtnBusy(activeBtn, true, workingLabel);
    const r=await fetch(`/api/logs/${numId}/${kind}`,{method:'POST'});
    const body=r.ok?await r.json():null;
    if(!r.ok){
      setMsg(await r.text());
    }else{
      const st=(body&&body.tadoku_status)||'';
      const fail=st==='failed'?tadokuFailFromNotes(body&&body.notes):'';
      setMsg(
        `${kind} #${numId} → ${st}${body&&body.tadoku_remote_id?' ('+body.tadoku_remote_id+')':''}`
        +(fail?` · ${fail}`:'')
      );
      if(kind==='skip'){
        const titleLabel=(entrySnapshot&&(entrySnapshot.title||entrySnapshot.tadoku_title))||`#${numId}`;
        showQueueUndoToast(`Skipped ${titleLabel}`, async()=>{
          await restoreSkippedLogs([undoSnapshot]);
          setMsg(`Restored #${numId} to Inbox`);
          _lastQueueDigest='';
          await loadQueue();
          loadRecentLogs();
          if(typeof refreshMetrics==='function') refreshMetrics();
          syncNavInboxBadge();
        });
      }
    }
    await loadQueue();
    loadRecentLogs();
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
  }catch(e){
    setMsg(`${kind} #${numId} failed (network)`);
  }finally{
    _actInFlightIds.delete(numId);
    if(busyApplied){
      rowBtns.forEach(b=>{ if(b && b.isConnected!==false) b.disabled=false; });
      if(activeBtn && activeBtn.isConnected!==false) setQueueBtnBusy(activeBtn, false);
    }
  }
}
async function batchApprove(ids,btn){
  const cleanIds=[...new Set((ids||[]).map(Number).filter(n=>Number.isFinite(n)))];
  if(!cleanIds.length) return;
  if(cleanIds.some(i=>_batchInFlightIds.has(i))) return;
  cleanIds.forEach(i=>_batchInFlightIds.add(i));
  const groupActions=(btn && typeof btn.closest==='function')?btn.closest('.group-actions'):null;
  const siblingBtns=groupActions?Array.from(groupActions.querySelectorAll('button')):(btn?[btn]:[]);
  let busyApplied=false;
  try{
    const ok=await confirmBeforeApprove(cleanIds, {warnUnfinished:true});
    if(!ok) return;
    busyApplied=true;
    siblingBtns.forEach(b=>{ b.disabled=true; });
    setQueueBtnBusy(btn, true, 'Approving…');
    setMsg(`Approving ${cleanIds.length} item(s)…`);
    const r=await fetch('/api/logs/batch/approve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids:cleanIds})});
    const j=await r.json().catch(()=>({}));
    setMsg(r.ok
      ?`group approve: pushed=${j.pushed} failed=${j.failed} skipped=${j.skipped}${formatProcessFailures(j.results)}`
      :JSON.stringify(j));
    await loadQueue();
    loadRecentLogs();
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
  }catch(e){
    setMsg('group approve failed (network)');
  }finally{
    cleanIds.forEach(i=>_batchInFlightIds.delete(i));
    if(busyApplied){
      siblingBtns.forEach(b=>{ if(b && b.isConnected!==false) b.disabled=false; });
      if(btn && btn.isConnected!==false) setQueueBtnBusy(btn, false);
    }
  }
}
async function batchSkip(ids,btn){
  const cleanIds=[...new Set((ids||[]).map(Number).filter(n=>Number.isFinite(n)))];
  if(!cleanIds.length) return;
  if(cleanIds.some(i=>_batchInFlightIds.has(i))) return;
  cleanIds.forEach(i=>_batchInFlightIds.add(i));
  const undoSnapshots=snapshotQueueEntriesByIds(cleanIds);
  const groupActions=(btn && typeof btn.closest==='function')?btn.closest('.group-actions'):null;
  const siblingBtns=groupActions?Array.from(groupActions.querySelectorAll('button')):(btn?[btn]:[]);
  siblingBtns.forEach(b=>{ b.disabled=true; });
  setQueueBtnBusy(btn, true, 'Skipping…');
  setMsg(`Skipping ${cleanIds.length} item(s)…`);
  try{
    const r=await fetch('/api/logs/batch/skip',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids:cleanIds})});
    const j=await r.json().catch(()=>({}));
    if(r.ok){
      const skippedN=Number(j.skipped??cleanIds.length);
      setMsg(`group skip: ${skippedN}`);
      showQueueUndoToast(
        `Skipped ${skippedN} item${skippedN===1?'':'s'}`,
        async()=>{
          await restoreSkippedLogs(undoSnapshots);
          setMsg(`Restored ${undoSnapshots.length} item${undoSnapshots.length===1?'':'s'} to Inbox`);
          _lastQueueDigest='';
          await loadQueue();
          loadRecentLogs();
          if(typeof refreshMetrics==='function') refreshMetrics();
          syncNavInboxBadge();
        }
      );
    }else{
      setMsg(JSON.stringify(j));
    }
    await loadQueue();
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
  }catch(e){
    setMsg('group skip failed (network)');
  }finally{
    cleanIds.forEach(i=>_batchInFlightIds.delete(i));
    siblingBtns.forEach(b=>{ if(b && b.isConnected!==false) b.disabled=false; });
    if(btn && btn.isConnected!==false) setQueueBtnBusy(btn, false);
  }
}
async function processAll(btn){
  if(_processAllInFlight) return;
  _processAllInFlight=true;
  const targetBtn=btn || ((typeof document!=='undefined' && typeof document.querySelector==='function')
    ?document.querySelector('#queue-fold .process-cluster button.process')
    :null);
  setQueueBtnBusy(targetBtn, true, 'Submitting…');
  setMsg('Submitting ready logs to Tadoku…');
  try{
    const r=await fetch('/api/tadoku/process',{method:'POST'});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){
      setMsg('Submit failed: '+(j.detail||r.statusText||`HTTP ${r.status}`));
    }else{
      const wait=Number(j.waiting)||0;
      setMsg(`pushed=${j.pushed} failed=${j.failed}${wait?` waiting=${wait} (manga volume unfinished)`:''}${formatProcessFailures(j.results)}`);
    }
    await loadQueue();
    loadRecentLogs();
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
    // Manual submit does not reset the interval job; still refresh countdown state
    refreshAutoSchedule();
    if(typeof loadGsmPanel==='function') loadGsmPanel();
  }catch(e){
    setMsg('Submit failed (network)');
  }finally{
    _processAllInFlight=false;
    if(targetBtn && targetBtn.isConnected!==false) setQueueBtnBusy(targetBtn, false);
  }
}
async function pollMokuro(){
  const btn=document.getElementById('btn-mokuro-sync');
  if(btn) btn.disabled=true;
  setMsg('Polling Mokuro…');
  try{
    const r=await fetch('/api/mokuro/sync',{method:'POST'});
    const j=await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(j.message||j.detail||r.statusText);
    if(j.ok===false) throw new Error(j.message||(j.errors&&j.errors[0])||'poll failed');
    const n=Number(j.logs_created)||0;
    const msg=j.message||(n?`mokuro: ${n} log(s)`:'mokuro: up to date');
    setMsg(msg+(j.errors&&j.errors.length?(' · '+j.errors[0]):''));
    loadQueue();
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
  }catch(e){
    setMsg('mokuro: '+(e.message||String(e)));
  }finally{
    if(btn) btn.disabled=false;
  }
}

/* ===== GSM → Tadoku (Queue / Home fold) ===== */
let _gsmPrefs={
  log_mode:'manual',
  min_submit_characters:10000,
  auto_submit_idle_minutes:30,
  deduplicate:false,
  strip_punctuation:true,
  collapse_repeated_blocks:true,
  require_japanese:true,
  auto_log_at_time_enabled:false,
  auto_log_at_hour:4,
  timezone:'',
};

function gsmSetBanner(html, kind){
  const el=document.getElementById('gsm-banner');
  if(!el) return;
  el.className='gsm-banner'+(kind?(' '+kind):'');
  el.innerHTML=html||'';
}
function gsmSetMsg(t, kind){
  const el=document.getElementById('gsm-msg');
  if(!el) return;
  el.textContent=t||'';
  el.className='gsm-msg'+(kind?(' '+kind):'');
}
/** Ready-to-log character count on the fold summary (visible when collapsed). */
function gsmSetCount(n){
  const b=document.getElementById('gsm-count');
  if(!b) return;
  const chars=Number(n)||0;
  b.textContent=chars.toLocaleString();
  b.classList.toggle('zero', chars===0);
  b.title=chars?`${chars.toLocaleString()} character(s) ready to log`:'Nothing ready to log';
  openFoldIfWork('gsm-fold', 'immersion.gsm.open', chars>0);
}
/** Open a details fold once when work exists and user has no explicit pref. */
function openFoldIfWork(id, key, hasWork){
  if(!hasWork) return;
  const fold=document.getElementById(id);
  if(!fold || fold.tagName!=='DETAILS') return;
  try{
    if(localStorage.getItem(key)!=null) return;
  }catch(e){ return; }
  fold.open=true;
}
/** Format 0–23 hour as "4:00 AM" / "12:00 PM". */
function gsmFormatHour(h){
  let n=Number(h);
  if(isNaN(n)) n=4;
  n=((Math.trunc(n)%24)+24)%24;
  const ampm=n<12?'AM':'PM';
  const h12=n%12===0?12:n%12;
  return `${h12}:00 ${ampm}`;
}
/**
 * Summary mode label (right side of fold). Highest wins: manual < daily < auto.
 * Continuous idle auto outranks daily-at-time; daily outranks pure manual.
 */
function gsmModeSubLabel(prefs){
  const p=prefs||_gsmPrefs||{};
  if((p.log_mode||'manual')==='auto') return 'auto';
  if(p.auto_log_at_time_enabled) return 'daily';
  return 'manual';
}
function gsmShowReadyUI(on){
  ['gsm-stats','gsm-actions','gsm-table-wrap','gsm-count-meta'].forEach(id=>{
    const el=document.getElementById(id);
    if(el) el.hidden=!on;
  });
  ['gsm-submit-btn','gsm-mark-btn','gsm-pref-save','gsm-auto-save'].forEach(id=>{
    const b=document.getElementById(id);
    if(b) b.disabled=!on;
  });
}
/** Live counting toggles (may differ from saved prefs until Save). */
function gsmLiveCounting(){
  const dedupeEl=document.getElementById('gsm-pref-dedupe');
  const stripEl=document.getElementById('gsm-pref-strip-punct');
  const collapseEl=document.getElementById('gsm-pref-collapse-blocks');
  const jpEl=document.getElementById('gsm-pref-require-jp');
  return {
    deduplicate: dedupeEl?!!dedupeEl.checked:!!_gsmPrefs.deduplicate,
    strip_punctuation: stripEl?!!stripEl.checked:(_gsmPrefs.strip_punctuation!==false),
    collapse_repeated_blocks: collapseEl
      ?!!collapseEl.checked
      :(_gsmPrefs.collapse_repeated_blocks!==false),
    require_japanese: jpEl?!!jpEl.checked:(_gsmPrefs.require_japanese!==false),
  };
}
/** Short label for how total_characters was counted (Ready to log / Logging). */
function gsmCountModeLabel(p){
  const strip=!!(p&&p.strip_punctuation);
  const dedupe=!!(p&&p.deduplicate);
  const collapse=!!(p&&p.collapse_repeated_blocks);
  const jp=!!(p&&p.require_japanese);
  const parts=[];
  if(strip) parts.push('punctuation stripped');
  if(collapse) parts.push('block spam collapsed');
  if(jp) parts.push('Japanese only');
  if(dedupe) parts.push('skip repeat lines');
  if(!parts.length) return 'raw (nothing stripped)';
  return parts.join(' · ');
}
/** Visible effect of strip / block-collapse / dedupe on the current pending log. */
function gsmPaintCountMeta(p){
  const meta=document.getElementById('gsm-count-meta');
  const effect=document.getElementById('gsm-count-effect');
  if(!meta) return;
  if(!p || p.needs_cursor_init){
    meta.hidden=true;
    meta.innerHTML='';
    if(effect) effect.textContent='Toggle options to preview Ready to log, then save.';
    return;
  }
  // Explicit booleans from the preview response (what was actually counted).
  const strip=!!p.strip_punctuation;
  const dedupe=!!p.deduplicate;
  const collapse=!!p.collapse_repeated_blocks;
  const requireJp=!!p.require_japanese;
  const dups=Number(p.duplicates_excluded||0);
  const blockLines=Number(p.block_collapse_lines||0);
  const blockChars=Number(p.block_collapse_chars_removed||0);
  const nonJpLines=Number(p.non_jp_lines||0);
  const nonJpChars=Number(p.non_jp_chars_removed||0);
  const raw=Number(p.baseline_characters||0);
  const stripped=Number(
    p.stripped_characters!=null?p.stripped_characters:0
  );
  // total_characters = Ready to log under current toggles
  const total=Number(p.total_characters||0);
  const stripDelta=Math.max(0, raw-stripped);
  // After collapsing within-line block spam (always measured; applied only if toggle on)
  const afterBlocks=Math.max(0, raw-blockChars);
  const fmt=n=>Number(n||0).toLocaleString();
  const mode=gsmCountModeLabel(p);

  const totalDelta=Math.max(0, raw-total);
  const filters=[];
  if(strip) filters.push('no punct');
  if(collapse) filters.push('collapse blocks');
  if(requireJp) filters.push('JP only');
  if(dedupe) filters.push('dedupe');
  const filterNote=filters.length?filters.join(' · '):'raw counts';

  const summaryHtml=raw>0||total>0
    ? `<div class="gsm-count-delta gsm-count-delta-log"><strong>Ready: ${fmt(total)} chars</strong> <span class="gsm-count-mode">· ${escapeHtml(filterNote)}${totalDelta>0?` (−${fmt(totalDelta)} from ${fmt(raw)} raw)`:''}</span></div>`
    : `<div class="gsm-count-delta muted">Nothing pending — counting filters apply to new lines.</div>`;

  const warnHtml=(blockLines>0 && blockChars>0 && !collapse)
    ? `<div class="gsm-count-delta gsm-count-warn">Repeated blocks detected (−${fmt(blockChars)} chars). Enable “Collapse repeated blocks” in Counting settings to exclude them.</div>`
    : '';

  const detailLines=[];
  if(raw>0 || stripped>0) detailLines.push(`Punctuation: raw ${fmt(raw)} vs stripped ${fmt(stripped)}${stripDelta>0?` (−${fmt(stripDelta)})`:''}`);
  if(blockChars>0) detailLines.push(`Repeated blocks: −${fmt(blockChars)} across ${fmt(blockLines)} line${blockLines===1?'':'s'} (${collapse?'applied':'off'})`);
  if(nonJpLines>0) detailLines.push(`Non-Japanese lines: −${fmt(nonJpChars)} across ${fmt(nonJpLines)} line${nonJpLines===1?'':'s'} (${requireJp?'applied':'off'})`);
  if(dups>0) detailLines.push(`Repeated lines skipped: ${fmt(dups)}`);
  const detailHtml=detailLines.length
    ? `<details class="gsm-breakdown" style="margin-top:0.35rem"><summary style="cursor:pointer;font-size:0.76rem;color:var(--muted)">Counting breakdown</summary><ul class="tips" style="margin:0.35rem 0 0">${detailLines.map(l=>`<li>${escapeHtml(l)}</li>`).join('')}</ul></details>`
    : '';

  meta.hidden=false;
  meta.innerHTML=summaryHtml+warnHtml+detailHtml;
  if(effect){
    effect.textContent=(raw>0||total>0)
      ? `Preview: ${fmt(total)} chars ready (${mode}). Save to apply.`
      : 'Nothing pending yet. Save options for future logs.';
  }
}
function gsmPaintPrefs(prefs){
  if(!prefs) return;
  _gsmPrefs=Object.assign({},_gsmPrefs,prefs);
  const mode=(_gsmPrefs.log_mode||'manual')==='auto'?'auto':'manual';
  document.querySelectorAll('#gsm-pref-mode [data-mode]').forEach(btn=>{
    const on=btn.dataset.mode===mode;
    btn.classList.toggle('on', on);
    if(typeof btn.setAttribute==='function') btn.setAttribute('aria-pressed', on?'true':'false');
  });
  const minEl=document.getElementById('gsm-pref-min');
  const idleEl=document.getElementById('gsm-pref-idle');
  const dedupeEl=document.getElementById('gsm-pref-dedupe');
  const stripEl=document.getElementById('gsm-pref-strip-punct');
  const collapseEl=document.getElementById('gsm-pref-collapse-blocks');
  const jpEl=document.getElementById('gsm-pref-require-jp');
  const dailyEl=document.getElementById('gsm-pref-daily');
  const hourEl=document.getElementById('gsm-pref-hour');
  const tzEl=document.getElementById('gsm-tz-label');
  if(minEl) minEl.value=String(_gsmPrefs.min_submit_characters||10000);
  if(idleEl) idleEl.value=String(_gsmPrefs.auto_submit_idle_minutes??30);
  if(dedupeEl) dedupeEl.checked=!!_gsmPrefs.deduplicate;
  if(stripEl) stripEl.checked=_gsmPrefs.strip_punctuation!==false;
  if(collapseEl) collapseEl.checked=_gsmPrefs.collapse_repeated_blocks!==false;
  if(jpEl) jpEl.checked=_gsmPrefs.require_japanese!==false;
  if(dailyEl) dailyEl.checked=!!_gsmPrefs.auto_log_at_time_enabled;
  if(hourEl) hourEl.value=String(_gsmPrefs.auto_log_at_hour??4);
  if(tzEl){
    const clock=gsmFormatHour(_gsmPrefs.auto_log_at_hour??4);
    const tz=_gsmPrefs.timezone||'local';
    tzEl.textContent=_gsmPrefs.auto_log_at_time_enabled
      ? `Runs daily at ${clock} · ${tz}`
      : `Timezone: ${tz}`;
  }
  const autoLabel=document.getElementById('gsm-stat-auto');
  const autoSub=document.getElementById('gsm-stat-auto-sub');
  if(autoLabel){
    const parts=[];
    if(mode==='auto') parts.push('Idle');
    if(_gsmPrefs.auto_log_at_time_enabled) parts.push('Daily');
    autoLabel.textContent=parts.length?parts.join('+'):'Off';
  }
  if(autoSub){
    const bits=[];
    bits.push(`≥${Number(_gsmPrefs.min_submit_characters||10000).toLocaleString()} chars`);
    if(mode==='auto') bits.push(`${_gsmPrefs.auto_submit_idle_minutes??30}m idle`);
    if(_gsmPrefs.auto_log_at_time_enabled){
      bits.push(`${gsmFormatHour(_gsmPrefs.auto_log_at_hour??4)} daily`);
    }
    autoSub.textContent=bits.join(' · ')||'Manual only';
  }
  // Fold summary (visible when collapsed): manual | daily | auto
  const sub=document.getElementById('gsm-sub');
  if(sub && sub.textContent!=='disabled' && sub.textContent!=='not connected'){
    sub.textContent=gsmModeSubLabel(_gsmPrefs);
  }
}
function gsmEntryStatus(e){
  if(e.ready_for_auto) return 'Ready for auto';
  if(e.below_min) return `Under min (${Number(_gsmPrefs.min_submit_characters||10000).toLocaleString()})`;
  if(e.waiting_idle) return 'Waiting idle…';
  return '';
}
/* game_keys the user unchecked; everything else stays selected (incl. new games) */
let _gsmDeselected=new Set();
let _gsmLastEntries=[];
function gsmIsSelected(key){
  return !_gsmDeselected.has(String(key));
}
function gsmSelectedEntries(entries){
  const list=entries||_gsmLastEntries||[];
  return list.filter(e=>gsmIsSelected(e.game_key));
}
function gsmPruneSelection(entries){
  const live=new Set((entries||[]).map(e=>String(e.game_key)));
  _gsmDeselected=new Set([..._gsmDeselected].filter(k=>live.has(k)));
}
function gsmSyncSelectionUI(){
  const entries=_gsmLastEntries||[];
  const selected=gsmSelectedEntries(entries);
  const chars=selected.reduce((n,e)=>n+Number(e.characters||0),0);
  const charsEl=document.getElementById('gsm-stat-chars');
  const gamesEl=document.getElementById('gsm-stat-games');
  if(charsEl) charsEl.textContent=chars.toLocaleString();
  if(gamesEl){
    if(!entries.length){
      gamesEl.textContent='Nothing new yet';
    }else if(selected.length===entries.length){
      gamesEl.textContent=`${entries.length} game(s) · ${gsmCountModeLabel(gsmLiveCounting())}`;
    }else{
      gamesEl.textContent=
        `${selected.length}/${entries.length} selected · ${chars.toLocaleString()} chars`;
    }
  }
  gsmSetCount(chars);
  const subBtn=document.getElementById('gsm-submit-btn');
  if(subBtn) subBtn.disabled=selected.length===0;
  const all=document.getElementById('gsm-select-all');
  if(all && entries.length){
    all.checked=selected.length===entries.length;
    all.indeterminate=selected.length>0 && selected.length<entries.length;
  }else if(all){
    all.checked=true;
    all.indeterminate=false;
  }
  document.querySelectorAll('#gsm-preview-rows tr[data-game-key]').forEach(tr=>{
    const on=gsmIsSelected(tr.dataset.gameKey);
    tr.classList.toggle('gsm-row-off', !on);
    const cb=tr.querySelector('.gsm-game-cb');
    if(cb) cb.checked=on;
  });
}
function gsmOnRowCheck(ev){
  const cb=ev&&ev.target;
  if(!cb) return;
  const key=String(cb.value||'');
  if(cb.checked) _gsmDeselected.delete(key);
  else _gsmDeselected.add(key);
  gsmSyncSelectionUI();
}
function gsmToggleSelectAll(ev){
  const on=!!(ev&&ev.target?ev.target.checked:true);
  if(on) _gsmDeselected=new Set();
  else _gsmDeselected=new Set((_gsmLastEntries||[]).map(e=>String(e.game_key)));
  gsmSyncSelectionUI();
}
let _gsmSyncTimer=null;
function gsmRenderConnection(st){
    const syncDevices=(st.device_sync?.devices||[]);
    const syncWarning=syncDevices.some(d=>d.monitored && ['catching_up','needs_attention'].includes(d.status));
    const syncDetails=syncDevices.map(d=>{
      if(!d.monitored) return `${escapeHtml(d.name)}: paired · monitoring not installed`;
      if(d.status==='offline') return `${escapeHtml(d.name)}: Offline · sync resumes when available`+
        ` · last contact: ${escapeHtml(new Date(d.last_contact*1000).toLocaleString())}`;
      const labels={up_to_date:'Up to date',catching_up:'Catching up',offline:'Worker offline',needs_attention:'Delivery delayed'};
      const success=d.last_success ? new Date(d.last_success*1000).toLocaleString() : 'not yet confirmed';
      return `${escapeHtml(d.name)}: <strong>${escapeHtml(labels[d.status]||d.status)}</strong>`+
        ` · ${Number(d.pending||0).toLocaleString()} queued · ${Number(d.incoming||0).toLocaleString()} incoming`+
        ` · last successful sync: ${escapeHtml(success)}`+
        (d.latest_delivered===false ? ' · newest activity has not arrived' : '');
    }).join('<br>');
    gsmSetBanner(
      st.device_sync && st.device_sync.enabled
        ? `Shared GSM history · ${syncDevices.length} paired device(s)`+(syncDetails?`<br>${syncDetails}`:'')
        : st.cursor_sync_pending
        ? 'Connected · counter reset locally (GSM file sync pending)'
        : (st.writable_cursor
          ? 'Connected to GameSentenceMiner'
          : 'Connected · GSM file is locked for write (counter still resets in this app)'),
      syncWarning ? 'warn' : 'ok'
    );
}
let _lastGsmDigest='';
async function loadGsmPanel(opts){
  const fold=document.getElementById('gsm-fold');
  if(!fold) return;
  const fromUser=!!(opts&&opts.fromUser);
  const bg=!!(opts&&opts.background);
  const preserveMsg=!!(opts&&opts.preserveMsg);
  if(bg && (queueInteractionActive(fold) || fold.querySelector('details.gsm-breakdown[open]'))) return;
  const btn=document.getElementById('gsm-refresh-btn');
  const prevLabel=btn?btn.textContent:'Refresh';
  if(fromUser && btn){
    btn.disabled=true;
    btn.classList.add('gsm-busy');
    btn.textContent='Refreshing…';
    gsmSetMsg('Refreshing from GameSentenceMiner…','');
  }
  try{
    const stRes=await fetch('/api/gsm/status',{cache:'no-store'});
    let st=null; try{ st=await stRes.json(); }catch(e){}
    if(!stRes.ok || !st || typeof st!=='object'){
      throw new Error((st && (st.detail || st.message)) ? String(st.detail || st.message) : ('HTTP '+stRes.status));
    }
    gsmPaintPrefs(st.prefs);
    const sub=document.getElementById('gsm-sub');
    if(!st.enabled){
      gsmSetBanner('GameSentenceMiner is turned off in settings.','warn');
      if(sub) sub.textContent='disabled';
      gsmSetCount(0);
      gsmShowReadyUI(false);
      if(fromUser) gsmSetMsg('GSM is disabled in settings.','warn');
      return;
    }
    if(!st.ok){
      gsmSetBanner(
        `<strong>Can’t find GameSentenceMiner data</strong><br>`+
        `<span class="faint">${escapeHtml(st.message||'gsm.db not found')}</span>`+
        (st.detail?`<br><span class="faint">${escapeHtml(st.detail)}</span>`:''),
        'bad'
      );
      if(sub) sub.textContent='not connected';
      gsmSetCount(0);
      gsmShowReadyUI(false);
      if(fromUser) gsmSetMsg(st.message||'GSM not connected.','bad');
      return;
    }
    gsmRenderConnection(st);
    if(sub) sub.textContent=gsmModeSubLabel(st.prefs);
    gsmShowReadyUI(true);
    if(fromUser && btn){
      btn.disabled=true;
      btn.classList.add('gsm-busy');
      btn.textContent='Refreshing…';
    }
    const summary=await refreshGsmPreview({fromUser, background:bg, preserveMsg});
    if(fromUser){
      const chars=summary&&summary.chars!=null?Number(summary.chars):null;
      const games=summary&&summary.games!=null?Number(summary.games):null;
      const when=new Date().toLocaleTimeString();
      if(chars!=null){
        gsmSetMsg(
          `Updated ${when} · ${chars.toLocaleString()} character(s)`+
          (games!=null?` across ${games} game(s)`:''),
          'ok'
        );
      }else{
        gsmSetMsg(`Updated ${when}.`,'ok');
      }
      const stats=document.getElementById('gsm-stats');
      if(stats){
        stats.classList.remove('gsm-flash');
        void stats.offsetWidth;
        stats.classList.add('gsm-flash');
      }
    }
  }catch(e){
    gsmSetBanner(`Could not load GSM: ${escapeHtml(String(e))}`,'bad');
    gsmSetCount(0);
    gsmShowReadyUI(false);
    if(fromUser) gsmSetMsg(String(e),'bad');
  }finally{
    if(fromUser && btn){
      btn.disabled=false;
      btn.classList.remove('gsm-busy');
      btn.textContent=prevLabel||'Refresh';
    }
  }
}
async function refreshGsmPreview(opts){
  const fromUser=!!(opts&&opts.fromUser);
  const liveOnly=!!(opts&&opts.liveOnly);
  const bg=!!(opts&&opts.background);
  const preserveMsg=!!(opts&&opts.preserveMsg);
  const tbody=document.getElementById('gsm-preview-rows');
  try{
    const live=gsmLiveCounting();
    const qs=new URLSearchParams({
      deduplicate: live.deduplicate?'true':'false',
      strip_punctuation: live.strip_punctuation?'true':'false',
      collapse_repeated_blocks: live.collapse_repeated_blocks?'true':'false',
      require_japanese: live.require_japanese?'true':'false',
    });
    const p=await (await fetch('/api/gsm/preview?'+qs.toString(),{cache:'no-store'})).json();
    const digest=JSON.stringify({ok:p.ok,total:p.total_characters,raw:p.raw_characters,entries:p.entries,needs:p.needs_cursor_init});
    if(bg && digest===_lastGsmDigest) return null;
    _lastGsmDigest=digest;
    // Don't overwrite checkbox state during live toggle preview
    if(p.prefs && !liveOnly) gsmPaintPrefs(p.prefs);
    if(!p.ok && p.status && !p.status.ok){
      gsmSetBanner(escapeHtml(p.message||'GSM not ready'),'bad');
      gsmSetCount(0);
      gsmShowReadyUI(false);
      gsmPaintCountMeta(null);
      return null;
    }
    if(p.needs_cursor_init){
      _gsmLastEntries=[];
      document.getElementById('gsm-stat-chars').textContent='—';
      document.getElementById('gsm-stat-games').textContent='Set a starting point below';
      gsmSetCount(0);
      gsmPaintCountMeta(p);
      if(tbody) tbody.innerHTML=`<tr><td colspan="4" class="muted">${escapeHtml(p.detail||p.message||'')}</td></tr>`;
      const allInit=document.getElementById('gsm-select-all');
      if(allInit){ allInit.checked=true; allInit.indeterminate=false; }
      if(!fromUser && !liveOnly){
        gsmSetMsg('Use “Skip history — start from now” under Counting settings if you don’t want to log past lines.','warn');
      }
      return {chars:0, games:0, needs_cursor_init:true};
    }
    // Reflect applied counting flags from response (for effect line)
    p.deduplicate=p.deduplicate!=null?!!p.deduplicate:live.deduplicate;
    // Prefer explicit API flag (false means raw). Only fall back to live checkbox if missing.
    p.strip_punctuation=p.strip_punctuation!=null?!!p.strip_punctuation:!!live.strip_punctuation;
    p.collapse_repeated_blocks=p.collapse_repeated_blocks!=null
      ?!!p.collapse_repeated_blocks
      :!!live.collapse_repeated_blocks;
    p.require_japanese=p.require_japanese!=null
      ?!!p.require_japanese
      :!!live.require_japanese;
    const entries=p.entries||[];
    _gsmLastEntries=entries;
    gsmPruneSelection(entries);
    gsmPaintCountMeta(p);
    if(tbody){
      if(!entries.length){
        tbody.innerHTML='<tr><td colspan="4" class="muted">Play with GSM running — new text will show up here.</td></tr>';
      }else{
        tbody.innerHTML=entries.map(e=>{
          const st=gsmEntryStatus(e);
          const key=String(e.game_key||'');
          const name=String(e.game_name||'game');
          const on=gsmIsSelected(key);
          return `<tr data-game-key="${escapeHtml(key)}"${on?'':' class="gsm-row-off"'}>
            <td class="gsm-col-check">
              <label><input type="checkbox" class="gsm-game-cb" value="${escapeHtml(key)}"
                ${on?'checked':''} aria-label="Select ${escapeHtml(name)}"/></label>
            </td>
            <td style="overflow-wrap:anywhere">${escapeHtml(name)}</td>
            <td style="text-align:right;white-space:nowrap">${Number(e.characters||0).toLocaleString()}</td>
            <td style="text-align:right;white-space:nowrap">
              <span class="muted col-hide-sm">${escapeHtml(st)}</span>
              <button type="button" class="secondary gsm-clear-game"
                data-game-key="${escapeHtml(key)}" data-game-name="${escapeHtml(name)}"
                title="Zero Ready-to-log for this game (skip current lines, keep GSM data)">Clear</button>
            </td>
          </tr>`;
        }).join('');
        tbody.querySelectorAll('.gsm-game-cb').forEach(cb=>{
          cb.addEventListener('change', gsmOnRowCheck);
        });
        tbody.querySelectorAll('.gsm-clear-game').forEach(btn=>{
          btn.addEventListener('click', gsmClearGameClick);
        });
      }
    }
    gsmSyncSelectionUI();
    if(!fromUser && !liveOnly && !bg && !preserveMsg) gsmSetMsg('','');
    const selected=gsmSelectedEntries(entries);
    const chars=selected.reduce((n,e)=>n+Number(e.characters||0),0);
    return {chars, games:selected.length, preview:p};
  }catch(e){
    gsmSetMsg(String(e),'bad');
    gsmSetCount(0);
    gsmPaintCountMeta(null);
    return null;
  }
}
async function gsmLogToTadoku(){
  const btn=document.getElementById('gsm-submit-btn');
  if(btn) btn.disabled=true;
  gsmSetMsg('Logging to Tadoku…','');
  try{
    // Use current counting toggles (same as preview), even if not yet saved
    const live=gsmLiveCounting();
    const selected=gsmSelectedEntries(_gsmLastEntries);
    if(!selected.length){
      gsmSetMsg('Select at least one game to log.','warn');
      return;
    }
    const body={
      submit:true,
      deduplicate:live.deduplicate,
      strip_punctuation:live.strip_punctuation,
      collapse_repeated_blocks:live.collapse_repeated_blocks,
      require_japanese:live.require_japanese,
    };
    // Only send filter when a subset is selected (all → omit = backend default)
    if(_gsmDeselected.size){
      body.game_keys=selected.map(e=>String(e.game_key));
    }
    const r=await fetch('/api/gsm/queue',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body),
    });
    const j=await r.json();
    if(!r.ok || j.ok===false){
      gsmSetMsg(j.message||j.detail||JSON.stringify(j),'bad');
    }else{
      const n=(j.created||[]).length;
      const sk=(j.skipped_duplicate||[]).length;
      let msg=n?`Logged ${n} game(s)`:'Nothing new';
      if(sk) msg+=` · ${sk} already present`;
      if(j.submitted){
        msg+=` · Tadoku pushed=${j.submitted.pushed||0}`;
        if(j.submitted.failed) msg+=` failed=${j.submitted.failed}`;
      }
      const cr=j.cursor_result||{};
      if(j.cursor_advanced){
        if(cr.advanced_gsm===false && cr.advanced_local){
          msg+=' · counter reset (GSM file sync pending)';
        }else{
          msg+=' · counter reset';
        }
      }else if(j.submitted && (j.submitted.pushed||0)>0){
        msg+=' · counter will reset when export finishes';
      }
      gsmSetMsg(msg, j.submitted && j.submitted.failed? 'warn':'ok');
      setMsg(msg);
    }
    loadQueue();
    loadRecentLogs();
    if(typeof refreshMetrics==='function') refreshMetrics();
    syncNavInboxBadge();
    await loadGsmPanel({preserveMsg:true});
  }catch(e){
    gsmSetMsg(String(e),'bad');
  }finally{
    if(btn) btn.disabled=false;
    gsmSyncSelectionUI();
  }
}
let _gsmPrefsSaving=false;
async function gsmSavePrefs(which){
  if(_gsmPrefsSaving) return;
  const saveBtn=document.getElementById(which==='auto'?'gsm-auto-save':'gsm-pref-save');
  const mode=document.querySelector('#gsm-pref-mode [data-mode].on')?.dataset.mode||'manual';
  const min=parseInt(document.getElementById('gsm-pref-min')?.value||'10000',10);
  const idle=parseFloat(document.getElementById('gsm-pref-idle')?.value||'30');
  const live=gsmLiveCounting();
  const daily=!!document.getElementById('gsm-pref-daily')?.checked;
  let hour=parseInt(document.getElementById('gsm-pref-hour')?.value||'4',10);
  if(isNaN(hour)) hour=4;
  hour=Math.max(0, Math.min(23, hour));
  // Always persist both counting + auto so auto/manual stay in sync with UI
  _gsmPrefsSaving=true;
  setQueueBtnBusy(saveBtn, true, 'Saving…');
  try{
    const r=await fetch('/api/gsm/settings',{
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({
        log_mode:mode,
        min_submit_characters:min||10000,
        auto_submit_idle_minutes:isNaN(idle)?30:idle,
        deduplicate:live.deduplicate,
        strip_punctuation:live.strip_punctuation,
        collapse_repeated_blocks:live.collapse_repeated_blocks,
        require_japanese:live.require_japanese,
        auto_log_at_time_enabled:daily,
        auto_log_at_hour:hour,
      }),
    });
    const j=await r.json().catch(()=>({}));
    if(!r.ok){
      gsmSetMsg(j.detail||('HTTP '+r.status),'bad');
      return;
    }
    gsmPaintPrefs(j);
    const label=which==='auto'?'Auto logging saved.':
      which==='counting'?'Counting settings saved.':
      'Settings saved.';
    gsmSetMsg(label,'ok');
    await refreshGsmPreview({preserveMsg:true});
  }catch(e){
    gsmSetMsg(String(e),'bad');
  }finally{
    _gsmPrefsSaving=false;
    if(saveBtn && saveBtn.isConnected!==false) setQueueBtnBusy(saveBtn, false);
  }
}
let _gsmLivePreviewTimer=null;
function gsmOnCountingToggle(){
  if(_gsmLivePreviewTimer) clearTimeout(_gsmLivePreviewTimer);
  _gsmLivePreviewTimer=setTimeout(()=>{
    refreshGsmPreview({liveOnly:true});
  },120);
}
async function gsmMarkSynced(){
  const btn=document.getElementById('gsm-mark-btn');
  if(!armButtonConfirm(btn,'Confirm skip all?')) return;
  if(btn) btn.disabled=true;
  try{
    const r=await fetch('/api/gsm/mark-synced',{method:'POST'});
    const j=await r.json();
    gsmSetMsg(r.ok?(j.message||'Starting point set.'):(j.detail||j.message||'Failed'), r.ok?'ok':'bad');
    await loadGsmPanel({preserveMsg:true});
  }catch(e){
    gsmSetMsg(String(e),'bad');
  }finally{
    if(btn) btn.disabled=false;
  }
}
async function gsmClearGameClick(ev){
  const btn=ev&&ev.currentTarget;
  if(!btn) return;
  const key=String(btn.dataset.gameKey||'');
  const name=String(btn.dataset.gameName||'this game');
  if(!key) return;
  if(!armButtonConfirm(btn,'Confirm clear?')) return;
  btn.disabled=true;
  try{
    const r=await fetch('/api/gsm/skip-game',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({game_key:key}),
    });
    const j=await r.json();
    gsmSetMsg(r.ok?(j.message||`Cleared ${name}.`):(j.detail||j.message||'Failed'), r.ok?'ok':'bad');
    await loadGsmPanel({preserveMsg:true});
  }catch(e){
    gsmSetMsg(String(e),'bad');
  }finally{
    btn.disabled=false;
  }
}
function bindGsmPanel(){
  if(!document.getElementById('gsm-fold')) return;
  document.getElementById('gsm-refresh-btn')?.addEventListener('click', ()=>loadGsmPanel({fromUser:true}));
  document.getElementById('gsm-submit-btn')?.addEventListener('click', ()=>gsmLogToTadoku());
  document.getElementById('gsm-select-all')?.addEventListener('change', gsmToggleSelectAll);
  document.getElementById('gsm-mark-btn')?.addEventListener('click', ()=>gsmMarkSynced());
  document.getElementById('gsm-pref-save')?.addEventListener('click', ()=>gsmSavePrefs('counting'));
  document.getElementById('gsm-auto-save')?.addEventListener('click', ()=>gsmSavePrefs('auto'));
  document.getElementById('gsm-pref-mode')?.addEventListener('click', (ev)=>{
    const btn=ev.target.closest('[data-mode]');
    if(!btn) return;
    document.querySelectorAll('#gsm-pref-mode [data-mode]').forEach(b=>{
      const on=b===btn;
      b.classList.toggle('on', on);
      if(typeof b.setAttribute==='function') b.setAttribute('aria-pressed', on?'true':'false');
    });
  });
  gsmPaintPrefs(_gsmPrefs);
  document.getElementById('gsm-pref-dedupe')?.addEventListener('change', gsmOnCountingToggle);
  document.getElementById('gsm-pref-strip-punct')?.addEventListener('change', gsmOnCountingToggle);
  document.getElementById('gsm-pref-collapse-blocks')?.addEventListener('change', gsmOnCountingToggle);
  document.getElementById('gsm-pref-require-jp')?.addEventListener('change', gsmOnCountingToggle);
  loadGsmPanel();
  if(!_gsmSyncTimer) _gsmSyncTimer=setInterval(async()=>{
    if(document.hidden || !document.getElementById('gsm-fold')) return;
    try{
      const response=await fetch('/api/gsm/status',{cache:'no-store'});
      if(!response.ok) throw new Error('status unavailable');
      const st=await response.json();
      if(st.enabled && st.ok) gsmRenderConnection(st);
    }catch(e){gsmSetBanner('Could not refresh device sync status.','warn');}
  },30000);
}

/* ── Audiobookshelf panel (rolling minutes) ─────────────────────────────── */
let _absPrefs={log_mode:'manual',min_submit_minutes:5,auto_submit_idle_minutes:30,auto_log_at_time_enabled:false,auto_log_at_hour:4,timezone:''};
let _absEntries=[];
let _absSelected=new Set();
let _absBusy=false;

function absSetBanner(html, kind){
  const el=document.getElementById('abs-banner');
  if(!el) return;
  el.innerHTML=html||'';
  el.className='gsm-banner abs-banner'+(kind?(' '+kind):'');
}
function absSetMsg(t, kind){
  const el=document.getElementById('abs-msg');
  if(!el) return;
  el.textContent=t||'';
  el.className='gsm-msg'+(kind?(' '+kind):'');
}
function absSetCount(n){
  const b=document.getElementById('abs-count');
  if(!b) return;
  const mins=Number(n)||0;
  b.textContent=mins>0?absFmtHM(mins):'0';
  b.className='count-badge'+(mins>0?'':' zero');
  if(typeof openFoldIfWork==='function') openFoldIfWork('abs-fold','immersion.abs.open', mins>0);
}
/** Minutes (number) → "2h 05m" / "45m" / "0m". */
function absFmtHM(mins){
  const m=Math.max(0, Number(mins)||0);
  const total=Math.round(m);
  const h=Math.floor(total/60);
  const mm=total%60;
  if(h<=0) return mm+'m';
  return h+'h '+String(mm).padStart(2,'0')+'m';
}
function absFmtTime(iso){
  if(!iso) return '—';
  const d=new Date(iso);
  if(Number.isNaN(d.getTime())) return '—';
  try{
    return d.toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
  }catch(e){
    return d.toISOString().slice(0,16).replace('T',' ');
  }
}
function absFmtRel(iso){
  if(!iso) return '';
  const d=new Date(iso);
  if(Number.isNaN(d.getTime())) return '';
  const sec=Math.max(0, Math.round((Date.now()-d.getTime())/1000));
  if(sec<60) return 'just now';
  return absFmtHM(sec/60)+' ago';
}
function absPaintTimeline(p){
  const box=document.getElementById('abs-timeline');
  if(!box) return;
  box.hidden=false;
  const last=document.getElementById('abs-last-logged');
  const nowEl=document.getElementById('abs-now');
  if(last) last.textContent=absFmtTime(p.last_logged_at);
  if(nowEl) nowEl.textContent=absFmtTime(p.server_now||new Date().toISOString());
  const n=(p.entries&&p.entries.length)||0;
  const lt=document.getElementById('abs-leg-total');
  if(lt) lt.textContent=n+' item'+(n===1?'':'s');
}
function absDurationBar(e){
  const lp=Math.max(0, Number(e.logged_pct)||0);
  const pp=Math.max(0, Number(e.pending_pct)||0);
  let ep=Math.max(0, Number(e.empty_pct)||0);
  const sum=lp+pp+ep;
  // Normalize tiny float drift so bar fills cleanly.
  let l=lp, p=pp, em=ep;
  if(sum>0 && Math.abs(sum-100)>0.05){
    l=lp*100/sum; p=pp*100/sum; em=ep*100/sum;
  }
  const durM=Number(e.duration_minutes);
  const logM=Number(e.logged_minutes)||0;
  const penM=Number(e.pending_minutes)||0;
  const hasDur=durM!=null && !Number.isNaN(durM) && durM>0;
  const tip=[
    absFmtHM(logM)+' already logged',
    absFmtHM(penM)+' to log',
    (hasDur ? absFmtHM(durM)+' title length' : '')
  ].filter(Boolean).join(' · ');
  const totalLine=hasDur
    ? `<div class="abs-dur-total"><span class="abs-dur-k">title</span> ${absFmtHM(durM)}</div>`
    : `<div class="abs-dur-total muted">title length unknown</div>`;
  return `<div class="abs-bar-stack" title="${escapeHtml(tip)}">
    <div class="abs-dur-bar" role="img" aria-label="${escapeHtml(tip)}">
      <span class="abs-seg logged" style="width:${l.toFixed(2)}%"></span>
      <span class="abs-seg pending" style="width:${p.toFixed(2)}%"></span>
      <span class="abs-seg empty" style="width:${em.toFixed(2)}%"></span>
    </div>
    ${totalLine}
  </div>`;
}
function absPaintPrefs(prefs){
  _absPrefs=prefs||_absPrefs;
  const mode=(_absPrefs.log_mode||'manual');
  document.querySelectorAll('#abs-pref-mode [data-mode]').forEach(b=>{
    const on=b.getAttribute('data-mode')===mode;
    b.classList.toggle('on', on);
    if(typeof b.setAttribute==='function') b.setAttribute('aria-pressed', on?'true':'false');
  });
  const minEl=document.getElementById('abs-pref-min');
  if(minEl) minEl.value=_absPrefs.min_submit_minutes??5;
  const idleEl=document.getElementById('abs-pref-idle');
  if(idleEl) idleEl.value=_absPrefs.auto_submit_idle_minutes??30;
  const dailyEl=document.getElementById('abs-pref-daily');
  if(dailyEl) dailyEl.checked=!!_absPrefs.auto_log_at_time_enabled;
  const hourEl=document.getElementById('abs-pref-hour');
  if(hourEl && _absPrefs.auto_log_at_hour!=null) hourEl.value=String(_absPrefs.auto_log_at_hour);
  const tz=document.getElementById('abs-tz-label');
  if(tz) tz.textContent=_absPrefs.timezone?('TZ: '+_absPrefs.timezone):'';
  const sub=document.getElementById('abs-sub');
  if(sub){
    const bits=[];
    bits.push(mode==='auto'?'auto':'manual');
    if(_absPrefs.auto_log_at_time_enabled) bits.push('daily');
    sub.textContent=bits.join(' · ')+' · minutes → Tadoku';
  }
}
function absSyncSelectionUI(){
  const boxes=[...document.querySelectorAll('#abs-preview-rows input[type=checkbox][data-key]')];
  const all=document.getElementById('abs-select-all');
  if(all){
    if(!boxes.length){ all.checked=false; all.indeterminate=false; }
    else{
      const n=boxes.filter(b=>b.checked).length;
      all.checked=n===boxes.length;
      all.indeterminate=n>0 && n<boxes.length;
    }
  }
  const btn=document.getElementById('abs-submit-btn');
  if(btn){
    const n=_absSelected.size;
    btn.disabled=_absBusy || n===0;
    btn.textContent=n>0?(`Log selected (${n})`):'Log selected';
  }
  const allBtn=document.getElementById('abs-log-all-btn');
  if(allBtn) allBtn.disabled=_absBusy || _absEntries.length===0;
  const hint=document.getElementById('abs-list-hint');
  if(hint){
    const n=_absSelected.size;
    hint.textContent=n? (n+' selected') : '';
  }
  document.querySelectorAll('#abs-preview-rows .abs-row-log,#abs-preview-rows .abs-row-discard').forEach(b=>{
    b.disabled=_absBusy;
  });
}
function absPaintRows(entries){
  _absEntries=entries||[];
  const tb=document.getElementById('abs-preview-rows');
  if(!tb) return;
  const keys=new Set(_absEntries.map(e=>e.key));
  // Keep prior picks if still present; never auto-check on load.
  _absSelected=new Set([..._absSelected].filter(k=>keys.has(k)));
  if(!_absEntries.length){
    tb.innerHTML='<tr class="abs-empty-row"><td colspan="6" class="abs-empty">No pending listening time</td></tr>';
    absSyncSelectionUI();
    return;
  }
  tb.innerHTML=_absEntries.map(e=>{
    const checked=_absSelected.has(e.key)?' checked':'';
    const readyCls=e.auto_ready?' is-auto':(e.meets_min?' is-min':' is-wait');
    const bm=e.bookmark_minutes!=null?`${absFmtHM(e.bookmark_minutes)} in`:'';
    const act=absFmtRel(e.last_activity_at);
    // Keep cover cell always — never remove node (collapses columns).
    const cover=e.cover_url
      ? `<img class="abs-cover" src="${escapeHtml(e.cover_url)}" alt="" loading="lazy" width="40" height="40" onerror="this.classList.add('abs-cover-ph');this.removeAttribute('src')"/>`
      : `<span class="abs-cover abs-cover-ph" aria-hidden="true"></span>`;
    const meta=[e.author, act?('active '+act):'', bm].filter(Boolean).map(escapeHtml).join(' · ');
    return `<tr class="abs-row${readyCls}" data-key="${escapeHtml(e.key)}">
      <td class="abs-td-check"><label class="abs-check"><input type="checkbox" data-key="${escapeHtml(e.key)}"${checked} aria-label="Select ${escapeHtml(e.title||e.key)}"/></label></td>
      <td class="abs-td-cover">${cover}</td>
      <td class="abs-td-main">
        <div class="abs-title">${escapeHtml(e.title||e.key)}</div>
        ${meta?`<div class="abs-meta">${meta}</div>`:''}
      </td>
      <td class="abs-td-bar">${absDurationBar(e)}</td>
      <td class="abs-td-mins" title="Time waiting to log to Tadoku">
        <div class="abs-mins-val">${absFmtHM(e.pending_minutes||0)}</div>
        <div class="abs-mins-k">to log</div>
      </td>
      <td class="abs-td-log"><div class="abs-row-actions"><button type="button" class="secondary abs-row-log" data-log-key="${escapeHtml(e.key)}">Log</button><button type="button" class="secondary abs-row-discard" data-discard-key="${escapeHtml(e.key)}" data-discard-title="${escapeHtml(e.title||e.key)}" title="Discard pending minutes without logging (won't re-credit)">Discard</button></div></td>
    </tr>`;
  }).join('');
  tb.querySelectorAll('input[data-key]').forEach(inp=>{
    inp.addEventListener('change',()=>{
      const k=inp.getAttribute('data-key');
      if(inp.checked) _absSelected.add(k); else _absSelected.delete(k);
      absSyncSelectionUI();
    });
  });
  tb.querySelectorAll('[data-log-key]').forEach(btn=>{
    btn.addEventListener('click',()=>{
      const k=btn.getAttribute('data-log-key');
      if(k) absLogToTadoku({keys:[k]});
    });
  });
  tb.querySelectorAll('[data-discard-key]').forEach(btn=>{
    btn.addEventListener('click',()=>{
      const k=btn.getAttribute('data-discard-key');
      const title=btn.getAttribute('data-discard-title')||k;
      if(k) absDiscardPending(k, btn, title);
    });
  });
  absSyncSelectionUI();
}
async function absDiscardPending(key, btn, title){
  if(_absBusy || !key) return;
  if(!armButtonConfirm(btn, 'Confirm?')) return;
  _absBusy=true;
  absSyncSelectionUI();
  absSetMsg(`Discarding ${title||key}…`);
  try{
    const r=await fetch('/api/abs/discard',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({keys:[key]}),
    });
    const j=await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(j.detail||j.message||r.statusText);
    _absSelected.delete(key);
    const p=j.preview;
    if(p && typeof p==='object'){
      const entries=p.entries||[];
      const total=Number(p.total_pending_minutes||0);
      _lastAbsDigest=JSON.stringify({total:p.total_pending_minutes,entries});
      if(p.prefs) absPaintPrefs(p.prefs);
      absSetCount(total);
      absPaintRows(entries);
      absPaintTimeline({...p, entries});
    }else{
      await loadAbsPanel({preserveMsg:true});
    }
    const label=title?`Discarded pending minutes for ${title}`:(j.message||'Discarded pending minutes');
    absSetMsg(label,'ok');
  }catch(e){
    absSetMsg(e.message||String(e),'bad');
  }finally{
    _absBusy=false;
    absSyncSelectionUI();
  }
}
let _lastAbsDigest='';
async function loadAbsPanel(opts){
  const fold=document.getElementById('abs-fold');
  if(!fold) return;
  const fromUser=!!(opts&&opts.fromUser);
  const bg=!!(opts&&opts.background);
  const preserveMsg=!!(opts&&opts.preserveMsg);
  if(bg && queueInteractionActive(fold)) return;
  try{
    const stRes=await fetch('/api/abs/status',{cache:'no-store'});
    let st=null; try{ st=await stRes.json(); }catch(e){}
    if(!stRes.ok || !st || typeof st!=='object'){
      throw new Error((st && (st.detail || st.message)) ? String(st.detail || st.message) : ('HTTP '+stRes.status));
    }
    if(bg && queueInteractionActive(fold)) return;
    absPaintPrefs(st.prefs||{});
    if(!st.enabled){
      absSetBanner('Audiobookshelf disabled in settings.yaml','warn');
      absSetCount(0);
      ['abs-timeline','abs-actions','abs-table-wrap'].forEach(id=>{ const el=document.getElementById(id); if(el) el.hidden=true; });
      return;
    }
    if(!st.configured){
      absSetBanner('Set <code>audiobookshelf.base_url</code> + <code>AUDIOBOOKSHELF_TOKEN</code> in .env','warn');
      absSetCount(0);
      return;
    }
    const pRes=await fetch('/api/abs/preview?refresh=true',{cache:'no-store'});
    let p=null; try{ p=await pRes.json(); }catch(e){}
    if(!pRes.ok || !p || typeof p!=='object'){
      throw new Error((p && (p.detail || p.message)) ? String(p.detail || p.message) : ('HTTP '+pRes.status));
    }
    // Re-check after async fetch so an armed Discard confirmation or active input is never wiped mid-fetch.
    if(bg && queueInteractionActive(fold)) return;
    const digest=JSON.stringify({total:p.total_pending_minutes,entries:p.entries});
    if(bg && digest===_lastAbsDigest) return;
    _lastAbsDigest=digest;
    absPaintPrefs(p.prefs||st.prefs||{});
    const entries=p.entries||[];
    const total=Number(p.total_pending_minutes||0);
    absSetCount(total);
    absPaintRows(entries);
    absPaintTimeline({...p, entries, last_logged_at:p.last_logged_at||st.last_logged_at, server_now:p.server_now||st.server_now});
    const actions=document.getElementById('abs-actions');
    const table=document.getElementById('abs-table-wrap');
    if(actions) actions.hidden=false;
    if(table) table.hidden=false;
    const msg=p.message||(st.bootstrapped?'':'first poll will baseline history');
    absSetBanner(
      st.ok
        ? (`Connected${msg?(' · '+escapeHtml(String(msg))):''}`)
        : escapeHtml(String(st.message||'not ready')),
      st.ok?'ok':'warn'
    );
    if(fromUser) absSetMsg('Refreshed','ok');
  }catch(e){
    absSetBanner('ABS status failed: '+escapeHtml(e.message||String(e)),'bad');
  }
}
async function absLogToTadoku(opts){
  if(_absBusy) return;
  const mode=(opts&&opts.mode)||'selected';
  let body;
  if(mode==='all'){
    body={}; // omit keys → all pending
  }else if(opts&&opts.keys){
    body={keys:opts.keys};
  }else{
    const keys=[..._absSelected];
    if(!keys.length){ absSetMsg('Select at least one entry','warn'); return; }
    body={keys};
  }
  _absBusy=true;
  absSyncSelectionUI();
  absSetMsg(mode==='all'?'Logging all…':'Logging…');
  try{
    const r=await fetch('/api/abs/submit',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body),
    });
    const j=await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(j.detail||j.message||r.statusText);
    absSetMsg(j.message||(`Logged ${j.created_count||0}`),'ok');
    _absSelected=new Set();
    if(typeof loadQueue==='function') loadQueue();
    syncNavInboxBadge();
    await loadAbsPanel();
  }catch(e){
    absSetMsg(e.message||String(e),'bad');
  }finally{
    _absBusy=false;
    absSyncSelectionUI();
  }
}
let _absSaveBusy=false;
async function absSavePrefs(){
  if(_absSaveBusy) return;
  const saveBtn=document.getElementById('abs-auto-save');
  const modeBtn=document.querySelector('#abs-pref-mode [data-mode].on');
  const body={
    log_mode: modeBtn?modeBtn.getAttribute('data-mode'):'manual',
    min_submit_minutes: Number(document.getElementById('abs-pref-min')?.value||5),
    auto_submit_idle_minutes: Number(document.getElementById('abs-pref-idle')?.value||30),
    auto_log_at_time_enabled: !!document.getElementById('abs-pref-daily')?.checked,
    auto_log_at_hour: Number(document.getElementById('abs-pref-hour')?.value||4),
  };
  _absSaveBusy=true;
  setQueueBtnBusy(saveBtn, true, 'Saving…');
  try{
    const r=await fetch('/api/abs/settings',{
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body),
    });
    let j=null; try{ j=await r.json(); }catch(e){}
    if(!r.ok) throw new Error((j && j.detail) || r.statusText || ('HTTP '+r.status));
    absPaintPrefs(j);
    absSetMsg('Auto logging saved','ok');
  }catch(e){
    absSetMsg(e.message||String(e),'bad');
  }finally{
    _absSaveBusy=false;
    setQueueBtnBusy(saveBtn, false);
  }
}
function bindAbsPanel(){
  if(!document.getElementById('abs-fold')) return;
  document.getElementById('abs-refresh-btn')?.addEventListener('click',()=>loadAbsPanel({fromUser:true}));
  document.getElementById('abs-submit-btn')?.addEventListener('click',()=>absLogToTadoku({mode:'selected'}));
  document.getElementById('abs-log-all-btn')?.addEventListener('click',()=>absLogToTadoku({mode:'all'}));
  document.getElementById('abs-auto-save')?.addEventListener('click',()=>absSavePrefs());
  document.getElementById('abs-select-all')?.addEventListener('change',(ev)=>{
    const on=!!ev.target.checked;
    _absSelected=on?new Set(_absEntries.map(e=>e.key)):new Set();
    document.querySelectorAll('#abs-preview-rows input[data-key]').forEach(b=>{ b.checked=on; });
    absSyncSelectionUI();
  });
  document.getElementById('abs-pref-mode')?.addEventListener('click',(ev)=>{
    const btn=ev.target.closest('[data-mode]');
    if(!btn) return;
    document.querySelectorAll('#abs-pref-mode [data-mode]').forEach(b=>{
      const on=b===btn;
      b.classList.toggle('on', on);
      if(typeof b.setAttribute==='function') b.setAttribute('aria-pressed', on?'true':'false');
    });
  });
  absPaintPrefs(_absPrefs);
  loadAbsPanel();
}

/* Persist fold open/closed across refresh */
function bindFoldOpenPref(id, key){
  /* only <details> — page-mode #queue-fold is a <section> */
  const fold=document.getElementById(id);
  if(!fold || fold.tagName !== 'DETAILS') return;
  try{
    const pref=localStorage.getItem(key);
    if(pref==='0') fold.open=false;
    else if(pref==='1') fold.open=true;
  }catch(e){ /* ignore */ }
  fold.addEventListener('toggle',()=>{
    try{ localStorage.setItem(key, fold.open?'1':'0'); }catch(e){}
  });
}
bindFoldOpenPref('queue-fold', 'immersion.queue.open');
bindFoldOpenPref('recent-logs-fold', 'immersion.recentLogs.open');
bindFoldOpenPref('gsm-fold', 'immersion.gsm.open');
bindFoldOpenPref('abs-fold', 'immersion.abs.open');
bindFoldOpenPref('reading-fold', 'immersion.reading.open');
bindQueueKeyboardTriage();
"""
