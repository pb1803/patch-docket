"""Phase 4 launcher and PR opt-in safeguards."""
from pathlib import Path
import importlib.util
import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_launcher_requires_source_checkout(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "run_dashboard", ROOT / "scripts" / "run_dashboard.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with pytest.raises(FileNotFoundError, match="source checkout"):
        module.find_dashboard(tmp_path)


def test_pr_workflow_must_be_explicitly_opted_in():
    text = (ROOT / ".github/workflows/pr-impact.yml").read_text()
    assert "contains(github.event.pull_request.labels.*.name, 'patch-docket')" in text
    assert "contents: read" in text
    assert "pull-requests: read" in text
    assert "git apply --cached --binary" in text
    assert "pull-requests: write" not in text
