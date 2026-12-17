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


def test_invalid_repo_raises(tmp_path):
    import pytest
    with pytest.raises(RuntimeError):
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
