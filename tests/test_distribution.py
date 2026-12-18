"""Packaging metadata and safety guardrails for release candidates."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_version_and_language_extras_are_declared():
    project = (ROOT / "pyproject.toml").read_text()
    assert 'version = "0.5.0"' in project
    assert "tree-sitter-typescript" in project
    assert "tree-sitter-javascript" in project


def test_distribution_build_only_runs_on_dispatch_or_tag():
    workflow = (ROOT / ".github/workflows/distribution.yml").read_text()
    assert "workflow_dispatch:" in workflow
    assert '      - "v*"' in workflow
    assert "contents: read" in workflow
    assert "upload-artifact" in workflow
    assert "create-release" not in workflow
