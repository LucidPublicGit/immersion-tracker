"""Synthetic only: no real host, scheduler, database, or integration services."""
import base64
import hashlib
import json
import ssl
import stat
import threading

import pytest

from app.ingest import fushi_collect as collect

CERT = b"synthetic leaf certificate"
PIN = hashlib.sha256(CERT).digest()
TOKEN = "private-test-token"


def segment(**changes):
    return dict(uid="ipad:1", deviceId="ipad", mediaKind="book", mediaKey="key",
                format="manga", title="private test title", startAt=1000, endAt=2000,
                dateKey="2026-05-01", hour=12, durationMs=1000, chars=42, pages=2,
                updatedAt=2000) | changes


def snapshot(**changes):
    return dict(version=1, studySegments=[segment()], studySegmentTombstones=[]) | changes


@pytest.fixture
def wire(monkeypatch):
    events = []

    class Sock:
        def getpeercert(self, binary_form):
            assert binary_form
            events.append("certificate")
            return CERT

        def settimeout(self, timeout):
            assert 0 < timeout <= collect.NETWORK_TIMEOUT

        def shutdown(self, how):
            events.append("shutdown")

    class Response:
        status = 200
        headers = {}
        body = json.dumps(snapshot()).encode()

        def getheader(self, key, default=None):
            return self.headers.get(key, default)

        def read1(self, size):
            chunk, self.body = self.body[:size], self.body[size:]
            return chunk

    class Connection:
        def __init__(self, host, port, *, timeout, context):
            assert host == "ipad.invalid" and port == 443
            assert context.verify_mode == ssl.CERT_NONE and not context.check_hostname
            self.sock = Sock()

        def connect(self):
            events.append("connect")

        def request(self, method, path, headers):
            assert events[:2] == ["connect", "certificate"]
            assert method == "GET" and path == "/api/library/aggregate"
            assert headers["Authorization"] == "Basic " + base64.b64encode((":" + TOKEN).encode()).decode()
            assert TOKEN not in path
            events.append("request")

        def getresponse(self):
            return Response()

        def close(self):
            events.append("close")

    monkeypatch.setattr(collect.http.client, "HTTPSConnection", Connection)
    return events, Response, Connection


def fetch():
    return collect.fetch("ipad.invalid", 443, PIN, TOKEN)


def test_pinned_before_basic_get(wire):
    assert collect.normalize(fetch())[0]["version"] == 1
    assert wire[0][:3] == ["connect", "certificate", "request"]


def test_wrong_pin_never_sends_request(wire):
    with pytest.raises(collect.CaptureError, match="fingerprint mismatch"):
        collect.fetch("ipad.invalid", 443, b"x" * 32, TOKEN)
    assert "request" not in wire[0]


@pytest.mark.parametrize("status", [301, 302, 307, 308, 401, 500])
def test_redirect_or_error_never_followed(wire, status):
    wire[1].status = status
    wire[1].headers = {"Location": "https://secret.invalid/?token=private"}
    with pytest.raises(collect.CaptureError, match="HTTP 200"):
        fetch()
    assert wire[0].count("request") == 1


@pytest.mark.parametrize("headers,body", [
    ({"Content-Length": str(collect.MAX_BODY + 1)}, b""),
    ({"Content-Length": "bad-private-value"}, b""),
    ({"Content-Length": "123"}, b"short"),
    ({"Content-Encoding": "gzip"}, b""),
    ({}, b"x" * (collect.MAX_BODY + 1)),
])
def test_network_body_bounds(wire, headers, body):
    wire[1].headers, wire[1].body = headers, body
    with pytest.raises(collect.CaptureError):
        fetch()


def test_overall_deadline_including_connect_no_late_auth(wire, monkeypatch):
    release = threading.Event()
    finished = threading.Event()

    def slow_connect(self):
        release.wait(1)
        finished.set()

    monkeypatch.setattr(wire[2], "connect", slow_connect)
    monkeypatch.setattr(collect, "NETWORK_TIMEOUT", 0.03)
    try:
        with pytest.raises(collect.CaptureError, match="timed out"):
            fetch()
    finally:
        release.set()
    assert finished.wait(1)
    assert "request" not in wire[0]


@pytest.mark.parametrize("url", [
    "http://ipad", "https://user:secret@ipad", "https://ipad/api/library/aggregate",
    "https://ipad/?", "https://ipad/#", "https://ipad?token=secret", "https://ipad:0",
    "https://ipad:65536", "https://ipad:abc", "https://ipad:", "https://ipad\n",
    "https://ipad\\evil", "https://ipad/%2e", "https://[fe80::1%en0]",
    "https://[::1]ignored", "https://[::1]:443ignored",
])
def test_invalid_url(url):
    with pytest.raises(collect.CaptureError):
        collect.target_url(url)


def test_valid_url_and_pin():
    assert collect.target_url("https://ipad:8443/") == ("ipad", 8443)
    assert collect.target_url("https://[::1]") == ("::1", 443)
    assert collect.fingerprint(PIN.hex()) == PIN
    assert collect.fingerprint(":".join(f"{b:02X}" for b in PIN)) == PIN
    for bad in ["", "ab", "g" * 64, "sha256:" + PIN.hex(), PIN.hex() + ":", ":".join(PIN.hex())]:
        with pytest.raises(collect.CaptureError):
            collect.fingerprint(bad)


