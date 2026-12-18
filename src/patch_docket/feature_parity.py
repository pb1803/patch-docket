"""Independent staged Git statistics sanity check for any language.

Compares the patch parser against Git's machine-readable --numstat -z
rather than assuming the historical SZZ dataset used identical semantics.
This checks Git-internal consistency, NOT upstream training parity.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath

from patch_docket.features import FEATURE_COLUMNS, is_test_file, parse_patch
from patch_docket.gitio import git, root


def _entries(data: bytes) -> list[tuple[str, int, int]]:
    parts = data.split(b"\0")
    entries = []
    i = 0
    while i < len(parts):
        raw = parts[i]
        i += 1
        if not raw:
            continue
        columns = raw.split(b"\t", 2)
        if len(columns) != 3:
            raise ValueError("Malformed git --numstat -z output")
        added, deleted, path = columns
        if not path:  # Rename/copy in Git's -z protocol.
            if i + 1 >= len(parts):
                raise ValueError("Incomplete rename/copy in Git numstat")
            _old, path = parts[i], parts[i + 1]
            i += 2
        if not path:
            raise ValueError("Missing filename in Git numstat")
        # Git numstat denotes binary changes with a '-' counter.
        def count(raw):
            return 0 if raw == b"-" else int(raw)
        entries.append((path.decode("utf-8", "surrogateescape"),
                        count(added), count(deleted)))
    return entries


def validate(path: str | Path) -> dict:
    repository = root(path)
    flags = ("--cached", "--no-ext-diff", "--no-textconv",
             "--no-color", "--find-renames")
    patch = git(repository, "diff", *flags, "--unified=0").decode("utf-8", "replace")
    entries = _entries(git(repository, "diff", *flags, "--numstat", "-z"))
    paths = sorted({p for p, _a, _d in entries})
    dirs = {p.split("/", 1)[0] if "/" in p else "." for p in paths}
    extensions = {PurePosixPath(p).suffix.lower() or "[no-extension]" for p in paths}
    # An independently counted hunk still comes from Git's unified patch,
    # while file and line counts come from a different machine-readable format.
    hunks = sum(
        line.startswith(("@@ ", "@@@ ")) for line in patch.splitlines()
    )
    independent = {
        "nfiles": float(len(paths)),
        "la": float(sum(a for _p, a, _d in entries)),
        "ld": float(sum(d for _p, _a, d in entries)),
        "hunks": float(hunks),
        "ndirs": float(len(dirs)),
        "nexts": float(len(extensions)),
        "test_ratio": sum(is_test_file(p) for p in paths) / len(paths) if paths else 0.0,
    }
    observed = parse_patch(patch)
    mismatches = {
        name: {"patch_parser": observed[name], "git_numstat": independent[name]}
        for name in FEATURE_COLUMNS if abs(observed[name] - independent[name]) > 1e-9
    }
    return {
        "source": "staged_Git_index",
        "check": "patch_parser_vs_git_numstat",
        "repository": repository.name,
        "files": paths,
        "verified_feature_fields": list(FEATURE_COLUMNS),
        "patch_parser": observed,
        "git_reference": independent,
        "mismatches": mismatches,
        "passed": not bool(mismatches),
        "scope_warning": (
            "This verifies agreement with Git numstat for file/line metrics "
            "and independently enumerated paths. It does NOT verify the "
            "upstream SZZ dataset feature extractor or any ML accuracy."
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)
    result = validate(args.repo)
    document = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(document + "\n", encoding="utf-8")
    print(document)
    return int(args.strict and not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
