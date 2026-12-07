# Fushi G1: persistent observation staging (no credit)

This extends the stateless [Fushi preview](fushi-preview.md) with an **isolated
persistent ledger**, not a production reading importer. iPad is primary; Windows
is an optional file source. Anki behavior is unchanged; Anki data is not imported.
Hoshi is excluded. No `LogEntry`, Sheets, Tadoku, Mokuro progress, Fushi state,
settings, credentials, or automatic credits are written. No polling, cloud login,
reverse writes, title mapping, or general sync protocol is introduced.

## iPad workflow

1. Open `/fushi-staging` over the existing authenticated HTTPS/private connection.
   Existing global UI Basic Auth remains authoritative when configured; otherwise
   [locally enrolled Fushi-only credentials](fushi-access.md) protect every staging
   route. With neither configured they fail closed with **503**, just like preview.
   This feature does not enroll or weaken authentication. Basic Auth is not
   encryption. Use the private local enrollment procedure separately.
2. Obtain a private copy of decoded **version-1 aggregate JSON** through a verified
   export or independently accessible sync backend, then select it. Current upstream
   Google Drive sync uses hidden `appDataFolder`, not an ordinary folder in iPad
   Files; a standalone iPad aggregate export path remains unverified. Do not change
   providers or extract databases just to obtain a sample.
   `.fushiaggregate` and `.json` names are accepted; encrypted/compressed exports,
   wrappers, full backups, and Fushi databases are not supported. Windows uses the
   same file picker. Select iPad/Windows/manual provenance (an assertion, not
   verified export metadata). Several initial device exports can be staged.
3. Review the observation inbox. Uploading persists only recognized segment facts
   and scoped deletion facts. Unrelated snapshot families are never retained.
4. **Explicitly confirm the initial baseline** only after reviewing all initial
   device history. The checkbox/button excludes every currently staged UID,
   including suppressed rows, as baseline history. The reviewed ledger revision
   must still match; a concurrent change requires refreshing and reviewing again.
   No baseline confirmation is possible with zero segments. Confirmation is
   one-time; there is deliberately no web reset/rebaseline/delete-all action.
5. Later exports merge into this ledger, not the formal tracker inbox. Replays
   have no effect. Refresh or use pagination to inspect facts and cautions.

Browser state is memory-only: no localStorage, IndexedDB, or retained source
files. The server stores normalized facts, not original uploaded files. Treat
this database and responses as private even though unrelated Anki/favorites data
is discarded. The existing general `/inbox` is unchanged.

## Baseline and observation classification

Each segment retains `baseline` membership independently from its latest facts:

- `awaiting_baseline`: staged before initial confirmation, never eligible for
  automatic credit. Further initial uploads remain in this class.
- `baseline`: explicitly excluded initial history. Later LWW corrections do **not**
  turn it into pending activity or create a credit delta.
- `history_review`: a newly observed UID after confirmation whose `startAt` is at
  or before the server confirmation time (UTC milliseconds). This includes old
  history exported late and may also include legitimate recent reading. It is
  not inferred to be new reading.
- `pending_review`: a newly observed UID with `startAt` after confirmation. This
  means only a time-based observation candidate. **It does not establish new
  reading, source ownership, or credit eligibility.** Clock skew, imported history,
  device mistakes, and duplicate sessions under different UIDs remain possible.

Every result retains `historyCaution: true` and
`crossSourceReconciled: false`. Import origin/history cannot be established from
this wire format. `suppressed` is an independent flag, not a destructive delete;
summary classification counts include suppressed rows, with a separate suppressed
count. There are intentionally no credited totals or combined page/character
scores. G1 must never be summed with existing Mokuro activity as disjoint credit.

## Persistence and merge rules

Three additive, isolated SQLAlchemy tables are created by the existing
`Base.metadata.create_all()` startup path; no existing table columns change:

| Table | Key | Stored information |
|---|---|---|
| `fushi_stage_state` | singleton `id=1` | monotonic semantic revision, explicit baseline confirmation UTC timestamp, sticky legacy-reading-presence caution |
| `fushi_stage_segments` | exact Fushi `uid` | normalized recognized facts JSON, baseline flag, first observation and latest accepted facts observation timestamps, first/latest accepted upload-origin assertions |
| `fushi_stage_tombstones` | exact `(profile_name, media_kind, media_key)` | greatest `deleted_at` (64-bit), its observation timestamp and origin assertion |

The recognized segment fields are `uid`, `deviceId`, `profileName`, `mediaKind`,
`mediaKey`, `format`, `title`, `dateKey`, `startAt`, `endAt`, `hour`, `durationMs`,
`chars`, `pages`, `updatedAt`. Optional text defaults to empty as in preview.
The original Fushi `deviceId` is source metadata, not a deduplication namespace.
API rows additionally mark `source: "fushi"`. Observation times are server UTC
(SQLite may serialize these without an explicit timezone suffix).

- UID is global within this single-user ledger. Greatest `updatedAt` wins across
  exports and persistent state. Older rows cannot roll state back. Equal timestamp
  with unequal recognized facts is **409 conflict** against storage (422 within a
  conflicting uploaded batch); the entire import rolls back. Resolve the export
  conflict, do not arbitrarily bump timestamps to manufacture an answer.
