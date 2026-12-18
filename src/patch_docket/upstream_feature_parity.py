"""Compare seven local Git diff features against upstream parquet labels on real commits.

Unlike Git --numstat fixture checks, this compares independently recorded
source-dataset feature values for actual commit SHAs from a Git repository.
No project source or tests are executed. Missing/merge commits are reported.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from patch_docket.features import FEATURE_COLUMNS, parse_patch
from patch_docket.gitio import root
import pandas as pd


def _git(repo: Path, *args: str) -> tuple[int, bytes]:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, check=False, timeout=45
    )
    return result.returncode, result.stdout


def compare(dataset: Path, repo: Path, dataset_repo: str,
            sample: int = 40) -> dict:
    if not 1 <= sample <= 500:
        raise ValueError("sample must be 1..500")
    root_path = root(repo)
    # A parity audit can target one source repo; training's seven-repository
    # minimum must not reject a focused single-repository feature test.
    data = pd.read_parquet(dataset, columns=["repo", "sha", *FEATURE_COLUMNS])
    matches = data.loc[data["repo"] == dataset_repo].dropna().sort_values("sha")
    if matches.empty:
        raise ValueError(f"Source dataset has no records for {dataset_repo}")
    # Evenly choose positions without replacement using a deterministic index.
    n = len(matches)
    picks = sorted(set(
        int((i + 0.5) * n / min(sample, n))
        for i in range(min(sample, n))
    ))
    records = []
    for position in picks:
        row = matches.iloc[position]
        sha = str(row["sha"])
        status, parents = _git(root_path, "rev-list", "--parents", "-n", "1", sha)
        if status or not parents.strip():
            records.append({"sha": sha, "status": "commit_unavailable"})
            continue
        ids = parents.decode("ascii", "replace").strip().split()
        if len(ids) != 2:
            records.append({"sha": sha, "status": "root_or_merge_commit",
                            "parent_count": len(ids)-1})
            continue
        status, output = _git(
            root_path, "diff", "--no-ext-diff", "--no-textconv",
            "--no-color", "--find-renames", "--unified=0", ids[1], ids[0]
        )
        if status:
            records.append({"sha": sha, "status": "git_diff_failed"})
            continue
        current = parse_patch(output.decode("utf-8", "replace"))
        name_status, paths_data = _git(
            root_path, "diff", "--name-only", "-z", "--find-renames",
            ids[1], ids[0]
        )
        changed_paths = (
            [p.decode("utf-8", "replace") for p in paths_data.split(bytes([0])) if p]
            if name_status == 0 else []
        )
        expected = {k: float(row[k]) for k in FEATURE_COLUMNS}
        diffs = {
            k: {"dataset_value": expected[k], "patch_docket": current[k]}
            for k in FEATURE_COLUMNS
            if abs(expected[k] - current[k]) > 1e-8
        }
        records.append({
            "sha": sha, "status": "evaluated",
            "features_equal": not bool(diffs),
            "mismatched_features": diffs,
            "changed_paths": changed_paths if diffs else [],
        })
    evaluated = [r for r in records if r["status"] == "evaluated"]
    count = {k: sum(k not in r["mismatched_features"] for r in evaluated)
             for k in FEATURE_COLUMNS}
    return {
        "scope": "actual_historical_commits_vs_published_upstream_parquet_features",
        "dataset_repo": dataset_repo,
        "upstream_rows": n,
        "attempted": len(records),
        "evaluated": len(evaluated),
        "unavailable_or_skipped": len(records) - len(evaluated),
        "all_seven_features_exact": sum(r["features_equal"] for r in evaluated),
        "per_feature_exact_match_counts": count,
        "match_rate_by_feature": {
            k: count[k] / len(evaluated) if evaluated else None
            for k in FEATURE_COLUMNS
        },
        "warnings": [
            "Published dataset values, not the publisher's source-code implementation, are the reference.",
            "Git diff semantics, rename settings and test-file heuristics may differ.",
            "Mismatch is important evidence of training-to-inference domain shift.",
            "SZZ labels are not verified bugs, and this does not test impact graph precision.",
        ],
        "records": records,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--dataset-repo", required=True)
    p.add_argument("--sample", type=int, default=40)
    p.add_argument("--strict", action="store_true")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    result = compare(args.data, args.repo, args.dataset_repo, args.sample)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    summary = {k: result[k] for k in (
        "dataset_repo", "attempted", "evaluated", "all_seven_features_exact",
        "per_feature_exact_match_counts", "match_rate_by_feature"
    )}
    summary["mismatch_examples"] = [
        {"sha": r["sha"], "differences": r["mismatched_features"],
         "changed_paths": r["changed_paths"]}
        for r in result["records"]
        if r["status"] == "evaluated" and r["mismatched_features"]
    ][:12]
    print(json.dumps(summary, indent=2))
    return int(args.strict and (
        not result["evaluated"] or
        result["all_seven_features_exact"] != result["evaluated"]
    ))


if __name__ == "__main__":
    raise SystemExit(main())
