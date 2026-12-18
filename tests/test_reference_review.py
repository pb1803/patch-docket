from patch_docket.reference_review import review_summary, generate
import pytest
import subprocess


def test_review_queue_remains_unlabeled_on_real_git(tmp_path):
    def g(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True,
                       capture_output=True)
    g("init")
    g("config", "user.email", "test@example.invalid")
    g("config", "user.name", "Tester")
    (tmp_path / "app.py").write_text(
        "def helper():\n    return 1\n\ndef run():\n"
        "    print(helper())\n    mystery()\n")
    g("add", "app.py")
    g("commit", "-m", "sample")
    values = generate(tmp_path, "sample/repo", per_stratum=2)
    assert values
    assert all(x["reviewer_a_label"] is None for x in values)
    assert all(x["reviewer_b_label"] is None for x in values)
    summary = review_summary(values)
    assert summary["fully_adjudicated"] is False
    assert summary["fully_reviewed_fraction_correct"] is None
    assert any(x["sample_stratum"] == "has_static_edge" for x in values)
    assert any(x["sample_stratum"] == "no_static_edge" for x in values)


def test_review_summary_never_estimates_before_agreement():
    cases = [{
        "reviewer_a_label": "correct_target",
        "reviewer_b_label": None,
    }]
    assert review_summary(cases)["fully_reviewed_fraction_correct"] is None
    cases[0]["reviewer_b_label"] = "incorrect_target"
    assert review_summary(cases)["disagreement"] == 1
    assert review_summary(cases)["fully_reviewed_fraction_correct"] is None
    cases[0]["reviewer_b_label"] = "correct_target"
    assert review_summary(cases)["fully_reviewed_fraction_correct"] == 1


def test_invalid_review_labels_rejected():
    with pytest.raises(ValueError, match="vocabulary"):
        review_summary([{"reviewer_a_label": "yes", "reviewer_b_label": "yes"}])
