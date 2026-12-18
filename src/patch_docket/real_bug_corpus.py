"""Replay multiple independently published historical fixes, statically.

Runs only in disposable CI checkouts. Git checkout and index manipulation are
restricted to the supplied benchmark workspace; project source is never
imported, installed or executed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from patch_docket.real_bug_registry import _kv
from patch_docket.real_bug_replay import replay


def _git(repo: Path, *args: str) -> str:
    cp = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, check=False, timeout=180
    )
    if cp.returncode:
        raise RuntimeError(cp.stderr.decode("utf-8", "replace").strip())
    return cp.stdout.decode("utf-8", "replace").strip()


def split_published_tests(value: str) -> list[str]:
    """BugsInPy may list several revealing tests separated by semicolons."""
    return [path.strip() for path in value.split(";") if path.strip()]


def run(repo: Path, dataset: Path, limit: int = 50, project: str = "fastapi") -> dict:
    if not 1 <= limit <= 500:
        raise ValueError("limit must be 1..500")
    if project not in {"fastapi", "black"}:
        raise ValueError("Historical corpus project must be fastapi or black")
    if not (dataset / "projects" / project / "bugs").is_dir():
        raise ValueError("Expected independently published BugsInPy metadata")
    # Requiring this marker prevents accidental modifications of the user's
    # normal repository; this is an intentionally disposable Git checkout.
    if not (repo / ".patch_docket_disposable_evaluation_checkout").is_file():
        raise ValueError("Benchmark repo lacks explicit disposable-checkout marker")
    if _git(repo, "status", "--porcelain"):
        # Ignore marker only if it is not part of Git: otherwise fail cleanly.
        status = _git(repo, "status", "--porcelain").splitlines()
        if any(not s.endswith(".patch_docket_disposable_evaluation_checkout")
               for s in status):
            raise ValueError("Git checkout has unrelated uncommitted changes")
    original_checkout_sha = _git(repo, "rev-parse", "HEAD")
    results = []
    cases = sorted(
        (dataset / "projects" / project / "bugs").glob("*/bug.info"),
        key=lambda p: int(p.parent.name)
    )[:limit]
    try:
        for info in cases:
            fields = _kv(info.read_text(encoding="utf-8"))
            buggy_sha = fields.get("buggy_commit_id", "")
            case_id = info.parent.name
            record = {"project": project, "case_id": case_id,
                      "buggy_revision": buggy_sha,
                      "published_test": fields.get("test_file")}
            try:
                _git(repo, "checkout", "--force", "--detach", buggy_sha)
                exact_sha = _git(repo, "rev-parse", "HEAD")
                known_tests = split_published_tests(fields["test_file"])
                if not known_tests:
                    raise ValueError("No independently published revealing test")
                result = replay(
                    repo, info.parent / "bug_patch.txt",
                    exact_sha, known_tests[0]
                )
                predicted = set(result["predicted_test_paths"])
                matched = [test for test in known_tests if test in predicted]
                record.update({
                    "status": "evaluated",
                    "published_tests": known_tests,
                    "matched_published_tests": matched,
                    "recommended_known_test": bool(matched),
                    "all_known_tests_recalled": len(matched) == len(known_tests),
                    "suggested_tests": result["predicted_test_paths"],
                    "changed_files": result["changed_files"],
                })
            except (ValueError, KeyError, RuntimeError, OSError,
                    subprocess.TimeoutExpired) as exc:
                record["status"] = "not_evaluable"
                record["reason"] = str(exc)[:600]
            results.append(record)
    finally:
        # Restore the original checkout as well as the index. The disposable
        # marker is untracked and therefore remains after this command.
        _git(repo, "checkout", "--force", "--detach", original_checkout_sha)
    evaluated = [r for r in results if r["status"] == "evaluated"]
    recalled = sum(r["recommended_known_test"] for r in evaluated)
    complete = sum(r["all_known_tests_recalled"] for r in evaluated)
    labeled_tests = sum(len(r["published_tests"]) for r in evaluated)
    hits = sum(len(r["matched_published_tests"]) for r in evaluated)
    return {
        "source": f"BugsInPy {project} published historical fixes",
        "project": project,
        "attempted_cases": len(results),
        "evaluated_cases": len(evaluated),
        "not_evaluable_cases": len(results) - len(evaluated),
        "cases_with_any_published_test_hit": recalled,
        "cases_with_all_published_tests_hit": complete,
        "published_test_path_labels": labeled_tests,
        "published_test_path_hits": hits,
        "any_published_test_case_recall": (
            recalled / len(evaluated) if evaluated else None
        ),
        "all_published_tests_case_recall": (
            complete / len(evaluated) if evaluated else None
        ),
        "published_test_path_label_recall": (
            hits / labeled_tests if labeled_tests else None
        ),
        "label_scope": "independently_published_revealing_test_filename",
        "observed_failures_replayed": 0,
        "limitations": [
            "Patches were applied only to a disposable staged index and never executed.",
            "The test-path hit is a ranking coverage check, not confirmed test failure.",
            "Failures to apply historical patches are excluded with explicit reasons.",
            "This report concerns one historical project and does not establish global impact precision/recall.",
        ],
        "cases": results,
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--bugsinpy", type=Path, required=True)
    p.add_argument("--limit", type=int, default=16)
    p.add_argument("--min-evaluated", type=int, default=1)
    p.add_argument("--project", choices=("fastapi", "black"), default="fastapi")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    result = run(args.repo, args.bugsinpy, args.limit, args.project)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return int(result["evaluated_cases"] < args.min_evaluated)


if __name__ == "__main__":
    raise SystemExit(main())
