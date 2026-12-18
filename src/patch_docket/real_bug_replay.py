"""Evaluate a published real historical bug-fix patch as staged Git changes.

Safe static-only replay: callers are not executed; a published revealing test is
an external reference label, not a fresh observed failure. Restores Git index
to its original tree even if the analyzer raises.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from patch_docket.gitio import git, root
from patch_docket.impact import analyze


def _git_process(repo: Path, *args: str, data: bytes | None = None):
    return subprocess.run(
        ["git", "-C", str(repo), *args], input=data,
        capture_output=True, timeout=90, check=False
    )


def replay(repo_path: Path, patch_path: Path, expected_head: str,
           revealing_test_path: str) -> dict:
    repo = root(repo_path)
    actual_sha = git(repo, "rev-parse", "HEAD").decode().strip()
    if actual_sha != expected_head:
        raise ValueError(f"Wrong historical source SHA: {actual_sha}")
    if _git_process(repo, "diff", "--cached", "--quiet").returncode != 0:
        raise ValueError("Replay requires a clean index")
    if _git_process(repo, "diff", "--quiet").returncode != 0:
        raise ValueError("Replay requires an unmodified working tree")
    saved_tree = git(repo, "write-tree").strip().decode("ascii")
    patch = patch_path.read_bytes()
    check = _git_process(repo, "apply", "--cached", "--check", "-", data=patch)
    if check.returncode:
        raise ValueError(
            "Published fix patch does not apply to historical buggy commit: "
            + check.stderr.decode("utf-8", "replace").strip()
        )
    try:
        applied = _git_process(repo, "apply", "--cached", "-", data=patch)
        if applied.returncode:
            raise RuntimeError(
                applied.stderr.decode("utf-8", "replace")
            )
        report = analyze(repo, include_graph=False, max_hops=6)
        suggested = [t["file"] for t in report["suggested_tests"]]
        return {
            "source_revision": actual_sha,
            "source_kind": "independent_historical_bugfix_patch",
            "published_revealing_test": revealing_test_path,
            "predicted_test_paths": suggested,
            "known_test_recalled": revealing_test_path in suggested,
            "changed_files": report["staged_files"],
            "summary": report["summary"],
            "warnings": report["warnings"],
            "labels": {
                "test_file": "published_benchmark_metadata",
                "failure_observed_in_this_workflow": False,
                "static_graph_prediction": True,
            },
            "limitations": (
                "Published revealing test was not executed here. This is a "
                "single preselected historical bug case, not measured global "
                "precision/recall or a calibrated failure probability."
            ),
        }
    finally:
        result = _git_process(repo, "read-tree", saved_tree)
        if result.returncode:
            raise RuntimeError(
                "Unable to restore original Git index: " +
                result.stderr.decode("utf-8", "replace")
            )


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--patch", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--revealing-test", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = replay(args.repo, args.patch, args.expected_head, args.revealing_test)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
