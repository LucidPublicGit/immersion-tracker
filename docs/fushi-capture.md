# Foreground iPad Interconnect capture (operator only)

This is an optional **one-shot, read-only** local helper, not a sync service.
The primary source is the user's iPad; Windows is occasional. Staging is ready,
but **no real iPad sample has been captured or validated**. Only synthetic tests
have run. No unattended/background availability is promised.

## Verified source contract, not a live-device assertion

Research baseline: Fushi **RELEASE v3.0.0**, commit
[`725fcde6c9a1e2abef8c72009886a4cd66e4751a`](https://github.com/hajisensai/Fushi/tree/725fcde6c9a1e2abef8c72009886a4cd66e4751a).
These are source-code assertions for that release, not proof of the version or
configuration running on your device:

- iPad: **Settings → Fushi Interconnect → Enable interconnect → Host service →
  Enable sync server**. Host settings include TLS and the displayed shared host
  token. Allow local-network permission when iPadOS asks.
- `GET /api/library/aggregate` returns version-1 aggregate JSON.
- Authentication is HTTP Basic with the host token as the **password**. This
  helper uses an empty username. No pairing ceremony is needed: use the shared
  token shown by the intended host. It does not generate a token or change host
  credentials. Never provide that token to an agent.
- iOS hosting is foreground-only. Keep Fushi open and the iPad awake throughout
  capture. A backgrounded/suspended app is not a reliable host.

Relevant pinned sources include
[`aggregate_snapshot.dart`](https://github.com/hajisensai/Fushi/blob/725fcde6c9a1e2abef8c72009886a4cd66e4751a/packages/fushi_engine/lib/sync/aggregate_snapshot.dart)
and
[`aggregate_sync_service.dart`](https://github.com/hajisensai/Fushi/blob/725fcde6c9a1e2abef8c72009886a4cd66e4751a/packages/fushi_engine/lib/sync/aggregate_sync_service.dart).
If the actual host differs, stop and verify its protocol; do not loosen the
collector to make an unknown host work.

## Before capture: verify the server identity independently

1. Enable TLS on the intended iPad host and read its displayed HTTPS host/port.
   Use a trusted local network, not a newly exposed public service. Do not change
   Immersion Tracker's providers, networking, authentication or deployment.
2. **Independently verify the exact SHA-256 leaf-certificate fingerprint against
   the intended iPad's displayed certificate fingerprint.** If the device/build
   does not expose a verifiable fingerprint, obtain independent trusted
   certificate verification before proceeding. The helper cannot supply that
   trust step. Do not copy an unverified fingerprint fetched over the same
   network and call it verified. This is **not trust-on-first-use (TOFU)**.
3. Have the iPad's displayed host token ready to enter privately on your own
   terminal. Do not put it in command arguments, URL credentials, a query string,
   environment variables, chat, shell history or screenshots.

The helper deliberately uses stdlib `HTTPSConnection` with CA/hostname checking
disabled **only because an explicit exact certificate pin replaces CA trust**.
It connects and hashes the peer's DER leaf certificate, checks the supplied
SHA-256 digest, and only then sends HTTP Basic authentication and the GET. A
wrong pin sends no HTTP request or credentials. Pinning is not an extra check on
ordinary CA trust here: possession of the independently verified certificate is
the trust anchor. Certificate rotation requires independent re-verification;
there is no `--insecure` option or automatic pin update.

## Run locally, yourself

From the repository with its Python environment active (no new dependencies):

```sh
# Create a dedicated private directory outside this repository, once.
mkdir -m 700 "$HOME/DevEnvPrivate/fushi-captures"

# Replace IPAD, PORT, SHA256 and PRIVATE_FILE yourself; never add the host token.
python -m app.ingest.fushi_collect https://IPAD:PORT \
  --fingerprint SHA256 \
  --output PRIVATE_FILE
```

`SHA256` is 64 hex digits, optionally separated into colon-delimited byte pairs.
`PRIVATE_FILE` must be a **new** filename under the existing private directory,
e.g. `$HOME/DevEnvPrivate/fushi-captures/ipad-capture-001.json`. The parent must
be owned by your account with permissions **0700**. All path components must be
real directories, not symlinks; use their canonical paths if your home/temp path
has aliases. Writable ancestors are rejected except root-owned sticky temporary
directories. Output permissions are **0600** regardless of umask. Neither an
existing file nor a symlink destination can be overwritten. Publication is
atomic after the complete normalized file is written and flushed; ordinary
failures clean up the private temporary file. A forced process kill may leave a
0600 `.fushi-capture-*` temporary file in that directory; treat it as private too.

Enter the token at the hidden local `getpass` prompt. The helper refuses the
standard library's echoed-input fallback if no suitable terminal is available.
It prints only fixed status/error messages and a legacy-history warning when
applicable, never raw JSON, private titles, host response bodies or credentials.
The URL is restricted to HTTPS and a host/valid port, with only an empty or `/`
path. URL credentials, queries, fragments and alternate paths are rejected.
The aggregate endpoint is fixed by the program.

The secure output implementation requires POSIX directory-descriptor and
no-symlink semantics: **macOS or Linux**, including an appropriate WSL Linux
filesystem. Native Windows refuses rather than silently weakening permissions;
when capturing an occasional Windows-hosted source, run this client on the Mac
or Linux and independently verify that host's certificate too. No Windows host
has been live-tested by this work.

## What the file is—and is not

- A **normalized observation snapshot, not a source backup**. Only `version: 1`,
  recognized `studySegments` fields, and recognized `studySegmentTombstones`
  fields are retained. The existing `_fold` validator enforces version, field
  types, date/time bounds, safe integer limits and a total 10,000-row budget.
  Duplicate JSON keys, NaN/infinities, malformed JSON and conflicting
  equal-timestamp segment facts are rejected.
- Segments suppressed by tombstones are still retained alongside normalized
  tombstones, as in staging. Duplicate UIDs/scopes fold by latest timestamp;
  this is not a byte-for-byte archive.
- Favorites, bookmarks, Anki payloads, unknown fields and legacy statistic tables
  are discarded. Nonempty legacy reading tables trigger an explicit warning;
  **that warning flag and the discarded history are not stored in the file**.
  If warned, retain that caution separately for review: staging this stripped
  file cannot rediscover the legacy history. No raw legacy contents are printed.
- Source provenance is an **operator assertion**, not embedded/device-attested
  proof. During the separate manual [staging workflow](fushi-staging.md), select
  `ipad` only if this actually came from your iPad; use `windows` or `manual`
  appropriately. Protect the file outside Git and do not paste it into chat.
  Review/baseline explicitly; newly observed does not mean newly read.

## Deliberate limits and failure handling

There is exactly one GET attempt: no redirect following (including same-host
redirects), no retry, PUT, pairing, host writes, tracker API/DB writes, polling,
scheduler or new network listener. Network waiting, including DNS/connect and
slow headers/body delivery, has a fixed **20-second overall deadline**. A
cancelled late connection is checked before any authentication request. A
transient daemon worker is not an installed background job and cannot keep the
foreground CLI alive. Response bodies are capped at **4 MiB**, even without
`Content-Length`; compressed responses are refused. Errors do not print the
underlying exception or remote response. Retry manually only after checking the
iPad foreground state, TLS identity, token and local-network permissions. Do not
bypass a pin mismatch. A failure normally leaves no destination file; inspect a
private directory locally if interrupted and choose a fresh filename for retry.

No automatic reading credit or Mokuro reconciliation occurs. Anki is the user's
only relevant adjacent integration, but **this helper neither reads retained
Anki data nor writes Anki**. Hoshi is out of scope. No deployment, provider
configuration or always-on service is changed by this helper.

## Synthetic verification

```sh
python -m pytest tests/test_fushi_collect.py -q
```

The tests replace the HTTPS connection with a fake; no real network, iPad,
scheduler or integration service is invoked. They cover pin-before-auth ordering,
wrong-pin rejection, redirects, timeout/cancellation, size/schema bounds,
normalization, private exclusive output, symlink refusal and sanitized messages.
