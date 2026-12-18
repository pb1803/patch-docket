"""Train and evaluate a repo-disjoint, tabular SZZ-risk research baseline."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    average_precision_score, brier_score_loss, confusion_matrix,
    precision_recall_fscore_support, roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from patch_docket.features import FEATURE_COLUMNS, MODEL_FEATURE_COLUMNS, add_derived_features

LABEL = "y"
REQUIRED = ("repo", "sha", "y", *FEATURE_COLUMNS)


def load_dataset(path: Path) -> pd.DataFrame:
    frame = pd.read_parquet(path)
    missing = set(REQUIRED) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    frame = frame.loc[:, list(REQUIRED)].copy()
    frame = frame.dropna(subset=REQUIRED)
    frame = frame.loc[frame["y"].isin([0, 1])]
    frame = frame.drop_duplicates(subset=["repo", "sha"])
    for col in FEATURE_COLUMNS:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame = frame.dropna(subset=list(FEATURE_COLUMNS))
    for col in FEATURE_COLUMNS:
        if col != "test_ratio" and (frame[col] < 0).any():
            raise ValueError(f"Negative values in {col}")
    if not frame["test_ratio"].between(0, 1).all():
        raise ValueError("test_ratio must lie between 0 and 1")
    if frame["repo"].nunique() < 7:
        raise ValueError("Need at least seven repositories for held-out repo evaluation")
    if frame["y"].nunique() < 2:
        raise ValueError("Need examples of both classes")
    return frame.reset_index(drop=True)


def grouped_split(frame: pd.DataFrame, seed: int = 42) -> dict[str, pd.DataFrame]:
    """No repo may appear in more than one split."""
    outer = GroupShuffleSplit(n_splits=1, test_size=0.15, random_state=seed)
    trainval_idx, test_idx = next(outer.split(frame, groups=frame["repo"]))
    trainval = frame.iloc[trainval_idx]
    test = frame.iloc[test_idx]
    inner = GroupShuffleSplit(n_splits=1, test_size=0.176470588, random_state=seed + 1)
    train_idx, val_idx = next(inner.split(trainval, groups=trainval["repo"]))
    splits = {
        "train": trainval.iloc[train_idx].reset_index(drop=True),
        "val": trainval.iloc[val_idx].reset_index(drop=True),
        "test": test.reset_index(drop=True),
    }
    assert len(set(splits["train"].repo) & set(splits["val"].repo)) == 0
    assert len(set(splits["train"].repo) & set(splits["test"].repo)) == 0
    assert len(set(splits["val"].repo) & set(splits["test"].repo)) == 0
    return splits


def matrix(frame: pd.DataFrame) -> pd.DataFrame:
    rows = [add_derived_features(row) for row in frame.to_dict("records")]
    return pd.DataFrame(rows, columns=list(MODEL_FEATURE_COLUMNS))


def metrics(y, probs, threshold=0.5) -> dict:
    y = np.asarray(y, dtype=int)
    probs = np.asarray(probs, dtype=float)
    predictions = (probs >= threshold).astype(int)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y, predictions, average="binary", zero_division=0
    )
    return {
        "rows": int(len(y)),
        "positive_rate": float(np.mean(y)),
        "roc_auc": float(roc_auc_score(y, probs)) if len(np.unique(y)) == 2 else None,
        "average_precision": float(average_precision_score(y, probs)) if len(np.unique(y)) == 2 else None,
        "brier": float(brier_score_loss(y, probs)),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "threshold": float(threshold),
        "confusion_matrix": confusion_matrix(y, predictions, labels=[0, 1]).tolist(),
    }


def select_threshold(y, probs) -> float:
    # Tune on validation only, not on the held-out test repositories.
    thresholds = np.linspace(0.10, 0.90, 33)
    scores = [(metrics(y, probs, float(t))["f1"], float(t)) for t in thresholds]
    return max(scores, key=lambda item: (item[0], -item[1]))[1]


def candidate_models(include_random_forest: bool = False) -> dict:
    candidates = {
        "dummy_prior": DummyClassifier(strategy="prior"),
        "logistic": make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42),
        ),
        "hist_gradient_boosting": make_pipeline(
            SimpleImputer(strategy="median"),
            HistGradientBoostingClassifier(
                max_iter=120, learning_rate=0.07, max_leaf_nodes=18,
                l2_regularization=2, random_state=42,
            ),
        ),
    }
    if include_random_forest:
        candidates["random_forest"] = make_pipeline(
            SimpleImputer(strategy="median"),
            RandomForestClassifier(
                n_estimators=90, max_depth=14, min_samples_leaf=12,
                class_weight="balanced_subsample", n_jobs=2, random_state=42,
            ),
        )
    return candidates


def train(data_path: Path, output_dir: Path, seed: int = 42,
          include_random_forest: bool = False) -> dict:
    frame = load_dataset(data_path)
    splits = grouped_split(frame, seed)
    x = {name: matrix(split) for name, split in splits.items()}
    y = {name: split[LABEL].astype(int) for name, split in splits.items()}
    candidates = {}
    models = {}
    for name, model in candidate_models(include_random_forest).items():
        model.fit(x["train"], y["train"])
        probs = model.predict_proba(x["val"])[:, 1]
        candidates[name] = metrics(y["val"], probs)
        models[name] = model
    # Do not select the constant dummy, even if validation is pathological.
    eligible = ("logistic", "hist_gradient_boosting", "random_forest") if include_random_forest else ("logistic", "hist_gradient_boosting")
    selected = max(
        eligible,
        key=lambda key: candidates[key]["average_precision"] if candidates[key]["average_precision"] is not None else -1,
    )
    model = models[selected]
    threshold = select_threshold(y["val"], model.predict_proba(x["val"])[:, 1])
    test_probs = model.predict_proba(x["test"])[:, 1]
    output_dir.mkdir(parents=True, exist_ok=True)
    artifact = {
        "model": model,
        "threshold": threshold,
        "features": list(MODEL_FEATURE_COLUMNS),
        "label_definition": "SZZ-identified bug-inducing commit (weak supervision)",
        "selected_model": selected,
    }
    joblib.dump(artifact, output_dir / "risk_model.joblib")
    with data_path.open("rb") as handle:
        source_sha = hashlib.file_digest(handle, "sha256").hexdigest()
    report = {
        "model": selected,
        "dataset": "amazeng-co/git-jit-defects",
        "dataset_sha256": source_sha,
        "label": artifact["label_definition"],
        "seed": seed,
        "features": artifact["features"],
        "splits": {name: {
            "rows": len(part),
            "repos": sorted(part.repo.unique().tolist()),
            "positive_rate": float(part.y.mean()),
        } for name, part in splits.items()},
        "validation_candidates": candidates,
        "candidate_comparison": {
            "selection_metric": "validation_average_precision",
            "eligible": list(eligible),
            "random_forest_included": include_random_forest,
        },
        "held_out_test": metrics(y["test"], test_probs, threshold),
        "limitations": [
            "SZZ heuristic labels are noisy and are not verified runtime failures",
            "No test repository appears in train or validation",
            "Staged diff features approximate source dataset extraction conventions",
            "Reported scores are not calibrated probabilities or validated impact depth",
        ],
    }
    (output_dir / "metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Train held-out-repo risk baseline")
    parser.add_argument("--data", type=Path, default=Path("data/raw/commits.parquet"))
    parser.add_argument("--output", type=Path, default=Path("artifacts"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--random-forest", action="store_true",
                        help="Add a CPU-bounded Random Forest baseline to validation selection")
    args = parser.parse_args(argv)
    report = train(args.data, args.output, args.seed, include_random_forest=args.random_forest)
    print(json.dumps({
        "model": report["model"],
        "test": report["held_out_test"],
        "split_sizes": {k: v["rows"] for k, v in report["splits"].items()},
    }, indent=2))


if __name__ == "__main__":
    main()
