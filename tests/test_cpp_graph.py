"""C++ limited syntax graph: free functions/local includes only."""
from pathlib import Path
import subprocess
import pytest

from patch_docket.cpp_graph import parse, compare, build_graph, _header_for
from patch_docket.impact import analyze
from patch_docket.features import is_runnable_test_file


def _git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _write(repo, name, source):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf8")


def test_cpp_header_declaration_and_free_function_call():
    header = parse("src/core.hpp", "bool verify(int token, bool strict);\n")
    service = parse("src/service.cpp",
                    '#include "core.hpp"\n'
                    "bool authorize() { return verify(1); }\n")
    assert header.error is None and service.error is None
    assert "verify" in header.symbols
    assert header.symbols["verify"].required == 2
    graph = build_graph({header.path: header, service.path: service}, "index")
    calls = [edge for edge in graph if edge.kind == "calls"
             and edge.target == "src/core.hpp::verify"]
    assert len(calls) == 1
    assert calls[0].source == "src/service.cpp::authorize"
    assert calls[0].call_issue and "2 positional" in calls[0].call_issue


def test_cpp_headers_cannot_be_resolved_outside_workspace():
    assert _header_for("src/main.cpp", "../../outside.hpp", {"outside.hpp"}) is None


def test_cpp_includes_are_not_automatically_global_symbols():
    first = parse("src/one.hpp", "bool verify(int token);\n")
    second = parse("src/two.hpp", "bool verify(int token, int strict);\n")
    caller = parse("src/app.cpp",
                   '#include "one.hpp"\n#include "two.hpp"\n'
                   "bool serve() { return verify(1); }\n")
    edges = build_graph({first.path: first, second.path: second, caller.path: caller}, "index")
    assert not any(e.kind == "calls" and e.target.endswith("::verify") for e in edges)


def test_real_staged_cpp_header_break_and_fix(tmp_path):
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.name", "Test")
    _git(tmp_path, "config", "user.email", "test@example.invalid")
    _write(tmp_path, "src/core.hpp", "bool verify(int token);\n")
    _write(tmp_path, "src/service.cpp",
           '#include "core.hpp"\n'
           "bool authorize() { return verify(1); }\n")
    _write(tmp_path, "tests/test_core.cpp",
           '#include "../src/core.hpp"\n'
           "bool test_core() { return verify(1); }\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "baseline")
    _write(tmp_path, "src/core.hpp", "bool verify(int token, bool strict);\n")
    _git(tmp_path, "add", "src/core.hpp")
    report = analyze(tmp_path)
    assert report["staged_files"] == 1
    assert report["language_coverage"]["cpp_symbol_analyzer_files"] == 1
    assert any(f["kind"] == "contract_changed" and f["symbol"] == "verify"
               for f in report["findings"])
    assert "src/service.cpp" in {x["file"] for x in report["impacts"]}
    assert "tests/test_core.cpp" in {x["file"] for x in report["suggested_tests"]}
    assert any(m["caller"] == "src/service.cpp::authorize"
               for m in report["possible_call_mismatches"])
    _write(tmp_path, "src/service.cpp",
           '#include "core.hpp"\n'
           "bool authorize() { return verify(1, true); }\n")
    _write(tmp_path, "tests/test_core.cpp",
           '#include "../src/core.hpp"\n'
           "bool test_core() { return verify(1, true); }\n")
    _git(tmp_path, "add", "src/service.cpp", "tests/test_core.cpp")
    fixed = analyze(tmp_path)
    assert not fixed["possible_call_mismatches"]


def test_cpp_free_function_body_change():
    old = parse("src/app.cpp", "int compute(int x) { return x + 1; }\n")
    new = parse("src/app.cpp", "int compute(int x) { return x + 2; }\n")
    assert compare(old, new)[0]["kind"] == "implementation_changed"


def test_cpp_runnable_test_names():
    assert is_runnable_test_file("tests/test_core.cpp")
    assert is_runnable_test_file("src/engine_test.cpp")
    assert not is_runnable_test_file("src/engine.cpp")
