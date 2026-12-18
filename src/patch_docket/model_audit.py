"""Held-out-repository defect-risk audit and partial PR feature-domain comparison.

SZZ labels are weak heuristics. PR records are unlabeled and intentionally do
NOT contain hunks, so the PRs are NEVER scored with a fabricated feature.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

import joblib
import numpy as np
import pandas as pd

from patch_docket.features import (
    MODEL_FEATURE_COLUMNS, is_test_file,
)
from patch_docket.train import grouped_split, load_dataset, matrix, metrics


COMPARABLE_PR_FEATURES = (
    "nfiles", "la", "ld", "ndirs", "nexts", "test_ratio",
    "churn", "add_ratio", "churn_per_file",
)


def calibration(y, p, bins: int = 10) -> dict:
    labels, scores = np.asarray(y, dtype=int), np.asarray(p, dtype=float)
    if len(labels) != len(scores) or not len(scores):
        raise ValueError("Expected equally sized nonempty label and score arrays")
    if not np.isfinite(scores).all() or (scores < 0).any() or (scores > 1).any():
        raise ValueError("Scores must be finite values in [0, 1]")
    index = np.minimum((scores * bins).astype(int), bins - 1)
    rows, error = [], 0.0
    for k in range(bins):
        present = index == k
        if not present.any():
            continue
        average, observed = float(scores[present].mean()), float(labels[present].mean())
        count = int(present.sum())
        error += abs(average - observed) * count / len(labels)
        rows.append({
            "bin": k, "count": count, "average_score": average,
            "observed_szz_positive_rate": observed
        })
    return {"expected_calibration_error": float(error), "bins": rows}


def profile(values) -> dict:
    v = pd.to_numeric(pd.Series(values), errors="coerce").dropna().to_numpy(dtype=float)
    if not len(v):
        return {"rows": 0}
    return {
        "rows": int(len(v)), "mean": float(v.mean()),
        "p10": float(np.quantile(v, 0.10)),
        "median": float(np.median(v)),
        "p90": float(np.quantile(v, 0.90)),
    }


def population_stability(reference, observed) -> float | None:
    """Histogram PSI with reference quantile boundaries.

    Diagnostic shift descriptor, not an accuracy metric. Degenerate
    distributions return None rather than inventing a significance claim.
    """
    a = pd.to_numeric(pd.Series(reference), errors="coerce").dropna().to_numpy(dtype=float)
    b = pd.to_numeric(pd.Series(observed), errors="coerce").dropna().to_numpy(dtype=float)
    if len(a) < 5 or len(b) < 5:
        return None
    cut = np.unique(np.quantile(a, np.linspace(0, 1, 11)))
    if len(cut) < 2:
        return None
    bounds = np.concatenate(([-np.inf], cut[1:-1], [np.inf]))
    ac = np.histogram(a, bins=bounds)[0].astype(float)
    bc = np.histogram(b, bins=bounds)[0].astype(float)
    # Explicit 0.5 pseudocount avoids log(0), declared in output.
    ar = (ac + 0.5) / (ac.sum() + 0.5 * len(ac))
    br = (bc + 0.5) / (bc.sum() + 0.5 * len(bc))
    return float(np.sum((br - ar) * np.log(br / ar)))


def pr_metadata_features(path: Path) -> tuple[pd.DataFrame, dict]:
    """Only fields directly observable in the GitHub merged-PR metadata."""
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            files = item.get("file_changes", [])
            if not isinstance(files, list) or not files:
                continue
            if item.get("label_status") != "unlabeled":
                raise ValueError("PR dataset must be explicitly unlabeled")
            if item.get("changed_files") != len(files):
                raise ValueError("Incomplete PR changed-file metadata")
            paths = [f["path"] for f in files]
            la = sum(int(f.get("additions") or 0) for f in files)
            ld = sum(int(f.get("deletions") or 0) for f in files)
            if la < 0 or ld < 0:
                raise ValueError("Negative additions/deletions in PR metadata")
            nfiles = len(files)
            churn = la + ld
            row = {
                "nfiles": float(nfiles), "la": float(la), "ld": float(ld),
                "ndirs": float(len({p.split("/", 1)[0] if "/" in p else "." for p in paths})),
                "nexts": float(len({PurePosixPath(p).suffix.lower() or "[no-extension]" for p in paths})),
                "test_ratio": sum(is_test_file(p) for p in paths) / nfiles,
                "churn": float(churn),
                "add_ratio": la / churn if churn else 0.0,
                "churn_per_file": churn / nfiles,
            }
            rows.append(row)
    return pd.DataFrame(rows, columns=list(COMPARABLE_PR_FEATURES)), {
        "records": len(rows), "labeled": False,
        "not_available": ["hunks"],
        "note": ("Merged PR file metadata has no hunk count, so we MUST NOT "
                 "supply fabricated hunks or use the trained risk model on these PRs.")
    }


def audit(data_path: Path, model_path: Path, metrics_path: Path,
          pr_path: Path | None = None) -> dict:
    if not data_path.is_file():
        raise FileNotFoundError(data_path)
    # Deserialize only a model generated by our own trusted training pipeline.
    bundle = joblib.load(model_path)
    prior = json.loads(metrics_path.read_text(encoding="utf-8"))
    if bundle.get("features") != list(MODEL_FEATURE_COLUMNS):
        raise ValueError("Model feature schema mismatch")
    if bundle.get("selected_model") != prior["model"]:
        raise ValueError("Model and report do not describe the same experiment")
    source_sha = hashlib.sha256(data_path.read_bytes()).hexdigest()
    if source_sha != prior["dataset_sha256"]:
        raise ValueError("Dataset SHA does not match the trained model report")
    frame = load_dataset(data_path)
    split = grouped_split(frame, int(prior["seed"]))
    train, test = split["train"], split["test"]
    test_repos = sorted(test["repo"].unique().tolist())
    if test_repos != sorted(prior["splits"]["test"]["repos"]):
        raise ValueError("Test repository membership differs from model evaluation")
    test_matrix = matrix(test)
    probs = bundle["model"].predict_proba(test_matrix)[:, 1]
    threshold = float(bundle["threshold"])
    overall = metrics(test["y"], probs, threshold)
    if overall["rows"] != prior["held_out_test"]["rows"]:
        raise ValueError("Replayed test split differs from recorded run")
    by_repo = []
    for repo in test_repos:
        mask = (test["repo"].to_numpy() == repo)
        measured = metrics(test.loc[mask, "y"], probs[mask], threshold)
        by_repo.append({
            "repo": repo, **measured,
            "mean_model_score": float(np.mean(probs[mask])),
            "calibration": calibration(test.loc[mask, "y"], probs[mask])
        })
    shift = {}
    x_train = matrix(train)
    for feature in MODEL_FEATURE_COLUMNS:
        shift[feature] = {
            "train": profile(x_train[feature]),
            "held_out_test": profile(test_matrix[feature]),
            "population_stability_index": population_stability(
                x_train[feature], test_matrix[feature])
        }
    pr_section = None
    if pr_path is not None:
        pr, meta = pr_metadata_features(pr_path)
        if not len(pr):
            raise ValueError("PR metadata corpus is empty")
        pr_section = {
            "source": "public merged pull requests, UNLABELED",
            "metadata": meta,
            "comparable_features": {
                f: {
                    "historical_train": profile(x_train[f]),
                    "merged_pr_metadata": profile(pr[f]),
                    "population_stability_index": population_stability(
                        x_train[f], pr[f]),
                } for f in COMPARABLE_PR_FEATURES
            },
            "limitations": [
                "The historical training data are commits, not PRs.",
                "PR changes may aggregate many commits, making their size distributions differ.",
                "Diff feature extraction definitions may differ between sources.",
                "PRs have no SZZ outcome labels and lack hunk counts.",
                "Do NOT compute ML failure probabilities from incomplete PR metadata."
            ]
        }
    return {
        "model": prior["model"], "dataset_sha256": source_sha,
        "held_out_test": overall,
        "held_out_repository_count": len(by_repo),
        "repo_disjoint_held_out_subgroups": by_repo,
        "train_vs_held_out_feature_shift": shift,
        "train_vs_unlabeled_pr_feature_shift": pr_section,
        "calibration_warning": (
            "ECE and Brier describe fit to weak SZZ labels only. "
            "This score is not a calibrated probability of a real runtime bug."
        ),
        "population_stability_note": (
            "PSI uses reference quantile bins and a 0.5-count smoothing prior. "
            "It is a descriptive distribution-shift heuristic, not a significance test."
        )
    }


def main(argv=None) -> int:
    cli = argparse.ArgumentParser()
    cli.add_argument("--data", type=Path, required=True)
    cli.add_argument("--model", type=Path, required=True)
    cli.add_argument("--metrics", type=Path, required=True)
    cli.add_argument("--pr-candidates", type=Path)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args(argv)
    report = audit(args.data, args.model, args.metrics, args.pr_candidates)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "held_out_repositories": report["held_out_repository_count"],
        "held_out_rows": report["held_out_test"]["rows"],
        "pr_candidates": (
            report["train_vs_unlabeled_pr_feature_shift"]["metadata"]["records"]
            if report["train_vs_unlabeled_pr_feature_shift"] else 0),
        "output": str(args.output)
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
