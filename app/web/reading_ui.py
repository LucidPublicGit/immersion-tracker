"""Reading UI — progress, reading speed, pending actions, daily dump, Log to Tadoku."""

READING_CSS = """
.page-reading .mast { margin-bottom: 0.5rem; }
.page-reading .lede { color: var(--muted); margin: 0.15rem 0 0; }
.reading-help {
  font-size: 0.86rem; color: var(--muted); line-height: 1.45;
  margin: 0.5rem 0 0.85rem; max-width: 42rem;
}
.reading-toolbar {
  display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center;
  margin: 0 0 0.75rem;
}
.reading-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.65rem;
  margin-bottom: 1rem;
}
@media (max-width: 700px) {
  .reading-summary { grid-template-columns: 1fr; }
}
.reading-stat {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 0.7rem 0.8rem;
}
.reading-stat .k {
  font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.04em;
  color: var(--muted); font-weight: 600;
}
.reading-stat .v {
  font-family: var(--mono); font-size: 1.3rem; font-weight: 700;
  color: var(--ink); margin-top: 0.2rem;
}
.reading-stat .sub {
  font-size: 0.8rem; color: var(--muted); margin-top: 0.2rem;
}
.reading-stat.stat-progress .v { color: var(--blue); }
.reading-stat.stat-not .v { color: var(--accent); }
.reading-stat.stat-on .v { color: var(--green); }
.bucket-card {
  background: var(--panel);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  margin-bottom: 0.85rem;
  overflow: hidden;
}
.bucket-card.has-not { border-color: var(--accent); }
.bucket-head {
  padding: 0.75rem 0.9rem 0.55rem;
  background: var(--panel-2);
  border-bottom: 1px solid var(--line);
}
.bucket-title-row {
  display: flex; flex-wrap: wrap; align-items: center; gap: 0.45rem 0.65rem;
  justify-content: space-between;
}
.bucket-title {
  font-family: var(--display);
  font-weight: 600;
  font-size: 1.05rem;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.bucket-badges {
  display: flex; flex-wrap: wrap; gap: 0.35rem; align-items: center;
}
.bucket-badge {
  display: inline-flex; align-items: center; gap: 0.25rem;
  font-family: var(--mono); font-size: 0.74rem; font-weight: 600;
  padding: 0.16rem 0.5rem; border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--panel); color: var(--muted);
}
.bucket-badge.badge-idle {
  border-color: var(--blue); color: var(--blue);
}
.bucket-badge.badge-ready {
  border-color: var(--green); color: var(--green);
}
.bucket-badge.badge-custom {
  border-color: var(--accent); color: var(--accent);
}
.bucket-logs-link {
  display: inline-flex; align-items: center; gap: 0.2rem;
  min-height: 24px;
  font-size: 0.78rem; font-weight: 600;
  color: var(--muted); text-decoration: none;
  padding: 0.16rem 0.52rem; border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--panel);
  transition: border-color 0.15s ease, color 0.15s ease;
}
.bucket-logs-link:hover, .bucket-logs-link:focus-visible {
  border-color: var(--accent); color: var(--ink); text-decoration: none;
}
.bucket-eta { color: var(--blue); }
.reading-fushi-link { margin-left: auto; }
@media (max-width: 600px) {
  .reading-fushi-link { margin-left: 0; }
}
.reading-filter-bar {
  display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center;
  margin: 0 0 0.75rem;
}
.reading-search {
  flex: 1 1 14rem; min-width: 11rem; max-width: 24rem;
  font: inherit; font-size: 0.88rem;
  border: 1px solid var(--line-strong); border-radius: var(--radius-inner);
  padding: 0.36rem 0.6rem;
  background: var(--panel); color: var(--ink);
}
.reading-search::placeholder { color: var(--faint); }
.reading-filter-toggle.active {
  background: var(--accent); color: var(--accent-ink); border-color: var(--accent);
}
.reading-filter-count {
  font-family: var(--mono); font-size: 0.78rem; color: var(--muted);
}
.reading-skeleton {
  display: flex; flex-direction: column; gap: 0.75rem;
}
.reading-skel-card {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 0.85rem 0.9rem;
}
.reading-skel-line, .reading-skel-block {
  border-radius: 4px;
  background: linear-gradient(90deg, var(--panel-2) 25%, var(--line) 50%, var(--panel-2) 75%);
  background-size: 200% 100%;
  animation: reading-shimmer 1.4s ease-in-out infinite;
}
.reading-skel-title { height: 1.05rem; width: 42%; max-width: 16rem; margin-bottom: 0.65rem; }
.reading-skel-metrics {
  display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0.65rem;
}
.reading-skel-block { height: 2.2rem; }
@keyframes reading-shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}
@media (prefers-reduced-motion: reduce) {
  .reading-skel-line, .reading-skel-block { animation: none; background: var(--panel-2); }
}
.reading-error-banner {
  display: flex; align-items: center; justify-content: space-between;
  gap: 0.75rem; flex-wrap: wrap;
  padding: 0.8rem 0.95rem;
  border: 1px solid rgba(251, 113, 133, 0.5);
  border-radius: var(--radius);
  background: var(--red-bg);
  color: var(--ink);
}
.reading-error-text {
  display: flex; flex-direction: column; gap: 0.18rem; font-size: 0.88rem;
}
.reading-error-text span { font-size: 0.8rem; color: var(--muted); }
.reading-filter-empty {
  display: flex; flex-direction: column; align-items: center; gap: 0.65rem;
}
.bucket-meta {
  font-size: 0.82rem;
  color: var(--muted);
  margin-top: 0.25rem;
}
.bucket-metrics {
  display: flex; flex-wrap: wrap; gap: 0.75rem 1.35rem; margin-top: 0.55rem;
}
.bucket-metrics .m { display: flex; flex-direction: column; gap: 0.1rem; }
.bucket-metrics .mk {
  font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.04em;
  color: var(--muted); font-weight: 600;
}
.bucket-metrics .mv {
  font-family: var(--mono); font-size: 1.15rem; font-weight: 700; color: var(--ink);
}
.bucket-metrics .mv.progress { color: var(--blue); }
.bucket-metrics .mv.not { color: var(--accent); }
.bucket-metrics .mv.on { color: var(--green); }
.bucket-metrics .ms {
  font-size: 0.78rem; color: var(--muted); font-family: var(--mono);
}
.pos-bar {
  position: relative;
  height: 6px; background: var(--paper-2); border: 1px solid var(--line);
  border-radius: 2px; overflow: hidden; margin: 0.4rem 0 0.1rem;
}
.pos-bar .seg-on {
  position: absolute; left: 0; top: 0; bottom: 0;
  background: var(--green); opacity: 0.85;
}
.pos-bar .seg-not {
  position: absolute; top: 0; bottom: 0;
  background: var(--accent); opacity: 0.5;
}
.pos-bar-legend {
  display: flex; flex-wrap: wrap; gap: 0.55rem 0.85rem;
  font-size: 0.72rem; color: var(--muted); margin-top: 0.2rem;
}
.pos-bar-legend span::before {
  content: ''; display: inline-block; width: 0.55rem; height: 0.55rem;
  border-radius: 1px; margin-right: 0.28rem; vertical-align: -0.05rem;
}
.pos-bar-legend .lg-on::before { background: var(--green); opacity: 0.85; }
.pos-bar-legend .lg-not::before { background: var(--accent); opacity: 0.55; }
.bucket-body { padding: 0.65rem 0.9rem 0.85rem; }
.bucket-actions { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-top: 0.15rem; align-items: center; }
.bucket-drawers {
  display: flex; flex-direction: column; gap: 0.45rem;
  margin-top: 0.65rem;
}
.bucket-drawer {
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
  padding: 0.25rem 0.6rem 0.45rem;
  min-width: 0;
}
.bucket-drawer summary {
  cursor: pointer; font-size: 0.82rem; font-weight: 600; color: var(--muted);
  padding: 0.2rem 0;
}
.drawer-section-title {
  font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.04em;
  color: var(--muted); font-weight: 600; margin: 0.45rem 0 0.25rem;
}
.session-table-wrap {
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}
.session-table {
  width: 100%; min-width: 26rem; border-collapse: collapse; font-size: 0.8rem;
}
.session-table th, .session-table td {
  text-align: left; padding: 0.28rem 0.4rem;
  border-bottom: 1px solid var(--line);
}
.session-table th:first-child, .session-table td:first-child {
  white-space: nowrap;
}
.session-table th {
  font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.03em;
  color: var(--muted); font-weight: 600;
}
.session-table td.num, .session-table th.num {
  font-family: var(--mono); text-align: right; white-space: nowrap;
}
.session-table td.note {
  color: var(--muted); max-width: 16rem; overflow-wrap: anywhere;
}
.status-pill {
  display: inline-block; font-family: var(--mono); font-size: 0.72rem;
  padding: 0.08rem 0.4rem; border-radius: 999px;
  border: 1px solid var(--line-strong); color: var(--muted);
}
.status-pill.st-pushed { border-color: var(--green); color: var(--green); }
.status-pill.st-pending, .status-pill.st-ready { border-color: var(--accent); color: var(--accent); }
.status-pill.st-failed { border-color: var(--red); color: var(--red); }
.book-edit-form {
  display: flex; flex-wrap: wrap; gap: 0.55rem 0.8rem; align-items: flex-end;
  padding: 0.35rem 0 0.15rem;
}
.book-edit-form label {
  display: flex; flex-direction: column; gap: 0.2rem;
  font-size: 0.76rem; color: var(--muted); font-weight: 600;
}
.book-edit-form input[type=text] {
  min-width: 14rem; font-size: 0.9rem;
  border: 1px solid var(--line-strong); border-radius: var(--radius-inner);
  padding: 0.32rem 0.45rem; background: var(--panel); color: var(--ink);
}
.book-edit-form input[type=number] {
  width: 7.5rem; font-family: var(--mono); font-size: 0.9rem;
  border: 1px solid var(--line-strong); border-radius: var(--radius-inner);
  padding: 0.32rem 0.45rem; background: var(--panel); color: var(--ink);
}
.book-edit-form .book-edit-err {
  flex-basis: 100%; margin-top: 0.2rem; border-radius: var(--radius-inner);
}
.reading-empty {
  padding: 1.5rem; text-align: center; color: var(--muted);
  border: 1px dashed var(--line-strong); border-radius: var(--radius-inner); background: var(--panel);
}
#reading-msg { min-height: 1.2em; font-size: 0.88rem; margin: 0.35rem 0; }
#reading-msg.ok { color: var(--green); }
#reading-msg.err { color: var(--red); }
.adv-details {
  margin: 0.85rem 0 0;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--panel);
  padding: 0.35rem 0.75rem 0.65rem;
}
.adv-details summary {
  cursor: pointer; font-size: 0.86rem; color: var(--muted); font-weight: 600;
  padding: 0.35rem 0;
}
.prefs-bar {
  display: flex; flex-wrap: wrap; gap: 0.65rem 1rem; align-items: flex-end;
  padding: 0.35rem 0 0.35rem;
}
.prefs-bar + .prefs-bar,
#daily-prefs-bar {
  border-top: 1px solid var(--line);
  margin-top: 0.45rem;
  padding-top: 0.55rem;
}
.adv-details .form-msg {
  margin-top: 0.3rem; margin-bottom: 0.2rem; border-radius: var(--radius-inner);
}
.prefs-bar label {
  display: flex; flex-direction: column; gap: 0.2rem;
  font-size: 0.78rem; color: var(--muted); font-weight: 600;
}
.prefs-bar label.check-inline {
  flex-direction: row; align-items: center; gap: 0.45rem;
  font-size: 0.84rem; color: var(--ink); cursor: pointer;
  padding-bottom: 0.35rem;
}
.prefs-bar input[type=number] {
  font-family: var(--mono); font-size: 0.95rem; width: 6.5rem;
  border: 1px solid var(--line-strong); border-radius: var(--radius-inner);
  padding: 0.35rem 0.45rem; background: var(--panel-2); color: var(--ink);
}
.prefs-bar select {
  font-family: var(--mono); font-size: 0.92rem; min-width: 7.5rem;
  border: 1px solid var(--line-strong); border-radius: var(--radius-inner);
  padding: 0.35rem 0.5rem; background: var(--panel-2); color: var(--ink);
}
.daily-meta {
  font-size: 0.78rem; color: var(--muted); padding-bottom: 0.4rem;
}
.mode-toggle {
  display: inline-flex; border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner); overflow: hidden;
}
.mode-toggle button {
  border: 0; border-right: 1px solid var(--line); background: var(--panel);
  padding: 0.4rem 0.85rem; cursor: pointer; font: inherit; font-weight: 600;
}
.mode-toggle button:last-child { border-right: 0; }
.mode-toggle button.active { background: var(--accent); color: var(--accent-ink); }
.mode-toggle button:disabled { opacity: 0.6; cursor: not-allowed; }
@media (max-width: 768px), (pointer: coarse) {
  .bucket-logs-link { min-height: var(--hit); }
  .reading-search { font-size: 16px; min-height: var(--hit); max-width: none; }
  .reading-filter-toggle { min-height: var(--hit); }
  .prefs-bar input[type=number],
  .prefs-bar select,
  .book-edit-form input[type=text],
  .book-edit-form input[type=number] { font-size: 16px; min-height: var(--hit); }
  .mode-toggle button { min-height: var(--hit); }
}
"""

