"""Pinned public-source call-site evidence checks.

Selected line-level annotations were inspected from public source files.
This does NOT establish exhaustive graph accuracy or observed change impact.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from patch_docket.gitio import git, snapshot
from patch_docket.python_graph import build_graph, parse


def _line(source: str, lineno: int, fragment: str) -> None:
    lines = source.splitlines()
    if not 1 <= lineno <= len(lines) or fragment not in lines[lineno - 1]:
        raise ValueError(f"Source evidence changed at line {lineno}: {fragment!r}")


def evaluate_one(repo: Path, spec: dict) -> dict:
    snap = snapshot(repo)
    revision = git(snap.root, "rev-parse", "HEAD").decode().strip()
    if revision != spec["revision"]:
        raise ValueError(
            f"{spec['slug']}: expected pinned {spec['revision']}, found {revision}"
        )
    if snap.changes:
        raise ValueError(f"{spec['slug']}: index must be clean for reference audit")
    parsed = {p: parse(p, text) for p, text in snap.sources_after.items()}
    edges = build_graph(parsed, "index")
    calls = {(e.source, e.target, e.line) for e in edges if e.kind == "calls"}
    by_site: dict[tuple[str, int], set[str]] = {}
    for e in edges:
        if e.kind == "calls":
            by_site.setdefault((e.source.split("::", 1)[0], e.line), set()).add(e.target)

    verified, missed, ambiguous, false_site = [], [], [], []
    for expected in spec["positives"]:
        path = expected["source_file"]
        if path not in snap.sources_after:
            raise ValueError(f"Missing source file: {path}")
        _line(snap.sources_after[path], expected["line"], expected["source_fragment"])
        target = expected["target_file"] + "::" + expected["target_symbol"]
        if expected["target_file"] not in parsed or (
                expected["target_symbol"] not in parsed[expected["target_file"]].symbols):
            raise ValueError(f"Missing claimed target declaration: {target}")
        source = path + "::" + expected["caller"]
        expected_edge = (source, target, expected["line"])
        found_targets = sorted(by_site.get((path, expected["line"]), set()))
        record = {
            "id": expected["id"], "source": source,
            "source_line": expected["line"], "target": target,
            "detected_targets_at_line": found_targets,
        }
        if expected_edge in calls and found_targets == [target]:
            verified.append(record)
        elif expected_edge in calls:
            ambiguous.append(record)  # Other edges on this call line also found.
        else:
            missed.append(record)
    negative_ok = []
    for expected in spec["negatives"]:
        path = expected["source_file"]
        _line(snap.sources_after[path], expected["line"], expected["source_fragment"])
        observed = sorted(by_site.get((path, expected["line"]), set()))
        record = {
            "id": expected["id"], "source_file": path,
            "line": expected["line"], "reason": expected["reason"],
            "detected_targets_at_line": observed
        }
        (false_site if observed else negative_ok).append(record)

    return {
        "repository": spec["slug"],
        "source_sha": revision,
        "selected_positive_callsite_count": len(spec["positives"]),
        "selected_negative_callsite_count": len(spec["negatives"]),
        "verified": verified,
        "missed": missed,
        "ambiguous": ambiguous,
        "negative_sites_ok": negative_ok,
        "unexpected_edges_at_negative_sites": false_site,
        "selected_positive_hit_rate": (
            len(verified) / len(spec["positives"])
            if spec["positives"] else None
        ),
        "note": "Selected syntactic call-site labels only; not runtime impact precision/recall."
    }


def evaluate(catalog: dict, paths: list[Path]) -> dict:
    if catalog["label_kind"] != "source_inspected_static_reference_only":
        raise ValueError("Unsupported label type")
    if len(paths) != len(catalog["repositories"]):
        raise ValueError("Expected one --repo per pinned source in catalog order")
    records = [evaluate_one(path, spec)
               for path, spec in zip(paths, catalog["repositories"])]
    total_positive = sum(r["selected_positive_callsite_count"] for r in records)
    correct = sum(len(r["verified"]) for r in records)
    negative = sum(r["selected_negative_callsite_count"] for r in records)
    negative_correct = sum(len(r["negative_sites_ok"]) for r in records)
    problems = sum(
        len(r["missed"]) + len(r["ambiguous"]) +
        len(r["unexpected_edges_at_negative_sites"])
        for r in records
    )
    return {
        "schema": "0.1",
        "label_type": catalog["label_kind"],
        "annotation_provenance": "Public SHA-pinned line-level source inspection, not independent review.",
        "positive_sites": total_positive,
        "correct_positive_sites": correct,
        "negative_sites": negative,
        "correct_negative_sites": negative_correct,
        "selected_positive_hit_rate": correct / total_positive if total_positive else None,
        "selected_negative_specificity": negative_correct / negative if negative else None,
        "problem_count": problems,
        "warning": ("Only selected syntactic call sites evaluated. Neither "
                    "production graph precision/recall nor actual downstream "
                    "bug/impact accuracy can be estimated from this sample."),
        "repositories": records
    }


def main(argv=None) -> int:
    cli = argparse.ArgumentParser()
    cli.add_argument("--catalog", type=Path, required=True)
    cli.add_argument("--repo", action="append", type=Path, required=True)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--strict", action="store_true")
    args = cli.parse_args(argv)
    result = evaluate(json.loads(args.catalog.read_text(encoding="utf-8")), args.repo)
    serialized = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)
    return 1 if args.strict and result["problem_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
