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
.logs-toolbar .mobile-sort-field { display: none; }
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
table.logs-table th .th-sort-btn {
  appearance: none;
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  width: 100%;
  margin: 0;
  padding: 0.1rem 0.15rem;
  border: 0;
  border-radius: 4px;
  background: transparent;
  box-shadow: none;
  color: inherit;
  font: inherit;
  text-transform: inherit;
  letter-spacing: inherit;
  text-align: left;
  cursor: pointer;
}
table.logs-table th .th-sort-btn:hover {
  color: var(--ink);
  background: transparent;
}
table.logs-table th .th-sort-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
  color: var(--ink);
}
table.logs-table th.sorted,
table.logs-table th.sorted .th-sort-btn {
  color: var(--accent);
}
table.logs-table th .sort-ind {
  font-family: var(--mono);
  font-size: 0.65rem;
  opacity: 0.75;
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
.logs-pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.85rem;
  margin-top: 0.65rem;
  padding: 0.55rem 0.75rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  font-size: 0.82rem;
}
.logs-pagination .page-btns {
  display: flex;
  gap: 0.4rem;
  align-items: center;
}
.logs-pagination .page-info {
  font-family: var(--mono);
  color: var(--muted);
  font-size: 0.8rem;
}
.bulk-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem 0.65rem;
  margin: 0 0 0.65rem;
  padding: 0.6rem 0.8rem;
  border: 1px solid rgba(56, 189, 248, 0.45);
  border-radius: var(--radius);
  background: var(--blue-bg);
  font-size: 0.82rem;
}
.bulk-toolbar[hidden] { display: none; }
.bulk-toolbar .bulk-count {
  font-family: var(--mono);
  font-weight: 700;
  margin-right: 0.25rem;
}
.bulk-toolbar .bulk-group {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}
.bulk-toolbar input,
.bulk-toolbar select {
  font-size: 0.8rem;
  padding: 0.28rem 0.45rem;
  width: auto;
  min-width: 7.5rem;
}
.bulk-toolbar button {
  font-size: 0.78rem;
  padding: 0.3rem 0.55rem;
}
table.logs-table th.col-check,
table.logs-table td.col-check {
  width: 2rem;
  text-align: center;
  padding-left: 0.35rem;
  padding-right: 0.35rem;
}
table.logs-table td.col-check input[type="checkbox"],
table.logs-table th.col-check input[type="checkbox"] {
  width: 1rem;
  height: 1rem;
  cursor: pointer;
}
table.logs-table tr.selected td { background: var(--blue-bg); }
.dup-drawer {
  width: min(640px, 100vw);
  max-height: 100dvh;
  background: var(--panel);
  border-left: 1px solid var(--line-strong);
  box-shadow: -12px 0 36px rgba(0, 0, 0, 0.45);
  padding: calc(1rem + env(safe-area-inset-top, 0px)) 1.15rem calc(1.6rem + env(safe-area-inset-bottom, 0px));
  overflow-y: auto;
  overscroll-behavior: contain;
}
.dup-pair {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel-2);
  padding: 0.7rem 0.8rem;
  margin-bottom: 0.75rem;
}
.dup-pair-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.35rem;
  margin-bottom: 0.5rem;
  font-size: 0.76rem;
  color: var(--muted);
  font-family: var(--mono);
}
.dup-pair-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.55rem;
}
.dup-card {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel);
  padding: 0.55rem 0.65rem;
  font-size: 0.8rem;
}
.dup-card.is-keep { border-color: rgba(52, 211, 153, 0.55); }
.dup-card.is-drop { border-color: rgba(251, 113, 133, 0.45); opacity: 0.9; }
.dup-role {
  display: inline-block;
  font-family: var(--mono);
  font-size: 0.68rem;
  font-weight: 700;
  text-transform: uppercase;
  padding: 0.1rem 0.35rem;
  border-radius: 4px;
  margin-bottom: 0.3rem;
}
.dup-card.is-keep .dup-role { background: var(--green-bg); color: var(--green); }
.dup-card.is-drop .dup-role { background: var(--red-bg); color: var(--red); }
.dup-card .dup-title { font-weight: 700; margin-bottom: 0.2rem; overflow-wrap: anywhere; }
.dup-card .dup-meta { font-family: var(--mono); font-size: 0.72rem; color: var(--muted); line-height: 1.45; }
.dup-pair-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  margin-top: 0.55rem;
  justify-content: flex-end;
}
@media (max-width: 768px) {
  .logs-toolbar .mobile-sort-field { display: block; }
  .dup-pair-grid { grid-template-columns: 1fr; }
  table.logs-table td.col-check { width: auto; justify-content: flex-start; }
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
  total: 0,
  offset: 0,
  sortKey: 'timestamp',
  sortDir: 'desc',
  tab: 'recent',
  filter: {
    q: '',
    status: '',
    content_type: '',
    source: '',
    series_key: '',
    activity: '',
    language: '',
    date: '',
    date_from: '',
    date_to: '',
  },
  limit: 200,
  editingId: null,
  editingOrigTsInput: '',
  editingTsDirty: false,
  selectedIds: new Set(),
  dupPairs: [],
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
  state.offset = 0;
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
function pad2(n){
  return String(n).padStart(2, '0');
}
function parseUtcIso(ts){
  if(!ts) return null;
  let s = String(ts).trim();
  if(!s) return null;
  if(s.includes(' ') && !s.includes('T')) s = s.replace(' ', 'T');
  if(!/(?:Z|[+-]\d{2}:?\d{2})$/i.test(s)) s += 'Z';
  const d = new Date(s);
  return Number.isNaN(d.getTime()) ? null : d;
}
function utcIsoToLocalInput(ts){
  const d = parseUtcIso(ts);
  if(!d) return '';
  return `${d.getFullYear()}-${pad2(d.getMonth()+1)}-${pad2(d.getDate())}T${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
}
function localInputToUtcIso(tsRaw){
  const m = String(tsRaw || '').trim().match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/);
  if(!m) return null;
  const d = new Date(
    Number(m[1]),
    Number(m[2]) - 1,
    Number(m[3]),
    Number(m[4]),
    Number(m[5]),
    Number(m[6] || 0),
    0
  );
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}
function tzOffsetForDate(dateStr){
  const m = String(dateStr || '').trim().match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if(m){
    const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), 12, 0, 0);
    if(!Number.isNaN(d.getTime())) return d.getTimezoneOffset();
  }
  return new Date().getTimezoneOffset();
}
function fmtWhen(ts){
  if(!ts) return '—';
  const d = parseUtcIso(ts);
  if(!d) return String(ts).slice(0,19).replace('T',' ');
  return `${d.getFullYear()}-${pad2(d.getMonth()+1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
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
function syncMobileSort(){
  const mob = document.getElementById('f-sort-mobile');
  if(!mob) return;
  const val = `${state.sortKey}:${state.sortDir}`;
  const hasOpt = [...mob.options].some(o => o.value === val);
  let custom = mob.querySelector('option[data-custom-sort="1"]');
  if(hasOpt){
    if(custom && custom.value !== val) custom.remove();
    mob.value = val;
  } else {
    if(!custom){
      custom = document.createElement('option');
      custom.dataset.customSort = '1';
      mob.appendChild(custom);
    }
    const dirLabel = state.sortDir === 'asc' ? '↑' : '↓';
    custom.value = val;
    custom.textContent = `${state.sortKey} (${dirLabel})`;
    mob.value = val;
  }
}
function paintSortHeaders(){
  document.querySelectorAll('table.logs-table th .th-sort-btn[data-sort]').forEach(btn=>{
    const th = btn.closest('th');
    if(!th) return;
    const k = btn.getAttribute('data-sort');
    const on = k === state.sortKey;
    th.classList.toggle('sorted', on);
    th.setAttribute('aria-sort', on ? (state.sortDir === 'asc' ? 'ascending' : 'descending') : 'none');
    let ind = btn.querySelector('.sort-ind');
    if(!ind){
      ind = document.createElement('span');
      ind.className = 'sort-ind';
      ind.setAttribute('aria-hidden', 'true');
      btn.appendChild(ind);
    }
    ind.textContent = on ? (state.sortDir === 'asc' ? '▲' : '▼') : '';
  });
  syncMobileSort();
}
function renderPagination(){
  const bar = document.getElementById('logs-pagination');
  const info = document.getElementById('logs-page-info');
  const prevBtn = document.getElementById('btn-prev-page');
  const nextBtn = document.getElementById('btn-next-page');
  if(!bar || !info) return;
  const total = Math.max(state.total || 0, state.rows.length);
  const pageSize = Math.max(1, state.limit || 50);
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const curPage = Math.min(totalPages, Math.floor((state.offset || 0) / pageSize) + 1);
  info.textContent = `Page ${curPage} of ${totalPages} (${total} total)`;
  if(prevBtn) prevBtn.disabled = curPage <= 1;
  if(nextBtn) nextBtn.disabled = curPage >= totalPages;
}
function prevPage(){
  if(state.offset <= 0) return;
  state.offset = Math.max(0, state.offset - state.limit);
  loadLogs();
}
function nextPage(){
  if(state.offset + state.limit >= state.total) return;
  state.offset = state.offset + state.limit;
  loadLogs();
}
function syncSelectAllCheckbox(){
  const allChk = document.getElementById('chk-select-all');
  if(!allChk) return;
  if(!state.rows.length){
    allChk.checked = false;
    allChk.indeterminate = false;
    return;
  }
  let checkedCount = 0;
  for(const r of state.rows){
    if(state.selectedIds.has(r.id)) checkedCount++;
  }
  allChk.checked = checkedCount === state.rows.length;
  allChk.indeterminate = checkedCount > 0 && checkedCount < state.rows.length;
}
function paintBulkToolbar(){
  const bar = document.getElementById('bulk-toolbar');
  const cnt = document.getElementById('bulk-count');
  const delBtn = document.getElementById('bulk-delete-btn');
  if(!bar) return;
  const n = state.selectedIds.size;
  bar.hidden = n === 0;
  if(cnt) cnt.textContent = `${n} selected`;
  if(delBtn && delBtn.dataset.armed === '1'){
    delBtn.dataset.armed = '';
    delBtn.classList.remove('is-armed');
    delBtn.textContent = 'Delete selected';
  }
  syncSelectAllCheckbox();
}
function toggleRowSelect(id, checked){
  if(checked) state.selectedIds.add(id);
  else state.selectedIds.delete(id);
  const tr = document.querySelector(`table.logs-table tbody tr[data-id="${id}"]`);
  if(tr) tr.classList.toggle('selected', !!checked);
  paintBulkToolbar();
}
function toggleSelectAll(checked){
  for(const r of state.rows){
    if(checked) state.selectedIds.add(r.id);
    else state.selectedIds.delete(r.id);
  }
  document.querySelectorAll('table.logs-table tbody input.row-chk').forEach(chk => {
    chk.checked = !!checked;
    const tr = chk.closest('tr');
    if(tr) tr.classList.toggle('selected', !!checked);
  });
  paintBulkToolbar();
}
function clearSelection(){
  state.selectedIds.clear();
  document.querySelectorAll('table.logs-table tbody input.row-chk').forEach(chk => {
    chk.checked = false;
    const tr = chk.closest('tr');
    if(tr) tr.classList.remove('selected');
  });
  paintBulkToolbar();
}
function armOrBulkDelete(btn){
  if(!btn) return;
  if(btn.dataset.armed === '1'){
    runBulkAction('delete');
    return;
  }
  btn.dataset.armed = '1';
  btn.classList.add('is-armed');
  btn.textContent = `Confirm delete (${state.selectedIds.size})?`;
  if(btn._armTimer) clearTimeout(btn._armTimer);
  btn._armTimer = setTimeout(()=>{
    if(btn.dataset.armed === '1'){
      btn.dataset.armed = '';
      btn.classList.remove('is-armed');
      btn.textContent = 'Delete selected';
    }
  }, 4500);
}
async function runBulkAction(action){
  const ids = [...state.selectedIds];
  if(!ids.length){ setMsg('Select at least one log first', 'err'); return; }
  const payload = { ids, action };
  if(action === 'relink'){
    const sk = (document.getElementById('bulk-series-key')?.value || '').trim();
    if(!sk){ setMsg('Enter a target series_key to relink', 'err'); document.getElementById('bulk-series-key')?.focus(); return; }
    payload.series_key = sk;
  } else if(action === 'set_type'){
    const ct = document.getElementById('bulk-type')?.value || '';
    if(!ct){ setMsg('Choose a content type', 'err'); return; }
    payload.content_type = ct;
  } else if(action === 'set_status'){
    const st = document.getElementById('bulk-status')?.value || '';
    if(!st){ setMsg('Choose a Tadoku status', 'err'); return; }
    payload.tadoku_status = st;
  }
  setMsg(`Applying bulk ${action} to ${ids.length} log(s)…`);
  try{
    const r = await fetch('/api/logs/bulk', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    let j = null;
    try{ j = await r.json(); }catch(e){}
    if(!r.ok){
      setMsg(j && j.detail ? String(j.detail) : 'Bulk action failed', 'err');
      return;
    }
    const summary = action === 'delete'
      ? `Deleted ${j.deleted} log(s)`
      : `Updated ${j.updated} of ${j.matched} log(s)`;
    state.selectedIds.clear();
    paintBulkToolbar();
    await loadLogs();
    setMsg(summary, 'ok');
  }catch(e){
    setMsg('Bulk action failed (network)', 'err');
  }
}
function tadokuLogPageUrl(remoteId){
  const rid = String(remoteId || '').trim();
  if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(rid)) return '';
  return 'https://tadoku.app/logs/' + encodeURIComponent(rid);
}
function openTadokuLog(href){
  if(!href) return;
  window.open(href, '_blank', 'noopener,noreferrer');
}
function renderTable(){
  const tb = document.getElementById('logs-tbody');
  const meta = document.getElementById('logs-meta');
  if(!tb) return;
  const rows = sortedRows();
  const tab = currentTab();
  const total = Math.max(state.total || 0, rows.length);
  const startIdx = rows.length ? (state.offset + 1) : 0;
  const endIdx = state.offset + rows.length;
  if(meta){
    const tabLabel = tab.label || state.tab;
    meta.textContent = rows.length
      ? `${tabLabel} · showing ${startIdx}–${endIdx} of ${total} log(s) · click headers to sort · Edit opens full form`
      : `No logs in ${tabLabel}. Try adjusting filters or clearing search.`;
  }
  paintSortHeaders();
  renderPagination();
  if(!rows.length){
    tb.innerHTML = `<tr><td colspan="13" class="empty-q" style="border:0">Nothing here. Adjust filters or use + Quick Log above.</td></tr>`;
    paintBulkToolbar();
    return;
  }
  tb.innerHTML = rows.map(e=>{
    const tt = e.title || e.tadoku_title || '';
    const ep = epLabel(e);
    const tip = e.tadoku_title && e.tadoku_title!==tt ? e.tadoku_title : tt;
    const isSel = state.selectedIds.has(e.id);
    const href = tadokuLogPageUrl(e.tadoku_remote_id);
    const rowClasses = [isSel ? 'selected' : '', href ? 'is-link' : ''].filter(Boolean).join(' ');
    const rowAttrs = href ? ` data-href="${escapeHtml(href)}"` : '';
    const titleHtml = href
      ? `<a class="tadoku-log-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(tip)} — open on tadoku.app">${escapeHtml(tt)}</a>`
      : escapeHtml(tt);
    const statusHtml = href
      ? `<a class="tadoku-status-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer" title="Open log on tadoku.app">${statusBadge(e.tadoku_status)} <span aria-hidden="true">↗</span></a>`
      : statusBadge(e.tadoku_status);
    return `<tr data-id="${e.id}" class="${rowClasses}"${rowAttrs}>
      <td class="col-check"><input type="checkbox" class="row-chk" data-id="${e.id}" aria-label="Select log #${e.id}"${isSel?' checked':''} onchange="toggleRowSelect(${e.id}, this.checked)"/></td>
      <td class="col-id col-hide-md" data-label="ID">#${e.id}</td>
      <td class="mono" data-label="When">${escapeHtml(fmtWhen(e.timestamp))}</td>
      <td data-label="Type">${escapeHtml(e.content_type||'')}</td>
      <td class="col-title" title="${escapeHtml(tip)}">${titleHtml}${e.title_identity?`<div class="muted">Saved work: <a href="${escapeHtml(e.title_identity.url)}" target="_blank" rel="noopener">${escapeHtml(e.title_identity.title)}</a> · exact title for future exports</div>`:''}</td>
      <td class="ep" data-label="Pos">${escapeHtml(ep||'—')}</td>
      <td class="col-amt" data-label="Amount">${mokuroPagesHtml(e)}</td>
      <td class="col-hide-sm" data-label="Activity">${escapeHtml(e.activity||'')}</td>
      <td class="col-hide-sm" data-label="Source">${escapeHtml(e.source||'')}</td>
      <td data-label="Status">${statusHtml}</td>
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
  tb.querySelectorAll('tr.is-link').forEach(tr=>{
    tr.addEventListener('click', (ev)=>{
      if(ev && ev.target && ev.target.closest && ev.target.closest('a,button,input,label,.col-check,.log-del-btn')) return;
      openTadokuLog(tr.dataset.href);
    });
  });
  paintBulkToolbar();
  autoSuggestQueueTitles(rows);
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
  document.querySelectorAll('table.logs-table th .th-sort-btn[data-sort]').forEach(btn=>{
    if(btn._sortBound) return;
    btn._sortBound = true;
    const key = btn.getAttribute('data-sort');
    btn.addEventListener('click', ()=> toggleSort(key));
  });
  const mob = document.getElementById('f-sort-mobile');
  if(mob && !mob._sortBound){
    mob._sortBound = true;
    mob.addEventListener('change', ()=>{
      const parts = String(mob.value || '').split(':');
      if(parts.length === 2 && parts[0] && (parts[1] === 'asc' || parts[1] === 'desc')){
        state.sortKey = parts[0];
        state.sortDir = parts[1];
        renderTable();
      }
    });
  }
}
function onDateRangeInput(){
  if(state.filter.date){
    state.filter.date = '';
    paintDateBanner();
  }
  resetAndLoadLogs();
}
function resetAndLoadLogs(){
  state.offset = 0;
  loadLogs();
}
function readFilters(){
  state.filter.q = (document.getElementById('f-q')?.value || '').trim();
  state.filter.status = document.getElementById('f-status')?.value || '';
  state.filter.source = document.getElementById('f-source')?.value || '';
  // Type from toolbar select (independent of Recent/All scope)
  state.filter.content_type = document.getElementById('f-type')?.value || '';
  state.filter.activity = document.getElementById('f-activity')?.value || '';
  state.filter.language = (document.getElementById('f-language')?.value || '').trim();
  state.filter.date_from = (document.getElementById('f-date-from')?.value || '').trim();
  state.filter.date_to = (document.getElementById('f-date-to')?.value || '').trim();
  // series_key & single date are sticky from URL deep-links until cleared
  const limEl = document.getElementById('f-limit');
  const hasDeepFilter = Boolean(state.filter.series_key || state.filter.date || state.filter.date_from || state.filter.date_to);
  if(state.tab === 'recent' && !hasDeepFilter){
    state.limit = RECENT_LIMIT;
  } else {
    const lim = parseInt(limEl?.value || '200', 10);
    state.limit = isNaN(lim) ? 200 : Math.min(500, Math.max(20, lim));
  }
  // Hide limit control on Recent (fixed window) unless deep-link/date filter is active
  const limField = document.getElementById('f-limit-wrap');
  if(limField) limField.classList.toggle('hidden-by-tab', state.tab === 'recent' && !hasDeepFilter);
  paintSeriesBanner();
  paintDateBanner();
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
  state.offset = 0;
  try{
    const u = new URL(window.location.href);
    u.searchParams.delete('series_key');
    history.replaceState(null, '', u.pathname + u.search + u.hash);
  }catch(e){}
  paintSeriesBanner();
  loadLogs();
}
function paintDateBanner(){
  const ban = document.getElementById('date-filter-banner');
  if(!ban) return;
  const d = (state.filter.date || '').trim();
  if(!d){
    ban.hidden = true;
    ban.innerHTML = '';
    return;
  }
  ban.hidden = false;
  ban.innerHTML =
    `<span>Date filter: <code class="mono">${escapeHtml(d)}</code></span>` +
    `<button type="button" class="secondary" id="btn-clear-date">Clear date</button>`;
  document.getElementById('btn-clear-date')?.addEventListener('click', clearDateFilter);
}
function clearDateFilter(){
  state.filter.date = '';
  state.offset = 0;
  try{
    const u = new URL(window.location.href);
    u.searchParams.delete('date');
    history.replaceState(null, '', u.pathname + u.search + u.hash);
  }catch(e){}
  paintDateBanner();
  loadLogs();
}
function applyUrlParams(){
  try{
    const u = new URL(window.location.href);
    const sk = (u.searchParams.get('series_key') || '').trim();
    const q = (u.searchParams.get('q') || '').trim();
    const dateVal = (u.searchParams.get('date') || '').trim();
    const dateFrom = (u.searchParams.get('date_from') || '').trim();
    const dateTo = (u.searchParams.get('date_to') || '').trim();
    const act = (u.searchParams.get('activity') || '').trim();
    const lang = (u.searchParams.get('language') || '').trim();
    const src = (u.searchParams.get('source') || '').trim();
    const st = (u.searchParams.get('tadoku_status') || u.searchParams.get('status') || '').trim();
    if(sk){
      state.filter.series_key = sk;
      // Deep-link from Progress: show full series history, not Recent window
      state.tab = 'all';
      const limEl = document.getElementById('f-limit');
      if(limEl && (!limEl.value || Number(limEl.value) < 200)) limEl.value = '200';
    }
    if(dateVal){
      state.filter.date = dateVal;
      state.tab = 'all';
    }
    if(dateFrom){
      state.filter.date_from = dateFrom;
      const el = document.getElementById('f-date-from');
      if(el) el.value = dateFrom;
      state.tab = 'all';
    }
    if(dateTo){
      state.filter.date_to = dateTo;
      const el = document.getElementById('f-date-to');
      if(el) el.value = dateTo;
      state.tab = 'all';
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
    if(act){
      const fa = document.getElementById('f-activity');
      if(fa){ fa.value = act; state.filter.activity = act; }
    }
    if(lang){
      const fl = document.getElementById('f-language');
      if(fl){ fl.value = lang; state.filter.language = lang; }
    }
    if(src){
      const fs = document.getElementById('f-source');
      if(fs){ fs.value = src; state.filter.source = src; }
    }
    if(st){
      const fst = document.getElementById('f-status');
      if(fst){ fst.value = st; state.filter.status = st; }
    }
  }catch(e){}
}
function syncLogsUrl(){
  try{
    const u = new URL(window.location.href);
    const setOrDel = (k, v) => { if(v) u.searchParams.set(k, v); else u.searchParams.delete(k); };
    setOrDel('series_key', state.filter.series_key);
    setOrDel('q', state.filter.q);
    setOrDel('date', state.filter.date);
    setOrDel('date_from', state.filter.date_from);
    setOrDel('date_to', state.filter.date_to);
    setOrDel('activity', state.filter.activity);
    setOrDel('language', state.filter.language);
    history.replaceState(null, '', u.pathname + u.search + u.hash);
  }catch(e){}
}
function buildFilterParams({ includePaging = false } = {}){
  const params = new URLSearchParams();
  if(includePaging){
    params.set('limit', String(state.limit));
    if(state.offset > 0) params.set('offset', String(state.offset));
  }
  if(state.filter.q) params.set('q', state.filter.q);
  if(state.filter.status) params.set('tadoku_status', state.filter.status);
  if(state.filter.content_type) params.set('content_type', state.filter.content_type);
  if(state.filter.source) params.set('source', state.filter.source);
  if(state.filter.series_key) params.set('series_key', state.filter.series_key);
  if(state.filter.activity) params.set('activity', state.filter.activity);
  if(state.filter.language) params.set('language', state.filter.language);
  if(state.filter.date){
    params.set('date', state.filter.date);
    params.set('tz_offset_minutes', String(tzOffsetForDate(state.filter.date)));
  } else {
    if(state.filter.date_from) params.set('date_from', state.filter.date_from);
    if(state.filter.date_to) params.set('date_to', state.filter.date_to);
    if(state.filter.date_from || state.filter.date_to){
      params.set('tz_offset_minutes', String(tzOffsetForDate(state.filter.date_from || state.filter.date_to)));
    }
  }
  return params;
}
function exportLogs(fmt){
  readFilters();
  const params = buildFilterParams({ includePaging: false });
  params.set('format', fmt === 'json' ? 'json' : 'csv');
  const url = '/api/logs/export?' + params.toString();
  const a = document.createElement('a');
  a.href = url;
  a.download = '';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setMsg(`Exporting filtered ${fmt.toUpperCase()}…`, 'ok');
}
async function loadLogs(){
  readFilters();
  paintTabs();
  syncLogsUrl();
  const params = buildFilterParams({ includePaging: true });
  setMsg('Loading…');
  try{
    const r = await fetch('/api/logs?' + params.toString());
    if(!r.ok) throw new Error('HTTP ' + r.status);
    const totalHdr = r.headers.get('X-Total-Count');
    const data = await r.json();
    state.rows = Array.isArray(data) ? data : [];
    const parsedTotal = totalHdr != null && totalHdr !== '' ? parseInt(totalHdr, 10) : NaN;
    state.total = Number.isNaN(parsedTotal) ? state.rows.length : parsedTotal;
    if(state.offset > 0 && state.offset >= state.total && state.total > 0){
      const lastPage = Math.max(0, Math.floor((state.total - 1) / state.limit));
      state.offset = lastPage * state.limit;
      return loadLogs();
    }
    // Keep selection scoped to currently visible rows
    const visible = new Set(state.rows.map(row => row.id));
    for(const id of [...state.selectedIds]){
      if(!visible.has(id)) state.selectedIds.delete(id);
    }
    renderTable();
    const tab = currentTab();
    const extras = [];
    if(state.filter.series_key) extras.push(`series ${state.filter.series_key}`);
    if(state.filter.date) extras.push(`date ${state.filter.date}`);
    const extraStr = extras.length ? ' · ' + extras.join(' · ') : '';
    setMsg(`${tab.label}: ${state.rows.length} of ${state.total} log(s)${extraStr}`, 'ok');
  }catch(e){
    state.rows = [];
    state.total = 0;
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
  const ts = utcIsoToLocalInput(e.timestamp);
  state.editingOrigTsInput = ts;
  state.editingTsDirty = false;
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
    <label for="ed-ts">Timestamp (local time)</label>
    <input id="ed-ts" type="datetime-local" step="1" value="${escapeHtml(ts)}" oninput="state.editingTsDirty=true" onchange="state.editingTsDirty=true"/>
    <label for="ed-lang">Language</label>
    <input id="ed-lang" value="${escapeHtml(e.language||'ja')}" placeholder="ja"/>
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
  const tsEl = document.getElementById('ed-ts');
  if(tsEl) state.editingOrigTsInput = tsEl.value || ts;
  const firstInput = document.getElementById('ed-title');
  if(firstInput) setTimeout(()=>firstInput.focus(), 20);
}
function closeEdit(){
  state.editingId = null;
  state.editingOrigTsInput = '';
  state.editingTsDirty = false;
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
  const langEl = document.getElementById('ed-lang');
  if(langEl && langEl.value.trim()){
    body.language = langEl.value.trim();
  }
  const tsRaw = (document.getElementById('ed-ts')?.value || '').trim();
  if(tsRaw){
    const origUtc = localInputToUtcIso(state.editingOrigTsInput);
    const curUtc = localInputToUtcIso(tsRaw);
    if(!curUtc && state.editingTsDirty){
      setDrawerMsg('Invalid timestamp', 'err');
      document.getElementById('ed-ts')?.focus();
      return;
    }
    if(curUtc && curUtc !== origUtc){
      body.timestamp = curUtc;
    }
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
  if(ev.target && ev.target.id === 'dup-overlay') closeDuplicatesModal();
}
function setDupMsg(t, kind){
  const el = document.getElementById('dup-drawer-msg');
  if(!el) return;
  el.textContent = t || '';
  el.className = 'form-msg drawer-msg' + (kind ? ' ' + kind : '');
}
let _dupReturnFocus = null;
async function openDuplicatesModal(){
  _dupReturnFocus = document.activeElement;
  const overlay = document.getElementById('dup-overlay');
  const body = document.getElementById('dup-body');
  if(!overlay || !body) return;
  body.innerHTML = `
    <div class="drawer-head">
      <h2>Duplicate log candidates</h2>
      <button type="button" class="secondary drawer-close" onclick="closeDuplicatesModal()" aria-label="Close">×</button>
    </div>
    <p class="drawer-sub">Cross-source or same-day overlapping logs. Merging preserves pushed Tadoku IDs and combines notes/tags.</p>
    <div id="dup-drawer-msg" class="form-msg drawer-msg" role="status" aria-live="polite">Scanning…</div>
    <div id="dup-list"></div>`;
  overlay.classList.add('open');
  overlay.setAttribute('aria-hidden', 'false');
  setBackgroundInert(true);
  const closeBtn = body.querySelector('.drawer-close');
  if(closeBtn) setTimeout(()=>closeBtn.focus(), 20);
  try{
    const r = await fetch('/api/logs/duplicates');
    if(!r.ok) throw new Error('HTTP ' + r.status);
    const data = await r.json();
    state.dupPairs = Array.isArray(data.pairs) ? data.pairs.map(p => ({
      ...p,
      keep_id: p.suggested_keep_id,
      drop_id: p.suggested_drop_id,
    })) : [];
    renderDuplicatesList();
  }catch(e){
    state.dupPairs = [];
    setDupMsg('Failed to scan duplicates', 'err');
  }
}
function closeDuplicatesModal(){
  const overlay = document.getElementById('dup-overlay');
  if(overlay){
    overlay.classList.remove('open');
    overlay.setAttribute('aria-hidden', 'true');
  }
  setBackgroundInert(false);
  if(_dupReturnFocus && typeof _dupReturnFocus.focus === 'function' && _dupReturnFocus.isConnected){
    _dupReturnFocus.focus();
  }
  _dupReturnFocus = null;
}
function dupCardHtml(log, role){
  const ep = epLabel(log);
  const remote = log.tadoku_remote_id ? ` · remote ${escapeHtml(log.tadoku_remote_id)}` : '';
  return `<div class="dup-card ${role==='keep'?'is-keep':'is-drop'}">
    <span class="dup-role">${role==='keep'?'Keep':'Drop'} · #${log.id}</span>
    <div class="dup-title">${escapeHtml(log.title||'')}</div>
    <div class="dup-meta">
      <div>${escapeHtml(fmtWhen(log.timestamp))}</div>
      <div>${escapeHtml(log.source||'')} · ${escapeHtml(log.content_type||'')}${ep?' · '+escapeHtml(ep):''}</div>
      <div>${escapeHtml(String(log.amount))} ${escapeHtml(log.unit||'')} · ${statusBadge(log.tadoku_status)}${remote}</div>
      ${log.notes?`<div>Notes: ${escapeHtml(log.notes)}</div>`:''}
      ${log.tags?`<div>Tags: ${escapeHtml(log.tags)}</div>`:''}
    </div>
  </div>`;
}
function renderDuplicatesList(){
  const host = document.getElementById('dup-list');
  if(!host) return;
  if(!state.dupPairs.length){
    setDupMsg('No duplicate candidates found.', 'ok');
    host.innerHTML = '';
    return;
  }
  setDupMsg(`Found ${state.dupPairs.length} candidate pair(s).`, 'ok');
  host.innerHTML = state.dupPairs.map((p, idx) => {
    const keepLog = p.log_a.id === p.keep_id ? p.log_a : p.log_b;
    const dropLog = p.log_a.id === p.drop_id ? p.log_a : p.log_b;
    const diffLabel = p.time_diff_minutes < 60
      ? `${Math.round(p.time_diff_minutes)}m apart`
      : `${(p.time_diff_minutes / 60).toFixed(1)}h apart`;
    return `<div class="dup-pair" data-pair-idx="${idx}">
      <div class="dup-pair-head">
        <span>${escapeHtml(p.reason)}</span>
        <span>${escapeHtml(diffLabel)}</span>
      </div>
      <div class="dup-pair-grid">
        ${dupCardHtml(keepLog, 'keep')}
        ${dupCardHtml(dropLog, 'drop')}
      </div>
      <div class="dup-pair-actions">
        <button type="button" class="secondary" onclick="swapDuplicatePair(${idx})">Swap keep/drop</button>
        <button type="button" class="primary" onclick="mergeDuplicatePair(${idx}, this)">Merge (keep #${keepLog.id})</button>
      </div>
    </div>`;
  }).join('');
}
function swapDuplicatePair(idx){
  const p = state.dupPairs[idx];
  if(!p) return;
  const tmp = p.keep_id;
  p.keep_id = p.drop_id;
  p.drop_id = tmp;
  renderDuplicatesList();
}
async function mergeDuplicatePair(idx, btn){
  const p = state.dupPairs[idx];
  if(!p) return;
  if(btn){ btn.disabled = true; btn.textContent = 'Merging…'; }
  setDupMsg(`Merging #${p.drop_id} into #${p.keep_id}…`);
  try{
    const r = await fetch('/api/logs/merge', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ keep_id: p.keep_id, drop_id: p.drop_id }),
    });
    let j = null;
    try{ j = await r.json(); }catch(e){}
    if(!r.ok){
      setDupMsg(j && j.detail ? String(j.detail) : 'Merge failed', 'err');
      if(btn){ btn.disabled = false; btn.textContent = `Merge (keep #${p.keep_id})`; }
      return;
    }
    const droppedId = p.drop_id;
    state.dupPairs = state.dupPairs.filter(item => item.log_a.id !== droppedId && item.log_b.id !== droppedId);
    renderDuplicatesList();
    setDupMsg(`Merged #${droppedId} → kept #${j.id} (${j.tadoku_status})`, 'ok');
    setMsg(`Merged duplicate #${droppedId} into #${j.id}`, 'ok');
    await loadLogs();
  }catch(e){
    setDupMsg('Merge failed (network)', 'err');
    if(btn){ btn.disabled = false; btn.textContent = `Merge (keep #${p.keep_id})`; }
  }
}
function trapDrawerTab(ev, container){
  if(ev.key !== 'Tab' || !container) return;
  if(typeof window !== 'undefined' && typeof window.litTrapFocus === 'function'){
    window.litTrapFocus(container, ev);
    return;
  }
  const isVisible = (el) => {
    if(el.disabled) return false;
    if(typeof el.closest === 'function' && el.closest('[hidden]')) return false;
    if(typeof getComputedStyle === 'function'){
      const st = getComputedStyle(el);
      return st.visibility !== 'hidden' && st.display !== 'none';
    }
    return true;
  };
  const focusables = [...container.querySelectorAll('a,button,input,select,textarea,[tabindex]:not([tabindex="-1"])')]
    .filter(isVisible);
  if(!focusables.length) return;
  const first = focusables[0], last = focusables[focusables.length - 1];
  if(!container.contains(document.activeElement)){
    ev.preventDefault();
    (ev.shiftKey ? last : first).focus();
    return;
  }
  if(ev.shiftKey && document.activeElement === first){
    ev.preventDefault();
    last.focus();
  } else if(!ev.shiftKey && document.activeElement === last){
    ev.preventDefault();
    first.focus();
  }
}
document.addEventListener('keydown', (ev)=>{
  const dupOverlay = document.getElementById('dup-overlay');
  if(dupOverlay && dupOverlay.classList.contains('open')){
    if(ev.key === 'Escape'){ ev.preventDefault(); closeDuplicatesModal(); return; }
    trapDrawerTab(ev, document.getElementById('dup-body'));
    return;
  }
  const overlay = document.getElementById('edit-overlay');
  if(!overlay || !overlay.classList.contains('open')) return;
  if(ev.key === 'Escape'){ ev.preventDefault(); closeEdit(); return; }
  trapDrawerTab(ev, document.getElementById('edit-body'));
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
  <div class="series-filter-banner" id="date-filter-banner" hidden></div>

  <div class="logs-toolbar" role="search">
    <div class="field grow">
      <label for="f-q">Search</label>
      <input id="f-q" type="search" placeholder="Title, series key, notes…" autocomplete="off"
        onkeydown="if(event.key==='Enter')resetAndLoadLogs()"/>
    </div>
    <div class="field">
      <label for="f-type">Type</label>
      <select id="f-type" onchange="resetAndLoadLogs()">
        <option value="">All types</option>
        {type_opts}
      </select>
    </div>
    <div class="field">
      <label for="f-activity">Activity</label>
      <select id="f-activity" onchange="resetAndLoadLogs()">
        <option value="">All</option>
        <option value="listening">listening</option>
        <option value="reading">reading</option>
        <option value="writing">writing</option>
        <option value="speaking">speaking</option>
        <option value="study">study</option>
      </select>
    </div>
    <div class="field">
      <label for="f-status">Status</label>
      <select id="f-status" onchange="resetAndLoadLogs()">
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
      <select id="f-source" onchange="resetAndLoadLogs()">
        <option value="">All</option>
        {source_opts}
      </select>
    </div>
    <div class="field" style="flex:0 1 6.5rem;min-width:5.5rem">
      <label for="f-language">Language</label>
      <input id="f-language" type="text" list="logs-lang-list" placeholder="All (ja…)" autocomplete="off"
        onchange="resetAndLoadLogs()" onkeydown="if(event.key==='Enter')resetAndLoadLogs()"/>
      <datalist id="logs-lang-list">
        <option value="ja"></option>
        <option value="en"></option>
        <option value="zh"></option>
        <option value="ko"></option>
      </datalist>
    </div>
    <div class="field" style="flex:0 1 9.5rem">
      <label for="f-date-from">From</label>
      <input id="f-date-from" type="date" onchange="onDateRangeInput()"/>
    </div>
    <div class="field" style="flex:0 1 9.5rem">
      <label for="f-date-to">To</label>
      <input id="f-date-to" type="date" onchange="onDateRangeInput()"/>
    </div>
    <div class="field" id="f-limit-wrap" style="flex:0 0 5.5rem">
      <label for="f-limit">Per page</label>
      <select id="f-limit" onchange="resetAndLoadLogs()">
        <option value="50">50</option>
        <option value="100">100</option>
        <option value="200" selected>200</option>
        <option value="500">500</option>
      </select>
    </div>
    <div class="field mobile-sort-field">
      <label for="f-sort-mobile">Sort</label>
      <select id="f-sort-mobile">
        <option value="timestamp:desc" selected>Newest first</option>
        <option value="timestamp:asc">Oldest first</option>
        <option value="title:asc">Title (A–Z)</option>
        <option value="title:desc">Title (Z–A)</option>
        <option value="amount:desc">Amount (high–low)</option>
        <option value="amount:asc">Amount (low–high)</option>
        <option value="content_type:asc">Type (A–Z)</option>
        <option value="source:asc">Source (A–Z)</option>
        <option value="tadoku_status:asc">Status (A–Z)</option>
        <option value="tadoku_score_estimate:desc">Score (high–low)</option>
        <option value="id:desc">ID (newest)</option>
      </select>
    </div>
    <div class="actions">
      <button type="button" class="secondary" onclick="loadLogs()">Refresh</button>
      <button type="button" class="secondary" id="btn-export-csv" onclick="exportLogs('csv')">Export CSV</button>
      <button type="button" class="secondary" id="btn-export-json" onclick="exportLogs('json')">Export JSON</button>
      <button type="button" class="secondary" id="btn-find-duplicates" onclick="openDuplicatesModal()">Find duplicates</button>
      <button type="button" class="primary" onclick="window.openQuickLog && window.openQuickLog()">+ Quick Log</button>
    </div>
  </div>

  <div class="bulk-toolbar" id="bulk-toolbar" hidden>
    <span class="bulk-count" id="bulk-count">0 selected</span>
    <span class="bulk-group">
      <input id="bulk-series-key" type="text" placeholder="series_key (e.g. anime:…)" aria-label="Target series key"/>
      <button type="button" class="secondary" onclick="runBulkAction('relink')">Relink</button>
    </span>
    <span class="bulk-group">
      <select id="bulk-type" aria-label="Bulk content type">
        {type_opts}
      </select>
      <button type="button" class="secondary" onclick="runBulkAction('set_type')">Set type</button>
    </span>
    <span class="bulk-group">
      <select id="bulk-status" aria-label="Bulk Tadoku status">
        <option value="pending">pending</option>
        <option value="ready">ready</option>
        <option value="pushed">pushed</option>
        <option value="failed">failed</option>
        <option value="skipped">skipped</option>
        <option value="n/a">n/a</option>
      </select>
      <button type="button" class="secondary" onclick="runBulkAction('set_status')">Set status</button>
    </span>
    <button type="button" class="danger" id="bulk-delete-btn" onclick="armOrBulkDelete(this)">Delete selected</button>
    <button type="button" class="secondary" onclick="clearSelection()">Clear</button>
  </div>

  <p class="logs-meta" id="logs-meta">loading…</p>
  <div id="logs-msg" class="form-msg" role="status" aria-live="polite"></div>

  <div class="logs-table-wrap">
    <table class="logs-table data-table">
      <thead>
        <tr>
          <th class="col-check"><input type="checkbox" id="chk-select-all" aria-label="Select all visible rows" onchange="toggleSelectAll(this.checked)"/></th>
          <th class="col-hide-md" aria-sort="none"><button type="button" class="th-sort-btn" data-sort="id">ID <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th class="sorted" aria-sort="descending"><button type="button" class="th-sort-btn" data-sort="timestamp">When <span class="sort-ind" aria-hidden="true">▼</span></button></th>
          <th aria-sort="none"><button type="button" class="th-sort-btn" data-sort="content_type">Type <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th aria-sort="none"><button type="button" class="th-sort-btn" data-sort="title">Title <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th aria-sort="none"><button type="button" class="th-sort-btn" data-sort="ep">Pos <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th aria-sort="none"><button type="button" class="th-sort-btn" data-sort="amount">Amount <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th class="col-hide-sm" aria-sort="none"><button type="button" class="th-sort-btn" data-sort="activity">Activity <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th class="col-hide-sm" aria-sort="none"><button type="button" class="th-sort-btn" data-sort="source">Source <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th aria-sort="none"><button type="button" class="th-sort-btn" data-sort="tadoku_status">Status <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th class="col-hide-md" aria-sort="none"><button type="button" class="th-sort-btn" data-sort="tadoku_mode">Mode <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th class="col-hide-md" aria-sort="none"><button type="button" class="th-sort-btn" data-sort="tadoku_score_estimate">Score <span class="sort-ind" aria-hidden="true"></span></button></th>
          <th></th>
        </tr>
      </thead>
      <tbody id="logs-tbody"></tbody>
    </table>
  </div>

  <div class="logs-pagination" id="logs-pagination" aria-label="Logs pagination">
    <span class="page-info" id="logs-page-info">Page 1 of 1 (0 total)</span>
    <div class="page-btns">
      <button type="button" class="secondary" id="btn-prev-page" onclick="prevPage()" disabled>← Prev</button>
      <button type="button" class="secondary" id="btn-next-page" onclick="nextPage()" disabled>Next →</button>
    </div>
  </div>
</main>

<div class="drawer-overlay" id="edit-overlay" aria-hidden="true" onclick="onOverlayClick(event)">
  <div class="edit-drawer" id="edit-body" role="dialog" aria-modal="true" aria-label="Edit log"></div>
</div>

<div class="drawer-overlay" id="dup-overlay" aria-hidden="true" onclick="onOverlayClick(event)">
  <div class="dup-drawer" id="dup-body" role="dialog" aria-modal="true" aria-label="Duplicate logs"></div>
</div>
"""
    body = body + f"<script>\n{LOGS_JS}\n</script>\n"
    return _shell("Logs · Immersion Tracker", body, active="logs", extra_css=LOGS_CSS)
