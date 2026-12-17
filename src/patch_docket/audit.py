"""Dataset auditing: class balance, data quality, source-repo coverage."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from patch_docket.features import FEATURE_COLUMNS
from patch_docket.train import load_dataset


def audit(data: Path, output: Path) -> dict:
    valid = load_dataset(data)
    per_repo = []
    for name, subset in valid.groupby("repo", sort=True):
        per_repo.append({
            "repo": name,
            "rows": int(len(subset)),
            "positive_count": int(subset["y"].sum()),
            "positive_rate": float(subset["y"].mean()),
            "median_added": float(subset["la"].median()),
            "median_deleted": float(subset["ld"].median()),
        })
    result = {
        "dataset": "amazeng-co/git-jit-defects",
        "validated_rows": int(len(valid)),
        "repositories": int(valid["repo"].nunique()),
        "positive_count": int(valid["y"].sum()),
        "positive_rate": float(valid["y"].mean()),
        "feature_columns": list(FEATURE_COLUMNS),
        "per_repository": per_repo,
        "warning": "SZZ heuristic labels, not confirmed downstream failures.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv=None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data/raw/commits.parquet"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/dataset_audit.json"))
    args = parser.parse_args(argv)
    result = audit(args.data, args.output)
    print(json.dumps({k: v for k, v in result.items() if k != "per_repository"}, indent=2))


if __name__ == "__main__":
    main()
