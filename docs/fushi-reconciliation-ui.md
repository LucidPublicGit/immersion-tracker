# G2 manual manga review — a plan, not a reading log

The collapsed **Manual Fushi + Mokuro manga review** section on `/fushi-staging`
connects the isolated observation ledger to the pure reconciliation planner.
Use the page's “Manual manga plan (not a log)” link to reach it on iPad.
This is manual review only: no automatic linking, saved mapping, reading log,
credit, source progress, Sheets, or Tadoku write. Anki stays unchanged; Hoshi is
excluded. The existing staging import/baseline workflow is unchanged.

## Workflow

1. Stage a supported decoded aggregate and inspect its normalized facts, following
   [G1 staging](fushi-staging.md). No new export acquisition path is added.
2. Copy one exact staged segment UID, profile name (including blank), and media
   key. Its facts must have `mediaKind: "book"` and `format: "manga"`.
   There is no title search, profile fallback, auto-selection or automatic link.
3. Enter the exact Mokuro UUID, edition page count and SHA-256 of an independently
   obtained **ordered page manifest**. Confirm identical edition/page order,
   including covers/spreads. The UI cannot compute a real manifest from counters.
4. Enter actual-read and all already-credited ranges as JSON arrays of pairs in
   the same **zero-based half-open** coordinates. `[[0,10]]` covers indices 0–9.
   Confirm these are actual coverage, not bookmarks, maximum position, summed
   counts or inferred history. Empty credited coverage is an explicit assertion
   that none exists; existing Mokuro logs are not looked up automatically.
5. Inspect blockers, uncovered ranges and overlap. Editing the form clears the
   displayed result. Results and input live only in page memory, with no browser
   storage. Refresh discards them. No mapping is retained on the server.

All edition/fingerprint/coverage claims remain **unverified user assertions**.
The route validates UUID syntax, not existence or ownership. Matching the staged
identity establishes only that the observation exists, not that the edition or
reading evidence is correct. Baseline, suppressed, pending and historical facts
never establish page coverage or eligibility. The plan is intentionally not a
policy decision about those observations; even a ready plan authorizes no credit.
Read [reconciliation boundaries](fushi-mokuro-reconciliation.md) before interpreting
uncovered pages. Different UIDs are not proof of disjoint reading.

## API

`POST /api/fushi/staging/plan-manga` requires the existing configured UI Basic
Auth, same-origin checks, `application/json`, and the staging cookie plus
`X-Fushi-CSRF` from an authenticated same-origin staging status GET. No bypass.
The shared streaming body cap is **4 MiB**, regardless of Content-Length.
Duplicate JSON keys, non-finite numbers and excessively nested JSON are rejected.
Successful responses are `Cache-Control: no-store`.

All fields below are required; extra fields are rejected:

```json
{
  "segmentUid": "exact-staged-uid",
  "profileName": "",
  "mediaKind": "book",
  "mediaKey": "exact-staged-media-key",
  "mokuroVolumeId": "12345678-1234-5678-1234-567812345678",
  "pageCount": 100,
  "pageManifestSha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "editionConfirmed": true,
  "coverageConfirmed": true,
  "confirmedReadRanges": [[0,20]],
  "alreadyCreditedRanges": [[5,15]]
}
```

The example fingerprint is **synthetic, not usable evidence**. Text fields are
bounded to 1,024 characters and reject invalid Unicode; only profile may be blank.
Mokuro UUID must have canonical lower-case hyphenated syntax. Page count must be
an integer 1–100,000; fingerprint must be 64 lower-case hexadecimal characters.
Confirmations must be JSON booleans. Each range array has at most 1,000 pairs,
with integer endpoints `0 <= start < end <= pageCount`. Booleans, numeric strings,
floats and count-only input are rejected even when confirmation is false.

An unknown UID, mismatched exact identity, non-manga target or malformed payload
returns 422. Missing edition/coverage confirmation returns a 200 plan with a
blocker and no uncovered eligibility. Valid assertions invoke the pure planner
with `manual_confirmed` origin and return union/subtraction results. The example
produces `[[0,5],[15,20]]`, 10 uncovered and 10 overlapping pages.

Responses explicitly carry `previewOnly`, `writesPerformed: false`,
`persisted: false`, `creditsWritten: 0`, `identityVerified: false`,
`coverageVerified: false`, warnings and history caution. There is no accept/save
endpoint. The route reads only the targeted staged fact, never commits or flushes,
and does not invoke staging mutation, log creation or export functions.

## Focused verification

`python -m pytest -q tests/test_fushi_reconciliation_api.py tests/test_fushi_staging.py`

Tests use temporary SQLite databases and disable scheduler functions before main
import and patch main's bound functions too. Coverage includes malformed ranges,
exact schema, caps, identity/profile matching, non-manga rejection, auth fail-closed,
CSRF/origin, blockers, overlap/replay, collapsed UI and SQL statement monitoring
for no writes. These checks are not a full-suite, live-iPad or deployment test.
No runtime configuration, migrations, credentials or deployment changes are needed
for code review. No production log-writing path is enabled.