@pytest.mark.parametrize("body", [
    b'{"version":1,"version":1}', b'{"version":1,"x":{"a":1,"a":2}}',
    b'{"version":1,"ignored":NaN}', b'{"version":1,"ignored":Infinity}',
    b'{"version":1,"ignored":1e999}',
    b'not json', b'\xff', b'[]', b'{"version":true}', b'{"version":2}',
    json.dumps(snapshot(studySegments=[segment(pages=True)])).encode(),
    json.dumps(snapshot(studySegments=[segment(hour=24)])).encode(),
    json.dumps(snapshot(studySegments=[segment(dateKey="2026-02-30")])).encode(),
    json.dumps(snapshot(studySegments=[segment(chars=2**53)])).encode(),
    json.dumps(snapshot(studySegmentTombstones=[{"mediaKind": "book"}])).encode(),
    json.dumps(snapshot(studySegments=[segment()] * 10001)).encode(),
    b'[' * 2000, b'x' * (collect.MAX_BODY + 1),
])
def test_malformed_or_out_of_bounds(body):
    with pytest.raises(collect.CaptureError):
        collect.normalize(body)


def test_normalized_only_preserves_suppressed_rows_and_legacy_warning():
    data = snapshot(studySegments=[segment(anki="private", favorite="private")],
                    studySegmentTombstones=[dict(mediaKind="book", mediaKey="key", deletedAt=1500)],
                    favorites=["private"], anki={"private": "payload"}, readingStats=[1])
    result, legacy = collect.normalize(json.dumps(data).encode())
    assert legacy
    assert set(result) == {"version", "studySegments", "studySegmentTombstones"}
    assert len(result["studySegments"]) == len(result["studySegmentTombstones"]) == 1
    assert "anki" not in result["studySegments"][0]
    assert result["studySegments"][0]["profileName"] == ""


def private_dir(tmp_path):
    path = tmp_path.resolve() / "private"
    path.mkdir(mode=0o700)
    return path


def test_private_atomic_exclusive_output(tmp_path):
    directory = private_dir(tmp_path)
    dest = directory / "snapshot.json"
    collect.private_output(dest, snapshot())
    assert stat.S_IMODE(dest.stat().st_mode) == 0o600
    before = dest.read_bytes()
    with pytest.raises(collect.CaptureError):
        collect.private_output(dest, {"changed": True})
    assert dest.read_bytes() == before
    assert list(directory.iterdir()) == [dest]


def test_symlink_and_insecure_directory_rejected(tmp_path):
    directory = private_dir(tmp_path)
    existing = directory / "existing"
    existing.write_text("unchanged")
    (directory / "link").symlink_to(existing)
    with pytest.raises(collect.CaptureError):
        collect.private_output(directory / "link", snapshot())
    alias = directory.parent / "alias"
    alias.symlink_to(directory, target_is_directory=True)
    with pytest.raises(collect.CaptureError):
        collect.private_output(alias / "new", snapshot())
    directory.chmod(0o755)
    with pytest.raises(collect.CaptureError):
        collect.private_output(directory / "new", snapshot())
    assert existing.read_text() == "unchanged"


def test_writable_ancestor_rejected(tmp_path):
    directory = private_dir(tmp_path)
    child = directory / "child"
    child.mkdir(mode=0o700)
    directory.chmod(0o777)
    with pytest.raises(collect.CaptureError):
        collect.private_output(child / "new", snapshot())
    assert not (child / "new").exists()


def test_temp_collision_does_not_remove_existing_file(tmp_path, monkeypatch):
    directory = private_dir(tmp_path)
    monkeypatch.setattr(collect.secrets, "token_hex", lambda _n: "collision")
    existing = directory / ".fushi-capture-collision"
    existing.write_text("do not remove")
    with pytest.raises(collect.CaptureError):
        collect.private_output(directory / "new", snapshot())
    assert existing.read_text() == "do not remove"
    assert not (directory / "new").exists()


def test_write_failure_leaves_no_output(tmp_path, monkeypatch):
    directory = private_dir(tmp_path)

    def fail(*args, **kwargs):
        raise OSError("private title or token must not be printed")

    monkeypatch.setattr(collect.os, "link", fail)
    with pytest.raises(collect.CaptureError) as exc:
        collect.private_output(directory / "new", snapshot())
    assert "private title" not in str(exc.value)
    assert list(directory.iterdir()) == []


def test_cli_hidden_token_success_and_sanitized_errors(wire, tmp_path, monkeypatch, capsys):
    directory = private_dir(tmp_path)
    monkeypatch.setattr(collect.getpass, "getpass", lambda _prompt: TOKEN)
    args = ["https://ipad.invalid", "--fingerprint", PIN.hex(), "--output", str(directory / "new")]
    wire[1].body = json.dumps(snapshot(readingStats=[1])).encode()
    assert collect.main(args) == 0
    output = capsys.readouterr()
    assert "legacy reading history" in output.err
    assert "private test title" not in output.out + output.err
    assert TOKEN not in output.out + output.err
    assert collect.main(["https://user:secret@ipad.invalid", "--fingerprint", PIN.hex(), "--output", "x"]) == 1
    assert "secret" not in capsys.readouterr().err
    assert collect.main(["--unknown-secret-token"]) == 1
    assert "unknown-secret-token" not in capsys.readouterr().err


def test_network_exception_is_sanitized(wire, monkeypatch):
    def fail(self):
        raise OSError(TOKEN + " private title")
    monkeypatch.setattr(wire[2], "connect", fail)
    with pytest.raises(collect.CaptureError) as exc:
        fetch()
    assert TOKEN not in str(exc.value) and "private title" not in str(exc.value)


def test_hidden_input_fallback_refused(monkeypatch, capsys):
    import warnings
    def fallback(_prompt):
        warnings.warn("no terminal", collect.getpass.GetPassWarning)
        pytest.fail("must never fall back to echoed input")
    monkeypatch.setattr(collect.getpass, "getpass", fallback)
    assert collect.main(["https://ipad.invalid", "--fingerprint", PIN.hex(), "--output", "unused"]) == 1
    assert "hidden token input unavailable" in capsys.readouterr().err
