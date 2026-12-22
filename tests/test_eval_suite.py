"""Evaluation reports should never be presented as real-world defect accuracy."""
from patch_docket.eval_suite import run


def test_evals_are_reproducible_and_scope_labeled():
    result = run()
    assert result["counts"]["cases"] == 4
    assert result["counts"]["positive_cases"] == 2
    assert result["counts"]["negative_cases"] == 2
    assert result["counts"]["passed"] == 4
    assert result["accepted"] is True
    assert "Not measured" in result["scientific_scope"]
