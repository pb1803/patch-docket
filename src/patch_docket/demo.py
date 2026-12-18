"""Reproducible staged-change demo for the Patch Docket local dashboard.

Creates a fresh sibling Git repo with a working baseline, stages an
intentional required-argument break, verifies static impact, and (from CLI
only) runs the controlled test to demonstrate the TypeError and fix.
Refuses to overwrite existing folders or non-demo code.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from patch_docket.impact import analyze

MARKER = ".patch-docket-demo"
AUTH_BASE = 'def verify_user(username):\n    return username == "admin"\n'
AUTH_BROKEN = (
    'def verify_user(username, password):\n'
    '    return username == "admin" and password == "1234"\n'
)
SERVICE_BASE = (
    "from auth import verify_user\n\n\n"
    "def login():\n"
    '    return verify_user("admin")\n'
)
SERVICE_FIXED = (
    "from auth import verify_user\n\n\n"
    "def login():\n"
    '    return verify_user("admin", "1234")\n'
)
TEST_FILE = (
    "from service import login\n\n\n"
    "def test_login():\n"
    "    assert login() is True\n"
)


def default_destination() -> Path:
    return (Path.cwd().resolve().parent / "patch-docket-demo").resolve()


def _git(folder: Path, *args: str) -> str:
    env = os.environ.copy()
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR",
                 "GIT_INDEX_FILE", "GIT_CEILING_DIRECTORIES"):
        env.pop(name, None)
    result = subprocess.run(
        ["git", *args], cwd=folder, env=env, check=True,
        capture_output=True, text=True, timeout=40,
        encoding="utf-8", errors="replace",
    )
    return result.stdout.strip()


def _write(folder: Path, name: str, content: str) -> None:
    file = folder / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content, encoding="utf-8", newline="\n")


def _assert_demo(folder: Path) -> None:
    if not (folder / MARKER).is_file():
        raise ValueError("Not a Patch Docket demo: refusing to modify unrelated files")
    worktree = _git(folder, "rev-parse", "--show-toplevel")
    if Path(worktree).resolve() != folder.resolve():
        raise ValueError("Demo must be its own independent Git repository")


def _check(report: dict, *, broken: bool) -> None:
    if not any(f["file"] == "auth.py" for f in report["findings"]):
        raise AssertionError("Expected changed auth.py function signature")
    affected = {r["file"] for r in report["impacts"]}
    expected_impacts = ({"service.py", "tests/test_service.py"} if broken
                        else {"tests/test_service.py"})
    # Once service.py is itself staged, it is correctly excluded from the
    # "other affected files" list rather than counted twice.
    if not expected_impacts.issubset(affected):
        raise AssertionError(f"Missing source-level downstream references: {affected}")
    tests = {r["file"] for r in report["suggested_tests"]}
    if "tests/test_service.py" not in tests:
        raise AssertionError(f"Expected recommended test path: {tests}")
    issues = report["possible_call_mismatches"]
    if broken and not any(
        x["caller"] == "service.py::login"
        and x["target"] == "auth.py::verify_user"
        and "password" in x["issue"]
        for x in issues
    ):
        raise AssertionError(f"Expected missing-password call mismatch: {issues}")
    if not broken and issues:
        raise AssertionError(f"Old argument mismatch remains after repair: {issues}")


def prepare(destination: Path) -> dict:
    """Initialize independent repo; refuse any preexisting target."""
    folder = destination.expanduser().resolve()
    if folder.exists():
        raise FileExistsError(
            f"Destination exists: {folder}. Run verify/fix or choose a new --destination."
        )
    folder.mkdir(parents=True)
    _write(folder, "auth.py", AUTH_BASE)
    _write(folder, "service.py", SERVICE_BASE)
    _write(folder, "tests/test_service.py", TEST_FILE)
    _write(folder, "README.md", (
        "# Patch Docket demo\n\n"
        "HEAD is a working baseline. The staged auth.py edit adds a required "
        "password argument, while service.py still supplies one argument. "
        "Run the dashboard to inspect its source-level impact. "
        "The CLI separately tests the expected TypeError and fix.\n"
    ))
    _write(folder, MARKER, "Patch Docket controlled sample repository\n")
    _write(folder, ".gitignore", "__pycache__/\n.pytest_cache/\n")
    _git(folder, "init")
    _git(folder, "config", "user.name", "Patch Docket Demo")
    _git(folder, "config", "user.email", "demo@patch-docket.invalid")
    _git(folder, "add", "auth.py", "service.py", "tests/test_service.py",
         "README.md", MARKER, ".gitignore")
    _git(folder, "commit", "-m", "Working demo baseline")
    _write(folder, "auth.py", AUTH_BROKEN)
    _git(folder, "add", "auth.py")
    return verify(folder, broken=True, execute_test=False)


def verify(destination: Path, *, broken: bool = True,
           execute_test: bool = False) -> dict:
    folder = destination.expanduser().resolve()
    _assert_demo(folder)
    report = analyze(folder, max_hops=5, include_graph=True)
    _check(report, broken=broken)
    staged = _git(folder, "diff", "--cached", "--name-only").splitlines()
    expected = ["auth.py"] if broken else ["auth.py", "service.py"]
    if sorted(staged) != expected:
        raise AssertionError(f"Unexpected staged files: {staged!r}")
    if execute_test:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(folder)
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "tests/test_service.py"],
            cwd=folder, env=env, capture_output=True,
            timeout=60, check=False,
        )
        text = (completed.stdout + completed.stderr).decode("utf-8", "replace")
        if broken and (completed.returncode == 0 or "TypeError" not in text):
            raise AssertionError(f"Expected observed TypeError:\n{text}")
        if not broken and completed.returncode != 0:
            raise AssertionError(f"Expected repaired tests to pass:\n{text}")
    return report


def fix(destination: Path, *, execute_test: bool = False) -> dict:
    folder = destination.expanduser().resolve()
    _assert_demo(folder)
    if (folder / "auth.py").read_text(encoding="utf-8") != AUTH_BROKEN:
        raise ValueError("Unexpected auth.py content; refusing to overwrite changes")
    if (folder / "service.py").read_text(encoding="utf-8") != SERVICE_BASE:
        raise ValueError("Unexpected service.py content; refusing to overwrite changes")
    if (_git(folder, "diff", "--name-only")
            or _git(folder, "diff", "--cached", "--name-only") != "auth.py"):
        raise ValueError("Unexpected staged or unstaged changes; refusing repair")
    _write(folder, "service.py", SERVICE_FIXED)
    _git(folder, "add", "service.py")
    return verify(folder, broken=False, execute_test=execute_test)


def save_report(report: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "verify", "fix"))
    parser.add_argument("--destination", type=Path, default=default_destination())
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.action == "prepare":
        report = prepare(args.destination)
        verify(args.destination, broken=True, execute_test=True)
    elif args.action == "fix":
        report = fix(args.destination, execute_test=True)
    else:
        staged = _git(args.destination.resolve(), "diff", "--cached", "--name-only").splitlines()
        report = verify(args.destination, broken="service.py" not in staged, execute_test=True)
    filename = ("phase4_demo_fixed.json" if not report["possible_call_mismatches"]
                else "phase4_demo_broken.json")
    output = args.output or (Path.cwd() / "artifacts" / filename)
    save_report(report, output)
    print(json.dumps({
        "result": "PASS",
        "repository_path": str(args.destination.resolve()),
        "staged_files": report["staged_files"],
        "affected_files": [x["file"] for x in report["impacts"]],
        "suggested_tests": [x["file"] for x in report["suggested_tests"]],
        "call_mismatches": len(report["possible_call_mismatches"]),
        "report_path": str(output.resolve()),
        "dashboard": "http://127.0.0.1:5173",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
