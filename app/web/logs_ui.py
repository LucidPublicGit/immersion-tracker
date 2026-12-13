"""Logs browser UI — sortable/filterable editable table."""

from __future__ import annotations

from html import escape

from app.web.title_identity_ui import TITLE_IDENTITY_JS

LOGS_CSS = """
.page-logs .mast { margin-bottom: 0.55rem; }
.series-filter-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.85rem;
  margin: 0 0 0.65rem;
  padding: 0.55rem 0.75rem;
  border: 1px solid rgba(56, 189, 248, 0.35);
  border-radius: var(--radius-inner);
  background: var(--blue-bg);
  font-size: 0.88rem;
  font-weight: 600;
}
.series-filter-banner[hidden] { display: none; }
.series-filter-banner code {
  font-family: var(--mono);
  font-size: 0.82rem;
  font-weight: 700;
}
.series-filter-banner button {
  appearance: none;
  font: inherit;
  font-size: 0.78rem;
  font-weight: 700;
  padding: 0.3rem 0.55rem;
  border: 1px solid var(--line-strong);
  background: var(--panel);
  cursor: pointer;
  border-radius: var(--radius-inner);
}
/* Content filter tabs */
.logs-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0;
  margin: 0 0 0.75rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}
.logs-tabs[role="tablist"] { scrollbar-width: thin; }
.logs-tab {
  appearance: none;
  border: none;
  border-right: 1px solid var(--line);
  border-radius: 0;
  background: transparent;
  color: var(--ink-soft);
  font-family: inherit;
  font-size: 0.82rem;
  font-weight: 700;
  letter-spacing: 0.01em;
  padding: 0.55rem 0.85rem;
  margin: 0;
  cursor: pointer;
  white-space: nowrap;
  box-shadow: none;
}
.logs-tab:hover {
  background: var(--paper);
  color: var(--ink);
  text-decoration: none;
}
.logs-tab:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
  z-index: 1;
}
.logs-tab.active {
  background: var(--panel);
  color: var(--ink);
  box-shadow: inset 0 -3px 0 var(--accent);
}
.logs-tab .tab-count {
  font-family: var(--mono);
  font-size: 0.68rem;
  font-weight: 600;
  color: var(--faint);
  margin-left: 0.3rem;
}
.logs-tab.active .tab-count { color: var(--muted); }
.logs-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 0.55rem 0.85rem;
  margin-bottom: 0.75rem;
  padding: 0.75rem 0.85rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
}
.logs-toolbar .field { min-width: 7rem; flex: 1 1 8rem; }
.logs-toolbar .field.grow { flex: 2 1 14rem; }
.logs-toolbar .field.hidden-by-tab { display: none; }
.logs-toolbar label {
  margin-top: 0;
  margin-bottom: 0.2rem;
}
.logs-toolbar input, .logs-toolbar select {
  font-size: 0.86rem;
  padding: 0.4rem 0.5rem;
}
.logs-toolbar .actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  align-items: center;
  margin-left: auto;
}
.logs-meta {
  font-family: var(--mono);
  font-size: 0.78rem;
  color: var(--muted);
  margin: 0 0 0.55rem;
}
.logs-table-wrap {
  overflow: auto;
  max-height: min(72dvh, 760px);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background:
    linear-gradient(to right, var(--panel) 25%, rgba(20, 26, 38, 0)) left center / 24px 100% no-repeat local,
    linear-gradient(to left, var(--panel) 25%, rgba(20, 26, 38, 0)) right center / 24px 100% no-repeat local,
    radial-gradient(farthest-side at 0 50%, rgba(0, 0, 0, 0.45), transparent) left center / 14px 100% no-repeat scroll,
    radial-gradient(farthest-side at 100% 50%, rgba(0, 0, 0, 0.45), transparent) right center / 14px 100% no-repeat scroll,
    var(--panel);
}
table.logs-table {
  width: 100%;
  min-width: 0;
  border-collapse: collapse;
  font-size: 0.84rem;
}
table.logs-table th, table.logs-table td {
  border-bottom: 1px solid var(--line);
  padding: 0.42rem 0.5rem;
  text-align: left;
  vertical-align: middle;
}
table.logs-table th {
  position: sticky;
  top: 0;
  z-index: 2;
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  font-weight: 700;
  background: var(--panel-2);
  border-bottom: 1px solid var(--line-strong);
  white-space: nowrap;
  user-select: none;
}
table.logs-table th[data-sort] {
  cursor: pointer;
}
table.logs-table th[data-sort]:hover { color: var(--ink); }
table.logs-table th.sorted { color: var(--accent); }
table.logs-table th .sort-ind {
  font-family: var(--mono);
  font-size: 0.65rem;
  opacity: 0.7;
  margin-left: 0.2rem;
}
table.logs-table tr:hover td { background: var(--paper-2); }
table.logs-table tr.editing td { background: var(--amber-bg); }
table.logs-table .col-id { font-family: var(--mono); color: var(--faint); width: 3rem; }
table.logs-table .col-amt { font-family: var(--mono); white-space: nowrap; }
table.logs-table .col-score { font-family: var(--mono); font-size: 0.8rem; }
table.logs-table .col-title { min-width: 10rem; max-width: 22rem; overflow-wrap: anywhere; }
table.logs-table .col-actions { white-space: nowrap; }
table.logs-table .col-actions button {
  margin: 0.08rem 0.1rem;
  padding: 0.28rem 0.48rem;
  font-size: 0.75rem;
}
table.logs-table td input,
table.logs-table td select {
  width: 100%;
  min-width: 0;
  font-size: 0.82rem;
  padding: 0.28rem 0.35rem;
}
table.logs-table td input.cell-num { max-width: 5rem; font-family: var(--mono); }
table.logs-table td input.cell-se { max-width: 3.2rem; font-family: var(--mono); }
.badge-status {
  display: inline-block;
  font-family: var(--mono);
  font-size: 0.72rem;
  padding: 0.14rem 0.45rem;
  border: 1px solid var(--line-strong);
  background: var(--panel-2);
  border-radius: 5px;
}
.badge-status.pending { background: var(--amber-bg); border-color: rgba(251, 191, 36, 0.35); color: var(--amber); }
.badge-status.ready { background: var(--blue-bg); border-color: rgba(56, 189, 248, 0.35); color: var(--blue); }
.badge-status.pushed { background: var(--green-bg); border-color: rgba(52, 211, 153, 0.35); color: var(--green); }
.badge-status.failed { background: var(--red-bg); border-color: rgba(251, 113, 133, 0.35); color: var(--red); }
.badge-status.skipped, .badge-status.n\\/a { color: var(--faint); }
.drawer-overlay {
  position: fixed;
  inset: 0;
  background: rgba(6, 9, 15, 0.72);
  backdrop-filter: blur(2px);
  z-index: 95;
  display: none;
  align-items: stretch;
  justify-content: flex-end;
}
.drawer-overlay.open { display: flex; }
.edit-drawer {
  width: min(440px, 100vw);
  max-height: 100dvh;
  background: var(--panel);
  border-left: 1px solid var(--line-strong);
  box-shadow: -12px 0 36px rgba(0, 0, 0, 0.45);
  padding: calc(1rem + env(safe-area-inset-top, 0px)) 1.15rem calc(1.6rem + env(safe-area-inset-bottom, 0px));
  overflow-y: auto;
  overscroll-behavior: contain;
}
.edit-drawer .drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.25rem;
}
.edit-drawer h2 {
  margin: 0;
  font-size: 1.05rem;
  font-family: var(--display);
}
.edit-drawer .drawer-close {
  min-width: var(--hit);
  min-height: var(--hit);
  padding: 0;
  font-size: 1.2rem;
  line-height: 1;
}
.edit-drawer .drawer-sub {
  font-size: 0.78rem;
  color: var(--muted);
  font-family: var(--mono);
  margin: 0 0 0.75rem;
}
.edit-drawer .drawer-msg {
  margin: 0.65rem 0 0;
  border-radius: var(--radius-inner);
}
.edit-drawer .drawer-msg:empty { display: none; }
.edit-drawer .drawer-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  margin-top: 1rem;
  padding-top: 0.75rem;
  border-top: 1px solid var(--line);
}
.edit-drawer button.danger { margin-left: auto; }
@media (max-width: 768px) {
  .logs-toolbar .actions { width: 100%; margin-left: 0; }
  .logs-toolbar .actions button { flex: 1 1 auto; }
  .logs-table-wrap { max-height: none; overflow: visible; border: 0; background: transparent; }
  table.logs-table thead { display: none; }
  table.logs-table,
  table.logs-table tbody { display: block; width: 100%; }
  table.logs-table tr {
    display: block;
    margin: 0 0 0.65rem;
    padding: 0.75rem 0.85rem;
    border: 1px solid var(--line-strong);
    border-radius: var(--radius);
    background: var(--panel);
  }
  table.logs-table td {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.2rem 0.65rem;
    border: 0;
    padding: 0.16rem 0;
    width: 100%;
    max-width: none;
  }
  table.logs-table td.col-hide-sm,
  table.logs-table td.col-hide-md {
    display: flex !important;
  }
  table.logs-table td[data-label]::before {
    content: attr(data-label);
    font-family: var(--mono);
    font-size: 0.68rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--faint);
    flex-shrink: 0;
  }
  table.logs-table td.col-title {
    display: block;
    min-width: 0;
    max-width: none;
    font-weight: 700;
    margin: 0.2rem 0 0.35rem;
  }
  table.logs-table td.col-title::before { display: none; }
  table.logs-table td.col-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin-top: 0.55rem;
    padding-top: 0.5rem;
    border-top: 1px dashed var(--line);
    white-space: normal;
  }
  table.logs-table td.col-actions::before { display: none; }
  table.logs-table .col-actions > button {
    flex: 1 1 42%;
    margin: 0;
    padding: 0.5rem 0.75rem;
    font-size: 0.86rem;
  }
}
@media (max-width: 768px), (pointer: coarse) {
  .logs-toolbar input,
  .logs-toolbar select,
  .edit-drawer input,
  .edit-drawer select,
  .edit-drawer textarea {
    font-size: 16px;
    min-height: var(--hit);
  }
  .logs-table .col-actions button,
  .logs-tab,
  .series-filter-banner button {
    min-height: var(--hit);
  }
}
"""

