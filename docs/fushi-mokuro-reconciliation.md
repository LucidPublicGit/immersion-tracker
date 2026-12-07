# Fushi + Mokuro manga reconciliation

Goal: switch between readers without counting the same manga pages twice.

## What is implemented

`app/ingest/fushi_reconcile.py` is a pure planning function. It requires:

- explicit Fushi media key and Mokuro volume ID;
- confirmed same edition/page order, a page count, and SHA-256 of the ordered page manifest;
- explicitly confirmed reading coverage as zero-based half-open page ranges;
- already-credited coverage in the same coordinate system.

It unions overlapping ranges and subtracts credited coverage, producing uncovered
ranges for manual review. It never opens a database or writes a reading log.
The helper is connected to the staging page's **manual review form** and
`POST /api/fushi/staging/plan-manga`; see [manual review workflow](fushi-reconciliation-ui.md).
It still saves no mapping and writes no credit. Supplied fingerprints and
confirmation are assertions, not independent verification.

## Computing an ordered-page fingerprint locally

A read-only helper computes a reproducible fingerprint from a standard Mokuro
sidecar and the explicitly supplied image root:

```bash
python -m app.ingest.fushi_page_manifest /local/volume.mokuro /local/image-root
```

It follows the sidecar's page order, hashes exact file bytes, and hashes the
canonical ordered list of image hashes/sizes. No OCR text or filenames are
included in the fingerprint. Identical bytes/order under renamed files match;
reordered or re-encoded files do not. Relative paths must remain under the
explicit root, with no symlinks, traversal, URLs, or missing files. Limits:
16 MiB sidecar, 4096 pages, 64 MiB per image, 8 GiB total.

Output supplies the page count and manifest SHA-256 for a review assertion; it
**does not verify the actual Fushi edition**, grant credit, or change any file.
Run on deliberate local copies; do not use it to bypass NAS mount/identity guards.

## Why a volume link alone is not enough

Fushi aggregate study segments contain page **counts**, not a list of page
indices read. A bookmark identifies where the reader stopped, not everything
that was read. Neither establishes overlap with existing Mokuro credit.

The planner therefore refuses to infer coverage from:

- matching titles;
- a bookmark or the furthest position;
- summed Fushi segment counts;
- imported/unknown historical statistics.

A valid future collector must obtain observed coverage or ask the user to
confirm the actual ranges. Existing Mokuro logs also need careful translation:
open rows can be folded, rewinds reset importer baselines, and completion can
expand credit. A new importer cannot treat these mutable rows as immutable
page events. Do not sum reader totals or assume ranges from old text notes
without explicit validation.

## Acceptance checks

1. Verify one identical manga edition in both readers, including covers/spreads.
2. Import historical Fushi facts as baseline, not new credit.
3. Stage new Fushi activity independently of formal logs.
4. Confirm reading coverage and existing credited ranges.
5. Inspect the uncovered-range plan; repeated identical evidence gives no new
   eligibility once the same coverage is included as credited.
6. Only a later reviewed integration may persist verified mappings/coverage or
   convert an accepted plan to a pending formal reading log.

Automatic submission, changing Mokuro importer semantics, and reverse bookmark
writes are not enabled by this helper.
