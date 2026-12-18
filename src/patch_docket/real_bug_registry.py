"""Register independently published real-bug metadata, without executing code.

BugsInPy contains historical buggy/fixed commit pairs and revealing tests.
BugsJS includes precomputed bug metadata and some failed-test counts.
Neither directly labels Patch Docket's dependency edges or justifies an
impact-precision figure. In particular: do NOT combine with SZZ labels.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from io import StringIO
import json
from pathlib import Path
import re

import requests

from patch_docket.features import parse_patch


BUGSINPY_PIN = "11c5f1eea954a42132cfd06bf257766a7963e0fd"
BUGSJS_PIN = "7abbad3e4df12cd5294110bb5db11b7d5bc758a6"
BUGSJS_RAW = (
    "https://raw.githubusercontent.com/BugsJS/bug-dataset/"
    + BUGSJS_PIN + "/"
)
_SHA = re.compile(r"^[0-9a-f]{7,40}$")


def _kv(text: str) -> dict[str, str]:
    values = {}
    for line in text.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        name, sep, raw = line.partition("=")
        if not sep:
            continue
        value = raw.strip().strip('"').strip("'")
        values[name.strip()] = value
    return values


def collect_bugsinpy(root: Path) -> list[dict]:
    if not (root / "projects").is_dir():
        raise ValueError("Expected an official BugsInPy source checkout")
    records = []
    for path in sorted((root / "projects").glob("*/bugs/*/bug.info")):
        fields = _kv(path.read_text(encoding="utf-8"))
        buggy, fixed = fields.get("buggy_commit_id"), fields.get("fixed_commit_id")
        if not buggy or not fixed or not _SHA.fullmatch(buggy) or not _SHA.fullmatch(fixed):
            # Preserve statistics of incomplete metadata separately in the report.
            records.append({
                "dataset": "BugsInPy", "project": path.parts[-4],
                "case_id": path.parent.name, "metadata_valid": False,
                "note": "No verified commit-SHA pair in metadata",
            })
            continue
        patch_file = path.parent / "bug_patch.txt"
        # Independently curated fix patch; recorded as historical evidence,
        # not a staged-code input or learned graph-impact label.
        fix_stats = (parse_patch(patch_file.read_text(encoding="utf-8", errors="replace"))
                     if patch_file.is_file() else None)
        records.append({
            "dataset": "BugsInPy", "project": path.parts[-4],
            "case_id": path.parent.name,
            "historical_fix_patch_git_features": fix_stats,
            "buggy_commit": buggy, "fixed_commit": fixed,
            "abbreviated_sha": len(buggy) < 40 or len(fixed) < 40,
            "python_version": fields.get("python_version"),
            "test_file": fields.get("test_file"),
            "metadata_valid": True,
            "source_path": str(path.relative_to(root)).replace("\\", "/"),
            "test_reproduced_by_patch_docket": False,
            "impact_label": None,
        })
    if not records:
        raise ValueError("No BugsInPy bug metadata found")
    return records


def _fetch_text(session, path: str) -> str:
    url = BUGSJS_RAW + path
    response = session.get(url, timeout=40)
    response.raise_for_status()
    return response.text


def collect_bugsjs(session=None) -> list[dict]:
    session = session or requests.Session()
    projects = list(csv.DictReader(StringIO(_fetch_text(session, "Projects.csv")),
                                   delimiter=";"))
    records = []
    for item in projects:
        name = item["Name"]
        rows = csv.DictReader(
            StringIO(_fetch_text(session, f"Projects/{name}/{name}_bugs.csv")),
            delimiter=";",
        )
        for row in rows:
            if not row.get("ID"):
                continue
            tests = int(row["Number of tests"])
            failed = int(row["Number of failed tests"])
            if tests < 0 or failed < 0 or failed > tests:
                raise ValueError(f"Invalid BugsJS test counts for {name}")
            records.append({
                "dataset": "BugsJS",
                "project": name, "case_id": row["ID"],
                "repository_url": item["Repository url"],
                "reported_test_count": tests,
                "reported_failed_test_count": failed,
                "reported_bug_category": row.get("Bug category"),
                "metadata_valid": True,
                "test_reproduced_by_patch_docket": False,
                "impact_label": None,
            })
    if not records:
        raise ValueError("No BugsJS metadata rows found")
    return records


def summarize(bugsinpy: list[dict], bugsjs: list[dict]) -> dict:
    valid_py = [r for r in bugsinpy if r.get("metadata_valid")]
    return {
        "schema_version": "0.1",
        "sources": {
            "BugsInPy": {
                "source": "https://github.com/soarsmu/BugsInPy",
                "revision": BUGSINPY_PIN,
                "metadata_records": len(bugsinpy),
                "valid_buggy_fixed_sha_pairs": len(valid_py),
                "fully_qualified_sha_pairs": sum(not r["abbreviated_sha"] for r in valid_py),
                "cases_with_historical_fix_patch": sum(r["historical_fix_patch_git_features"] is not None for r in valid_py),
                "abbreviated_sha_cases_need_resolution": sum(r["abbreviated_sha"] for r in valid_py),
                "projects": len({r["project"] for r in bugsinpy}),
            },
            "BugsJS": {
                "source": "https://github.com/BugsJS/bug-dataset",
                "revision": BUGSJS_PIN,
                "metadata_records": len(bugsjs),
                "projects": len({r["project"] for r in bugsjs}),
                "cases_with_published_nonzero_failed_test_count": sum(
                    r["reported_failed_test_count"] > 0 for r in bugsjs
                ),
            },
        },
        "sample_records": (valid_py[:5] + bugsjs[:5]),
        "limitations": [
            "Independent real-bug metadata, NOT the historical SZZ training label.",
            "BugsInPy buggy/fixed pairs were not checked out, installed or tested here.",
            "Abbreviated BugsInPy commit IDs require explicit expansion against source Git history before checkout.",
            "BugsJS failed-test counts were published by the dataset authors, not newly executed.",
            "No causal graph edges or impacted file labels are inferred from this metadata.",
            "BugsInPy fix-patch file statistics describe a past repair, not prediction-time Git changes.",
            "No model metrics or graph impact precision/recall are computed from this registry.",
        ],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bugsinpy-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args(argv)
    py = collect_bugsinpy(args.bugsinpy_dir)
    js = collect_bugsjs()
    output = summarize(py, js)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