READING_JS = r"""
function esc(s){
  if(typeof window !== 'undefined' && typeof window.litEsc === 'function'){
    return window.litEsc(s);
  }
  return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function fmtChars(n){
  return Math.round(Number(n)||0).toLocaleString();
}
function fmtScore(n){
  const x = Number(n)||0;
  if(!x) return '0';
  return (Math.round(x * 1000) / 1000).toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 3,
  });
}
function fmtDuration(sec){
  const s = Math.max(0, Math.round(Number(sec)||0));
  if(!s) return '0m';
  if(s < 60) return s + 's';
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if(h > 0) return m > 0 ? `${h}h ${m}m` : `${h}h`;
  return `${m}m`;
}
function fmtReadingCountdown(sec){
  const s = Math.max(0, Math.ceil(Number(sec)||0));
  if(s <= 0) return 'now';
  const m = Math.floor(s / 60);
  const r = s % 60;
  if(m >= 60){
    const h = Math.floor(m / 60);
    const rm = m % 60;
    return `${h}h ${rm}m`;
  }
  if(m > 0) return `${m}m ${String(r).padStart(2,'0')}s`;
  return `${r}s`;
}
function fmtSpeed(chars, sec){
  const c = Number(chars)||0;
  const s = Number(sec)||0;
  if(c <= 0 || s <= 0) return null;
  return Math.round(c * 3600 / s).toLocaleString() + ' chars/hr';
}
function fmtLocalHour(h){
  const n = Number(h);
  if(!Number.isInteger(n) || n < 0 || n > 23) return String(h);
  if(n === 0) return '12:00 AM';
  if(n < 12) return `${n}:00 AM`;
  if(n === 12) return '12:00 PM';
  return `${n - 12}:00 PM`;
}
function bucketSpeedCph(b){
  if(!b) return null;
  const candidates = [
    b.chars_per_hour,
    b.speed_cph,
    b.total_chars_per_hour,
    b.pending_chars_per_hour,
  ];
  for(const v of candidates){
    if(v != null && v !== ''){
      const n = Number(v);
      if(Number.isFinite(n) && n > 0) return n;
    }
  }
  const pendingChars = Number(b.pending_chars != null ? b.pending_chars : (b.unlogged_chars || 0)) || 0;
  const loggedChars = Number(b.total_logged_chars) || 0;
  const totalSecs = (Number(b.pending_seconds) || 0) + (Number(b.total_logged_seconds) || 0);
  const totalChars = pendingChars + loggedChars;
  if(totalChars > 0 && totalSecs > 0){
    return (totalChars * 3600) / totalSecs;
  }
  return null;
}
function bucketRemainingChars(b){
  if(!b) return null;
  const tot = b.book_total_chars != null ? Number(b.book_total_chars) : null;
  const pos = b.position_chars != null ? Number(b.position_chars) : null;
  if(tot != null && Number.isFinite(tot) && tot > 0 && pos != null && Number.isFinite(pos) && pos >= 0){
    const rem = tot - pos;
    return rem > 0 ? rem : 0;
  }
  if(b.remaining_chars != null && b.remaining_chars !== ''){
    const rem = Number(b.remaining_chars);
    if(Number.isFinite(rem) && rem >= 0) return rem;
  }
  return null;
}
function fmtEta(remainingChars, speedCph){
  const rem = Number(remainingChars);
  const cph = Number(speedCph);
  if(!Number.isFinite(rem) || rem <= 0 || !Number.isFinite(cph) || cph <= 0) return null;
  const hours = rem / cph;
  if(hours < 1){
    const mins = Math.max(1, Math.round(hours * 60));
    if(mins >= 60) return '~1.0 h left';
    return `~${mins}m left`;
  }
  return `~${hours.toFixed(1)} h left`;
}
function bucketLogsHref(b){
  const sk = b && typeof b.series_key === 'string' ? b.series_key.trim() : '';
  if(sk) return '/logs?series_key=' + encodeURIComponent(sk);
  const title = b && typeof b.title === 'string' ? b.title.trim() : '';
  if(title) return '/logs?q=' + encodeURIComponent(title);
  return '/logs';
}
function bucketPendingTotal(b){
  if(!b) return 0;
  const pendingChars = Number(b.pending_chars != null ? b.pending_chars : (b.unlogged_chars || 0)) || 0;
  const notChars = Number(b.not_on_tadoku_chars != null
    ? b.not_on_tadoku_chars
    : ((Number(b.tadoku_awaiting_chars) || 0) + pendingChars)) || 0;
  return Math.max(0, pendingChars, notChars);
}
function computeTotalPendingChars(d){
  if(!d) return 0;
  if(d.total_not_on_tadoku_chars != null){
    return Math.max(0, Number(d.total_not_on_tadoku_chars) || 0);
  }
  const awaiting = Number(d.total_tadoku_awaiting_chars) || 0;
  const unlogged = Number(
    d.total_unlogged_chars != null ? d.total_unlogged_chars : d.total_pending_chars
  ) || 0;
  if(awaiting > 0 || unlogged > 0) return awaiting + unlogged;
  const buckets = Array.isArray(d.buckets) ? d.buckets : [];
  return buckets.reduce((acc, b) => acc + bucketPendingTotal(b), 0);
}
function parsePositiveInt(raw){
  const s = String(raw ?? '').trim();
  if(!/^\d+$/.test(s)) return null;
  const n = Number(s);
  if(!Number.isFinite(n) || !Number.isInteger(n) || n < 1) return null;
  return n;
}
function parseNonNegativeNum(raw){
  const s = String(raw ?? '').trim();
  if(!s) return null;
  const n = Number(s);
  if(!Number.isFinite(n) || n < 0) return null;
  return n;
}
function filterReadingBuckets(buckets, filter){
  const list = Array.isArray(buckets) ? buckets : [];
  const q = String((filter && filter.query) || '').trim().toLowerCase();
  const pendingOnly = !!(filter && filter.pendingOnly);
  return list.filter(b => {
    if(pendingOnly && bucketPendingTotal(b) <= 0) return false;
    if(q){
      const title = String((b && b.title) || '').toLowerCase();
      if(!title.includes(q)) return false;
    }
    return true;
  });
}
function setReadingMsg(t, kind){
  const el = document.getElementById('reading-msg');
  if(!el) return;
  el.textContent = t || '';
  el.className = kind ? ('reading-msg ' + kind) : 'reading-msg';
}
function setReadingFormErr(id, msg){
  const el = document.getElementById(id);
  if(!el) return;
  if(msg){
    el.textContent = msg;
    el.hidden = false;
  } else {
    el.textContent = '';
    el.hidden = true;
  }
}
function setReadingBtnBusy(btn, busyText){
  if(!btn) return null;
  if(btn.dataset && btn.dataset.busy === '1') return false;
  const prevText = btn.textContent;
  const prevDisabled = !!btn.disabled;
  if(btn.dataset) btn.dataset.busy = '1';
  btn.disabled = true;
  if(typeof btn.setAttribute === 'function') btn.setAttribute('aria-busy', 'true');
  if(busyText) btn.textContent = busyText;
  return () => {
    if(btn.dataset) btn.dataset.busy = '';
    if(typeof btn.removeAttribute === 'function') btn.removeAttribute('aria-busy');
    btn.textContent = prevText;
    btn.disabled = prevDisabled;
  };
}

let _readingLastData = null;
let _readingLoadedOnce = false;
let _readingTotalPending = 0;
let _readingLogAllBusy = false;
let _readingPrefsBusy = false;
let _readingDailyBusy = false;
let _readingSearchTimer = null;
const _readingFilter = { query: '', pendingOnly: false };

function updateLogAllButton(totalPending){
  _readingTotalPending = Math.max(0, Number(totalPending) || 0);
  const btn = document.getElementById('btn-log-all');
  if(!btn || _readingLogAllBusy) return;
  if(_readingTotalPending <= 0 && btn.dataset && btn.dataset.armed === '1'){
    btn.dataset.armed = '';
    if(btn.classList) btn.classList.remove('is-armed-ok');
  }
  const label = _readingTotalPending > 0
    ? `Log all pending (${fmtChars(_readingTotalPending)} chars)`
    : 'Log all pending (0)';
  if(!btn.dataset || btn.dataset.armed !== '1'){
    btn.textContent = label;
  }
  if(btn.dataset) btn.dataset.prev = label;
  const disabled = _readingTotalPending <= 0;
  btn.disabled = disabled;
  if(typeof btn.setAttribute === 'function'){
    btn.setAttribute('aria-disabled', disabled ? 'true' : 'false');
  }
}

function readingSkeletonHtml(){
  return `<div class="reading-skeleton" role="status" aria-label="Loading books">
    <div class="reading-skel-card">
      <div class="reading-skel-line reading-skel-title"></div>
      <div class="reading-skel-metrics">
        <div class="reading-skel-block"></div>
        <div class="reading-skel-block"></div>
        <div class="reading-skel-block"></div>
      </div>
    </div>
    <div class="reading-skel-card">
      <div class="reading-skel-line reading-skel-title"></div>
      <div class="reading-skel-metrics">
        <div class="reading-skel-block"></div>
        <div class="reading-skel-block"></div>
        <div class="reading-skel-block"></div>
      </div>
    </div>
  </div>`;
}

function renderReadingSkeleton(){
  const root = document.getElementById('bucket-list');
  if(!root) return;
  if(typeof root.setAttribute === 'function') root.setAttribute('aria-busy', 'true');
  root.innerHTML = readingSkeletonHtml();
}

function renderReadingError(errMsg){
  const root = document.getElementById('bucket-list');
  const detail = String(errMsg || 'Could not load reading data');
  const subEl = document.getElementById('reading-sub');
  if(subEl) subEl.textContent = 'Hoshi · failed to load';
  setReadingMsg('Failed: ' + detail, 'err');
  if(!root) return;
  if(typeof root.setAttribute === 'function') root.setAttribute('aria-busy', 'false');
  root.innerHTML = `<div class="reading-error-banner" role="alert">
    <div class="reading-error-text">
      <strong>Could not load reading data</strong>
      <span>${esc(detail)}</span>
    </div>
    <button type="button" class="secondary" id="btn-reading-retry">Retry</button>
  </div>`;
  const retryBtn = (root.querySelector && root.querySelector('#btn-reading-retry'))
    || document.getElementById('btn-reading-retry');
  if(retryBtn && typeof retryBtn.addEventListener === 'function'){
    retryBtn.addEventListener('click', () => loadReading({ background: false }));
  }
}

function clearReadingFilter(opts){
  if(_readingSearchTimer){
    clearTimeout(_readingSearchTimer);
    _readingSearchTimer = null;
  }
  _readingFilter.query = '';
  _readingFilter.pendingOnly = false;
  const searchEl = document.getElementById('reading-search');
  if(searchEl){
    searchEl.value = '';
    if(opts && opts.focusSearch && typeof searchEl.focus === 'function'){
      searchEl.focus();
    }
  }
  const pendingBtn = document.getElementById('reading-pending-only');
  if(pendingBtn){
    if(typeof pendingBtn.setAttribute === 'function') pendingBtn.setAttribute('aria-pressed', 'false');
    if(pendingBtn.classList) pendingBtn.classList.remove('active');
  }
  applyReadingFilter();
}

function applyReadingFilter(){
  if(_readingLastData){
    paintBuckets(_readingLastData);
  }
}

const _openDrawers = new Set();
function captureOpenDrawers(){
  const root = document.getElementById('bucket-list');
  if(!root || !root.querySelectorAll) return;
  root.querySelectorAll('details[data-drawer]').forEach(el => {
    const key = el.dataset.drawer;
    if(!key) return;
    if(el.open) _openDrawers.add(key);
    else _openDrawers.delete(key);
  });
}

function tickIdleCountdowns(){
  const now = Date.now();
  if(!document.querySelectorAll) return;
  document.querySelectorAll('[data-idle-until]').forEach(el => {
    const until = Number(el.dataset.idleUntil)||0;
    const rem = Math.max(0, (until - now) / 1000);
    el.textContent = rem > 0
      ? ('Auto-submit in ' + fmtReadingCountdown(rem))
      : 'Auto-submit due';
  });
}

function paintPrefs(d){
  const mode = (d.log_mode||'manual');
  const modeEl = document.getElementById('pref-mode');
  const thrEl = document.getElementById('pref-threshold');
  const idleEl = document.getElementById('pref-idle');
  if(modeEl && modeEl.querySelectorAll){
    modeEl.querySelectorAll('[data-mode]').forEach(btn=>{
      const on = btn.dataset.mode === mode || (mode==='manual' && btn.dataset.mode==='pending');
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }
  if(thrEl && document.activeElement !== thrEl) thrEl.value = d.min_submit_characters||500;
  if(idleEl && document.activeElement !== idleEl){
    idleEl.value = d.auto_submit_idle_minutes!=null ? d.auto_submit_idle_minutes : 30;
  }
}

function paintDailyPrefs(d){
  const enEl = document.getElementById('pref-daily-enabled');
  const hrEl = document.getElementById('pref-daily-hour');
  const metaEl = document.getElementById('pref-daily-meta');
  if(enEl && document.activeElement !== enEl){
    enEl.checked = !!d.auto_log_at_time_enabled;
  }
  if(hrEl && document.activeElement !== hrEl && d.auto_log_at_hour != null){
    hrEl.value = String(d.auto_log_at_hour);
  }
  if(metaEl){
    const parts = [];
    if(d.timezone) parts.push('TZ: ' + d.timezone);
    if(d.last_daily_log) parts.push('Last dump: ' + d.last_daily_log);
    metaEl.textContent = parts.join(' · ');
  }
}

function paintSummary(d){
  const el = document.getElementById('reading-summary');
  const notChars = computeTotalPendingChars(d);
  updateLogAllButton(notChars);
  const countEl = document.getElementById('reading-count');
  if (countEl) {
    countEl.textContent = notChars > 0 ? fmtChars(notChars) : '0';
    countEl.classList.toggle('zero', !(notChars > 0));
  }
  if (typeof openFoldIfWork === 'function') {
    openFoldIfWork('reading-fold', 'immersion.reading.open', notChars > 0);
  }
  const subEl = document.getElementById('reading-sub');
  if (subEl) {
    subEl.textContent = notChars > 0
      ? (fmtChars(notChars) + ' chars since last log')
      : 'Hoshi · nothing pending';
  }
  if(!el) return;
  const onChars = Number(d.total_tadoku_pushed_chars)||0;
  const notScore = Number(d.total_not_on_tadoku_score!=null
    ? d.total_not_on_tadoku_score
    : (d.total_tadoku_awaiting_score||0))||0;
  const onScore = Number(d.total_tadoku_pushed_score)||0;
  const progressChars = Number(d.total_progress_chars)||0;
  const progressLabel = d.total_progress_label || (fmtChars(progressChars) + ' chars');
  const buckets = d.buckets || [];
  const sumSecs = buckets.reduce((a, b) => a + (Number(b.pending_seconds)||0) + (Number(b.total_logged_seconds)||0), 0);
  const sumTrackedChars = buckets.reduce((a, b) => a + (Number(b.pending_chars)||0) + (Number(b.total_logged_chars)||0), 0);
  const avgSpeed = fmtSpeed(sumTrackedChars, sumSecs);
  const progressSub = avgSpeed
    ? `Avg ${avgSpeed} · ${fmtDuration(sumSecs)} tracked`
    : 'Where you are in your books';
  el.innerHTML = `
    <div class="reading-stat stat-progress">
      <div class="k">Progress</div>
      <div class="v">${esc(progressLabel)}</div>
      <div class="sub">${esc(progressSub)}</div>
    </div>
    <div class="reading-stat stat-not">
      <div class="k">Since last Tadoku log</div>
      <div class="v">${fmtChars(notChars)}</div>
      <div class="sub">≈ ${fmtScore(notScore)} pts · not on Tadoku yet</div>
    </div>
    <div class="reading-stat stat-on">
      <div class="k">On Tadoku</div>
      <div class="v">${fmtChars(onChars)}</div>
      <div class="sub">≈ ${fmtScore(onScore)} pts</div>
    </div>
  `;
  paintPrefs(d);
}

function renderSessionsDrawer(b){
  const sessions = Array.isArray(b.sessions) ? b.sessions : [];
  const logs = Array.isArray(b.logs) ? b.logs : [];
  const key = 'sessions-' + b.id;
  const openAttr = _openDrawers.has(key) ? ' open' : '';

  let pendingHtml = '';
  if(sessions.length){
    const rows = sessions.map(s => {
      const sp = fmtSpeed(s.chars, s.seconds);
      const tm = Number(s.seconds)||0 ? fmtDuration(s.seconds) : '—';
      return `<tr>
        <td>${esc(s.date_key||'—')}</td>
        <td class="num">+${fmtChars(s.chars)}</td>
        <td class="num">${esc(tm)}</td>
        <td class="num">${esc(sp || '—')}</td>
        <td class="note">${esc(s.notes||'')}</td>
      </tr>`;
    }).join('');
    pendingHtml = `
      <div class="drawer-section-title">Pending session fragments (${sessions.length})</div>
      <div class="session-table-wrap">
        <table class="session-table">
          <thead><tr><th>Day</th><th class="num">Chars</th><th class="num">Time</th><th class="num">Speed</th><th>Notes</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  } else {
    pendingHtml = `<div class="bucket-meta">No pending fragments.</div>`;
  }

  let logsHtml = '';
  if(logs.length){
    const rows = logs.slice().reverse().map(l => {
      const st = String(l.tadoku_status||'pending').toLowerCase();
      return `<tr>
        <td>${esc(l.date_key||'—')}</td>
        <td class="num">${fmtChars(l.chars)}</td>
        <td><span class="status-pill st-${esc(st)}">${esc(st)}</span></td>
        <td class="num">${fmtScore(l.tadoku_score_estimate)} pts</td>
        <td class="note">${esc(l.notes||'')}</td>
      </tr>`;
    }).join('');
    logsHtml = `
      <div class="drawer-section-title">Logged history (${logs.length})</div>
      <div class="session-table-wrap">
        <table class="session-table">
          <thead><tr><th>Day</th><th class="num">Chars</th><th>Tadoku</th><th class="num">Score</th><th>Notes</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  } else {
    logsHtml = `<div class="bucket-meta" style="margin-top:0.35rem">No formal logs yet.</div>`;
  }

  return `<details class="bucket-drawer" data-drawer="${esc(key)}"${openAttr}>
    <summary>Sessions &amp; history (${sessions.length} pending · ${logs.length} logged)</summary>
    ${pendingHtml}
    ${logsHtml}
  </details>`;
}

function renderEditDrawer(b, globalMin){
  const key = 'edit-' + b.id;
  const openAttr = _openDrawers.has(key) ? ' open' : '';
  const hasOverride = b.min_submit_characters_override != null;
  const overrideVal = hasOverride ? String(b.min_submit_characters_override) : '';
  return `<details class="bucket-drawer bucket-edit" data-drawer="${esc(key)}"${openAttr}>
    <summary>Book settings (rename / min chars)</summary>
    <form class="book-edit-form" data-act="save-book" data-id="${b.id}" novalidate>
      <label>Title
        <input type="text" name="title" value="${esc(b.title||'')}" required />
      </label>
      <label>Per-book min chars (blank = global ${fmtChars(globalMin)})
        <input type="number" name="min_submit_characters" min="1" step="1" placeholder="${esc(globalMin)}" value="${esc(overrideVal)}" />
      </label>
      <button type="submit" class="secondary">Save book</button>
      ${hasOverride ? `<button type="button" class="secondary" data-act="clear-min" data-id="${b.id}">Use global</button>` : ''}
      <div class="form-msg err book-edit-err" role="alert" aria-live="assertive" hidden></div>
    </form>
  </details>`;
}

function paintBuckets(d){
  const root = document.getElementById('bucket-list');
  if(!root) return;
  _readingLastData = d;
  if(typeof root.setAttribute === 'function') root.setAttribute('aria-busy', 'false');
  captureOpenDrawers();
  const buckets = Array.isArray(d && d.buckets) ? d.buckets : [];
  const globalMin = Number(d && d.min_submit_characters)||500;
  const countEl = document.getElementById('reading-filter-count');
  if(!buckets.length){
    if(countEl) countEl.textContent = '';
    root.innerHTML = `<div class="reading-empty">No books tracked yet.<br/>
      Sync Hoshi after you read on the Boox.</div>`;
    return;
  }
  const hasFilter = Boolean(_readingFilter.query.trim() || _readingFilter.pendingOnly);
  const filtered = filterReadingBuckets(buckets, _readingFilter);
  if(countEl){
    countEl.textContent = hasFilter ? `Showing ${filtered.length} of ${buckets.length}` : '';
  }
  if(!filtered.length){
    root.innerHTML = `<div class="reading-empty reading-filter-empty" role="status">
      <div>No books match the current filter.</div>
      <button type="button" class="secondary" id="btn-reading-clear-filter" data-act="clear-filter">Clear filter</button>
    </div>`;
    const clearBtn = (root.querySelector && root.querySelector('#btn-reading-clear-filter'))
      || document.getElementById('btn-reading-clear-filter');
    if(clearBtn && typeof clearBtn.addEventListener === 'function'){
      clearBtn.addEventListener('click', () => clearReadingFilter({ focusSearch: true }));
    }
    return;
  }
  const nowMs = Date.now();
  root.innerHTML = filtered.map(b => {
    const pendingChars = Number(b.pending_chars != null ? b.pending_chars : (b.unlogged_chars||0))||0;
    const notChars = Number(b.not_on_tadoku_chars!=null
      ? b.not_on_tadoku_chars
      : ((b.tadoku_awaiting_chars||0) + pendingChars))||0;
    const notScore = Number(b.not_on_tadoku_score)||0;
    const pushed = Number(b.tadoku_pushed_chars)||0;
    const onScore = Number(b.tadoku_pushed_score)||0;
    const loggedChars = Number(b.total_logged_chars)||0;
    const pendingSecs = Number(b.pending_seconds)||0;
    const loggedSecs = Number(b.total_logged_seconds)||0;
    const totalSecs = pendingSecs + loggedSecs;
    const totalCharsForSpeed = pendingChars + loggedChars;
    const overallSpeed = fmtSpeed(totalCharsForSpeed, totalSecs);
    const pendingSpeed = fmtSpeed(pendingChars, pendingSecs);
    const speedCph = bucketSpeedCph(b);
    const remChars = bucketRemainingChars(b);
    const etaText = fmtEta(remChars, speedCph);
    const logsHref = bucketLogsHref(b);
    const pos = b.position_chars!=null ? Number(b.position_chars) : null;
    const tot = b.book_total_chars ? Number(b.book_total_chars) : null;
    const pct = b.position_percent!=null ? Number(b.position_percent)
      : (pos!=null && tot ? Math.min(100, 100 * pos / tot) : null);

    const cls = ['bucket-card', notChars>0 ? 'has-not' : ''].filter(Boolean).join(' ');

    let progressLabel = '—';
    if(pos!=null && tot){
      progressLabel = `${fmtChars(pos)} / ${fmtChars(tot)}`;
      if(pct!=null) progressLabel += ` (${pct}%)`;
    } else if(pos!=null){
      progressLabel = fmtChars(pos) + ' chars';
    }

    const badges = [];
    if(b.waiting_idle && b.idle_remaining_seconds != null){
      const until = nowMs + Math.round(Number(b.idle_remaining_seconds) * 1000);
      badges.push(`<span class="bucket-badge badge-idle" data-idle-until="${until}">Auto-submit in ${esc(fmtReadingCountdown(b.idle_remaining_seconds))}</span>`);
    } else if(b.auto_ready){
      badges.push(`<span class="bucket-badge badge-ready">Auto-submit ready</span>`);
    }
    if(b.min_submit_characters_override != null){
      badges.push(`<span class="bucket-badge badge-custom">Min ${fmtChars(b.min_submit_characters_override)}</span>`);
    }
    badges.push(`<a class="bucket-logs-link" href="${esc(logsHref)}">View logs →</a>`);

    let speedVal = '—';
    let speedSub = 'No time tracked';
    if(overallSpeed){
      speedVal = overallSpeed;
      const parts = [fmtDuration(totalSecs) + ' total'];
      if(pendingSecs > 0 && loggedSecs > 0){
        parts.push(fmtDuration(pendingSecs) + ' pending');
      } else if(pendingSecs > 0 && pendingSpeed && pendingSpeed !== overallSpeed){
        parts.push('pending ' + pendingSpeed);
      }
      speedSub = parts.join(' · ');
    } else if(speedCph && speedCph > 0){
      speedVal = Math.round(speedCph).toLocaleString() + ' chars/hr';
      speedSub = 'Estimated pace';
    }

    let posHtml = '';
    if(tot && tot>0 && pos!=null){
      const nowPct = Math.max(0, Math.min(100, pct!=null ? pct : 100*pos/tot));
      const counted = pushed + notChars;
      let onPct = 0, notPct = 0;
      if(counted > 0){
        onPct = Math.min(nowPct, nowPct * (pushed / counted));
        notPct = Math.max(0, nowPct - onPct);
      } else {
        notPct = nowPct;
      }
      const barLabel = `${Math.round(nowPct)}% complete (${Math.round(onPct)}% on Tadoku, ${Math.round(notPct)}% since last log)`;
      posHtml = `
        <div class="pos-bar" role="img" aria-label="${esc(barLabel)}">
          ${onPct>0.05 ? `<i class="seg-on" style="width:${onPct}%"></i>` : ''}
          ${notPct>0.05 ? `<i class="seg-not" style="left:${onPct}%;width:${notPct}%"></i>` : ''}
        </div>
        <div class="pos-bar-legend">
          <span class="lg-on">On Tadoku</span>
          <span class="lg-not">Since last log</span>
        </div>`;
    }

    const actionBtns = [];
    if(notChars > 0){
      actionBtns.push(`<button type="button" class="primary" data-act="log-tadoku" data-id="${b.id}">
        Log to Tadoku · ${fmtChars(notChars)} chars
      </button>`);
    }
    if(pendingChars > 0){
      actionBtns.push(`<button type="button" class="secondary" data-act="log-local" data-id="${b.id}" title="Create a local log without immediately pushing to Tadoku">
        Log locally · ${fmtChars(pendingChars)}
      </button>`);
      actionBtns.push(`<button type="button" class="danger" data-act="discard-pending" data-id="${b.id}" data-chars="${Math.round(pendingChars)}" title="Discard pending buffer (clears bad/accidental spikes)">
        Discard pending
      </button>`);
    }

    const actions = actionBtns.length ? `
      <div class="bucket-actions">
        ${actionBtns.join('')}
      </div>
    ` : `
      <div class="bucket-meta">Nothing new to log — keep reading (or wait for auto min if enabled).</div>
    `;

    return `<article class="${cls}" data-bucket="${b.id}">
      <div class="bucket-head">
        <div class="bucket-title-row">
          <div class="bucket-title">${esc(b.title||'Untitled')}</div>
          <div class="bucket-badges">${badges.join('')}</div>
        </div>
        <div class="bucket-metrics">
          <div class="m">
            <span class="mk">Progress</span>
            <span class="mv progress">${esc(progressLabel)}</span>
            ${etaText ? `<span class="ms bucket-eta">${esc(etaText)}</span>` : ''}
          </div>
          <div class="m">
            <span class="mk">Since last Tadoku log</span>
            <span class="mv not">${fmtChars(notChars)}</span>
            <span class="ms">≈ ${fmtScore(notScore)} pts</span>
          </div>
          <div class="m">
            <span class="mk">On Tadoku</span>
            <span class="mv on">${fmtChars(pushed)}</span>
            <span class="ms">≈ ${fmtScore(onScore)} pts</span>
          </div>
          <div class="m">
            <span class="mk">Reading speed</span>
            <span class="mv">${esc(speedVal)}</span>
            <span class="ms">${esc(speedSub)}</span>
          </div>
        </div>
        ${posHtml}
      </div>
      <div class="bucket-body">
        ${actions}
        <div class="bucket-drawers">
          ${renderSessionsDrawer(b)}
          ${renderEditDrawer(b, globalMin)}
        </div>
      </div>
    </article>`;
  }).join('');

  if(!root.querySelectorAll) return;
  root.querySelectorAll('details[data-drawer]').forEach(el => {
    el.addEventListener('toggle', () => {
      const key = el.dataset.drawer;
      if(!key) return;
      if(el.open) _openDrawers.add(key);
      else _openDrawers.delete(key);
    });
  });

  root.querySelectorAll('[data-act="log-tadoku"]').forEach(btn => {
    btn.addEventListener('click', () => logToTadoku(Number(btn.dataset.id), btn));
  });
  root.querySelectorAll('[data-act="log-local"]').forEach(btn => {
    btn.addEventListener('click', () => logLocally(Number(btn.dataset.id), btn));
  });
  root.querySelectorAll('[data-act="discard-pending"]').forEach(btn => {
    btn.addEventListener('click', () => discardPending(Number(btn.dataset.id), btn));
  });
  root.querySelectorAll('form[data-act="save-book"]').forEach(form => {
    const titleInput = form.querySelector && form.querySelector('input[name="title"]');
    const errEl = form.querySelector && form.querySelector('.book-edit-err');
    if(titleInput && typeof titleInput.addEventListener === 'function'){
      titleInput._clearInvalidBound = true;
      titleInput.addEventListener('input', () => {
        if(typeof titleInput.removeAttribute === 'function') titleInput.removeAttribute('aria-invalid');
        if(errEl && !errEl.hidden){
          errEl.textContent = '';
          errEl.hidden = true;
        }
      });
    }
    form.addEventListener('submit', (ev) => {
      ev.preventDefault();
      saveBookSettings(Number(form.dataset.id), form);
    });
  });
  root.querySelectorAll('[data-act="clear-min"]').forEach(btn => {
    btn.addEventListener('click', () => clearBookMin(Number(btn.dataset.id), btn));
  });
}

function readingInteractionActive(host){
  if(!host) return false;
  if(host.querySelector && host.querySelector('.is-armed,[data-armed="1"],button[aria-busy="true"]')) return true;
  if(host.querySelector && host.querySelector('details.bucket-edit[open]')) return true;
  const ae = document.activeElement;
  if(ae && host.contains && host.contains(ae) && /^(INPUT|SELECT|BUTTON|TEXTAREA)$/i.test(ae.tagName)) return true;
  return false;
}

let _lastReadingDigest = '';
async function loadDailySettings(){
  try{
    const r = await fetch('/api/hoshi/daily-settings');
    if(!r.ok) return;
    const data = await r.json();
    paintDailyPrefs(data);
  }catch(_e){
    // Optional endpoint fallback handled silently
  }
}

async function loadReading(opts){
  const bg = !!(opts && opts.background);
  const preserveMsg = !!(opts && opts.preserveMsg);
  const host = document.getElementById('reading-fold') || (document.querySelector && document.querySelector('.page-reading'));
  if(bg && readingInteractionActive(host)) return;
  const root = document.getElementById('bucket-list');
  const hasErr = !!(root && root.querySelector && root.querySelector('.reading-error-banner'));
  const showLoading = !bg && (!_readingLoadedOnce || hasErr);
  if(showLoading) renderReadingSkeleton();
  if(!bg && !preserveMsg) setReadingMsg('Loading…');
  try{
    const r = await fetch('/api/hoshi/reading');
    if(!r.ok) throw new Error('HTTP '+r.status);
    const data = await r.json();
    if(bg && readingInteractionActive(host)) return;
    const digest = JSON.stringify(data);
    if(bg && _readingLoadedOnce && digest === _lastReadingDigest) return;
    _readingLoadedOnce = true;
    _lastReadingDigest = digest;
    _readingLastData = data;
    paintSummary(data);
    paintBuckets(data);
    if(!bg) loadDailySettings();
    if(!bg && !preserveMsg) setReadingMsg('');
  }catch(e){
    const errMsg = (e && e.message) ? e.message : String(e || 'Network error');
    if(!bg || !_readingLoadedOnce){
      renderReadingError(errMsg);
    } else {
      setReadingMsg('Failed: ' + errMsg, 'err');
    }
  }
}

async function savePrefs(partial, triggerBtn){
  if(_readingPrefsBusy) return;
  _readingPrefsBusy = true;
  const isModeToggle = Boolean(
    (triggerBtn && triggerBtn.dataset && triggerBtn.dataset.mode)
    || (partial && Object.prototype.hasOwnProperty.call(partial, 'log_mode'))
  );
  const modeGroup = isModeToggle ? document.getElementById('pref-mode') : null;
  const modeBtns = (modeGroup && typeof modeGroup.querySelectorAll === 'function')
    ? [...modeGroup.querySelectorAll('[data-mode]')]
    : [];
  let targetBtn = triggerBtn || null;
  if(!targetBtn){
    if(isModeToggle){
      const want = partial.log_mode === 'manual' ? 'pending' : partial.log_mode;
      targetBtn = modeBtns.find(b => b.dataset && (b.dataset.mode === partial.log_mode || b.dataset.mode === want)) || null;
    } else {
      targetBtn = document.getElementById('btn-save-prefs');
    }
  }
  const release = setReadingBtnBusy(targetBtn, isModeToggle ? null : 'Saving…');
  const siblingReleases = [];
  if(isModeToggle){
    for(const mb of modeBtns){
      if(mb === targetBtn) continue;
      const prevDisabled = !!mb.disabled;
      mb.disabled = true;
      siblingReleases.push(() => { mb.disabled = prevDisabled; });
    }
  }
  setReadingMsg('Saving…');
  try{
    const r = await fetch('/api/hoshi/settings', {
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify(partial),
    });
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || ('HTTP '+r.status));
    setReadingFormErr('reading-prefs-err', '');
    setReadingMsg('Saved', 'ok');
    await loadReading({preserveMsg: true});
  }catch(e){
    const msg = String((e && e.message) || e);
    setReadingFormErr('reading-prefs-err', msg);
    setReadingMsg(msg, 'err');
  }finally{
    _readingPrefsBusy = false;
    if(typeof release === 'function') release();
    for(const fn of siblingReleases) fn();
  }
}

function handleSavePrefsClick(){
  const thrEl = document.getElementById('pref-threshold');
  const idleEl = document.getElementById('pref-idle');
  const thr = parsePositiveInt(thrEl ? thrEl.value : '');
  if(thr === null){
    const msg = 'Auto min chars must be a whole number of at least 1.';
    setReadingFormErr('reading-prefs-err', msg);
    setReadingMsg(msg, 'err');
    if(thrEl && typeof thrEl.focus === 'function') thrEl.focus();
    return false;
  }
  const idle = parseNonNegativeNum(idleEl ? idleEl.value : '');
  if(idle === null){
    const msg = 'Idle minutes must be 0 or greater.';
    setReadingFormErr('reading-prefs-err', msg);
    setReadingMsg(msg, 'err');
    if(idleEl && typeof idleEl.focus === 'function') idleEl.focus();
    return false;
  }
  setReadingFormErr('reading-prefs-err', '');
  return savePrefs({
    min_submit_characters: thr,
    auto_submit_idle_minutes: idle,
  }, document.getElementById('btn-save-prefs'));
}

async function saveDailySettings(){
  if(_readingDailyBusy) return;
  const enEl = document.getElementById('pref-daily-enabled');
  const hrEl = document.getElementById('pref-daily-hour');
  const enabled = !!(enEl && enEl.checked);
  const hour = parseInt(hrEl ? hrEl.value : '4', 10);
  if(!Number.isInteger(hour) || hour < 0 || hour > 23){
    const msg = 'Daily dump hour must be 0–23.';
    setReadingFormErr('reading-daily-err', msg);
    setReadingMsg(msg, 'err');
    return;
  }
  setReadingFormErr('reading-daily-err', '');
  _readingDailyBusy = true;
  const btn = document.getElementById('btn-save-daily');
  const release = setReadingBtnBusy(btn, 'Saving…');
  setReadingMsg('Saving daily dump…');
  try{
    const r = await fetch('/api/hoshi/daily-settings', {
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({
        auto_log_at_time_enabled: enabled,
        auto_log_at_hour: hour,
      }),
    });
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || ('HTTP '+r.status));
    paintDailyPrefs(data);
    setReadingMsg(
      enabled ? `Daily dump saved (at ${fmtLocalHour(hour)} local)` : 'Daily dump disabled',
      'ok'
    );
  }catch(e){
    const msg = String((e && e.message) || e);
    setReadingFormErr('reading-daily-err', msg);
    setReadingMsg(msg, 'err');
  }finally{
    _readingDailyBusy = false;
    if(typeof release === 'function') release();
  }
}

async function logToTadoku(id, btn){
  const release = setReadingBtnBusy(btn, 'Logging…');
  if(release === false) return;
  setReadingMsg('Logging to Tadoku…');
  try{
    const r = await fetch(`/api/hoshi/buckets/${id}/log-to-tadoku`, {method:'POST'});
    const data = await r.json().catch(()=>({}));
    if(!r.ok && r.status !== 207){
      throw new Error(data.reason || data.detail || ('HTTP '+r.status));
    }
    const n = Number(data.chars_logged)||0;
    const failed = Number(data.failed)||0;
    if(failed>0){
      setReadingMsg(`Logged ${fmtChars(n)} chars; ${failed} log(s) failed to push`, 'err');
    } else if(n>0){
      setReadingMsg(`Logged ${fmtChars(n)} chars to Tadoku`, 'ok');
    } else {
      setReadingMsg(data.reason || 'Nothing to log', data.ok===false?'err':'ok');
    }
    await loadReading({preserveMsg: true});
    if(typeof window !== 'undefined' && typeof window.refreshNavInboxBadge === 'function') window.refreshNavInboxBadge();
  }catch(e){
    setReadingMsg(String((e && e.message) || e), 'err');
  } finally {
    if(typeof release === 'function') release();
  }
}

async function logLocally(id, btn){
  const release = setReadingBtnBusy(btn, 'Logging…');
  if(release === false) return;
  setReadingMsg('Logging locally…');
  try{
    const r = await fetch(`/api/hoshi/buckets/${id}/submit`, {method:'POST'});
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || data.reason || ('HTTP '+r.status));
    setReadingMsg(`Logged ${fmtChars(data.amount||0)} chars locally (log #${data.log_id})`, 'ok');
    await loadReading({preserveMsg: true});
    if(typeof window !== 'undefined' && typeof window.refreshNavInboxBadge === 'function') window.refreshNavInboxBadge();
  }catch(e){
    setReadingMsg(String((e && e.message) || e), 'err');
  }finally{
    if(typeof release === 'function') release();
  }
}

async function discardPending(id, btn){
  if(btn && btn.dataset && btn.dataset.busy === '1') return;
  if(btn && btn.dataset.armed !== '1'){
    btn.dataset.armed = '1';
    btn.dataset.prev = btn.textContent;
    const chars = btn.dataset.chars ? fmtChars(btn.dataset.chars) + ' ' : '';
    btn.textContent = `Confirm discard ${chars}chars?`;
    btn.classList.add('is-armed');
    setTimeout(()=>{
      if(btn.isConnected && btn.dataset.armed === '1'){
        btn.dataset.armed = '';
        btn.textContent = btn.dataset.prev || 'Discard pending';
        btn.classList.remove('is-armed');
      }
    }, 4500);
    return;
  }
  if(btn){
    btn.dataset.armed = '';
    btn.textContent = btn.dataset.prev || 'Discard pending';
    btn.classList.remove('is-armed');
  }
  const release = setReadingBtnBusy(btn, 'Discarding…');
  if(release === false) return;
  setReadingMsg('Discarding pending…');
  try{
    const r = await fetch(`/api/hoshi/buckets/${id}/discard`, {method:'POST'});
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || data.reason || ('HTTP '+r.status));
    setReadingMsg('Pending buffer discarded', 'ok');
    await loadReading({preserveMsg: true});
    if(typeof window !== 'undefined' && typeof window.refreshNavInboxBadge === 'function') window.refreshNavInboxBadge();
  }catch(e){
    setReadingMsg(String((e && e.message) || e), 'err');
  }finally{
    if(typeof release === 'function') release();
  }
}

async function saveBookSettings(id, form){
  const titleInput = form.querySelector('input[name="title"]');
  const minInput = form.querySelector('input[name="min_submit_characters"]');
  const submitBtn = form.querySelector('button[type="submit"]');
  const errEl = form.querySelector('.book-edit-err');
  const setBookErr = (msg) => {
    if(!errEl) return;
    errEl.textContent = msg || '';
    errEl.hidden = !msg;
  };
  if(titleInput && !titleInput._clearInvalidBound && typeof titleInput.addEventListener === 'function'){
    titleInput._clearInvalidBound = true;
    titleInput.addEventListener('input', () => {
      if(typeof titleInput.removeAttribute === 'function') titleInput.removeAttribute('aria-invalid');
      setBookErr('');
    });
  }
  const title = (titleInput?.value || '').trim();
  if(titleInput && title === ''){
    const msg = 'Book title cannot be blank';
    setBookErr(msg);
    setReadingMsg(msg, 'err');
    if(typeof titleInput.setAttribute === 'function') titleInput.setAttribute('aria-invalid', 'true');
    if(typeof titleInput.focus === 'function') titleInput.focus();
    return;
  }
  if(titleInput && typeof titleInput.removeAttribute === 'function'){
    titleInput.removeAttribute('aria-invalid');
  }
  const rawMin = (minInput?.value || '').trim();
  const payload = {};
  if(title) payload.title = title;
  if(rawMin === ''){
    payload.clear_min_submit = true;
  } else {
    const n = parsePositiveInt(rawMin);
    if(n === null){
      const msg = 'Per-book min chars must be a whole number of at least 1.';
      setBookErr(msg);
      setReadingMsg(msg, 'err');
      if(minInput && typeof minInput.focus === 'function') minInput.focus();
      return;
    }
    payload.min_submit_characters = n;
  }
  setBookErr('');
  const release = setReadingBtnBusy(submitBtn, 'Saving…');
  if(release === false) return;
  setReadingMsg('Saving book settings…');
  try{
    const r = await fetch(`/api/hoshi/buckets/${id}`, {
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify(payload),
    });
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || ('HTTP '+r.status));
    _openDrawers.delete('edit-' + id);
    setReadingMsg('Book settings saved', 'ok');
    await loadReading({preserveMsg: true});
  }catch(e){
    const msg = String((e && e.message) || e);
    setBookErr(msg);
    setReadingMsg(msg, 'err');
  }finally{
    if(typeof release === 'function') release();
  }
}

async function clearBookMin(id, btn){
  const release = setReadingBtnBusy(btn, 'Saving…');
  if(release === false) return;
  setReadingMsg('Resetting per-book min…');
  try{
    const r = await fetch(`/api/hoshi/buckets/${id}`, {
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({clear_min_submit: true}),
    });
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || ('HTTP '+r.status));
    setReadingMsg('Using global min threshold', 'ok');
    await loadReading({preserveMsg: true});
  }catch(e){
    setReadingMsg(String((e && e.message) || e), 'err');
  }finally{
    if(typeof release === 'function') release();
  }
}

async function pollHoshi(){
  const btn = document.getElementById('btn-poll');
  const release = setReadingBtnBusy(btn, 'Syncing…');
  if(release === false) return;
  setReadingMsg('Syncing Hoshi…');
  if(typeof setMsg==='function') setMsg('Syncing Hoshi…');
  try{
    const r = await fetch('/api/hoshi/sync', {method:'POST'});
    const data = await r.json().catch(()=>({}));
    if(!r.ok && !data.ok) throw new Error(data.reason || data.detail || ('HTTP '+r.status));
    const parts = [];
    if(data.chars_bucketed) parts.push(`+${fmtChars(data.chars_bucketed)} new`);
    if(data.skipped_reread) parts.push('re-reads ignored');
    const msg = parts.length ? parts.join(' · ') : (data.reason || 'Up to date');
    setReadingMsg(msg, data.ok===false?'err':'ok');
    if(typeof setMsg==='function') setMsg('hoshi: '+msg);
    await loadReading({preserveMsg: true});
  }catch(e){
    setReadingMsg(String((e && e.message) || e), 'err');
    if(typeof setMsg==='function') setMsg('hoshi: '+((e && e.message) || e));
  }finally{
    if(typeof release === 'function') release();
  }
}

async function logAllToTadoku(){
  const btn = document.getElementById('btn-log-all');
  if(_readingTotalPending <= 0 || _readingLogAllBusy) return;
  if(btn && btn.dataset.armed !== '1'){
    btn.dataset.armed = '1';
    btn.dataset.prev = btn.textContent;
    btn.textContent = `Confirm log all (${fmtChars(_readingTotalPending)} chars)?`;
    btn.classList.add('is-armed-ok');
    setTimeout(()=>{
      if(btn.isConnected && btn.dataset.armed === '1'){
        btn.dataset.armed = '';
        btn.textContent = btn.dataset.prev || 'Log all pending (0)';
        btn.classList.remove('is-armed-ok');
      }
    }, 4500);
    return;
  }
  _readingLogAllBusy = true;
  if(btn){
    btn.dataset.armed = '';
    btn.classList.remove('is-armed-ok');
    btn.disabled = true;
    if(typeof btn.setAttribute === 'function') btn.setAttribute('aria-busy', 'true');
    btn.textContent = 'Logging…';
  }
  setReadingMsg('Logging all to Tadoku…');
  try{
    const r = await fetch('/api/hoshi/log-all-to-tadoku', {method:'POST'});
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || data.reason || ('HTTP '+r.status));
    setReadingMsg(`Logged ${fmtChars(data.chars_logged||0)} chars across ${data.books||0} book(s)`, 'ok');
    await loadReading({preserveMsg: true});
    if(typeof window !== 'undefined' && typeof window.refreshNavInboxBadge === 'function') window.refreshNavInboxBadge();
  }catch(e){
    setReadingMsg(String((e && e.message) || e), 'err');
  }finally{
    _readingLogAllBusy = false;
    if(btn && typeof btn.removeAttribute === 'function') btn.removeAttribute('aria-busy');
    updateLogAllButton(_readingTotalPending);
  }
}

function bindReadingPanel(){
  if (window._readingBound) return;
  window._readingBound = true;
  document.getElementById('btn-poll')?.addEventListener('click', pollHoshi);
  document.getElementById('btn-log-all')?.addEventListener('click', logAllToTadoku);
  document.getElementById('btn-refresh')?.addEventListener('click', () => loadReading());
  const searchEl = document.getElementById('reading-search');
  if(searchEl){
    searchEl.addEventListener('input', () => {
      if(_readingSearchTimer) clearTimeout(_readingSearchTimer);
      _readingSearchTimer = setTimeout(() => {
        _readingSearchTimer = null;
        _readingFilter.query = searchEl.value || '';
        applyReadingFilter();
      }, 120);
    });
    searchEl.addEventListener('keydown', (ev) => {
      if(ev.key === 'Escape'){
        if(_readingSearchTimer){
          clearTimeout(_readingSearchTimer);
          _readingSearchTimer = null;
        }
        if(searchEl.value || _readingFilter.query){
          ev.preventDefault();
        }
        searchEl.value = '';
        _readingFilter.query = '';
        applyReadingFilter();
      }
    });
  }
  const pendingBtn = document.getElementById('reading-pending-only');
  if(pendingBtn){
    pendingBtn.addEventListener('click', () => {
      _readingFilter.pendingOnly = !_readingFilter.pendingOnly;
      pendingBtn.setAttribute('aria-pressed', _readingFilter.pendingOnly ? 'true' : 'false');
      pendingBtn.classList.toggle('active', _readingFilter.pendingOnly);
      applyReadingFilter();
    });
  }
  document.getElementById('pref-mode')?.addEventListener('click', (ev) => {
    const btn = ev.target && typeof ev.target.closest === 'function'
      ? ev.target.closest('[data-mode]')
      : (ev.target && ev.target.dataset && ev.target.dataset.mode ? ev.target : null);
    if(!btn || btn.disabled) return;
    const mode = btn.dataset.mode === 'pending' ? 'manual' : btn.dataset.mode;
    savePrefs({log_mode: mode}, btn);
  });
  document.getElementById('btn-save-prefs')?.addEventListener('click', handleSavePrefsClick);
  document.getElementById('pref-threshold')?.addEventListener('input', () => {
    setReadingFormErr('reading-prefs-err', '');
  });
  document.getElementById('pref-idle')?.addEventListener('input', () => {
    setReadingFormErr('reading-prefs-err', '');
  });
  document.getElementById('pref-daily-enabled')?.addEventListener('change', () => {
    saveDailySettings();
  });
  document.getElementById('pref-daily-hour')?.addEventListener('change', () => {
    setReadingFormErr('reading-daily-err', '');
  });
  document.getElementById('btn-save-daily')?.addEventListener('click', () => {
    saveDailySettings();
  });
  if(!window._readingIdleTicker){
    window._readingIdleTicker = setInterval(tickIdleCountdowns, 1000);
  }
  loadReading();
  loadDailySettings();
}
document.addEventListener('DOMContentLoaded', () => {
  if (document.getElementById('reading-summary') || document.getElementById('bucket-list')) {
    bindReadingPanel();
  }
});
"""


