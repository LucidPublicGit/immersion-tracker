"""Race / momentum page — CSS + client JS (inline, no build step)."""

MOMENTUM_CSS = """
/* ── Race / momentum page (Yoru Studio) ── */
.race-stamp {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  margin: 0 0 0.85rem;
  position: relative;
  overflow: hidden;
}
.race-stamp::before {
  content: "";
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 4px;
  background: var(--accent);
}
.race-stamp-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 0.75rem 1.25rem;
  padding: 0.9rem 1.05rem 0.7rem 1.2rem;
  align-items: flex-start;
}
.race-stamp-kicker {
  margin: 0 0 0.2rem;
  font-family: var(--mono);
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--accent);
}
.race-stamp h1 {
  font-family: var(--display);
  font-weight: 650;
  font-size: clamp(1.4rem, 2.6vw, 1.8rem);
  margin: 0 0 0.2rem;
  letter-spacing: -0.02em;
  line-height: 1.15;
}
.race-stamp .race-sub {
  margin: 0;
  font-size: 0.84rem;
  color: var(--muted);
  font-family: var(--mono);
}
.race-stamp-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 1.25rem;
  padding: 0.55rem 1.05rem 0.65rem 1.2rem;
  border-top: 1px solid var(--line);
  background: var(--panel-2);
  font-family: var(--mono);
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--ink-soft);
}
.race-stamp-meta b { color: var(--ink); font-size: 0.96rem; font-variant-numeric: tabular-nums; }
.race-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}
.race-actions .btn-refresh {
  padding: 0.45rem 0.95rem;
  min-height: 2.2rem;
}
.race-actions .cache-meta {
  font-family: var(--mono);
  font-size: 0.72rem;
  color: var(--muted);
}
.race-actions a.quiet {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--blue);
}

.race-scoreboard {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  margin-bottom: 0.9rem;
  overflow: hidden;
}
.race-scoreboard-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.4rem 1rem;
  padding: 0.65rem 0.95rem;
  background: var(--panel-2);
  color: var(--ink);
  border-bottom: 1px solid var(--line);
}
.race-scoreboard-head h2 {
  margin: 0;
  font-family: var(--display);
  font-size: 0.96rem;
  font-weight: 600;
}
.race-scoreboard-head .hint {
  font-family: var(--mono);
  font-size: 0.72rem;
  color: var(--muted);
}
.race-scoreboard-body { padding: 0.1rem 0; }
.sb-row {
  display: grid;
  grid-template-columns: 2.6rem minmax(0, 1fr) auto;
  gap: 0.55rem 0.85rem;
  align-items: center;
  padding: 0.62rem 0.95rem;
  border-bottom: 1px solid var(--line);
  cursor: pointer;
  transition: background 120ms ease;
}
.sb-row:last-child { border-bottom: 0; }
.sb-row:hover, .sb-row.hl { background: var(--paper-2); }
.sb-row.is-me {
  background: linear-gradient(90deg, rgba(45, 212, 191, 0.12), transparent 65%);
  box-shadow: inset 3px 0 0 var(--accent);
}
.sb-rank {
  font-family: var(--mono);
  font-weight: 700;
  font-size: 1.15rem;
  letter-spacing: -0.03em;
  font-variant-numeric: tabular-nums;
}
.sb-row.is-me .sb-rank { color: var(--accent); }
.sb-main { min-width: 0; }
.sb-name {
  font-weight: 700;
  font-size: 0.96rem;
  display: flex;
  align-items: center;
  gap: 0.45rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sb-you {
  font-family: var(--mono);
  font-size: 0.62rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  background: var(--accent);
  color: var(--accent-ink);
  padding: 0.12rem 0.36rem;
  border-radius: 4px;
  flex-shrink: 0;
}
.sb-bar-wrap {
  height: 8px;
  background: var(--paper-2);
  border: 1px solid var(--line);
  border-radius: 999px;
  margin-top: 0.38rem;
  overflow: hidden;
}
.sb-bar {
  height: 100%;
  background: linear-gradient(90deg, var(--accent), var(--blue));
  border-radius: 999px;
  min-width: 3px;
}
.sb-side { text-align: right; font-family: var(--mono); }
.sb-score {
  font-weight: 700;
  font-size: 1.15rem;
  letter-spacing: -0.03em;
  font-variant-numeric: tabular-nums;
}
.sb-pace {
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--muted);
  margin-top: 0.1rem;
}
.sb-pill {
  display: inline-block;
  font-size: 0.62rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 0.1rem 0.38rem;
  border-radius: 4px;
  border: 1px solid var(--line-strong);
  margin-top: 0.22rem;
}
.sb-pill.heating { background: var(--green-bg); color: var(--green); border-color: rgba(52, 211, 153, 0.35); }
.sb-pill.catching { background: var(--blue-bg); color: var(--blue); border-color: rgba(56, 189, 248, 0.35); }
.sb-pill.cooling, .sb-pill.idle { background: var(--red-bg); color: var(--red); border-color: rgba(251, 113, 133, 0.35); }
.sb-pill.steady { background: var(--panel-2); color: var(--muted); }
.race-you-line {
  padding: 0.6rem 0.95rem;
  border-bottom: 1px solid var(--line);
  background: rgba(45, 212, 191, 0.08);
  font-family: var(--mono);
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--ink);
}
.race-you-line[hidden] { display: none !important; }

/* Momentum columns */
.band-grid,
.band-grid-compact {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.75rem;
  margin-bottom: 0.9rem;
}
@media (max-width: 959px) {
  .band-grid, .band-grid-compact { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 640px) {
  .band-grid, .band-grid-compact { grid-template-columns: 1fr; }
}
.band {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  overflow: hidden;
  min-height: 0;
}
.band-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.55rem 0.75rem;
  border-bottom: 1px solid var(--line);
  background: var(--panel-2);
}
.band-head h2 {
  margin: 0;
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}
.band.heating .band-head { background: var(--green-bg); }
.band.cooling .band-head { background: var(--red-bg); }
.band.catching .band-head { background: var(--blue-bg); }
.band-head .hint {
  font-size: 0.7rem;
  color: var(--muted);
  font-weight: 600;
}
.band-body { padding: 0.35rem 0.5rem 0.5rem; }
.band-empty {
  padding: 0.95rem 0.75rem;
  color: var(--faint);
  font-size: 0.84rem;
  text-align: center;
}

.person-row {
  display: grid;
  grid-template-columns: auto 1fr auto;
  gap: 0.5rem;
  align-items: center;
  padding: 0.38rem 0.4rem;
  border-radius: var(--radius-inner);
  cursor: pointer;
  transition: background 0.12s ease;
}
.person-row:hover, .person-row.hl { background: var(--paper-2); }
.person-row.is-me {
  box-shadow: inset 3px 0 0 var(--accent);
  background: rgba(45, 212, 191, 0.08);
}
.person-row .av {
  width: 30px; height: 30px;
  border-radius: 6px;
  border: 1px solid var(--line-strong);
  object-fit: cover;
  background: var(--paper-2);
}
.person-row .who { min-width: 0; }
.person-row .name {
  font-weight: 700;
  font-size: 0.85rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.person-row .meta {
  font-size: 0.7rem;
  color: var(--muted);
  font-family: var(--mono);
}
.person-row .metric {
  text-align: right;
  font-family: var(--mono);
  font-weight: 700;
  font-size: 0.9rem;
  font-variant-numeric: tabular-nums;
}
.person-row .metric.pos { color: var(--green); }
.person-row .metric.neg { color: var(--red); }
.person-row.idle .metric { color: var(--amber) !important; }
.person-row .metric .unit {
  display: block;
  font-size: 0.65rem;
  font-weight: 600;
  color: var(--muted);
}

/* Loading & errors */
.race-skeleton {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  padding: 0.9rem 1rem;
  margin-bottom: 0.9rem;
}
.race-skeleton .sk-row {
  height: 2.4rem;
  margin-bottom: 0.45rem;
  border-radius: var(--radius-inner);
  background: linear-gradient(90deg, var(--paper-2) 25%, var(--panel-2) 50%, var(--paper-2) 75%);
  background-size: 200% 100%;
  animation: sk-shimmer 1.2s ease infinite;
  border: 1px solid var(--line);
}
.race-skeleton .sk-label {
  margin: 0.65rem 0 0;
  text-align: center;
  font-family: var(--mono);
  font-size: 0.8rem;
  color: var(--muted);
  font-weight: 600;
}
@keyframes sk-shimmer {
  0% { background-position: 100% 0; }
  100% { background-position: -100% 0; }
}
@media (prefers-reduced-motion: reduce) {
  .race-skeleton .sk-row { animation: none; }
}
.race-error {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.55rem 0.9rem;
  border: 1px solid rgba(251, 113, 133, 0.45);
  border-radius: var(--radius);
  background: var(--red-bg);
  color: #fecdd3;
  padding: 0.8rem 1rem;
  margin-bottom: 0.9rem;
  font-weight: 600;
}
.race-error-msg {
  flex: 1 1 14rem;
}
.btn-race-retry {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  min-width: 24px;
  padding: 0.3rem 0.75rem;
  border-radius: 6px;
  border: 1px solid rgba(251, 113, 133, 0.6);
  background: rgba(11, 14, 20, 0.55);
  color: #fff;
  font-family: var(--mono);
  font-size: 0.76rem;
  font-weight: 700;
  cursor: pointer;
}
.btn-race-retry:hover {
  border-color: #fda4af;
  background: rgba(11, 14, 20, 0.8);
}
.race-loading .spin {
  display: inline-block;
  width: 1rem; height: 1rem;
  border: 2px solid var(--line-strong);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: race-spin 0.7s linear infinite;
  vertical-align: -0.15rem;
  margin-right: 0.4rem;
}
@keyframes race-spin { to { transform: rotate(360deg); } }

/* Collapsible panels */
.race-panel-fold {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  margin-bottom: 0.85rem;
  overflow: hidden;
}
.race-panel-fold > summary {
  list-style: none;
  cursor: pointer;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem 0.75rem;
  padding: 0.65rem 0.95rem;
  font-family: var(--display);
  font-weight: 600;
  font-size: 0.94rem;
  background: var(--panel-2);
  color: var(--ink);
  user-select: none;
}
.race-panel-fold > summary::-webkit-details-marker { display: none; }
.race-panel-fold[open] > summary { border-bottom: 1px solid var(--line); }
.race-panel-fold > summary .hint {
  margin-left: auto;
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--muted);
}
.race-panel-fold .fold-inner { padding: 0; }

/* Chart panel */
.chart-panel { background: var(--panel); }
.chart-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem 1rem;
  padding: 0.6rem 0.85rem;
  border-bottom: 1px solid var(--line);
  background: var(--paper-2);
}
.chart-toolbar .spacer { flex: 1; }
.chart-toolbar label {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  margin: 0;
  font-size: 0.78rem;
  font-weight: 600;
  text-transform: none;
  letter-spacing: 0;
  color: var(--ink-soft);
}
.chart-toolbar select {
  width: auto;
  min-height: 2rem;
  font-size: 0.82rem;
  padding: 0.25rem 0.5rem;
}
.chart-mode-group {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem;
}
.chart-mode-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  min-width: 24px;
  padding: 0.24rem 0.6rem;
  border: 1px solid var(--line-strong);
  border-radius: 6px;
  background: var(--panel-2);
  color: var(--ink-soft);
  font-family: var(--mono);
  font-size: 0.74rem;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 120ms ease, color 120ms ease, background 120ms ease;
}
.chart-mode-btn:hover {
  border-color: var(--accent);
  color: var(--ink);
}
.chart-mode-btn.on {
  border-color: var(--accent);
  color: var(--ink);
  background: rgba(45, 212, 191, 0.14);
}
.chart-wrap {
  position: relative;
  height: min(38dvh, 340px);
  min-height: 240px;
  padding: 0.5rem 0.75rem 0.75rem;
  touch-action: pan-y;
}
.chart-wrap canvas {
  width: 100% !important;
  height: 100% !important;
  display: block;
  cursor: crosshair;
}
.chart-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 0.55rem;
  padding: 0 0.85rem 0.75rem;
  max-height: 5.5rem;
  overflow-y: auto;
}
.legend-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.22rem 0.5rem 0.22rem 0.28rem;
  min-height: 24px;
  min-width: 24px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--panel-2);
  font-size: 0.72rem;
  font-weight: 600;
  cursor: pointer;
  color: var(--ink-soft);
  max-width: 11rem;
}
.race-chart-summary {
  border-top: 1px solid var(--line);
  background: var(--paper-2);
}
.race-chart-summary > summary {
  list-style: none;
  cursor: pointer;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem 0.75rem;
  padding: 0.5rem 0.85rem;
  font-family: var(--mono);
  font-size: 0.76rem;
  font-weight: 600;
  color: var(--ink-soft);
}
.race-chart-summary > summary::-webkit-details-marker { display: none; }
.race-chart-summary > summary .hint {
  margin-left: auto;
  font-size: 0.7rem;
  color: var(--muted);
}
.race-chart-summary-wrap {
  overflow-x: auto;
  padding: 0 0.85rem 0.75rem;
}
table.race-summary-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.78rem;
  font-variant-numeric: tabular-nums;
}
table.race-summary-table th,
table.race-summary-table td {
  text-align: left;
  padding: 0.35rem 0.55rem;
  border-bottom: 1px solid var(--line);
}
table.race-summary-table th {
  font-family: var(--mono);
  font-size: 0.66rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
}
table.race-summary-table tr:last-child td { border-bottom: 0; }
.legend-chip img {
  width: 18px; height: 18px;
  border-radius: 50%;
  border: 1px solid var(--line);
  object-fit: cover;
  flex-shrink: 0;
}
.legend-chip .dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.legend-chip.on {
  border-color: var(--accent);
  color: var(--ink);
  background: var(--paper-2);
}
.legend-chip.off {
  color: var(--faint);
  background: var(--paper);
  border-style: dashed;
  border-color: var(--line-strong);
}
.legend-chip .nm {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.chart-tip {
  position: absolute;
  pointer-events: none;
  z-index: 5;
  background: var(--panel-2);
  color: var(--ink);
  border: 1px solid var(--line-strong);
  font-size: 0.76rem;
  padding: 0.45rem 0.65rem;
  border-radius: var(--radius-inner);
  box-shadow: var(--sheet-shadow);
  max-width: 230px;
  display: none;
  line-height: 1.4;
}
.chart-tip strong { display: block; margin-bottom: 0.15rem; color: var(--ink); }
.chart-tip .row { font-family: var(--mono); font-size: 0.72rem; color: var(--ink-soft); }

/* Standings table */
.table-panel { background: var(--panel); overflow: hidden; }
.table-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1rem;
  padding: 0.6rem 0.85rem;
  border-bottom: 1px solid var(--line);
  background: var(--paper-2);
}
.table-toolbar input[type="search"] {
  max-width: 18rem;
  min-height: 2.1rem;
  font-size: 0.82rem;
  padding: 0.35rem 0.6rem;
}
.table-scroll {
  overflow: auto;
  max-height: min(70dvh, 680px);
  -webkit-overflow-scrolling: touch;
  background:
    linear-gradient(to right, var(--panel) 25%, rgba(20, 26, 38, 0)) left center / 24px 100% no-repeat local,
    linear-gradient(to left, var(--panel) 25%, rgba(20, 26, 38, 0)) right center / 24px 100% no-repeat local,
    radial-gradient(farthest-side at 0 50%, rgba(0, 0, 0, 0.45), transparent) left center / 14px 100% no-repeat scroll,
    radial-gradient(farthest-side at 100% 50%, rgba(0, 0, 0, 0.45), transparent) right center / 14px 100% no-repeat scroll,
    var(--panel);
}
table.race-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
}
table.race-table th {
  text-align: left;
  font-size: 0.68rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted);
  padding: 0.55rem 0.65rem;
  border-bottom: 1px solid var(--line-strong);
  white-space: nowrap;
  background: var(--panel-2);
  position: sticky;
  top: 0;
  cursor: pointer;
  user-select: none;
}
table.race-table th:hover { color: var(--ink); }
table.race-table th.sorted { color: var(--accent); }
table.race-table th .th-sub {
  display: block;
  font-size: 0.62rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  text-transform: none;
  color: var(--faint);
  margin-top: 0.12rem;
  font-family: var(--mono);
}
table.race-table td {
  padding: 0.5rem 0.65rem;
  border-bottom: 1px solid var(--line);
  vertical-align: middle;
  font-variant-numeric: tabular-nums;
}
table.race-table tr:last-child td { border-bottom: 0; }
table.race-table tr {
  cursor: pointer;
  transition: background 0.1s ease;
}
table.race-table tr:hover, table.race-table tr.hl { background: var(--paper-2); }
table.race-table tr.hl td:first-child { box-shadow: inset 3px 0 0 var(--accent); }
.cell-user {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  min-width: 10rem;
}
.cell-user img {
  width: 30px; height: 30px;
  border-radius: 6px;
  border: 1px solid var(--line-strong);
  object-fit: cover;
  flex-shrink: 0;
}
.cell-user .nm { font-weight: 700; }
.cell-user .id {
  font-size: 0.68rem;
  color: var(--faint);
  font-family: var(--mono);
}
@media (max-width: 900px) {
  table.race-table th:nth-child(6),
  table.race-table td:nth-child(6),
  table.race-table th:nth-child(8),
  table.race-table td:nth-child(8),
  table.race-table th:nth-child(12),
  table.race-table td:nth-child(12),
  table.race-table th:nth-child(13),
  table.race-table td:nth-child(13) { display: none; }
}
@media (max-width: 700px) {
  table.race-table th:nth-child(3),
  table.race-table td:nth-child(3),
  table.race-table th:nth-child(9),
  table.race-table td:nth-child(9),
  table.race-table th:nth-child(10),
  table.race-table td:nth-child(10),
  table.race-table th:nth-child(11),
  table.race-table td:nth-child(11) { display: none; }
  .cell-user { min-width: 7.5rem; }
  table.race-table th, table.race-table td { padding: 0.45rem 0.45rem; }
}
.pos { color: var(--green); font-weight: 700; }
.neg { color: var(--red); font-weight: 700; }
.muted-cell { color: var(--muted); }

.pill {
  display: inline-block;
  font-size: 0.66rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  padding: 0.14rem 0.42rem;
  border-radius: 4px;
  border: 1px solid var(--line);
}
.pill.heating { background: var(--green-bg); color: var(--green); border-color: rgba(52, 211, 153, 0.35); }
.pill.cooling { background: var(--red-bg); color: var(--red); border-color: rgba(251, 113, 133, 0.35); }
.pill.steady { background: var(--paper-2); color: var(--muted); }
.pill.idle { background: var(--amber-bg); color: var(--amber); border-color: rgba(251, 191, 36, 0.35); }

.spark { display: block; width: 88px; height: 28px; }
.spark path { fill: none; stroke-width: 1.6; stroke-linejoin: round; stroke-linecap: round; }
.spark .fill { stroke: none; opacity: 0.15; }

/* Projection panel */
.project-panel { background: var(--panel); overflow: hidden; }
.project-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem 1rem;
  padding: 0.65rem 0.85rem;
  border-bottom: 1px solid var(--line);
  background: var(--paper-2);
}
.project-toolbar h2 {
  margin: 0;
  font-size: 0.92rem;
  font-weight: 700;
  font-family: var(--display);
}
.project-toolbar label {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  margin: 0;
  font-size: 0.78rem;
  font-weight: 600;
  text-transform: none;
  letter-spacing: 0;
  color: var(--ink-soft);
}
.project-toolbar select,
.project-toolbar input[type="number"] {
  width: auto;
  min-height: 2rem;
  font-size: 0.82rem;
  padding: 0.25rem 0.45rem;
}
.project-toolbar input[type="number"] {
  width: 4.5rem;
  font-family: var(--mono);
}
.project-toolbar .proj-summary {
  font-family: var(--mono);
  font-size: 0.75rem;
  color: var(--muted);
  margin-left: auto;
}
.project-body {
  display: grid;
  grid-template-columns: 1fr 1.1fr;
  gap: 0;
}
@media (max-width: 900px) {
  .project-body { grid-template-columns: 1fr; }
}
.project-podium {
  padding: 0.65rem 0.75rem;
  border-right: 1px solid var(--line);
}
@media (max-width: 900px) {
  .project-podium { border-right: 0; border-bottom: 1px solid var(--line); }
}
.project-podium .podium-head,
.project-movers .podium-head {
  font-size: 0.68rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted);
  margin: 0 0 0.45rem;
}
@media (max-width: 768px), (pointer: coarse) {
  .chart-toolbar select,
  .table-toolbar input[type="search"],
  .project-toolbar select,
  .project-toolbar input[type="number"] {
    font-size: 16px;
    min-height: var(--hit);
  }
  .legend-chip {
    min-height: var(--hit);
    padding: 0.35rem 0.65rem 0.35rem 0.4rem;
    font-size: 0.78rem;
  }
  .chart-legend { max-height: 8.5rem; }
}
.project-movers {
  padding: 0.65rem 0.75rem;
  max-height: 14rem;
  overflow-y: auto;
}
.delta-up { color: var(--green); font-weight: 700; }
.delta-down { color: var(--red); font-weight: 700; }
.delta-flat { color: var(--muted); }
.proj-rank { font-family: var(--mono); font-weight: 700; }
table.race-table th.proj-col,
table.race-table td.proj-col {
  background: color-mix(in srgb, var(--blue-bg) 45%, transparent);
}
table.race-table tr.is-me {
  background: linear-gradient(90deg, rgba(45, 212, 191, 0.10), transparent 65%);
}
table.race-table tr.is-me td:first-child {
  box-shadow: inset 3px 0 0 var(--accent);
}

/* Active highlight bar inside Scoreboard */
.race-hl-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.45rem 0.75rem;
  padding: 0.45rem 0.95rem;
  border-bottom: 1px solid var(--line);
  background: rgba(56, 189, 248, 0.08);
  font-family: var(--mono);
  font-size: 0.76rem;
  color: var(--ink);
}
.race-hl-bar[hidden] { display: none !important; }
.race-hl-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-weight: 600;
}
.race-hl-pill .dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
}
.btn-hl-clear {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  min-width: 24px;
  padding: 0.18rem 0.55rem;
  border-radius: 5px;
  border: 1px solid var(--line-strong);
  background: var(--panel-2);
  color: var(--ink-soft);
  font-family: var(--mono);
  font-size: 0.7rem;
  font-weight: 600;
  cursor: pointer;
}
.btn-hl-clear:hover {
  border-color: var(--accent);
  color: var(--ink);
}

/* Local unsubmitted points overlay bar */
.race-local-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.45rem 0.9rem;
  padding: 0.55rem 0.95rem;
  border-bottom: 1px solid var(--line);
  background: var(--paper-2);
  font-size: 0.8rem;
}
.race-local-right {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem 0.75rem;
}
.race-inbox-link {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0.16rem 0.55rem;
  border-radius: 5px;
  border: 1px solid rgba(45, 212, 191, 0.45);
  background: rgba(45, 212, 191, 0.1);
  color: var(--accent);
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}
.race-inbox-link:hover {
  background: rgba(45, 212, 191, 0.18);
  border-color: var(--accent);
}
.race-inbox-link[hidden] { display: none !important; }
.race-local-toggle {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  margin: 0;
  cursor: pointer;
  font-weight: 600;
  color: var(--ink);
  text-transform: none;
  letter-spacing: 0;
}
.race-local-toggle input[type="checkbox"] {
  width: 1rem;
  height: 1rem;
  accent-color: var(--accent);
  cursor: pointer;
}
.race-local-pts {
  font-family: var(--mono);
  color: var(--accent);
}
.race-local-breakdown {
  font-family: var(--mono);
  font-size: 0.72rem;
  color: var(--muted);
}
.race-jump-badge {
  display: inline-block;
  font-family: var(--mono);
  font-size: 0.66rem;
  font-weight: 700;
  padding: 0.08rem 0.34rem;
  border-radius: 4px;
  background: var(--green-bg);
  color: var(--green);
  border: 1px solid rgba(52, 211, 153, 0.35);
  margin-left: 0.3rem;
  vertical-align: middle;
}
.race-local-plus {
  font-family: var(--mono);
  font-size: 0.7rem;
  font-weight: 700;
  color: var(--accent);
  margin-left: 0.25rem;
}

/* Pin as me / Unpin button inside standings Runner cell */
.cell-user-meta {
  min-width: 0;
  flex: 1;
}
.cell-user-top {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.35rem;
}
.race-runner-btn {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0.12rem 0.28rem;
  margin: -0.12rem -0.28rem;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: var(--ink);
  font: inherit;
  font-weight: 700;
  text-align: left;
  cursor: pointer;
}
.race-runner-btn:hover,
.race-runner-btn.hl {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 2px;
}
.btn-pin-me {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0.18rem 0.5rem;
  min-height: 24px;
  min-width: 24px;
  font-family: var(--mono);
  font-size: 0.68rem;
  font-weight: 600;
  border-radius: 4px;
  border: 1px solid var(--line-strong);
  background: var(--panel-2);
  color: var(--ink-soft);
  cursor: pointer;
  line-height: 1.3;
  transition: border-color 120ms ease, color 120ms ease, background 120ms ease;
}
.btn-pin-me:hover {
  border-color: var(--accent);
  color: var(--ink);
  background: var(--paper-2);
}
.btn-pin-me.is-pinned {
  border-color: rgba(45, 212, 191, 0.45);
  color: var(--accent);
  background: rgba(45, 212, 191, 0.1);
}

/* Target Rank Calculator panel */
.race-target-calc {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  margin-bottom: 0.9rem;
  overflow: hidden;
}
.target-calc-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.4rem 1rem;
  padding: 0.6rem 0.95rem;
  background: var(--panel-2);
  border-bottom: 1px solid var(--line);
}
.target-calc-head h2 {
  margin: 0;
  font-family: var(--display);
  font-size: 0.94rem;
  font-weight: 600;
}
.target-calc-head .hint {
  font-family: var(--mono);
  font-size: 0.72rem;
  color: var(--muted);
}
.target-calc-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem 1rem;
  padding: 0.6rem 0.95rem;
  border-bottom: 1px solid var(--line);
  background: var(--paper-2);
}
.target-calc-controls label {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  margin: 0;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--ink-soft);
  text-transform: none;
  letter-spacing: 0;
}
.target-calc-controls select {
  width: auto;
  min-height: 2rem;
  font-size: 0.82rem;
  padding: 0.25rem 0.5rem;
}
.target-calc-days {
  margin-left: auto;
  font-family: var(--mono);
  font-size: 0.76rem;
  font-weight: 600;
  color: var(--ink-soft);
}
.target-calc-result {
  padding: 0.75rem 0.95rem;
}
.target-calc-headline {
  font-family: var(--mono);
  font-size: 0.95rem;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.45;
}
.target-calc-headline .hl-accent {
  color: var(--accent);
}
.target-calc-meta {
  margin-top: 0.35rem;
  font-family: var(--mono);
  font-size: 0.74rem;
  color: var(--muted);
  line-height: 1.45;
}
.target-pin-inline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  margin-top: 0.55rem;
  padding: 0.5rem 0.65rem;
  border-radius: var(--radius-inner);
  border: 1px solid rgba(45, 212, 191, 0.35);
  background: rgba(45, 212, 191, 0.08);
}
.target-pin-inline label {
  font-family: var(--mono);
  font-size: 0.76rem;
  font-weight: 700;
  color: var(--accent);
  margin: 0;
}
.target-pin-inline select {
  width: auto;
  min-height: 2rem;
  font-size: 0.82rem;
  padding: 0.25rem 0.5rem;
}
@media (max-width: 768px), (pointer: coarse) {
  .target-calc-controls select,
  .target-pin-inline select {
    font-size: 16px;
    min-height: var(--hit);
  }
  .btn-pin-me,
  .btn-hl-clear,
  .btn-race-retry,
  .chart-mode-btn,
  .race-runner-btn,
  .race-inbox-link {
    min-height: var(--hit);
    min-width: var(--hit);
    padding: 0.32rem 0.6rem;
    font-size: 0.76rem;
  }
}
"""

