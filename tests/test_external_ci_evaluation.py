"""Independent observed CI outcomes are a *proxy*, not confirmed defects."""
from scripts.external_ci_evaluation import (
    github_features, known_ci_label, metrics,
)


def test_ci_label_requires_observed_conclusions():
    assert known_ci_label([]) is None
    assert known_ci_label([{"status": "in_progress", "conclusion": None}]) is None
    assert known_ci_label([{"status": "completed", "conclusion": "success"}]) == 0
    assert known_ci_label([{"status": "completed", "conclusion": "failure"}]) == 1


def test_feature_abstention_on_partial_patch():
    assert github_features([{"filename": "src/main.py", "additions": 4, "deletions": 1}]) is None
    values = github_features([{"filename": "src/main.py", "additions": 4, "deletions": 1,
                               "patch": "@@ -1 +1 @@\n-old\n+new"}])
    assert values["nfiles"] == 1 and values["hunks"] == 1


def test_single_class_does_not_fabricate_auc():
    report = metrics([{"observed_ci_failure": 0, "experimental_szz_score": 0.6}], 0.275)
    assert report["status"] == "single_class"
    assert report["roc_auc"] is None


def test_proxy_metric_perfect_separation():
    rows = [{"observed_ci_failure": 0, "experimental_szz_score": 0.2},
            {"observed_ci_failure": 1, "experimental_szz_score": 0.8}]
    result = metrics(rows, 0.5)
    assert result["roc_auc"] == 1
    assert result["average_precision"] == 1
    assert result["f1"] == 1
