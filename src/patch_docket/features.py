"""Seven diff-derived features shared by the training and inference contracts.

The upstream dataset's feature-extraction rules may differ subtly from Git's
unified-diff presentation. Validate this source/domain shift before deployment.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

FEATURE_COLUMNS = ("nfiles", "la", "ld", "hunks", "ndirs", "nexts", "test_ratio")
MODEL_FEATURE_COLUMNS = (
    "nfiles", "la", "ld", "hunks", "ndirs", "nexts", "test_ratio",
    "churn", "add_ratio", "churn_per_file",
)

TEST_SEGMENT = re.compile(r"(^|/)(tests?|__tests__)(/|$)", re.IGNORECASE)
TEST_NAME_TOKEN = re.compile(r"(^|[._-])tests?([._-]|$)", re.IGNORECASE)


def is_test_file(path: str) -> bool:
    """Conservative, language-agnostic path heuristic."""
    basename = PurePosixPath(path).name.lower()
    return bool(
        TEST_SEGMENT.search(path)
        or (basename.endswith(".sh") and TEST_NAME_TOKEN.search(basename))
        or basename.startswith("test_")
        or basename.endswith(("_test.py", "_test.go", ".test.js", ".spec.js", ".test.ts", ".spec.ts"))
    )


def is_runnable_test_file(path: str) -> bool:
    """Conservative test target names, separate from the SZZ test_ratio.

    A module merely inside a tests/ directory (utils.py, main.py,
    conftest.py) should not be suggested as a runnable test file.
    """
    base = PurePosixPath(path).name.lower()
    return (
        base == "test.py"
        or base.startswith("test_") and base.endswith(".py")
        or base.endswith("_test.py")
        or base.endswith((".test.js", ".spec.js", ".test.ts", ".spec.ts",
                          ".test.tsx", ".spec.tsx", ".test.jsx", ".spec.jsx",
                          "_test.cpp", ".test.cpp", ".spec.cpp"))
        or (base.startswith("test_") and base.endswith((".cpp", ".cc", ".cxx")))
    )


def file_extension(path: str) -> str:
    """Preserve dotfile names as distinct extension categories.

    PurePosixPath('.gitignore').suffix is '', but the historical corpus
    distinguishes a named dotfile from extensionless 'Makefile'.
    """
    name = PurePosixPath(path).name.lower()
    if name.startswith(".") and name.count(".") == 1:
        return name
    return PurePosixPath(path).suffix.lower() or "[no-extension]"


def parse_patch(patch: str) -> dict[str, float]:
    """Extract staged-diff features; never execute repository code.

    diff --git headers count binary/rename-only changes as changed files.
    Diff metadata lines (+++/---) are not counted as actual changed lines.
    """
    files: list[str] = []
    added = deleted = hunks = 0
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            # Git normally emits 'a/path b/path'. Split on the last b/ boundary.
            right = line.rsplit(" b/", 1)
            if len(right) == 2:
                path = right[1].strip().strip('"')
            else:
                path = line[len("diff --git "):].split(" ")[-1].removeprefix("b/").strip('"')
            files.append(path)
        elif line.startswith("@@ ") or line.startswith("@@@ "):
            hunks += 1
        elif line.startswith("+") and not line.startswith("+++"):
            added += 1
        elif line.startswith("-") and not line.startswith("---"):
            deleted += 1

    paths = sorted(set(files))
    dirs = {str(PurePosixPath(p).parent) for p in paths}
    exts = {file_extension(p) for p in paths}
    return {
        "nfiles": float(len(paths)),
        "la": float(added),
        "ld": float(deleted),
        "hunks": float(hunks),
        "ndirs": float(len(dirs)),
        "nexts": float(len(exts)),
        "test_ratio": sum(is_test_file(p) for p in paths) / len(paths) if paths else 0.0,
    }


def add_derived_features(row: dict) -> dict[str, float]:
    """Derive only values computable from a staged change."""
    base = {key: float(row[key]) for key in FEATURE_COLUMNS}
    nfiles = max(base["nfiles"], 1.0)
    churn = base["la"] + base["ld"]
    return {
        **base,
        "churn": churn,
        "add_ratio": base["la"] / churn if churn else 0.0,
        "churn_per_file": churn / nfiles,
    }
