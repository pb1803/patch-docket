"""TypeScript staged-change demo, without executing TypeScript or tests.

Creates a fresh independent Git worktree, commits a valid baseline, then
stages a signature change. 'fix' stages its repaired caller. Existing
directories are never overwritten and generated files remain visible.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess

from patch_docket.impact import analyze


def _git(repo: Path, *args: str):
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()


def _write(repo: Path, path: str, content: str):
    output = repo / path
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8", newline="\n")


BASE = "export function verify(token: string) { return Boolean(token); }\n"
BROKEN = ("export function verify(token: string, strict: boolean) "
          "{ return Boolean(token) && strict; }\n")
CALLER = ("import { verify } from './core';\n"
          "export function authorize() { return verify('token'); }\n")
FIXED = ("import { verify } from './core';\n"
         "export function authorize() { return verify('token', true); }\n")
TEST = ("import { authorize } from '../src/service';\n"
        "export function testAuthorize() { return authorize(); }\n")


def verify(repo: Path, fixed: bool = False):
    report = analyze(repo, include_graph=True)
    found = {x["file"] for x in report["impacts"]}
    if "tests/service.test.ts" not in found:
        raise AssertionError("A published test candidate path was not traced")
    if not any(f["symbol"] == "verify" and f["kind"] == "contract_changed"
               for f in report["findings"]):
        raise AssertionError("TypeScript signature change was not detected")
    expected = 0 if fixed else 1
    count = len(report["possible_call_mismatches"])
    if count != expected:
        raise AssertionError(f"Expected {expected} TS call mismatch(es), found {count}")
    return report


def prepare(repo: Path):
    if repo.exists():
        raise FileExistsError(f"Existing directory is never overwritten: {repo}")
    repo.mkdir(parents=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "ts-demo@patch-docket.invalid")
    _git(repo, "config", "user.name", "Patch Docket")
    _write(repo, "src/core.ts", BASE)
    _write(repo, "src/service.ts", CALLER)
    _write(repo, "tests/service.test.ts", TEST)
    _write(repo, ".patch-docket-ts-demo", "controlled demo marker\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "TypeScript working baseline")
    _write(repo, "src/core.ts", BROKEN)
    _git(repo, "add", "src/core.ts")
    return verify(repo)


def fix(repo: Path):
    if not (repo / ".patch-docket-ts-demo").exists():
        raise ValueError("Not a controlled demo; refusing to edit files")
    if (repo / "src/core.ts").read_text() != BROKEN:
        raise ValueError("Unexpected staged TypeScript signature; refusing to alter project")
    if (repo / "src/service.ts").read_text() != CALLER:
        raise ValueError("Caller differs from template; refusing to overwrite")
    if _git(repo, "diff", "--name-only") or _git(repo, "diff", "--cached", "--name-only") != "src/core.ts":
        raise ValueError("Demo has unrelated Git modifications")
    _write(repo, "src/service.ts", FIXED)
    _git(repo, "add", "src/service.ts")
    return verify(repo, fixed=True)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=("prepare", "fix"))
    p.add_argument("--repo", type=Path, default=Path.cwd().resolve().parent / "patch-docket-ts-demo")
    p.add_argument("--output", type=Path)
    args = p.parse_args(argv)
    repo = args.repo.expanduser().resolve()
    result = prepare(repo) if args.action == "prepare" else fix(repo)
    path = args.output or Path.cwd() / "artifacts" / ("typescript_fixed.json" if args.action == "fix" else "typescript_broken.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "PASS", "repository": str(repo),
        "changed": result["staged_files"],
        "possible_mismatches": len(result["possible_call_mismatches"]),
        "suggested_tests": [x["file"] for x in result["suggested_tests"]],
        "json": str(path.resolve()),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
