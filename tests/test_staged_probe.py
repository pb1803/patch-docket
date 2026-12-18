"""Index-only synthetic test preserves Git worktree and index after detection."""
import subprocess

import pytest

from patch_docket.staged_probe import probe


def _git(path, *args):
    p = subprocess.run(["git", *args], cwd=path, check=True,
                       capture_output=True, text=True)
    return p.stdout.strip()


def _spec(repo, sha):
    return {
        "slug": "synthetic", "revision": sha, "path": "core.py",
        "old": "def helper():", "replacement": "def helper(required):",
        "target": "core.py::helper",
        "expected_callers": [{"caller": "client.py::run", "line": 4}]
    }


@pytest.fixture
def real_repo(tmp_path):
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "tests@example.invalid")
    _git(tmp_path, "config", "user.name", "Tests")
    (tmp_path / "core.py").write_text("def helper():\n    return True\n")
    (tmp_path / "client.py").write_text(
        "from core import helper\n\ndef run():\n    return helper()\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "initial")
    return tmp_path


def test_public_index_probe_is_reversible(real_repo):
    sha = _git(real_repo, "rev-parse", "HEAD")
    previous_index = _git(real_repo, "ls-files", "--stage")
    previous_source = (real_repo / "core.py").read_text()
    result = probe(real_repo, _spec(real_repo, sha))
    assert result["found_selected_callsite_checks"] == 1
    assert result["reported_mismatch_count"] >= 1
    assert _git(real_repo, "diff", "--cached") == ""
    assert _git(real_repo, "ls-files", "--stage") == previous_index
    assert (real_repo / "core.py").read_text() == previous_source


def test_probe_refuses_modified_index(real_repo):
    sha = _git(real_repo, "rev-parse", "HEAD")
    (real_repo / "client.py").write_text("changed = True\n")
    _git(real_repo, "add", "client.py")
    with pytest.raises(ValueError, match="Index must be completely clean"):
        probe(real_repo, _spec(real_repo, sha))



def test_probe_adjusts_later_caller_line_in_modified_file(real_repo):
    sha = _git(real_repo, "rev-parse", "HEAD")
    # Existing core.py has 2 lines. Add a same-module caller at HEAD line 4.
    (real_repo / "core.py").write_text(
        "def helper():\n    return True\n\ndef later():\n    return helper()\n"
    )
    _git(real_repo, "add", "core.py")
    _git(real_repo, "commit", "-m", "include local caller")
    sha = _git(real_repo, "rev-parse", "HEAD")
    spec = _spec(real_repo, sha)
    # This variant inserts a line inside the declaration; after staging,
    # the source reference moves from HEAD line 5 to index line 6.
    spec["old"] = "def helper():\n"
    spec["replacement"] = "def helper(required):\n\n"
    spec["expected_callers"] = [{"caller": "core.py::later", "line": 5}]
    result = probe(real_repo, spec)
    record = result["expected_callsite_checks"][0]
    assert record["line_at_head"] == 5
    assert record["line_in_staged_index"] == 6
    assert record["found"] is True
    assert _git(real_repo, "diff", "--cached") == ""
