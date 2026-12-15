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
}
.bucket-drawer summary {
  cursor: pointer; font-size: 0.82rem; font-weight: 600; color: var(--muted);
  padding: 0.2rem 0;
}
.drawer-section-title {
  font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.04em;
  color: var(--muted); font-weight: 600; margin: 0.45rem 0 0.25rem;
}
.session-table {
  width: 100%; border-collapse: collapse; font-size: 0.8rem;
}
.session-table th, .session-table td {
  text-align: left; padding: 0.28rem 0.4rem;
  border-bottom: 1px solid var(--line);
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
.prefs-bar + .prefs-bar {
  border-top: 1px solid var(--line);
  margin-top: 0.45rem;
  padding-top: 0.55rem;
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
@media (max-width: 768px), (pointer: coarse) {
  .prefs-bar input[type=number],
  .book-edit-form input[type=text],
  .book-edit-form input[type=number] { font-size: 16px; min-height: var(--hit); }
  .mode-toggle button { min-height: var(--hit); }
}
"""

READING_JS = r"""
function esc(s){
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
function fmtCountdown(sec){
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
function setReadingMsg(t, kind){
  const el = document.getElementById('reading-msg');
  if(!el) return;
  el.textContent = t || '';
  el.className = kind ? ('reading-msg ' + kind) : 'reading-msg';
}

const _openDrawers = new Set();
function captureOpenDrawers(){
  const root = document.getElementById('bucket-list');
  if(!root) return;
  root.querySelectorAll('details[data-drawer]').forEach(el => {
    const key = el.dataset.drawer;
    if(!key) return;
    if(el.open) _openDrawers.add(key);
    else _openDrawers.delete(key);
  });
}

function tickIdleCountdowns(){
  const now = Date.now();
  document.querySelectorAll('[data-idle-until]').forEach(el => {
    const until = Number(el.dataset.idleUntil)||0;
    const rem = Math.max(0, (until - now) / 1000);
    el.textContent = rem > 0
      ? ('Auto-submit in ' + fmtCountdown(rem))
      : 'Auto-submit due';
  });
}

function paintPrefs(d){
  const mode = (d.log_mode||'manual');
  const modeEl = document.getElementById('pref-mode');
  const thrEl = document.getElementById('pref-threshold');
  const idleEl = document.getElementById('pref-idle');
  if(modeEl){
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
    hrEl.value = d.auto_log_at_hour;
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
  const notChars = Number(d.total_not_on_tadoku_chars!=null
    ? d.total_not_on_tadoku_chars
    : ((d.total_tadoku_awaiting_chars||0) + (d.total_unlogged_chars||0)))||0;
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
      <table class="session-table">
        <thead><tr><th>Day</th><th class="num">Chars</th><th class="num">Time</th><th class="num">Speed</th><th>Notes</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>`;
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
      <table class="session-table">
        <thead><tr><th>Day</th><th class="num">Chars</th><th>Tadoku</th><th class="num">Score</th><th>Notes</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>`;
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
    <form class="book-edit-form" data-act="save-book" data-id="${b.id}">
      <label>Title
        <input type="text" name="title" value="${esc(b.title||'')}" required />
      </label>
      <label>Per-book min chars (blank = global ${fmtChars(globalMin)})
        <input type="number" name="min_submit_characters" min="1" step="1" placeholder="${esc(globalMin)}" value="${esc(overrideVal)}" />
      </label>
      <button type="submit" class="secondary">Save book</button>
      ${hasOverride ? `<button type="button" class="secondary" data-act="clear-min" data-id="${b.id}">Use global</button>` : ''}
    </form>
  </details>`;
}

function paintBuckets(d){
  const root = document.getElementById('bucket-list');
  if(!root) return;
  captureOpenDrawers();
  const buckets = d.buckets||[];
  const globalMin = Number(d.min_submit_characters)||500;
  if(!buckets.length){
    root.innerHTML = `<div class="reading-empty">No books tracked yet.<br/>
      Sync Hoshi after you read on the Boox.</div>`;
    return;
  }
  const nowMs = Date.now();
  root.innerHTML = buckets.map(b => {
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
      badges.push(`<span class="bucket-badge badge-idle" data-idle-until="${until}">Auto-submit in ${esc(fmtCountdown(b.idle_remaining_seconds))}</span>`);
    } else if(b.auto_ready){
      badges.push(`<span class="bucket-badge badge-ready">Auto-submit ready</span>`);
    }
    if(b.min_submit_characters_override != null){
      badges.push(`<span class="bucket-badge badge-custom">Min ${fmtChars(b.min_submit_characters_override)}</span>`);
    }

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
      <div class="bucket-meta">Log to Tadoku pushes all unsubmitted chars; Log locally saves to your tracker/queue without pushing; Discard clears bad pending spikes.</div>
    ` : `
      <div class="bucket-meta">Nothing new to log — keep reading (or wait for auto min if enabled).</div>
    `;

    return `<article class="${cls}" data-bucket="${b.id}">
      <div class="bucket-head">
        <div class="bucket-title-row">
          <div class="bucket-title">${esc(b.title||'Untitled')}</div>
          ${badges.length ? `<div class="bucket-badges">${badges.join('')}</div>` : ''}
        </div>
        <div class="bucket-metrics">
          <div class="m">
            <span class="mk">Progress</span>
            <span class="mv progress">${esc(progressLabel)}</span>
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
    form.addEventListener('submit', (ev) => {
      ev.preventDefault();
      saveBookSettings(Number(form.dataset.id), form);
    });
  });
  root.querySelectorAll('[data-act="clear-min"]').forEach(btn => {
    btn.addEventListener('click', () => clearBookMin(Number(btn.dataset.id), btn));
  });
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
  const host = document.getElementById('reading-fold') || document.querySelector('.page-reading');
  if(bg && host){
    if(host.querySelector('.is-armed,[data-armed="1"]')) return;
    if(host.querySelector('details.bucket-edit[open]')) return;
    const ae = document.activeElement;
    if(ae && host.contains(ae) && /^(INPUT|SELECT|BUTTON|TEXTAREA)$/i.test(ae.tagName)) return;
  }
  if(!bg && !preserveMsg) setReadingMsg('Loading…');
  try{
    const r = await fetch('/api/hoshi/reading');
    if(!r.ok) throw new Error('HTTP '+r.status);
    const data = await r.json();
    const digest = JSON.stringify(data);
    if(bg && digest === _lastReadingDigest) return;
    _lastReadingDigest = digest;
    paintSummary(data);
    paintBuckets(data);
    if(!bg) loadDailySettings();
    if(!bg && !preserveMsg) setReadingMsg('');
  }catch(e){
    if(!bg) setReadingMsg('Failed: '+e.message, 'err');
  }
}

async function savePrefs(partial){
  setReadingMsg('Saving…');
  try{
    const r = await fetch('/api/hoshi/settings', {
      method:'PATCH',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify(partial),
    });
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || ('HTTP '+r.status));
    setReadingMsg('Saved', 'ok');
    await loadReading({preserveMsg: true});
  }catch(e){
    setReadingMsg(String(e.message||e), 'err');
  }
}

async function saveDailySettings(){
  const enEl = document.getElementById('pref-daily-enabled');
  const hrEl = document.getElementById('pref-daily-hour');
  const enabled = !!(enEl && enEl.checked);
  const hour = parseInt(hrEl?.value ?? '4', 10);
  if(isNaN(hour) || hour < 0 || hour > 23){
    setReadingMsg('Daily dump hour must be 0–23', 'err');
    return;
  }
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
      enabled ? `Daily dump saved (at ${String(hour).padStart(2,'0')}:00 local)` : 'Daily dump disabled',
      'ok'
    );
  }catch(e){
    setReadingMsg(String(e.message||e), 'err');
  }
}

async function logToTadoku(id, btn){
  if(btn) btn.disabled = true;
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
  }catch(e){
    setReadingMsg(String(e.message||e), 'err');
  } finally {
    if(btn) btn.disabled = false;
  }
}

async function logLocally(id, btn){
  if(btn) btn.disabled = true;
  setReadingMsg('Logging locally…');
  try{
    const r = await fetch(`/api/hoshi/buckets/${id}/submit`, {method:'POST'});
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || data.reason || ('HTTP '+r.status));
    setReadingMsg(`Logged ${fmtChars(data.amount||0)} chars locally (log #${data.log_id})`, 'ok');
    await loadReading({preserveMsg: true});
  }catch(e){
    setReadingMsg(String(e.message||e), 'err');
  }finally{
    if(btn) btn.disabled = false;
  }
}

async function discardPending(id, btn){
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
    btn.disabled = true;
  }
  setReadingMsg('Discarding pending…');
  try{
    const r = await fetch(`/api/hoshi/buckets/${id}/discard`, {method:'POST'});
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || data.reason || ('HTTP '+r.status));
    setReadingMsg('Pending buffer discarded', 'ok');
    await loadReading({preserveMsg: true});
  }catch(e){
    setReadingMsg(String(e.message||e), 'err');
  }finally{
    if(btn) btn.disabled = false;
  }
}

async function saveBookSettings(id, form){
  const titleInput = form.querySelector('input[name="title"]');
  const minInput = form.querySelector('input[name="min_submit_characters"]');
  const submitBtn = form.querySelector('button[type="submit"]');
  const title = (titleInput?.value || '').trim();
  const rawMin = (minInput?.value || '').trim();
  const payload = {};
  if(title) payload.title = title;
  if(rawMin === ''){
    payload.clear_min_submit = true;
  } else {
    const n = parseInt(rawMin, 10);
    if(isNaN(n) || n < 1){
      setReadingMsg('Per-book min chars must be ≥ 1', 'err');
      return;
    }
    payload.min_submit_characters = n;
  }
  if(submitBtn) submitBtn.disabled = true;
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
    setReadingMsg(String(e.message||e), 'err');
  }finally{
    if(submitBtn) submitBtn.disabled = false;
  }
}

async function clearBookMin(id, btn){
  if(btn) btn.disabled = true;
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
    setReadingMsg(String(e.message||e), 'err');
  }finally{
    if(btn) btn.disabled = false;
  }
}

async function pollHoshi(){
  const btn = document.getElementById('btn-poll');
  if(btn) btn.disabled = true;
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
    setReadingMsg(String(e.message||e), 'err');
    if(typeof setMsg==='function') setMsg('hoshi: '+(e.message||e));
  }finally{
    if(btn) btn.disabled = false;
  }
}

