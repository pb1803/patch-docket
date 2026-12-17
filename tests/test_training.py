import numpy as np
import pandas as pd
import pytest

from patch_docket.features import FEATURE_COLUMNS, MODEL_FEATURE_COLUMNS
from patch_docket.train import grouped_split, load_dataset, matrix, metrics, select_threshold


def dataset():
    rows = []
    for repository in range(12):
        for i in range(12):
            rows.append({
                "repo": f"org/repo{repository}", "sha": f"{repository}-{i}",
                "y": i % 4 == 0, "nfiles": 1 + i, "la": 2 + i,
                "ld": i // 2, "hunks": 1 + i // 3, "ndirs": 1,
                "nexts": 1, "test_ratio": 0.5 if i % 2 else 0.0,
            })
    return pd.DataFrame(rows)


def test_split_repositories_are_disjoint_and_complete():
    df = dataset()
    splits = grouped_split(df)
    assert sum(len(p) for p in splits.values()) == len(df)
    keys = [set(p.repo) for p in splits.values()]
    assert all(not (keys[i] & keys[j]) for i in range(3) for j in range(i + 1, 3))


def test_matrix_same_as_inference():
    result = matrix(dataset().iloc[:3])
    assert list(result.columns) == list(MODEL_FEATURE_COLUMNS)
    assert result["churn"].iloc[0] == 2.0


def test_metric_undefined_auc():
    result = metrics([0, 0], [0.2, 0.4])
    assert result["roc_auc"] is None
    assert result["average_precision"] is None


def test_threshold_chosen_without_test_set():
    threshold = select_threshold(np.array([0, 1, 1, 0]), np.array([0.1, 0.9, 0.8, 0.3]))
    assert 0.1 <= threshold <= 0.9


def test_missing_or_inconsistent_training_columns(tmp_path):
    path = tmp_path / "x.parquet"
    dataset().drop(columns=[FEATURE_COLUMNS[0]]).to_parquet(path)
    with pytest.raises(ValueError, match="Missing columns"):
        load_dataset(path)