- Missing rows are not deletions. Tombstones merge by maximum `deletedAt` per
  exact scope; blank profile is not matched to any other profile. Suppression is
  exactly `segment.startAt < scope.deletedAt`; equality survives. A later
  `updatedAt` alone cannot override suppression. A correction to the segment's
  scope/start can change suppression. Suppressed facts and deletion scopes remain
  stored so old exports cannot resurrect deleted activity accidentally.
- Exact/stale replays do not change facts provenance, revision, or observation
  times. Provenance describes first observation and the latest **accepted facts**,
  not every upload attempt. No full revision audit or original-file archive is
  retained. Recognized fact changes, increased tombstones, newly observed legacy
  presence, and initial baseline confirmation advance the revision.
- Mutations use a SQLite `BEGIN IMMEDIATE` transaction to serialize first use,
  LWW reads/writes, and baseline confirmation. Status uses an explicit fresh read
  transaction for a consistent state/segments/tombstones snapshot. SQLite is the
  supported deployment database; do not assume cross-database first-use locking.

## API and mutation security

All routes use configured global UI or Fushi-only Basic Auth and fail closed
without either configuration.
Responses are `Cache-Control: no-store`. Page framing is denied. Cross-origin
requests, including status token reads, are rejected; cross-site/same-site
`Sec-Fetch-Site` values other than `same-origin`/`none` are rejected. A reverse
proxy must preserve the external Host and scheme; mismatched origins fail closed.
Do not loosen origin checks to work around proxy configuration.

- `GET /fushi-staging`: iPad page.
- `GET /api/fushi/staging?offset=0&limit=100`: status, summary, paginated normalized
  segments and separately paginated tombstones using the same offset/limit, and
  `csrfToken`. Sets an HttpOnly, SameSite=Strict, path-scoped CSRF cookie (Secure
  on HTTPS). Each list is ordered by its exact key. Maximum limit 200, offset
  50,000. The page's next/previous controls page both lists, even when one ends
  sooner.
- `POST /api/fushi/staging/import`:
  ```json
  {"source":"ipad","snapshots":[{"version":1,"studySegments":[],"studySegmentTombstones":[]}]}
  ```
- `POST /api/fushi/staging/confirm-baseline`:
  ```json
  {"revision":1,"confirmation":"Exclude all staged history from credit"}
  ```
  A stale revision returns 409. Repeating confirmation at the current revision
  is harmless and does not rebaseline later segments.

Both POSTs require `Content-Type: application/json`, the status cookie, and
`X-Fushi-CSRF` equal to the token returned by a same-origin authenticated status
request. API clients must retain the cookie; no bypass flag exists. Origin, if
sent, must exactly match the request scheme/host/port. JSON bodies are streamed
with a **4 MiB cap**, not trusted Content-Length. Duplicate object keys,
non-finite numbers, excessive nesting, invalid types, bad known facts and
unsupported versions fail the whole request. Do not send baselineSnapshots,
identity mappings, or other envelope fields; these belong to preview, not staging.

Limits reuse preview validation: 8 snapshots, 10,000 segment/tombstone rows per
request, 1,024 characters per recognized string, nonnegative safe JSON integers,
real ISO dates, hour 0–23, non-reversed start/end. Total persistent capacity is
**50,000 combined UIDs and tombstone scopes**. Capacity failure returns 422 and
rolls back; no deduplication/deletion facts are silently evicted. This is bounded
manual import, not a large-history archival service. Unknown snapshot fields and
legacy statistic families are ignored; only a boolean legacy-presence caution
is retained. Game rows are raw inspection only, subject to upstream device-local
sync limitations described in the preview documentation.

## Focused verification / next step

Run `python -m pytest -q tests/test_fushi_staging.py` in an installed project test
environment. Tests use temp SQLite DBs; API fixtures disable scheduler before
importing main and patch main's already-bound scheduler names. Coverage includes
explicit/stale baseline, baseline correction exclusion, replay/LWW, tombstone
scope/boundary/reactivation, conflict atomicity, recognized-facts-only retention,
provenance, ancient-history classification, capacity and validation, concurrent
first-use LWW, explicit read snapshots/pagination, authentication fail-closed,
CSRF/origin, size/JSON limits, and zero
formal logs. No full suite or live service test is needed for this stage.

The separate **pure G2 reconciliation planner** is implemented in
`app/ingest/fushi_reconcile.py` with isolated tests, but not wired to staging.
See [reconciliation boundaries](fushi-mokuro-reconciliation.md). Next is reviewed
synthetic and user-controlled decoded exports. G2 must address exact ownership,
identity mappings, overlapping Mokuro activity, imported history, corrections and
tombstones before any production log-writing design. G1 has no bridge that invokes
that planner automatically and no Anki action.

## Rollback

Removing the router imports/registration and new modules disables this feature;
existing reading/log/export flows need no compensation because staging never
writes them. The three additive tables can remain inert after code rollback.
Before any deliberate operator-only table removal, back up the database: dropping
these tables loses baseline exclusions, UID replay protection and tombstones.
Re-enabling after a destructive reset requires a fresh, explicitly reviewed
baseline; otherwise historical data could be presented as newly observed. Do not
remove the tables or run migrations against the live database as part of code
review/testing. No runtime deployment or credential change is included here.
