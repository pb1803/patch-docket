"""Controlled TypeScript Git-index before/after demonstrator."""
from pathlib import Path
import importlib.util
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("typescript_demo", ROOT / "scripts" / "phase5_ts_demo.py")
assert spec is not None and spec.loader is not None
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


def test_typescript_demo_break_and_fix(tmp_path):
    dest = tmp_path / "typescript-demo"
    bad = demo.prepare(dest)
    assert bad["staged_files"] == 1
    assert bad["summary"]["possible_call_mismatches"] == 1
    assert {"src/service.ts", "tests/service.test.ts"} <= {x["file"] for x in bad["impacts"]}
    assert {"tests/service.test.ts"} <= {x["file"] for x in bad["suggested_tests"]}
    good = demo.fix(dest)
    assert good["staged_files"] == 2
    assert not good["possible_call_mismatches"]


def test_typescript_demo_refuses_overwriting_other_projects(tmp_path):
    destination = tmp_path / "existing"
    destination.mkdir()
    with pytest.raises(FileExistsError):
        demo.prepare(destination)
    with pytest.raises(ValueError, match="Not a controlled demo"):
        demo.fix(destination)
