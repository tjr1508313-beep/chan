import gzip
import hashlib
import json
import os

import pytest

from screening.cache_archive import MANIFEST_NAME, download_cache, pack_cache


def file_fetch(directory, requested=None):
    def fetch(url, destination):
        name = url.rsplit("/", 1)[-1]
        if requested is not None:
            requested.append(name)
        path = directory / name
        if not path.exists():
            return None
        data = path.read_bytes()
        destination.write_bytes(data)
        return len(data)
    return fetch


def test_split_archive_roundtrip_and_size_limit(tmp_path):
    source = tmp_path / "source.db"
    original = os.urandom(5000)
    source.write_bytes(original)
    remote = tmp_path / "remote"
    files = pack_cache(source, remote, part_size=1024)
    manifest = json.loads((remote / MANIFEST_NAME).read_text())
    assert len(manifest["parts"]) > 1
    assert len(files) == len(manifest["parts"]) + 1
    for part in manifest["parts"]:
        content = (remote / part["name"]).read_bytes()
        assert len(content) <= 1024
        assert len(content) == part["size"]
        assert hashlib.sha256(content).hexdigest() == part["sha256"]
    target = tmp_path / "download.db"
    assert download_cache("https://example/cache", target, fetch=file_fetch(remote)) > 0
    assert target.read_bytes() == original
    assert source.read_bytes() == original
    assert not list(tmp_path.glob("download.db.*"))


@pytest.mark.parametrize("problem", ["missing", "corrupt", "size", "path", "version"])
def test_bad_manifest_or_part_preserves_existing_database(tmp_path, problem):
    source = tmp_path / "source.db"
    source.write_bytes(os.urandom(3000))
    remote = tmp_path / "remote"
    pack_cache(source, remote, part_size=1024)
    path = remote / MANIFEST_NAME
    manifest = json.loads(path.read_text())
    part = remote / manifest["parts"][0]["name"]
    if problem == "missing":
        part.unlink()
    elif problem == "corrupt":
        part.write_bytes(b"x" * part.stat().st_size)
    elif problem == "size":
        manifest["parts"][0]["size"] += 1
    elif problem == "path":
        manifest["parts"][0]["name"] = "../private"
    else:
        manifest["version"] = 2
    path.write_text(json.dumps(manifest))
    target = tmp_path / "download.db"
    target.write_bytes(b"keep existing database")
    with pytest.raises((ValueError, FileNotFoundError)):
        download_cache("https://example/cache", target, fetch=file_fetch(remote))
    assert target.read_bytes() == b"keep existing database"
    assert not list(tmp_path.glob("download.db.*"))


@pytest.mark.parametrize("compressed", [True, False])
def test_download_legacy_cache_without_manifest(tmp_path, compressed):
    payload = b"legacy database"
    remote = tmp_path / "remote"
    remote.mkdir()
    name = "screening_cache.db" + (".gz" if compressed else "")
    (remote / name).write_bytes(gzip.compress(payload) if compressed else payload)
    target = tmp_path / "download.db"
    download_cache("https://example/cache", target, fetch=file_fetch(remote))
    assert target.read_bytes() == payload


def test_no_remote_cache_preserves_target(tmp_path):
    target = tmp_path / "existing.db"
    target.write_bytes(b"existing")
    with pytest.raises(FileNotFoundError):
        download_cache("https://example/cache", target, fetch=lambda *_: None)
    assert target.read_bytes() == b"existing"


def test_gzip_error_does_not_fallback_to_stale_legacy_file(tmp_path):
    (tmp_path / "screening_cache.db.gz").write_bytes(b"bad gzip")
    (tmp_path / "screening_cache.db").write_bytes(b"stale")
    target = tmp_path / "download.db"
    requested = []
    with pytest.raises(OSError):
        download_cache("https://example/cache", target, fetch=file_fetch(tmp_path, requested))
    assert "screening_cache.db" not in requested
    assert not target.exists()


@pytest.mark.parametrize("transport", ["requests", "urllib"])
def test_sync_transport_reads_split_cache_and_reports_bad_part(tmp_path, monkeypatch, transport):
    from screening import cache_sync

    source = tmp_path / "source.db"
    source.write_bytes(os.urandom(3000))
    remote = tmp_path / "remote"
    pack_cache(source, remote, part_size=1024)
    requested = []
    fetch = file_fetch(remote, requested)
    if transport == "urllib":
        from screening import cache_archive
        monkeypatch.setattr(cache_archive, "_fetch_url", lambda url, dst, **_: fetch(url, dst))
        download = lambda target: cache_sync._fetch_db_via_urllib(target, {})
    else:
        class Response:
            def __init__(self, url):
                self.path = remote / url.rsplit("/", 1)[-1]
                self.status_code = 200 if self.path.exists() else 404
                self.ok = self.status_code == 200
            def __enter__(self):
                return self
            def __exit__(self, *_):
                return False
            def iter_content(self, **_):
                yield self.path.read_bytes()
        class Requests:
            @staticmethod
            def get(url, **_):
                return Response(url)
        download = lambda target: cache_sync._fetch_db_via_requests(target, {}, Requests)
    target = tmp_path / "download.db"
    count, status = download(target)
    assert count > 0 and status is None
    assert target.read_bytes() == source.read_bytes()
    manifest = json.loads((remote / MANIFEST_NAME).read_text())
    (remote / manifest["parts"][0]["name"]).unlink()
    count, status = download(target)
    assert count == 0 and "Missing cache part" in status
    assert target.read_bytes() == source.read_bytes()


def test_transport_error_does_not_fallback_or_replace_target(tmp_path):
    target = tmp_path / "existing.db"
    target.write_bytes(b"existing")
    calls = []
    def fail(url, _):
        calls.append(url)
        raise TimeoutError("network timeout")
    with pytest.raises(TimeoutError):
        download_cache("https://example/cache", target, fetch=fail)
    assert len(calls) == 1
    assert target.read_bytes() == b"existing"
