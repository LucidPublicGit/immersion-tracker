"""Isolated access tests: temporary credentials only; never import app.main/lifespan."""
import base64
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api import fushi_preview, fushi_staging
from app.api.deps import UiBasicAuthMiddleware
from app.core import fushi_access as access


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.delenv("FUSHI_ACCESS_DIR", raising=False)
    # macOS /var can itself be a symlink; secure storage intentionally refuses it.
    directory = tmp_path.resolve() / "data"
    directory.mkdir(mode=0o700)
    return SimpleNamespace(ui_password="", ui_username="admin",
                           sqlite_file_path=lambda: directory / "test.db")


def basic(user="operator", password="test-only-password"):
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()}


def enrolled(settings):
    path = access.access_path(settings)
    access.provision(path, "operator", "test-only-password")
    return path


@pytest.fixture
def client(settings, monkeypatch):
    from app.api import deps
    monkeypatch.setattr(fushi_preview, "get_settings", lambda: settings)
    monkeypatch.setattr(deps, "get_settings", lambda: settings)
    app = FastAPI()
    app.add_middleware(UiBasicAuthMiddleware)
    app.include_router(fushi_preview.router)
    app.include_router(fushi_staging.router)

    @app.get("/unrelated")
    def unrelated():
        return {"ok": True}

    @app.get("/staging-auth-only", dependencies=[Depends(fushi_staging.require_ui_auth_configured)])
    def staging_auth_only():
        return {"ok": True}

    with TestClient(app) as test_client:
        yield test_client


def test_explicit_private_directory(settings, tmp_path, monkeypatch):
    private = tmp_path.resolve() / "private-access"
    private.mkdir(mode=0o700)
    monkeypatch.setenv("FUSHI_ACCESS_DIR", str(private))
    assert access.access_path(settings) == private / access.FILENAME
    access.provision(access.access_path(settings), "operator", "test-only-password")
    monkeypatch.setenv("FUSHI_ACCESS_DIR", "relative/path")
    with pytest.raises(ValueError):
        access.access_path(settings)


def test_duplicate_verifier_property_fails_closed(client, settings, monkeypatch):
    path = enrolled(settings)
    raw = path.read_text()
    path.write_text('{"username":"ambiguous",' + raw[1:])
    monkeypatch.setattr(access.hashlib, "pbkdf2_hmac", lambda *args: pytest.fail("Ambiguous verifier reached hashing"))
    assert client.get("/fushi-preview", headers=basic()).status_code == 503


def test_unconfigured_fail_closed_and_unrelated_unchanged(client):
    for route in ("/fushi-preview", "/fushi-staging", "/api/fushi/staging", "/staging-auth-only"):
        response = client.get(route, headers=basic())
        assert response.status_code == 503
        assert "hash" not in response.text
    assert client.post("/api/fushi/preview", json={}).status_code == 503
    assert client.get("/unrelated").status_code == 200


def test_enrollment_and_rotation_without_restart(client, settings):
    assert client.get("/fushi-preview").status_code == 503
    path = enrolled(settings)
    assert path.stat().st_mode & 0o777 == 0o600
    stored = path.read_text()
    assert "test-only-password" not in stored
    first_salt = json.loads(stored)["salt"]
    for route in ("/fushi-preview", "/fushi-staging", "/staging-auth-only"):
        assert client.get(route, headers=basic()).status_code == 200
        assert client.get(route).status_code == 401
    # Auth succeeds and reaches the upload's payload validation, without a DB.
    assert client.post("/api/fushi/preview", json={}, headers=basic()).status_code == 422
    access.provision(path, "new-user", "new-test-password")
    assert json.loads(path.read_text())["salt"] != first_salt
    assert client.get("/fushi-preview", headers=basic()).status_code == 401
    assert client.get("/fushi-preview", headers=basic("new-user", "new-test-password")).status_code == 200
    path.unlink()
    assert client.get("/fushi-preview", headers=basic()).status_code == 503