async function logAllToTadoku(){
  const btn = document.getElementById('btn-log-all');
  if(btn && btn.dataset.armed !== '1'){
    btn.dataset.armed = '1';
    btn.dataset.prev = btn.textContent;
    btn.textContent = 'Confirm log all?';
    btn.classList.add('is-armed-ok');
    setTimeout(()=>{
      if(btn.isConnected && btn.dataset.armed === '1'){
        btn.dataset.armed = '';
        btn.textContent = btn.dataset.prev || 'Log all to Tadoku';
        btn.classList.remove('is-armed-ok');
      }
    }, 4500);
    return;
  }
  if(btn){
    btn.dataset.armed = '';
    btn.textContent = btn.dataset.prev || 'Log all to Tadoku';
    btn.classList.remove('is-armed-ok');
    btn.disabled = true;
  }
  setReadingMsg('Logging all to Tadoku…');
  try{
    const r = await fetch('/api/hoshi/log-all-to-tadoku', {method:'POST'});
    const data = await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(data.detail || data.reason || ('HTTP '+r.status));
    setReadingMsg(`Logged ${fmtChars(data.chars_logged||0)} chars across ${data.books||0} book(s)`, 'ok');
    await loadReading({preserveMsg: true});
  }catch(e){
    setReadingMsg(String(e.message||e), 'err');
  }finally{
    if(btn) btn.disabled = false;
  }
}

