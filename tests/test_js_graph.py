"""Real staged JS/TS Git-index tests; project code is never executed."""
import subprocess
import pytest
from patch_docket.impact import analyze
from patch_docket.js_graph import parse, build_graph, compare, _relative_module


def git(directory, *args):
    subprocess.run(["git", *args], cwd=directory, check=True, capture_output=True)


def write(directory, name, source):
    p = directory / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(source, encoding="utf-8")


@pytest.mark.parametrize("extension", ("ts", "tsx", "js", "jsx"))
def test_js_ts_grammars(extension):
    src = ("export function verify(token: string) { return !!token; }\n"
           if extension.startswith("ts")
           else "export function verify(token) { return !!token; }\n")
    parsed = parse("src/core." + extension, src)
    assert parsed.error is None
    assert "verify" in parsed.symbols


def test_named_alias_and_missing_parameter():
    core = parse("src/core.ts",
                 "export function verify(token: string, strict: boolean) { return !!token; }\n")
    app = parse("src/app.ts",
                "import { verify as check } from './core';\n"
                "export function run() { return check('abc'); }\n")
    edges = build_graph({core.path: core, app.path: app}, "index")
    calls = [e for e in edges if e.target == "src/core.ts::verify" and e.kind == "calls"]
    assert len(calls) == 1
    assert calls[0].source == "src/app.ts::run"
    assert "2 positional" in calls[0].call_issue


def test_external_and_dynamic_imports_not_falsely_resolved():
    assert _relative_module("src/app.ts", "../core", {"core.ts"}) == "core.ts"
    assert _relative_module("src/app.ts", "external", {"src/external.ts"}) is None
    core = parse("src/core.ts", "export function check() { return true; }\n")
    client = parse("src/client.ts",
                   "export function run() { return import('./core'); }\n")
    assert not any(e.target == "src/core.ts::check"
                   for e in build_graph({core.path: core, client.path: client}, "index"))


def test_real_staged_ts_break_and_repair(tmp_path):
    git(tmp_path, "init")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "config", "user.name", "Test")
    write(tmp_path, "src/core.ts",
          "export function verify(token: string) { return !!token; }\n")
    write(tmp_path, "src/service.ts",
          "import { verify } from './core';\n"
          "export function login() { return verify('abc'); }\n")
    write(tmp_path, "tests/service.test.ts",
          "import { login } from '../src/service';\n"
          "export function testLogin() { return login(); }\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "baseline")
    write(tmp_path, "src/core.ts",
          "export function verify(token: string, strict: boolean) { return !!token && strict; }\n")
    git(tmp_path, "add", "src/core.ts")
    report = analyze(tmp_path)
    assert any(f["file"] == "src/core.ts" and f["kind"] == "contract_changed"
               for f in report["findings"])
    assert any(m["caller"] == "src/service.ts::login"
               for m in report["possible_call_mismatches"])
    assert {"src/service.ts", "tests/service.test.ts"} <= {
        m["file"] for m in report["impacts"]
    }
    assert "tests/service.test.ts" in {
        m["file"] for m in report["suggested_tests"]
    }
    assert report["language_coverage"]["js_ts_symbol_analyzer_files"] == 1
    write(tmp_path, "src/service.ts",
          "import { verify } from './core';\n"
          "export function login() { return verify('abc', true); }\n")
    git(tmp_path, "add", "src/service.ts")
    fixed = analyze(tmp_path)
    assert not fixed["possible_call_mismatches"]


def test_js_implementation_change():
    a = parse("src/a.js", "export function calc(x) { return x + 1; }\n")
    b = parse("src/a.js", "export function calc(x) { return x + 2; }\n")
    assert compare(a, b)[0]["kind"] == "implementation_changed"



def test_shadowed_named_import_parameter_not_a_dependency():
    core = parse("src/core.ts", "export function check(token: string) { return !!token; }\n")
    app = parse("src/app.ts",
                "import { check } from './core';\n"
                "export function handler(check: (token: string) => boolean) {\n"
                "  return check('local');\n}\n")
    graph = build_graph({core.path: core, app.path: app}, "index")
    assert not any(e.kind == "calls" and e.target == "src/core.ts::check"
                   for e in graph)


def test_top_level_config_change_in_js_is_reported():
    before = parse("src/config.js", "export const RETRIES = 2;\n")
    after = parse("src/config.js", "export const RETRIES = 4;\n")
    assert any(x["kind"] == "module_code_changed" for x in compare(before, after))
