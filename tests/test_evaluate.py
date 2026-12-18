"""Gold fixture graph regression and metric sanity tests."""
import json
from pathlib import Path

from patch_docket.evaluate import evaluate


GOLD = Path(__file__).parent / "fixtures" / "graph_gold.json"


def test_curated_static_graph_fixtures():
    suite = json.loads(GOLD.read_text(encoding="utf-8"))
    report = evaluate(suite)
    assert report["cases"] >= 12
    assert report["false_positives"] == 0, report["case_results"]
    assert report["false_negatives"] == 0, report["case_results"]
    assert report["precision"] == 1
    assert report["recall"] == 1
    # These are only toy static references, never claim production accuracy.
    assert "Not a real-world" in report["warning"]


def test_evaluator_detects_omission_and_extra_edges():
    suite = {
        "format_version": "fixture",
        "label_type": "test",
        "cases": [{
            "id": "self_call",
            "files": {"a.py": "def helper():\n return 1\n\ndef run():\n return helper()\n"},
            "expected": [["a.py::run", "a.py::missing"]],
        }],
    }
    report = evaluate(suite)
    assert report["false_positives"] == 1
    assert report["false_negatives"] == 1
    assert report["true_positives"] == 0
