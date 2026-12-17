import json
import subprocess

from patch_docket.cli import scan_staged


def test_scans_git_index_not_worktree(tmp_path):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)
    git("init")
    git("config", "user.email", "local@example.org")
    git("config", "user.name", "Local Test")
    f = tmp_path / "example.py"
    f.write_text("x = 1\n")
    git("add", "example.py")
    git("commit", "-m", "initial")
    f.write_text("x = 2\n")
    git("add", "example.py")
    f.write_text("x = 3\n")
    features = scan_staged(tmp_path)
    assert features["nfiles"] == 1
    assert features["la"] == 1
    assert features["ld"] == 1


def test_invalid_repo_raises(tmp_path, monkeypatch):
    """A Git rejection must reach callers, regardless of the host's temp path.

    A pytest temp directory is NOT guaranteed to be outside every Git
    worktree. On some developer machines it resides below an ancestor .git,
    making a 'real Git' negative test incorrectly expect failure.
    """
    import pytest
    from patch_docket.gitio import GitReadError

    def reject_git_root(repo, *args, **kwargs):
        assert args == ("rev-parse", "--show-toplevel")
        raise GitReadError("fatal: not a git repository")

    monkeypatch.setattr("patch_docket.gitio.git", reject_git_root)
    with pytest.raises(GitReadError, match="not a git repository"):
        scan_staged(tmp_path)



def test_nested_directory_inside_git_repository(tmp_path):
    """An actual nested worktree path should be valid (Windows and POSIX)."""
    def run(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)
    run("init")
    run("config", "user.email", "local@example.org")
    run("config", "user.name", "Local Test")
    sub = tmp_path / "src"
    sub.mkdir()
    (sub / "app.py").write_text("x = 1\n")
    run("add", "src/app.py")
    run("commit", "-m", "initial")
    (sub / "app.py").write_text("x = 2\n")
    run("add", "src/app.py")
    features = scan_staged(sub)
    assert features["nfiles"] == 1
    assert features["la"] == 1
    assert features["ld"] == 1


def test_valid_temp_folder_under_existing_ancestor_worktree_is_allowed(tmp_path, monkeypatch):
    """A nested path is valid Git context; do not assume tmp_path is invalid.

    This is a controlled check independent of actual temp-parent Git metadata.
    """
    from patch_docket.gitio import root
    import patch_docket.gitio as gitio

    ancestor = tmp_path
    (ancestor / ".git").mkdir(exist_ok=True)
    nested = ancestor / "pytest_case"
    nested.mkdir()
    calls = []

    def fake_git(repo, *args, **kwargs):
        calls.append(args)
        if args == ("rev-parse", "--show-toplevel"):
            return (str(ancestor) + "\n").encode()
        if args == ("rev-parse", "--is-inside-work-tree"):
            return b"true\n"
        raise AssertionError(f"Unexpected git invocation: {args}")

    monkeypatch.setattr(gitio, "git", fake_git)
    assert root(nested) == ancestor.resolve()
    assert len(calls) == 2
