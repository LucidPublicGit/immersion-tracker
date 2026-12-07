# Fushi-only local access enrollment

This is an optional, **Fushi-only** alternative when global UI Basic Auth is off.
It does not enable global authentication, change existing clients, expose an
HTTP enrollment endpoint, add a network service, or trust proxy/Tailscale identity
headers. Existing staging CSRF and same-origin checks remain mandatory.

## Authentication precedence and status codes

- If the existing `ui_password` is nonblank (after the same stripping used by
  `UiBasicAuthMiddleware`), existing UI username/password remain authoritative.
  Fushi credentials are ignored, even if a valid file exists. The existing global
  middleware and its existing exemptions are unchanged. Fushi's dependency also
  validates those global credentials directly; it is not a middleware bypass.
- Otherwise a valid locally provisioned Fushi credential file is required for
  `/fushi-preview`, `/api/fushi/preview`, `/fushi-staging`, and every existing
  `/api/fushi/staging` endpoint. Their shared dependency enforces the same policy.
  A configured file with missing/invalid credentials produces **401** and
  `WWW-Authenticate: Basic realm="Fushi"`.
- Without either configuration, or with a missing, unreadable, insecure, corrupt,
  or unsupported Fushi credential file, Fushi requests return **503**. Corruption
  never opens access or falls back to another identity. Errors do not disclose
  file contents, the password, salt, or verifier. Other routes retain their
  existing behavior, including their existing unauthenticated development mode
  when global UI auth is disabled. **This does not secure the whole tracker.**

The older preview/staging documents describe the global-auth-only gate. This
page specifies the added local fallback; all their data handling and staging
baseline/CSRF requirements are unchanged.

## Operator enrollment (not performed by implementation agents)

Use a private terminal on the Docker host, after the reviewed implementation is
included in the image. The existing Dockerfile already copies `scripts/` and
uses `/app` as its working directory. Run interactively:

```sh
docker exec -it immersion-tracker python scripts/configure_fushi_access.py user-auth
```

This uses the container's configured working directory `/app`. If that was
externally overridden, explicitly select it:

```sh
docker exec -it -w /app immersion-tracker python scripts/configure_fushi_access.py user-auth
```

The operator enters a username, then enters their own password twice using
`getpass` (no echo). Never place a password in a shell argument, environment
variable, URL, chat, or log. The helper refuses non-interactive input and the
`getpass` echoing fallback. It refuses to change the file while global UI Basic
Auth is configured. No credentials are generated or chosen for the operator.
Use a unique strong password; the helper allows 1–1024 UTF-8 bytes without
trimming passwords. Usernames are 1–128 UTF-8 bytes, no colons/control characters
or leading/trailing whitespace.

The credential directory must already exist, be owned by the effective UID running
both the server and helper, and not be group/world writable. Run the helper as
that same UID; do not work around a failure by loosening permissions. Normal
owner-writable `0755` or private `0700` data directories work. Directory ancestors
must be root/current-UID owned, not group/world writable, and not symlinks (a
root-owned sticky ancestor such as `/tmp` is allowed). A symlinked data mount or
unsafe ownership intentionally fails closed. Existing destination files must be
regular, single-link, owned by the same UID, and exactly `0600`; symlinks,
hardlinks, FIFOs, and insecure files are refused, not silently repaired.

The file is named `fushi-access.json`. An explicit absolute `FUSHI_ACCESS_DIR`
selects its private directory; otherwise it is beside the SQLite database selected
by `Settings.sqlite_file_path()` (or `data/` for in-memory/non-SQLite settings).

**Mac Compose deployment:** selects `/var/lib/immersion-fushi-access` using a
separate `fushi-access` named volume. The Docker image initializes this directory
with mode `0700`. This avoids the existing host data bind mount, which runtime
inspection showed as mode `0777`; its permissions and contents are not changed.
Verify effective UID, ownership and mode inside the actual container before
operator enrollment. Do not weaken directory validation to accommodate a mount.

The named volume persists across normal rebuild/recreate operations. Do not use
`docker compose down -v` casually: destroying it removes Fushi access enrollment.
Existing database-only backup jobs do not automatically include this separate
volume; if it is lost, re-enroll locally rather than assuming an existing verifier
backup. Staging/database state is separate and unaffected by verifier loss.
For a custom local path, keep it private and untracked. No server-side
credential-edit endpoint exists.

The helper writes a salted **PBKDF2-HMAC-SHA256** verifier (600,000 iterations,
16-byte random salt, 32-byte derived key), never plaintext. It creates a `0600`
exclusive temporary file in the pinned data directory, flushes/fsyncs it, then
atomically replaces the destination and fsyncs the directory. Failed writes
clean up their temporary file. The verifier is still sensitive offline-guessing
material; do not display, publish, or attach it to diagnostics/backups without
appropriate protection.

## Use, rotation, and disabling

Open `/fushi-preview` or `/fushi-staging` over HTTPS or an existing encrypted
private transport, and enter the locally enrolled Fushi credentials at the
browser's Basic Auth prompt. Basic Auth alone provides no transport encryption.
A browser may reuse cached Basic credentials across paths on the same origin;
this does not grant privileges to other tracker endpoints. Prefer a fresh
browser session after rotation or when switching to global UI credentials.

Run the same local command to rotate the username/password. The server reads
and validates the private file on every Fushi request; no restart is needed.
Only the exact supported iteration count/algorithm/version and bounded salt/hash
sizes are accepted; duplicate JSON properties are rejected as corruption. File reads are bounded to 4 KiB, fallback Authorization
headers to 2,048 characters, passwords to 1,024 UTF-8 bytes. Invalid parameters
are rejected before expensive hashing. Username and derived-key comparisons use
constant-time comparison, including a password hash computation for a validly
formed but incorrect username. There is no new rate-limit service; as with any
Basic Auth endpoint, keep transport/network exposure restricted, since repeated
validly formed attempts still cost the bounded password-hash work.

An operator can remove the local Fushi file to disable the fallback (no HTTP
reset exists); Fushi then returns 503 unless global UI auth is configured.
Configuring global UI auth later takes precedence immediately according to the
existing settings reload behavior, not the Fushi file. Global settings still
have their existing process caching/restart requirements. This feature never
rewrites them. No deploy, live enrollment, or credential rotation is part of
implementation/testing; obtain any required fresh review before deployment.

## Focused verification

In a project test environment with dependencies installed:

```sh
python -m pytest --noconftest -q tests/test_fushi_access.py
```

`--noconftest` intentionally avoids the repository's general app fixtures and
runtime settings loader. These tests create temporary files and isolated FastAPI
apps, never import `app.main`, never start a scheduler or contact integrations,
and cover preview/staging shared access, auth precedence, challenges, corruption,
permissions/symlinks, rotation, and unchanged unrelated-route behavior. Do not run
the full suite or test against live credential files to validate enrollment.
