"""Fingerprint ordered manga image bytes from an explicit Mokuro sidecar.

Run: python -m app.ingest.fushi_page_manifest SIDECAR IMAGE_ROOT
Read-only, local only; does not import reading activity or write mappings.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

MAX_SIDECAR_BYTES = 16 * 1024 * 1024
MAX_PAGES = 4096
MAX_IMAGE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 8 * 1024**3


def _regular_file(path: Path, root: Path | None = None):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular, nonsymlink local file")
    if root is not None:
        relative = path.relative_to(root)
        cursor = root
        for part in relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise ValueError("Symlinks are not accepted in image paths")
        if not path.resolve().is_relative_to(root):
            raise ValueError("Image path escapes the explicit root")


def fingerprint_mokuro(sidecar, image_root):
    sidecar = Path(sidecar).absolute()
    _regular_file(sidecar)
    if sidecar.stat().st_size > MAX_SIDECAR_BYTES:
        raise ValueError("Mokuro sidecar exceeds 16 MiB")
    root_input = Path(image_root).absolute()
    if root_input.is_symlink() or not root_input.is_dir():
        raise ValueError("Image root must be an explicit nonsymlink directory")
    root = root_input.resolve()
    try:
        payload = json.loads(sidecar.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError, RecursionError):
        raise ValueError("Invalid UTF-8 Mokuro JSON") from None
    pages = payload.get("pages") if isinstance(payload, dict) else None
    if not isinstance(pages, list) or not 1 <= len(pages) <= MAX_PAGES:
        raise ValueError("Expected 1–4096 Mokuro pages")
    manifest = []
    total = 0
    for page in pages:
        raw = page.get("img_path") if isinstance(page, dict) else None
        if not isinstance(raw, str) or not raw or "\\" in raw or "\x00" in raw:
            raise ValueError("Expected a relative POSIX img_path for every page")
        relative = PurePosixPath(raw)
        if relative.is_absolute() or ".." in relative.parts or ":" in raw:
            raise ValueError("Absolute, parent traversal and URL image paths are rejected")
        path = root.joinpath(*relative.parts)
        _regular_file(path, root)
        before = path.stat()
        if not 0 < before.st_size <= MAX_IMAGE_BYTES:
            raise ValueError("Expected a nonempty image at most 64 MiB")
        total += before.st_size
        if total > MAX_TOTAL_BYTES:
            raise ValueError("Combined images exceed 8 GiB")
        digest = hashlib.sha256()
        count = 0
        with path.open("rb") as handle:
            while chunk := handle.read(1024 * 1024):
                count += len(chunk)
                if count > before.st_size or count > MAX_IMAGE_BYTES:
                    raise ValueError("Image changed during fingerprinting")
                digest.update(chunk)
        after = path.stat()
        if count != before.st_size or (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
            raise ValueError("Image changed during fingerprinting")
        manifest.append({"sha256": digest.hexdigest(), "size": count})
    canonical = json.dumps({"version": 1, "pages": manifest}, sort_keys=True, separators=(",", ":")).encode("ascii")
    return {"algorithm": "fushi-mokuro-ordered-image-bytes-v1", "pageCount": len(manifest),
            "pageManifestSha256": hashlib.sha256(canonical).hexdigest(),
            "totalImageBytes": total, "editionVerified": False,
            "caution": "Fingerprint covers these files and their order only. Compare against the actual Fushi edition before confirming a link; re-encoded images yield different fingerprints."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sidecar")
    parser.add_argument("image_root")
    args = parser.parse_args()
    try:
        result = fingerprint_mokuro(args.sidecar, args.image_root)
    except (OSError, ValueError):
        parser.exit(2, "Fingerprint failed: check explicit local paths, page order, limits and unchanged regular files. No files were modified.\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
