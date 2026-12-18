"""Staged-change impact analysis: AST findings + evidence-backed reverse traversal."""
from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path

from patch_docket.features import add_derived_features, is_runnable_test_file, parse_patch
from patch_docket.gitio import git, snapshot
from patch_docket.languages import coverage
from patch_docket.js_graph import (supported as js_supported, parse as js_parse,
                                   build_graph as js_build_graph, compare as js_compare)
from patch_docket.cpp_graph import (supported as cpp_supported, parse as cpp_parse,
                                    build_graph as cpp_build_graph, compare as cpp_compare)
from patch_docket.python_graph import MODULE, build_graph, compare, parse

SCHEMA = "0.2.0"
MAX_RESULTS = 300

# A triage indicator, never called a predicted failure probability.
WEIGHTS = {
    "removed": 20,
    "contract_changed": 25,
    "implementation_changed": 6,
    "module_code_changed": 12,
    "imports_changed": 10,
    "added": 2,
    "module_path_changed": 15,
    "syntax_error": 30,
}


def _traverse(seeds: dict[str, str], edges: list, max_hops: int) -> tuple[list[dict], bool]:
    reverse = defaultdict(list)
    for edge in edges:
        reverse[edge.target].append(edge)
    for target in reverse:
        reverse[target].sort(
            key=lambda x: (x.kind != "calls", x.source, x.line, x.snapshot)
        )
    visited = set(seeds)
    queue = deque((name, name, []) for name in sorted(seeds))
    reached = []
    truncated = False
    while queue:
        current, seed, chain = queue.popleft()
        if len(chain) >= max_hops:
            continue
        for edge in reverse.get(current, []):
            if edge.source in visited:
                continue
            visited.add(edge.source)
            path = chain + [edge.as_dict()]
            relation = ("static_call_reference"
                        if all(item["kind"] == "calls" for item in path)
                        else "potential_module_dependency")
            reached.append({
                "node": edge.source,
                "file": edge.source.split("::", 1)[0],
                "symbol": edge.source.split("::", 1)[1],
                "hops": len(path),
                "relationship": relation,
                "origin": seed,
                "change": seeds[seed],
                "evidence": path,
                "explanation": (
                    f"{edge.source} depends on changed {seed} through {len(path)} "
                    f"syntactically observed edge(s). This is not proof of a failure."
                ),
            })
            if len(reached) >= MAX_RESULTS:
                truncated = True
                return reached, truncated
            queue.append((edge.source, seed, path))
    return reached, truncated


