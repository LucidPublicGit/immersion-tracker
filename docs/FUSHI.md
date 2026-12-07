# Shared Fushi / Mokuro manga tracking

The optional `fushi` poller owns mapped manga in both readers. Unmapped Mokuro
volumes keep the existing importer. Fushi video, audio, Hoshi books, and other
integrations are excluded. Existing Fushi preview/staging remains independent
and does not create credits. No new HTTP mutation endpoint is introduced.

## Runtime configuration

Use `fushi` in `config/settings.yaml`; see the disabled example. Provision a
private `0600` token file and UUID mapping file in the existing config mount.
Never commit either. The mapping is an object keyed by original Mokuro volume
UUID, with `bookKey`, `pages`, `series`, and `volume` for each identical prepared
edition. Duplicate book keys are rejected. This is not fuzzy title matching.
Keep the NAS server certificate SHA256 pinned. HTTP CONNECT through the existing
Tailscale proxy is supported; the certificate is checked before the credential
is read or transmitted. The configured Fushi admin credential is sensitive.

The existing Google credential needs access to the two explicitly configured
Mokuro files. Enable `sync_to_mokuro` only after granting write access to those
files. No library archives, profiles, favorites, or reading-time counters are
written. Each JSON update re-reads and merges the current contents, using the
Drive v2 revision ETag and conditional media PUT. A stale ETag produces 412 and
forces a new merge; missing/weak tags or repeated conflicts stop the write.
The conditional upload path was also verified against a disposable recovery copy.

## Accounting and sync behavior

First successful observation baselines every mapped volume and existing session;
it creates no logs. Later forward bookmark advances create one pending manga
page log with the originating reader, a stable transition ID, UUID, read pass,
and range in the notes. This follows the existing bookmark-based Mokuro page
policy: **a bookmark advance is a pending page claim, not proof that every page
was read**. Review jumps before approval. Completion never expands a claim to
include previously baselined pages. No automatic Tadoku submission is enabled.

Both readers use one persisted cursor per volume. Original source timestamps
decide which position wins; equal timestamp conflicts favor Mokuro, and old
positions are ignored. A newer backwards move starts a new read pass, so a later
reread can be counted. A mirrored position with the same timestamp creates no
second log. Crash replay uses the same deterministic log reference. Calls within
the running process are serialized; deploy with the existing single worker.

The legacy Mokuro poller excludes mapped volumes whenever Fushi is enabled,
including outages. If either service or the mapping is unavailable, it refuses
an unsafe fallback. Polling catches up when connectivity returns. It sees the
latest bookmark, not intermediate page-by-page coverage or all offline rereads.
Keep Fushi clients' Interconnect statistics sharing enabled.

Fushi manga study segments are retained separately as absolute facts keyed by
UID. Updates replace facts; tombstones suppress stale replays. Supporting time,
page-count, and character totals since the initial baseline are available through
`fushi_status(db)`. They are not added as separate Tadoku rows or summed into the
bookmark page claims. Historical segments arriving late remain excluded from
the supporting totals. An existing baseline segment contributes only later
counter growth. Video/audio segments and legacy aggregate totals are excluded.
Deletion watermarks use Fushi's exact profile/media scope and session start time,
so later corrections cannot resurrect deleted history. Host/Drive responses are
bounded to 4 MiB and the existing strict aggregate validator limits row counts.
The token file must be an owned, nonsymlink, single-link regular POSIX file with
mode 0600, at most 4096 bytes, under non-writable, nonsymlink parent directories.

Mokuro page positions are 1-based; Fushi positions are 0-based. A Mokuro reset
maps to Fushi's first page. The pinned headless server cannot set its explicit
completed/unread shelf badge through the supported API. Page positions sync, but
that badge still requires upstream API support. Fushi reaching the last page
updates Mokuro's completion flag. Existing Mokuro settings, character/time totals,
and historical reread data are preserved.

## Operations and rollback

The scheduler polls at `poll_seconds` (default 300). Inspect the private
`fushi:last_result` state or call `app.ingest.fushi.fushi_status(db)` from the
container. `poll_fushi(db, dry_run=True)` reads inputs without writing cursors,
segments, logs, or either reader. Failures record a sanitized error type.

Back up the tracker database and runtime configuration before enabling. The
SQLite `manga:cursor:*` states are the shared ledger; do not reset them casually.
Keep Google Drive recovery copies of both JSON files. To stop cloud writes only,
set both `sync_to_fushi` and `sync_to_mokuro` false and restart; keep Fushi enabled
so the legacy poller does not reclaim mapped volumes. To remove the integration
entirely, stop polling and reconcile/rebaseline the legacy Mokuro watermarks
before disabling Fushi, otherwise mirrored pages could be counted again.
