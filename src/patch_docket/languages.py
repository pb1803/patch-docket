"""Language capabilities reflect optional grammar availability, not extensions alone."""
from pathlib import PurePosixPath
from importlib.util import find_spec

LANGUAGES = {
    ".py": "Python",
    ".js": "JavaScript", ".jsx": "JavaScript",
    ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript",
    ".java": "Java", ".kt": "Kotlin",
    ".hh": "C++", ".hxx": "C++",
    ".cpp": "C++", ".cc": "C++", ".cxx": "C++",
    ".c": "C", ".h": "C/C++", ".hpp": "C++",
    ".go": "Go", ".rs": "Rust",
    ".cs": "C#", ".php": "PHP", ".rb": "Ruby",
    ".swift": "Swift", ".dart": "Dart",
    ".sol": "Solidity", ".sh": "Shell",
    ".sql": "SQL",
}
MANIFESTS = {
    "package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "pyproject.toml", "requirements.txt", "pipfile", "poetry.lock",
    "cargo.toml", "cargo.lock", "go.mod", "go.sum", "pom.xml",
    "build.gradle", "build.gradle.kts", "gemfile", "composer.json",
    "dockerfile", "docker-compose.yml", "compose.yml", "makefile",
    "cmakelists.txt",
}


def _grammars_available(*modules: str) -> bool:
    return all(find_spec(module) is not None for module in modules)


def describe(path: str) -> dict:
    name = PurePosixPath(path).name
    ext = PurePosixPath(path).suffix.lower()
    language = LANGUAGES.get(ext, "Unclassified")
    missing = None
    if ext == ".py":
        level = "python_ast_symbols"
    elif ext in {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}:
        grammar = ("tree_sitter_typescript" if ext in {".ts", ".tsx"}
                   else "tree_sitter_javascript")
        if _grammars_available("tree_sitter", grammar):
            level = "js_ts_ast_symbols"
        else:
            level = "git_diff_features_only"
            missing = "Install optional [languages] dependencies for JS/TS parsing"
    elif ext in {".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx", ".h"}:
        if _grammars_available("tree_sitter", "tree_sitter_cpp"):
            level = "cpp_ast_limited"
        else:
            level = "git_diff_features_only"
            missing = "Install optional [languages] dependencies for C++ parsing"
    else:
        level = "git_diff_features_only"
    return {
        "path": path,
        "language": language,
        "detail_level": level,
        "missing_analyzer_dependency": missing,
        "is_build_or_dependency_manifest": name.lower() in MANIFESTS,
    }

def coverage(changes: list[dict]) -> dict:
    entries = []
    for c in changes:
        path = c["path"]
        entry = describe(path)
        entry["status"] = c["status"]
        entries.append(entry)
    return {
        "staged_files": entries,
        "python_symbol_analyzer_files": sum(
            e["detail_level"] == "python_ast_symbols" for e in entries
        ),
        "js_ts_symbol_analyzer_files": sum(
            e["detail_level"] == "js_ts_ast_symbols" for e in entries
        ),
        "cpp_symbol_analyzer_files": sum(
            e["detail_level"] == "cpp_ast_limited" for e in entries
        ),
        "git_diff_only_files": sum(
            e["detail_level"] == "git_diff_features_only" for e in entries
        ),
        "unique_language_labels": sorted({e["language"] for e in entries}),
        "notice": (
            "Language labels are file-extension classification, not AST support. "
            "Git change statistics work across stacks. Python/JS/TS graphs and limited C++ analysis require available grammars; missing optional extras are identified as Git-only."
        ),
    }
