import hashlib

from patch_docket.data import download_dataset


class Response:
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def raise_for_status(self):
        pass
    def iter_content(self, chunk_size):
        yield b"x" * 2048


def test_download_overwrites_partial_and_writes_hash(tmp_path, monkeypatch):
    monkeypatch.setattr("patch_docket.data.requests.get", lambda *a, **k: Response())
    destination = tmp_path / "sample.parquet"
    destination.with_suffix(".parquet.partial").write_bytes(b"CORRUPT_OLD_DATA")
    manifest = download_dataset(destination, "https://example.invalid/fake")
    assert destination.read_bytes() == b"x" * 2048
    assert manifest["bytes"] == 2048
    assert manifest["sha256"] == hashlib.sha256(b"x" * 2048).hexdigest()
    assert destination.with_suffix(".manifest.json").exists()
