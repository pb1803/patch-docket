"""Risk subgroup audit — statistics, input contract and unlabeled PR boundaries."""
import json
import numpy as np
import pytest

from patch_docket.model_audit import calibration, population_stability, pr_metadata_features


def test_calibration_error_and_bin_counts():
    result = calibration([0, 1], [0.1, 0.9], bins=2)
    assert len(result["bins"]) == 2
    assert result["expected_calibration_error"] == pytest.approx(0.1)
    assert sum(c["count"] for c in result["bins"]) == 2


def test_calibration_refuses_bad_scores():
    with pytest.raises(ValueError, match="finite"):
        calibration([0, 1], [np.nan, 0.5])


def test_population_stability_sensible():
    left = np.arange(100, dtype=float)
    assert population_stability(left, left) == pytest.approx(0, abs=1e-12)
    assert population_stability(left, left + 150) > 0
    assert population_stability([1, 1, 1, 1, 1], [2, 2, 2, 2, 2]) is None


def test_pr_meta_includes_six_observed_base_features_not_hunks(tmp_path):
    record = {
        "data_type": "unlabeled_impact_candidate",
        "label_status": "unlabeled", "repo": "example/pkg",
        "changed_files": 2, "file_changes": [
            {"path": "src/core.py", "additions": 10, "deletions": 2},
            {"path": "tests/test_core.py", "additions": 5, "deletions": 1},
        ],
    }
    target = tmp_path / "prs.jsonl"
    target.write_text(json.dumps(record) + "\n")
    frame, meta = pr_metadata_features(target)
    assert meta["records"] == 1
    assert meta["labeled"] is False
    assert meta["not_available"] == ["hunks"]
    assert "hunks" not in frame.columns
    assert frame.iloc[0]["nfiles"] == 2
    assert frame.iloc[0]["la"] == 15
    assert frame.iloc[0]["ld"] == 3
    assert frame.iloc[0]["test_ratio"] == 0.5
    assert frame.iloc[0]["churn"] == 18


def test_pr_meta_refuses_fabricated_labels(tmp_path):
    target = tmp_path / "prs.jsonl"
    target.write_text(json.dumps({
        "label_status": "labeled", "changed_files": 1,
        "file_changes": [{"path": "a.py", "additions": 2, "deletions": 1}],
    }) + "\n")
    with pytest.raises(ValueError, match="explicitly unlabeled"):
        pr_metadata_features(target)


def test_pr_meta_rejects_missing_file_count(tmp_path):
    target = tmp_path / "prs.jsonl"
    target.write_text(json.dumps({
        "label_status": "unlabeled", "changed_files": 2,
        "file_changes": [{"path": "a.py", "additions": 2, "deletions": 1}],
    }) + "\n")
    with pytest.raises(ValueError, match="Incomplete"):
        pr_metadata_features(target)
