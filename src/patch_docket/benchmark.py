"""Read-only public repository benchmark: runtime and static graph coverage.

This is NOT labeled impact-accuracy evaluation. It does not execute any
scanned repository code, import its modules or run its tests.
"""
from __future__ import annotations

import argparse
import json
import tracemalloc
from pathlib import Path
from time import perf_counter

from patch_docket.gitio import git, snapshot
from patch_docket.python_graph import build_graph, parse


def benchmark_one(path: Path) -> dict:
    started = perf_counter()
    snap = snapshot(path)
    t_snapshot = perf_counter()
    parsed = {path: parse(path, text) for path, text in snap.sources_after.items()}
    t_parse = perf_counter()
    edges = build_graph(parsed, "index")
    t_graph = perf_counter()
    call_edges = [e for e in edges if e.kind == "calls"]
    import_edges = [e for e in edges if e.kind == "module_import"]
    call_references = sum(len(m.references) for m in parsed.values())
    errors = [{"file": p, "error": m.error} for p, m in sorted(parsed.items())
              if m.error]
    skipped = sorted({f["file"] for f in snap.skipped})
    return {
        "repository": snap.root.name,
        "revision_sha": git(snap.root, "rev-parse", "HEAD").decode().strip(),
        "workload": "clean_git_index_static_ast_scan",
        "staged_changes": len(snap.changes),
        "tracked_python_files": len(set(
            p for p in snap.base_oids | snap.staged_oids if p.endswith(".py")
        )),
        "parsed_files": len(parsed),
        "parse_errors": len(errors),
        "parse_error_examples": errors[:20],
        "skipped_files": len(skipped),
        "skipped_file_examples": skipped[:20],
        "detected_symbols": sum(len(m.symbols) for m in parsed.values()),
        "static_call_expressions": call_references,
        "resolved_call_edges": len(call_edges),
        "resolved_call_edges_per_expression": (
            len(call_edges) / call_references if call_references else None
        ),
        "module_import_edges": len(import_edges),
        "graph_nodes": sum(1 + len(m.symbols) for m in parsed.values()),
        "seconds": {
            "git_index_and_blob_read": round(t_snapshot - started, 4),
            "python_ast_parsing": round(t_parse - t_snapshot, 4),
            "dependency_graph": round(t_graph - t_parse, 4),
            "total": round(t_graph - started, 4),
        },
        "interpretation": (
            "Resolved static call edge count / syntactic call expressions is "
            "coverage, NOT precision, recall, or actual downstream impact."
        ),
    }


def run(paths: list[Path], profile_memory: bool = False) -> dict:
    records = []
    for path in paths:
        result = benchmark_one(path)  # Uninstrumented timing baseline.
        if profile_memory:
            tracemalloc.start()
            try:
                benchmark_one(path)  # Separate instrumented repeat.
                _, peak = tracemalloc.get_traced_memory()
                result["peak_traced_python_allocations_mib"] = round(
                    peak / (1024 * 1024), 3
                )
                result["memory_metric"] = (
                    "tracemalloc peak Python allocations during separate "
                    "instrumented full scan; excludes unmanaged native RSS"
                )
            finally:
                tracemalloc.stop()
        records.append(result)
    return {
        "schema_version": "0.2",
        "benchmark_type": "unlabeled_read_only_real_repository",
        "limitations": [
            "Public repo SHA recorded for exact replay; pin benchmark checkout to this SHA.",
            "Timings are one uninstrumented pass on a CI runner, not a Windows benchmark.",
            "Optional tracemalloc peak is measured in a separately repeated pass, not process RSS.",
            "Static call expression resolution rate is not real-world accuracy.",
            "No runtime bugs, dependency impacts, or CI outcomes are confirmed.",
            "No application source is executed or transmitted by this benchmark.",
        ],
        "repositories": records,
    }


def main(argv=None) -> int:
    cli = argparse.ArgumentParser()
    cli.add_argument("--repo", type=Path, action="append", required=True)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--profile-memory", action="store_true",
                     help="Repeat each scan with tracemalloc and record peak Python allocations")
    args = cli.parse_args(argv)
    report = run(args.repo, profile_memory=args.profile_memory)
    output = json.dumps(report, indent=2)
    print(output)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