def analyze(path: str | Path = ".", max_hops: int = 5, include_graph: bool = True) -> dict:
    if not 1 <= max_hops <= 12:
        raise ValueError("max_hops must be between 1 and 12")
    snap = snapshot(path)
    # Keep the risk model's existing feature contract unchanged.
    raw_diff = git(snap.root, "diff", "--cached", "--no-ext-diff", "--no-textconv",
                   "--no-color", "--find-renames", "--unified=0").decode("utf-8", "replace")
    feature_vector = add_derived_features(parse_patch(raw_diff))
    changes = snap.changes
    report = {
        "schema_version": SCHEMA,
        "repository": snap.root.name,
        "staged_files": len(changes),
        "features": feature_vector,
        "language_coverage": coverage(changes),
        "findings": [],
        "impacts": [],
        "affected_symbols": [],
        "suggested_tests": [],
        "possible_call_mismatches": [],
        "graph": {"nodes": [], "edges": [], "direction": "consumer_to_dependency"} if include_graph else None,
        "warnings": [],
        "limitations": [
            "AST references represent source-level dependencies, not confirmed runtime execution.",
            "Python, JS/TS and limited C++ syntax are analyzed conservatively. C++ macros/templates/overloads, dynamic imports, aliases and runtime dispatch may be missed.",
            "Staged/index source is compared with HEAD; neither project code nor tests are executed.",
            "Risk triage scores and optional SZZ ML scores are not calibrated probabilities of failure.",
        ],
    }
    if not changes:
        report["summary"] = {
            "staged_files": 0, "changed_symbols": 0, "affected_files": 0,
            "direct_dependents": 0, "transitive_dependents": 0,
            "suggested_tests": 0, "possible_call_mismatches": 0,
            "structural_attention_score": 0,
            "structural_attention": "none",
        }
        return report

    # Parse unchanged HEAD/index source at most once per unique Git blob
    # and path. A rename changes the module context and must be reparsed.
    parsed_cache = {}
    def from_oid(p, code, oid):
        key = (p, oid)
        if key not in parsed_cache:
            parsed_cache[key] = parse(p, code)
        return parsed_cache[key]

    before = {p: from_oid(p, code, snap.base_oids[p])
              for p, code in snap.sources_before.items() if p.endswith(".py")}
    after = {p: from_oid(p, code, snap.staged_oids[p])
             for p, code in snap.sources_after.items() if p.endswith(".py")}
    js_cache = {}
    def from_js_oid(p, code, oid):
        key = (p, oid)
        if key not in js_cache:
            js_cache[key] = js_parse(p, code)
        return js_cache[key]
    before_js = {p: from_js_oid(p, code, snap.base_oids[p])
                 for p, code in snap.sources_before.items() if js_supported(p)}
    after_js = {p: from_js_oid(p, code, snap.staged_oids[p])
                for p, code in snap.sources_after.items() if js_supported(p)}
    cpp_cache = {}
    def from_cpp_oid(p, code, oid):
        key = (p, oid)
        if key not in cpp_cache:
            cpp_cache[key] = cpp_parse(p, code)
        return cpp_cache[key]
    before_cpp = {p: from_cpp_oid(p, code, snap.base_oids[p])
                  for p, code in snap.sources_before.items() if cpp_supported(p)}
    after_cpp = {p: from_cpp_oid(p, code, snap.staged_oids[p])
                 for p, code in snap.sources_after.items() if cpp_supported(p)}
    # Before edges matter when a function/file was deleted or renamed.
    edges = sorted(set(build_graph(before, "head") + build_graph(after, "index")
                       + js_build_graph(before_js, "head") + js_build_graph(after_js, "index")
                       + cpp_build_graph(before_cpp, "head") + cpp_build_graph(after_cpp, "index")),
                   key=lambda e: (e.source, e.target, e.kind, e.line, e.snapshot))
    findings: list[dict] = []
    seeds: dict[str, str] = {}
    changed_paths: set[str] = set()
    unsupported = []

    for change in changes:
        path_new = change["path"]
        path_old = change["previous_path"] or path_new
        changed_paths.update((path_new, path_old))
        if cpp_supported(path_new) or cpp_supported(path_old):
            prior = before_cpp.get(path_old)
            staged = after_cpp.get(path_new)
            if (prior and prior.error) or (staged and staged.error):
                for version, parsed in (("HEAD", prior), ("index", staged)):
                    if parsed and parsed.error:
                        report["warnings"].append(f"{version} {parsed.path}: {parsed.error}")
                continue
            if (path_old not in snap.sources_before and path_old in snap.base_oids or
                    path_new not in snap.sources_after and path_new in snap.staged_oids):
                report["warnings"].append(f"C++ source skipped (size/encoding): {path_new}")
                continue
            if path_old != path_new:
                findings.append({"file": path_new, "kind": "module_path_changed",
                                 "symbol": MODULE, "line": None,
                                 "description": f"C++ file moved from {path_old} to {path_new}."})
                seeds[path_old + "::" + MODULE] = "module_path_changed"
                seeds[path_new + "::" + MODULE] = "module_path_changed"
            for finding in cpp_compare(prior, staged):
                finding = {"file": path_new, "previous_file": path_old, **finding}
                findings.append(finding)
                if finding["kind"] != "added":
                    seeds[path_old + "::" + finding["symbol"]] = finding["kind"]
                seeds[path_new + "::" + finding["symbol"]] = finding["kind"]
            continue
        if js_supported(path_new) or js_supported(path_old):
            prev_js = before_js.get(path_old)
            current_js = after_js.get(path_new)
            if ((prev_js and prev_js.error) or (current_js and current_js.error)):
                for version, parsed in (("HEAD", prev_js), ("index", current_js)):
                    if parsed and parsed.error:
                        report["warnings"].append(f"{version} {parsed.path}: {parsed.error}")
                continue
            if (path_old not in snap.sources_before and path_old in snap.base_oids or
                    path_new not in snap.sources_after and path_new in snap.staged_oids):
                report["warnings"].append(f"JS/TS source skipped (size/encoding): {path_new}")
                continue
            if path_old != path_new:
                findings.append({"file": path_new, "kind": "module_path_changed",
                                 "symbol": MODULE, "line": None,
                                 "description": f"Module moved from {path_old} to {path_new}."})
                seeds[path_old + "::" + MODULE] = "module_path_changed"
                seeds[path_new + "::" + MODULE] = "module_path_changed"
            for finding in js_compare(prev_js, current_js):
                finding = {"file": path_new, "previous_file": path_old, **finding}
                findings.append(finding)
                if finding["kind"] != "added":
                    seeds[path_old + "::" + finding["symbol"]] = finding["kind"]
                seeds[path_new + "::" + finding["symbol"]] = finding["kind"]
            continue
        if not path_new.endswith(".py") and not path_old.endswith(".py"):
            unsupported.append(path_new)
            continue
        prev = before.get(path_old)
        current = after.get(path_new)
        if prev and prev.error or current and current.error:
            for version, parsed in (("HEAD", prev), ("index", current)):
                if parsed and parsed.error:
                    findings.append({"file": parsed.path, "kind": "syntax_error",
                                     "symbol": MODULE, "line": None,
                                     "description": f"{version} Python source cannot be parsed: {parsed.error}"})
                    seeds[parsed.path + "::" + MODULE] = "syntax_error"
            continue
        if (path_old not in snap.sources_before and path_old in snap.base_oids or
                path_new not in snap.sources_after and path_new in snap.staged_oids):
            report["warnings"].append(
                f"Some Python sources were skipped (size or encoding): {path_new}"
            )
            continue

        if path_old != path_new:
            findings.append({"file": path_new, "kind": "module_path_changed",
                             "symbol": MODULE, "line": None,
                             "description": f"Module moved from {path_old} to {path_new}."})
            seeds[path_old + "::" + MODULE] = "module_path_changed"
            seeds[path_new + "::" + MODULE] = "module_path_changed"

        for finding in compare(prev, current):
            finding = {"file": path_new, "previous_file": path_old, **finding}
            findings.append(finding)
            # Seed both versions so removed/moved symbols reach old call sites.
            if finding["kind"] != "added":
                seeds[path_old + "::" + finding["symbol"]] = finding["kind"]
            seeds[path_new + "::" + finding["symbol"]] = finding["kind"]

        if prev is None and current is not None:
            # New Python module cannot have old dependents, but is still a
            # new module-level change for references in the current index.
            findings.append({"file": path_new, "kind": "module_added",
                             "symbol": MODULE, "line": None,
                             "description": f"Added Python module {path_new}."})
        if current is None and prev is not None:
            findings.append({"file": path_old, "kind": "module_removed",
                             "symbol": MODULE, "line": None,
                             "description": f"Removed Python module {path_old}."})
            seeds[path_old + "::" + MODULE] = "module_path_changed"

    # Only flag a mismatch when the staged version's call targets a changed
    # contract, and the equivalent HEAD call was not already mismatched.
    head_issues = {(e.source, e.target, e.line) for e in edges
                   if e.snapshot == "head" and e.call_issue}
    possible_mismatches = {}
    for edge in edges:
        key = (edge.source, edge.target, edge.line)
        if (edge.snapshot == "index" and edge.call_issue and
                seeds.get(edge.target) == "contract_changed" and
                key not in head_issues):
            possible_mismatches[key] = {
                "caller": edge.source, "file": edge.source.split("::", 1)[0],
                "target": edge.target, "line": edge.line, "issue": edge.call_issue,
                "evidence": edge.as_dict(),
                "interpretation": "Potential static argument mismatch, not verified runtime breakage.",
            }
    report["possible_call_mismatches"] = sorted(
        possible_mismatches.values(),
        key=lambda x: (x["file"], x["line"], x["target"])
    )[:50]
    reached, limited = _traverse(seeds, edges, max_hops)
    affected = [item for item in reached if item["file"] not in changed_paths]
    # One file result, retaining the shortest and strongest evidence path.
    by_file = {}
    for item in sorted(affected, key=lambda x:
                       (x["hops"], x["relationship"] != "static_call_reference", x["file"], x["symbol"])):
        by_file.setdefault(item["file"], item)
    impacted = sorted(by_file.values(), key=lambda x: (x["hops"], x["file"]))
    report["impacts"] = impacted
    report["affected_symbols"] = sorted(
        reached, key=lambda x: (x["hops"], x["file"], x["symbol"])
    )
    report["findings"] = sorted(findings, key=lambda x: (x["file"], x["line"] or 0, x["kind"]))

    test_candidates = {}
    for item in impacted:
        if is_runnable_test_file(item["file"]):
            test_candidates[item["file"]] = {
                "file": item["file"], "reason": "dependency_trace",
                "hops": item["hops"], "evidence": item["evidence"]
            }
    # Syntactically unrelated tests with matching names are only suggested as
    # heuristics (never reported as confirmed dependency impacts).
    changed_stems = {Path(f).stem.removeprefix("test_") for f in changed_paths}
    for name in after:
        if is_runnable_test_file(name) and name not in changed_paths and name not in test_candidates:
            test_stem = Path(name).stem.removeprefix("test_")
            if test_stem in changed_stems or any(
                stem and (test_stem.endswith(stem) or stem.endswith(test_stem))
                for stem in changed_stems
            ):
                test_candidates[name] = {
                    "file": name, "reason": "filename_similarity",
                    "hops": None, "evidence": []
                }
    report["suggested_tests"] = sorted(
        test_candidates.values(), key=lambda x: (x["reason"] != "dependency_trace",
                                                x["hops"] or 100, x["file"])
    )[:30]

    if unsupported:
        report["warnings"].append(
            f"{len(unsupported)} changed file(s) lack symbol analysis; Git features only."
        )
    if snap.skipped:
        report["warnings"].append(
            f"{len(snap.skipped)} tracked file versions skipped because of encoding/size."
        )
    if limited:
        report["warnings"].append(f"Reverse traversal capped at {MAX_RESULTS} nodes.")
    if any(item["kind"] == "syntax_error" for item in findings):
        report["warnings"].append("Syntax errors make the graph incomplete.")

    # Explainable static attention indicator, deliberately independent of ML.
    attention = min(100, sum(WEIGHTS.get(f["kind"], 0) for f in findings)
                    + min(30, len(impacted) * 4)
                    + min(15, len(report["suggested_tests"]) * 2)
                    + min(40, len(report["possible_call_mismatches"]) * 25))
    level = "high" if attention >= 65 else "medium" if attention >= 30 else "low"
    report["summary"] = {
        "staged_files": len(changes),
        "changed_symbols": sum(f.get("symbol") not in (None, MODULE)
                               for f in findings),
        "affected_files": len(impacted),
        "direct_dependents": sum(x["hops"] == 1 for x in impacted),
        "transitive_dependents": sum(x["hops"] > 1 for x in impacted),
        "suggested_tests": len(report["suggested_tests"]),
        "possible_call_mismatches": len(report["possible_call_mismatches"]),
        "structural_attention_score": attention,
        "structural_attention": level,
        "score_meaning": "rule_based_review_priority_not_failure_probability",
    }
    if include_graph:
        nodes = set()
        for path, mod in {**before, **after, **before_js, **after_js, **before_cpp, **after_cpp}.items():
            nodes.add(path + "::" + MODULE)
            nodes.update(path + "::" + symbol for symbol in mod.symbols)
        report["graph"] = {
            "direction": "consumer_to_dependency",
            "nodes": [{"id": node, "file": node.split("::", 1)[0],
                       "symbol": node.split("::", 1)[1], "changed": node in seeds}
                      for node in sorted(nodes)],
            "edges": [edge.as_dict() for edge in edges],
        }
    return report