def _reading_hour_label(hour: int) -> str:
    if hour == 0:
        return "12:00 AM"
    if hour < 12:
        return f"{hour}:00 AM"
    if hour == 12:
        return "12:00 PM"
    return f"{hour - 12}:00 PM"


def _reading_hour_options_html(default_hour: int = 4) -> str:
    parts = []
    for h in range(24):
        sel = " selected" if h == default_hour else ""
        parts.append(f'<option value="{h}"{sel}>{_reading_hour_label(h)}</option>')
    return "\n          ".join(parts)


def reading_panel_html(*, compact: bool = False) -> str:
    """Shared reading body for full page and Inbox fold (IDs for READING_JS)."""
    help_html = ""
    if not compact:
        help_html = """
  <p class="reading-help">
    <strong>Since last Tadoku log</strong> is everything not yet on tadoku.app.
    <strong>Log to Tadoku</strong> forces a manual log of that total (ignores auto min);
    <strong>Log locally</strong> creates a local log without immediately pushing;
    <strong>Discard pending</strong> drops corrupt/accidental pending spikes.
  </p>"""
    tools_link = (
        '<a class="chip" href="/reading">Full page</a>'
        if compact
        else '<a class="chip reading-fushi-link" href="/fushi-staging">Fushi staging →</a>'
    )
    hour_options = _reading_hour_options_html(default_hour=4)
    return f"""
{help_html}
  <div class="reading-toolbar">
    {"" if compact else '<button type="button" class="primary" id="btn-poll">Sync Hoshi</button>'}
    <button type="button" class="secondary" id="btn-log-all" disabled aria-disabled="true">Log all pending (0)</button>
    <button type="button" class="secondary" id="btn-refresh">Refresh</button>
    {tools_link}
  </div>
  <div id="reading-msg" class="reading-msg" role="status" aria-live="polite"></div>
  <div class="reading-summary" id="reading-summary"></div>
  <div class="reading-filter-bar" id="reading-filter-bar">
    <input type="search" id="reading-search" class="reading-search" placeholder="Filter books…" aria-label="Filter books" autocomplete="off"/>
    <button type="button" class="secondary reading-filter-toggle" id="reading-pending-only" aria-pressed="false">Pending only</button>
    <span class="reading-filter-count" id="reading-filter-count" aria-live="polite"></span>
  </div>
  <div id="bucket-list" aria-busy="true">
    <div class="reading-skeleton" role="status" aria-label="Loading books">
      <div class="reading-skel-card">
        <div class="reading-skel-line reading-skel-title"></div>
        <div class="reading-skel-metrics">
          <div class="reading-skel-block"></div>
          <div class="reading-skel-block"></div>
          <div class="reading-skel-block"></div>
        </div>
      </div>
      <div class="reading-skel-card">
        <div class="reading-skel-line reading-skel-title"></div>
        <div class="reading-skel-metrics">
          <div class="reading-skel-block"></div>
          <div class="reading-skel-block"></div>
          <div class="reading-skel-block"></div>
        </div>
      </div>
    </div>
  </div>

  <details class="adv-details">
    <summary>Auto log &amp; daily dump settings</summary>
    <div class="prefs-bar" id="prefs-bar">
      <div>
        <div style="font-size:0.78rem;color:var(--muted);font-weight:600;margin-bottom:0.25rem">Mode</div>
        <div class="mode-toggle" id="pref-mode" role="group" aria-label="Auto log mode">
          <button type="button" data-mode="pending" aria-pressed="false">Manual only</button>
          <button type="button" data-mode="auto" aria-pressed="false">Auto after min</button>
        </div>
      </div>
      <label>Auto min chars
        <input type="number" min="1" id="pref-threshold" value="500"/>
      </label>
      <label>Idle minutes (auto)
        <input type="number" min="0" step="1" id="pref-idle" value="30"/>
      </label>
      <button type="button" class="secondary" id="btn-save-prefs">Save</button>
    </div>
    <div id="reading-prefs-err" class="form-msg err" role="alert" aria-live="assertive" hidden></div>
    <div class="prefs-bar" id="daily-prefs-bar">
      <label class="check-inline">
        <input type="checkbox" id="pref-daily-enabled"/>
        <span>Daily dump (log all pending once/day)</span>
      </label>
      <label for="pref-daily-hour">Time (local)
        <select id="pref-daily-hour" aria-label="Daily dump local hour">
          {hour_options}
        </select>
      </label>
      <button type="button" class="secondary" id="btn-save-daily">Save daily dump</button>
      <span class="daily-meta" id="pref-daily-meta"></span>
    </div>
    <div id="reading-daily-err" class="form-msg err" role="alert" aria-live="assertive" hidden></div>
  </details>
"""


def reading_fold_html(*, default_open: bool = False) -> str:
    """Inbox fold wrapping Hoshi reading panel."""
    open_attr = " open" if default_open else ""
    return f"""
<details class="fold fold-reading fold-quiet" id="reading-fold"{open_attr}>
  <summary>
    <span class="chev">▶</span>
    Reading
    <span class="count-badge zero" id="reading-count">0</span>
    <span class="sub" id="reading-sub">Hoshi · Tadoku gap</span>
  </summary>
  <div class="fold-body page-reading">
    {reading_panel_html(compact=True)}
  </div>
</details>
"""


def reading_page() -> str:
    from app.web.pages import _shell

    body = f"""
<main id="main" class="page page-narrow page-reading" tabindex="-1">
  <header class="mast">
    <h1>Reading</h1>
    <div class="meta">Hoshi character progress · reading speed · Tadoku gap</div>
  </header>
  {reading_panel_html(compact=False)}
</main>
<script>
{READING_JS}
</script>
"""
    return _shell(
        "Reading · Immersion Tracker",
        body,
        active="reading",
        extra_css=READING_CSS,
    )
