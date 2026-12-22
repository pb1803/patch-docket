"""Whole-worktree source architecture from tracked Git index blobs.

No staged edit is required. This reads every eligible tracked Python,
JavaScript/TypeScript and bounded C++ file within the existing safety caps.
It is a static source dependency graph, NOT runtime service topology.
"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
from patch_docket.gitio import snapshot
from patch_docket.python_graph import parse as python_parse, build_graph as python_edges
from patch_docket.js_graph import supported as js_supported, parse as js_parse, build_graph as js_edges
from patch_docket.cpp_graph import supported as cpp_supported, parse as cpp_parse, build_graph as cpp_edges

MAX_EDGES = 5000


def analyze_architecture(path: str | Path = ".") -> dict:
    snap = snapshot(path)
    python = {p: python_parse(p, code) for p, code in snap.sources_after.items()
              if p.endswith(".py")}
    js = {p: js_parse(p, code) for p, code in snap.sources_after.items()
          if js_supported(p)}
    cpp = {p: cpp_parse(p, code) for p, code in snap.sources_after.items()
           if cpp_supported(p)}
    warnings = [
        {"file": p, "error": module.error}
        for p, module in {**python, **js, **cpp}.items()
        if module.error
    ]
    syntactic = (python_edges(python, "index") +
                 js_edges(js, "index") +
                 cpp_edges(cpp, "index"))
    dependencies = {}
    for edge in syntactic:
        source, target = edge.source.split("::", 1)[0], edge.target.split("::", 1)[0]
        if source == target:
            continue
        key = (source, target, edge.kind)
        current = dependencies.get(key)
        if current is None or edge.line < current["line"]:
            dependencies[key] = {
                "from": source, "to": target, "kind": edge.kind,
                "line": edge.line, "evidence": "static_source_reference",
            }
    all_edges = sorted(dependencies.values(),
                       key=lambda e: (e["from"], e["to"], e["kind"]))
    file_languages = Counter(
        "Python" if p.endswith(".py") else "JavaScript/TypeScript"
        if js_supported(p) else "C++"
        for p in snap.sources_after
    )
    clusters = Counter(
        (p.split("/")[0] if "/" in p else "(root)")
        for p in snap.sources_after
    )
    return {
        "schema_version": "1.0",
        "repository": snap.root.name,
        "scope": "All tracked, parseable supported-language index sources inside safety caps",
        "tracked_source_files": len(snap.sources_after),
        "languages": dict(file_languages),
        "components": [{"name": name, "files": count}
                       for name, count in clusters.most_common(30)],
        "graph": {
            "nodes": sorted(snap.sources_after),
            "edges": all_edges[:MAX_EDGES],
            "truncated": len(all_edges) > MAX_EDGES,
        },
        "skipped": snap.skipped,
        "parse_warnings": warnings,
        "limitations": [
            "Static imports/call references, not verified runtime service relationships.",
            "C++ macros/templates/overloads and dynamic JS/TS routing are not fully resolved.",
            "Only supported language source files are included in the graph.",
            "All source is read from Git index blobs; repository code is never executed.",
        ],
    }


def to_mermaid(report: dict, limit: int = 80) -> str:
    selected = report["graph"]["edges"][:limit]
    file_paths = sorted({path for edge in selected
                         for path in (edge["from"], edge["to"])})
    if not file_paths:
        file_paths = report["graph"]["nodes"][:30]
    identifiers = {p: f"F{i}" for i, p in enumerate(file_paths)}
    lines = ["flowchart LR"]
    for path, key in identifiers.items():
        label = path.replace('"', "'").replace("\n", " ")
        lines.append(f'  {key}["{label}"]')
    for edge in selected:
        lines.append(f'  {identifiers[edge["from"]]} --> {identifiers[edge["to"]]}')
    if report["graph"]["truncated"] or len(report["graph"]["edges"]) > limit:
        lines.append("  %% Diagram is truncated; see the JSON report for coverage.")
    return "\n".join(lines) + "\n"
