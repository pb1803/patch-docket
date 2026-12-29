import json
import subprocess
import pytest
from patch_docket.feedback import record, read, summary


def init(repo):
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)


def test_local_feedback_only_and_unreviewed(tmp_path):
    init(tmp_path)
    item = record(tmp_path, "core.py::verify", "false_positive", "a"*40)
    assert item["reviewed"] is False
    rows = read(tmp_path)
    assert len(rows) == 1 and rows[0]["verdict"] == "false_positive"
    results = summary(tmp_path)
    assert results["eligible_for_training"] == 0
    assert results["breakdown"]["false_positive"] == 1
    assert len(results["dataset_sha256"]) == 64


def test_reject_bad_feedback_and_dont_store_source(tmp_path):
    init(tmp_path)
    with pytest.raises(ValueError):
        record(tmp_path, "bad\ncode", "correct")
    with pytest.raises(ValueError):
        record(tmp_path, "function", "trained_on_own_predictions")
    with pytest.raises(ValueError):
        record(tmp_path, "function", "correct", note="source\ncontent")
    assert read(tmp_path) == []


def test_feedback_append_without_clobbering(tmp_path):
    init(tmp_path)
    record(tmp_path, "a.py::one", "correct")
    record(tmp_path, "a.py::two", "unresolved")
    assert summary(tmp_path)["count"] == 2