def format_text(report: dict) -> str:
    s = report["summary"]
    lines = [
        f"PATCH DOCKET | {report['repository']} | staged impact",
        "=" * 65,
        f"Staged files: {s['staged_files']}  |  Changed symbols: {s['changed_symbols']}",
        f"Potentially affected files: {s['affected_files']}  |  Tests suggested: {s['suggested_tests']}",
        f"Review priority: {s['structural_attention'].upper()} ({s['structural_attention_score']}/100 heuristic, not probability)",
        "",
        "CHANGED CODE",
    ]
    if report["findings"]:
        lines.extend(f"  - {f['file']}: {f['description']}" for f in report["findings"])
    else:
        lines.append("  - No semantic Python AST changes found.")
    lines.extend(["", "EVIDENCE-BACKED IMPACTS"])
    for item in report["impacts"]:
        lines.append(f"  - {item['file']} [{item['relationship']}; {item['hops']} hop(s)]")
        lines.append(f"    {item['symbol']} depends on {item['origin']}")
        for edge in item["evidence"]:
            lines.append(f"      {edge['source']} -> {edge['target']} "
                         f"({edge['kind']}, {edge['snapshot']}"
                         f"{':' + str(edge['line']) if edge['line'] else ''})")
    if not report["impacts"]:
        lines.append("  - None statically resolved (not proof that no impacts exist).")
    if report["possible_call_mismatches"]:
        lines.extend(["", "POSSIBLE ARGUMENT MISMATCHES (not runtime verified)"])
        lines.extend(
            f"  - {x['caller']}:{x['line']} -> {x['target']}: {x['issue']}"
            for x in report["possible_call_mismatches"]
        )
    lines.extend(["", "SUGGESTED TESTS (not executed)"])
    lines.extend(f"  - {t['file']} ({t['reason']})" for t in report["suggested_tests"])
    if not report["suggested_tests"]:
        lines.append("  - No matching tracked Python test paths found.")
    if report["warnings"]:
        lines.extend(["", "COVERAGE WARNINGS"])
        lines.extend(f"  - {warn}" for warn in report["warnings"])
    lines.extend(["", "Note: references show possible change propagation, not observed bugs."])
    return "\n".join(lines)
