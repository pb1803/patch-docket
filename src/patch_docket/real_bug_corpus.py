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


def run(repo: Path, dataset: Path, limit: int = 50) -> dict:
    if not 1 <= limit <= 500:
        raise ValueError("limit must be 1..500")
    if not (dataset / "projects" / "fastapi" / "bugs").is_dir():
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
    results = []
    cases = sorted(
        (dataset / "projects" / "fastapi" / "bugs").glob("*/bug.info"),
        key=lambda p: int(p.parent.name)
    )[:limit]
    try:
        for info in cases:
            fields = _kv(info.read_text(encoding="utf-8"))
            buggy_sha = fields.get("buggy_commit_id", "")
            case_id = info.parent.name
            record = {"project": "fastapi", "case_id": case_id,
                      "buggy_revision": buggy_sha,
                      "published_test": fields.get("test_file")}
            try:
                _git(repo, "checkout", "--force", "--detach", buggy_sha)
                exact_sha = _git(repo, "rev-parse", "HEAD")
                result = replay(
                    repo, info.parent / "bug_patch.txt",
                    exact_sha, fields["test_file"]
                )
                record.update({
                    "status": "evaluated",
                    "recommended_known_test": result["known_test_recalled"],
                    "suggested_tests": result["predicted_test_paths"],
                    "changed_files": result["changed_files"],
                })
            except (ValueError, KeyError, RuntimeError, OSError,
                    subprocess.TimeoutExpired) as exc:
                record["status"] = "not_evaluable"
                record["reason"] = str(exc)[:600]
            results.append(record)
    finally:
        # Return to original benchmark source HEAD, not anything in user space.
        # The wrapper only runs on a verified disposable checkout marker.
        _git(repo, "reset", "--hard")
    evaluated = [r for r in results if r["status"] == "evaluated"]
    recalled = sum(r["recommended_known_test"] for r in evaluated)
    return {
        "source": "BugsInPy FastAPI published historical fixes",
        "attempted_cases": len(results),
        "evaluated_cases": len(evaluated),
        "not_evaluable_cases": len(results) - len(evaluated),
        "published_test_path_hits": recalled,
        "published_test_path_recall_on_evaluable_cases": (
            recalled / len(evaluated) if evaluated else None
        ),
        "label_scope": "independently_published_revealing_test_filename",
        "observed_failures_replayed": 0,
        "limitations": [
            "Patches were applied only to a disposable staged index and never executed.",
            "The test-path hit is a ranking coverage check, not confirmed test failure.",
            "Failures to apply historical patches are excluded with explicit reasons.",
            "This is only one historical project: no global multi-language impact precision/recall claim.",
        ],
        "cases": results,
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--bugsinpy", type=Path, required=True)
    p.add_argument("--limit", type=int, default=16)
    p.add_argument("--min-evaluated", type=int, default=1)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    result = run(args.repo, args.bugsinpy, args.limit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return int(result["evaluated_cases"] < args.min_evaluated)


if __name__ == "__main__":
    raise SystemExit(main())
