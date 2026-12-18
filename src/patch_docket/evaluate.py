"""Evaluate syntactic graph edges against a small independent fixture gold set.

These are curated regression expectations, NOT observed runtime failures, human
annotations of public repositories, or an external validity estimate.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from patch_docket.python_graph import build_graph, parse


def evaluate(suite: dict) -> dict:
    totals = {"tp": 0, "fp": 0, "fn": 0}
    reports = []
    for case in suite["cases"]:
        modules = {path: parse(path, contents) for path, contents in case["files"].items()}
        errors = {p: item.error for p, item in modules.items() if item.error}
        if errors:
            raise ValueError(f"Invalid gold fixture {case['id']}: {errors}")
        edges = build_graph(modules, "index")
        actual = {(e.source, e.target) for e in edges if e.kind == "calls"}
        expected = {tuple(pair) for pair in case["expected"]}
        tp, fp, fn = actual & expected, actual - expected, expected - actual
        totals["tp"] += len(tp)
        totals["fp"] += len(fp)
        totals["fn"] += len(fn)
        reports.append({
            "id": case["id"],
            "expected": len(expected), "observed": len(actual),
            "true_positives": len(tp),
            "false_positives": sorted([list(x) for x in fp]),
            "false_negatives": sorted([list(x) for x in fn]),
        })
    tp, fp, fn = (totals[k] for k in ("tp", "fp", "fn"))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return {
        "suite_version": suite["format_version"],
        "scope": suite["label_type"],
        "cases": len(reports),
        "true_positives": tp, "false_positives": fp, "false_negatives": fn,
        "precision": precision, "recall": recall,
        "f1": (2 * precision * recall / (precision + recall)
               if precision is not None and recall is not None
               and (precision + recall) else None),
        "warning": "Fixture-only static-edge regression. Not a real-world defect or dependency-impact accuracy estimate.",
        "case_results": reports,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", type=Path,
                        default=Path("tests/fixtures/graph_gold.json"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fail-on-mismatch", action="store_true")
    args = parser.parse_args(argv)
    report = evaluate(json.loads(args.suite.read_text(encoding="utf-8")))
    print(json.dumps(report, indent=2))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 1 if args.fail_on_mismatch and (
        report["false_positives"] or report["false_negatives"]
    ) else 0


if __name__ == "__main__":
    raise SystemExit(main())
