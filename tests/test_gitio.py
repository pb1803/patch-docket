"""Cross-platform Git-worktree detection and environment regression tests."""
from pathlib import Path
import subprocess
import pytest

from patch_docket.cli import scan_staged
from patch_docket.gitio import GitReadError, root


def init_repo(path):
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=path, check=True, capture_output=True)
    return path


def test_unrelated_git_env_does_not_make_outside_directory_valid(tmp_path, monkeypatch):
    """GIT_DIR + GIT_WORK_TREE can make 'git -C other rev-parse' exit 0."""
    real_repo = init_repo(tmp_path / "real")
    outsider = tmp_path / "unrelated"
    outsider.mkdir()
    monkeypatch.setenv("GIT_DIR", str(real_repo / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(real_repo))
    # Guard both main-stage scan and reusable path resolver.
    with pytest.raises(GitReadError, match="outside the detected Git worktree"):
        root(outsider)
    with pytest.raises(GitReadError, match="outside the detected Git worktree"):
        scan_staged(outsider)


def test_empty_successful_top_level_output_is_rejected(tmp_path, monkeypatch):
    def empty_git(*args, **kwargs):
        return b"\n"
    monkeypatch.setattr("patch_docket.gitio.git", empty_git)
    with pytest.raises(GitReadError, match="did not return a worktree root"):
        root(tmp_path)


def test_resolved_root_rejects_directory_without_git_metadata(tmp_path, monkeypatch):
    """Do not trust a syntactically valid rev-parse result blindly."""
    def bogus_git(*args, **kwargs):
        return (str(tmp_path) + "\n").encode()
    monkeypatch.setattr("patch_docket.gitio.git", bogus_git)
    with pytest.raises(GitReadError, match="no .git"):
        root(tmp_path)


def test_nested_valid_worktree_and_gitdir_file(tmp_path):
    repo = init_repo(tmp_path / "repo")
    nested = repo / "src"
    nested.mkdir()
    assert root(nested) == repo.resolve()


def test_nonexistent_directory_fails_before_git(tmp_path):
    with pytest.raises(GitReadError, match="Not an existing directory"):
        root(tmp_path / "does_not_exist")