MOMENTUM_JS = r"""
(function () {
  let Race;
  const state = {
    data: null,
    raceContext: null,
    sortKey: 'rank',
    sortDir: 1,
    filter: '',
    chartMode: 'top5', // top5 | top12 | all | heating
    hidden: new Set(),
    hlUser: null,
    // Local unsubmitted points overlay
    includeUnsubmitted: false,
    // Target rank calculator
    targetRank: null,
    targetRankUserChosen: false,
    targetScoreMode: 'current', // current | projected
    targetMedium: 'anime', // anime | book | manga | audiobook
    // Non-blocking background refresh polling & honest retry
    _refreshPollTimer: null,
    _refreshPollCount: 0,
    _lastForce: false,
    // Projection: "what place if current pace holds for N days"
    projectDays: 30,
    projectModel: 'velocity', // velocity | baseline | accel
    projectHorizon: '30', // preset key; 'custom' uses projectDays
    projected: null, // list from projectStandings()
  };

  const VALID_TARGET_MEDIUMS = new Set(['anime', 'book', 'manga', 'audiobook']);

  try {
    state.includeUnsubmitted = localStorage.getItem('race.includeUnsubmitted') === '1';
    const savedMed = localStorage.getItem('race.targetMedium');
    if (savedMed && VALID_TARGET_MEDIUMS.has(savedMed)) {
      state.targetMedium = savedMed;
    }
  } catch (e) {}

  const $ = (id) => document.getElementById(id);

  function fmt(n, d = 1) {
    if (n == null || Number.isNaN(n)) return '—';
    return Number(n).toLocaleString(undefined, { maximumFractionDigits: d });
  }
  function fmtAge(sec) {
    if (sec == null) return 'never';
    if (sec < 60) return sec + 's ago';
    if (sec < 3600) return Math.round(sec / 60) + 'm ago';
    if (sec < 86400) return Math.round(sec / 3600) + 'h ago';
    return Math.round(sec / 86400) + 'd ago';
  }
  function esc(s) {
    if (typeof window !== 'undefined' && typeof window.litEsc === 'function') {
      return window.litEsc(s);
    }
    return String(s ?? '').replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }
  function parseISODate(s) {
    if (!s) return null;
    const p = String(s).slice(0, 10).split('-').map(Number);
    if (p.length < 3 || p.some(n => Number.isNaN(n))) return null;
    return new Date(Date.UTC(p[0], p[1] - 1, p[2]));
  }
  function addDaysISO(iso, days) {
    const d = parseISODate(iso);
    if (!d) return iso;
    d.setUTCDate(d.getUTCDate() + days);
    return d.toISOString().slice(0, 10);
  }
  function daysBetween(aIso, bIso) {
    const a = parseISODate(aIso);
    const b = parseISODate(bIso);
    if (!a || !b) return 0;
    return Math.max(0, Math.round((b - a) / 86400000));
  }

  function dailyRateFor(u, model) {
    const v7 = Number(u.velocity_7d) || 0;
    const v30 = Number(u.velocity_30d) || 0;
    const acc = Number(u.acceleration) || 0;
    if (model === 'baseline') return Math.max(0, v30);
    if (model === 'accel') {
      const endPace = Math.max(0, v7 + acc);
      return Math.max(0, (v7 + endPace) / 2);
    }
    return Math.max(0, v7);
  }

  function resolveProjectDays() {
    const c = (state.data && state.data.contest) || {};
    const asOf = (state.data && state.data.summary && state.data.summary.as_of) || null;
    const end = c.end || null;
    const key = state.projectHorizon;
    if (key === 'end' && asOf && end) return daysBetween(asOf, end);
    if (key === 'custom') return Math.max(0, Number(state.projectDays) || 0);
    const n = parseInt(key, 10);
    return Number.isFinite(n) ? Math.max(0, n) : 30;
  }

  function projectStandings(users, days, model) {
    const list = (users || []).map(u => {
      const rate = dailyRateFor(u, model);
      const pscore = (Number(u.score) || 0) + rate * days;
      return Object.assign({}, u, {
        projected_score: Math.round(pscore * 100) / 100,
        projected_daily_rate: Math.round(rate * 100) / 100,
        project_days: days,
        project_model: model,
      });
    });
    list.sort((a, b) => {
      if (b.projected_score !== a.projected_score) return b.projected_score - a.projected_score;
      return (a.rank || 9999) - (b.rank || 9999);
    });
    list.forEach((row, i) => {
      row.projected_rank = i + 1;
      row.rank_delta = (row.rank || i + 1) - row.projected_rank;
    });
    return list;
  }

  function recomputeProjection() {
    if (!state.data) {
      state.projected = null;
      return;
    }
    const days = resolveProjectDays();
    state.projectDays = days;
    state.projected = projectStandings(effectiveUsers(), days, state.projectModel);
  }

  function projectedById() {
    const map = new Map();
    (state.projected || []).forEach(u => map.set(u.user_id, u));
    return map;
  }

  function fmtDelta(d) {
    if (d == null || d === 0) return '<span class="delta-flat">—</span>';
    if (d > 0) return `<span class="delta-up">↑${d}</span>`;
    return `<span class="delta-down">↓${Math.abs(d)}</span>`;
  }

  function sparkSVG(values, color) {
    const w = 88, h = 28, pad = 2;
    const vals = values || [];
    if (!vals.length) return '';
    const max = Math.max(...vals, 0.01);
    const step = (w - pad * 2) / Math.max(vals.length - 1, 1);
    const pts = vals.map((v, i) => {
      const x = pad + i * step;
      const y = h - pad - (v / max) * (h - pad * 2);
      return [x, y];
    });
    const line = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ');
    const fill = line + ` L${pts[pts.length - 1][0].toFixed(1)},${h - pad} L${pts[0][0].toFixed(1)},${h - pad} Z`;
    return `<svg class="spark" viewBox="0 0 ${w} ${h}" aria-hidden="true">
      <path class="fill" d="${fill}" fill="${esc(color)}"/>
      <path d="${line}" stroke="${esc(color)}"/>
    </svg>`;
  }


  const UNPINNED_SENTINEL = '__unpinned__';

  function resolveMeUserId(users) {
    try {
      const forced = localStorage.getItem('race.meUserId');
      if (forced === UNPINNED_SENTINEL) return null;
      if (forced) return forced;
    } catch (e) {}
    const ctxUid = state.raceContext && state.raceContext.me_user_id;
    if (ctxUid) return String(ctxUid);
    const me = (window.RACE_ME && window.RACE_ME.username) || '';
    if (!me) return null;
    const m = me.toLowerCase().trim();
    for (const u of users || []) {
      const names = [u.display_name, u.username, u.user_id].filter(Boolean).map(x => String(x).toLowerCase());
      if (names.some(n => n === m || n.includes(m) || m.includes(n))) return u.user_id;
    }
    return null;
  }

  function getUnsubmittedInfo() {
    const unsub = (state.raceContext && state.raceContext.unsubmitted) || null;
    if (!unsub) {
      return {
        available: false,
        queueScore: 0,
        queueCount: 0,
        buffersIncluded: false,
        bufferLabel: 'Unlogged buffers',
        gsmScore: 0,
        hoshiScore: 0,
        absScore: 0,
        totalBufferScore: 0,
        totalScore: 0,
      };
    }
    const buf = unsub.buffers || {};
    return {
      available: true,
      queueScore: Number(unsub.queue_score) || 0,
      queueCount: Number(unsub.queue_count) || 0,
      buffersIncluded: Boolean(buf.included),
      bufferLabel: buf.label || "Today's unlogged buffers",
      gsmScore: Number(buf.gsm_score) || 0,
      hoshiScore: Number(buf.hoshi_score) || 0,
      absScore: Number(buf.abs_score) || 0,
      totalBufferScore: Number(buf.total_buffer_score) || 0,
      totalScore: Number(unsub.total_unsubmitted_score) || 0,
    };
  }

  function effectiveUsers() {
    const raw = (state.data && state.data.users) || [];
    const meId = resolveMeUserId(raw);
    const unsub = getUnsubmittedInfo();
    const added = (state.includeUnsubmitted && meId && unsub.totalScore > 0) ? unsub.totalScore : 0;
    const list = raw.map(u => {
      const baseScore = Number(u.score ?? u.total_score) || 0;
      const baseRank = Number(u.rank) || 9999;
      const isMe = Boolean(meId && u.user_id === meId);
      const bump = isMe ? added : 0;
      return Object.assign({}, u, {
        base_score: baseScore,
        base_rank: baseRank,
        unsubmitted_added: bump,
        score: Math.round((baseScore + bump) * 100) / 100,
        live_rank_jump: 0,
      });
    });
    if (added <= 0) {
      return list;
    }
    list.sort((a, b) => {
      if (b.score !== a.score) return b.score - a.score;
      if (a.base_rank !== b.base_rank) return a.base_rank - b.base_rank;
      return String(a.display_name || '').localeCompare(String(b.display_name || ''));
    });
    list.forEach((u, idx) => {
      u.rank = idx + 1;
      u.live_rank_jump = u.base_rank - u.rank;
      if (idx === 0) {
        u.gap_above = null;
        u.days_to_catch = null;
      } else {
        const above = list[idx - 1];
        const gap = Math.max(0, Math.round((above.score - u.score) * 100) / 100);
        u.gap_above = gap;
        if (gap <= 0) {
          u.days_to_catch = 0;
        } else {
          const rel = (Number(u.velocity_7d) || 0) - (Number(above.velocity_7d) || 0);
          u.days_to_catch = rel > 0.5 ? Math.round((gap / rel) * 10) / 10 : null;
        }
      }
    });
    return list;
  }

  // Default Tadoku scoring rates fallback (e.g. min/day anime (0.4/min), chars/day reading (0.0025/char))
  const DEFAULT_SCORING_RATES = {
    listening_minutes: 0.4,
    reading_characters: 0.0025,
    manga_pages: 0.2,
    reading_pages: 1.0,
    audiobook_minutes: 0.4,
  };

  function getScoringRates() {
    const raw = (state.raceContext && state.raceContext.scoring_rates) || {};
    const posNum = (v, fb) => {
      const n = Number(v);
      return Number.isFinite(n) && n > 0 ? n : fb;
    };
    const listening = posNum(raw.listening_minutes, DEFAULT_SCORING_RATES.listening_minutes);
    return {
      listening_minutes: listening,
      reading_characters: posNum(raw.reading_characters, DEFAULT_SCORING_RATES.reading_characters),
      manga_pages: posNum(raw.manga_pages, DEFAULT_SCORING_RATES.manga_pages),
      reading_pages: posNum(raw.reading_pages, DEFAULT_SCORING_RATES.reading_pages),
      audiobook_minutes: posNum(raw.audiobook_minutes, listening),
    };
  }

  function fmtRate(rate) {
    const n = Number(rate);
    if (!Number.isFinite(n) || n <= 0) return '?';
    return String(Number(n.toPrecision(4)));
  }

  function formatEffortForMedium(ptsPerDay, medium, rates) {
    const r = rates || getScoringRates();
    const m = VALID_TARGET_MEDIUMS.has(medium) ? medium : 'anime';
    if (m === 'book') {
      const charsK = (ptsPerDay / r.reading_characters) / 1000;
      return `${fmt(charsK, 1)}k chars/day reading (${fmtRate(r.reading_characters)}/char)`;
    }
    if (m === 'manga') {
      const pages = ptsPerDay / r.manga_pages;
      return `${fmt(pages, 0)} pages/day manga (${fmtRate(r.manga_pages)}/page)`;
    }
    if (m === 'audiobook') {
      const abMin = ptsPerDay / r.audiobook_minutes;
      return `${fmt(abMin, 0)} min/day audiobook (${fmtRate(r.audiobook_minutes)}/min)`;
    }
    const animeMin = ptsPerDay / r.listening_minutes;
    const charsK = (ptsPerDay / r.reading_characters) / 1000;
    return `${fmt(animeMin, 0)} min/day anime (${fmtRate(r.listening_minutes)}/min) or ${fmt(charsK, 1)}k chars/day reading (${fmtRate(r.reading_characters)}/char)`;
  }

  function ensureEnhancedContainers() {
    const sbSection = document.querySelector('.race-scoreboard');
    if (sbSection && !$('race-hl-bar')) {
      const hlBar = document.createElement('div');
      hlBar.id = 'race-hl-bar';
      hlBar.className = 'race-hl-bar';
      hlBar.setAttribute('role', 'status');
      hlBar.setAttribute('aria-live', 'polite');
      hlBar.hidden = true;
      const localBar = $('race-local-bar') || $('race-you-line');
      if (localBar && localBar.parentNode === sbSection) {
        sbSection.insertBefore(hlBar, localBar);
      } else {
        sbSection.appendChild(hlBar);
      }
    }
    const hlBarEl = $('race-hl-bar');
    if (hlBarEl && !hlBarEl._raceBound) {
      hlBarEl._raceBound = true;
      hlBarEl.addEventListener('click', (ev) => {
        const t = ev.target;
        const btn = t && typeof t.closest === 'function' ? t.closest('.btn-hl-clear, #btn-hl-clear') : null;
        if (btn) Race.clearHl();
      });
    }

    if (sbSection && !$('race-local-bar')) {
      const bar = document.createElement('div');
      bar.id = 'race-local-bar';
      bar.className = 'race-local-bar';
      bar.innerHTML =
        '<label class="race-local-toggle">' +
          '<input type="checkbox" id="chk-include-unsubmitted"/>' +
          '<span>Include my unsubmitted local points (<b class="race-local-pts" id="local-unsub-pts">+0.0 pts</b>)</span>' +
        '</label>' +
        '<div class="race-local-right">' +
          '<span class="race-local-breakdown" id="local-unsub-breakdown"></span>' +
          '<a id="race-inbox-link" class="race-inbox-link" href="/queue" hidden>Open Inbox →</a>' +
        '</div>';
      const youLine = $('race-you-line');
      if (youLine && youLine.parentNode === sbSection) {
        sbSection.insertBefore(bar, youLine);
      } else {
        sbSection.appendChild(bar);
      }
    }
    const chk = $('chk-include-unsubmitted');
    if (chk && !chk._raceBound) {
      chk._raceBound = true;
      chk.checked = Boolean(state.includeUnsubmitted);
      chk.addEventListener('change', () => Race.setIncludeUnsubmitted(chk.checked));
    }

    const mainEl = $('race-main');
    if (mainEl && sbSection && !$('race-target-calc')) {
      const panel = document.createElement('section');
      panel.id = 'race-target-calc';
      panel.className = 'race-target-calc';
      panel.setAttribute('aria-label', 'Target Rank Calculator');
      panel.innerHTML =
        '<div class="target-calc-head">' +
          '<h2>Target Rank Calculator</h2>' +
          '<span class="hint">daily pace needed by contest end</span>' +
        '</div>' +
        '<div class="target-calc-controls">' +
          '<label>Target rank <select id="target-rank-select"></select></label>' +
          '<label>Beat <select id="target-score-mode">' +
            '<option value="current">Target\'s current score</option>' +
            '<option value="projected">Target\'s projected score (contest end)</option>' +
          '</select></label>' +
          '<label>Medium <select id="target-medium-select" aria-label="Immersion medium">' +
            '<option value="anime">Anime / Listening min</option>' +
            '<option value="book">Book chars</option>' +
            '<option value="manga">Manga pages</option>' +
            '<option value="audiobook">Audiobook min</option>' +
          '</select></label>' +
          '<span class="target-calc-days" id="target-calc-days"></span>' +
        '</div>' +
        '<div class="target-calc-result" id="target-calc-result"></div>';
      if (sbSection.nextSibling) {
        mainEl.insertBefore(panel, sbSection.nextSibling);
      } else {
        mainEl.appendChild(panel);
      }
    }
    const rankSel = $('target-rank-select');
    if (rankSel && !rankSel._raceBound) {
      rankSel._raceBound = true;
      rankSel.addEventListener('change', () => Race.setTargetRank(Number(rankSel.value)));
    }
    const modeSel = $('target-score-mode');
    if (modeSel && !modeSel._raceBound) {
      modeSel._raceBound = true;
      modeSel.value = state.targetScoreMode;
      modeSel.addEventListener('change', () => Race.setTargetScoreMode(modeSel.value));
    }
    const medSel = $('target-medium-select');
    if (medSel && !medSel._raceBound) {
      medSel._raceBound = true;
      medSel.value = state.targetMedium;
      medSel.addEventListener('change', () => Race.setTargetMedium(medSel.value));
    }
    const calcPanel = $('race-target-calc');
    if (calcPanel && !calcPanel._raceBound) {
      calcPanel._raceBound = true;
      calcPanel.addEventListener('change', (ev) => {
        const t = ev.target;
        if (t && t.id === 'target-pin-select' && t.value) {
          Race.pinMe(t.value);
        }
      });
    }
  }

  function renderLocalBar(users, meId) {
    ensureEnhancedContainers();
    const info = getUnsubmittedInfo();
    const ptsEl = $('local-unsub-pts');
    const chk = $('chk-include-unsubmitted');
    const breakdownEl = $('local-unsub-breakdown');
    const inboxLink = $('race-inbox-link');
    if (ptsEl) {
      ptsEl.textContent = `+${fmt(info.totalScore, 1)} pts`;
    }
    if (chk) {
      chk.checked = Boolean(state.includeUnsubmitted);
    }
    if (inboxLink) {
      const hasPending = info.available && (info.queueCount > 0 || info.totalScore > 0);
      inboxLink.hidden = !hasPending;
      if (hasPending) {
        inboxLink.textContent = 'Open Inbox →';
        inboxLink.setAttribute(
          'aria-label',
          info.queueCount > 0
            ? `Open Inbox (${info.queueCount} queued log${info.queueCount === 1 ? '' : 's'})`
            : 'Open Inbox to review unsubmitted points'
        );
      }
    }
    if (breakdownEl) {
      if (!info.available) {
        breakdownEl.textContent = 'Local unsubmitted points unavailable';
        breakdownEl.title = '';
        return;
      }
      const queuePart = `Queue: +${fmt(info.queueScore, 1)} pts (${info.queueCount} log${info.queueCount === 1 ? '' : 's'})`;
      let bufPart;
      if (info.buffersIncluded) {
        const sub = [
          `GSM +${fmt(info.gsmScore, 1)}`,
          `Hoshi +${fmt(info.hoshiScore, 1)}`,
          `ABS +${fmt(info.absScore, 1)}`,
        ].join(' · ');
        bufPart = `Today's unlogged buffers: +${fmt(info.totalBufferScore, 1)} pts (${sub})`;
      } else {
        bufPart = 'Unlogged buffers excluded (contest not active today)';
      }
      const pinHint = meId ? '' : ' · Pin yourself below to apply';
      breakdownEl.textContent = `${queuePart} · ${bufPart}${pinHint}`;
      breakdownEl.title = `${queuePart}\n${bufPart}`;
    }
  }

  function calcRemainingContestDays(contestEnd, nowDate) {
    if (!contestEnd) return { days: 1, ended: false, known: false, endLabel: '—' };
    const raw = String(contestEnd).trim();
    let endMs;
    if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
      endMs = Date.parse(raw + 'T23:59:59Z');
    } else {
      endMs = Date.parse(raw);
    }
    if (!Number.isFinite(endMs)) {
      return { days: 1, ended: false, known: false, endLabel: raw };
    }
    const nowMs = nowDate ? nowDate.getTime() : Date.now();
    const diffSec = (endMs - nowMs) / 1000;
    const days = Math.max(1, Math.ceil(diffSec / 86400));
    return { days, ended: diffSec <= 0, known: true, endLabel: raw.slice(0, 10) };
  }

  function renderTargetCalculator(users, meId) {
    ensureEnhancedContainers();
    const rankSel = $('target-rank-select');
    const modeSel = $('target-score-mode');
    const medSel = $('target-medium-select');
    const daysEl = $('target-calc-days');
    const resEl = $('target-calc-result');
    if (!rankSel || !resEl) return;

    const ordered = (users || []).slice().sort((a, b) => (a.rank || 9999) - (b.rank || 9999));
    if (!ordered.length) {
      resEl.innerHTML = '<div class="target-calc-meta">No runners available yet.</div>';
      return;
    }

    const me = meId ? ordered.find(u => u.user_id === meId) : null;
    const defaultRank = me ? Math.max(1, (me.rank || 1) - 1) : 1;
    if (!state.targetRankUserChosen || !state.targetRank || state.targetRank > ordered.length) {
      state.targetRank = defaultRank;
    }
    const targetRank = Math.max(1, Math.min(ordered.length, Number(state.targetRank) || defaultRank));

    rankSel.innerHTML = ordered.map((u, idx) => {
      const r = u.rank || (idx + 1);
      const label = `#${r} — ${u.display_name || u.username || 'Runner'} (${fmt(u.score, 1)} pts)`;
      return `<option value="${r}"${r === targetRank ? ' selected' : ''}>${esc(label)}</option>`;
    }).join('');
    if (modeSel && modeSel.value !== state.targetScoreMode) {
      modeSel.value = state.targetScoreMode;
    }
    if (medSel && medSel.value !== state.targetMedium) {
      medSel.value = state.targetMedium;
    }

    const contestEnd = (state.raceContext && state.raceContext.contest_end)
      || (state.data && state.data.contest && state.data.contest.end)
      || '';
    const rem = calcRemainingContestDays(contestEnd);
    if (daysEl) {
      daysEl.textContent = rem.known
        ? (rem.ended
            ? `Contest ended (${rem.endLabel}) · using 1d floor`
            : `${rem.days} day${rem.days === 1 ? '' : 's'} remaining (ends ${rem.endLabel})`)
        : 'Remaining days: 1d (end date unknown)';
    }

    const targetUser = ordered.find(u => u.rank === targetRank) || ordered[targetRank - 1];
    if (!targetUser) return;

    const targetBaseScore = Number(targetUser.score) || 0;
    const targetRate = dailyRateFor(targetUser, state.projectModel);
    const targetScore = state.targetScoreMode === 'projected'
      ? Math.round((targetBaseScore + targetRate * rem.days) * 100) / 100
      : targetBaseScore;
    const scoreModeTxt = state.targetScoreMode === 'projected'
      ? `projected (${fmt(targetBaseScore, 1)} + ${fmt(targetRate, 1)}/d × ${rem.days}d)`
      : 'current';
    const rates = getScoringRates();

    if (!me) {
      const refDaily = targetScore / rem.days;
      const refEffort = formatEffortForMedium(refDaily, state.targetMedium, rates);
      const pinOpts = ordered.map((u, idx) => {
        const r = u.rank || (idx + 1);
        const nm = u.display_name || u.username || 'Runner';
        return `<option value="${esc(u.user_id)}">#${r} ${esc(nm)} (${fmt(u.score, 1)} pts)</option>`;
      }).join('');
      resEl.innerHTML =
        `<div class="target-calc-headline">Target #${targetRank} (${esc(targetUser.display_name)}): ${fmt(targetScore, 1)} pts (${esc(scoreModeTxt)})</div>` +
        `<div class="target-pin-inline">` +
          `<label for="target-pin-select">Pin yourself</label>` +
          `<select id="target-pin-select" aria-label="Pin yourself">` +
            `<option value="">Choose your runner…</option>` +
            pinOpts +
          `</select>` +
        `</div>` +
        `<div class="target-calc-meta">Reference from 0: ${fmt(refDaily, 1)} pts/day ≈ ${refEffort}</div>`;
      return;
    }

    const myScore = Number(me.score) || 0;
    const gap = Math.max(0, Math.round((targetScore - myScore) * 100) / 100);
    const ptsPerDay = gap / rem.days;
    const effortTxt = formatEffortForMedium(ptsPerDay, state.targetMedium, rates);
    const localNote = me.unsubmitted_added > 0 ? ` (incl. +${fmt(me.unsubmitted_added, 1)} local)` : '';

    if (gap <= 0) {
      const lead = Math.max(0, Math.round((myScore - targetScore) * 100) / 100);
      resEl.innerHTML =
        `<div class="target-calc-headline"><span class="hl-accent">0.0 pts/day needed</span> — already ${lead > 0 ? `ahead of #${targetRank} by +${fmt(lead, 1)} pts` : `at #${targetRank}`}!</div>` +
        `<div class="target-calc-meta">Your score: ${fmt(myScore, 1)} pts${esc(localNote)} · Target #${targetRank} (${esc(targetUser.display_name)}): ${fmt(targetScore, 1)} pts (${esc(scoreModeTxt)}) · Remaining: ${rem.days}d</div>`;
      return;
    }

    resEl.innerHTML =
      `<div class="target-calc-headline"><span class="hl-accent">${fmt(ptsPerDay, 1)} pts/day needed</span> ≈ ${effortTxt}</div>` +
      `<div class="target-calc-meta">Gap to #${targetRank} (${esc(targetUser.display_name)}): <b>${fmt(gap, 1)} pts</b> (${fmt(targetScore, 1)} ${esc(scoreModeTxt)} − ${fmt(myScore, 1)}${esc(localNote)}) · Remaining: ${rem.days}d · Your 7d pace: ${fmt(me.velocity_7d, 1)} pts/day</div>`;
  }

  function renderScoreboard() {
    const host = $('race-scoreboard');
    if (!host || !state.data) return;
    const users = effectiveUsers().slice().sort((a, b) => (a.rank || 999) - (b.rank || 999));
    const meId = resolveMeUserId(users);
    renderLocalBar(users, meId);
    if (meId && !state._pinnedHl) {
      state.hlUser = meId;
      state._pinnedHl = true;
    }
    let rows = users.filter(u => (u.rank || 99) <= 5).slice(0, 5);
    if (meId) {
      const me = users.find(u => u.user_id === meId);
      if (me && !rows.some(u => u.user_id === meId)) rows = rows.concat([me]);
    }
    const leaderScore = Math.max(1, Number((users[0] && (users[0].score ?? users[0].total_score)) || 1));
    host.innerHTML = rows.map(u => {
      const score = Number(u.score ?? u.total_score) || 0;
      const pct = Math.max(3, Math.min(100, 100 * score / leaderScore));
      const isMe = meId && u.user_id === meId;
      const isHl = state.hlUser === u.user_id;
      const mom = (u.momentum || 'steady').toLowerCase();
      const pace = u.velocity_7d != null ? fmt(u.velocity_7d, 1) + '/d' : '—';
      const uid = esc(u.user_id);
      const jumpBadge = (isMe && u.live_rank_jump > 0)
        ? `<span class="race-jump-badge">#${u.base_rank}→#${u.rank}</span>`
        : '';
      const localPlus = (isMe && u.unsubmitted_added > 0)
        ? `<span class="race-local-plus">+${fmt(u.unsubmitted_added, 1)}</span>`
        : '';
      return `<div class="sb-row${isMe ? ' is-me' : ''}${isHl ? ' hl' : ''}" data-uid="${uid}" data-rank="${u.rank || ''}" role="button" tabindex="0" aria-pressed="${isHl ? 'true' : 'false'}">
        <div class="sb-rank">#${u.rank || '—'}</div>
        <div class="sb-main">
          <div class="sb-name">${esc(u.display_name || u.username || '—')}${isMe ? '<span class="sb-you">YOU</span>' : ''}${jumpBadge}</div>
          <div class="sb-bar-wrap"><div class="sb-bar" style="width:${pct}%"></div></div>
        </div>
        <div class="sb-side">
          <div class="sb-score">${fmt(score, 0)}${localPlus}</div>
          <div class="sb-pace">${pace}</div>
          <span class="sb-pill ${esc(mom)}">${esc(mom)}</span>
        </div>
      </div>`;
    }).join('') || '<div class="band-empty" style="padding:1rem;text-align:center">No runners yet</div>';

    const youLine = $('race-you-line');
    if (youLine && meId) {
      const me = users.find(u => u.user_id === meId);
      if (me) {
        youLine.hidden = false;
        const rankPart = me.live_rank_jump > 0
          ? `#${me.base_rank} → #${me.rank} <span class="race-jump-badge">↑${me.live_rank_jump}</span>`
          : `#${me.rank || '—'}`;
        const localPart = me.unsubmitted_added > 0
          ? ` <span class="race-local-plus">(+${fmt(me.unsubmitted_added, 1)} local)</span>`
          : '';
        const gap = me.gap_above != null ? ' · gap ↑ ' + fmt(me.gap_above, 0) : '';
        const catchd = me.days_to_catch != null ? ' · catch ~' + fmt(me.days_to_catch, 0) + 'd' : '';
        youLine.innerHTML = `<b>YOU</b> · ${rankPart} · ${fmt(me.score ?? me.total_score, 1)} pts${localPart} · 7d ${fmt(me.velocity_7d, 1)}/d${gap}${catchd}`;
      } else youLine.hidden = true;
    } else if (youLine) youLine.hidden = true;

    renderTargetCalculator(users, meId);
  }

  function personRow(u, metricHtml, opts) {
    opts = opts || {};
    const meId = resolveMeUserId((state.data && state.data.users) || []);
    const isMe = meId && u.user_id === meId;
    const isHl = state.hlUser === u.user_id;
    return `<div class="person-row${isMe ? ' is-me' : ''}${isHl ? ' hl' : ''}" data-uid="${esc(u.user_id)}" role="button" tabindex="0" aria-pressed="${isHl ? 'true' : 'false'}">
      <img class="av" src="${esc(u.avatar_url)}" alt="" width="36" height="36" loading="lazy"/>
      <div class="who">
        <div class="name">${esc(u.display_name)}</div>
        <div class="meta">#${u.rank} · ${fmt(u.score, 0)} pts</div>
      </div>
      <div class="metric">${metricHtml}</div>
    </div>`;
  }

  function effectiveHighlights() {
    const users = effectiveUsers();
    const rawH = (state.data && state.data.highlights) || {};
    if (!users.length) {
      return {
        heating: rawH.heating || [],
        cooling: rawH.cooling || [],
        catching_up: rawH.catching_up || rawH.catching || [],
      };
    }
    const byId = new Map(users.map(u => [u.user_id, u]));
    const unsubActive = users.some(u => u.unsubmitted_added > 0);
    if (!unsubActive && (
      (rawH.heating && rawH.heating.length) ||
      (rawH.cooling && rawH.cooling.length) ||
      (rawH.catching_up && rawH.catching_up.length) ||
      (rawH.catching && rawH.catching.length)
    )) {
      const mapList = (arr) => (arr || []).map(item => {
        const eff = byId.get(item.user_id);
        return eff ? Object.assign({}, item, eff) : item;
      });
      return {
        heating: mapList(rawH.heating),
        cooling: mapList(rawH.cooling),
        catching_up: mapList(rawH.catching_up || rawH.catching),
      };
    }
    const heating = users
      .filter(u => (u.momentum || '').toLowerCase() === 'heating')
      .sort((a, b) => (Number(b.acceleration) || 0) - (Number(a.acceleration) || 0))
      .slice(0, 6);
    const cooling = users
      .filter(u => {
        const m = (u.momentum || '').toLowerCase();
        return m === 'cooling' || m === 'idle';
      })
      .sort((a, b) => (Number(a.acceleration) || 0) - (Number(b.acceleration) || 0))
      .slice(0, 6);
    const catching_up = users
      .filter(u => u.days_to_catch != null && Number(u.days_to_catch) > 0)
      .sort((a, b) => Number(a.days_to_catch) - Number(b.days_to_catch))
      .slice(0, 8);
    return { heating, cooling, catching_up };
  }

  function renderHighlights(h) {
    const resolved = h || effectiveHighlights();
    const heat = (resolved.heating || []);
    const cool = (resolved.cooling || []);
    const catchu = (resolved.catching_up || resolved.catching || []);

    const CAP = 4;
    const heatS = heat.slice(0, CAP);
    const coolS = cool.slice(0, CAP);
    const catchS = catchu.slice(0, CAP);
    $('band-heating').innerHTML = heatS.length
      ? heatS.map(u => personRow(u,
          `<span class="pos">+${fmt(u.acceleration)}</span><span class="unit">accel · ${fmt(u.velocity_7d)}/d</span>`
        )).join('') + (heat.length > CAP ? `<div class="band-empty">+${heat.length - CAP} more in standings</div>` : '')
      : '<div class="band-empty">No one heating up right now</div>';

    $('band-cooling').innerHTML = coolS.length
      ? coolS.map(u => personRow(u,
          `<span class="neg">${fmt(u.acceleration)}</span><span class="unit">${u.momentum === 'idle' ? 'idle ' + (u.inactive_days || 0) + 'd' : fmt(u.velocity_7d) + '/d'}</span>`
        )).join('') + (cool.length > CAP ? `<div class="band-empty">+${cool.length - CAP} more in standings</div>` : '')
      : '<div class="band-empty">No one cooling off</div>';

    $('band-catching').innerHTML = catchS.length
      ? catchS.map(u => personRow(u,
          `<span class="pos">${fmt(u.days_to_catch, 0)}d</span><span class="unit">gap ${fmt(u.gap_above, 0)}</span>`
        )).join('')
      : '<div class="band-empty">Nobody currently outpacing the rank above</div>';
  }

  function chartPoolUsers() {
    if (!state.data) return [];
    const users = effectiveUsers();
    const meId = resolveMeUserId(users);
    let list;
    if (state.chartMode === 'all') {
      list = users
        .filter(u => u.score > 0)
        .sort((a, b) => (a.rank || 9999) - (b.rank || 9999));
    } else if (state.chartMode === 'heating') {
      list = users.filter(u => u.momentum === 'heating' || (u.acceleration > 0 && u.velocity_7d > 5));
      if (list.length < 3) {
        list = users.slice().sort((a, b) => (Number(b.acceleration) || 0) - (Number(a.acceleration) || 0)).slice(0, 8);
      }
    } else {
      const cap = state.chartMode === 'top5' ? 5 : 12;
      list = users
        .filter(u => u.score > 0)
        .sort((a, b) => (a.rank || 9999) - (b.rank || 9999))
        .slice(0, cap);
    }
    const seen = new Set(list.map(u => u.user_id));
    if (meId && !seen.has(meId)) {
      const me = users.find(u => u.user_id === meId);
      if (me && (me.score > 0 || me.unsubmitted_added > 0)) {
        list = list.concat([me]);
        seen.add(meId);
      }
    }
    if (state.hlUser && !seen.has(state.hlUser)) {
      const hl = users.find(u => u.user_id === state.hlUser);
      if (hl && (hl.score > 0 || hl.unsubmitted_added > 0)) {
        list = list.concat([hl]);
        seen.add(state.hlUser);
      }
    }
    return list;
  }

  function selectedChartUsers() {
    return chartPoolUsers().filter(u => !state.hidden.has(u.user_id));
  }

  function chartSeriesFor(uid) {
    const c = (state.data && state.data.chart || []).find(x => x.user_id === uid);
    const rawSeries = c && Array.isArray(c.series) ? c.series : [];
    const pts = rawSeries.map(p => Object.assign({}, p));
    const u = effectiveUsers().find(x => x.user_id === uid);
    const added = u ? Number(u.unsubmitted_added) || 0 : 0;
    if (added > 0) {
      if (pts.length > 0) {
        const last = pts[pts.length - 1];
        last.cumulative = Math.round(((Number(last.cumulative) || 0) + added) * 100) / 100;
        last.includes_unsubmitted = true;
      } else {
        const asOf = (state.data && state.data.summary && state.data.summary.as_of)
          || new Date().toISOString().slice(0, 10);
        pts.push({
          date: asOf,
          cumulative: Math.round((Number(u.score) || added) * 100) / 100,
          includes_unsubmitted: true,
        });
      }
    }
    return pts;
  }

  function syncChartModeButtons() {
    document.querySelectorAll('.chart-mode-btn[data-chart-mode]').forEach(btn => {
      const active = btn.getAttribute('data-chart-mode') === state.chartMode;
      btn.classList.toggle('on', active);
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    const modeSel = $('chart-mode');
    if (modeSel && modeSel.value !== state.chartMode) {
      modeSel.value = state.chartMode;
    }
  }

  function renderLegend() {
    const el = $('chart-legend');
    if (!el || !state.data) return;
    let source = chartPoolUsers();
    if (state.chartMode === 'all' && source.length > 40) {
      const top40 = source.slice(0, 40);
      const seen = new Set(top40.map(u => u.user_id));
      const extras = source.slice(40).filter(u =>
        (u.user_id === state.hlUser || u.user_id === resolveMeUserId(source)) && !seen.has(u.user_id)
      );
      source = top40.concat(extras);
    }

    el.innerHTML = source.map(u => {
      const isOn = !state.hidden.has(u.user_id);
      const cls = isOn ? 'on' : 'off';
      const hlCls = state.hlUser === u.user_id ? ' hl' : '';
      return `<button type="button" class="legend-chip ${cls}${hlCls}" data-uid="${esc(u.user_id)}" aria-pressed="${isOn ? 'true' : 'false'}" title="${esc(u.display_name)}">
        <img src="${esc(u.avatar_url)}" alt=""/>
        <span class="dot" style="background:${esc(u.color)}"></span>
        <span class="nm">#${u.rank} ${esc(u.display_name)}</span>
      </button>`;
    }).join('');

    if (!el._raceBound) {
      el._raceBound = true;
      el.addEventListener('click', (ev) => {
        const t = ev.target;
        const btn = t && typeof t.closest === 'function' ? t.closest('button.legend-chip') : null;
        if (!btn) return;
        const id = btn.getAttribute('data-uid');
        if (!id) return;
        if (state.hidden.has(id)) state.hidden.delete(id);
        else state.hidden.add(id);
        renderLegend();
        drawChart();
        renderChartSummary();
        applyHighlightDom();
      });
    }

    el.querySelectorAll('.legend-chip').forEach(btn => {
      btn.addEventListener('mouseenter', () => {
        const id = btn.getAttribute('data-uid');
        if (id && state.hlUser !== id) Race.hl(id, false);
      });
    });
  }

  function renderChartSummary() {
    const tbody = $('race-chart-summary-body');
    if (!tbody || !state.data) return;
    const plotted = selectedChartUsers();
    const pmap = projectedById();
    const meId = resolveMeUserId(effectiveUsers());
    if (!plotted.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="muted-cell">No plotted runners — toggle a legend chip above.</td></tr>';
      return;
    }
    tbody.innerHTML = plotted.map(u => {
      const pr = pmap.get(u.user_id);
      const isMe = Boolean(meId && u.user_id === meId);
      const rankTxt = (isMe && u.live_rank_jump > 0) ? `#${u.rank} (↑${u.live_rank_jump})` : `#${u.rank}`;
      const scoreTxt = (isMe && u.unsubmitted_added > 0)
        ? `${fmt(u.score, 1)} (+${fmt(u.unsubmitted_added, 1)})`
        : fmt(u.score, 1);
      const gapTxt = u.gap_above != null ? fmt(u.gap_above, 1) : '—';
      const projTxt = pr ? `${fmt(pr.projected_score, 0)} (#${pr.projected_rank})` : '—';
      return `<tr data-uid="${esc(u.user_id)}"${state.hlUser === u.user_id ? ' class="hl"' : ''}>
        <td class="mono">${esc(rankTxt)}</td>
        <td>${esc(u.display_name)}${isMe ? ' <span class="sb-you">YOU</span>' : ''}</td>
        <td class="mono">${esc(scoreTxt)}</td>
        <td class="mono">${fmt(u.velocity_7d, 1)}/d</td>
        <td class="mono">${esc(gapTxt)}</td>
        <td class="mono">${esc(projTxt)}</td>
      </tr>`;
    }).join('');
  }

  function buildProjectedTail(u, histPts) {
    const days = Math.floor(resolveProjectDays());
    if (days <= 0 || !histPts.length) return [];
    const last = histPts[histPts.length - 1];
    const rate = dailyRateFor(u, state.projectModel);
    const tail = [];
    let running = Number(last.cumulative) || 0;
    for (let i = 1; i <= days; i++) {
      running += rate;
      tail.push({
        date: addDaysISO(last.date, i),
        cumulative: Math.round(running * 100) / 100,
        projected: true,
      });
    }
    return tail;
  }

  function drawChart() {
    const canvas = $('race-canvas');
    if (!canvas || !state.data) return;
    const fold = $('race-chart-fold');
    if (fold && !fold.open) return;
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.parentElement.getBoundingClientRect();
    if (rect.width < 10 || rect.height < 10) return;
    const W = Math.max(280, rect.width);
    const H = Math.max(220, rect.height);
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    canvas.style.width = W + 'px';
    canvas.style.height = H + 'px';
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const pad = { t: 16, r: 18, b: 36, l: 58 };
    const plotW = W - pad.l - pad.r;
    const plotH = H - pad.t - pad.b;

    ctx.clearRect(0, 0, W, H);

    // paper grid
    ctx.fillStyle = '#141a26';
    ctx.fillRect(0, 0, W, H);

    const projDays = Math.floor(resolveProjectDays());
    const users = selectedChartUsers();
    const seriesList = users.map(u => {
      const hist = chartSeriesFor(u.user_id);
      const proj = buildProjectedTail(u, hist);
      return { u, pts: hist, proj };
    }).filter(s => s.pts.length);

    if (!seriesList.length) {
      ctx.fillStyle = '#899bb7';
      ctx.font = '600 14px IBM Plex Sans, system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('No series to plot — try showing more runners', W / 2, H / 2);
      return;
    }

    // Axis dates: longest historical series + projection horizon
    let histDates = seriesList.reduce((a, s) => s.pts.length > a.length ? s.pts.map(p => p.date) : a, []);
    const lastHist = histDates[histDates.length - 1];
    const dates = histDates.slice();
    if (projDays > 0 && lastHist) {
      for (let i = 1; i <= projDays; i++) dates.push(addDaysISO(lastHist, i));
    }
    const histEndIdx = histDates.length - 1;

    let maxY = 0;
    seriesList.forEach(s => {
      s.pts.forEach(p => { if (p.cumulative > maxY) maxY = p.cumulative; });
      s.proj.forEach(p => { if (p.cumulative > maxY) maxY = p.cumulative; });
    });
    maxY = Math.max(maxY * 1.05, 10);

    const xAt = (i) => pad.l + (i / Math.max(dates.length - 1, 1)) * plotW;
    const yAt = (v) => pad.t + plotH - (v / maxY) * plotH;

    // gridlines (dark-tuned)
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.16)';
    ctx.lineWidth = 1;
    ctx.font = '600 10px IBM Plex Mono, monospace';
    ctx.fillStyle = '#a0b2cb';
    ctx.textAlign = 'right';
    for (let g = 0; g <= 5; g++) {
      const v = (maxY / 5) * g;
      const y = yAt(v);
      ctx.beginPath();
      ctx.moveTo(pad.l, y);
      ctx.lineTo(pad.l + plotW, y);
      ctx.stroke();
      ctx.fillText(fmt(v, 0), pad.l - 8, y + 3);
    }

    // projection band
    if (projDays > 0 && histEndIdx >= 0 && dates.length > histEndIdx + 1) {
      const x0 = xAt(histEndIdx);
      const x1 = xAt(dates.length - 1);
      ctx.fillStyle = 'rgba(56, 189, 248, 0.07)';
      ctx.fillRect(x0, pad.t, x1 - x0, plotH);
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.35)';
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(x0, pad.t);
      ctx.lineTo(x0, pad.t + plotH);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = '#2dd4bf';
      ctx.font = '700 10px IBM Plex Sans, system-ui, sans-serif';
      ctx.textAlign = 'left';
      ctx.fillText('projected →', x0 + 6, pad.t + 12);
    }

    // x labels (density adapts to canvas width)
    ctx.textAlign = 'center';
    ctx.fillStyle = '#899bb7';
    ctx.font = '600 10px IBM Plex Mono, monospace';
    const maxTicks = W < 440 ? 4 : 6;
    const labelEvery = Math.max(1, Math.floor(dates.length / maxTicks));
    let lastTickX = -999;
    dates.forEach((d, i) => {
      if (i % labelEvery !== 0 && i !== dates.length - 1) return;
      const x = xAt(i);
      if (x - lastTickX < 44 && i !== 0) return;
      lastTickX = x;
      ctx.fillStyle = i > histEndIdx ? '#2dd4bf' : '#899bb7';
      ctx.fillText(d.slice(5), x, H - 12);
    });

    // axes
    ctx.strokeStyle = '#313f59';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.moveTo(pad.l, pad.t);
    ctx.lineTo(pad.l, pad.t + plotH);
    ctx.lineTo(pad.l + plotW, pad.t + plotH);
    ctx.stroke();

    const dateIndex = new Map(dates.map((d, i) => [d, i]));

    const ordered = seriesList.slice().sort((a, b) => {
      const ah = a.u.user_id === state.hlUser ? 1 : 0;
      const bh = b.u.user_id === state.hlUser ? 1 : 0;
      return ah - bh;
    });

    function pathFor(pts, dash) {
      ctx.setLineDash(dash || []);
      ctx.beginPath();
      let started = false;
      pts.forEach((p) => {
        let i = dateIndex.get(p.date);
        if (i == null) {
          i = dates.findIndex(d => d >= p.date);
          if (i < 0) i = dates.length - 1;
        }
        const x = xAt(i);
        const y = yAt(p.cumulative);
        if (!started) { ctx.moveTo(x, y); started = true; }
        else ctx.lineTo(x, y);
      });
      ctx.stroke();
      ctx.setLineDash([]);
    }

    ordered.forEach(({ u, pts, proj }) => {
      const hl = state.hlUser === u.user_id;
      ctx.strokeStyle = u.color;
      ctx.lineWidth = hl ? 3.2 : 1.7;
      ctx.globalAlpha = state.hlUser && !hl ? 0.22 : 0.92;
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';

      // historical solid
      pathFor(pts, []);

      // projected dashed, linked from last hist point
      if (proj && proj.length) {
        const bridge = [pts[pts.length - 1]].concat(proj);
        pathFor(bridge, [6, 5]);
      }

      const endPts = (proj && proj.length) ? proj : pts;
      if (endPts.length && (hl || u.rank <= 5 || seriesList.length <= 8)) {
        const last = endPts[endPts.length - 1];
        let i = dateIndex.get(last.date);
        if (i == null) i = dates.length - 1;
        const x = xAt(i);
        const y = yAt(last.cumulative);
        ctx.globalAlpha = state.hlUser && !hl ? 0.25 : 1;
        ctx.fillStyle = u.color;
        ctx.beginPath();
        ctx.arc(x, y, hl ? 5 : 3.5, 0, Math.PI * 2);
        ctx.fill();
        if (hl || u.rank <= 3) {
          ctx.font = '700 11px IBM Plex Sans, system-ui, sans-serif';
          const pmap = projectedById();
          const pr = pmap.get(u.user_id);
          const label = pr
            ? `${u.display_name} →#${pr.projected_rank}`
            : u.display_name;
          const tw = ctx.measureText(label).width;
          if (x + 8 + tw <= W - 6) {
            ctx.textAlign = 'left';
            ctx.fillText(label, x + 8, Math.max(pad.t + 12, y - 6));
          } else {
            ctx.textAlign = 'right';
            ctx.fillText(label, Math.min(W - 8, x - 8), Math.max(pad.t + 12, y - 6));
          }
        }
      }
    });
    ctx.globalAlpha = 1;

    canvas._plot = {
      pad, plotW, plotH, maxY, dates, seriesList, W, H, xAt, yAt, dateIndex, histEndIdx, projDays,
    };
  }

  function bindChartHover() {
    const canvas = $('race-canvas');
    const tip = $('chart-tip');
    if (!canvas || canvas._bound) return;
    canvas._bound = true;

    function showAt(clientX, clientY, looseDist) {
      const plot = canvas._plot;
      if (!plot) return;
      const rect = canvas.getBoundingClientRect();
      const x = clientX - rect.left;
      const y = clientY - rect.top;
      const { pad, plotW, dates, seriesList, yAt } = plot;
      if (x < pad.l || x > pad.l + plotW) {
        tip.style.display = 'none';
        return;
      }
      const t = (x - pad.l) / plotW;
      const idx = Math.round(t * Math.max(dates.length - 1, 1));
      const date = dates[idx];

      // nearest series by y (historical + projected)
      let best = null;
      let bestDist = 1e9;
      seriesList.forEach(({ u, pts, proj }) => {
        const all = pts.concat(proj || []);
        let pt = all.find(p => p.date === date);
        if (!pt) {
          for (let i = all.length - 1; i >= 0; i--) {
            if (all[i].date <= date) { pt = all[i]; break; }
          }
        }
        if (!pt) return;
        const py = yAt(pt.cumulative);
        const dist = Math.abs(py - y);
        if (dist < bestDist) {
          bestDist = dist;
          best = { u, pt, date };
        }
      });

      const maxDist = looseDist ? 80 : 40;
      if (!best || bestDist > maxDist) {
        tip.style.display = 'none';
        return;
      }
      const pmap = projectedById();
      const pr = pmap.get(best.u.user_id);
      const isProj = !!(best.pt && best.pt.projected);
      tip.style.display = 'block';
      tip.innerHTML = `<strong style="color:${esc(best.u.color)}">${esc(best.u.display_name)}</strong>
        <div class="row">${esc(best.date)}${isProj ? ' · projected' : ''}</div>
        <div class="row">${fmt(best.pt.cumulative, 1)} pts cumulative</div>
        <div class="row">now #${best.u.rank}${pr ? ' → proj #' + pr.projected_rank : ''}</div>`;
      const tw = tip.offsetWidth || 160;
      const th = tip.offsetHeight || 60;
      let left = x + 14;
      let top = y - th - 8;
      if (left + tw > rect.width - 4) left = Math.max(4, x - tw - 12);
      if (top < 4) top = Math.min(rect.height - th - 4, y + 16);
      tip.style.left = left + 'px';
      tip.style.top = top + 'px';
    }

    canvas.addEventListener('mousemove', (ev) => showAt(ev.clientX, ev.clientY, false));
    canvas.addEventListener('pointerdown', (ev) => {
      if (ev.pointerType !== 'mouse') showAt(ev.clientX, ev.clientY, true);
    });
    canvas.addEventListener('pointermove', (ev) => {
      if (ev.pointerType !== 'mouse' && ev.buttons > 0) showAt(ev.clientX, ev.clientY, true);
    });
    canvas.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
    document.addEventListener('pointerdown', (ev) => {
      if (ev.target !== canvas && tip.style.display === 'block') tip.style.display = 'none';
    });
  }

  function sortedUsers() {
    const q = state.filter.trim().toLowerCase();
    const pmap = projectedById();
    let list = effectiveUsers().map(u => {
      const p = pmap.get(u.user_id);
      return p ? Object.assign({}, u, {
        projected_rank: p.projected_rank,
        projected_score: p.projected_score,
        rank_delta: p.rank_delta,
        projected_daily_rate: p.projected_daily_rate,
      }) : Object.assign({}, u);
    });
    if (q) list = list.filter(u => (u.display_name || '').toLowerCase().includes(q));
    const k = state.sortKey;
    const dir = state.sortDir;
    list.sort((a, b) => {
      let av = a[k], bv = b[k];
      if (av == null) av = dir > 0 ? Infinity : -Infinity;
      if (bv == null) bv = dir > 0 ? Infinity : -Infinity;
      if (typeof av === 'string') return av.localeCompare(bv) * dir;
      return (av - bv) * dir;
    });
    return list;
  }

  function renderProjection() {
    const days = resolveProjectDays();
    const model = state.projectModel;
    const modelLabel = {
      velocity: '7d pace',
      baseline: '30d pace',
      accel: 'accel trend',
    }[model] || model;

    const asOf = (state.data.summary && state.data.summary.as_of) || '';
    const target = asOf ? addDaysISO(asOf, days) : '';
    const sumEl = $('proj-summary');
    if (sumEl) {
      sumEl.textContent = days <= 0
        ? 'horizon 0d · no projection'
        : `+${days}d → ${target || '?'} · ${modelLabel}`;
    }

    // Live header labels: preserve .th-sort-btn so keyboard + click sorting keeps working
    const thScore = $('th-proj-score');
    const thPlace = $('th-proj-rank');
    const thDelta = $('th-rank-delta');
    if (thScore) {
      const btn = thScore.querySelector('.th-sort-btn') || thScore;
      if (days <= 0) {
        btn.innerHTML = '<span>Score then</span>';
        thScore.title = 'Set a projection horizon above to estimate future scores.';
      } else {
        btn.innerHTML = `<span>Score then<span class="th-sub">@ ${esc(target || ('+' + days + 'd'))}</span></span>`;
        thScore.title =
          `Estimated total score on ${target || ('+' + days + ' days')}, ` +
          `if this runner keeps the “${modelLabel}” model for ${days} day(s). ` +
          `Does not account for rest days, burnout, or contest rule changes.`;
      }
    }
    if (thPlace) {
      const btn = thPlace.querySelector('.th-sort-btn') || thPlace;
      if (days <= 0) {
        btn.innerHTML = '<span>Proj place</span>';
        thPlace.title = 'Set a projection horizon above to estimate future rank.';
      } else {
        btn.innerHTML = `<span>Proj place<span class="th-sub">@ ${esc(target || ('+' + days + 'd'))}</span></span>`;
        thPlace.title =
          `Projected contest rank on ${target || ('+' + days + ' days')} ` +
          `if everyone keeps their “${modelLabel}” for ${days} day(s). ` +
          `Everyone is re-ranked by projected score.`;
      }
    }
    if (thDelta) {
      thDelta.title =
        days <= 0
          ? 'Places gained (↑) or lost (↓) at the projection horizon versus current rank.'
          : `Places gained (↑) or lost (↓) by ${target || ('+' + days + 'd')} versus current rank. ` +
            `↑2 means two places higher; ↓1 means one place lower.`;
    }

    const customWrap = $('proj-custom-wrap');
    const customInput = $('proj-custom-days');
    if (customWrap) customWrap.style.display = state.projectHorizon === 'custom' ? '' : 'none';
    if (customInput && state.projectHorizon === 'custom' && document.activeElement !== customInput) {
      customInput.value = String(days);
    }

    const list = state.projected || [];
    const podium = list.slice(0, 5);
    const pod = $('proj-podium');
    if (pod) {
      if (!days) {
        pod.innerHTML = '<div class="band-empty">Set a horizon above to project places</div>';
      } else {
        pod.innerHTML = podium.map(u => personRow(u,
          `<span class="proj-rank">#${u.projected_rank}</span>` +
          `<span class="unit">${fmtDelta(u.rank_delta)} · ${fmt(u.projected_score, 0)} pts</span>`
        )).join('') || '<div class="band-empty">No runners</div>';
      }
    }

    const movers = list
      .filter(u => u.rank_delta !== 0)
      .slice()
      .sort((a, b) => Math.abs(b.rank_delta) - Math.abs(a.rank_delta))
      .slice(0, 8);
    const mov = $('proj-movers');
    if (mov) {
      if (!days) {
        mov.innerHTML = '<div class="band-empty">—</div>';
      } else if (!movers.length) {
        mov.innerHTML = '<div class="band-empty">No place changes at this pace</div>';
      } else {
        mov.innerHTML = movers.map(u => personRow(u,
          `${fmtDelta(u.rank_delta)}<span class="unit">#${u.rank} → #${u.projected_rank}</span>`
        )).join('');
      }
    }

    // sync horizon select
    const hSel = $('proj-horizon');
    if (hSel && hSel.value !== state.projectHorizon) hSel.value = state.projectHorizon;
    const mSel = $('proj-model');
    if (mSel && mSel.value !== state.projectModel) mSel.value = state.projectModel;
  }

  function renderTable() {
    const body = $('race-tbody');
    const list = sortedUsers();
    const meId = resolveMeUserId((state.data && state.data.users) || []);
    body.innerHTML = list.map(u => {
      const accelCls = u.acceleration > 1 ? 'pos' : u.acceleration < -1 ? 'neg' : 'muted-cell';
      const isMe = Boolean(meId && u.user_id === meId);
      const isHl = state.hlUser === u.user_id;
      const rowCls = [isHl ? 'hl' : '', isMe ? 'is-me' : ''].filter(Boolean).join(' ');
      const catchTxt = u.days_to_catch != null && u.days_to_catch > 0
        ? `${fmt(u.days_to_catch, 0)}d`
        : '—';
      const pRank = u.projected_rank != null ? u.projected_rank : '—';
      const pScore = u.projected_score != null ? fmt(u.projected_score, 0) : '—';
      const uid = esc(u.user_id);
      const pinBtn = isMe
        ? `<span class="sb-you">YOU</span><button type="button" class="btn-pin-me is-pinned" data-pin-action="unpin" data-unpin="1" data-pin-uid="${uid}" title="Unpin yourself">Unpin</button>`
        : `<button type="button" class="btn-pin-me" data-pin-action="pin" data-pin-uid="${uid}" title="Pin as me (YOU)">Pin as me</button>`;
      const rankCell = (isMe && u.live_rank_jump > 0)
        ? `${u.rank}<span class="race-jump-badge">#${u.base_rank}→#${u.rank}</span>`
        : `${u.rank}`;
      const scoreCell = (isMe && u.unsubmitted_added > 0)
        ? `${fmt(u.score, 1)}<span class="race-local-plus">+${fmt(u.unsubmitted_added, 1)}</span>`
        : fmt(u.score, 1);
      return `<tr class="${rowCls}" data-uid="${uid}">
        <td class="mono">${rankCell}</td>
        <td class="mono proj-col proj-rank">${pRank}</td>
        <td class="mono proj-col">${fmtDelta(u.rank_delta)}</td>
        <td>
          <div class="cell-user">
            <img src="${esc(u.avatar_url)}" alt="" width="32" height="32" loading="lazy"/>
            <div class="cell-user-meta">
              <div class="cell-user-top"><button type="button" class="race-runner-btn${isHl ? ' hl' : ''}" data-uid="${uid}" aria-pressed="${isHl ? 'true' : 'false'}">${esc(u.display_name)}</button>${pinBtn}</div>
              <div class="id">${u.inactive_days > 3 ? u.inactive_days + 'd quiet' : (u.days_logged || 0) + ' days logged'}</div>
            </div>
          </div>
        </td>
        <td class="mono">${scoreCell}</td>
        <td class="mono proj-col">${pScore}</td>
        <td class="mono">${fmt(u.velocity_7d, 1)}</td>
        <td class="mono">${fmt(u.velocity_30d, 1)}</td>
        <td class="mono ${accelCls}">${u.acceleration > 0 ? '+' : ''}${fmt(u.acceleration, 1)}</td>
        <td><span class="pill ${esc(u.momentum)}">${esc(u.momentum)}</span></td>
        <td class="mono">${u.gap_above != null ? fmt(u.gap_above, 0) : '—'}</td>
        <td class="mono">${catchTxt}</td>
        <td>${sparkSVG(u.sparkline, u.color)}</td>
      </tr>`;
    }).join('');

    document.querySelectorAll('table.race-table th[data-sort]').forEach(th => {
      const on = th.getAttribute('data-sort') === state.sortKey;
      th.classList.toggle('sorted', on);
      th.setAttribute('aria-sort', on ? (state.sortDir === 1 ? 'ascending' : 'descending') : 'none');
      const target = th.querySelector('.th-sort-btn') || th;
      let ind = target.querySelector('.sort-ind');
      if (!ind) {
        ind = document.createElement('span');
        ind.className = 'sort-ind';
        ind.setAttribute('aria-hidden', 'true');
        target.appendChild(ind);
      }
      ind.textContent = on ? (state.sortDir === 1 ? '▲' : '▼') : '';
    });
  }

  function renderHighlightBar() {
    ensureEnhancedContainers();
    const bar = $('race-hl-bar');
    if (!bar) return;
    if (!state.data || !state.hlUser) {
      bar.hidden = true;
      bar.innerHTML = '';
      return;
    }
    const u = effectiveUsers().find(x => x.user_id === state.hlUser);
    if (!u) {
      bar.hidden = true;
      bar.innerHTML = '';
      return;
    }
    const color = u.color || 'var(--accent)';
    bar.hidden = false;
    bar.innerHTML =
      `<span class="race-hl-pill">` +
        `<span class="dot" style="background:${esc(color)}"></span>` +
        `<span>Highlighting <b>#${u.rank} ${esc(u.display_name)}</b> (${fmt(u.score, 1)} pts)</span>` +
      `</span>` +
      `<button type="button" class="btn-hl-clear" id="btn-hl-clear">Clear highlight</button>`;
  }

  function renderAll() {
    const d = state.data;
    if (!d) return;
    const c = d.contest || {};
    const s = d.summary || {};
    const cache = d.cache || {};

    recomputeProjection();

    if ($('race-title')) $('race-title').textContent = c.title || 'Contest race';
    if ($('race-sub')) {
      $('race-sub').textContent = (c.start && c.end)
        ? `${c.start} → ${c.end}`
        : 'Contest standings';
    }

    let daysLeft = '—';
    if (c.end) {
      const end = parseISODate(c.end);
      const asof = parseISODate(s.as_of) || new Date();
      if (end) {
        const ms = end - asof;
        const days = Math.ceil(ms / 86400000);
        daysLeft = days < 0 ? 'ended' : String(days);
      }
    }
    if ($('stat-days')) $('stat-days').textContent = daysLeft;
    if ($('stat-runners')) $('stat-runners').textContent = fmt(s.participant_count, 0);
    if ($('stat-asof')) $('stat-asof').textContent = s.as_of || '—';
    const effHighlights = effectiveHighlights();
    const hot = (effHighlights.heating || []).length;
    const cold = (effHighlights.cooling || []).length;
    const catchN = (effHighlights.catching_up || []).length;
    const pulse = $('race-pulse-line');
    if (pulse) pulse.textContent = `${hot} heating · ${catchN} catching · ${cold} cooling`;
    renderScoreboard();

    const age = cache.age_seconds;
    let cacheTxt = cache.hit
      ? `cached ${fmtAge(age)}`
      : `fresh · ${cache.activity_refreshed ?? '—'} updated`;
    if (cache.refreshing) cacheTxt += ' · refreshing…';
    else if (cache.stale) cacheTxt += ' · offline stale';
    if ($('cache-meta')) $('cache-meta').textContent = cacheTxt;

    syncChartModeButtons();
    renderHighlights(effHighlights);
    renderProjection();
    renderLegend();
    renderTable();
    drawChart();
    renderChartSummary();
    bindChartHover();
    applyHighlightDom();
  }

  function applyHighlightDom() {
    document.querySelectorAll('[data-uid]').forEach(el => {
      const on = el.getAttribute('data-uid') === state.hlUser;
      el.classList.toggle('hl', on);
      if (
        el.classList.contains('sb-row') ||
        el.classList.contains('person-row') ||
        el.classList.contains('race-runner-btn')
      ) {
        el.setAttribute('aria-pressed', on ? 'true' : 'false');
      }
    });
    renderHighlightBar();
  }

  async function load(force, opts) {
    opts = opts || {};
    const silent = Boolean(opts.silent);
    if (state._refreshPollTimer) {
      clearTimeout(state._refreshPollTimer);
      state._refreshPollTimer = null;
    }
    if (!silent) {
      state._refreshPollCount = 0;
      state._lastForce = Boolean(force);
    }
    const err = $('race-error');
    const loading = $('race-loading');
    const main = $('race-main');
    const btnRefresh = $('btn-refresh');
    const hasData = Boolean(state.data);
    if (!silent) {
      if (err) {
        err.style.display = 'none';
        err.innerHTML = '';
      }
      if (!hasData) {
        if (loading) loading.style.display = 'block';
        if (main) main.style.display = 'none';
      } else if (loading) {
        loading.style.display = 'none';
      }
      if (btnRefresh) {
        btnRefresh.disabled = true;
        btnRefresh.setAttribute('aria-busy', 'true');
        btnRefresh.textContent = 'Refreshing…';
      }
    }
    try {
      const url = force ? '/api/contest/momentum?force=1' : '/api/contest/momentum';
      const [momRes, ctxRes] = await Promise.all([
        fetch(url),
        fetch('/api/contest/race-context').catch(() => null),
      ]);
      if (!momRes.ok) {
        const t = await momRes.text();
        throw new Error(t || ('HTTP ' + momRes.status));
      }
      state.data = await momRes.json();
      if (ctxRes && ctxRes.ok) {
        try {
          state.raceContext = await ctxRes.json();
        } catch (e) {}
      }
      if (loading) loading.style.display = 'none';
      if (main) main.style.display = 'block';
      if (err) {
        err.style.display = 'none';
        err.innerHTML = '';
      }
      renderAll();

      // If server served stale cache while refreshing in background, poll gently until fresh
      const cache = (state.data && state.data.cache) || {};
      if (cache.refreshing && state._refreshPollCount < 10) {
        state._refreshPollCount += 1;
        state._refreshPollTimer = setTimeout(() => load(false, { silent: true }), 3500);
      }
    } catch (e) {
      if (!silent) {
        if (loading) loading.style.display = 'none';
        if (err) {
          err.style.display = 'flex';
          err.setAttribute('role', 'alert');
          const msg = 'Could not load contest data: ' + (e && e.message ? e.message : String(e));
          err.innerHTML =
            `<span class="race-error-msg">${esc(msg)}</span>` +
            `<button type="button" class="btn-race-retry" id="btn-race-retry">Retry</button>`;
        }
      }
    } finally {
      if (!silent && btnRefresh) {
        btnRefresh.disabled = false;
        if (typeof btnRefresh.removeAttribute === 'function') {
          btnRefresh.removeAttribute('aria-busy');
        } else {
          btnRefresh.setAttribute('aria-busy', 'false');
        }
        btnRefresh.textContent = 'Refresh';
      }
    }
  }

  Race = window.Race = {
    hl(uid, scroll) {
      const chartFold = $('race-chart-fold');
      if (scroll !== false && state.hlUser === uid && chartFold && !chartFold.open) {
        // Already highlighted (e.g. auto-pinned YOU) while chart is collapsed: open chart visibly!
        chartFold.open = true;
      } else {
        state.hlUser = state.hlUser === uid ? null : uid;
        if (scroll !== false && state.hlUser && chartFold && !chartFold.open) {
          chartFold.open = true;
        }
      }
      const legendEl = $('chart-legend');
      const hasExistingChip = Boolean(
        scroll === false &&
        state.hlUser &&
        legendEl &&
        typeof legendEl.querySelector === 'function' &&
        legendEl.querySelector(`button.legend-chip[data-uid="${CSS.escape(state.hlUser)}"]`)
      );
      if (!hasExistingChip) {
        renderLegend();
      }
      drawChart();
      renderChartSummary();
      applyHighlightDom();
      if (scroll !== false && state.hlUser) {
        const tableFold = $('race-table-fold');
        if (tableFold && tableFold.open) {
          const row = document.querySelector(`tr[data-uid="${CSS.escape(uid)}"]`);
          const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
          if (row && typeof row.scrollIntoView === 'function') {
            row.scrollIntoView({ block: 'nearest', behavior: reduced ? 'auto' : 'smooth' });
          }
        }
      }
    },
    clearHl() {
      state.hlUser = null;
      renderLegend();
      drawChart();
      renderChartSummary();
      applyHighlightDom();
    },
    pinMe(uid) {
      if (!uid) return;
      try {
        localStorage.setItem('race.meUserId', String(uid));
      } catch (e) {}
      state.hlUser = String(uid);
      state._pinnedHl = true;
      state.targetRankUserChosen = false;
      renderAll();
    },
    unpinMe() {
      try {
        const hasAuto = Boolean(
          (state.raceContext && state.raceContext.me_user_id) ||
          (window.RACE_ME && window.RACE_ME.username)
        );
        if (hasAuto) localStorage.setItem('race.meUserId', UNPINNED_SENTINEL);
        else localStorage.removeItem('race.meUserId');
      } catch (e) {}
      state.hlUser = null;
      state._pinnedHl = true;
      state.targetRankUserChosen = false;
      renderAll();
    },
    setIncludeUnsubmitted(on) {
      state.includeUnsubmitted = Boolean(on);
      try {
        localStorage.setItem('race.includeUnsubmitted', state.includeUnsubmitted ? '1' : '0');
      } catch (e) {}
      renderAll();
    },
    setTargetRank(rank) {
      const n = Number(rank);
      if (Number.isFinite(n) && n >= 1) {
        state.targetRank = Math.floor(n);
        state.targetRankUserChosen = true;
        if (state.data) {
          const users = effectiveUsers();
          renderTargetCalculator(users, resolveMeUserId(users));
        }
      }
    },
    setTargetScoreMode(mode) {
      state.targetScoreMode = mode === 'projected' ? 'projected' : 'current';
      if (state.data) {
        const users = effectiveUsers();
        renderTargetCalculator(users, resolveMeUserId(users));
      }
    },
    setTargetMedium(medium) {
      const m = VALID_TARGET_MEDIUMS.has(medium) ? medium : 'anime';
      state.targetMedium = m;
      try {
        localStorage.setItem('race.targetMedium', m);
      } catch (e) {}
      if (state.data) {
        const users = effectiveUsers();
        renderTargetCalculator(users, resolveMeUserId(users));
      }
    },
    refresh() { load(true); },
    retry() { load(state._lastForce); },
    setMode(m) {
      state.chartMode = m;
      state.hidden.clear();
      syncChartModeButtons();
      renderLegend();
      drawChart();
      renderChartSummary();
      applyHighlightDom();
    },
    setHorizon(key) {
      state.projectHorizon = key || '30';
      if (key === 'custom') {
        const n = Number(($('proj-custom-days') || {}).value);
        if (Number.isFinite(n) && n >= 0) state.projectDays = n;
      }
      recomputeProjection();
      renderProjection();
      renderTable();
      drawChart();
      renderChartSummary();
    },
    setModel(m) {
      state.projectModel = m || 'velocity';
      recomputeProjection();
      renderProjection();
      if (state.data) {
        const users = effectiveUsers();
        renderTargetCalculator(users, resolveMeUserId(users));
      }
      renderTable();
      drawChart();
      renderChartSummary();
    },
    setCustomDays(n) {
      state.projectHorizon = 'custom';
      state.projectDays = Math.max(0, Number(n) || 0);
      const hSel = $('proj-horizon');
      if (hSel) hSel.value = 'custom';
      recomputeProjection();
      renderProjection();
      renderTable();
      drawChart();
      renderChartSummary();
    },
    sort(key) {
      if (state.sortKey === key) state.sortDir *= -1;
      else {
        state.sortKey = key;
        // lower rank / projected_rank better; higher scores/vel better
        const ascKeys = new Set(['rank', 'projected_rank', 'display_name']);
        state.sortDir = ascKeys.has(key) ? 1 : -1;
      }
      renderTable();
    },
    filter(q) {
      state.filter = q;
      renderTable();
    },
  };

  window.addEventListener('resize', () => {
    if (state.data) drawChart();
  });
  const chartFold = $('race-chart-fold');
  if (chartFold) {
    chartFold.addEventListener('toggle', () => {
      if (chartFold.open && state.data) requestAnimationFrame(() => drawChart());
    });
  }
  const chartWrap = document.querySelector('.chart-wrap');
  if (chartWrap && typeof ResizeObserver === 'function') {
    new ResizeObserver(() => {
      if (state.data && (!chartFold || chartFold.open)) drawChart();
    }).observe(chartWrap);
  }

  function bindRowListDelegation(container) {
    if (!container || container._rowListBound) return;
    container._rowListBound = true;
    container.addEventListener('click', (ev) => {
      const t = ev.target;
      const row = t && typeof t.closest === 'function'
        ? t.closest('.sb-row[data-uid], .person-row[data-uid]')
        : null;
      if (row) {
        const uid = row.getAttribute('data-uid');
        if (uid) window.Race.hl(uid);
      }
    });
    container.addEventListener('keydown', (ev) => {
      if (ev.key !== 'Enter' && ev.key !== ' ') return;
      const t = ev.target;
      const row = t && typeof t.closest === 'function'
        ? t.closest('.sb-row[data-uid], .person-row[data-uid]')
        : null;
      if (row) {
        ev.preventDefault();
        const uid = row.getAttribute('data-uid');
        if (uid) window.Race.hl(uid);
      }
    });
  }

  // boot
  ['race-scoreboard', 'band-heating', 'band-catching', 'band-cooling', 'proj-podium', 'proj-movers']
    .forEach(id => bindRowListDelegation($(id)));

  const raceErrEl = $('race-error');
  if (raceErrEl) {
    raceErrEl.addEventListener('click', (ev) => {
      const t = ev.target;
      const retryBtn = t && typeof t.closest === 'function'
        ? t.closest('#btn-race-retry, .btn-race-retry')
        : null;
      if (retryBtn) window.Race.retry();
    });
  }

  document.querySelectorAll('table.race-table th[data-sort]').forEach(th => {
    const key = th.getAttribute('data-sort');
    const btn = th.querySelector('.th-sort-btn') || th;
    btn.addEventListener('click', () => Race.sort(key));
  });
  const raceTbody = $('race-tbody');
  if (raceTbody) {
    raceTbody.addEventListener('click', (ev) => {
      const target = ev.target;
      const pinBtn = target && typeof target.closest === 'function'
        ? target.closest('button.btn-pin-me')
        : null;
      if (pinBtn) {
        ev.stopPropagation();
        if (pinBtn.getAttribute('data-unpin') === '1' || pinBtn.getAttribute('data-pin-action') === 'unpin') {
          window.Race.unpinMe();
        } else {
          const pinUid = pinBtn.getAttribute('data-pin-uid');
          if (pinUid) window.Race.pinMe(pinUid);
        }
        return;
      }
      const runnerBtn = target && typeof target.closest === 'function'
        ? target.closest('button.race-runner-btn')
        : null;
      if (runnerBtn) {
        const uid = runnerBtn.getAttribute('data-uid');
        if (uid) window.Race.hl(uid);
        return;
      }
      const row = target && typeof target.closest === 'function'
        ? target.closest('tr[data-uid]')
        : null;
      if (row) {
        const uid = row.getAttribute('data-uid');
        if (uid) window.Race.hl(uid);
      }
    });
  }
  const search = $('race-search');
  if (search) search.addEventListener('input', () => Race.filter(search.value));
  const mode = $('chart-mode');
  if (mode) mode.addEventListener('change', () => Race.setMode(mode.value));
  const modeGroup = $('chart-mode-group');
  if (modeGroup) {
    modeGroup.addEventListener('click', (ev) => {
      const t = ev.target;
      const btn = t && typeof t.closest === 'function'
        ? t.closest('button.chart-mode-btn[data-chart-mode]')
        : null;
      if (btn) {
        const m = btn.getAttribute('data-chart-mode');
        if (m) Race.setMode(m);
      }
    });
  }
  const horizon = $('proj-horizon');
  if (horizon) horizon.addEventListener('change', () => Race.setHorizon(horizon.value));
  const model = $('proj-model');
  if (model) model.addEventListener('change', () => Race.setModel(model.value));
  const customDays = $('proj-custom-days');
  if (customDays) {
    customDays.addEventListener('change', () => Race.setCustomDays(customDays.value));
    customDays.addEventListener('input', () => {
      if (state.projectHorizon === 'custom') Race.setCustomDays(customDays.value);
    });
  }
  if ($('btn-refresh')) $('btn-refresh').addEventListener('click', () => Race.refresh());

  load(false);
})();
"""