LOGS_JS = TITLE_IDENTITY_JS + r"""
const CONTENT_TYPES = ['anime','show','movie','youtube','book','audiobook','manga','visual_novel','game','podcast','study'];
const ACTIVITIES = ['listening','reading','writing','speaking','study'];
const UNITS = ['minutes','minutes_high_density','pages','two_column_pages','comic_pages','characters','sentences'];
const TADOKU_MODES = ['auto','pending','never'];
const TADOKU_STATUSES = ['pending','ready','pushed','failed','skipped','n/a'];
const SOURCES = ['manual','youtube','plex','jellyfin','tautulli','gsm','mokuro','hoshi','audiobookshelf','abs','asbplayer','anki','steam','tadoku','sheet','other'];

/* Top filter tabs — Recent is default */
const LOG_TABS = [
  { id: 'recent', label: 'Recent' },
  { id: 'all', label: 'All' },
];
const RECENT_LIMIT = 50;

const state = {
  rows: [],
  sortKey: 'timestamp',
  sortDir: 'desc',
  tab: 'recent',
  filter: { q: '', status: '', content_type: '', source: '', series_key: '' },
  limit: 200,
  editingId: null,
};

function currentTab(){
  return LOG_TABS.find(t => t.id === state.tab) || LOG_TABS[0];
}
function paintTabs(){
  const host = document.getElementById('logs-tabs');
  if(!host) return;
  host.querySelectorAll('.logs-tab').forEach(btn => {
    const on = btn.dataset.tab === state.tab;
    btn.classList.toggle('active', on);
    btn.setAttribute('aria-selected', on ? 'true' : 'false');
    btn.tabIndex = on ? 0 : -1;
  });
}
function setTab(tabId){
  if(!LOG_TABS.some(t => t.id === tabId)) return;
  state.tab = tabId;
  // Recent always newest-first
  if(tabId === 'recent'){
    state.sortKey = 'timestamp';
    state.sortDir = 'desc';
  }
  paintTabs();
  loadLogs();
}
function bindTabs(){
  const host = document.getElementById('logs-tabs');
  if(!host || host._bound) return;
  host._bound = true;
  host.addEventListener('click', (ev) => {
    const btn = ev.target.closest('.logs-tab');
    if(!btn || !host.contains(btn)) return;
    setTab(btn.dataset.tab);
  });
  host.addEventListener('keydown', (ev) => {
    const tabs = [...host.querySelectorAll('.logs-tab')];
    const i = tabs.findIndex(t => t.dataset.tab === state.tab);
    if(ev.key === 'ArrowRight' && i >= 0 && i < tabs.length - 1){
      ev.preventDefault(); setTab(tabs[i+1].dataset.tab); tabs[i+1].focus();
    } else if(ev.key === 'ArrowLeft' && i > 0){
      ev.preventDefault(); setTab(tabs[i-1].dataset.tab); tabs[i-1].focus();
    } else if(ev.key === 'Home'){
      ev.preventDefault(); setTab(tabs[0].dataset.tab); tabs[0].focus();
    } else if(ev.key === 'End'){
      ev.preventDefault(); setTab(tabs[tabs.length-1].dataset.tab); tabs[tabs.length-1].focus();
    }
  });
}

function mokuroPagesHtml(e){
  const src=(e.source||'').toLowerCase();
  const notes=String(e.notes||'');
  const m=notes.match(/pages\s+(\d+)\s*→\s*(\d+)\s*\(\+(\d+)\)/i);
  const totalM=notes.match(/(?:^|[;\s])total=(\d+)/i);
  if(src!=='mokuro' && !(src==='fushi' && (m||totalM))) return `${e.amount} <span class="muted">${escapeHtml(e.unit||'')}</span>`;
  const done=/\bcompleted\b/i.test(notes);
  const current=Math.max(0,Number(e.amount)||0);
  const already=src==='mokuro'?Math.max(0,Number(e.mokuro_logged_pages)||0):(m?Math.max(0,Number(m[1])):0);
  const end=m?Number(m[2]):0;
  const total=totalM?Number(totalM[1]):(done?end:0);
  const ok=done||(total>0 && (end>=total || already+current>=total));
  const check=ok?' <span class="mokuro-ok" aria-label="complete">✓</span>':'';
  const amountLabel=e.tadoku_status==='pushed'?'Pages submitted by this log':'Pages to submit with this log';
  return `<span class="mokuro-pages" aria-label="${already} pages already submitted by other logs, ${current} pages in this log, ${total||'unknown'} volume pages${ok?', complete':''}"><span class="mokuro-logged" title="Pages already submitted by other logs for this volume">${already}</span> + <span class="mokuro-current" title="${amountLabel}">${current}</span> / <span class="mokuro-total${ok?' done':''}" title="Volume pages${ok?' — complete':''}">${total||'?'}${check}</span></span>`;
}
function escapeHtml(s){
  return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function setMsg(t, kind){
  const el = document.getElementById('logs-msg');
  if(!el) return;
  el.textContent = t || '';
  el.className = 'form-msg' + (kind ? ' ' + kind : '');
}
function epLabel(e){
  const ct=(e.content_type||'').toLowerCase();
  const s=e.season, ep=e.episode;
  // Movies are single works — never S00E00 (Plex often sends 0/0).
  if(ct==='movie'||ct==='film') return '';
  if((ct==='manga'||ct==='book'||ct==='comic') && ep!=null && (s==null||s===''))
    return `Vol ${ep}`;
  const sn=(s===''||s==null)?null:Number(s);
  const en=(ep===''||ep==null)?null:Number(ep);
  if(sn===0 && en===0) return '';
  if(sn!=null && !Number.isNaN(sn) && en!=null && !Number.isNaN(en))
    return `S${String(sn).padStart(2,'0')}E${String(en).padStart(2,'0')}`;
  if(sn!=null && !Number.isNaN(sn) && sn!==0) return `S${String(sn).padStart(2,'0')}`;
  if(en!=null && !Number.isNaN(en) && en!==0) return `E${String(en).padStart(2,'0')}`;
  return '';
}
function fmtWhen(ts){
  if(!ts) return '—';
  return String(ts).slice(0,19).replace('T',' ');
}
function statusBadge(st){
  const s = (st||'').toLowerCase();
  return `<span class="badge-status ${escapeHtml(s)}">${escapeHtml(st||'—')}</span>`;
}
function cmp(a, b, key){
  let va = a[key], vb = b[key];
  if(key === 'timestamp' || key === 'updated_at'){
    va = va || ''; vb = vb || '';
    return va < vb ? -1 : va > vb ? 1 : 0;
  }
  if(key === 'amount' || key === 'tadoku_score_estimate' || key === 'id' || key === 'season' || key === 'episode'){
    const na = Number(va), nb = Number(vb);
    if(!isNaN(na) && !isNaN(nb)) return na - nb;
  }
  if(key === 'ep'){
    const as = a.season==null?9999:a.season, bs = b.season==null?9999:b.season;
    if(as!==bs) return as-bs;
    const ae = a.episode==null?9999:a.episode, be = b.episode==null?9999:b.episode;
    return ae-be;
  }
  va = (va==null?'':String(va)).toLowerCase();
  vb = (vb==null?'':String(vb)).toLowerCase();
  return va.localeCompare(vb);
}
function sortedRows(){
  const rows = state.rows.slice();
  const dir = state.sortDir === 'asc' ? 1 : -1;
  rows.sort((a,b)=>{
    const c = cmp(a,b,state.sortKey);
    return c === 0 ? (a.id - b.id) : c * dir;
  });
  return rows;
}
function paintSortHeaders(){
  document.querySelectorAll('table.logs-table th[data-sort]').forEach(th=>{
    const k = th.getAttribute('data-sort');
    const on = k === state.sortKey;
    th.classList.toggle('sorted', on);
    th.setAttribute('aria-sort', on ? (state.sortDir === 'asc' ? 'ascending' : 'descending') : 'none');
    const target = th.querySelector('.th-sort-btn') || th;
    let ind = target.querySelector('.sort-ind');
    if(!ind){
      ind = document.createElement('span');
      ind.className = 'sort-ind';
      ind.setAttribute('aria-hidden', 'true');
      target.appendChild(ind);
    }
    ind.textContent = on ? (state.sortDir === 'asc' ? '▲' : '▼') : '';
  });
}
function renderTable(){
  const tb = document.getElementById('logs-tbody');
  const meta = document.getElementById('logs-meta');
  if(!tb) return;
  const rows = sortedRows();
  const tab = currentTab();
  if(meta){
    const tabLabel = tab.label || state.tab;
    meta.textContent = rows.length
      ? `${tabLabel} · ${rows.length} log(s) · click headers to sort · Edit opens full form`
      : `No logs in ${tabLabel}. Try another type or clear search.`;
  }
  paintSortHeaders();
  if(!rows.length){
    tb.innerHTML = `<tr><td colspan="12" class="empty-q" style="border:0">Nothing here. Adjust filters or use + Quick Log above.</td></tr>`;
    return;
  }
  tb.innerHTML = rows.map(e=>{
    const tt = e.title || e.tadoku_title || '';
    const ep = epLabel(e);
    const tip = e.tadoku_title && e.tadoku_title!==tt ? e.tadoku_title : tt;
    return `<tr data-id="${e.id}">
      <td class="col-id col-hide-md" data-label="ID">#${e.id}</td>
      <td class="mono" data-label="When">${escapeHtml(fmtWhen(e.timestamp))}</td>
      <td data-label="Type">${escapeHtml(e.content_type||'')}</td>
      <td class="col-title" title="${escapeHtml(tip)}">${escapeHtml(tt)}${e.title_identity?`<div class="muted">Saved work: <a href="${escapeHtml(e.title_identity.url)}" target="_blank" rel="noopener">${escapeHtml(e.title_identity.title)}</a> · exact title for future exports</div>`:''}</td>
      <td class="ep" data-label="Pos">${escapeHtml(ep||'—')}</td>
      <td class="col-amt" data-label="Amount">${mokuroPagesHtml(e)}</td>
      <td class="col-hide-sm" data-label="Activity">${escapeHtml(e.activity||'')}</td>
      <td class="col-hide-sm" data-label="Source">${escapeHtml(e.source||'')}</td>
      <td data-label="Status">${statusBadge(e.tadoku_status)}</td>
      <td class="muted col-hide-md" data-label="Mode">${escapeHtml(e.tadoku_mode||'')}</td>
      <td class="col-score col-hide-md" data-label="Score">${e.tadoku_score_estimate!=null?Number(e.tadoku_score_estimate).toFixed(2):'—'}</td>
      <td class="col-actions">
        <button type="button" class="secondary" onclick="openEdit(${e.id})">Edit</button>
        ${titleIdentityActionsHtml(e)}
        <button type="button" class="danger log-del-btn" data-log-id="${e.id}"
          onclick="armOrDeleteLogRow(this)" title="Delete this log">Delete</button>
      </td>
    </tr>`;
  }).join('');
}
/** First click → Confirm?; second click deletes. */
function armOrDeleteLogRow(btn){
  if(!btn) return;
  const id=Number(btn.dataset.logId||btn.getAttribute('data-log-id'));
  if(!id) return;
  if(btn.dataset.armed==='1'){
    deleteLogRow(id, btn);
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
async function deleteLogRow(id, btn){
  if(btn){ btn.disabled=true; btn.textContent='…'; }
  setMsg('Deleting #'+id+'…');
  try{
    const r=await fetch('/api/logs/'+id,{method:'DELETE'});
    if(!r.ok){
      setMsg('Delete failed', 'err');
      if(btn){ btn.disabled=false; btn.dataset.armed=''; btn.classList.remove('is-armed'); btn.textContent='Delete'; }
      return;
    }
    setMsg('Deleted #'+id, 'ok');
    if(state.editingId===id) closeEdit();
    await loadLogs();
  }catch(e){
    setMsg('Delete failed (network)', 'err');
    if(btn){ btn.disabled=false; btn.dataset.armed=''; btn.classList.remove('is-armed'); btn.textContent='Delete'; }
  }
}
function toggleSort(key){
  if(state.sortKey === key){
    state.sortDir = state.sortDir === 'asc' ? 'desc' : 'asc';
  } else {
    state.sortKey = key;
    state.sortDir = (key === 'timestamp' || key === 'id' || key === 'amount') ? 'desc' : 'asc';
  }
  renderTable();
}
function bindSortHeaders(){
  document.querySelectorAll('table.logs-table th[data-sort]').forEach(th=>{
    const key = th.getAttribute('data-sort');
    th.setAttribute('aria-sort', 'none');
    if(!th.querySelector('.th-sort-btn')){
      const label = th.textContent.trim();
      th.textContent = '';
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'th-sort-btn';
      btn.textContent = label;
      btn.addEventListener('click', ()=> toggleSort(key));
      th.appendChild(btn);
    }
  });
}
function readFilters(){
  state.filter.q = (document.getElementById('f-q')?.value || '').trim();
  state.filter.status = document.getElementById('f-status')?.value || '';
  state.filter.source = document.getElementById('f-source')?.value || '';
  // Type from toolbar select (independent of Recent/All scope)
  state.filter.content_type = document.getElementById('f-type')?.value || '';
  // series_key is sticky from URL/Progress deep-link until cleared (not in toolbar form)
  const limEl = document.getElementById('f-limit');
  if(state.tab === 'recent' && !state.filter.series_key){
    state.limit = RECENT_LIMIT;
  } else {
    const lim = parseInt(limEl?.value || '200', 10);
    state.limit = isNaN(lim) ? 200 : Math.min(500, Math.max(20, lim));
  }
  // Hide limit control on Recent (fixed window) unless series deep-link forces All
  const limField = document.getElementById('f-limit-wrap');
  if(limField) limField.classList.toggle('hidden-by-tab', state.tab === 'recent' && !state.filter.series_key);
  paintSeriesBanner();
}
function paintSeriesBanner(){
  const ban = document.getElementById('series-filter-banner');
  if(!ban) return;
  const sk = (state.filter.series_key || '').trim();
  if(!sk){
    ban.hidden = true;
    ban.innerHTML = '';
    return;
  }
  ban.hidden = false;
  ban.innerHTML =
    `<span>Series filter: <code class="mono">${escapeHtml(sk)}</code></span>` +
    `<button type="button" class="secondary" id="btn-clear-series">Clear series</button>`;
  document.getElementById('btn-clear-series')?.addEventListener('click', clearSeriesFilter);
}
function clearSeriesFilter(){
  state.filter.series_key = '';
  try{
    const u = new URL(window.location.href);
    u.searchParams.delete('series_key');
    history.replaceState(null, '', u.pathname + u.search + u.hash);
  }catch(e){}
  paintSeriesBanner();
  loadLogs();
}
function applyUrlParams(){
  try{
    const u = new URL(window.location.href);
    const sk = (u.searchParams.get('series_key') || '').trim();
    const q = (u.searchParams.get('q') || '').trim();
    if(sk){
      state.filter.series_key = sk;
      // Deep-link from Progress: show full series history, not Recent window
      state.tab = 'all';
      const limEl = document.getElementById('f-limit');
      if(limEl && (!limEl.value || Number(limEl.value) < 200)) limEl.value = '200';
    }
    if(q){
      state.filter.q = q;
      const fq = document.getElementById('f-q');
      if(fq) fq.value = q;
    }
    const ct = (u.searchParams.get('content_type') || '').trim();
    if(ct){
      const ft = document.getElementById('f-type');
      if(ft){ ft.value = ct; state.filter.content_type = ct; }
    }
  }catch(e){}
}
function syncLogsUrl(){
  try{
    const u = new URL(window.location.href);
    if(state.filter.series_key) u.searchParams.set('series_key', state.filter.series_key);
    else u.searchParams.delete('series_key');
    if(state.filter.q) u.searchParams.set('q', state.filter.q);
    else u.searchParams.delete('q');
    history.replaceState(null, '', u.pathname + u.search + u.hash);
  }catch(e){}
}
async function loadLogs(){
  readFilters();
  paintTabs();
  syncLogsUrl();
  const params = new URLSearchParams();
  params.set('limit', String(state.limit));
  if(state.filter.q) params.set('q', state.filter.q);
  if(state.filter.status) params.set('tadoku_status', state.filter.status);
  if(state.filter.content_type) params.set('content_type', state.filter.content_type);
  if(state.filter.source) params.set('source', state.filter.source);
  if(state.filter.series_key) params.set('series_key', state.filter.series_key);
  setMsg('Loading…');
  try{
    const r = await fetch('/api/logs?' + params.toString());
    if(!r.ok) throw new Error('HTTP ' + r.status);
    const data = await r.json();
    state.rows = Array.isArray(data) ? data : [];
    renderTable();
    const tab = currentTab();
    const sk = state.filter.series_key
      ? ` · series ${state.filter.series_key}`
      : '';
    setMsg(`${tab.label}: ${state.rows.length} log(s)${sk}`, 'ok');
  }catch(e){
    state.rows = [];
    renderTable();
    setMsg('Failed to load logs', 'err');
  }
}
function optionsHtml(list, selected, {blankLabel}={}){
  let html = '';
  if(blankLabel != null){
    html += `<option value="">${escapeHtml(blankLabel)}</option>`;
  }
  const items = list.slice();
  if(selected && !items.includes(selected)){
    items.unshift(selected);
  }
  for(const v of items){
    html += `<option value="${escapeHtml(v)}"${v===selected?' selected':''}>${escapeHtml(v)}</option>`;
  }
  return html;
}
function findRow(id){
  return state.rows.find(r => r.id === id);
}
let _drawerReturnFocus = null;
function setDrawerMsg(t, kind){
  const el = document.getElementById('edit-drawer-msg');
  if(!el) return;
  el.textContent = t || '';
  el.className = 'form-msg drawer-msg' + (kind ? ' ' + kind : '');
}
function setBackgroundInert(on){
  for(const sel of ['main#main', 'header.topbar', '#fab-log']){
    const el = document.querySelector(sel);
    if(el) el.inert = !!on;
  }
  document.body.style.overflow = on ? 'hidden' : '';
}
function openEdit(id){
  const e = findRow(id);
  if(!e){ setMsg('Log not in current list — reload', 'err'); return; }
  _drawerReturnFocus = document.activeElement;
  state.editingId = id;
  const overlay = document.getElementById('edit-overlay');
  const body = document.getElementById('edit-body');
  if(!overlay || !body) return;
  const ts = e.timestamp ? String(e.timestamp).slice(0,16) : '';
  body.innerHTML = `
    <div class="drawer-head">
      <h2>Edit log #${e.id}</h2>
      <button type="button" class="secondary drawer-close" onclick="closeEdit()" aria-label="Close">×</button>
    </div>
    <p class="drawer-sub">Changes save to SQLite and mark Google Sheets for sync.</p>
    <label for="ed-title">Title</label>
    <input id="ed-title" value="${escapeHtml(e.title||'')}"/>
    <div class="row">
      <div>
        <label for="ed-type">Content type</label>
        <select id="ed-type">${optionsHtml(CONTENT_TYPES, e.content_type)}</select>
      </div>
      <div>
        <label for="ed-source">Source</label>
        <select id="ed-source">${optionsHtml(SOURCES, e.source)}</select>
      </div>
    </div>
    <div class="row">
      <div>
        <label for="ed-season">Season</label>
        <input id="ed-season" class="cell-se" type="number" step="1" value="${e.season!=null?e.season:''}" placeholder="—"/>
      </div>
      <div>
        <label for="ed-episode">Episode</label>
        <input id="ed-episode" class="cell-se" type="number" step="1" value="${e.episode!=null?e.episode:''}" placeholder="—"/>
      </div>
    </div>
    <div class="row">
      <div>
        <label for="ed-amount">Amount</label>
        <input id="ed-amount" class="cell-num" type="number" step="any" min="0" value="${e.amount}"/>
      </div>
      <div>
        <label for="ed-unit">Unit</label>
        <select id="ed-unit">${optionsHtml(UNITS, e.unit)}</select>
      </div>
    </div>
    <div class="row">
      <div>
        <label for="ed-activity">Activity</label>
        <select id="ed-activity">${optionsHtml(ACTIVITIES, e.activity)}</select>
      </div>
      <div>
        <label for="ed-series">Series key</label>
        <input id="ed-series" value="${escapeHtml(e.series_key||'')}" placeholder="anime:…"/>
      </div>
    </div>
    <div class="row">
      <div>
        <label for="ed-status">Tadoku status</label>
        <select id="ed-status">${optionsHtml(TADOKU_STATUSES, e.tadoku_status)}</select>
      </div>
      <div>
        <label for="ed-mode">Tadoku mode</label>
        <select id="ed-mode">${optionsHtml(TADOKU_MODES, e.tadoku_mode)}</select>
      </div>
    </div>
    <label for="ed-ts">Timestamp (local ISO)</label>
    <input id="ed-ts" type="datetime-local" value="${escapeHtml(ts)}"/>
    <label for="ed-notes">Notes</label>
    <input id="ed-notes" value="${escapeHtml(e.notes||'')}"/>
    <label for="ed-tags">Tags</label>
    <input id="ed-tags" value="${escapeHtml(e.tags||'')}"/>
    <div id="edit-drawer-msg" class="form-msg drawer-msg" role="alert" aria-live="assertive"></div>
    <div class="drawer-actions">
      <button type="button" class="primary process" onclick="saveEdit()">Save</button>
      <button type="button" class="secondary" onclick="closeEdit()">Cancel</button>
      <button type="button" class="danger" id="ed-delete-btn" onclick="deleteEdit(this)">Delete</button>
    </div>`;
  overlay.classList.add('open');
  overlay.setAttribute('aria-hidden', 'false');
  setBackgroundInert(true);
  const firstInput = document.getElementById('ed-title');
  if(firstInput) setTimeout(()=>firstInput.focus(), 20);
}
function closeEdit(){
  state.editingId = null;
  const overlay = document.getElementById('edit-overlay');
  if(overlay){
    overlay.classList.remove('open');
    overlay.setAttribute('aria-hidden', 'true');
  }
  setBackgroundInert(false);
  if(_drawerReturnFocus && typeof _drawerReturnFocus.focus === 'function' && _drawerReturnFocus.isConnected){
    _drawerReturnFocus.focus();
  }
  _drawerReturnFocus = null;
}
function numOrNull(v){
  if(v === '' || v == null) return null;
  const n = Number(v);
  return isNaN(n) ? null : n;
}
async function saveEdit(){
  const id = state.editingId;
  if(!id) return;
  const body = {
    title: document.getElementById('ed-title').value.trim(),
    content_type: document.getElementById('ed-type').value,
    source: document.getElementById('ed-source').value,
    season: numOrNull(document.getElementById('ed-season').value),
    episode: numOrNull(document.getElementById('ed-episode').value),
    amount: Number(document.getElementById('ed-amount').value),
    unit: document.getElementById('ed-unit').value,
    activity: document.getElementById('ed-activity').value,
    series_key: document.getElementById('ed-series').value.trim() || null,
    tadoku_status: document.getElementById('ed-status').value,
    tadoku_mode: document.getElementById('ed-mode').value,
    notes: document.getElementById('ed-notes').value || null,
    tags: document.getElementById('ed-tags').value.trim() || null,
  };
  const tsRaw = document.getElementById('ed-ts').value;
  if(tsRaw){
    // datetime-local → ISO; treat as local then send as-is with seconds
    body.timestamp = tsRaw.length === 16 ? tsRaw + ':00' : tsRaw;
  }
  if(!body.title){ setDrawerMsg('Title required', 'err'); document.getElementById('ed-title')?.focus(); return; }
  if(!(body.amount > 0)){ setDrawerMsg('Amount must be > 0', 'err'); document.getElementById('ed-amount')?.focus(); return; }
  setDrawerMsg(`Saving #${id}…`);
  try{
    const r = await fetch('/api/logs/' + id, {
      method: 'PATCH',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body),
    });
    let j = null;
    try{ j = await r.json(); }catch(e){}
    if(!r.ok){
      setDrawerMsg(j && j.detail ? String(j.detail) : 'Save failed', 'err');
      return;
    }
    setMsg(`Saved #${id} → ${j.tadoku_status} / ${j.tadoku_mode}`, 'ok');
    closeEdit();
    await loadLogs();
  }catch(e){
    setDrawerMsg('Save failed (network)', 'err');
  }
}
async function deleteEdit(btn){
  const id = state.editingId;
  if(!id) return;
  if(btn && btn.dataset.armed !== '1'){
    btn.dataset.armed = '1';
    btn.textContent = 'Confirm delete?';
    btn.classList.add('log-del-btn', 'is-armed');
    setTimeout(()=>{
      if(btn.isConnected && btn.dataset.armed === '1'){
        btn.dataset.armed = '';
        btn.textContent = 'Delete';
        btn.classList.remove('is-armed');
      }
    }, 4500);
    return;
  }
  setDrawerMsg(`Deleting #${id}…`);
  try{
    const r = await fetch('/api/logs/' + id, { method: 'DELETE' });
    if(!r.ok){
      setDrawerMsg('Delete failed', 'err');
      return;
    }
    setMsg(`Deleted #${id}`, 'ok');
    closeEdit();
    await loadLogs();
  }catch(e){
    setDrawerMsg('Delete failed (network)', 'err');
  }
}
function onOverlayClick(ev){
  if(ev.target && ev.target.id === 'edit-overlay') closeEdit();
}
document.addEventListener('keydown', (ev)=>{
  const overlay = document.getElementById('edit-overlay');
  if(!overlay || !overlay.classList.contains('open')) return;
  if(ev.key === 'Escape'){ ev.preventDefault(); closeEdit(); return; }
  if(ev.key === 'Tab'){
    const body = document.getElementById('edit-body');
    const focusables = body ? [...body.querySelectorAll('a,button,input,select,textarea,[tabindex]:not([tabindex="-1"])')].filter(el=>!el.disabled && el.offsetParent !== null) : [];
    if(!focusables.length) return;
    const first = focusables[0], last = focusables[focusables.length - 1];
    if(ev.shiftKey && document.activeElement === first){ ev.preventDefault(); last.focus(); }
    else if(!ev.shiftKey && document.activeElement === last){ ev.preventDefault(); first.focus(); }
  }
});
applyUrlParams();
bindTabs();
paintTabs();
bindSortHeaders();
loadLogs();
"""


