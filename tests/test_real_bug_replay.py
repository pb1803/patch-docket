"""Index-only replay of an externally specified patch; no runtime code executes."""
import subprocess

from patch_docket.real_bug_replay import replay


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


def test_replay_historical_patch_never_changes_user_worktree(tmp_path):
    git(tmp_path, "init")
    git(tmp_path, "config", "user.email", "demo@example.invalid")
    git(tmp_path, "config", "user.name", "Demo")
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "src/core.py").write_text(
        "def helper(token):\n    return bool(token)\n")
    (tmp_path / "tests/test_core.py").write_text(
        "from src.core import helper\n\ndef test_helper():\n    assert helper('ok')\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "buggy historical test fixture")
    sha = git(tmp_path, "rev-parse", "HEAD")
    # Craft a valid Git diff as the externally supplied patch.
    (tmp_path / "src/core.py").write_text(
        "def helper(token, required):\n    return bool(token)\n"
    )
    # Keep exact Git-produced patch bytes. Text-mode newline translation on
    # Windows corrupts unified diff context and git apply --cached fails.
    patch = subprocess.run(
        ["git", "diff", "--", "src/core.py"],
        cwd=tmp_path, check=True, capture_output=True
    ).stdout
    assert patch.startswith(b"diff --git")
    (tmp_path / "src/core.py").write_text(
        "def helper(token):\n    return bool(token)\n")
    fixture_patch = tmp_path.parent / ("historical-" + tmp_path.name + ".patch")
    fixture_patch.write_bytes(patch)
    before = git(tmp_path, "ls-files", "--stage")
    result = replay(
        tmp_path, fixture_patch, sha, "tests/test_core.py"
    )
    assert result["known_test_recalled"]
    assert result["source_kind"] == "independent_historical_bugfix_patch"
    assert result["labels"]["failure_observed_in_this_workflow"] is False
    assert git(tmp_path, "diff", "--cached") == ""
    assert git(tmp_path, "ls-files", "--stage") == before
    assert (tmp_path / "src/core.py").read_text().startswith("def helper(token):")
