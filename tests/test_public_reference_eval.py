"""Line-reviewed public source evidence evaluation behavior."""
from pathlib import Path

import pytest

from patch_docket.public_reference_eval import _line, evaluate, evaluate_one


def test_source_line_guard():
    _line("hello()\nworld()\n", 2, "world(")
    with pytest.raises(ValueError, match="Source evidence changed"):
        _line("hello()\n", 1, "missing")


def test_rejects_wrong_number_of_repositories():
    catalog = {"label_kind": "source_inspected_static_reference_only",
               "repositories": [{"slug": "example"}]}
    with pytest.raises(ValueError, match="Expected one --repo"):
        evaluate(catalog, [])


def test_rejects_mismatched_sha(monkeypatch, tmp_path):
    from types import SimpleNamespace
    import patch_docket.public_reference_eval as module
    monkeypatch.setattr(module, "snapshot",
                        lambda repo: SimpleNamespace(root=tmp_path))
    monkeypatch.setattr(module, "git", lambda *_: b"deadbeef\n")
    with pytest.raises(ValueError, match="expected pinned"):
        evaluate_one(tmp_path, {"slug": "project", "revision": "some-other-sha"})


def test_annotations_require_declared_sources(tmp_path, monkeypatch):
    import subprocess
    def run(*args):
        subprocess.run(["git", *args], cwd=tmp_path,
                       capture_output=True, check=True)
    run("init")
    run("config", "user.email", "test@example.invalid")
    run("config", "user.name", "Test")
    f = tmp_path / "app.py"
    f.write_text("def helper():\n return 1\n\ndef work():\n return helper()\n")
    run("add", ".")
    run("commit", "-m", "init")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tmp_path,
                         capture_output=True, check=True, text=True).stdout.strip()
    spec = {"slug": "local-test", "revision": sha,
            "positives": [{
                "id": "p", "source_file": "app.py", "caller": "work",
                "line": 5, "source_fragment": "helper()",
                "target_file": "app.py", "target_symbol": "helper",
            }],
            "negatives": [{"id": "n", "source_file": "app.py", "line": 2,
                           "source_fragment": "return 1",
                           "reason": "not_a_call"}]}
    result = evaluate_one(tmp_path, spec)
    assert len(result["verified"]) == 1
    assert len(result["negative_sites_ok"]) == 1
    spec["positives"][0]["line"] = 4
    with pytest.raises(ValueError, match="Source evidence changed"):
        evaluate_one(tmp_path, spec)