function bindReadingPanel(){
  if (window._readingBound) return;
  window._readingBound = true;
  document.getElementById('btn-poll')?.addEventListener('click', pollHoshi);
  document.getElementById('btn-log-all')?.addEventListener('click', logAllToTadoku);
  document.getElementById('btn-refresh')?.addEventListener('click', () => loadReading());
  document.getElementById('pref-mode')?.addEventListener('click', (ev) => {
    const btn = ev.target.closest('[data-mode]');
    if(!btn) return;
    const mode = btn.dataset.mode === 'pending' ? 'manual' : btn.dataset.mode;
    savePrefs({log_mode: mode});
  });
  document.getElementById('btn-save-prefs')?.addEventListener('click', () => {
    const thr = parseInt(document.getElementById('pref-threshold')?.value||'500', 10);
    const idle = parseFloat(document.getElementById('pref-idle')?.value||'30');
    savePrefs({
      min_submit_characters: thr||500,
      auto_submit_idle_minutes: isNaN(idle)?30:idle,
    });
  });
  document.getElementById('pref-daily-enabled')?.addEventListener('change', () => {
    saveDailySettings();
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
    return f"""
{help_html}
  <div class="reading-toolbar">
    {"" if compact else '<button type="button" class="primary" id="btn-poll">Sync Hoshi</button>'}
    <button type="button" class="secondary" id="btn-log-all">Log all to Tadoku</button>
    <button type="button" class="secondary" id="btn-refresh">Refresh</button>
    {"<a class='chip' href='/reading'>Full page</a>" if compact else ""}
  </div>
  <div id="reading-msg" class="reading-msg" role="status" aria-live="polite"></div>
  <div class="reading-summary" id="reading-summary"></div>
  <div id="bucket-list"></div>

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
    <div class="prefs-bar" id="daily-prefs-bar">
      <label class="check-inline">
        <input type="checkbox" id="pref-daily-enabled"/>
        <span>Daily dump (log all pending once/day)</span>
      </label>
      <label>Local hour (0–23)
        <input type="number" min="0" max="23" step="1" id="pref-daily-hour" value="4"/>
      </label>
      <button type="button" class="secondary" id="btn-save-daily">Save daily dump</button>
      <span class="daily-meta" id="pref-daily-meta"></span>
    </div>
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
