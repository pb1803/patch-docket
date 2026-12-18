"""Synthetic runtime confirmation: static mismatch vs actual test failure.

Only creates and executes our own tiny disposable test project. Never runs
code from public or private repositories being inspected by the analyzer.
"""
import os
import subprocess
import sys

from patch_docket.impact import analyze


def _git(path, *args):
    return subprocess.run(
        ["git", *args], cwd=path, check=True, capture_output=True, text=True
    ).stdout


def _pytest(path):
    env = {**os.environ, "PYTHONPATH": str(path)}
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_handler.py"],
        cwd=path, env=env, capture_output=True, text=True,
        check=False, timeout=45,
    )


def test_actual_failure_and_repaired_caller_in_disposable_project(tmp_path):
    (tmp_path / "tests").mkdir()
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "synthetic@example.invalid")
    _git(tmp_path, "config", "user.name", "Synthetic Test")
    (tmp_path / "auth.py").write_text(
        "def verify(token):\n    return bool(token)\n")
    (tmp_path / "handler.py").write_text(
        "from auth import verify\n\ndef handle():\n    return verify('token')\n")
    (tmp_path / "tests/test_handler.py").write_text(
        "from handler import handle\n\ndef test_handle():\n"
        "    assert handle()\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "working example")
    before = _pytest(tmp_path)
    assert before.returncode == 0, before.stdout + before.stderr

    # Introduce a concrete breaking contract change and stage only that edit.
    (tmp_path / "auth.py").write_text(
        "def verify(token, strict):\n    return bool(token)\n")
    _git(tmp_path, "add", "auth.py")
    flagged = analyze(tmp_path, include_graph=False)
    assert any(
        m["caller"] == "handler.py::handle"
        and "strict" in m["issue"]
        for m in flagged["possible_call_mismatches"]
    )
    assert any(t["file"] == "tests/test_handler.py"
               for t in flagged["suggested_tests"])
    observed = _pytest(tmp_path)
    assert observed.returncode != 0
    assert "TypeError" in observed.stdout + observed.stderr
    assert "strict" in observed.stdout + observed.stderr

    # Repair the actual caller and show tests recover.
    (tmp_path / "handler.py").write_text(
        "from auth import verify\n\ndef handle():\n"
        "    return verify('token', True)\n")
    _git(tmp_path, "add", "handler.py")
    repaired = analyze(tmp_path, include_graph=False)
    assert not repaired["possible_call_mismatches"]
    after = _pytest(tmp_path)
    assert after.returncode == 0, after.stdout + after.stderr
