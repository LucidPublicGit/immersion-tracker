"""Shared CSS + nav — Yoru Studio aesthetic.

Nocturnal media command center: left media rail, deep indigo-slate surfaces,
crisp off-white typography, and electric teal primary actions.
"""

from app.web.icons import icon

SHARED_CSS = """
:root {
  /* Yoru Studio — deep indigo-slate surfaces */
  --paper: #0b0e14;
  --paper-2: #101520;
  --panel: #141a26;
  --panel-2: #1b2333;
  /* crisp off-white & cool slate ink (WCAG AA >= 4.5:1 on --panel-2) */
  --ink: #eef2f7;
  --ink-soft: #cbd5e1;
  --muted: #a0b2cb;
  --faint: #899bb7;
  --line: #232d40;
  --line-strong: #313f59;
  /* brand CTA — electric teal */
  --accent: #2dd4bf;
  --accent-hover: #14b8a6;
  --accent-ink: #042f2e;
  /* semantic status (dark-tuned) */
  --green: #34d399;
  --green-bg: rgba(16, 185, 129, 0.14);
  --amber: #fbbf24;
  --amber-bg: rgba(245, 158, 11, 0.14);
  --warn: var(--amber);
  --red: #fb7185;
  --red-bg: rgba(244, 63, 94, 0.16);
  --danger: var(--red);
  --blue: #38bdf8;
  --blue-bg: rgba(56, 189, 248, 0.14);
  /* external tool brand (icon tints only) */
  --plex: #e5a00d;
  --jellyfin: #00a4dc;
  --tautulli: #cc7b19;
  --sheets: #10b981;
  --youtube: #ff4444;
  --tadoku: #38bdf8;
  /* shape + frames */
  --radius: 10px;
  --border-ink: 1px solid var(--line-strong);
  --border-soft: 1px solid var(--line);
  --frame-work: 1px solid rgba(45, 212, 191, 0.35);
  --frame-quiet: 1px solid var(--line);
  /* spacing */
  --sp-1: 0.25rem;
  --sp-2: 0.5rem;
  --sp-3: 0.75rem;
  --sp-4: 1rem;
  --sp-5: 1.5rem;
  --sp-6: 2.5rem;
  /* type */
  --font: "IBM Plex Sans", "Segoe UI", system-ui, sans-serif;
  --mono: "IBM Plex Mono", "Cascadia Code", ui-monospace, Consolas, monospace;
  --display: "IBM Plex Sans", system-ui, sans-serif;
  --text-xs: 0.70rem;
  --text-sm: 0.82rem;
  --text-md: 0.92rem;
  --text-lg: 1.12rem;
  --text-xl: 1.48rem;
  --text-metric: 2.05rem;
  /* layout */
  --page-max: 1440px;
  --page-max-wide: 1680px;
  --page-max-narrow: 980px;
  --topbar-h: 5.8rem;
  --rail-w: 224px;
  --sheet-shadow: 0 12px 32px rgba(0, 0, 0, 0.36);
  --radius-inner: 7px;
  --hit: 2.75rem;
  --control-fs: 0.88rem;
}
*, *::before, *::after { box-sizing: border-box; }
html {
  scroll-behavior: smooth;
  color-scheme: dark;
}
body {
  margin: 0;
  min-height: 100vh;
  min-height: 100dvh;
  font-family: var(--font);
  font-size: var(--text-md);
  padding-left: env(safe-area-inset-left, 0);
  padding-right: env(safe-area-inset-right, 0);
  padding-bottom: env(safe-area-inset-bottom, 0);
  background-color: var(--paper);
  color: var(--ink);
  line-height: 1.48;
  -webkit-font-smoothing: antialiased;
}
@media (min-width: 960px) {
  body {
    padding-left: var(--rail-w);
  }
}
:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
:focus {
  scroll-margin-top: calc(var(--topbar-h) + 0.75rem);
}
.skip-link {
  position: absolute;
  left: -9999px;
  top: 0.5rem;
  z-index: 100;
  padding: 0.55rem 0.9rem;
  background: var(--accent);
  color: var(--accent-ink);
  font-weight: 700;
  font-size: var(--text-sm);
  text-decoration: none;
  border-radius: var(--radius-inner);
}
.skip-link:focus,
.skip-link:focus-visible {
  left: 0.5rem;
  outline: 2px solid var(--ink);
  outline-offset: 2px;
  color: var(--accent-ink);
  text-decoration: none;
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
a { color: var(--blue); text-decoration: none; }
a:hover { text-decoration: underline; text-underline-offset: 2px; }
code {
  font-family: var(--mono);
  font-size: 0.86em;
  background: var(--panel-2);
  border: 1px solid var(--line);
  color: var(--accent);
  padding: 0.1rem 0.38rem;
  border-radius: 5px;
}

/* ── Top bar / Left Media Rail (Yoru Studio) ── */
.topbar {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 0.3rem;
  border-bottom: 1px solid var(--line);
  background: rgba(16, 21, 32, 0.96);
  backdrop-filter: blur(12px);
  color: var(--ink);
  position: sticky;
  top: 0;
  z-index: 30;
  overflow: visible;
  padding: calc(0.4rem + env(safe-area-inset-top, 0px)) 0.65rem 0.4rem;
}
.topbar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  min-width: 0;
}
.topbar-head-actions {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-shrink: 0;
}
.topbar-tools-toggle {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.35rem 0.65rem;
  min-height: var(--hit);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel);
  color: var(--ink-soft);
  font-size: var(--text-xs);
  font-weight: 700;
  white-space: nowrap;
  cursor: pointer;
}
.topbar-tools-toggle:hover,
.topbar-tools-toggle[aria-expanded="true"],
.topbar-tools-toggle.active {
  border-color: var(--accent);
  color: var(--accent);
  background: rgba(45, 212, 191, 0.14);
}
.topbar-brand {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.2rem 0.4rem;
  color: var(--ink);
  font-weight: 700;
  font-size: 0.95rem;
  letter-spacing: -0.01em;
  text-decoration: none;
  border-radius: var(--radius-inner);
  min-width: 0;
}
.topbar-brand:hover { text-decoration: none; background: rgba(255, 255, 255, 0.05); color: var(--ink); }
.topbar-brand.active { background: rgba(45, 212, 191, 0.1); }
.topbar-brand .mark {
  width: 30px; height: 30px;
  display: grid; place-items: center;
  border: 1px solid rgba(45, 212, 191, 0.35);
  background: #0b1220;
  color: var(--accent);
  flex-shrink: 0;
  border-radius: 8px;
  overflow: hidden;
  padding: 0;
}
.topbar-brand .mark img { width: 100%; height: 100%; display: block; object-fit: cover; }
.topbar-brand .mark svg { width: 18px; height: 18px; }
.topbar-brand .brand-text { display: flex; flex-direction: column; line-height: 1.15; gap: 0.05rem; min-width: 0; }
.topbar-brand .brand-text strong { font-weight: 700; font-size: 0.88rem; color: var(--ink); white-space: nowrap; }
.topbar-brand .brand-text span {
  font-weight: 600;
  font-size: 0.65rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted);
}
.rail-section-label {
  display: none;
  font-size: 0.64rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--faint);
  padding: 0.6rem 0.65rem 0.25rem;
}
.topbar-nav {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 0.25rem;
  width: 100%;
  min-width: 0;
  overflow-x: auto;
  overscroll-behavior-x: contain;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: none;
  padding-bottom: 0.1rem;
}
.topbar-nav.can-scroll-right {
  -webkit-mask-image: linear-gradient(to right, #000 0%, #000 calc(100% - 28px), transparent 100%);
  mask-image: linear-gradient(to right, #000 0%, #000 calc(100% - 28px), transparent 100%);
}
.topbar-nav.can-scroll-left {
  -webkit-mask-image: linear-gradient(to right, transparent 0%, #000 28px, #000 100%);
  mask-image: linear-gradient(to right, transparent 0%, #000 28px, #000 100%);
}
.topbar-nav.can-scroll-left.can-scroll-right {
  -webkit-mask-image: linear-gradient(to right, transparent 0%, #000 24px, #000 calc(100% - 24px), transparent 100%);
  mask-image: linear-gradient(to right, transparent 0%, #000 24px, #000 calc(100% - 24px), transparent 100%);
}
.topbar-nav::-webkit-scrollbar { display: none; }
.topbar-nav > a,
.topbar-nav > .nav-more > summary {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.45rem 0.75rem;
  min-height: var(--hit);
  color: var(--muted);
  font-size: var(--text-sm);
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
  flex-shrink: 0;
  background: transparent;
  cursor: pointer;
  font-family: inherit;
  list-style: none;
  border: none;
  border-radius: var(--radius-inner);
  transition: background 120ms ease, color 120ms ease;
}
.topbar-nav > a:hover,
.topbar-nav > .nav-more > summary:hover {
  background: rgba(255, 255, 255, 0.05);
  color: var(--ink);
  text-decoration: none;
}
.topbar-nav > a.active,
.topbar-nav > .nav-more.active > summary {
  color: var(--accent);
  background: rgba(45, 212, 191, 0.14);
}
/* Utilities accordion is shown inside desktop rail; on mobile it lives inside the tools drawer */
.topbar-nav > .nav-more { position: relative; display: none; align-items: center; flex-shrink: 0; }
.topbar-nav > .nav-more > summary { appearance: none; -webkit-appearance: none; }
.topbar-nav > .nav-more > summary::-webkit-details-marker { display: none; }
.topbar-nav > .nav-more > summary::marker { content: ""; }
.topbar-nav > .nav-more > summary::after { content: "▾"; font-size: 0.65rem; margin-left: 0.25rem; color: var(--muted); }
.topbar-nav > .nav-more[open] > summary { background: rgba(255, 255, 255, 0.08); color: var(--ink); }
.nav-more-menu {
  position: absolute;
  top: calc(100% + 4px);
  right: 0;
  left: auto;
  min-width: 11.5rem;
  max-width: calc(100vw - 1.5rem);
  background: var(--panel);
  border: 1px solid var(--line-strong);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.48);
  border-radius: var(--radius);
  padding: 0.35rem;
  z-index: 60;
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
}
.nav-more-menu a,
.topbar-drawer-links a {
  display: flex;
  align-items: center;
  min-height: 2.35rem;
  padding: 0.45rem 0.75rem;
  color: var(--ink-soft);
  font-size: var(--text-sm);
  font-weight: 500;
  text-decoration: none;
  border-radius: var(--radius-inner);
}
.nav-more-menu a:hover,
.topbar-drawer-links a:hover { background: var(--panel-2); color: var(--ink); text-decoration: none; }
.nav-more-menu a.active,
.topbar-drawer-links a.active { background: rgba(45, 212, 191, 0.14); color: var(--accent); font-weight: 700; }
.topbar-tools {
  display: none;
  position: absolute;
  top: calc(100% + 0.3rem);
  right: max(0.65rem, env(safe-area-inset-right, 0px));
  width: min(19rem, calc(100vw - 1.3rem));
  max-height: calc(100dvh - var(--topbar-h) - 1.25rem);
  overflow-y: auto;
  padding: 0.7rem;
  background: var(--panel);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.58);
  z-index: 70;
  flex-direction: column;
  gap: 0.55rem;
}
.topbar-tools.is-open { display: flex; }
.topbar-drawer-group-label {
  font-size: 0.68rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--faint);
  padding: 0.15rem 0.35rem 0;
}
.topbar-drawer-links {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  padding-bottom: 0.45rem;
  border-bottom: 1px solid var(--line);
}
.topbar-ext-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}
.tool-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.38rem 0.62rem;
  color: var(--ink-soft);
  font-size: var(--text-xs);
  font-weight: 600;
  text-decoration: none;
  background: var(--panel-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  white-space: nowrap;
  transition: border-color 120ms ease, color 120ms ease, background 120ms ease;
}
.tool-btn:hover { background: var(--paper-2); border-color: var(--line-strong); color: var(--ink); text-decoration: none; }
.tool-btn .ico { display: inline-flex; align-items: center; width: 14px; height: 14px; }
.tool-btn .ico svg { width: 14px; height: 14px; }
.tool-btn.plex .ico { color: #1a1a1a; background: var(--plex); border-radius: 3px; padding: 1px; }
.tool-btn.jellyfin .ico { color: var(--jellyfin); }
.tool-btn.tautulli .ico { color: var(--tautulli); }
.tool-btn.tadoku .ico { color: var(--tadoku); }
.tool-btn.sheets .ico { color: var(--sheets); }
.health-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.32rem 0.65rem;
  font-family: var(--mono);
  font-size: var(--text-xs);
  color: var(--accent);
  background: rgba(45, 212, 191, 0.1);
  border: 1px solid rgba(45, 212, 191, 0.25);
  border-radius: 999px;
  white-space: nowrap;
}
.health-chip.ok, .health-chip[hidden] { display: none; }
.health-chip.warn { color: var(--amber); background: var(--amber-bg); border-color: rgba(251, 191, 36, 0.3); }
.health-chip.bad { color: var(--red); background: var(--red-bg); border-color: rgba(251, 113, 133, 0.35); }
.rail-ql-btn {
  display: none;
  width: 100%;
  justify-content: center;
  align-items: center;
  gap: 0.4rem;
  padding: 0.55rem 0.8rem;
  border-radius: var(--radius-inner);
  border: none;
  background: var(--accent);
  color: var(--accent-ink);
  font-weight: 700;
  font-size: var(--text-sm);
  cursor: pointer;
  margin-top: 0.4rem;
}
.rail-ql-btn:hover { background: var(--accent-hover); }

/* Desktop Left Media Rail (>= 960px) */
@media (min-width: 960px) {
  .topbar {
    position: fixed;
    top: 0;
    left: 0;
    bottom: 0;
    width: var(--rail-w);
    flex-direction: column;
    flex-wrap: nowrap;
    align-items: stretch;
    gap: 0.25rem;
    padding: calc(0.85rem + env(safe-area-inset-top, 0px)) 0.7rem 0.85rem;
    border-bottom: none;
    border-right: 1px solid var(--line);
    background: var(--paper-2);
    overflow-y: auto;
  }
  .topbar-head {
    flex-direction: column;
    align-items: stretch;
    gap: 0.35rem;
  }
  .topbar-head-actions {
    width: 100%;
    justify-content: center;
  }
  .topbar-tools-toggle,
  .topbar-drawer-group-label,
  .topbar-drawer-links { display: none; }
  .rail-section-label { display: block; }
  .topbar-brand { padding: 0.35rem 0.45rem 0.75rem; border-bottom: 1px solid var(--line); border-radius: 0; margin-bottom: 0.15rem; }
  .topbar-brand .mark { width: 32px; height: 32px; }
  .topbar-nav {
    flex-direction: column;
    flex-wrap: nowrap;
    align-items: stretch;
    gap: 0.18rem;
    flex: 1 1 auto;
    overflow: visible;
    padding-bottom: 0;
    -webkit-mask-image: none !important;
    mask-image: none !important;
  }
  .topbar-nav > a,
  .topbar-nav > .nav-more > summary {
    width: 100%;
    min-height: 2.2rem;
    padding: 0.5rem 0.7rem;
    font-size: 0.88rem;
  }
  .topbar-nav > .nav-more { display: flex; flex-direction: column; align-items: stretch; }
  .nav-more-menu {
    position: static;
    box-shadow: none;
    background: rgba(255, 255, 255, 0.02);
    border: 1px solid var(--line);
    margin-top: 0.25rem;
    min-width: 0;
    max-width: none;
  }
  .topbar-tools {
    display: flex;
    position: static;
    width: auto;
    max-height: none;
    overflow: visible;
    background: transparent;
    border: 0;
    border-radius: 0;
    box-shadow: none;
    margin-top: auto;
    padding: 0.75rem 0 0;
    border-top: 1px solid var(--line);
    gap: 0.4rem;
  }
  .topbar-head-actions .health-chip {
    width: 100%;
    justify-content: center;
  }
  .tool-btn { background: var(--panel); padding: 0.32rem 0.58rem; }
  .rail-ql-btn { display: inline-flex; }
}

/* ── Layout: Yoru Studio workspace container ── */
.page {
  width: calc(100% - 2rem);
  max-width: var(--page-max);
  margin: 1.1rem auto 2.5rem;
  padding: 1.25rem 1.5rem 1.9rem;
  background: rgba(20, 26, 38, 0.65);
  border: 1px solid var(--line);
  box-shadow: var(--sheet-shadow);
  border-radius: 14px;
}
.page-wide { max-width: var(--page-max-wide); }
.page-narrow { max-width: var(--page-max-narrow); }
@media (max-width: 959px) {
  .page {
    padding-bottom: calc(5.25rem + env(safe-area-inset-bottom, 0px));
  }
}
@media (max-width: 700px) {
  .page {
    width: auto;
    margin: 0.55rem 0.45rem 1.5rem;
    padding: 0.85rem 0.75rem calc(5.25rem + env(safe-area-inset-bottom, 0px));
  }
}

/* Action ledger — Yoru Studio stat strip */
.ledger {
  display: grid;
  grid-template-columns: 1.2fr 1fr 1fr;
  gap: 0.65rem;
  border: none;
  background: transparent;
  margin-bottom: var(--sp-4);
  position: relative;
}
.ledger.ledger-queue {
  grid-template-columns: 1.2fr 1fr 1fr;
}
@media (max-width: 959px) {
  .ledger, .ledger.ledger-queue { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 520px) {
  .ledger, .ledger.ledger-queue { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .ledger > .ledger-cell:first-child:nth-last-child(3) { grid-column: 1 / -1; }
}
.ledger-cell {
  padding: 0.85rem 1rem;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  min-width: 0;
  background: var(--panel);
}
.ledger-cell.priority {
  border-color: var(--line-strong);
}
.ledger-cell.priority.has-work {
  background: var(--amber-bg);
}
.ledger-cell.priority.ready-cell.has-work {
  background: var(--blue-bg);
}
.ledger-cell .k {
  font-size: var(--text-xs);
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--muted);
  margin-bottom: 0.2rem;
  font-family: var(--mono);
}
.ledger-cell .v {
  font-family: var(--mono);
  font-size: clamp(1.45rem, 1.15rem + 1.3vw, 2.05rem);
  font-weight: 700;
  letter-spacing: -0.04em;
  font-variant-numeric: tabular-nums;
  line-height: 1.05;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.ledger-cell.priority .v { font-size: clamp(1.65rem, 1.25rem + 1.6vw, 2.35rem); }
.ledger-cell.priority.has-work .v { color: var(--amber); }
.ledger-cell.ready-cell.has-work .v { color: var(--blue); }
.ledger-cell .s {
  font-size: var(--text-xs);
  color: var(--faint);
  margin-top: 0.2rem;
  font-family: var(--mono);
}
/* Immersion volume — secondary ledger (context, not primary work) */
.immersion-panel {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  margin: var(--sp-3) 0 var(--sp-3);
  overflow: hidden;
}
.immersion-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.35rem 1rem;
  padding: 0.5rem 0.9rem;
  background: var(--panel-2);
  color: var(--ink);
  border-bottom: 1px solid var(--line-strong);
}
.immersion-head h2 {
  margin: 0;
  font-family: var(--display);
  font-size: var(--text-md);
  font-weight: 600;
  letter-spacing: 0.01em;
}
.immersion-sub {
  font-family: var(--mono);
  font-size: var(--text-xs);
  color: var(--muted);
  font-weight: 500;
}
.immersion-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 0;
}
.immersion-card {
  position: relative;
  padding: 0.85rem 0.95rem 0.75rem;
  border-right: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
  min-width: 0;
  background: var(--panel);
}
.immersion-card::before {
  content: "";
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 3px;
  background: var(--line-strong);
}
.immersion-card .ik {
  font-size: 0.68rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted);
  margin-bottom: 0.25rem;
}
.immersion-card .iv {
  font-family: var(--mono);
  font-size: clamp(1.12rem, 0.96rem + 0.7vw, 1.45rem); /* one step under pulse metrics */
  font-weight: 700;
  letter-spacing: -0.03em;
  font-variant-numeric: tabular-nums;
  line-height: 1.08;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.immersion-card .iu {
  font-size: 0.7rem;
  color: var(--faint);
  margin-top: 0.28rem;
  font-family: var(--mono);
}
.immersion-card.skeleton .iv { color: var(--faint); }
/* Tone: left rail + metric color only (no full-card gradients) */
.immersion-card.tone-listen::before { background: var(--blue); }
.immersion-card.tone-listen .iv { color: var(--blue); }
.immersion-card.tone-chars::before { background: var(--accent); }
.immersion-card.tone-chars .iv { color: var(--accent); }
.immersion-card.tone-pages::before { background: var(--green); }
.immersion-card.tone-pages .iv { color: var(--green); }
.immersion-card.tone-comic::before { background: #c084fc; }
.immersion-card.tone-comic .iv { color: #d8b4fe; }
.immersion-card.tone-sent::before { background: var(--amber); }
.immersion-card.tone-sent .iv { color: var(--amber); }
.immersion-card.tone-write::before { background: #34d399; }
.immersion-card.tone-write .iv { color: #6ee7b7; }
.immersion-card.tone-speak::before { background: #818cf8; }
.immersion-card.tone-speak .iv { color: #a5b4fc; }
.immersion-card.tone-study::before { background: var(--tadoku); }
.immersion-card.tone-study .iv { color: var(--tadoku); }
.immersion-card.tone-other::before { background: var(--muted); }
@media (max-width: 700px) {
  .immersion-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

/* Year immersion chart (collapsible, inside immersion panel) */
.immersion-chart-fold {
  border-top: 1px solid var(--line-strong);
  background: var(--panel-2);
}
.immersion-chart-fold > summary {
  list-style: none;
  cursor: pointer;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem 0.75rem;
  padding: 0.55rem 0.9rem;
  font-weight: 700;
  font-size: 0.82rem;
  color: var(--ink-soft);
  user-select: none;
  background: var(--paper-2);
  border-bottom: 1px solid transparent;
}
.immersion-chart-fold > summary::-webkit-details-marker { display: none; }
.immersion-chart-fold[open] > summary {
  border-bottom-color: var(--line);
  color: var(--ink);
}
.immersion-chart-fold > summary .chev {
  font-family: var(--mono);
  font-size: 0.75rem;
  opacity: 0.65;
  transition: transform 0.15s;
}
.immersion-chart-fold[open] > summary .chev { transform: rotate(90deg); }
.immersion-chart-fold > summary .chart-title {
  font-family: var(--display);
  font-weight: 600;
  letter-spacing: 0.01em;
}
.immersion-chart-fold > summary .chart-sub {
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 500;
  color: var(--muted);
  margin-left: auto;
}
.immersion-chart-body {
  padding: 0.55rem 0.75rem 0.85rem;
}
.immersion-chart-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem 0.55rem;
  margin-bottom: 0.45rem;
}
.immersion-chart-toolbar .hint {
  font-size: 0.7rem;
  color: var(--faint);
  font-family: var(--mono);
  margin-left: auto;
}
.series-chip {
  appearance: none;
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.35rem 0.6rem 0.35rem 0.45rem;
  min-height: 2rem;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  background: var(--panel);
  font-family: var(--font);
  font-size: 0.72rem;
  font-weight: 700;
  color: var(--ink-soft);
  cursor: pointer;
}
.series-chip:hover { background: var(--paper); color: var(--ink); }
.series-chip .dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.series-chip.on {
  border-color: var(--accent);
  color: var(--ink);
  background: var(--paper-2);
}
.series-chip.off {
  color: var(--faint);
  background: var(--paper);
  border-style: dashed;
  border-color: var(--line-strong);
}
.immersion-chart-wrap {
  position: relative;
  height: min(38dvh, 320px);
  min-height: 220px;
  border: 1px solid var(--line);
  background: var(--panel);
  border-radius: var(--radius-inner);
  overflow: hidden;
  touch-action: pan-y;
}
.immersion-chart-wrap canvas {
  width: 100% !important;
  height: 100% !important;
  display: block;
  cursor: crosshair;
}
.immersion-chart-tip {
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
  max-width: 240px;
  display: none;
  line-height: 1.4;
}
.immersion-chart-tip strong {
  display: block;
  margin-bottom: 0.15rem;
  font-size: 0.78rem;
}
.immersion-chart-tip .row {
  font-family: var(--mono);
  font-size: 0.72rem;
  opacity: 0.92;
  display: flex;
  align-items: center;
  gap: 0.35rem;
}
.immersion-chart-tip .row .dot {
  width: 7px; height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}
.immersion-chart-empty {
  display: none;
  position: absolute;
  inset: 0;
  place-items: center;
  font-size: 0.85rem;
  color: var(--faint);
  font-weight: 600;
  text-align: center;
  padding: 1rem;
}
.immersion-chart-empty.show { display: grid; }

/* Activity heat map (GitHub-style contribution calendar) */
.immersion-heat-wrap {
  position: relative;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  border: 1px solid var(--line);
  background:
    linear-gradient(to right, var(--panel) 25%, rgba(20, 26, 38, 0)) left center / 24px 100% no-repeat local,
    linear-gradient(to left, var(--panel) 25%, rgba(20, 26, 38, 0)) right center / 24px 100% no-repeat local,
    radial-gradient(farthest-side at 0 50%, rgba(0, 0, 0, 0.45), transparent) left center / 14px 100% no-repeat scroll,
    radial-gradient(farthest-side at 100% 50%, rgba(0, 0, 0, 0.45), transparent) right center / 14px 100% no-repeat scroll,
    var(--panel);
  border-radius: var(--radius-inner);
  padding: 0.55rem 0.65rem 0.45rem;
  min-height: 120px;
}
.immersion-heat {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 0.35rem 0.45rem;
  min-width: min(100%, 720px);
  width: max-content;
  max-width: 100%;
}
.heat-dows {
  display: grid;
  grid-template-rows: repeat(7, var(--heat-cell, 12px));
  gap: var(--heat-gap, 3px);
  align-content: start;
  padding-top: 1.15rem; /* align under month row */
}
.heat-dows span {
  font-family: var(--mono);
  font-size: 0.62rem;
  font-weight: 600;
  color: var(--faint);
  line-height: var(--heat-cell, 12px);
  height: var(--heat-cell, 12px);
  text-align: right;
  padding-right: 0.1rem;
  user-select: none;
}
.heat-dows span.blank { visibility: hidden; }
.heat-main {
  display: flex;
  flex-direction: column;
  gap: 0.28rem;
  min-width: 0;
}
.heat-months {
  display: flex;
  position: relative;
  height: 0.9rem;
  font-family: var(--mono);
  font-size: 0.62rem;
  font-weight: 600;
  color: var(--muted);
  user-select: none;
}
.heat-months span {
  position: absolute;
  top: 0;
  white-space: nowrap;
}
.heat-weeks {
  display: flex;
  gap: var(--heat-gap, 3px);
}
.heat-week {
  display: grid;
  grid-template-rows: repeat(7, var(--heat-cell, 12px));
  gap: var(--heat-gap, 3px);
}
.heat-cell {
  width: var(--heat-cell, 12px);
  height: var(--heat-cell, 12px);
  min-width: var(--heat-cell, 12px);
  min-height: var(--heat-cell, 12px);
  border-radius: 2px;
  border: 1px solid var(--line);
  background: var(--paper-2);
  box-sizing: border-box;
  cursor: default;
  padding: 0;
  margin: 0;
  font-size: 0;
  line-height: 0;
  font-weight: 400;
  appearance: none;
  display: block;
  color: transparent;
}
button.heat-cell:hover {
  background: inherit; /* override global button:hover */
}
.heat-cell.future {
  background: transparent;
  border-color: transparent;
  pointer-events: none;
}
.heat-cell.l0 { background: #182030; border-color: rgba(255, 255, 255, 0.05); }
.heat-cell.l1 { background: #134e4a; border-color: rgba(45, 212, 191, 0.15); }
.heat-cell.l2 { background: #0f766e; border-color: rgba(45, 212, 191, 0.25); }
.heat-cell.l3 { background: #14b8a6; border-color: rgba(45, 212, 191, 0.35); }
.heat-cell.l4 { background: #2dd4bf; border-color: rgba(94, 234, 212, 0.5); }
button.heat-cell.l0:hover { background: #222c42; }
button.heat-cell.l1:hover { background: #115e59; }
button.heat-cell.l2:hover { background: #0d9488; }
button.heat-cell.l3:hover { background: #2dd4bf; }
button.heat-cell.l4:hover { background: #5eead4; }
.heat-cell:not(.future):hover,
.heat-cell:not(.future):focus-visible {
  outline: 2px solid var(--ink);
  outline-offset: 1px;
  z-index: 1;
  position: relative;
}
button.heat-cell {
  min-height: 0;
  min-width: 0;
  padding: 0;
}
.immersion-heat-legend {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.28rem;
  margin-top: 0.4rem;
  font-family: var(--mono);
  font-size: 0.68rem;
  font-weight: 600;
  color: var(--faint);
}
.immersion-heat-legend .heat-swatch {
  width: 11px;
  height: 11px;
  border-radius: 2px;
  border: 1px solid var(--line);
  display: inline-block;
}
.immersion-heat-legend .heat-swatch.l0 { background: #182030; }
.immersion-heat-legend .heat-swatch.l1 { background: #134e4a; }
.immersion-heat-legend .heat-swatch.l2 { background: #0f766e; }
.immersion-heat-legend .heat-swatch.l3 { background: #14b8a6; }
.immersion-heat-legend .heat-swatch.l4 { background: #2dd4bf; }
@media (max-width: 700px) {
  .immersion-heat {
    --heat-cell: 10px;
    --heat-gap: 2px;
  }
}

.mast {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.35rem 1rem;
  margin: 0 0 1rem;
  padding: 0 0 0.85rem;
  border-bottom: 1px solid var(--line);
}
.mast h1 {
  margin: 0;
  font-family: var(--display);
  font-size: clamp(1.2rem, 1.05rem + 0.85vw, 1.48rem);
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.15;
  text-wrap: balance;
}
.inbox-sync-bar {
  flex: 1 1 100%;
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  align-items: center;
}
#gsm-refresh-btn.gsm-busy {
  opacity: 0.75;
  cursor: wait;
}
.mast .meta {
  font-size: var(--text-xs);
  color: var(--muted);
  font-family: var(--mono);
}
.status-dot {
  display: inline-block;
  width: 8px; height: 8px;
  border-radius: 50%;
  background: var(--green);
  margin-right: 0.35rem;
  vertical-align: middle;
}
.status-dot.warn { background: var(--amber); }
.status-dot.bad { background: var(--red); }

/* Queue page chrome (non-collapsible full page) — work frame */
.queue-page-chrome {
  border: var(--frame-work);
  border-radius: var(--radius);
  background: var(--panel);
  margin: 0.5rem 0 1rem;
  padding: 0.75rem 0.85rem 1rem;
}
.queue-page-chrome .fold-toolbar { margin-top: 0; }
/* Collapsible blocks — work frame (primary ops) */
.fold {
  border: var(--frame-work);
  background: var(--panel);
  margin: 0.5rem 0 0.85rem;
}
/* Quiet folds: secondary (GSM, recent, etc.) — don't shout ink heads */
.fold.fold-quiet {
  border: var(--frame-quiet);
  margin: 0.45rem 0 0.65rem;
}
.fold.fold-quiet > summary {
  background: var(--panel-2);
  color: var(--ink);
  border-bottom: 1px solid var(--line);
  font-size: var(--text-sm);
  font-weight: 700;
}
.fold.fold-quiet > summary .count-badge.zero {
  background: var(--line-strong);
  color: var(--ink);
}
.fold.fold-quiet > summary .sub { color: var(--muted); opacity: 1; }
.fold > summary {
  list-style: none;
  cursor: pointer;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.85rem;
  padding: 0.65rem 0.9rem;
  background: var(--panel-2);
  color: var(--ink);
  border-bottom: 1px solid var(--line);
  font-weight: 700;
  font-size: 0.9rem;
  user-select: none;
}
.fold > summary::-webkit-details-marker { display: none; }
.fold > summary .chev {
  font-family: var(--mono);
  font-size: 0.85rem;
  opacity: 0.7;
  transition: transform 0.15s;
}
.fold[open] > summary .chev { transform: rotate(90deg); }
.fold > summary .count-badge {
  font-family: var(--mono);
  font-size: 0.78rem;
  font-weight: 700;
  background: var(--accent);
  color: var(--accent-ink);
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
}
.fold > summary .count-badge.zero { background: var(--line-strong); color: var(--muted); }
.fold > summary .sub {
  font-weight: 500;
  font-size: 0.78rem;
  color: var(--muted);
  margin-left: auto;
}
.fold-body { padding: 0.75rem 0.85rem 1rem; }
.fold-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
  margin-bottom: 0.75rem;
  padding-bottom: 0.65rem;
  border-bottom: 1px solid var(--line);
}
.inbox-ops-bar {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
  flex: 1 1 auto;
  min-width: 0;
}
/* Sticky submit/msg on Inbox only — clears mobile topbar via live --topbar-h, sits flush on desktop rail */
.page-inbox .inbox-ops-bar {
  position: sticky;
  top: var(--topbar-h);
  z-index: 15;
  background: var(--panel);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  margin: 0 0 0.45rem;
  padding: 0.5rem 0.65rem;
}
@media (min-width: 960px) {
  .page-inbox .inbox-ops-bar {
    top: 0.5rem;
  }
}
.page-inbox .fold-toolbar {
  align-items: flex-start;
}
.page-inbox {
  padding-bottom: calc(5.5rem + env(safe-area-inset-bottom, 0px));
}
.page-inbox .mast .count-badge {
  vertical-align: middle;
}
.fold-toolbar .msg {
  font-size: 0.8rem;
  color: var(--muted);
  font-family: var(--mono);
  min-height: 1.1em;
  flex: 1;
  white-space: normal;
  line-height: 1.35;
  max-width: min(48rem, 100%);
}
.fold-toolbar .links {
  font-size: 0.78rem;
  color: var(--muted);
}
.process-cluster {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  flex-shrink: 0;
}
.auto-chip {
  font-family: var(--mono);
  font-size: 0.75rem;
  font-weight: 500;
  letter-spacing: 0.02em;
  color: var(--muted);
  opacity: 0.9;
  white-space: nowrap;
  user-select: none;
  padding: 0.15rem 0.15rem;
}
.auto-chip.off { color: var(--faint); }
.auto-chip.soon { color: var(--accent); }
.contest-line {
  font-size: 0.78rem;
  color: var(--muted);
  margin: 0 0 0.65rem;
  font-family: var(--mono);
}
.session-banner {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  margin: 0 0 0.75rem;
  padding: 0.65rem 0.85rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--paper-2);
  font-size: 0.82rem;
  line-height: 1.35;
}
.session-banner.hidden { display: none; }
.session-banner.bad {
  border-color: rgba(251, 113, 133, 0.4);
  background: var(--red-bg);
  color: #fecdd3;
}
.session-banner.warn {
  border-color: rgba(251, 191, 36, 0.4);
  background: var(--amber-bg);
  color: #fde68a;
}
.session-banner a { color: inherit; font-weight: 700; }
.session-banner-form {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  align-items: center;
}
.session-banner-form input {
  flex: 1 1 10rem;
  min-width: 8rem;
  font-family: var(--mono);
  font-size: 0.78rem;
  padding: 0.35rem 0.55rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
}
.session-banner-form input[type="password"] {
  flex: 1 1 10rem;
}
.session-banner-form button:disabled {
  opacity: 0.55;
  cursor: wait;
}

/* GSM fold (Queue / Home) */
.fold-gsm .gsm-banner {
  padding: 0.6rem 0.75rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  font-size: 0.86rem;
  line-height: 1.4;
  margin-bottom: 0.75rem;
}
.fold-gsm .gsm-banner.ok { border-color: color-mix(in srgb, var(--green) 40%, var(--line)); }
.fold-gsm .gsm-banner.warn { border-color: color-mix(in srgb, var(--amber) 45%, var(--line)); }
.fold-gsm .gsm-banner.bad { border-color: color-mix(in srgb, var(--red) 45%, var(--line)); }
.fold-gsm .gsm-stats {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.55rem;
  margin-bottom: 0.75rem;
}
@media (max-width: 520px) {
  .fold-gsm .gsm-stats { grid-template-columns: 1fr; }
}
.fold-gsm .gsm-stat {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  padding: 0.55rem 0.7rem;
}
.fold-gsm .gsm-stat .k {
  font-size: 0.7rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
  font-weight: 600;
}
.fold-gsm .gsm-stat .v {
  font-family: var(--mono);
  font-size: 1.25rem;
  font-weight: 700;
  margin-top: 0.15rem;
}
.fold-gsm .gsm-stat .s {
  font-size: 0.78rem;
  color: var(--muted);
  margin-top: 0.15rem;
}
.fold-gsm .gsm-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin-bottom: 0.35rem;
}
.fold-gsm .gsm-msg {
  min-height: 1.1rem;
  font-size: 0.82rem;
  font-family: var(--mono);
  margin: 0.25rem 0 0.5rem;
}
.fold-gsm .gsm-msg.ok { color: var(--green); }
.fold-gsm .gsm-msg.warn { color: var(--amber); }
.fold-gsm .gsm-msg.bad { color: var(--red); }
.fold-gsm .gsm-count-meta {
  margin: 0 0 0.55rem;
  padding: 0.5rem 0.65rem;
  border: 1px dashed var(--line);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  font-size: 0.8rem;
  line-height: 1.4;
}
.fold-gsm .gsm-count-delta {
  display: block;
  color: var(--muted);
  font-family: var(--mono);
  font-size: 0.78rem;
}
.fold-gsm .gsm-adv-auto {
  margin-top: 0.55rem;
}
.fold-gsm .gsm-table-wrap {
  max-height: 14rem;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  margin-bottom: 0.65rem;
}
.fold-gsm .gsm-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.84rem;
}
.fold-gsm .gsm-table th,
.fold-gsm .gsm-table td {
  padding: 0.4rem 0.55rem;
  border-bottom: 1px solid var(--line);
  text-align: left;
}
.fold-gsm .gsm-table th {
  color: var(--muted);
  font-weight: 600;
  position: sticky;
  top: 0;
  background: var(--panel);
}
.fold-gsm .gsm-table .gsm-col-check {
  width: 1.75rem;
  padding-left: 0.45rem;
  padding-right: 0.15rem;
  vertical-align: middle;
}
.fold-gsm .gsm-table .gsm-col-check input {
  width: 1rem;
  height: 1rem;
  margin: 0;
  cursor: pointer;
  accent-color: var(--accent);
}
.fold-gsm .gsm-table .gsm-clear-game {
  margin-left: 0.5rem;
  padding: 0.15rem 0.45rem;
  font-size: 0.75rem;
  vertical-align: middle;
}
.fold-gsm .gsm-table tr.gsm-row-off td:not(.gsm-col-check) {
  opacity: 0.45;
}

/* Audiobookshelf panel */
.fold-abs .abs-body { display: flex; flex-direction: column; gap: 0.65rem; }
.fold-abs .abs-banner { margin-bottom: 0; }
.fold-abs .abs-timeline {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
  padding: 0.7rem 0.8rem 0.65rem;
}
.fold-abs .abs-timeline-labels {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  margin-bottom: 0.45rem;
}
.fold-abs .abs-tl-side { display: flex; flex-direction: column; gap: 0.1rem; min-width: 0; }
.fold-abs .abs-tl-right { text-align: right; align-items: flex-end; }
.fold-abs .abs-tl-k {
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  font-weight: 600;
}
.fold-abs .abs-tl-v {
  font-family: var(--mono);
  font-size: 0.92rem;
  font-weight: 650;
  color: var(--ink);
}
.fold-abs .abs-bar-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 0.9rem;
  margin-top: 0.45rem;
  font-size: 0.76rem;
  color: var(--muted);
  align-items: center;
}
.fold-abs .abs-bar-total { margin-left: auto; }
.fold-abs .abs-dot {
  display: inline-block;
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  margin-right: 0.28rem;
  vertical-align: middle;
}
.fold-abs .abs-dot.logged { background: rgba(52, 211, 153, 0.35); }
.fold-abs .abs-dot.pending { background: var(--accent); }
.fold-abs .abs-dot.empty { background: color-mix(in srgb, var(--line) 70%, var(--panel-2)); border: 1px solid var(--line); box-sizing: border-box; }
/* Duration bar: already logged (light) | to log (dark) | remaining */
.fold-abs .abs-bar-stack {
  display: flex;
  flex-direction: column;
  gap: 0.22rem;
  width: 100%;
  min-width: 0;
}
.fold-abs .abs-dur-bar {
  display: flex;
  width: 100%;
  height: 8px;
  border-radius: 999px;
  overflow: hidden;
  background: color-mix(in srgb, var(--line) 45%, var(--panel-2, var(--panel)));
  border: 1px solid var(--line);
}
.fold-abs .abs-dur-bar .abs-seg {
  display: block;
  height: 100%;
  min-width: 0;
  flex: 0 0 auto; /* width set inline as % of bar */
  box-sizing: border-box;
}
.fold-abs .abs-dur-bar .abs-seg.logged {
  background: rgba(52, 211, 153, 0.35); /* already logged */
}
.fold-abs .abs-dur-bar .abs-seg.pending {
  background: var(--accent); /* to log */
}
.fold-abs .abs-dur-bar .abs-seg.empty {
  background: color-mix(in srgb, var(--line) 35%, var(--panel-2, var(--panel)));
}
.fold-abs .abs-dur-total {
  font-size: 0.68rem;
  line-height: 1.15;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.fold-abs .abs-dur-total .abs-dur-k {
  text-transform: uppercase;
  letter-spacing: 0.04em;
  font-weight: 650;
  font-size: 0.62rem;
  margin-right: 0.2rem;
}
.fold-abs .abs-dur-total.muted { color: var(--faint); font-style: italic; }
.fold-abs .abs-actions { margin-bottom: 0; }
.fold-abs .abs-list-wrap {
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--panel);
  overflow: hidden;
}
.fold-abs .abs-list-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.4rem 0.65rem;
  border-bottom: 1px solid var(--line);
  background: var(--panel-2, var(--paper-2));
  font-size: 0.78rem;
  color: var(--muted);
}
.fold-abs .abs-select-all {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  cursor: pointer;
  user-select: none;
  color: var(--ink-soft, var(--ink));
  font-weight: 600;
}
.fold-abs .abs-select-all input {
  width: 1rem;
  height: 1rem;
  margin: 0;
  accent-color: var(--accent);
  cursor: pointer;
}
/* Table = hard column lock across rows */
.fold-abs .abs-list-scroll {
  max-height: 18rem;
  overflow: auto;
  scrollbar-gutter: stable;
}
.fold-abs .abs-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: auto;
}
.fold-abs .abs-col-check { width: 2.25rem; }
.fold-abs .abs-col-cover { width: 3.25rem; }
.fold-abs .abs-col-main { width: auto; }
.fold-abs .abs-col-bar { width: clamp(6rem, 18vw, 11rem); }
.fold-abs .abs-col-mins { width: 4.8rem; }
.fold-abs .abs-col-log { width: 3.75rem; }
.fold-abs .abs-table td {
  padding: 0.5rem 0.4rem;
  vertical-align: middle;
  border-bottom: 1px solid var(--line);
}
.fold-abs .abs-table tr:last-child td { border-bottom: 0; }
.fold-abs .abs-row:hover td {
  background: color-mix(in srgb, var(--accent) 5%, transparent);
}
.fold-abs .abs-td-check {
  padding-left: 0.55rem;
  padding-right: 0.15rem;
  text-align: center;
}
.fold-abs .abs-check {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin: 0;
}
.fold-abs .abs-check input {
  width: 1rem;
  height: 1rem;
  margin: 0;
  accent-color: var(--accent);
  cursor: pointer;
}
.fold-abs .abs-td-cover {
  width: 3.25rem;
  text-align: center;
}
.fold-abs .abs-cover {
  display: inline-block;
  width: 40px;
  height: 40px;
  border-radius: 6px;
  object-fit: cover;
  vertical-align: middle;
  background: var(--paper-2, var(--panel-2));
  border: 1px solid var(--line);
}
.fold-abs .abs-cover-ph {
  background:
    linear-gradient(135deg,
      color-mix(in srgb, var(--line) 70%, transparent),
      color-mix(in srgb, var(--accent) 18%, var(--panel)));
}
.fold-abs .abs-td-main {
  min-width: 0;
  overflow: hidden;
}
.fold-abs .abs-title {
  font-weight: 650;
  font-size: 0.88rem;
  line-height: 1.25;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.fold-abs .abs-meta {
  font-size: 0.72rem;
  color: var(--muted);
  margin-top: 0.12rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.fold-abs .abs-td-bar {
  width: clamp(6rem, 18vw, 11rem);
  padding-left: 0.35rem;
  padding-right: 0.35rem;
}
.fold-abs .abs-td-mins {
  width: 5.25rem;
  text-align: right;
  white-space: nowrap;
  padding-right: 0.35rem;
  line-height: 1.15;
}
.fold-abs .abs-mins-val {
  font-family: var(--mono);
  font-size: 0.88rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--green);
}
.fold-abs .abs-mins-k {
  font-size: 0.62rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  font-weight: 650;
  color: var(--muted);
  margin-top: 0.1rem;
}
.fold-abs .abs-td-log {
  width: 3.5rem;
  padding-right: 0.55rem;
  padding-left: 0.15rem;
  text-align: right;
}
.fold-abs .abs-row-log {
  display: inline-block;
  width: 3rem;
  min-width: 3rem;
  max-width: 3rem;
  margin: 0;
  padding: 0.28rem 0;
  font-size: 0.78rem;
  line-height: 1.2;
  text-align: center;
  box-sizing: border-box;
}
.fold-abs .abs-empty {
  padding: 1rem 0.75rem;
  text-align: center;
  color: var(--muted);
  font-size: 0.84rem;
}
@media (max-width: 700px) {
  .fold-abs .abs-col-bar,
  .fold-abs .abs-td-bar,
  .fold-abs .abs-col-cover,
  .fold-abs .abs-td-cover,
  .fold-abs .abs-bar-legend { display: none; }
  .fold-abs .abs-title,
  .fold-abs .abs-meta {
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .fold-abs .abs-bar-total { margin-left: 0; width: 100%; }
}

/* Settings panels (Counting + Auto logging) */
.fold-gsm .gsm-adv {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel);
  padding: 0;
  overflow: hidden;
}
.fold-gsm .gsm-adv > summary {
  cursor: pointer;
  font-weight: 700;
  font-size: 0.84rem;
  padding: 0.55rem 0.75rem;
  list-style: none;
  color: var(--ink-soft);
  background: var(--panel-2);
  border-bottom: 1px solid transparent;
  user-select: none;
}
.fold-gsm .gsm-adv[open] > summary {
  border-bottom-color: var(--line);
  color: var(--ink);
}
.fold-gsm .gsm-adv > summary::-webkit-details-marker { display: none; }
.fold-gsm .gsm-adv > summary::before {
  content: "▸";
  display: inline-block;
  width: 1em;
  margin-right: 0.25rem;
  color: var(--muted);
  font-size: 0.78em;
  transition: transform 0.12s ease;
}
.fold-gsm .gsm-adv[open] > summary::before {
  transform: rotate(90deg);
}
.fold-gsm .gsm-settings {
  padding: 0.7rem 0.75rem 0.85rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.fold-gsm .gsm-hint {
  font-size: 0.8rem;
  color: var(--muted);
  line-height: 1.45;
  margin: 0;
  text-wrap: pretty;
}
.fold-gsm .gsm-toggle-list {
  display: flex;
  flex-direction: column;
  gap: 0;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
  overflow: hidden;
}
.fold-gsm .gsm-toggle {
  display: grid;
  grid-template-columns: 1.15rem 1fr;
  column-gap: 0.65rem;
  align-items: start;
  margin: 0;
  padding: 0.6rem 0.7rem;
  border-bottom: 1px solid var(--line);
  cursor: pointer;
  font-weight: 400;
  color: var(--ink);
}
.fold-gsm .gsm-toggle:last-child {
  border-bottom: 0;
}
.fold-gsm .gsm-toggle:hover {
  background: color-mix(in srgb, var(--panel) 70%, var(--panel-2));
}
.fold-gsm .gsm-toggle input[type="checkbox"] {
  margin: 0.2rem 0 0;
  width: 1rem;
  height: 1rem;
  accent-color: var(--accent);
  cursor: pointer;
  flex-shrink: 0;
}
.fold-gsm .gsm-toggle-text {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
}
.fold-gsm .gsm-toggle-title {
  font-size: 0.86rem;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
}
.fold-gsm .gsm-toggle-desc {
  font-size: 0.78rem;
  font-weight: 500;
  color: var(--muted);
  line-height: 1.4;
  text-wrap: pretty;
}
.fold-gsm .gsm-toggle-compact {
  align-items: center;
  padding: 0.45rem 0.55rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
  min-height: 2.4rem;
}
.fold-gsm .gsm-toggle-compact input[type="checkbox"] {
  margin-top: 0;
}
.fold-gsm .gsm-live-effect {
  margin: 0;
  padding: 0.5rem 0.65rem;
  font-size: 0.78rem;
  font-family: var(--mono);
  line-height: 1.4;
  color: var(--muted);
  background: var(--paper-2);
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-inner);
  text-wrap: pretty;
}
.fold-gsm .gsm-settings-footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
  padding-top: 0.15rem;
}
.fold-gsm .gsm-skip-history {
  font-size: 0.78rem;
  font-weight: 600;
  opacity: 0.92;
  margin-left: auto;
}
.fold-gsm .gsm-section {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  padding: 0.7rem 0.75rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
}
.fold-gsm .gsm-section + .gsm-section {
  margin-top: 0;
}
.fold-gsm .gsm-section-head {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
.fold-gsm .gsm-section-title {
  margin: 0;
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.03em;
  text-transform: uppercase;
  color: var(--ink);
  line-height: 1.3;
}
.fold-gsm .gsm-section-desc {
  margin: 0;
  font-size: 0.78rem;
  color: var(--muted);
  line-height: 1.4;
  font-weight: 500;
  text-wrap: pretty;
}
.fold-gsm .gsm-field-grid {
  display: grid;
  gap: 0.65rem 0.85rem;
  align-items: end;
}
.fold-gsm .gsm-field-grid-cont {
  grid-template-columns: auto minmax(6.5rem, 1fr) minmax(5.5rem, 1fr);
}
.fold-gsm .gsm-field-grid-daily {
  grid-template-columns: auto minmax(7.5rem, 10rem) minmax(0, 1fr);
  align-items: center;
}
.fold-gsm .gsm-field {
  display: flex;
  flex-direction: column;
  gap: 0.28rem;
  min-width: 0;
  margin: 0;
}
.fold-gsm .gsm-field-label {
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  text-transform: uppercase;
  color: var(--muted);
  line-height: 1.2;
}
.fold-gsm .gsm-field input[type="number"],
.fold-gsm .gsm-field select {
  width: 100%;
  max-width: 11rem;
  font: inherit;
  font-family: var(--mono);
  font-size: 0.86rem;
  font-variant-numeric: tabular-nums;
  padding: 0.4rem 0.5rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel);
  color: var(--ink);
  min-height: 2.15rem;
}
.fold-gsm .gsm-field select {
  max-width: 9.5rem;
  cursor: pointer;
}
.fold-gsm .gsm-field-mode .gsm-pref-mode {
  width: fit-content;
}
.fold-gsm .gsm-pref-mode {
  display: inline-flex;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  overflow: hidden;
  background: var(--panel);
}
.fold-gsm .gsm-pref-mode button {
  border: 0;
  border-radius: 0;
  background: transparent;
  padding: 0.4rem 0.85rem;
  font-size: 0.8rem;
  font-weight: 700;
  min-height: 2.15rem;
  color: var(--muted);
}
.fold-gsm .gsm-pref-mode button + button {
  border-left: 1px solid var(--line-strong);
}
.fold-gsm .gsm-pref-mode button:hover {
  background: color-mix(in srgb, var(--panel-2) 80%, var(--panel));
  color: var(--ink);
}
.fold-gsm .gsm-pref-mode button.on {
  background: var(--accent);
  color: var(--accent-ink);
}
.fold-gsm .gsm-pref-mode button.on:hover {
  background: var(--accent-hover);
  color: var(--accent-ink);
}
.fold-gsm .gsm-tz {
  margin: 0;
  font-size: 0.76rem;
  font-family: var(--mono);
  color: var(--muted);
  line-height: 1.35;
  align-self: end;
  padding-bottom: 0.45rem;
  min-width: 0;
}
@media (max-width: 560px) {
  .fold-gsm .gsm-field-grid-cont,
  .fold-gsm .gsm-field-grid-daily {
    grid-template-columns: 1fr 1fr;
  }
  .fold-gsm .gsm-field-mode,
  .fold-gsm .gsm-toggle-compact {
    grid-column: 1 / -1;
  }
  .fold-gsm .gsm-tz {
    grid-column: 1 / -1;
    padding-bottom: 0;
    align-self: start;
  }
  .fold-gsm .gsm-field input[type="number"],
  .fold-gsm .gsm-field select {
    max-width: none;
  }
  .fold-gsm .gsm-skip-history {
    margin-left: 0;
    width: 100%;
    text-align: left;
  }
}
.fold-gsm .gsm-stats.gsm-flash {
  animation: gsm-flash 0.7s ease;
}
@keyframes gsm-flash {
  0% { box-shadow: 0 0 0 0 transparent; }
  30% {
    box-shadow: 0 0 0 2px color-mix(in srgb, var(--accent) 55%, transparent);
    background: color-mix(in srgb, var(--accent) 8%, transparent);
  }
  100% { box-shadow: 0 0 0 0 transparent; }
}
.fold-gsm .gsm-stats.gsm-flash .gsm-stat {
  border-color: color-mix(in srgb, var(--accent) 40%, var(--line));
}
/* Unified .col-hide-sm breakpoint handled globally at max-width: 700px */

/* Queue groups (shared home + /queue) */
button {
  font-family: inherit;
  cursor: pointer;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  font-weight: 700;
  font-size: 0.82rem;
  padding: 0.4rem 0.75rem;
  min-height: 2rem;
  background: var(--panel-2);
  color: var(--ink);
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
}
button:hover { background: #232d42; border-color: var(--accent); }
button:active { background: var(--paper-2); }
button:disabled { opacity: 0.45; cursor: not-allowed; }
/* Primary CTA — process remains supported alias indefinitely */
button.process,
button.primary,
.btn.primary,
.btn-primary {
  background: var(--accent);
  color: var(--accent-ink);
  border-color: rgba(45, 212, 191, 0.45);
}
button.process:hover,
button.primary:hover,
.btn.primary:hover,
.btn-primary:hover { background: var(--accent-hover); }
/* Shared underline tab strip */
.app-tabs {
  display: flex;
  flex-wrap: nowrap;
  gap: 0.15rem;
  border-bottom: 1px solid var(--line-strong);
  margin-bottom: 0.65rem;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: thin;
}
.app-tab {
  appearance: none;
  border: none;
  border-radius: var(--radius-inner) var(--radius-inner) 0 0;
  background: transparent;
  font-family: inherit;
  font-size: var(--text-sm);
  font-weight: 700;
  color: var(--ink-soft);
  padding: 0.55rem 0.85rem;
  cursor: pointer;
  border-bottom: 3px solid transparent;
  margin-bottom: -1px;
  white-space: nowrap;
  flex-shrink: 0;
}
.app-tab:hover { color: var(--ink); background: var(--paper-2); }
.app-tab.active {
  color: var(--ink);
  border-bottom-color: var(--accent);
  background: var(--panel);
}
.empty-state {
  padding: 1.25rem 0.75rem;
  text-align: center;
  color: var(--muted);
  font-size: 0.9rem;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
}
.home-insight {
  border: var(--frame-quiet);
  background: var(--panel);
  margin: 0.55rem 0 0.75rem;
}
.home-insight > summary {
  list-style: none;
  cursor: pointer;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem 0.75rem;
  padding: 0.5rem 0.85rem;
  font-weight: 700;
  font-size: var(--text-sm);
  font-family: var(--display);
  color: var(--ink-soft);
  background: var(--panel-2);
  user-select: none;
}
.home-insight > summary::-webkit-details-marker { display: none; }
.home-insight[open] > summary { color: var(--ink); border-bottom: 1px solid var(--line); }
.home-insight > summary .chev {
  font-family: var(--mono);
  font-size: 0.75rem;
  opacity: 0.65;
  transition: transform 0.15s;
}
.home-insight[open] > summary .chev { transform: rotate(90deg); }
.help-fold {
  border: var(--frame-quiet);
  border-radius: var(--radius);
  background: var(--panel);
  margin: 0.5rem 0;
  overflow: hidden;
}
.help-fold > summary {
  list-style: none;
  cursor: pointer;
  padding: 0.5rem 0.85rem;
  font-size: var(--text-xs);
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted);
  user-select: none;
}
.help-fold > summary::-webkit-details-marker { display: none; }
.help-fold[open] > summary { border-bottom: 1px solid var(--line); color: var(--ink); }
.help-fold .help-body { padding: 0.75rem 0.95rem 1rem; }
@media (max-width: 900px) {
  .col-hide-md { display: none !important; }
}
@media (max-width: 700px) {
  .col-hide-sm { display: none !important; }
}
button.approve, button.approve-group {
  background: var(--accent);
  color: var(--accent-ink);
  border-color: transparent;
  font-weight: 700;
}
button.approve:hover, button.approve-group:hover { background: var(--accent-hover); }
button.skip, button.skip-group {
  background: var(--panel-2);
  color: var(--ink-soft);
  border-color: var(--line-strong);
}
button.skip:hover, button.skip-group:hover { background: rgba(251, 113, 133, 0.16); color: var(--red); border-color: rgba(251, 113, 133, 0.4); }
button.secondary { background: var(--panel-2); color: var(--ink); border-color: var(--line-strong); }
button.secondary:hover { background: #232d42; border-color: var(--accent); }
button.danger {
  background: rgba(244, 63, 94, 0.16);
  color: var(--red);
  border-color: rgba(251, 113, 133, 0.4);
}
button.danger:hover { background: rgba(244, 63, 94, 0.28); color: #ffe4e6; }
button.is-armed,
button.danger.log-del-btn.is-armed {
  background: #7f1d1d;
  color: #fff;
  border-color: rgba(251, 113, 133, 0.65);
  animation: log-del-pulse 1s ease infinite alternate;
}
button.is-armed:hover {
  background: #991b1b;
  color: #fff;
  border-color: var(--red);
}
button.is-armed-ok {
  background: var(--accent);
  color: var(--accent-ink);
  border-color: rgba(45, 212, 191, 0.7);
  animation: log-del-pulse 1s ease infinite alternate;
}
button.is-armed-ok:hover {
  background: var(--accent-hover);
  color: var(--accent-ink);
}
.th-sort-btn {
  appearance: none;
  border: 0;
  border-radius: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-transform: inherit;
  letter-spacing: inherit;
  padding: 0;
  min-height: 0;
  width: 100%;
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  justify-content: flex-start;
  cursor: pointer;
}
.th-sort-btn:hover { background: transparent; color: var(--ink); border-color: transparent; }
.th-sort-btn:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 3px; }
@keyframes log-del-pulse {
  from { filter: brightness(1); }
  to { filter: brightness(1.12); }
}
@media (min-width: 701px) {
  .recent-table .col-actions-q {
    width: 1%;
    white-space: nowrap;
    text-align: right;
  }
}
.recent-table .log-del-btn {
  font-size: 0.75rem;
  padding: 0.28rem 0.5rem;
}
.group {
  margin: 0.85rem 0 1.1rem;
  border: 1px solid var(--line-strong);
  background: var(--panel-2);
}
.group.group-youtube {
  border-color: color-mix(in srgb, var(--youtube) 35%, var(--line-strong));
}
.group.group-youtube .group-head {
  border-left: 3px solid var(--youtube);
}
.group-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  padding: 0.65rem 0.75rem;
  background: var(--paper-2);
  border-bottom: 1px solid var(--line);
}
.group-head h2 {
  font-size: 0.95rem;
  margin: 0;
  flex: 1 1 auto;
  min-width: 0;
  font-weight: 700;
  overflow-wrap: anywhere;
}
.group-meta { font-size: 0.75rem; color: var(--muted); font-family: var(--mono); }
.group-actions { display: flex; flex-wrap: wrap; gap: 0.35rem; }
table { width: 100%; border-collapse: collapse; font-size: 0.84rem; }
th, td {
  border-bottom: 1px solid var(--line);
  padding: 0.45rem 0.55rem;
  text-align: left;
  vertical-align: top;
}
th {
  font-size: 0.7rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  font-weight: 700;
  background: var(--panel);
}
.badge {
  font-size: 0.7rem;
  font-family: var(--mono);
  padding: 0.1rem 0.35rem;
  border: 1px solid var(--line-strong);
  background: var(--panel);
}
.ep { font-family: var(--mono); font-weight: 700; color: var(--blue); }
.row-id { color: var(--faint); font-size: 0.78rem; font-family: var(--mono); }
.muted { color: var(--muted); font-size: 0.88rem; }
.faint { color: var(--faint); font-size: 0.8rem; }
.empty-q {
  padding: 1.25rem 0.75rem;
  text-align: center;
  color: var(--muted);
  font-size: 0.9rem;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
}

/* Recent Tadoku logs (local pushed) */
.fold-recent > summary { background: var(--panel-2); }
.fold-recent > summary .count-badge { background: var(--green); }
.fold-recent > summary .count-badge.zero { background: var(--line-strong); color: var(--muted); }
.recent-table-wrap {
  overflow-x: auto;
  background:
    linear-gradient(to right, var(--panel) 25%, rgba(20, 26, 38, 0)) left center / 24px 100% no-repeat local,
    linear-gradient(to left, var(--panel) 25%, rgba(20, 26, 38, 0)) right center / 24px 100% no-repeat local,
    radial-gradient(farthest-side at 0 50%, rgba(0, 0, 0, 0.45), transparent) left center / 14px 100% no-repeat scroll,
    radial-gradient(farthest-side at 100% 50%, rgba(0, 0, 0, 0.45), transparent) right center / 14px 100% no-repeat scroll,
    var(--panel);
}
.recent-table { width: 100%; border-collapse: collapse; font-size: 0.84rem; }
.recent-table th, .recent-table td {
  border-bottom: 1px solid var(--line);
  padding: 0.4rem 0.5rem;
  text-align: left;
  vertical-align: top;
}
.recent-table th {
  font-size: 0.7rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  font-weight: 700;
  background: var(--panel);
}
.recent-table .sent-at { font-family: var(--mono); font-size: 0.8rem; color: var(--green); }
.recent-table .remote-id {
  font-family: var(--mono);
  font-size: 0.72rem;
  color: var(--faint);
  max-width: 7rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
/* Clickable recent & log rows → tadoku.app/logs/{remote_id} */
.recent-table tr.recent-row.is-link,
table.logs-table tr.is-link {
  cursor: pointer;
}
.recent-table tr.recent-row.is-link:hover td,
table.logs-table tr.is-link:hover td {
  background: var(--paper-2);
}
.recent-table tr.recent-row.is-link:focus-visible,
table.logs-table tr.is-link:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}
.recent-table a.tadoku-log-link,
table.logs-table a.tadoku-log-link {
  color: var(--ink);
  text-decoration: none;
  font-weight: 650;
}
.recent-table tr.recent-row.is-link:hover a.tadoku-log-link,
.recent-table a.tadoku-log-link:hover,
table.logs-table tr.is-link:hover a.tadoku-log-link,
table.logs-table a.tadoku-log-link:hover {
  color: var(--accent);
  text-decoration: underline;
}
.recent-table a.tadoku-log-link.remote-id {
  display: inline-block;
  color: var(--muted);
  font-weight: 600;
}
table.logs-table a.tadoku-status-link {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  color: var(--muted);
  text-decoration: none;
  font-size: 0.78rem;
}
table.logs-table a.tadoku-status-link:hover {
  color: var(--accent);
}

.tips { margin: 0; padding-left: 1.1rem; color: var(--muted); font-size: 0.84rem; }
.tips li { margin: 0.3rem 0; }
.chip-row { display: flex; flex-wrap: wrap; gap: 0.35rem; }
.chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0.28rem 0.6rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
  color: var(--ink-soft);
  font-size: 0.75rem;
  font-weight: 600;
  font-family: var(--mono);
  text-decoration: none;
}
a.chip:hover { border-color: var(--accent); color: var(--ink); text-decoration: none; }
.footer-note {
  margin-top: 1.5rem;
  padding-top: 0.65rem;
  border-top: 1px solid var(--line);
  font-size: 0.75rem;
  color: var(--faint);
  font-family: var(--mono);
}

/* Forms (catalog) */
.card-form {
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel);
  padding: 0.95rem 1.05rem;
  margin: 0.85rem 0;
}
.card-h {
  margin: 0 0 0.35rem;
  font-size: 0.72rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted);
}
label {
  display: block;
  font-size: 0.72rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
  margin: 0.5rem 0 0.2rem;
}
label.check-label {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  text-transform: none;
  letter-spacing: 0;
  font-size: var(--text-sm);
  font-weight: 500;
  color: var(--ink-soft);
  cursor: pointer;
}
input:not([type="checkbox"]):not([type="radio"]), select, textarea {
  width: 100%;
  box-sizing: border-box;
  padding: 0.45rem 0.55rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  /* explicit colors — Windows native <select> dark-mode contrast bug */
  background-color: var(--paper-2);
  color: var(--ink);
  font-family: inherit;
  font-size: var(--control-fs);
  min-height: 2.25rem;
}
input[type="checkbox"], input[type="radio"] {
  width: 1rem;
  height: 1rem;
  min-height: 0;
  margin: 0;
  flex-shrink: 0;
  accent-color: var(--accent);
  cursor: pointer;
}
input::placeholder, textarea::placeholder {
  color: var(--faint);
  opacity: 1;
}
input:not([type="checkbox"]):not([type="radio"]):hover, select:hover, textarea:hover { border-color: var(--ink-soft); }
input:focus-visible, select:focus-visible, textarea:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
  border-color: var(--accent);
}
.row { display: grid; grid-template-columns: 1fr 1fr; gap: 0.65rem; }
@media (max-width: 700px) { .row { grid-template-columns: 1fr; } }

/* Quick log combobox suggestions */
.ql-suggest {
  position: absolute;
  z-index: 40;
  left: 0; right: 0;
  top: calc(100% + 0.15rem);
  max-height: 16rem;
  overflow: auto;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel-2);
  box-shadow: var(--sheet-shadow);
}
.ql-opt {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.1rem;
  width: 100%;
  text-align: left;
  border: 0;
  border-radius: 0;
  border-bottom: 1px solid var(--line);
  background: transparent;
  padding: 0.45rem 0.65rem;
  cursor: pointer;
  font: inherit;
  color: inherit;
}
.ql-opt:last-child { border-bottom: 0; }
.ql-opt:hover, .ql-opt.is-active { background: var(--blue-bg); }
.ql-opt-title { font-weight: 600; font-size: 0.88rem; }
.ql-opt-sub { font-size: 0.72rem; color: var(--muted); font-family: var(--mono); }

/* Catalog page */
.page-catalog .mast { margin-bottom: 0.65rem; }
.how-steps {
  margin: 0;
  padding-left: 1.2rem;
  color: var(--ink-soft);
  font-size: 0.86rem;
}
.how-steps li { margin: 0.22rem 0; }
.field-hint {
  margin: 0.2rem 0 0;
  font-size: 0.75rem;
  color: var(--faint);
  line-height: 1.35;
}
.form-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.65rem 1rem;
  margin-top: 0.85rem;
  padding-top: 0.7rem;
  border-top: 1px solid var(--line);
}
.btn-row { display: flex; flex-wrap: wrap; gap: 0.45rem; margin-left: auto; }
.form-msg {
  min-height: 1.2em;
  margin-top: 0.55rem;
  font-size: 0.82rem;
  color: var(--muted);
  font-family: var(--mono);
}
.form-msg.ok {
  color: var(--green);
  background: var(--green-bg);
  border: 1px solid rgba(52, 211, 153, 0.35);
  padding: 0.4rem 0.55rem;
}
.form-msg.err {
  color: var(--red);
  background: var(--red-bg);
  border: 1px solid rgba(251, 113, 133, 0.35);
  padding: 0.4rem 0.55rem;
}
.catalog-list-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem 1.25rem;
  margin-bottom: 0.65rem;
}
.catalog-filter-wrap {
  min-width: min(100%, 220px);
  flex: 0 1 240px;
}
.catalog-filter-wrap label { margin-top: 0; }
.catalog-table-wrap {
  overflow-x: auto;
  margin: 0 -0.15rem;
  max-height: min(70dvh, 720px);
  background:
    linear-gradient(to right, var(--panel) 25%, rgba(20, 26, 38, 0)) left center / 24px 100% no-repeat local,
    linear-gradient(to left, var(--panel) 25%, rgba(20, 26, 38, 0)) right center / 24px 100% no-repeat local,
    radial-gradient(farthest-side at 0 50%, rgba(0, 0, 0, 0.45), transparent) left center / 14px 100% no-repeat scroll,
    radial-gradient(farthest-side at 100% 50%, rgba(0, 0, 0, 0.45), transparent) right center / 14px 100% no-repeat scroll,
    var(--panel);
}
.catalog-table { min-width: 720px; }
.catalog-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--panel);
  box-shadow: 0 1px 0 var(--line);
}
.catalog-table .col-key { max-width: 11rem; word-break: break-all; }
.catalog-table .col-title { min-width: 8rem; }
.catalog-table .col-aliases { min-width: 12rem; }
.catalog-table .col-tadoku { min-width: 6.5rem; }
.catalog-table .col-actions {
  white-space: nowrap;
  vertical-align: middle;
}
.catalog-table .col-actions button {
  margin: 0.1rem 0.15rem 0.1rem 0;
}
.catalog-table td input,
.catalog-table td select {
  font-size: 0.84rem;
  padding: 0.35rem 0.4rem;
}
/* Sortable data table headers (catalog, logs, queue) */
table.data-table th[data-sort],
table.catalog-table th[data-sort] {
  cursor: pointer;
  user-select: none;
  white-space: nowrap;
}
table.data-table th[data-sort]:hover,
table.catalog-table th[data-sort]:hover { color: var(--ink); }
table.data-table th.sorted,
table.catalog-table th.sorted { color: var(--accent); }
table.data-table th .sort-ind,
table.catalog-table th .sort-ind {
  font-family: var(--mono);
  font-size: 0.65rem;
  opacity: 0.75;
  margin-left: 0.15rem;
}
/* Queue mode dropdown */
.badge-select {
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 600;
  padding: 0.22rem 0.35rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-inner);
  background: var(--panel);
  color: var(--ink);
  max-width: 7.5rem;
  cursor: pointer;
}
.badge-select:focus { outline: none; }
.badge-select:focus-visible { outline: 2px solid var(--accent); outline-offset: 0; }
.badge-select:disabled { opacity: 0.55; cursor: wait; }

.mokuro-pages {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.mokuro-logged { color: var(--amber); background: var(--amber-bg); }
.mokuro-current { color: var(--blue); background: var(--blue-bg); }
.mokuro-total { color: var(--accent); background: rgba(45, 212, 191, 0.12); border: 1px solid rgba(45, 212, 191, 0.25); }
.mokuro-logged, .mokuro-current, .mokuro-total {
  display: inline-block;
  padding: 0.1rem 0.28rem;
  border-radius: 5px;
  font-weight: 700;
}
.mokuro-total.done, .mokuro-total.done .mokuro-ok {
  color: #86efac;
}
.mokuro-ok {
  font-weight: 800;
  color: var(--green);
}
.queue-table tr.row-failed td {
  background: color-mix(in srgb, var(--red-bg) 65%, transparent);
}
.queue-table .q-fail {
  display: block;
  margin-top: 0.25rem;
  font-family: var(--mono);
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--red);
  line-height: 1.35;
  white-space: normal;
  max-width: 28rem;
}
.queue-table .m-label { display: none; }
.queue-table .col-mode { white-space: nowrap; }
.queue-table .col-actions-q { white-space: nowrap; }
.queue-table .col-actions-q button {
  margin: 0.08rem 0.08rem;
  padding: 0.28rem 0.45rem;
  font-size: 0.75rem;
}
.mono { font-family: var(--mono); }

/* ── IA: Dashboard CTA + Inbox sections ── */
.dash-cta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem 0.75rem;
  margin: 0 0 var(--sp-4);
  padding: 0.75rem 0.95rem;
  border: 1px solid rgba(45, 212, 191, 0.28);
  border-radius: var(--radius);
  background: var(--panel);
}
a.dash-cta-btn,
a.primary.dash-cta-btn {
  display: inline-flex;
  align-items: center;
  min-height: 2.25rem;
  padding: 0.45rem 1rem;
  background: var(--accent);
  color: var(--accent-ink) !important;
  border: 1px solid rgba(45, 212, 191, 0.45);
  font-weight: 700;
  font-size: 0.9rem;
  text-decoration: none !important;
  border-radius: var(--radius-inner);
}
a.dash-cta-btn:hover {
  background: var(--accent-hover);
  color: var(--accent-ink) !important;
}
.dash-cta-hint {
  font-family: var(--mono);
  font-size: var(--text-xs);
  color: var(--ink-soft);
  flex: 1 1 12rem;
}
.inbox-lede {
  margin: -0.15rem 0 0.85rem;
  font-size: var(--text-sm);
  color: var(--ink-soft);
  line-height: 1.45;
}
.inbox-section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.35rem 1rem;
  margin-bottom: 0.55rem;
  padding-bottom: 0.45rem;
  border-bottom: 1px solid var(--line-strong);
}
.inbox-h {
  margin: 0;
  font-family: var(--display);
  font-size: var(--text-md);
  font-weight: 600;
}
.inbox-section-meta {
  margin: 0;
  font-family: var(--mono);
  font-size: var(--text-xs);
}
.row-review {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem;
}
.page-reading .reading-msg {
  min-height: 1.1rem;
  font-family: var(--mono);
  font-size: 0.82rem;
  margin: 0.25rem 0 0.5rem;
}
.page-reading .reading-msg.ok { color: var(--green); }
.page-reading .reading-msg.err { color: var(--red); }
.hidden-by-tab { display: none !important; }

/* Quick-log FAB + unified dialog (all pages) */
.fab-log {
  position: fixed;
  right: max(0.9rem, env(safe-area-inset-right, 0px));
  bottom: max(0.9rem, env(safe-area-inset-bottom, 0px));
  z-index: 80;
  width: 3.35rem;
  height: 3.35rem;
  border-radius: 999px;
  border: none;
  background: var(--accent);
  color: var(--accent-ink);
  font-size: 1.75rem;
  font-weight: 700;
  line-height: 1;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  min-height: 0;
}
.fab-log:hover { background: var(--accent-hover); }
@media (min-width: 960px) {
  .fab-log { display: none; }
}
.fab-log-dialog,
.modal-dialog {
  border: 1px solid var(--line-strong);
  border-radius: 12px;
  padding: 0;
  background: var(--panel);
  color: var(--ink);
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.55);
  overflow: hidden;
}
.fab-log-dialog {
  max-width: 31rem;
  width: calc(100vw - 1.5rem);
  max-height: calc(100dvh - 1.5rem - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px));
}
.fab-log-dialog[open] {
  display: flex;
  flex-direction: column;
}
.modal-dialog.gsm-matches-dialog {
  width: min(1040px, calc(100vw - 1.5rem));
  max-height: 90dvh;
  overflow: hidden;
}
.modal-dialog.gsm-matches-dialog iframe {
  display: block;
  width: 100%;
  height: 76dvh;
  border: 0;
  background: var(--paper);
}
.modal-dialog.ti-dialog {
  max-width: 680px;
  width: calc(100vw - 1.5rem);
  max-height: 85dvh;
  overflow: auto;
}
.fab-log-dialog::backdrop,
.modal-dialog::backdrop {
  background: rgba(6, 9, 15, 0.72);
  backdrop-filter: blur(3px);
}
.fab-log-dialog .fab-log-head,
.modal-dialog .modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.7rem 0.95rem;
  border-bottom: 1px solid var(--line);
  background: var(--panel-2);
  font-family: var(--display);
  font-weight: 600;
  border-radius: 12px 12px 0 0;
  flex-shrink: 0;
}
.modal-dialog .modal-head h2 {
  margin: 0;
  font-size: 1rem;
}
.modal-dialog .modal-body {
  padding: 0.95rem 1.1rem 1.15rem;
}
.ti-orig { margin: 0 0 0.45rem; font-size: var(--text-sm); }
.ti-dialog-form label { margin-top: 0.65rem; }
.ti-result-row {
  padding: 0.75rem 0;
  border-bottom: 1px solid var(--line);
  display: grid;
  gap: 0.25rem;
  font-size: var(--text-sm);
}
.ti-result-row:last-child { border-bottom: 0; }
.ti-result-match { color: var(--green); font-size: var(--text-xs); font-weight: 600; }
.ti-result-warn { color: var(--amber); font-size: var(--text-xs); margin: 0.15rem 0; }
.ti-result-foot { display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem; margin-top: 0.25rem; }
.fab-log-dialog .fab-log-body {
  padding: 0.95rem 1rem calc(1.05rem + env(safe-area-inset-bottom, 0px));
  display: grid;
  gap: 0.6rem;
  overflow-y: auto;
  overscroll-behavior: contain;
  flex: 1 1 auto;
}
.fab-log-dialog .fab-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.55rem;
}
@media (max-width: 480px) {
  .fab-log-dialog .fab-row { grid-template-columns: 1fr; }
}
.fab-log-dialog .fab-title-wrap {
  position: relative;
}
.fab-log-dialog label {
  display: grid;
  gap: 0.22rem;
  margin: 0;
  font-size: var(--text-xs);
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
}
.fab-log-dialog input:not([type="checkbox"]),
.fab-log-dialog select {
  font: inherit;
  font-size: var(--text-md);
  font-weight: 500;
  text-transform: none;
  letter-spacing: 0;
  color: var(--ink);
  border: 1px solid var(--line-strong);
  background: var(--paper-2);
  padding: 0.45rem 0.55rem;
  min-height: 2.4rem;
  width: 100%;
}
.fab-log-dialog .fab-pos-inputs {
  display: flex;
  gap: 0.4rem;
}
.fab-log-dialog .fab-pos-inputs input { flex: 1; min-width: 0; }
.fab-log-dialog .fab-ai-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem;
}
.fab-log-dialog .fab-ai-row .msg {
  font-size: var(--text-xs);
  color: var(--muted);
  font-family: var(--mono);
}
.fab-log-dialog .fab-log-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.25rem;
}
.fab-log-dialog .fab-log-actions button {
  flex: 1 1 auto;
  min-height: 2.55rem;
}
.fab-log-dialog .fab-head-title {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
}
.fab-log-dialog .ql-kbd-hint {
  font-family: var(--mono);
  font-size: 0.68rem;
  font-weight: 600;
  color: var(--muted);
  background: var(--paper-2);
  border: 1px solid var(--line);
  border-radius: 5px;
  padding: 0.08rem 0.35rem;
}
.fab-log-dialog .ql-presets-bar {
  display: grid;
  gap: 0.4rem;
  padding: 0.5rem 0.6rem;
  background: var(--paper-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
}
.fab-log-dialog .ql-presets-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}
.fab-log-dialog .ql-presets-label {
  font-size: var(--text-xs);
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
}
.fab-log-dialog .ql-preset-save-btn {
  padding: 0.2rem 0.55rem;
  min-height: 0;
  font-size: 0.74rem;
}
.fab-log-dialog .ql-preset-save-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem;
}
.fab-log-dialog .ql-preset-save-row[hidden] {
  display: none;
}
.fab-log-dialog .ql-preset-save-row input,
.fab-log-dialog .ql-preset-save-row select {
  min-height: 2rem;
  padding: 0.28rem 0.5rem;
  font-size: var(--text-sm);
}
.fab-log-dialog .ql-preset-save-row input {
  flex: 1 1 9rem;
}
.fab-log-dialog .ql-preset-save-row select {
  flex: 0 0 auto;
  width: auto;
}
.fab-log-dialog .ql-preset-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}
.fab-log-dialog .ql-preset-empty {
  font-size: var(--text-xs);
  color: var(--muted);
}
.fab-log-dialog .ql-preset-chip {
  display: inline-flex;
  align-items: stretch;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  background: var(--panel);
  overflow: hidden;
  max-width: 100%;
}
.fab-log-dialog .ql-preset-apply {
  border: 0;
  background: transparent;
  color: var(--ink);
  font-size: 0.76rem;
  font-weight: 600;
  padding: 0.22rem 0.55rem;
  min-height: 0;
  border-radius: 0;
  max-width: 13rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.fab-log-dialog .ql-preset-apply:hover {
  background: rgba(255, 255, 255, 0.06);
}
.fab-log-dialog .ql-preset-run {
  border: 0;
  border-left: 1px solid var(--line);
  background: rgba(45, 212, 191, 0.12);
  color: var(--accent);
  font-size: 0.72rem;
  font-weight: 700;
  line-height: 1;
  padding: 0.2rem 0.48rem;
  min-height: 0;
  border-radius: 0;
}
.fab-log-dialog .ql-preset-run:hover {
  background: var(--accent);
  color: var(--accent-ink);
}
.fab-log-dialog .ql-preset-del {
  border: 0;
  border-left: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  font-size: 0.8rem;
  line-height: 1;
  padding: 0.2rem 0.45rem;
  min-height: 0;
  border-radius: 0;
}
.fab-log-dialog .ql-preset-del:hover {
  background: var(--red-bg);
  color: var(--red);
}
.fab-log-dialog .fab-ts-row {
  display: flex;
  align-items: stretch;
  gap: 0.35rem;
}
.fab-log-dialog .fab-ts-row input {
  flex: 1 1 auto;
  min-width: 0;
}
.fab-log-dialog .fab-ts-now {
  flex: 0 0 auto;
  padding: 0.25rem 0.55rem;
  font-size: 0.76rem;
  min-height: 0;
}
.fab-log-dialog .fab-log-body[hidden] {
  display: none;
}
.fab-log-dialog .ql-mode-tabs {
  display: flex;
  gap: 0.35rem;
  padding: 0.45rem 1rem 0;
  border-bottom: 1px solid var(--line);
  background: var(--paper-2);
  flex-shrink: 0;
}
.fab-log-dialog .ql-mode-tab {
  flex: 1 1 0;
  padding: 0.42rem 0.65rem;
  min-height: 2.2rem;
  border: 1px solid transparent;
  border-bottom: 2px solid transparent;
  border-radius: var(--radius-inner) var(--radius-inner) 0 0;
  background: transparent;
  color: var(--muted);
  font-size: var(--text-sm);
  font-weight: 700;
  cursor: pointer;
}
.fab-log-dialog .ql-mode-tab:hover {
  color: var(--ink);
  background: rgba(255, 255, 255, 0.04);
}
.fab-log-dialog .ql-mode-tab.is-active {
  color: var(--accent);
  border-bottom-color: var(--accent);
  background: rgba(45, 212, 191, 0.1);
}
.fab-log-dialog .ql-yt-checks {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem 1rem;
  align-items: center;
}
.fab-log-dialog .ql-yt-check {
  display: inline-flex;
  flex-direction: row;
  align-items: center;
  gap: 0.4rem;
  font-size: var(--text-xs);
  color: var(--ink-soft);
  cursor: pointer;
}
.fab-log-dialog .ql-yt-check input[type="checkbox"] {
  margin: 0;
  width: 1rem;
  height: 1rem;
  accent-color: var(--accent);
}
.fab-log-dialog .ql-yt-info {
  margin: 0;
  padding: 0.45rem 0.65rem;
  border-radius: var(--radius-inner);
  border: 1px solid rgba(56, 189, 248, 0.35);
  background: var(--blue-bg);
  color: var(--ink);
  font-size: var(--text-xs);
  line-height: 1.4;
}
.fab-log-dialog .ql-yt-info[hidden] {
  display: none;
}
.fab-log-dialog .ql-shortcut-fold {
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--paper-2);
  overflow: hidden;
}
.fab-log-dialog .ql-shortcut-fold > summary {
  cursor: pointer;
  padding: 0.48rem 0.65rem;
  font-size: var(--text-xs);
  font-weight: 700;
  color: var(--ink-soft);
  user-select: none;
  list-style: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}
.fab-log-dialog .ql-shortcut-fold > summary::-webkit-details-marker {
  display: none;
}
.fab-log-dialog .ql-shortcut-fold > summary::after {
  content: "▾";
  font-size: 0.7rem;
  color: var(--muted);
}
.fab-log-dialog .ql-shortcut-fold[open] > summary {
  border-bottom: 1px solid var(--line);
  color: var(--accent);
}
.fab-log-dialog .ql-shortcut-body {
  padding: 0.55rem 0.65rem 0.65rem;
  display: grid;
  gap: 0.45rem;
  font-size: var(--text-xs);
  color: var(--muted);
}
.fab-log-dialog .ql-shortcut-code {
  margin: 0;
  padding: 0.48rem 0.6rem;
  border-radius: 6px;
  border: 1px solid var(--line);
  background: var(--paper);
  color: var(--ink-soft);
  font-family: var(--mono);
  font-size: 0.72rem;
  line-height: 1.45;
  white-space: pre-wrap;
  word-break: break-all;
}
.fab-log-dialog .ql-shortcut-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.4rem;
}
.fab-log-dialog .ql-shortcut-copy {
  padding: 0.24rem 0.6rem;
  min-height: 0;
  font-size: 0.74rem;
}
.sw-widget {
  display: grid;
  gap: 0.4rem;
  padding: 0.55rem 0.6rem;
  border: 1px solid var(--line);
  border-radius: var(--radius-inner);
  background: var(--panel);
  margin-top: 0.45rem;
}
.sw-widget.sw-running {
  border-color: rgba(45, 212, 191, 0.45);
  background: rgba(45, 212, 191, 0.07);
}
.sw-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.4rem;
}
.sw-label {
  font-size: 0.68rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
}
.sw-time {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 0.96rem;
  font-weight: 700;
  color: var(--ink);
}
.sw-widget.sw-running .sw-time {
  color: var(--accent);
}
.sw-controls {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.3rem;
}
.sw-controls .sw-btn {
  padding: 0.28rem 0.45rem;
  min-height: 0;
  font-size: 0.74rem;
  font-weight: 600;
}
.sw-controls .sw-log-btn {
  grid-column: 1 / -1;
}
.sw-mini-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
  padding: 0.2rem 0.5rem;
  min-height: 0;
  border-radius: 999px;
  border: 1px solid rgba(45, 212, 191, 0.4);
  background: rgba(45, 212, 191, 0.12);
  color: var(--accent);
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 0.74rem;
  font-weight: 700;
  white-space: nowrap;
}
.sw-mini-pill[hidden] {
  display: none;
}
@media (min-width: 960px) {
  .sw-mini-pill { display: none; }
}
.global-toast {
  position: fixed;
  left: 50%;
  bottom: 1.25rem;
  transform: translateX(-50%);
  z-index: 90;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
  max-width: min(28rem, calc(100vw - 1.5rem));
  padding: 0.65rem 0.9rem;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius);
  background: var(--panel-2);
  box-shadow: var(--sheet-shadow);
  font-size: var(--text-sm);
  font-weight: 600;
}
@media (max-width: 959px) {
  .global-toast { bottom: calc(5.15rem + env(safe-area-inset-bottom, 0px)); }
  body:has(.sel-toast.open) .global-toast {
    bottom: calc(9.25rem + env(safe-area-inset-bottom, 0px));
  }
}
@media (min-width: 960px) {
  body:has(.sel-toast.open) .global-toast {
    bottom: 5.75rem;
  }
}
.global-toast.hidden { display: none !important; }
.global-toast .toast-msg { flex: 1 1 10rem; }
.global-toast button {
  min-height: 2.4rem;
  padding: 0.35rem 0.7rem;
}

/* Mobile tables: card rows + labeled fields + fat touch targets */
@media (max-width: 700px) {
  .queue-table thead,
  .recent-table thead,
  .catalog-table thead { display: none; }
  .queue-table,
  .queue-table tbody,
  .recent-table,
  .recent-table tbody,
  .catalog-table,
  .catalog-table tbody {
    display: block;
    width: 100%;
    min-width: 0;
  }
  .catalog-table-wrap { max-height: none; overflow: visible; margin: 0; background: transparent; }
  .queue-table tr,
  .recent-table tr,
  .catalog-table tr {
    display: block;
    margin: 0.55rem 0.25rem;
    padding: 0.7rem 0.8rem 0.8rem;
    border: 1px solid var(--line-strong);
    border-radius: var(--radius);
    background: var(--panel);
  }
  .queue-table td,
  .recent-table td,
  .catalog-table td {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.2rem 0.65rem;
    border: 0;
    padding: 0.18rem 0;
    width: 100%;
    min-width: 0;
    max-width: none;
    text-align: left;
  }
  .queue-table td[data-label]::before,
  .recent-table td[data-label]::before,
  .catalog-table td[data-label]::before {
    content: attr(data-label);
    font-family: var(--mono);
    font-size: 0.68rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--faint);
    flex-shrink: 0;
  }
  .queue-table td.q-cell-title,
  .queue-table td:nth-child(3),
  .recent-table td:nth-child(4),
  .catalog-table td {
    display: block;
  }
  .catalog-table td[data-label]::before {
    display: block;
    margin-bottom: 0.2rem;
  }
  .queue-table td:nth-child(3)::before,
  .recent-table td:nth-child(4)::before {
    display: none;
  }
  .queue-table td:nth-child(3),
  .recent-table td:nth-child(4) {
    font-weight: 600;
    margin: 0.25rem 0 0.35rem;
    overflow-wrap: anywhere;
  }
  .queue-table td.row-id {
    font-size: 0.72rem;
    color: var(--faint);
  }
  .queue-table td.ep {
    font-size: 0.9rem;
  }
  .queue-table td.col-actions-q,
  .recent-table td.col-actions-q {
    display: block;
    width: 100%;
    margin-top: 0.55rem;
    padding-top: 0.5rem;
    border-top: 1px dashed var(--line);
    text-align: left;
    white-space: normal;
  }
  .catalog-table td.col-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    width: 100%;
    margin-top: 0.55rem;
    padding-top: 0.5rem;
    border-top: 1px dashed var(--line);
    text-align: left;
    white-space: normal;
  }
  .queue-table td.col-actions-q::before,
  .recent-table td.col-actions-q::before,
  .catalog-table td.col-actions::before { display: none; }
  .queue-table .col-actions-q button {
    margin: 0;
    padding: 0.55rem 0.65rem;
    font-size: 0.92rem;
  }
  .recent-table .log-del-btn {
    width: 100%;
    padding: 0.5rem 0.75rem;
    font-size: 0.85rem;
  }
  .catalog-table td.col-actions button {
    flex: 1 1 auto;
    margin: 0;
  }
  .catalog-table .col-key { max-width: none; }
  .row-review {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
  }
  .row-review > button.approve,
  .row-review > button.skip {
    flex: 1 1 42%;
    min-height: 3rem;
  }
  .queue-table td.col-mode {
    display: flex;
    flex-wrap: nowrap;
    align-items: center;
    gap: 0.45rem;
    margin-top: 0.35rem;
  }
  .queue-table td.col-mode::before { display: none; }
  .queue-table .m-label {
    display: inline-block;
    min-width: 3.4rem;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--muted);
  }
  .queue-table .badge-select {
    flex: 1 1 auto;
    max-width: none;
    min-height: var(--hit);
    font-size: 16px;
  }
  .group-actions {
    width: 100%;
    display: flex;
    gap: 0.45rem;
  }
  .group-actions button {
    flex: 1 1 40%;
    min-height: 3rem;
    font-size: 0.95rem;
  }
  .fold-toolbar .process-cluster,
  .fold-toolbar .btn-row {
    width: 100%;
  }
  .fold-toolbar button.process,
  .fold-toolbar button.primary {
    min-height: 3rem;
    width: 100%;
  }
  .fab-log {
    width: 3.5rem;
    height: 3.5rem;
  }
  .recent-table .remote-id { max-width: none; white-space: normal; word-break: break-all; }
}

/* Large lists — paint offscreen rows lazily (Web Interface Guidelines) */
.queue-table tbody tr,
.logs-table tbody tr,
.prog-row {
  content-visibility: auto;
  contain-intrinsic-size: auto 3.25rem;
}

/* Google font load is optional; system fallbacks already set */

/* ── Yoru Studio: Split-Pane Inbox & Dark Polish ── */
.inbox-split {
  display: grid;
  grid-template-columns: minmax(0, 1.8fr) minmax(300px, 0.8fr);
  gap: 1.1rem;
  align-items: start;
}
.inbox-split-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}
.inbox-split-side {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  position: sticky;
  top: 1rem;
}
.inbox-split-side .fold {
  margin: 0;
}
@media (min-width: 1520px) {
  .inbox-split-side .reading-summary {
    grid-template-columns: 1fr;
    gap: 0.45rem;
  }
  .inbox-split-side .reading-stat {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.5rem 0.7rem;
  }
  .inbox-split-side .reading-stat .v {
    font-size: 1.05rem;
    margin-top: 0;
  }
  .inbox-split-side .reading-stat .sub {
    display: none;
  }
  .inbox-split-side .fold-abs .abs-col-bar,
  .inbox-split-side .fold-abs .abs-td-bar,
  .inbox-split-side .fold-abs .abs-col-cover,
  .inbox-split-side .fold-abs .abs-td-cover,
  .inbox-split-side .fold-abs .abs-bar-legend {
    display: none;
  }
  .inbox-split-side .fold-abs .abs-col-check { width: 1.8rem; }
  .inbox-split-side .fold-abs .abs-col-main { width: auto; }
  .inbox-split-side .fold-abs .abs-col-mins { width: 4.5rem; }
  .inbox-split-side .fold-abs .abs-col-log { width: 3.4rem; }
  .inbox-split-side .fold-abs .abs-title,
  .inbox-split-side .fold-abs .abs-meta {
    white-space: normal;
    overflow-wrap: anywhere;
  }
}
@media (max-width: 1519px) {
  .inbox-split {
    grid-template-columns: 1fr;
  }
  .inbox-split-side {
    position: static;
  }
}
.fold, .group, .card, .help-fold {
  border-radius: var(--radius);
  overflow: hidden;
}
.queue-table-wrap {
  width: 100%;
  overflow-x: auto;
  background:
    linear-gradient(to right, var(--panel-2) 25%, rgba(27, 35, 51, 0)) left center / 24px 100% no-repeat local,
    linear-gradient(to left, var(--panel-2) 25%, rgba(27, 35, 51, 0)) right center / 24px 100% no-repeat local,
    radial-gradient(farthest-side at 0 50%, rgba(0, 0, 0, 0.45), transparent) left center / 14px 100% no-repeat scroll,
    radial-gradient(farthest-side at 100% 50%, rgba(0, 0, 0, 0.45), transparent) right center / 14px 100% no-repeat scroll,
    var(--panel-2);
}

/* ── Title identity compact inline controls ── */
.title-identity-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem 0.4rem;
  margin-top: 0.35rem;
}
.title-identity-actions .ti-hint {
  font-size: 0.74rem;
  line-height: 1.3;
  color: var(--muted);
}
.title-identity-actions .ti-hint:empty {
  display: none;
}
.title-identity-actions .ti-hint.matched {
  color: var(--green);
  font-weight: 600;
}
.title-identity-actions .ti-btn {
  padding: 0.2rem 0.55rem;
  min-height: 0;
  font-size: 0.72rem;
  font-weight: 600;
  line-height: 1.3;
  white-space: nowrap;
  border-radius: 6px;
}

/* ── Generous TITLE column widths across tables (desktop only for compact 1% cols) ── */
@media (min-width: 701px) {
  .recent-table th:first-child,
  .recent-table td:first-child {
    width: 1%;
    white-space: nowrap;
  }
}
.recent-table .sent-at,
.recent-table td:nth-child(2),
.recent-table td:nth-child(3) {
  white-space: nowrap;
  font-size: 0.78rem;
}
.recent-table th:nth-child(4),
.recent-table td:nth-child(4) {
  min-width: 15rem;
  overflow-wrap: anywhere;
}
.col-title {
  min-width: 14rem;
  overflow-wrap: anywhere;
}
@media (max-width: 700px) {
  .recent-table th:nth-child(4),
  .recent-table td:nth-child(4),
  .col-title {
    min-width: 0;
  }
}
.inbox-recent-full {
  margin-top: 1rem;
}

/* ── Pending queue cover art & YouTube thumbnails ── */
.group-head-info {
  flex: 1 1 220px;
  min-width: 0;
}
.group-cover {
  width: 72px;
  height: 104px;
  flex: 0 0 72px;
  border-radius: 8px;
  overflow: hidden;
  background: var(--paper-2);
  border: 1px solid var(--line-strong);
  display: grid;
  place-items: center;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.42);
}
.group-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.group-cover-fallback {
  font-family: var(--mono);
  font-size: 0.7rem;
  font-weight: 700;
  color: var(--muted);
  letter-spacing: 0.06em;
}
.q-title-cell {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
}
.q-title-body {
  min-width: 0;
  flex: 1;
}
.yt-thumb {
  width: 128px;
  height: 72px;
  flex: 0 0 128px;
  object-fit: cover;
  border-radius: 6px;
  border: 1px solid var(--line-strong);
  background: var(--paper-2);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35);
}
/* Pending queue Title column: wrap vertically cleanly on desktop without constraining mobile cards */
@media (min-width: 701px) {
  .queue-table td:nth-child(3),
  .queue-table th:nth-child(3) {
    min-width: 11rem;
    max-width: 24rem;
    white-space: normal;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
}
@media (max-width: 700px) {
  .queue-table td:nth-child(3) {
    min-width: 0;
    max-width: none;
    white-space: normal;
    overflow-wrap: anywhere;
    word-break: break-word;
  }
}
.queue-table .q-title-cell {
  flex-direction: column;
  gap: 0.45rem;
}
.queue-table .q-title-body {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  line-height: 1.38;
}
.queue-table .title-identity-actions {
  margin-top: 0.2rem;
}
.queue-table .title-identity-actions .ti-hint {
  flex-basis: 100%;
}

/* ── Finished vs Unfinished pending content styling ── */
.group.group-unfinished {
  border-color: rgba(251, 191, 36, 0.32);
}
.queue-table tr.row-unfinished td {
  background: rgba(245, 158, 11, 0.065);
}
.queue-table tr.row-unfinished td:first-child {
  box-shadow: inset 3px 0 0 var(--amber);
}
.queue-table tr.row-unfinished:hover td {
  background: rgba(245, 158, 11, 0.115);
}
.q-state-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-family: var(--mono);
  font-size: 0.68rem;
  font-weight: 700;
  padding: 0.12rem 0.48rem;
  border-radius: 999px;
  vertical-align: middle;
  letter-spacing: 0.02em;
  width: fit-content;
}
.q-state-pill.finished {
  background: var(--green-bg);
  color: var(--green);
  border: 1px solid rgba(52, 211, 153, 0.35);
}
.q-state-pill.unfinished {
  background: var(--amber-bg);
  color: var(--amber);
  border: 1px solid rgba(251, 191, 36, 0.35);
}
.q-state-pill.mixed {
  background: var(--blue-bg);
  color: var(--blue);
  border: 1px solid rgba(56, 189, 248, 0.35);
}
.q-title-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  margin-bottom: 0.1rem;
}

/* ── Global Touch & iOS Auto-Zoom Ergonomics (Phones + Tablets / Coarse Pointers) ── */
@media (max-width: 768px), (pointer: coarse) {
  /* Prevent iOS Safari auto-zoom (>=16px) across all scoped form controls */
  input:not([type="checkbox"]):not([type="radio"]):not([type="range"]),
  select,
  textarea,
  .fab-log-dialog input:not([type="checkbox"]),
  .fab-log-dialog select,
  .session-banner-form input,
  .fold-gsm .gsm-field input[type="number"],
  .fold-gsm .gsm-field select,
  .catalog-table td input,
  .catalog-table td select,
  .badge-select {
    font-size: 16px;
    min-height: var(--hit);
  }
  button:not(.heat-cell):not(.th-sort-btn):not(.fab-log),
  .topbar-nav > a,
  .topbar-nav > .nav-more > summary,
  .tool-btn,
  .series-chip,
  .title-identity-actions .ti-btn,
  .fold-gsm .gsm-pref-mode button,
  .fold-abs .abs-row-log,
  .chip,
  label.check-label,
  .nav-more-menu a,
  .topbar-drawer-links a {
    min-height: var(--hit);
  }
  .fold-abs .abs-row-log {
    width: auto;
    min-width: 3.4rem;
    max-width: none;
    padding: 0.45rem 0.65rem;
  }
  .title-identity-actions .ti-btn {
    padding: 0.4rem 0.7rem;
    font-size: 0.8rem;
  }
  .fold-abs .abs-check,
  .fold-gsm .gsm-col-check label {
    min-width: var(--hit);
    min-height: var(--hit);
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .fold-abs .abs-check input,
  .fold-gsm .gsm-col-check input,
  input[type="checkbox"],
  input[type="radio"] {
    width: 1.25rem;
    height: 1.25rem;
  }
  .fold-gsm .gsm-col-check {
    width: 2.85rem;
    padding: 0.15rem;
  }
  .fold-abs .abs-col-check { width: 2.85rem; }
  .fold-abs .abs-td-check { padding: 0.15rem; }
  .ql-opt {
    min-height: var(--hit);
    padding: 0.6rem 0.75rem;
  }
}

"""