@pytest.mark.parametrize("headers", [{}, basic(password="wrong"), basic(user="wrong"),
    {"Authorization": "Bearer anything"}, {"Authorization": "Basic !!!"},
    {"Authorization": "Basic " + base64.b64encode(b"operator").decode()},
    {"Authorization": "Basic /w=="}, basic(password="x" * 1025),
    {"Authorization": "Basic " + "a" * 9000},
    {"X-Forwarded-User": "operator", "Tailscale-User-Login": "operator"}])
def test_invalid_credentials_challenge(client, settings, headers):
    enrolled(settings)
    response = client.get("/fushi-preview", headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == 'Basic realm="Fushi"'
    assert "test-only-password" not in response.text


def test_global_auth_is_authoritative(client, settings):
    enrolled(settings)
    settings.ui_password = " global-password "
    settings.ui_username = " global-user "
    assert client.get("/fushi-preview", headers=basic()).status_code == 401
    assert client.get("/fushi-preview").headers["www-authenticate"] == 'Basic realm="Immersion Tracker"'
    access.access_path(settings).unlink()
    # Global config works without any Fushi file, just as before.
    assert client.get("/fushi-preview", headers=basic("global-user", "global-password")).status_code == 200
    assert client.get("/unrelated", headers=basic()).status_code == 401
    assert client.get("/unrelated", headers=basic("global-user", "global-password")).status_code == 200


@pytest.mark.parametrize("change", [{"iterations": 1}, {"iterations": 10**15}, {"iterations": True},
    {"salt": "ff" * 100}, {"hash": "z" * 64}, {"username": []},
    {"algorithm": "plaintext"}, {"version": True}, {"hash": " " * 64}])
def test_corrupt_params_fail_before_hash(client, settings, monkeypatch, change):
    path = enrolled(settings)
    record = json.loads(path.read_text()) | change
    path.write_text(json.dumps(record))
    def no_hash(*args, **kwargs):
        pytest.fail("corrupt credential record reached slow hash")
    monkeypatch.setattr(access.hashlib, "pbkdf2_hmac", no_hash)
    assert client.get("/fushi-preview", headers=basic()).status_code == 503


@pytest.mark.parametrize("content", [b"{}", b"[]", b"null", b"\xff", b"[" * 3000, b"x" * 4097])
def test_corrupt_files_fail_closed(client, settings, content):
    path = enrolled(settings)
    path.write_bytes(content)
    assert client.get("/fushi-preview", headers=basic()).status_code == 503


def test_storage_rejects_symlinks_permissions_and_hardlinks(client, settings, tmp_path):
    path = enrolled(settings)
    original = path.read_bytes()
    path.chmod(0o644)
    assert client.get("/fushi-preview", headers=basic()).status_code == 503
    with pytest.raises(ValueError):
        access.provision(path, "operator", "replacement")
    path.chmod(0o600)
    other = path.with_name("other")
    path.rename(other)
    path.symlink_to(other)
    assert client.get("/fushi-preview", headers=basic()).status_code == 503
    with pytest.raises(ValueError):
        access.provision(path, "operator", "replacement")
    assert other.read_bytes() == original
    path.unlink()
    os.link(other, path)
    assert client.get("/fushi-preview", headers=basic()).status_code == 503
    with pytest.raises(ValueError):
        access.provision(path, "operator", "replacement")
    path.unlink()
    other.unlink()
    path.parent.chmod(0o777)
    with pytest.raises(ValueError):
        access.provision(path, "operator", "replacement")
    assert client.get("/fushi-preview", headers=basic()).status_code == 503
    path.parent.chmod(0o700)
    link = path.parent.with_name("linked-data")
    link.symlink_to(path.parent, target_is_directory=True)
    with pytest.raises(OSError):
        access.provision(link / access.FILENAME, "operator", "replacement")


def test_bad_input_leaves_existing_file(settings):
    path = enrolled(settings)
    original = path.read_bytes()
    for user, password in (("", "test"), ("bad:user", "test"), ("operator", ""), ("operator", "x" * 1025)):
        with pytest.raises(ValueError):
            access.provision(path, user, password)
        assert path.read_bytes() == original
    assert not list(path.parent.glob(".fushi-access-*"))


@pytest.fixture
def helper(monkeypatch, settings, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("configure_fushi_access", Path(__file__).parents[1] / "scripts/configure_fushi_access.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    monkeypatch.setattr(helper.sys, "argv", ["configure_fushi_access.py", "user-auth"])
    # Capture swaps real stdout between setup/call; only fake the helper's TTY view.
    real_sys = helper.sys
    monkeypatch.setattr(helper, "sys", SimpleNamespace(
        stdin=SimpleNamespace(isatty=lambda: True),
        stdout=SimpleNamespace(isatty=lambda: True),
        stderr=SimpleNamespace(write=lambda text: real_sys.stderr.write(text),
                               flush=lambda: real_sys.stderr.flush())))
    monkeypatch.setattr(helper, "get_settings", lambda: settings)
    monkeypatch.setattr("builtins.input", lambda _: "operator")
    return helper


def test_helper_rejects_noninteractive(helper, monkeypatch, capsys):
    monkeypatch.setattr(helper.sys.stdin, "isatty", lambda: False)
    monkeypatch.setattr(helper, "get_settings", lambda: pytest.fail("noninteractive helper accessed settings"))
    assert helper.main() == 1
    assert "non-interactive" in capsys.readouterr().err


def test_helper_double_entry_and_no_secret_output(helper, settings, monkeypatch, capsys):
    values = iter(["synthetic-test-password", "synthetic-test-password"])
    monkeypatch.setattr(helper.getpass, "getpass", lambda _: next(values))
    assert helper.main() == 0
    assert access.access_path(settings).is_file()
    output = capsys.readouterr()
    assert "synthetic-test-password" not in output.out + output.err
    assert json.loads(access.access_path(settings).read_text())["hash"] not in output.out + output.err


@pytest.mark.parametrize("failure", ["mismatch", "echo-warning", "global-config"])
def test_helper_failure_no_writes(helper, settings, monkeypatch, capsys, failure):
    values = iter(["synthetic-test-password", "different-test-password"])
    def password(_):
        if failure == "echo-warning":
            import warnings
            warnings.warn("test fallback", helper.getpass.GetPassWarning)
        if failure == "global-config":
            pytest.fail("global configured helper should not prompt")
        return next(values)
    monkeypatch.setattr(helper.getpass, "getpass", password)
    if failure == "global-config":
        settings.ui_password = "synthetic-global-password"
    assert helper.main() == 1
    assert not access.access_path(settings).exists()
    output = capsys.readouterr()
    assert "synthetic-test-password" not in output.out + output.err
    assert "synthetic-global-password" not in output.out + output.err


def test_atomic_failure_keeps_original_and_cleans_temp(settings, monkeypatch):
    path = enrolled(settings)
    original = path.read_bytes()
    def fail_replace(*args, **kwargs):
        raise OSError("simulated atomic replace failure")
    monkeypatch.setattr(access.os, "replace", fail_replace)
    with pytest.raises(OSError):
        access.provision(path, "operator", "replacement")
    assert path.read_bytes() == original
    assert not list(path.parent.glob(".fushi-access-*"))


def test_wrong_file_owner_fails_closed(client, settings, monkeypatch):
    enrolled(settings)
    real_fstat = access.os.fstat
    def wrong_owner(fd):
        info = real_fstat(fd)
        import stat
        if stat.S_ISREG(info.st_mode):
            return SimpleNamespace(st_mode=info.st_mode, st_uid=os.geteuid() + 1,
                                   st_nlink=info.st_nlink, st_size=info.st_size)
        return info
    monkeypatch.setattr(access.os, "fstat", wrong_owner)
    assert client.get("/fushi-preview", headers=basic()).status_code == 503


def test_global_dependency_validates_without_middleware(settings, monkeypatch):
    monkeypatch.setattr(fushi_preview, "get_settings", lambda: settings)
    settings.ui_password = "global-password"
    app = FastAPI()
    app.include_router(fushi_preview.router)
    with TestClient(app) as client:
        assert client.get("/fushi-preview").status_code == 401
        assert client.get("/fushi-preview", headers=basic()).status_code == 401
        assert client.get("/fushi-preview", headers=basic("admin", "global-password")).status_code == 200
