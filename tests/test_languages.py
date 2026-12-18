import subprocess

from patch_docket.languages import coverage, describe


def test_language_capability_is_explicit():
    assert describe("src/index.tsx")["language"] == "TypeScript"
    assert describe("src/main.cpp")["language"] == "C++"
    assert describe("src/service.go")["language"] == "Go"
    assert describe("build.gradle")["is_build_or_dependency_manifest"]
    assert describe("package.json")["detail_level"] == "git_diff_features_only"
    assert describe("app.py")["detail_level"] == "python_ast_symbols"
    assert describe("src/index.tsx")["detail_level"] == "js_ts_ast_symbols"


def test_mixed_stack_report_does_not_claim_ast_support():
    result = coverage([
        {"path": "app.py", "status": "M"},
        {"path": "frontend/app.tsx", "status": "M"},
        {"path": "src/main.cpp", "status": "A"},
        {"path": "package.json", "status": "M"},
        {"path": "main.go", "status": "M"},
        {"path": "service.rs", "status": "M"},
    ])
    assert result["python_symbol_analyzer_files"] == 1
    assert result["git_diff_only_files"] == 3
    assert result["js_ts_symbol_analyzer_files"] == 1
    assert result["cpp_symbol_analyzer_files"] == 1
    assert len(result["staged_files"]) == 6
    assert "JS/TS" in result["notice"]


def test_full_mixed_stack_impact_cli(tmp_path):
    from patch_docket.impact import analyze
    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=tmp_path, check=True,
            capture_output=True, text=True
        ).stdout.strip()
    git("init")
    git("config", "user.email", "local@example.invalid")
    git("config", "user.name", "test")
    examples = {
        "src/app.py": "def run():\n    return 1\n",
        "frontend/index.tsx": "export const answer = 42;\n",
        "native/main.cpp": "int main() { return 0; }\n",
        "backend/main.go": "package main\nfunc main() {}\n",
        "Cargo.toml": '[package]\nname = "demo"\nversion = "0.1"\n',
    }
    for name, body in examples.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    git("add", ".")
    git("commit", "-m", "initial")
    for name, body in examples.items():
        (tmp_path / name).write_text(body + "\n")
    git("add", ".")
    report = analyze(tmp_path, include_graph=False)
    scope = report["language_coverage"]
    assert scope["git_diff_only_files"] == 2
    assert scope["js_ts_symbol_analyzer_files"] == 1
    assert scope["cpp_symbol_analyzer_files"] == 1
    assert scope["python_symbol_analyzer_files"] == 1
    assert report["staged_files"] == 5
    assert report["features"]["nfiles"] == 5.0
    assert any("lack symbol analysis" in warning for warning in report["warnings"])



def test_missing_js_cpp_grammars_downgrade_to_git_only(monkeypatch):
    import patch_docket.languages as lang
    real = lang.find_spec
    def unavailable(name):
        if name in {"tree_sitter_typescript", "tree_sitter_javascript", "tree_sitter_cpp"}:
            return None
        return real(name)
    monkeypatch.setattr(lang, "find_spec", unavailable)
    for name in ("src/main.tsx", "src/main.jsx", "src/main.cpp"):
        item = lang.describe(name)
        assert item["detail_level"] == "git_diff_features_only"
        assert "Install optional" in item["missing_analyzer_dependency"]
    summary = lang.coverage([
        {"path": "src/main.tsx", "status": "M"},
        {"path": "src/main.cpp", "status": "M"},
    ])
    assert summary["git_diff_only_files"] == 2
    assert summary["js_ts_symbol_analyzer_files"] == 0
    assert summary["cpp_symbol_analyzer_files"] == 0
