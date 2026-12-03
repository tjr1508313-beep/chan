"""Publish/download a gzip cache in bounded, verified GitHub-sized parts.

Only the Python standard library is needed, including in Actions bootstrap steps.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

MANIFEST_NAME = "screening_cache.manifest.json"
PART_SIZE = 50 * 1024 * 1024
_DB_NAME = "screening_cache.db"
_PART_NAME = re.compile(r"screening_cache\.db\.gz\.part-\d{4,}-[0-9a-f]{16}")


def pack_cache(source: Path, output: Path, *, part_size: int = PART_SIZE) -> list[Path]:
    """Keep source intact; return the manifest and content-addressed gzip parts."""
    if not 0 < part_size <= PART_SIZE:
        raise ValueError("Cache parts must be between 1 byte and 50 MiB")
    output.mkdir(parents=True, exist_ok=True)
    parts = []
    with tempfile.TemporaryFile() as compressed:
        with source.open("rb") as src, gzip.GzipFile(fileobj=compressed, mode="wb", mtime=0) as dst:
            shutil.copyfileobj(src, dst, length=1 << 20)
        compressed.seek(0)
        while chunk := compressed.read(part_size):
            digest = hashlib.sha256(chunk).hexdigest()
            name = f"{_DB_NAME}.gz.part-{len(parts):04d}-{digest[:16]}"
            (output / name).write_bytes(chunk)
            parts.append({"name": name, "size": len(chunk), "sha256": digest})
    manifest = output / MANIFEST_NAME
    manifest.write_text(json.dumps({"version": 1, "compression": "gzip", "parts": parts}, indent=2),
                        encoding="utf-8")
    return [manifest, *(output / part["name"] for part in parts)]


def _fetch_url(url: str, destination: Path, *, headers: dict | None = None) -> int | None:
    """Stream to disk. None means absent (404), never a transport/auth failure."""
    try:
        with urlopen(Request(url, headers=headers or {"User-Agent": "screening-app"}), timeout=180) as response:
            with destination.open("wb") as dst:
                shutil.copyfileobj(response, dst, length=1 << 20)
        return destination.stat().st_size
    except HTTPError as error:
        if error.code == 404:
            return None
        raise


def _validate_manifest(manifest: dict) -> list[dict]:
    if manifest.get("version") != 1 or manifest.get("compression") != "gzip":
        raise ValueError("Unsupported cache manifest format")
    parts = manifest.get("parts")
    if not isinstance(parts, list) or not parts:
        raise ValueError("Cache manifest has no parts")
    names = set()
    for part in parts:
        if not isinstance(part, dict):
            raise ValueError("Invalid cache part")
        name, size, digest = part.get("name"), part.get("size"), part.get("sha256")
        if (not isinstance(name, str) or not _PART_NAME.fullmatch(name)
                or name in names or not isinstance(size, int) or not 0 < size <= PART_SIZE
                or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                or not name.endswith(digest[:16])):
            raise ValueError("Invalid cache part name, size, or checksum")
        names.add(name)
    return parts


def download_cache(base_url: str, target: Path, *, fetch=None) -> int:
    """Verify/reassemble a snapshot, then atomically replace target.

    Fall back to a single .gz or legacy .db only if the manifest is absent.
    Missing/corrupt parts must fail, preserving any existing target database.
    """
    fetch = fetch or _fetch_url
    target.parent.mkdir(parents=True, exist_ok=True)
    base_url = base_url.rstrip("/")
    # A private temp directory prevents colliding with simultaneous downloads.
    with tempfile.TemporaryDirectory(prefix="cache-download-", dir=target.parent) as directory:
        temp = Path(directory)
        manifest_path, compressed, database = temp / "manifest.json", temp / "cache.gz", temp / "cache.db"
        manifest_bytes = fetch(f"{base_url}/{MANIFEST_NAME}", manifest_path)
        if manifest_bytes is not None:
            parts = _validate_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
            downloaded = 0
            part_path = temp / "part"
            with compressed.open("wb") as assembled:
                for part in parts:
                    size = fetch(f"{base_url}/{part['name']}", part_path)
                    if size is None:
                        raise FileNotFoundError(f"Missing cache part: {part['name']}")
                    digest = hashlib.sha256()
                    actual_size = 0
                    with part_path.open("rb") as src:
                        while chunk := src.read(1 << 20):
                            digest.update(chunk)
                            actual_size += len(chunk)
                            assembled.write(chunk)
                    if actual_size != part["size"] or digest.hexdigest() != part["sha256"]:
                        raise ValueError(f"Cache part verification failed: {part['name']}")
                    downloaded += actual_size
        else:
            downloaded = fetch(f"{base_url}/{_DB_NAME}.gz", compressed)
            if downloaded is None:
                downloaded = fetch(f"{base_url}/{_DB_NAME}", database)
                if downloaded is None:
                    raise FileNotFoundError("no_remote")
                os.replace(database, target)
                return downloaded
        with gzip.open(compressed, "rb") as src, database.open("wb") as dst:
            shutil.copyfileobj(src, dst, length=1 << 20)
        os.replace(database, target)
        return downloaded
