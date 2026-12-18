"""C++ staged local-header demo; static analysis only, no compilation or execution.

Creates one fresh sibling repo. 'prepare' stages a breaking header signature
and 'fix' stages both affected C++ callers. Never overwrite an existing
repository or unrelated source.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess

from patch_docket.impact import analyze

BASE = "bool verify(int token);\n"
BROKEN = "bool verify(int token, bool strict);\n"
SERVICE = '#include "core.hpp"\nbool authorize() { return verify(1); }\n'
REPAIRED = '#include "core.hpp"\nbool authorize() { return verify(1, true); }\n'
TEST = '#include "../src/core.hpp"\nbool test_verify() { return verify(1); }\n'
TEST_REPAIRED = '#include "../src/core.hpp"\nbool test_verify() { return verify(1, true); }\n'


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


def put(repo, name, code):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code, encoding="utf8", newline="\n")


def verify(repo: Path, *, fixed=False):
    report = analyze(repo, include_graph=True)
    if not any(f["file"] == "src/core.hpp" and f["symbol"] == "verify"
               and f["kind"] == "contract_changed" for f in report["findings"]):
        raise AssertionError("Missing C++ header contract change")
    warnings = report["possible_call_mismatches"]
    if fixed and warnings:
        raise AssertionError(f"Repair still mismatches: {warnings}")
    if not fixed and len(warnings) != 2:
        raise AssertionError(f"Expected two C++ caller mismatches, got {warnings}")
    if not fixed and "tests/test_verify.cpp" not in {
        t["file"] for t in report["suggested_tests"]
    }:
        raise AssertionError("Expected C++ test recommendation")
    return report


def prepare(repo: Path):
    if repo.exists():
        raise FileExistsError(f"Existing folder is not overwritten: {repo}")
    repo.mkdir(parents=True)
    git(repo, "init")
    git(repo, "config", "user.email", "cpp-demo@patch-docket.invalid")
    git(repo, "config", "user.name", "Patch Docket")
    put(repo, "src/core.hpp", BASE)
    put(repo, "src/service.cpp", SERVICE)
    put(repo, "tests/test_verify.cpp", TEST)
    put(repo, ".patch-docket-cpp-demo", "Controlled C++ fixture\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "C++ working baseline")
    put(repo, "src/core.hpp", BROKEN)
    git(repo, "add", "src/core.hpp")
    return verify(repo)


def fix(repo: Path):
    if not (repo / ".patch-docket-cpp-demo").is_file():
        raise ValueError("Not the generated C++ demo; refusing to edit files")
    if (repo / "src/core.hpp").read_text() != BROKEN:
        raise ValueError("Unexpected C++ header content; refusing to overwrite")
    if (repo / "src/service.cpp").read_text() != SERVICE:
        raise ValueError("Unexpected C++ service content; refusing to overwrite")
    if (repo / "tests/test_verify.cpp").read_text() != TEST:
        raise ValueError("Unexpected C++ test content; refusing to overwrite")
    if git(repo, "diff", "--name-only") or git(repo, "diff", "--cached", "--name-only") != "src/core.hpp":
        raise ValueError("Unrelated Git modifications; refusing repair")
    put(repo, "src/service.cpp", REPAIRED)
    put(repo, "tests/test_verify.cpp", TEST_REPAIRED)
    git(repo, "add", "src/service.cpp", "tests/test_verify.cpp")
    return verify(repo, fixed=True)


def main(argv=None):
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=("prepare", "fix"))
    cli.add_argument("--repo", type=Path, default=Path.cwd().resolve().parent / "patch-docket-cpp-demo")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args(argv)
    repo = args.repo.expanduser().resolve()
    report = prepare(repo) if args.action == "prepare" else fix(repo)
    path = args.output or Path.cwd() / "artifacts" / ("cpp_fixed.json" if args.action == "fix" else "cpp_broken.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(json.dumps({
        "status": "PASS", "repository": str(repo), "staged_files": report["staged_files"],
        "possible_mismatches": len(report["possible_call_mismatches"]),
        "suggested_tests": [x["file"] for x in report["suggested_tests"]],
        "output": str(path.resolve()),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
