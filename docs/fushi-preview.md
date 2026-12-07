# Fushi: G1 activity preview / provisional G2 identity linking

This first stage is **stateless and preview-only**. It does not import production
logs or change database state, settings, credentials, Mokuro progress, Fushi,
Sheets, Tadoku, or Anki. No polling, reverse writes, or always-on iOS host.
Bookmarks / resume positions (G4) and cross-source reconciliation are deferred.

## Use on iPad or Windows

1. Use the tracker's existing authenticated connection. Open `/fushi-preview`.
   Existing global UI credentials remain authoritative when configured; otherwise
   locally enrolled [Fushi-only credentials](fushi-access.md) are required.
   Both page and API fail closed with 503 if neither is configured. This feature
   does not enroll credentials or weaken any existing endpoint. Use HTTPS or a
   trusted encrypted transport; Basic Auth is not encryption.
2. Obtain a private copy of a supported aggregate snapshot through an independently
   accessible backend or a verified export path, then select it. Current upstream
   Google Drive sync uses hidden `appDataFolder`: it is **not** an ordinary Drive
   folder that can simply be downloaded through iPad Files. A standalone aggregate
   export button on the installed iPad build has not been verified. Do not switch
   providers or extract app databases just to obtain a sample.
   The picker accepts `.fushiaggregate` and `.json`; **contents must be decoded
   version-1 aggregate JSON**. ZIP/full backups, encrypted, compressed, wrapped,
   and database files are unsupported. No cloud credentials are requested or retained.
3. Select multiple device exports if needed. Optional baseline files are prior
   aggregate exports you retained yourself, not a server-maintained watermark.
4. Preview and inspect the summary and segments. Results disappear on refresh;
   no browser local storage is used. Treat uploaded exports/results as private.
5. Optionally supply explicit links, then preview again:

   ```json
   [{"profileName":"","mediaKind":"book","mediaKey":"exact-fushi-media-key","mokuroVolumeId":"exact-mokuro-volume-uuid"}]
   ```

   Copy the Fushi identity from preview results and the exact Mokuro volume UUID
   from Mokuro volume data (the key consumed by `app/ingest/mokuro.py`). No title
   fuzzy matching, profile fallback, target-ID existence checks, or saved mappings
   occur. A linked identity is only a user assertion for this preview. Different
   Fushi identities can link to the same volume without merging their activity.

## API and safety limits

`POST /api/fushi/preview`, configured global UI or Fushi-only Basic Auth,
`Content-Type: application/json`:

```json
{
  "snapshots": [{"version":1,"studySegments":[],"studySegmentTombstones":[]}],
  "baselineSnapshots": [],
  "mappings": []
}
```

The UI reads selected files locally and sends this JSON envelope. Maximum 4 MiB
request body (stream-checked, not just Content-Length), eight aggregate objects
**combined** across current and baseline, 10,000 total segment/tombstone rows,
1,000 mapping rows, 1,024 characters per recognized string. Integers must be
nonnegative JSON safe integers, not booleans, numeric strings, or floats. Dates
must be real `YYYY-MM-DD` dates, hours 0–23, and end must not precede start.
Optional string fields default to empty, including legacy `profileName`.
Malformed known rows fail the whole preview with 422 instead of silently losing
history. Unsupported versions, non-finite constants, invalid Unicode strings, and
equal-`updatedAt` conflicting segment rows are rejected. Direct API envelopes also
reject duplicate JSON keys; the browser decodes files with `JSON.parse` first,
which collapses duplicate keys in the original file. Other aggregate families
are ignored and never converted into segments. Responses/pages use `no-store`.
The UI renders result data with `textContent`, not HTML.

## Semantics / what the totals do NOT mean

- Segment identity is Fushi `uid`, not `(source, source_ref)` or title. Replays
  within the uploaded set collapse. Same UID takes the greatest `updatedAt`.
  Equal timestamp, unequal facts is a blocking conflict (safer than choosing
  arbitrarily). Device identity is metadata, not an extra deduplication key.
- Baseline facts are unioned with current facts. Missing rows do **not** imply
  deletion. Tombstones are max-`deletedAt` per exact tuple
  `(profileName, mediaKind, mediaKey)`. A segment is suppressed only when
  `startAt < deletedAt`; equality survives, even if `updatedAt` is later. Blank
  profiles stay blank; no active-profile guessing. Tombstones remain visible.
- Status is `new`, `updated`, or `unchanged` relative to supplied baseline UIDs;
  removed baseline UIDs are listed separately. **New does not mean newly read**.
  First preview is historical observation, not an instruction to dump history
  into daily logs. `historyCaution` is always true and `baselineProvided` explicit.
- All active segments contribute to summary totals, including unchanged baseline
  history and non-manga media. Pages, characters, and duration milliseconds stay
  separate. No pages/characters conversion, scoring, timezone reconstruction,
  bookmark derivation, or duration-versus-wall-clock inference. Game rows are raw
  inspection only; current Fushi synchronization excludes device-local game
  segments and tombstones, so preview totals are not an exact sync projection.
- Imported/legacy history cannot be reliably identified from this wire schema.
  Legacy reading tables are ignored and their presence flagged. Repeated history
  represented under different UIDs is not deduplicated by this stage.
- Mapping one Fushi media identity to a Mokuro UUID does **not** reconcile
  activities, page intervals, rereads, shared reading sessions, or overlapping
  logs. `crossSourceReconciled` is always false. Never sum this preview with
  existing Mokuro totals as though they were disjoint.

## Upstream references checked

Implementation was checked against upstream `main` during this implementation:

- [aggregate_snapshot.dart](https://github.com/hajisensai/Fushi/blob/main/packages/fushi_engine/lib/sync/aggregate_snapshot.dart):
  wire version 1, additive `studySegments` / `studySegmentTombstones`, segment
  fields, optional `profileName`, and media-scoped tombstones.
- [aggregate_merge_service.dart](https://github.com/hajisensai/Fushi/blob/main/packages/fushi_engine/lib/sync/aggregate_merge_service.dart):
  `mergeStudySegments`, `mergeStudyTombstones`, `arbitrateStudySegments`.
- [aggregate_sync_service.dart](https://github.com/hajisensai/Fushi/blob/main/packages/fushi_engine/lib/sync/aggregate_sync_service.dart):
  filtering and apply order. The older snapshot field comment mentions
  `updatedAt` deletion comparison; **current merge/apply code uses `startAt`**.

This implementation is intentionally stricter than upstream's tolerant JSON
coercion. It does not claim every Fushi export variant is supported.

## Tests / next stage

Run `python -m pytest -q tests/test_fushi_preview.py` in the project environment.
Tests cover replay, LWW, scoped tombstones/boundary, baseline retention/removal,
explicit links, validation limits, authenticated routes, and stateless replay.

Next: validate synthetic and user-reviewed decoded iPad/Windows exports; decide
whether to persist an isolated preview ledger and validated volume links with
explicit baseline acceptance/history exclusion. Before any production ingestion,
design cross-source ownership/reconciliation and correction/tombstone policy for
already-exported logs. G4 bookmarks remain a separate project. No Anki behavior
changes are included.