def logs_page() -> str:
    from app.web.pages import _shell

    type_opts = "".join(
        f'<option value="{escape(t)}">{escape(t)}</option>'
        for t in (
            "anime",
            "manga",
            "book",
            "audiobook",
            "visual_novel",
            "show",
            "movie",
            "game",
            "youtube",
            "podcast",
            "study",
        )
    )
    source_opts = "".join(
        f'<option value="{escape(s)}">{escape(s)}</option>'
        for s in (
            "manual",
            "youtube",
            "plex",
            "jellyfin",
            "tautulli",
            "gsm",
            "mokuro",
            "hoshi",
            "audiobookshelf",
            "asbplayer",
            "anki",
            "steam",
            "tadoku",
            "sheet",
            "other",
        )
    )
    tab_btns = []
    for tid, label in (("recent", "Recent"), ("all", "All")):
        active = " active" if tid == "recent" else ""
        sel = "true" if tid == "recent" else "false"
        tab_btns.append(
            f'<button type="button" class="logs-tab{active}" role="tab" '
            f'data-tab="{escape(tid)}" aria-selected="{sel}" '
            f'id="tab-{escape(tid)}">{escape(label)}</button>'
        )
    tabs_html = "\n    ".join(tab_btns)

    body = f"""
<main id="main" class="page page-wide page-logs" tabindex="-1">
  <div class="mast">
    <h1>Logs</h1>
    <div class="meta">Browse · sort · edit immersion logs (SQLite → Sheets sync)</div>
  </div>

  <div class="logs-tabs" id="logs-tabs" role="tablist" aria-label="Log scope">
    {tabs_html}
  </div>

  <div class="series-filter-banner" id="series-filter-banner" hidden></div>

  <div class="logs-toolbar" role="search">
    <div class="field grow">
      <label for="f-q">Search</label>
      <input id="f-q" type="search" placeholder="Title, series key, notes…" autocomplete="off"
        onkeydown="if(event.key==='Enter')loadLogs()"/>
    </div>
    <div class="field">
      <label for="f-type">Type</label>
      <select id="f-type" onchange="loadLogs()">
        <option value="">All types</option>
        {type_opts}
      </select>
    </div>
    <div class="field">
      <label for="f-status">Status</label>
      <select id="f-status" onchange="loadLogs()">
        <option value="">All</option>
        <option value="pending">pending</option>
        <option value="ready">ready</option>
        <option value="pushed">pushed</option>
        <option value="failed">failed</option>
        <option value="skipped">skipped</option>
        <option value="n/a">n/a</option>
      </select>
    </div>
    <div class="field">
      <label for="f-source">Source</label>
      <select id="f-source" onchange="loadLogs()">
        <option value="">All</option>
        {source_opts}
      </select>
    </div>
    <div class="field" id="f-limit-wrap" style="flex:0 0 5.5rem">
      <label for="f-limit">Limit</label>
      <select id="f-limit" onchange="loadLogs()">
        <option value="50">50</option>
        <option value="100">100</option>
        <option value="200" selected>200</option>
        <option value="500">500</option>
      </select>
    </div>
    <div class="actions">
      <button type="button" class="secondary" onclick="loadLogs()">Refresh</button>
      <button type="button" class="primary" onclick="window.openQuickLog && window.openQuickLog()">+ Quick Log</button>
    </div>
  </div>

  <p class="logs-meta" id="logs-meta">loading…</p>
  <div id="logs-msg" class="form-msg" role="status" aria-live="polite"></div>

  <div class="logs-table-wrap">
    <table class="logs-table data-table">
      <thead>
        <tr>
          <th data-sort="id" class="col-hide-md">ID</th>
          <th data-sort="timestamp">When</th>
          <th data-sort="content_type">Type</th>
          <th data-sort="title">Title</th>
          <th data-sort="ep">Pos</th>
          <th data-sort="amount">Amount</th>
          <th data-sort="activity" class="col-hide-sm">Activity</th>
          <th data-sort="source" class="col-hide-sm">Source</th>
          <th data-sort="tadoku_status">Status</th>
          <th data-sort="tadoku_mode" class="col-hide-md">Mode</th>
          <th data-sort="tadoku_score_estimate" class="col-hide-md">Score</th>
          <th></th>
        </tr>
      </thead>
      <tbody id="logs-tbody"></tbody>
    </table>
  </div>
</main>

<div class="drawer-overlay" id="edit-overlay" aria-hidden="true" onclick="onOverlayClick(event)">
  <div class="edit-drawer" id="edit-body" role="dialog" aria-modal="true" aria-label="Edit log"></div>
</div>
"""
    body = body + f"<script>\n{LOGS_JS}\n</script>\n"
    return _shell("Logs · Immersion Tracker", body, active="logs", extra_css=LOGS_CSS)
