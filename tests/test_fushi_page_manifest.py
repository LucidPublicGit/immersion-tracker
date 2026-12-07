import json

import pytest

from app.ingest.fushi_page_manifest import fingerprint_mokuro


def volume(tmp_path, names=("001.jpg", "002.jpg")):
    root = tmp_path / "images"
    root.mkdir()
    for index, name in enumerate(names):
        (root / name).write_bytes(b"test page bytes " + bytes([index]))
    sidecar = tmp_path / "volume.mokuro"
    sidecar.write_text(json.dumps({"pages": [{"img_path": name} for name in names]}))
    return sidecar, root


def test_fingerprint_repeat_order_and_bytes(tmp_path):
    sidecar, root = volume(tmp_path)
    first = fingerprint_mokuro(sidecar, root)
    assert first == fingerprint_mokuro(sidecar, root)
    assert first["pageCount"] == 2 and not first["editionVerified"]
    sidecar.write_text(json.dumps({"pages": [{"img_path": "002.jpg"}, {"img_path": "001.jpg"}]}))
    reversed_pages = fingerprint_mokuro(sidecar, root)
    assert first["pageManifestSha256"] != reversed_pages["pageManifestSha256"]
    (root / "001.jpg").write_bytes(b"different bytes")
    assert reversed_pages["pageManifestSha256"] != fingerprint_mokuro(sidecar, root)["pageManifestSha256"]


@pytest.mark.parametrize("path", ["../secret", "/absolute.jpg", "http://example/page.jpg", "a\\b.jpg", "", "missing.jpg"])
def test_reject_paths(tmp_path, path):
    sidecar, root = volume(tmp_path)
    sidecar.write_text(json.dumps({"pages": [{"img_path": path}]}))
    with pytest.raises((ValueError, OSError)):
        fingerprint_mokuro(sidecar, root)


def test_reject_symlink(tmp_path):
    sidecar, root = volume(tmp_path)
    (root / "link.jpg").symlink_to(root / "001.jpg")
    sidecar.write_text(json.dumps({"pages": [{"img_path": "link.jpg"}]}))
    with pytest.raises(ValueError):
        fingerprint_mokuro(sidecar, root)


def test_filenames_not_in_fingerprint(tmp_path):
    sidecar, root = volume(tmp_path)
    first = fingerprint_mokuro(sidecar, root)
    (root / "001.jpg").rename(root / "renamed.jpg")
    sidecar.write_text(json.dumps({"pages": [{"img_path": "renamed.jpg"}, {"img_path": "002.jpg"}]}))
    assert first == fingerprint_mokuro(sidecar, root)