def nav_html(
    active: str = "",
    *,
    tautulli: str = "http://127.0.0.1:8181",
    tadoku: str = "https://tadoku.app",
    sheets: str = "",
    plex: str = "http://127.0.0.1:32400/web",
    jellyfin: str = "http://127.0.0.1:8096",
) -> str:
    def cls(name: str) -> str:
        return ' class="active"' if active == name else ""

    # Progress stays available at /progress but remains hidden from topbar/nav.
    more_names = {"gsm"}
    more_cls = ' class="nav-more active"' if active in more_names else ' class="nav-more"'
    tools_toggle_cls = ' class="topbar-tools-toggle active"' if active in more_names else ' class="topbar-tools-toggle"'

    sheets_btn = ""
    if sheets:
        sheets_btn = f"""
    <a class="tool-btn sheets" href="{sheets}" target="_blank" rel="noopener" title="Google Sheets">
      <span class="ico">{icon("sheets")}</span><span class="tool-label">Sheets</span>
    </a>"""

    brand_cls = ' class="topbar-brand active"' if active in ("queue", "inbox") else ' class="topbar-brand"'

    def current(name: str) -> str:
        return ' aria-current="page"' if active == name else ""

    queue_active = active in ("queue", "inbox")
    queue_cls = ' class="active"' if queue_active else ""
    queue_cur = ' aria-current="page"' if queue_active else ""

    try:
        from app.media.local_ai import enabled as _local_ai_enabled
        ai_btn_html = (
            '<div class="fab-ai-row">'
            '<button type="button" class="secondary" id="fab-ql-ai-find">Find similar titles</button>'
            '<button type="button" class="secondary" id="fab-ql-ai-cancel" hidden>Cancel</button>'
            '<span id="fab-ql-ai-msg" class="msg" role="status" aria-live="polite"></span>'
            '</div>'
            if _local_ai_enabled() else ""
        )
    except Exception:
        ai_btn_html = ""

    return f"""
<a class="skip-link" href="#main">Skip to content</a>
<header class="topbar" id="app-topbar">
  <div class="topbar-head">
    <a{brand_cls} href="/queue" title="Lucid Immersion Tracker — Inbox">
      <span class="mark" aria-hidden="true">
        <img src="/static/brand/icon-64.png" width="34" height="34" alt="" decoding="async"/>
      </span>
      <span class="brand-text">
        <strong>Lucid Immersion</strong>
        <span>Tracker</span>
      </span>
    </a>
    <div class="topbar-head-actions">
      <button type="button" class="sw-mini-pill" id="sw-mini-pill" title="Session stopwatch" hidden>⏱ <span id="sw-mini-time">00:00</span></button>
      <span class="health-chip ok" id="shell-health" role="status" aria-live="polite" title="Server health" hidden>
        <span class="status-dot" id="shell-health-dot"></span>
        <span id="shell-health-text"></span>
      </span>
      <button type="button"{tools_toggle_cls} id="topbar-tools-toggle" aria-expanded="false" aria-controls="topbar-tools-drawer">Tools ▾</button>
    </div>
  </div>
  <span class="rail-section-label">Workspace</span>
  <nav class="topbar-nav" id="topbar-nav" aria-label="App">
    <a href="/queue"{queue_cls}{queue_cur}>Inbox</a>
    <a href="/"{cls("home")}{current("home")}>Dashboard</a>
    <a href="/logs"{cls("logs")}{current("logs")}>Logs</a>
    <a href="/race"{cls("race")}{current("race")}>Race</a>
    <a href="/reading"{cls("reading")}{current("reading")}>Reading</a>
    <a href="/catalog"{cls("catalog")}{current("catalog")}>Catalog</a>
    <a href="/settings"{cls("settings")}{current("settings")}>Settings</a>
    <details{more_cls}>
      <summary>Utilities</summary>
      <div class="nav-more-menu">
        <a href="/gsm-games"{cls("gsm")}{current("gsm")}>GSM Games</a>
        <a href="/api/backup" download>Backup DB</a>
        <a href="/docs" target="_blank" rel="noopener">API docs ↗</a>
      </div>
    </details>
  </nav>
  <span class="rail-section-label">Media &amp; Tools</span>
  <nav class="topbar-tools" id="topbar-tools-drawer" aria-label="Utilities and external tools">
    <span class="topbar-drawer-group-label">Utilities</span>
    <div class="topbar-drawer-links">
      <a href="/gsm-games"{cls("gsm")}{current("gsm")}>GSM Games</a>
      <a href="/api/backup" download>Backup DB</a>
      <a href="/docs" target="_blank" rel="noopener">API docs ↗</a>
    </div>
    <span class="topbar-drawer-group-label">Media &amp; Tools</span>
    <div class="topbar-ext-grid">
      <a class="tool-btn plex" href="{plex}" target="_blank" rel="noopener" title="Plex Web">
        <span class="ico">{icon("plex")}</span><span class="tool-label">Plex</span>
      </a>
      <a class="tool-btn jellyfin" href="{jellyfin}" target="_blank" rel="noopener" title="Jellyfin">
        <span class="ico">{icon("jellyfin")}</span><span class="tool-label">Jellyfin</span>
      </a>
      <a class="tool-btn tautulli" href="{tautulli}" target="_blank" rel="noopener" title="Tautulli">
        <span class="ico">{icon("tautulli")}</span><span class="tool-label">Tautulli</span>
      </a>
      <a class="tool-btn tadoku" href="{tadoku}" target="_blank" rel="noopener" title="Tadoku">
        <span class="ico">{icon("tadoku")}</span><span class="tool-label">Tadoku</span>
      </a>
      {sheets_btn}
    </div>
    <div class="sw-widget" id="sw-widget" aria-label="Session stopwatch">
      <div class="sw-head">
        <span class="sw-label">Stopwatch</span>
        <span class="sw-time" id="sw-display" aria-live="off">00:00</span>
      </div>
      <div class="sw-controls">
        <button type="button" class="secondary sw-btn" id="sw-toggle">Start</button>
        <button type="button" class="secondary sw-btn" id="sw-reset" title="Reset stopwatch">Reset</button>
        <button type="button" class="primary sw-btn sw-log-btn" id="sw-log" title="Stop and open Quick Log with elapsed minutes" disabled>Log elapsed</button>
      </div>
    </div>
    <button type="button" class="rail-ql-btn" id="rail-ql-btn" title="Quick log (Shift+L)">+ Quick Log</button>
  </nav>
</header>
<button type="button" class="fab-log" id="fab-log" title="Quick log (Shift+L)" aria-label="Quick log">+</button>
<dialog class="fab-log-dialog" id="fab-log-dialog" aria-labelledby="fab-ql-heading">
  <div class="fab-log-head">
    <span class="fab-head-title"><span id="fab-ql-heading">Quick log</span><span class="ql-kbd-hint" aria-hidden="true">Shift+L</span></span>
    <button type="button" class="secondary" id="fab-ql-close" aria-label="Close">×</button>
  </div>
  <div class="ql-mode-tabs" role="tablist" aria-label="Quick log mode">
    <button type="button" class="ql-mode-tab is-active" id="fab-ql-tab-manual" role="tab" aria-selected="true" aria-controls="fab-ql-form">Manual</button>
    <button type="button" class="ql-mode-tab" id="fab-ql-tab-yt" role="tab" aria-selected="false" aria-controls="fab-ql-yt-form">YouTube URL</button>
  </div>
  <form class="fab-log-body" id="fab-ql-form" autocomplete="off">
    <input type="hidden" id="fab-ql-series" value=""/>
    <div class="ql-presets-bar" id="fab-ql-presets">
      <div class="ql-presets-head">
        <span class="ql-presets-label">Presets</span>
        <button type="button" class="secondary ql-preset-save-btn" id="fab-ql-save-preset">Save as preset</button>
      </div>
      <div class="ql-preset-save-row" id="fab-ql-preset-save-row" hidden>
        <input id="fab-ql-preset-name" type="text" maxlength="120" placeholder="Preset name (e.g. iTalki 60m)" aria-label="Preset name"/>
        <select id="fab-ql-preset-mode" aria-label="Preset submit mode" title="Mode for 1-click preset log">
          <option value="pending">Queue</option>
          <option value="auto">Submit</option>
          <option value="never">Local</option>
        </select>
        <button type="button" class="primary ql-preset-save-btn" id="fab-ql-preset-confirm">Save</button>
        <button type="button" class="secondary ql-preset-save-btn" id="fab-ql-preset-cancel">Cancel</button>
      </div>
      <div class="ql-preset-list" id="fab-ql-preset-list" aria-label="Saved Quick Log presets"></div>
    </div>
    <div class="fab-row">
      <label>Type
        <select id="fab-ql-type">
          <option value="anime">Anime</option>
          <option value="manga">Manga</option>
          <option value="book">Book</option>
          <option value="audiobook">Audiobook</option>
          <option value="visual_novel">VN</option>
          <option value="show">Show</option>
          <option value="movie">Movie</option>
          <option value="game">Game</option>
          <option value="youtube">YouTube</option>
          <option value="podcast">Podcast</option>
          <option value="study">Study</option>
        </select>
      </label>
      <label id="fab-ql-amount-wrap"><span id="fab-ql-amount-label">Amount (minutes)</span>
        <input id="fab-ql-amount" type="number" step="any" min="0" placeholder="24" required/>
      </label>
    </div>
    <div class="fab-row">
      <label>Unit
        <select id="fab-ql-unit">
          <option value="minutes">Minutes</option>
          <option value="minutes_high_density">Minutes (high density)</option>
          <option value="characters">Characters</option>
          <option value="pages">Pages</option>
          <option value="comic_pages">Comic pages</option>
          <option value="two_column_pages">Two-column pages</option>
          <option value="sentences">Sentences</option>
        </select>
      </label>
      <label>Activity
        <select id="fab-ql-activity">
          <option value="listening">Listening</option>
          <option value="reading">Reading</option>
          <option value="speaking">Speaking</option>
          <option value="writing">Writing</option>
          <option value="study">Study</option>
        </select>
      </label>
    </div>
    <div class="fab-title-wrap">
      <label for="fab-ql-title">Title</label>
      <input id="fab-ql-title" type="text" autocomplete="off" placeholder="Search catalog or enter work title…" required
        role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="fab-ql-suggest"/>
      <div id="fab-ql-suggest" class="ql-suggest" hidden role="listbox" aria-label="Catalog suggestions"></div>
    </div>
    {ai_btn_html}
    <div class="fab-row">
      <label>Date / Time <span class="faint" style="display:inline;font-weight:500">(blank = now)</span>
        <div class="fab-ts-row">
          <input id="fab-ql-timestamp" type="datetime-local" aria-label="Date and time (local)"/>
          <button type="button" class="secondary fab-ts-now" id="fab-ql-ts-now" title="Clear to use current time">Now</button>
        </div>
      </label>
      <label>Language
        <select id="fab-ql-language">
          <option value="ja" selected>Japanese (ja)</option>
          <option value="en">English (en)</option>
          <option value="ko">Korean (ko)</option>
          <option value="zh">Chinese (zh)</option>
          <option value="es">Spanish (es)</option>
          <option value="fr">French (fr)</option>
          <option value="de">German (de)</option>
        </select>
      </label>
    </div>
    <div class="fab-row">
      <div id="fab-ql-pos-wrap">
        <label id="fab-ql-pos-label" for="fab-ql-episode">Season / Episode</label>
        <div class="fab-pos-inputs">
          <input id="fab-ql-season" type="number" step="1" placeholder="S" aria-label="Season"/>
          <input id="fab-ql-episode" type="number" step="1" placeholder="E" aria-label="Episode"/>
        </div>
      </div>
      <label>Notes <span class="faint" style="display:inline;font-weight:500">(optional)</span>
        <input id="fab-ql-notes" type="text" placeholder="Optional note"/>
      </label>
    </div>
    <p class="field-hint" id="fab-ql-hint" style="margin:0"></p>
    <div id="fab-ql-err" class="form-msg err" role="alert" aria-live="assertive" style="margin:0;border-radius:var(--radius-inner)" hidden></div>
    <div class="fab-log-actions">
      <button type="submit" class="primary" id="fab-ql-submit">Log &amp; submit</button>
      <button type="button" class="secondary" id="fab-ql-queue">Queue only</button>
      <button type="button" class="secondary" id="fab-ql-local" title="Save locally without queuing for Tadoku">Save locally (skip Tadoku)</button>
    </div>
  </form>
  <form class="fab-log-body" id="fab-ql-yt-form" autocomplete="off" hidden>
    <label for="fab-ql-yt-url">YouTube URL or Share text
      <input id="fab-ql-yt-url" type="text" autocomplete="off" placeholder="Paste YouTube URL or Share text (youtu.be, watch, shorts, live)…" required/>
    </label>
    <div class="fab-row">
      <label for="fab-ql-yt-minutes">Minutes override <span class="faint" style="display:inline;font-weight:500">(blank = full video)</span>
        <input id="fab-ql-yt-minutes" type="number" step="any" min="0" placeholder="Full video duration"/>
      </label>
      <label for="fab-ql-yt-notes">Notes <span class="faint" style="display:inline;font-weight:500">(optional)</span>
        <input id="fab-ql-yt-notes" type="text" placeholder="Optional note"/>
      </label>
    </div>
    <div class="ql-yt-checks">
      <label class="ql-yt-check"><input type="checkbox" id="fab-ql-yt-use-ts"/> Use ?t= timestamp as minutes</label>
      <label class="ql-yt-check"><input type="checkbox" id="fab-ql-yt-rewatch"/> Allow rewatch today</label>
    </div>
    <p class="ql-yt-info" id="fab-ql-yt-info" role="status" aria-live="polite" hidden></p>
    <div id="fab-ql-yt-err" class="form-msg err" role="alert" aria-live="assertive" style="margin:0;border-radius:var(--radius-inner)" hidden></div>
    <div class="fab-log-actions">
      <button type="submit" class="primary" id="fab-ql-yt-submit">Log &amp; submit</button>
      <button type="button" class="secondary" id="fab-ql-yt-queue">Queue only</button>
      <button type="button" class="secondary" id="fab-ql-yt-local" title="Save locally without queuing for Tadoku">Save locally</button>
    </div>
    <details class="ql-shortcut-fold" id="fab-ql-yt-shortcut">
      <summary>iPad / Android Shortcut setup</summary>
      <div class="ql-shortcut-body">
        <span>In Apple Shortcuts (<em>Get Contents of URL</em>) or Android Share Sheet, POST the shared YouTube text with your <code>WEBHOOK_SECRET</code>:</span>
        <pre class="ql-shortcut-code" id="fab-ql-yt-snippet">POST /api/webhooks/youtube-url
Header: X-Webhook-Secret: &lt;YOUR_WEBHOOK_SECRET&gt;
Header: Content-Type: application/json
Body: {{"url": "&lt;Shared Text&gt;"}}</pre>
        <div class="ql-shortcut-foot">
          <span class="faint">Optional: <code>"mode": "pending"|"auto"|"never"</code>, <code>"partial_minutes": 30</code></span>
          <button type="button" class="secondary ql-shortcut-copy" id="fab-ql-yt-copy">Copy snippet</button>
        </div>
      </div>
    </details>
  </form>
</dialog>
<div class="global-toast hidden" id="global-toast" role="status" aria-live="polite">
  <span class="toast-msg"></span>
  <button type="button" class="skip toast-undo">Undo</button>
  <button type="button" class="secondary toast-dismiss" aria-label="Dismiss">×</button>
</div>
<script>
(function(){{
  /* Shell health chip (error-only) */
  const chip = document.getElementById('shell-health');
  const dot = document.getElementById('shell-health-dot');
  const text = document.getElementById('shell-health-text');
  if (chip && dot && text) {{
    async function ping() {{
      if (document.hidden) return;
      try {{
        const r = await fetch('/api/health', {{ cache: 'no-store' }});
        if (r.ok) {{
          chip.className = 'health-chip ok';
          chip.hidden = true;
          text.textContent = '';
        }} else {{
          chip.className = 'health-chip warn';
          chip.hidden = false;
          text.textContent = 'degraded';
        }}
      }} catch (e) {{
        chip.className = 'health-chip bad';
        chip.hidden = false;
        text.textContent = 'offline';
      }}
    }}
    ping();
    setInterval(ping, 60000);
  }}
  /* Live --topbar-h measurement for sticky sub-bars & scroll-margin-top */
  const topbarEl = document.getElementById('app-topbar');
  function syncTopbarHeight() {{
    if (!topbarEl) return;
    if (window.innerWidth >= 960) {{
      document.documentElement.style.setProperty('--topbar-h', '0px');
      return;
    }}
    const h = Math.ceil(topbarEl.getBoundingClientRect().height);
    if (h > 0) document.documentElement.style.setProperty('--topbar-h', h + 'px');
  }}
  syncTopbarHeight();
  if (topbarEl && typeof ResizeObserver === 'function') {{
    new ResizeObserver(syncTopbarHeight).observe(topbarEl);
  }}
  window.addEventListener('resize', syncTopbarHeight, {{ passive: true }});

  /* Mobile horizontal nav: ensure active tab is visible + edge-fade scroll cues */
  const topbarNav = document.getElementById('topbar-nav');
  if (topbarNav) {{
    function syncNavScrollCue() {{
      if (window.innerWidth >= 960) {{
        topbarNav.classList.remove('can-scroll-left', 'can-scroll-right');
        return;
      }}
      const sl = topbarNav.scrollLeft;
      const max = topbarNav.scrollWidth - topbarNav.clientWidth;
      topbarNav.classList.toggle('can-scroll-left', sl > 6);
      topbarNav.classList.toggle('can-scroll-right', max - sl > 6);
    }}
    if (window.innerWidth < 960) {{
      const activeLink = topbarNav.querySelector('a.active');
      if (activeLink && typeof activeLink.scrollIntoView === 'function') {{
        activeLink.scrollIntoView({{ inline: 'center', block: 'nearest', behavior: 'auto' }});
      }}
    }}
    syncNavScrollCue();
    topbarNav.addEventListener('scroll', syncNavScrollCue, {{ passive: true }});
    window.addEventListener('resize', syncNavScrollCue, {{ passive: true }});
  }}

  /* Mobile Tools & Utilities popover toggle with keyboard focus management */
  const toolsToggle = document.getElementById('topbar-tools-toggle');
  const toolsDrawer = document.getElementById('topbar-tools-drawer');
  if (toolsToggle && toolsDrawer) {{
    function drawerFocusables() {{
      return [...toolsDrawer.querySelectorAll('a,button,[tabindex]:not([tabindex="-1"])')].filter(el => el.offsetParent !== null && !el.disabled);
    }}
    function setToolsOpen(open, moveFocus) {{
      toolsDrawer.classList.toggle('is-open', open);
      toolsToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open && moveFocus) {{
        const items = drawerFocusables();
        if (items.length) setTimeout(() => items[0].focus(), 10);
      }}
    }}
    toolsToggle.addEventListener('click', (ev) => {{
      ev.stopPropagation();
      const next = !toolsDrawer.classList.contains('is-open');
      setToolsOpen(next, next);
    }});
    toolsDrawer.addEventListener('keydown', (ev) => {{
      if (ev.key === 'Tab' && toolsDrawer.classList.contains('is-open')) {{
        const items = drawerFocusables();
        if (!items.length) return;
        const first = items[0], last = items[items.length - 1];
        if (ev.shiftKey && document.activeElement === first) {{
          ev.preventDefault();
          setToolsOpen(false, false);
          toolsToggle.focus();
        }} else if (!ev.shiftKey && document.activeElement === last) {{
          ev.preventDefault();
          setToolsOpen(false, false);
          toolsToggle.focus();
        }}
      }}
    }});
    document.addEventListener('click', (ev) => {{
      if (!toolsDrawer.classList.contains('is-open')) return;
      if (!toolsDrawer.contains(ev.target) && ev.target !== toolsToggle) setToolsOpen(false, false);
    }});
    document.addEventListener('keydown', (ev) => {{
      if (ev.key === 'Escape' && toolsDrawer.classList.contains('is-open')) {{
        setToolsOpen(false, false);
        toolsToggle.focus();
      }}
    }});
    window.addEventListener('resize', () => {{
      if (window.innerWidth >= 960 && toolsDrawer.classList.contains('is-open')) {{
        setToolsOpen(false, false);
      }}
    }}, {{ passive: true }});
  }}

  /* Utilities menu: close on outside click / Escape */
  document.querySelectorAll('details.nav-more').forEach((d) => {{
    document.addEventListener('click', (ev) => {{
      if (!d.open) return;
      if (!d.contains(ev.target)) d.open = false;
    }});
    d.addEventListener('keydown', (ev) => {{
      if (ev.key === 'Escape') {{
        d.open = false;
        const s = d.querySelector('summary');
        if (s) s.focus();
      }}
    }});
  }});

  /* Global toast + undo */
  let _toastTimer = null;
  window.showAppToast = function(msg, opts) {{
    opts = opts || {{}};
    const el = document.getElementById('global-toast');
    if (!el) return;
    const textEl = el.querySelector('.toast-msg');
    const undoBtn = el.querySelector('.toast-undo');
    if (textEl) textEl.textContent = msg || '';
    el.dataset.logId = opts.logId != null ? String(opts.logId) : '';
    if (undoBtn) undoBtn.hidden = !opts.logId;
    el.classList.remove('hidden');
    if (_toastTimer) clearTimeout(_toastTimer);
    _toastTimer = setTimeout(() => el.classList.add('hidden'), opts.ms || 12000);
  }};
  window.undoLogById = async function(id) {{
    if (!id) return;
    try {{
      const r = await fetch('/api/logs/' + id, {{ method: 'DELETE' }});
      if (!r.ok) {{
        window.showAppToast('Undo failed', {{ ms: 4000 }});
        return;
      }}
      window.showAppToast('Undid #' + id, {{ ms: 4000 }});
      if (typeof loadQueue === 'function') loadQueue();
      if (typeof loadRecentLogs === 'function') loadRecentLogs();
      if (typeof refreshMetrics === 'function') refreshMetrics();
      if (typeof loadLogs === 'function') loadLogs();
    }} catch (e) {{
      window.showAppToast('Undo failed (network)', {{ ms: 4000 }});
    }}
  }};
  window.undoLastLog = async function() {{
    try {{
      const r = await fetch('/api/logs/undo-last', {{ method: 'POST' }});
      let j = null; try {{ j = await r.json(); }} catch (e) {{}}
      if (!r.ok) {{
        window.showAppToast((j && j.detail) ? String(j.detail) : 'Nothing to undo', {{ ms: 4000 }});
        return;
      }}
      const d = j.deleted || {{}};
      window.showAppToast('Undid #' + (d.id || '') + (d.title ? (' · ' + d.title) : ''), {{ ms: 5000 }});
      if (typeof loadQueue === 'function') loadQueue();
      if (typeof loadRecentLogs === 'function') loadRecentLogs();
      if (typeof refreshMetrics === 'function') refreshMetrics();
      if (typeof loadLogs === 'function') loadLogs();
    }} catch (e) {{
      window.showAppToast('Undo failed (network)', {{ ms: 4000 }});
    }}
  }};
  const toast = document.getElementById('global-toast');
  if (toast) {{
    const undoBtn = toast.querySelector('.toast-undo');
    const dismiss = toast.querySelector('.toast-dismiss');
    if (undoBtn) undoBtn.addEventListener('click', () => {{
      const id = toast.dataset.logId;
      toast.classList.add('hidden');
      if (id) window.undoLogById(id);
    }});
    if (dismiss) dismiss.addEventListener('click', () => toast.classList.add('hidden'));
  }}

  /* Persistent Session Stopwatch (localStorage: it.stopwatch) */
  const SW_KEY = 'it.stopwatch';
  const swWidget = document.getElementById('sw-widget');
  const swDisplay = document.getElementById('sw-display');
  const swToggle = document.getElementById('sw-toggle');
  const swReset = document.getElementById('sw-reset');
  const swLogBtn = document.getElementById('sw-log');
  const swMiniPill = document.getElementById('sw-mini-pill');
  const swMiniTime = document.getElementById('sw-mini-time');
  let _swTimer = null;

  function swLoad() {{
    try {{
      const raw = localStorage.getItem(SW_KEY);
      if (raw) {{
        const p = JSON.parse(raw);
        if (p && typeof p === 'object') {{
          return {{
            running: Boolean(p.running),
            startedAtMs: typeof p.startedAtMs === 'number' && Number.isFinite(p.startedAtMs) ? p.startedAtMs : null,
            accumulatedMs: typeof p.accumulatedMs === 'number' && Number.isFinite(p.accumulatedMs) && p.accumulatedMs >= 0 ? p.accumulatedMs : 0,
          }};
        }}
      }}
    }} catch (e) {{}}
    return {{ running: false, startedAtMs: null, accumulatedMs: 0 }};
  }}
  function swSave(st) {{
    try {{ localStorage.setItem(SW_KEY, JSON.stringify(st)); }} catch (e) {{}}
  }}
  function swElapsedMs(st) {{
    const base = st.accumulatedMs || 0;
    if (st.running && st.startedAtMs != null) {{
      return base + Math.max(0, Date.now() - st.startedAtMs);
    }}
    return base;
  }}
  function swFormat(ms) {{
    const totalSec = Math.floor(Math.max(0, ms) / 1000);
    const hrs = Math.floor(totalSec / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    const secs = totalSec % 60;
    const mm = String(mins).padStart(2, '0');
    const ss = String(secs).padStart(2, '0');
    return hrs > 0 ? `${{hrs}}:${{mm}}:${{ss}}` : `${{mm}}:${{ss}}`;
  }}
  function swSyncTick(running) {{
    if (running && !_swTimer) {{
      _swTimer = setInterval(swRender, 500);
    }} else if (!running && _swTimer) {{
      clearInterval(_swTimer);
      _swTimer = null;
    }}
  }}
  function swRender() {{
    const st = swLoad();
    const ms = swElapsedMs(st);
    const formatted = swFormat(ms);
    if (swDisplay) swDisplay.textContent = formatted;
    if (swMiniTime) swMiniTime.textContent = formatted;
    if (swWidget) swWidget.classList.toggle('sw-running', st.running);
    if (swToggle) swToggle.textContent = st.running ? 'Pause' : (ms > 0 ? 'Resume' : 'Start');
    if (swLogBtn) swLogBtn.disabled = !(st.running || ms > 0);
    if (swMiniPill) swMiniPill.hidden = !(st.running || ms > 0);
    swSyncTick(st.running);
  }}
  function swStart() {{
    const st = swLoad();
    if (st.running) return;
    swSave({{ running: true, startedAtMs: Date.now(), accumulatedMs: st.accumulatedMs || 0 }});
    swRender();
  }}
  function swPause() {{
    const st = swLoad();
    if (!st.running) return;
    swSave({{ running: false, startedAtMs: null, accumulatedMs: swElapsedMs(st) }});
    swRender();
  }}
  function swDoReset() {{
    swSave({{ running: false, startedAtMs: null, accumulatedMs: 0 }});
    swRender();
  }}
  function swLogElapsed() {{
    const st = swLoad();
    const ms = swElapsedMs(st);
    if (st.running) {{
      swSave({{ running: false, startedAtMs: null, accumulatedMs: ms }});
      swRender();
    }}
    const mins = Math.max(1, Math.round(ms / 60000));
    if (typeof window.openQuickLog === 'function') {{
      window.openQuickLog({{ amount: mins, unit: 'minutes', fromStopwatch: true }});
    }}
  }}
  window.immersionStopwatch = {{
    load: swLoad,
    start: swStart,
    pause: swPause,
    reset: swDoReset,
    logElapsed: swLogElapsed,
    elapsedMs: () => swElapsedMs(swLoad()),
  }};
  if (swToggle) swToggle.addEventListener('click', () => {{
    const st = swLoad();
    if (st.running) swPause();
    else swStart();
  }});
  if (swReset) swReset.addEventListener('click', swDoReset);
  if (swLogBtn) swLogBtn.addEventListener('click', swLogElapsed);
  if (swMiniPill) swMiniPill.addEventListener('click', () => {{
    if (toolsToggle && toolsDrawer && window.innerWidth < 960) {{
      const open = !toolsDrawer.classList.contains('is-open');
      toolsDrawer.classList.toggle('is-open', open);
      toolsToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    }} else {{
      swLogElapsed();
    }}
  }});
  window.addEventListener('storage', (ev) => {{
    if (ev.key === SW_KEY) swRender();
  }});
  swRender();

  /* Unified Quick Log dialog (rail button + mobile FAB + Shift+L) */
  const fab = document.getElementById('fab-log');
  const railBtn = document.getElementById('rail-ql-btn');
  const dlg = document.getElementById('fab-log-dialog');
  const form = document.getElementById('fab-ql-form');
  if (dlg && form) {{
    const titleEl = document.getElementById('fab-ql-title');
    const typeEl = document.getElementById('fab-ql-type');
    const unitEl = document.getElementById('fab-ql-unit');
    const activityEl = document.getElementById('fab-ql-activity');
    const langEl = document.getElementById('fab-ql-language');
    const tsEl = document.getElementById('fab-ql-timestamp');
    const tsNowBtn = document.getElementById('fab-ql-ts-now');
    const seriesEl = document.getElementById('fab-ql-series');
    const amountEl = document.getElementById('fab-ql-amount');
    const amountLabel = document.getElementById('fab-ql-amount-label');
    const posWrap = document.getElementById('fab-ql-pos-wrap');
    const posLabel = document.getElementById('fab-ql-pos-label');
    const seasonEl = document.getElementById('fab-ql-season');
    const epEl = document.getElementById('fab-ql-episode');
    const notesEl = document.getElementById('fab-ql-notes');
    const suggestEl = document.getElementById('fab-ql-suggest');
    const aiFindBtn = document.getElementById('fab-ql-ai-find');
    const aiCancelBtn = document.getElementById('fab-ql-ai-cancel');
    const aiMsgEl = document.getElementById('fab-ql-ai-msg');
    const presetListEl = document.getElementById('fab-ql-preset-list');
    const savePresetBtn = document.getElementById('fab-ql-save-preset');
    const presetSaveRow = document.getElementById('fab-ql-preset-save-row');
    const presetNameEl = document.getElementById('fab-ql-preset-name');
    const presetModeEl = document.getElementById('fab-ql-preset-mode');
    const presetConfirmBtn = document.getElementById('fab-ql-preset-confirm');
    const presetCancelBtn = document.getElementById('fab-ql-preset-cancel');
    const TYPE_META = {{
      anime: {{ unit: 'minutes', activity: 'listening', pos: 'se', ph: '24', defAmt: 24 }},
      show: {{ unit: 'minutes', activity: 'listening', pos: 'se', ph: '45', defAmt: 24 }},
      movie: {{ unit: 'minutes', activity: 'listening', pos: 'none', ph: '110', defAmt: 90 }},
      youtube: {{ unit: 'minutes', activity: 'listening', pos: 'none', ph: '15' }},
      podcast: {{ unit: 'minutes', activity: 'listening', pos: 'none', ph: '30' }},
      game: {{ unit: 'minutes', activity: 'reading', pos: 'none', ph: '60' }},
      study: {{ unit: 'minutes', activity: 'study', pos: 'none', ph: '20' }},
      audiobook: {{ unit: 'minutes_high_density', activity: 'listening', pos: 'none', ph: '45' }},
      book: {{ unit: 'characters', activity: 'reading', pos: 'vol', ph: '10000' }},
      manga: {{ unit: 'pages', activity: 'reading', pos: 'vol', ph: '30' }},
      visual_novel: {{ unit: 'characters', activity: 'reading', pos: 'none', ph: '10000' }},
    }};
    const UNIT_META = {{
      minutes: {{ label: 'minutes', ph: '24' }},
      minutes_high_density: {{ label: 'minutes (dense)', ph: '45' }},
      characters: {{ label: 'characters', ph: '10000' }},
      pages: {{ label: 'pages', ph: '30' }},
      comic_pages: {{ label: 'comic pages', ph: '40' }},
      two_column_pages: {{ label: '2-col pages', ph: '15' }},
      sentences: {{ label: 'sentences', ph: '100' }},
    }};
    const VALID_ACTIVITIES = new Set(['reading', 'listening', 'speaking', 'writing', 'study']);
    const hintEl = document.getElementById('fab-ql-hint');
    let _catCache = null;
    let _progByKey = {{}};
    let _catPromise = null;
    let _presetsCache = null;
    let _suggestHits = [];
    let _activeIdx = -1;
    let _selectedKey = '';
    let _aiCtrl = null;
    let _aiSeq = 0;
    let _openedFromStopwatch = false;

    function esc(s) {{
      return String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
    }}
    function norm(s) {{
      return String(s || '').toLowerCase().normalize('NFKC').replace(/[\\s\\-_]+/g, ' ').trim();
    }}
    function localDatetimeToUtcIso(val) {{
      const s = String(val || '').trim();
      if (!s) return null;
      const m = /^(\\d{{4}})-(\\d{{2}})-(\\d{{2}})T(\\d{{2}}):(\\d{{2}})(?::(\\d{{2}}))?/.exec(s);
      if (m) {{
        const dt = new Date(
          Number(m[1]),
          Number(m[2]) - 1,
          Number(m[3]),
          Number(m[4]),
          Number(m[5]),
          m[6] ? Number(m[6]) : 0,
          0
        );
        if (!Number.isNaN(dt.getTime())) return dt.toISOString();
      }}
      const fallback = new Date(s);
      return Number.isNaN(fallback.getTime()) ? null : fallback.toISOString();
    }}
    function syncAmountLabel() {{
      const ct = (typeEl && typeEl.value) || 'anime';
      const meta = TYPE_META[ct] || TYPE_META.anime;
      const u = (unitEl && unitEl.value) || meta.unit || 'minutes';
      const um = UNIT_META[u] || {{ label: u, ph: meta.ph || '24' }};
      if (amountLabel) amountLabel.textContent = 'Amount (' + um.label + ')';
      if (amountEl) amountEl.placeholder = (u === meta.unit && meta.ph) ? meta.ph : (um.ph || '24');
    }}
    function syncTypeFields(opts) {{
      opts = opts || {{}};
      const ct = (typeEl && typeEl.value) || 'anime';
      const meta = TYPE_META[ct] || TYPE_META.anime;
      if (unitEl && !opts.keepUnit && UNIT_META[meta.unit]) {{
        unitEl.value = meta.unit;
      }}
      if (activityEl && !opts.keepActivity && VALID_ACTIVITIES.has(meta.activity)) {{
        activityEl.value = meta.activity;
      }}
      syncAmountLabel();
      if (posWrap) {{
        if (meta.pos === 'none') {{
          posWrap.hidden = true;
          if (seasonEl) seasonEl.value = '';
          if (epEl) epEl.value = '';
        }} else if (meta.pos === 'vol') {{
          posWrap.hidden = false;
          if (posLabel) posLabel.textContent = 'Volume';
          if (seasonEl) {{ seasonEl.hidden = true; seasonEl.value = ''; }}
          if (epEl) {{ epEl.hidden = false; epEl.placeholder = 'Vol'; epEl.setAttribute('aria-label', 'Volume'); }}
        }} else {{
          posWrap.hidden = false;
          if (posLabel) posLabel.textContent = 'Season / Episode';
          if (seasonEl) {{ seasonEl.hidden = false; seasonEl.placeholder = 'S'; }}
          if (epEl) {{ epEl.hidden = false; epEl.placeholder = 'E'; epEl.setAttribute('aria-label', 'Episode'); }}
        }}
      }}
    }}
    function setLanguageValue(code) {{
      if (!langEl || !code) return;
      const v = String(code).trim().toLowerCase();
      if (!v) return;
      const hasOpt = [...langEl.options].some(o => o.value === v);
      if (!hasOpt) {{
        const opt = document.createElement('option');
        opt.value = v;
        opt.textContent = v;
        langEl.appendChild(opt);
      }}
      langEl.value = v;
    }}
    const PRESET_MODE_LABEL = {{ auto: 'Log & submit', pending: 'Queue', never: 'Local only' }};
    function renderPresets(list) {{
      if (!presetListEl) return;
      const items = Array.isArray(list) ? list : [];
      if (!items.length) {{
        presetListEl.innerHTML = '<span class="ql-preset-empty">No presets yet — fill the form and click Save as preset.</span>';
        return;
      }}
      presetListEl.innerHTML = items.map((p, idx) => {{
        const mode = (p.tadoku_mode === 'auto' || p.tadoku_mode === 'never') ? p.tadoku_mode : 'pending';
        const modeLabel = PRESET_MODE_LABEL[mode] || 'Queue';
        return `
        <span class="ql-preset-chip" data-preset-id="${{esc(p.id)}}" data-mode="${{esc(mode)}}">
          <button type="button" class="ql-preset-apply" data-idx="${{idx}}" title="${{esc((p.title || '') + ' · ' + (p.amount || '') + ' ' + (p.unit || '') + ' (click to fill)')}}">${{esc(p.name || p.title || 'Preset')}}</button>
          <button type="button" class="ql-preset-run" data-idx="${{idx}}" aria-label="Log preset ${{esc(p.name || '')}} now (${{esc(modeLabel)}})" title="1-click log (${{esc(modeLabel)}})">▶</button>
          <button type="button" class="ql-preset-del" data-id="${{esc(p.id)}}" aria-label="Delete preset ${{esc(p.name || '')}}" title="Delete preset">×</button>
        </span>`;
      }}).join('');
      presetListEl.querySelectorAll('.ql-preset-apply').forEach(btn => {{
        btn.addEventListener('click', () => {{
          const p = items[Number(btn.dataset.idx)];
          if (p) applyPreset(p);
        }});
      }});
      presetListEl.querySelectorAll('.ql-preset-run').forEach(btn => {{
        btn.addEventListener('click', async (ev) => {{
          ev.stopPropagation();
          const p = items[Number(btn.dataset.idx)];
          if (!p) return;
          applyPreset(p);
          await fabSubmit(p.tadoku_mode || 'pending');
        }});
      }});
      presetListEl.querySelectorAll('.ql-preset-del').forEach(btn => {{
        btn.addEventListener('click', async (ev) => {{
          ev.stopPropagation();
          const pid = btn.dataset.id;
          if (!pid) return;
          btn.disabled = true;
          try {{
            const r = await fetch('/api/quick-log/presets/' + encodeURIComponent(pid), {{ method: 'DELETE' }});
            if (r.ok) {{
              _presetsCache = (_presetsCache || []).filter(x => x.id !== pid);
              renderPresets(_presetsCache);
            }} else {{
              setQlError('Could not delete preset');
            }}
          }} catch (e) {{
            setQlError('Could not delete preset (network)');
          }} finally {{
            btn.disabled = false;
          }}
        }});
      }});
    }}
    function applyPreset(p) {{
      setQlError('');
      const ct = (p.content_type && TYPE_META[p.content_type]) ? p.content_type : 'anime';
      if (typeEl && TYPE_META[ct]) typeEl.value = ct;
      syncTypeFields({{ keepUnit: true, keepActivity: true }});
      if (unitEl && p.unit && UNIT_META[p.unit]) unitEl.value = p.unit;
      else if (unitEl) unitEl.value = (TYPE_META[ct] || TYPE_META.anime).unit;
      if (activityEl && p.activity && VALID_ACTIVITIES.has(p.activity)) activityEl.value = p.activity;
      else if (activityEl) activityEl.value = (TYPE_META[ct] || TYPE_META.anime).activity;
      syncAmountLabel();
      if (titleEl) titleEl.value = p.title || '';
      _selectedKey = p.series_key || '';
      if (seriesEl) seriesEl.value = _selectedKey;
      if (amountEl && p.amount != null) amountEl.value = String(p.amount);
      if (p.language) setLanguageValue(p.language);
      if (notesEl) notesEl.value = p.notes || '';
      const pMode = (p.tadoku_mode === 'auto' || p.tadoku_mode === 'never') ? p.tadoku_mode : 'pending';
      if (presetModeEl) presetModeEl.value = pMode;
      if (hintEl) {{
        const parts = ['Preset: ' + (p.name || p.title || '')];
        if (p.activity) parts.push(p.activity);
        if (p.amount != null && p.unit) parts.push(`${{p.amount}} ${{p.unit}}`);
        parts.push(PRESET_MODE_LABEL[pMode] || pMode);
        hintEl.textContent = parts.join(' · ');
      }}
    }}
    async function loadPresets(force) {{
      if (_presetsCache && !force) {{
        renderPresets(_presetsCache);
        return _presetsCache;
      }}
      try {{
        const r = await fetch('/api/quick-log/presets', {{ cache: 'no-store' }});
        if (r.ok) {{
          const data = await r.json();
          _presetsCache = Array.isArray(data) ? data : [];
          renderPresets(_presetsCache);
          return _presetsCache;
        }}
      }} catch (e) {{}}
      _presetsCache = _presetsCache || [];
      renderPresets(_presetsCache);
      return _presetsCache;
    }}
    function closePresetSaveRow() {{
      if (presetSaveRow) presetSaveRow.hidden = true;
      if (presetNameEl) presetNameEl.value = '';
    }}
    async function saveCurrentAsPreset() {{
      setQlError('');
      const name = (presetNameEl && presetNameEl.value || '').trim();
      const title = (titleEl && titleEl.value || '').trim();
      const amount = Number(amountEl && amountEl.value);
      if (!name) {{ setQlError('Preset name required'); presetNameEl?.focus(); return; }}
      if (!title) {{ setQlError('Title required before saving preset'); titleEl?.focus(); return; }}
      if (!(amount > 0)) {{ setQlError('Amount must be > 0 before saving preset'); amountEl?.focus(); return; }}
      const ct = (typeEl && typeEl.value) || 'anime';
      const meta = TYPE_META[ct] || TYPE_META.anime;
      const modeVal = (presetModeEl && presetModeEl.value) || 'pending';
      const payload = {{
        name,
        title,
        content_type: ct,
        amount,
        unit: (unitEl && unitEl.value) || meta.unit || 'minutes',
        activity: (activityEl && activityEl.value) || meta.activity || 'listening',
        language: (langEl && langEl.value) || 'ja',
        tadoku_mode: (modeVal === 'auto' || modeVal === 'never') ? modeVal : 'pending',
      }};
      const notes = (notesEl && notesEl.value || '').trim();
      if (notes) payload.notes = notes;
      const sk = (seriesEl && seriesEl.value || '').trim();
      if (sk) payload.series_key = sk;
      if (presetConfirmBtn) presetConfirmBtn.disabled = true;
      try {{
        const r = await fetch('/api/quick-log/presets', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload),
        }});
        let j = null; try {{ j = await r.json(); }} catch (e) {{}}
        if (!r.ok) {{
          setQlError((j && j.detail) ? String(j.detail) : 'Could not save preset');
          return;
        }}
        closePresetSaveRow();
        await loadPresets(true);
        if (hintEl) hintEl.textContent = 'Saved preset: ' + name;
      }} catch (e) {{
        setQlError('Could not save preset (network)');
      }} finally {{
        if (presetConfirmBtn) presetConfirmBtn.disabled = false;
      }}
    }}
    if (savePresetBtn) savePresetBtn.addEventListener('click', () => {{
      if (!presetSaveRow) return;
      const show = presetSaveRow.hidden;
      presetSaveRow.hidden = !show;
      if (show && presetNameEl) {{
        if (!presetNameEl.value.trim() && titleEl && titleEl.value.trim()) {{
          presetNameEl.value = titleEl.value.trim();
        }}
        presetNameEl.focus();
        presetNameEl.select();
      }}
    }});
    if (presetCancelBtn) presetCancelBtn.addEventListener('click', closePresetSaveRow);
    if (presetConfirmBtn) presetConfirmBtn.addEventListener('click', saveCurrentAsPreset);
    if (presetNameEl) presetNameEl.addEventListener('keydown', (ev) => {{
      if (ev.key === 'Enter') {{ ev.preventDefault(); saveCurrentAsPreset(); }}
      else if (ev.key === 'Escape') {{ ev.stopPropagation(); closePresetSaveRow(); }}
    }});
    async function ensureCatalog() {{
      if (_catCache) return _catCache;
      if (_catPromise) return _catPromise;
      _catPromise = (async () => {{
        try {{
          const [catRes, progRes] = await Promise.all([
            fetch('/api/catalog'),
            fetch('/api/progress').catch(() => null),
          ]);
          const cat = catRes.ok ? await catRes.json() : [];
          _catCache = Array.isArray(cat) ? cat : [];
          _progByKey = {{}};
          if (progRes && progRes.ok) {{
            const prog = await progRes.json();
            for (const it of (prog && prog.items) || []) {{
              if (it && it.series_key) _progByKey[it.series_key] = it;
            }}
          }}
        }} catch (e) {{
          _catCache = _catCache || [];
        }} finally {{
          _catPromise = null;
        }}
        return _catCache;
      }})();
      return _catPromise;
    }}
    function nextPosition(p, ct) {{
      const meta = TYPE_META[ct] || TYPE_META.anime;
      if (!p || meta.pos === 'none') return {{ season: null, episode: null, label: '' }};
      const vol = meta.pos === 'vol';
      let s = vol ? null : p.progress_season;
      let e = p.progress_episode;
      if (e == null && p.max_episode != null) e = p.max_episode;
      if (e == null && p.episodes_logged) e = p.episodes_logged;
      if (e == null) {{
        if (vol) return {{ season: null, episode: 1, label: 'Vol 1' }};
        return {{ season: s != null ? s : 1, episode: 1, label: 'S01E01' }};
      }}
      e = Number(e) + 1;
      if (!vol && s != null) {{
        const tot = (p.season_totals && p.season_totals[String(s)]) || null;
        if (tot != null && e > Number(tot)) {{ s = Number(s) + 1; e = 1; }}
      }}
      const label = vol ? `Vol ${{e}}` : (s != null ? `S${{String(s).padStart(2,'0')}}E${{String(e).padStart(2,'0')}}` : `E${{String(e).padStart(2,'0')}}`);
      return {{ season: s, episode: e, label }};
    }}
    function closeSuggest() {{
      if (!suggestEl) return;
      suggestEl.hidden = true;
      suggestEl.innerHTML = '';
      _suggestHits = [];
      _activeIdx = -1;
      if (titleEl) {{
        titleEl.setAttribute('aria-expanded', 'false');
        titleEl.removeAttribute('aria-activedescendant');
      }}
    }}
    function paintSuggest(hits) {{
      if (!suggestEl) return;
      _suggestHits = hits.slice(0, 8);
      _activeIdx = -1;
      if (!_suggestHits.length) {{ closeSuggest(); return; }}
      suggestEl.innerHTML = _suggestHits.map((h, i) => `
        <button type="button" class="ql-opt" role="option" id="fab-ql-opt-${{i}}" aria-selected="false" data-idx="${{i}}">
          <span class="ql-opt-title">${{esc(h.display_title || h.series_key)}}${{h._ai ? ' · AI' : ''}}</span>
          <span class="ql-opt-sub">${{esc(h.content_type || '')}}${{h.default_unit ? (' · ' + esc(h.default_unit)) : ''}} · ${{esc(h.series_key || '')}}</span>
        </button>`).join('');
      suggestEl.hidden = false;
      if (titleEl) titleEl.setAttribute('aria-expanded', 'true');
      suggestEl.querySelectorAll('.ql-opt').forEach(btn => {{
        btn.addEventListener('pointerdown', (ev) => {{
          ev.preventDefault();
          pickSuggest(Number(btn.dataset.idx));
        }});
      }});
    }}
    function highlightSuggest(idx) {{
      if (!suggestEl || !_suggestHits.length) return;
      _activeIdx = ((idx % _suggestHits.length) + _suggestHits.length) % _suggestHits.length;
      suggestEl.querySelectorAll('.ql-opt').forEach((btn, i) => {{
        const on = i === _activeIdx;
        btn.classList.toggle('is-active', on);
        btn.setAttribute('aria-selected', on ? 'true' : 'false');
        if (on && titleEl) {{
          titleEl.setAttribute('aria-activedescendant', btn.id);
          btn.scrollIntoView({{ block: 'nearest' }});
        }}
      }});
    }}
    async function pickSuggest(idx) {{
      const h = _suggestHits[idx];
      if (!h) return;
      _selectedKey = h.series_key || '';
      if (titleEl) titleEl.value = h.display_title || h.series_key || '';
      if (seriesEl) seriesEl.value = _selectedKey;
      const ct = (h.content_type && TYPE_META[h.content_type]) ? h.content_type : ((typeEl && typeEl.value) || 'anime');
      if (typeEl && TYPE_META[ct]) {{
        typeEl.value = ct;
        syncTypeFields();
      }}
      const catUnit = (h.default_unit && UNIT_META[h.default_unit]) ? h.default_unit : '';
      if (unitEl && catUnit) {{
        unitEl.value = catUnit;
        syncAmountLabel();
      }}
      closeSuggest();
      const meta = TYPE_META[ct] || TYPE_META.anime;
      const p = _selectedKey ? _progByKey[_selectedKey] : null;
      const next = nextPosition(p, ct);
      if (meta.pos !== 'none') {{
        if (seasonEl) seasonEl.value = next.season != null ? String(next.season) : '';
        if (epEl) epEl.value = next.episode != null ? String(next.episode) : '';
      }}
      let lastLog = null;
      if (_selectedKey) {{
        try {{
          const lr = await fetch('/api/logs?series_key=' + encodeURIComponent(_selectedKey) + '&limit=1');
          if (lr.ok) {{
            const rows = await lr.json();
            if (Array.isArray(rows) && rows.length) lastLog = rows[0];
          }}
        }} catch (e) {{}}
      }}
      if (_selectedKey !== (h.series_key || '')) return;
      if (!catUnit && lastLog && lastLog.unit && UNIT_META[lastLog.unit] && unitEl) {{
        unitEl.value = lastLog.unit;
        syncAmountLabel();
      }}
      if (lastLog && lastLog.activity && VALID_ACTIVITIES.has(lastLog.activity) && activityEl) {{
        activityEl.value = lastLog.activity;
      }}
      if (lastLog && lastLog.language) {{
        setLanguageValue(lastLog.language);
      }}
      const amt = (lastLog && Number(lastLog.amount) > 0) ? lastLog.amount : meta.defAmt;
      if (amountEl && amt != null && !amountEl.value) amountEl.value = String(amt);
      else if (amountEl && amt != null && !_openedFromStopwatch) amountEl.value = String(amt);
      if (hintEl) {{
        const parts = [ct];
        if (catUnit) parts.push('unit: ' + catUnit);
        if (next.label) parts.push('next ' + next.label);
        if (lastLog && lastLog.amount != null) parts.push(`last ${{lastLog.amount}} ${{lastLog.unit || ''}}`.trim());
        hintEl.textContent = parts.join(' · ');
      }}
      if (amountEl) amountEl.focus();
    }}
    async function onTitleInput() {{
      _selectedKey = '';
      if (seriesEl) seriesEl.value = '';
      if (hintEl) hintEl.textContent = '';
      const q = norm(titleEl && titleEl.value);
      if (q.length < 1) {{ closeSuggest(); return; }}
      const cat = await ensureCatalog();
      const hits = cat.filter(c => norm([c.display_title, c.series_key, c.aliases].join(' ')).includes(q));
      paintSuggest(hits);
    }}
    if (titleEl) {{
      titleEl.addEventListener('input', onTitleInput);
      titleEl.addEventListener('focus', () => ensureCatalog());
      titleEl.addEventListener('blur', () => setTimeout(closeSuggest, 140));
      titleEl.addEventListener('keydown', (ev) => {{
        if (!suggestEl || suggestEl.hidden) return;
        if (ev.key === 'ArrowDown') {{ ev.preventDefault(); highlightSuggest(_activeIdx + 1); }}
        else if (ev.key === 'ArrowUp') {{ ev.preventDefault(); highlightSuggest(_activeIdx <= 0 ? _suggestHits.length - 1 : _activeIdx - 1); }}
        else if (ev.key === 'Enter' && _activeIdx >= 0) {{ ev.preventDefault(); pickSuggest(_activeIdx); }}
        else if (ev.key === 'Escape') {{ ev.stopPropagation(); closeSuggest(); }}
      }});
    }}
    function cancelAi() {{
      _aiSeq++;
      if (_aiCtrl) _aiCtrl.abort();
      _aiCtrl = null;
      if (aiFindBtn) aiFindBtn.disabled = false;
      if (aiCancelBtn) aiCancelBtn.hidden = true;
      if (aiMsgEl) aiMsgEl.textContent = '';
    }}
    if (aiCancelBtn) aiCancelBtn.addEventListener('click', cancelAi);
    if (aiFindBtn) {{
      aiFindBtn.addEventListener('click', async () => {{
        cancelAi();
        const query = (titleEl && titleEl.value || '').trim();
        const kind = (typeEl && typeEl.value) || '';
        if (query.length < 2) {{ if (aiMsgEl) aiMsgEl.textContent = 'Enter at least 2 characters.'; return; }}
        const seq = _aiSeq, ctrl = new AbortController();
        _aiCtrl = ctrl;
        aiFindBtn.disabled = true;
        if (aiCancelBtn) aiCancelBtn.hidden = false;
        if (aiMsgEl) aiMsgEl.textContent = 'Finding similar titles…';
        try {{
          const cat = await ensureCatalog();
          const r = await fetch('/api/catalog/suggestions', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify({{ query, content_type: kind }}),
            signal: ctrl.signal,
          }});
          if (!r.ok) throw new Error('unavailable');
          const data = await r.json();
          if (seq !== _aiSeq) return;
          if (data.available === false) {{
            if (aiMsgEl) aiMsgEl.textContent = data.reason === 'scope_unverified'
              ? 'Use normal search for a specific season or edition.'
              : 'Local AI unavailable. Normal title search still works.';
            return;
          }}
          const q = norm(query);
          const hits = cat.filter(c => norm([c.display_title, c.series_key, c.aliases].join(' ')).includes(q));
          const seen = new Set(hits.map(h => h.series_key));
          let added = 0;
          for (const row of data.suggestions || []) {{
            const c = cat.find(x => x.series_key === row.series_key && x.content_type === kind);
            if (c && !seen.has(c.series_key)) {{ hits.push({{ ...c, _ai: true }}); seen.add(c.series_key); added++; }}
          }}
          paintSuggest(hits);
          if (aiMsgEl) aiMsgEl.textContent = added ? `${{added}} similar title(s) added.` : 'No additional close matches.';
        }} catch (e) {{
          if (seq === _aiSeq && aiMsgEl) aiMsgEl.textContent = 'Lookup unavailable. Normal title search still works.';
        }} finally {{
          if (seq === _aiSeq) {{ _aiCtrl = null; aiFindBtn.disabled = false; if (aiCancelBtn) aiCancelBtn.hidden = true; }}
        }}
      }});
    }}
    let _qlReturnFocus = null;
    const qlErrEl = document.getElementById('fab-ql-err');
    function setQlError(msg) {{
      if (!qlErrEl) return;
      qlErrEl.textContent = msg || '';
      qlErrEl.hidden = !msg;
      if (msg && typeof qlErrEl.scrollIntoView === 'function') {{
        qlErrEl.scrollIntoView({{ block: 'nearest', behavior: 'auto' }});
      }}
    }}
    form.addEventListener('input', () => setQlError(''));
    if (tsNowBtn) tsNowBtn.addEventListener('click', () => {{
      if (tsEl) tsEl.value = '';
    }});
    const tabManualBtn = document.getElementById('fab-ql-tab-manual');
    const tabYtBtn = document.getElementById('fab-ql-tab-yt');
    const ytForm = document.getElementById('fab-ql-yt-form');
    const ytUrlEl = document.getElementById('fab-ql-yt-url');
    const ytMinEl = document.getElementById('fab-ql-yt-minutes');
    const ytNotesEl = document.getElementById('fab-ql-yt-notes');
    const ytUseTsEl = document.getElementById('fab-ql-yt-use-ts');
    const ytRewatchEl = document.getElementById('fab-ql-yt-rewatch');
    const ytInfoEl = document.getElementById('fab-ql-yt-info');
    const ytErrEl = document.getElementById('fab-ql-yt-err');
    const ytSubBtn = document.getElementById('fab-ql-yt-submit');
    const ytQueueBtn = document.getElementById('fab-ql-yt-queue');
    const ytLocalBtn = document.getElementById('fab-ql-yt-local');
    const ytSnippetEl = document.getElementById('fab-ql-yt-snippet');
    const ytCopyBtn = document.getElementById('fab-ql-yt-copy');

    function setYtInfo(msg) {{
      if (!ytInfoEl) return;
      ytInfoEl.textContent = msg || '';
      ytInfoEl.hidden = !msg;
    }}
    function setYtError(msg) {{
      if (!ytErrEl) return;
      ytErrEl.textContent = msg || '';
      ytErrEl.hidden = !msg;
      if (msg && typeof ytErrEl.scrollIntoView === 'function') {{
        ytErrEl.scrollIntoView({{ block: 'nearest', behavior: 'auto' }});
      }}
    }}
    function ytBuildSnippet() {{
      const origin = (window.location && window.location.origin && window.location.origin !== 'null')
        ? window.location.origin
        : '';
      return [
        'POST ' + origin + '/api/webhooks/youtube-url',
        'Header: X-Webhook-Secret: <YOUR_WEBHOOK_SECRET>',
        'Header: Content-Type: application/json',
        'Body: {{"url": "<Shared Text>"}}',
      ].join('\\n');
    }}
    function refreshYtSnippet() {{
      if (ytSnippetEl) ytSnippetEl.textContent = ytBuildSnippet();
    }}
    function setQlTab(tab, opts) {{
      opts = opts || {{}};
      const isYt = tab === 'youtube' && Boolean(ytForm);
      form.hidden = isYt;
      if (ytForm) ytForm.hidden = !isYt;
      if (tabManualBtn) {{
        tabManualBtn.classList.toggle('is-active', !isYt);
        tabManualBtn.setAttribute('aria-selected', !isYt ? 'true' : 'false');
      }}
      if (tabYtBtn) {{
        tabYtBtn.classList.toggle('is-active', isYt);
        tabYtBtn.setAttribute('aria-selected', isYt ? 'true' : 'false');
      }}
      if (isYt) {{
        setQlError('');
        refreshYtSnippet();
        if (opts.focus !== false && ytUrlEl) setTimeout(() => ytUrlEl.focus(), 30);
      }} else {{
        setYtError('');
        if (opts.focus !== false && titleEl) setTimeout(() => titleEl.focus(), 30);
      }}
    }}
    if (tabManualBtn) tabManualBtn.addEventListener('click', () => setQlTab('manual'));
    if (tabYtBtn) tabYtBtn.addEventListener('click', () => setQlTab('youtube'));
    if (ytForm) ytForm.addEventListener('input', () => setYtError(''));
    if (ytCopyBtn) ytCopyBtn.addEventListener('click', async () => {{
      const text = ytBuildSnippet();
      let copied = false;
      try {{
        if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {{
          await navigator.clipboard.writeText(text);
          copied = true;
        }}
      }} catch (e) {{}}
      if (!copied) {{
        try {{
          const ta = document.createElement('textarea');
          ta.value = text;
          ta.style.position = 'fixed';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.select();
          copied = document.execCommand('copy');
          document.body.removeChild(ta);
        }} catch (e) {{}}
      }}
      const prev = ytCopyBtn.textContent;
      ytCopyBtn.textContent = copied ? 'Copied!' : 'Select & copy above';
      setTimeout(() => {{ ytCopyBtn.textContent = prev || 'Copy snippet'; }}, 1800);
    }});
    async function ytSubmit(mode) {{
      const tadokuMode = (mode === 'auto' || mode === 'never') ? mode : 'pending';
      setYtError('');
      const rawUrl = (ytUrlEl && ytUrlEl.value || '').trim();
      if (!rawUrl) {{
        setYtError('Paste a YouTube URL or Share text');
        ytUrlEl?.focus();
        return;
      }}
      const body = {{ url: rawUrl, mode: tadokuMode }};
      const rawMin = (ytMinEl && ytMinEl.value || '').trim();
      if (rawMin !== '') {{
        const pm = Number(rawMin);
        if (!(pm > 0)) {{
          setYtError('Minutes override must be > 0');
          ytMinEl?.focus();
          return;
        }}
        body.partial_minutes = pm;
      }}
      if (ytUseTsEl && ytUseTsEl.checked) body.use_timestamp_as_partial = true;
      if (ytRewatchEl && ytRewatchEl.checked) body.allow_rewatch = true;
      const ytNotes = (ytNotesEl && ytNotesEl.value || '').trim();
      if (ytNotes) body.notes = ytNotes;
      if (ytSubBtn) ytSubBtn.disabled = true;
      if (ytQueueBtn) ytQueueBtn.disabled = true;
      if (ytLocalBtn) ytLocalBtn.disabled = true;
      try {{
        const r = await fetch('/api/quick-log/youtube-url', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(body),
        }});
        let j = null; try {{ j = await r.json(); }} catch (e) {{}}
        if (r.status === 422) {{
          const errCode = (j && (j.error || (j.detail && j.detail.error))) || '';
          if (errCode === 'duration_unavailable') {{
            const rTitle = (j && j.title) || (j && j.detail && j.detail.title) || '';
            const rChan = (j && j.channel_title) || (j && j.detail && j.detail.channel_title) || '';
            const label = rTitle ? (rChan ? (rTitle + ' — ' + rChan) : rTitle) : (j && j.video_id ? ('Video ' + j.video_id) : 'Video detected');
            setYtInfo('Resolved: ' + label);
            setYtError((j && j.message) || 'Could not detect video length — enter minutes to log');
            if (ytMinEl) {{ ytMinEl.focus(); ytMinEl.select(); }}
            return;
          }}
          const msg = (j && (j.message || (typeof j.detail === 'string' ? j.detail : ''))) || 'Could not parse YouTube URL';
          setYtError(msg);
          return;
        }}
        if (!r.ok) {{
          const msg = (j && (j.message || (typeof j.detail === 'string' ? j.detail : ''))) || ('YouTube log failed (HTTP ' + r.status + ')');
          setYtError(msg);
          return;
        }}
        if (j && j.accepted === false) {{
          setYtError(j.message || 'Already logged');
          if (j.reason === 'duplicate') {{
            setYtInfo('Already logged. Check "Allow rewatch today" to log a rewatch.');
          }}
          return;
        }}
        if (ytUrlEl) ytUrlEl.value = '';
        if (ytMinEl) ytMinEl.value = '';
        if (ytNotesEl) ytNotesEl.value = '';
        if (ytUseTsEl) ytUseTsEl.checked = false;
        if (ytRewatchEl) ytRewatchEl.checked = false;
        setYtInfo('');
        setYtError('');
        dlg.close();
        const toastMsg = (j && j.message) || ('Logged #' + ((j && j.log_id) || ''));
        window.showAppToast(toastMsg, {{ logId: j && j.log_id }});
        if (typeof loadQueue === 'function') loadQueue();
        if (typeof loadRecentLogs === 'function') loadRecentLogs();
        if (typeof refreshMetrics === 'function') refreshMetrics();
        if (typeof refreshDashboardSummary === 'function') refreshDashboardSummary();
        if (typeof refreshImmersionVisuals === 'function') refreshImmersionVisuals(true);
        if (typeof loadLogs === 'function') loadLogs();
      }} catch (e) {{
        setYtError('YouTube log failed (network)');
      }} finally {{
        if (ytSubBtn) ytSubBtn.disabled = false;
        if (ytQueueBtn) ytQueueBtn.disabled = false;
        if (ytLocalBtn) ytLocalBtn.disabled = false;
      }}
    }}
    if (ytForm) ytForm.addEventListener('submit', (ev) => {{ ev.preventDefault(); ytSubmit('auto'); }});
    if (ytQueueBtn) ytQueueBtn.addEventListener('click', () => ytSubmit('pending'));
    if (ytLocalBtn) ytLocalBtn.addEventListener('click', () => ytSubmit('never'));

    window.openQuickLog = function(prefill) {{
      prefill = (prefill && typeof prefill === 'object' && !(prefill instanceof Event)) ? prefill : {{}};
      _qlReturnFocus = document.activeElement;
      _openedFromStopwatch = Boolean(prefill.fromStopwatch);
      setQlError('');
      setYtError('');
      setYtInfo('');
      closePresetSaveRow();
      const startTab = (prefill.tab === 'youtube' || prefill.youtubeUrl) ? 'youtube' : 'manual';
      if (prefill.youtubeUrl && ytUrlEl) {{
        ytUrlEl.value = String(prefill.youtubeUrl);
      }}
      if (prefill.content_type && typeEl && TYPE_META[prefill.content_type]) {{
        typeEl.value = prefill.content_type;
      }}
      syncTypeFields({{ keepUnit: Boolean(prefill.unit), keepActivity: Boolean(prefill.activity) }});
      if (prefill.unit && unitEl && UNIT_META[prefill.unit]) {{
        unitEl.value = prefill.unit;
      }}
      if (prefill.activity && activityEl && VALID_ACTIVITIES.has(prefill.activity)) {{
        activityEl.value = prefill.activity;
      }}
      syncAmountLabel();
      if (prefill.amount != null && amountEl) {{
        amountEl.value = String(prefill.amount);
      }}
      if (prefill.title != null && titleEl) {{
        titleEl.value = String(prefill.title);
      }}
      if (prefill.language) {{
        setLanguageValue(prefill.language);
      }}
      if (prefill.fromStopwatch && hintEl) {{
        hintEl.textContent = `Pre-filled ${{prefill.amount}} min from stopwatch`;
      }}
      closeSuggest();
      loadPresets(false);
      setQlTab(startTab, {{ focus: false }});
      if (typeof dlg.showModal === 'function') dlg.showModal();
      else dlg.setAttribute('open', '');
      if (startTab === 'youtube' && ytUrlEl) setTimeout(() => ytUrlEl.focus(), 40);
      else if (titleEl) setTimeout(() => titleEl.focus(), 40);
    }};
    if (fab) fab.addEventListener('click', () => window.openQuickLog());
    if (railBtn) railBtn.addEventListener('click', () => window.openQuickLog());
    if (typeEl) typeEl.addEventListener('change', () => syncTypeFields());
    if (unitEl) unitEl.addEventListener('change', syncAmountLabel);
    const closeBtn = document.getElementById('fab-ql-close');
    if (closeBtn) closeBtn.addEventListener('click', () => dlg.close());
    dlg.addEventListener('close', () => {{
      cancelAi();
      closeSuggest();
      closePresetSaveRow();
      setQlError('');
      setYtError('');
      setYtInfo('');
      _openedFromStopwatch = false;
      if (_qlReturnFocus && typeof _qlReturnFocus.focus === 'function' && _qlReturnFocus.isConnected) {{
        _qlReturnFocus.focus();
      }}
      _qlReturnFocus = null;
    }});
    dlg.addEventListener('click', (ev) => {{ if (ev.target === dlg) dlg.close(); }});

    /* Global keyboard shortcut: Shift+L opens Quick Log outside form inputs */
    document.addEventListener('keydown', (ev) => {{
      if (!ev.shiftKey || ev.ctrlKey || ev.metaKey || ev.altKey) return;
      if (ev.key !== 'L' && ev.key !== 'l' && ev.code !== 'KeyL') return;
      const t = ev.target;
      const tag = t && t.tagName ? t.tagName.toUpperCase() : '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (t && (t.isContentEditable || (typeof t.closest === 'function' && t.closest('[contenteditable]')))) return;
      if (dlg.open) return;
      ev.preventDefault();
      window.openQuickLog();
    }});

    async function fabSubmit(mode) {{
      const tadokuMode = (mode === 'auto' || mode === 'never') ? mode : 'pending';
      const andApprove = tadokuMode === 'auto';
      setQlError('');
      const title = (titleEl && titleEl.value || '').trim();
      const amount = Number(amountEl && amountEl.value);
      if (!title) {{ setQlError('Title required'); titleEl?.focus(); return; }}
      if (!(amount > 0)) {{ setQlError('Amount must be > 0'); amountEl?.focus(); return; }}
      const ct = (typeEl && typeEl.value) || 'anime';
      const meta = TYPE_META[ct] || TYPE_META.anime;
      const chosenUnit = (unitEl && unitEl.value) || meta.unit || 'minutes';
      const chosenActivity = (activityEl && activityEl.value) || meta.activity || 'listening';
      const chosenLang = (langEl && langEl.value) || 'ja';
      const body = {{
        content_type: ct,
        title,
        amount,
        unit: chosenUnit,
        activity: chosenActivity,
        language: chosenLang,
        source: 'manual',
        tadoku_mode: tadokuMode,
      }};
      const rawTs = (tsEl && tsEl.value || '').trim();
      if (rawTs) {{
        const utcIso = localDatetimeToUtcIso(rawTs);
        if (!utcIso) {{ setQlError('Invalid date/time'); tsEl?.focus(); return; }}
        body.timestamp = utcIso;
      }}
      const sk = (seriesEl && seriesEl.value || '').trim();
      if (sk) body.series_key = sk;
      const notes = (notesEl && notesEl.value || '').trim();
      if (notes) body.notes = notes;
      if (meta.pos === 'se') {{
        const sv = seasonEl && seasonEl.value !== '' ? Number(seasonEl.value) : null;
        const ev = epEl && epEl.value !== '' ? Number(epEl.value) : null;
        if (sv != null && !Number.isNaN(sv)) body.season = sv;
        if (ev != null && !Number.isNaN(ev)) body.episode = ev;
      }} else if (meta.pos === 'vol') {{
        const ev = epEl && epEl.value !== '' ? Number(epEl.value) : null;
        if (ev != null && !Number.isNaN(ev)) body.episode = ev;
      }}
      const subBtn = document.getElementById('fab-ql-submit');
      const qBtn = document.getElementById('fab-ql-queue');
      const locBtn = document.getElementById('fab-ql-local');
      if (subBtn) subBtn.disabled = true;
      if (qBtn) qBtn.disabled = true;
      if (locBtn) locBtn.disabled = true;
      try {{
        const r = await fetch('/api/logs', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(body),
        }});
        let j = null; try {{ j = await r.json(); }} catch (e) {{}}
        if (!r.ok) {{
          setQlError((j && j.detail) ? String(j.detail) : 'Log failed');
          return;
        }}
        let toastLabel = (
          tadokuMode === 'auto' ? 'Submitted #'
          : tadokuMode === 'never' ? 'Saved locally #'
          : 'Queued #'
        ) + j.id + ' · ' + title;
        if (andApprove && j.id) {{
          const ar = await fetch('/api/logs/' + j.id + '/approve', {{ method: 'POST' }});
          if (!ar.ok) {{
            let aj = null; try {{ aj = await ar.json(); }} catch (e) {{}}
            toastLabel = 'Logged #' + j.id + ', but submit failed: ' + ((aj && aj.detail) ? String(aj.detail) : ('HTTP ' + ar.status));
          }}
        }}
        if (_openedFromStopwatch) {{
          swDoReset();
          _openedFromStopwatch = false;
        }}
        if (titleEl) titleEl.value = '';
        if (amountEl) amountEl.value = '';
        if (seasonEl) seasonEl.value = '';
        if (epEl) epEl.value = '';
        if (notesEl) notesEl.value = '';
        if (seriesEl) seriesEl.value = '';
        if (tsEl) tsEl.value = '';
        if (hintEl) hintEl.textContent = '';
        _selectedKey = '';
        dlg.close();
        window.showAppToast(toastLabel, {{ logId: j.id }});
        if (typeof loadQueue === 'function') loadQueue();
        if (typeof loadRecentLogs === 'function') loadRecentLogs();
        if (typeof refreshMetrics === 'function') refreshMetrics();
        if (typeof refreshDashboardSummary === 'function') refreshDashboardSummary();
        if (typeof refreshImmersionVisuals === 'function') refreshImmersionVisuals(true);
        if (typeof loadLogs === 'function') loadLogs();
      }} catch (e) {{
        setQlError('Log failed (network)');
      }} finally {{
        if (subBtn) subBtn.disabled = false;
        if (qBtn) qBtn.disabled = false;
        if (locBtn) locBtn.disabled = false;
      }}
    }}
    form.addEventListener('submit', (ev) => {{ ev.preventDefault(); fabSubmit('auto'); }});
    const qOnly = document.getElementById('fab-ql-queue');
    if (qOnly) qOnly.addEventListener('click', () => fabSubmit('pending'));
    const locOnly = document.getElementById('fab-ql-local');
    if (locOnly) locOnly.addEventListener('click', () => fabSubmit('never'));
  }}
}})();
</script>
"""
