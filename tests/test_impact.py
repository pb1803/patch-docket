"""Cross-module, actual-git integration tests for the staged dependency engine."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from patch_docket.cli import main
from patch_docket.impact import analyze
from patch_docket.python_graph import build_graph, compare, parse


def git(repo: Path, *args: str):
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout


def put(repo, name, contents):
    target = repo / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(contents, encoding="utf-8")


@pytest.fixture
def sample(tmp_path):
    git(tmp_path, "init")
    git(tmp_path, "config", "user.email", "tests@example.invalid")
    git(tmp_path, "config", "user.name", "Test")
    put(tmp_path, "pkg/__init__.py", "")
    put(tmp_path, "pkg/core.py", "def validate(token):\n    return bool(token)\n")
    put(tmp_path, "pkg/service.py",
        "from .core import validate as check\n"
        "def authorize():\n    return check('abc')\n")
    put(tmp_path, "pkg/routes.py",
        "from .service import authorize\n"
        "def handle():\n    return authorize()\n")
    put(tmp_path, "tests/test_routes.py",
        "from pkg.routes import handle\n"
        "def test_handle():\n    assert handle()\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "baseline")
    return tmp_path


def edit_core(repo):
    put(repo, "pkg/core.py",
        "def validate(token, strict=True):\n    return bool(token) if strict else True\n")
    git(repo, "add", "pkg/core.py")


def test_staged_change_reaches_transitive_callers_and_tests(sample):
    edit_core(sample)
    report = analyze(sample)
    assert report["summary"]["staged_files"] == 1
    assert any(x["kind"] == "contract_changed" and x["symbol"] == "validate"
               for x in report["findings"])
    paths = {x["file"]: x for x in report["impacts"]}
    assert paths["pkg/service.py"]["hops"] == 1
    assert paths["pkg/routes.py"]["hops"] == 2
    assert paths["tests/test_routes.py"]["hops"] == 3
    assert all(x["relationship"] == "static_call_reference" for x in paths.values())
    assert report["suggested_tests"][0]["file"] == "tests/test_routes.py"
    assert report["suggested_tests"][0]["reason"] == "dependency_trace"
    assert any(edge["source"] == "pkg/service.py::authorize" and
               edge["target"] == "pkg/core.py::validate" and edge["line"] == 3
               for edge in report["graph"]["edges"])


def test_unstaged_edits_do_not_change_staged_analysis(sample):
    edit_core(sample)
    expected = analyze(sample)
    put(sample, "pkg/core.py", "def validate():\n    raise RuntimeError('unstaged')\n")
    actual = analyze(sample)
    assert actual["findings"] == expected["findings"]
    assert actual["impacts"] == expected["impacts"]


def test_comment_only_change_has_no_symbol_impact(sample):
    with (sample / "pkg/core.py").open("a") as f:
        f.write("\n# this does not affect the AST\n")
    git(sample, "add", "pkg/core.py")
    result = analyze(sample)
    assert result["summary"]["staged_files"] == 1
    assert not result["findings"]
    assert not result["impacts"]
    assert result["summary"]["structural_attention_score"] == 0


def test_removed_function_has_old_snapshot_evidence(sample):
    put(sample, "pkg/core.py", "def other():\n    return True\n")
    git(sample, "add", "pkg/core.py")
    result = analyze(sample)
    assert any(x["kind"] == "removed" and x["symbol"] == "validate"
               for x in result["findings"])
    impacted = {x["file"]: x for x in result["impacts"]}
    assert "pkg/service.py" in impacted
    assert any(edge["snapshot"] == "head" for edge in impacted["pkg/service.py"]["evidence"])


def test_deleted_module_reaches_importers(sample):
    git(sample, "rm", "pkg/core.py")
    result = analyze(sample)
    assert any(f["kind"] == "module_removed" for f in result["findings"])
    assert "pkg/service.py" in {x["file"] for x in result["impacts"]}


def test_renamed_module_uses_old_importers(sample):
    git(sample, "mv", "pkg/core.py", "pkg/validation.py")
    result = analyze(sample)
    assert any(f["kind"] == "module_path_changed" for f in result["findings"])
    assert "pkg/service.py" in {x["file"] for x in result["impacts"]}


def test_changed_module_constant_falls_back_to_import_edges(sample):
    put(sample, "pkg/core.py", "CONFIG = 1\n" + (sample / "pkg/core.py").read_text())
    git(sample, "add", "pkg/core.py")
    result = analyze(sample)
    assert any(f["kind"] == "module_code_changed" for f in result["findings"])
    affected = {x["file"]: x for x in result["impacts"]}
    assert "pkg/service.py" in affected
    assert affected["pkg/service.py"]["relationship"] == "potential_module_dependency"


def test_syntax_error_reported_without_executing_it(sample):
    put(sample, "pkg/core.py", "def validate(:\n pass\n")
    git(sample, "add", "pkg/core.py")
    report = analyze(sample)
    assert any(f["kind"] == "syntax_error" for f in report["findings"])
    assert any("incomplete" in msg for msg in report["warnings"])


def test_dynamic_import_not_falsely_resolved():
    core = parse("core.py", "def execute():\n    return True\n")
    dynamic = parse("client.py",
                    "from importlib import import_module\n"
                    "def work():\n    return import_module('core').execute()\n")
    edges = build_graph({"core.py": core, "client.py": dynamic}, "index")
    assert not any(e.target == "core.py::execute" for e in edges)


def test_import_alias_and_local_method_references():
    a = parse("src/pkg/core.py", "def validate():\n return 1\n")
    b = parse("src/pkg/service.py",
              "import pkg.core as security\n"
              "class Client:\n"
              "    def run(self):\n"
              "        return security.validate() + self.helper()\n"
              "    def helper(self):\n"
              "        return 1\n")
    edges = build_graph({a.path: a, b.path: b}, "index")
    endpoints = {(e.source, e.target) for e in edges}
    assert ("src/pkg/service.py::Client.run", "src/pkg/core.py::validate") in endpoints
    assert ("src/pkg/service.py::Client.run", "src/pkg/service.py::Client.helper") in endpoints


def test_white_space_changes_are_noops():
    before = parse("pkg/core.py", "def f(x):\n    return x+1\n")
    after = parse("pkg/core.py", "def f( x ):\n  return x + 1 # comment\n")
    assert compare(before, after) == []


def test_no_staged_changes(sample):
    report = analyze(sample)
    assert report["summary"]["staged_files"] == 0
    assert not report["graph"]["edges"]


def test_cli_json_report_and_no_graph(sample, capsys, tmp_path):
    edit_core(sample)
    target = tmp_path / "out.json"
    status = main(["scan", "--repo", str(sample), "--no-graph", "--output",
                   str(target), "--max-hops", "3"])
    assert status == 0
    result = json.loads(capsys.readouterr().out)
    assert result["graph"] is None
    assert result["summary"]["affected_files"] == 3
    assert json.loads(target.read_text())["schema_version"] == "0.2.0"


def test_cli_text_report(sample, capsys):
    edit_core(sample)
    assert main(["scan", "--repo", str(sample), "--format", "text"]) == 0
    txt = capsys.readouterr().out
    assert "EVIDENCE-BACKED IMPACTS" in txt
    assert "tests/test_routes.py" in txt
    assert "not probability" in txt


def test_invalid_hops(sample):
    with pytest.raises(ValueError, match="max_hops"):
        analyze(sample, max_hops=0)


def test_import_edge_has_source_line():
    core = parse("pkg/core.py", "def validate(x):\n return x\n")
    consumer = parse("pkg/service.py", "from .core import validate\n\n\ndef work():\n return validate(5)\n")
    edges = build_graph({core.path: core, consumer.path: consumer}, "index")
    assert any(e.source == "pkg/service.py::<module>" and
               e.target == "pkg/core.py::<module>" and
               e.kind == "module_import" and e.line == 1 for e in edges)


def test_shadowed_import_does_not_claim_static_call_reference():
    core = parse("pkg/core.py", "def validate(token):\n return token\n")
    client = parse("pkg/client.py",
                   "from .core import validate as check\n"
                   "def work(check):\n    return check('x')\n")
    edges = build_graph({core.path: core, client.path: client}, "index")
    assert not any(e.target == "pkg/core.py::validate" and e.kind == "calls"
                   for e in edges)


def test_unborn_repository_supports_staged_additions(tmp_path):
    git(tmp_path, "init")
    put(tmp_path, "app.py", "def serve():\n    return 1\n")
    git(tmp_path, "add", "app.py")
    result = analyze(tmp_path)
    assert result["summary"]["staged_files"] == 1
    assert any(f["kind"] == "added" for f in result["findings"])


def test_error_for_unmerged_index(tmp_path):
    # A merge-index conflict should fail explicitly instead of silently
    # dropping stage-1/2/3 entries from graph construction.
    from patch_docket.gitio import GitReadError
    git(tmp_path, "init")
    git(tmp_path, "config", "user.email", "tests@example.invalid")
    git(tmp_path, "config", "user.name", "Test")
    put(tmp_path, "conflict.py", "x=1\n")
    git(tmp_path, "add", "conflict.py")
    git(tmp_path, "commit", "-m", "base")
    git(tmp_path, "checkout", "-b", "feature")
    put(tmp_path, "conflict.py", "x=2\n")
    git(tmp_path, "commit", "-am", "feature")
    git(tmp_path, "checkout", "master")
    put(tmp_path, "conflict.py", "x=3\n")
    git(tmp_path, "commit", "-am", "other")
    cp = subprocess.run(["git", "merge", "feature"], cwd=tmp_path, capture_output=True)
    assert cp.returncode != 0
    with pytest.raises(GitReadError, match="Unmerged index"):
        analyze(tmp_path)


def test_staged_new_required_parameter_flags_impacted_call(sample):
    put(sample, "pkg/core.py",
        "def validate(token, strict):\n"
        "    return bool(token) if strict else True\n")
    git(sample, "add", "pkg/core.py")
    report = analyze(sample)
    mismatches = report["possible_call_mismatches"]
    assert len(mismatches) == 1
    issue = mismatches[0]
    assert issue["caller"] == "pkg/service.py::authorize"
    assert issue["target"] == "pkg/core.py::validate"
    assert "strict" in issue["issue"]
    assert report["summary"]["possible_call_mismatches"] == 1
    assert report["summary"]["structural_attention_score"] >= 30


def test_optional_parameter_does_not_claim_call_mismatch(sample):
    edit_core(sample)  # strict=True is backward compatible for this call.
    report = analyze(sample)
    assert not report["possible_call_mismatches"]


def test_starred_call_is_unknown_not_asserted_broken(sample):
    put(sample, "pkg/service.py",
        "from .core import validate as check\n"
        "def authorize(*args):\n"
        "    return check(*args)\n")
    git(sample, "add", "pkg/service.py")
    git(sample, "commit", "-m", "dynamic call")
    put(sample, "pkg/core.py", "def validate(token, strict):\n    return bool(token)\n")
    git(sample, "add", "pkg/core.py")
    result = analyze(sample)
    assert not result["possible_call_mismatches"]


def test_bound_self_does_not_count_as_explicit_argument():
    source = parse("pkg/example.py",
        "class Worker:\n"
        "    def run(self):\n"
        "        return self.helper()\n"
        "    def helper(self, value):\n"
        "        return value\n")
    edges = build_graph({source.path: source}, "index")
    calls = [e for e in edges if e.target == "pkg/example.py::Worker.helper"]
    assert len(calls) == 1
    assert calls[0].call_issue == "Missing required argument(s): value"


def test_keyword_argument_satisfies_required_parameter():
    core = parse("pkg/core.py", "def validate(token, strict):\n return strict\n")
    client = parse("pkg/service.py",
        "from .core import validate\n"
        "def f():\n return validate('abc', strict=True)\n")
    edges = build_graph({core.path: core, client.path: client}, "index")
    calls = [e for e in edges if e.target == "pkg/core.py::validate" and e.kind == "calls"]
    assert len(calls) == 1
    assert calls[0].call_issue is None



def test_unchanged_sources_parsed_only_once_per_scan(tmp_path, monkeypatch):
    """Unchanged HEAD/index blobs must share a parsed AST, including imports."""
    import subprocess
    import patch_docket.impact as m
    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path,
                              check=True, capture_output=True).stdout
    git("init")
    git("config", "user.email", "test@example.invalid")
    git("config", "user.name", "test")
    (tmp_path / "core.py").write_text("def api():\n    return 1\n")
    (tmp_path / "client.py").write_text("from core import api\n\ndef use():\n    return api()\n")
    (tmp_path / "other.py").write_text("def independent():\n    return 1\n")
    git("add", ".")
    git("commit", "-m", "baseline")
    (tmp_path / "core.py").write_text("def api(required):\n    return 1\n")
    git("add", "core.py")
    observed = []
    original = m.parse
    def count(path, source):
        observed.append(path)
        return original(path, source)
    monkeypatch.setattr(m, "parse", count)
    report = m.analyze(tmp_path, include_graph=False)
    assert sorted(observed) == ["client.py", "core.py", "core.py", "other.py"]
    assert report["summary"]["possible_call_mismatches"] == 1
