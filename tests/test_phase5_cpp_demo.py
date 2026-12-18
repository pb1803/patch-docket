"""Controlled C++ Git-index demonstration, without compiling source."""
from pathlib import Path
import importlib.util
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("cpp_demo", ROOT / "scripts" / "phase5_cpp_demo.py")
assert spec and spec.loader
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


def test_cpp_demo_generated_before_after(tmp_path):
    repo = tmp_path / "cpp-demo"
    broken = demo.prepare(repo)
    assert broken["staged_files"] == 1
    assert len(broken["possible_call_mismatches"]) == 2
    assert "tests/test_verify.cpp" in {t["file"] for t in broken["suggested_tests"]}
    repaired = demo.fix(repo)
    assert repaired["staged_files"] == 3
    assert not repaired["possible_call_mismatches"]


def test_cpp_demo_refuses_existing_repository(tmp_path):
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(FileExistsError):
        demo.prepare(existing)
    with pytest.raises(ValueError):
        demo.fix(existing)
