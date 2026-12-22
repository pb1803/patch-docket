"""Whole-index source architecture regression (no staged change required)."""
import subprocess
from patch_docket.architecture import analyze_architecture, to_mermaid


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def test_full_tracked_python_module_graph_without_staged_diff(tmp_path):
    git(tmp_path, "init")
    git(tmp_path, "config", "user.name", "Architecture Test")
    git(tmp_path, "config", "user.email", "arch@example.invalid")
    (tmp_path / "core.py").write_text("def verify(token):\n    return bool(token)\n")
    (tmp_path / "service.py").write_text(
        "from core import verify\n"
        "def login():\n    return verify('abc')\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "baseline")
    report = analyze_architecture(tmp_path)
    assert report["tracked_source_files"] == 2
    assert any(edge["from"] == "service.py" and edge["to"] == "core.py"
               for edge in report["graph"]["edges"])
    mermaid = to_mermaid(report)
    assert "flowchart LR" in mermaid
    assert "service.py" in mermaid
