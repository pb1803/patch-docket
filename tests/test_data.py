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



def test_dataset_hash_pin_rejects_silent_corpus_change(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr("patch_docket.data.requests.get", lambda *a, **k: Response())
    destination = tmp_path / "corpus.parquet"
    with pytest.raises(ValueError, match="SHA256 mismatch"):
        download_dataset(destination, "https://example.invalid/sample", expected_sha256="0"*64)
    assert not destination.exists()
    assert not destination.with_suffix(".parquet.partial").exists()


def test_dataset_hash_pin_accepts_matching_corpus(tmp_path, monkeypatch):
    monkeypatch.setattr("patch_docket.data.requests.get", lambda *a, **k: Response())
    destination = tmp_path / "corpus.parquet"
    expected = hashlib.sha256(b"x" * 2048).hexdigest()
    report = download_dataset(destination, "https://example.invalid/sample",
                              expected_sha256=expected)
    assert report["sha256"] == expected
    assert report["expected_sha256"] == expected
