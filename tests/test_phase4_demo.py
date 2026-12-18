"""Real staged Git acceptance demo: broken contract then corrected caller."""
from pathlib import Path
import importlib.util

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("phase4_demo", ROOT / "scripts" / "phase4_demo.py")
assert spec is not None and spec.loader is not None
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


def test_end_to_end_broken_and_repaired_demo(tmp_path):
    folder = tmp_path / "separate-demo"
    broken = demo.prepare(folder)
    assert broken["staged_files"] == 1
    assert broken["summary"]["possible_call_mismatches"] == 1
    assert broken["graph"]["nodes"] and broken["graph"]["edges"]
    assert {"service.py", "tests/test_service.py"} <= {
        item["file"] for item in broken["impacts"]
    }
    assert demo.verify(folder, broken=True, execute_test=True)
    fixed = demo.fix(folder, execute_test=True)
    assert fixed["staged_files"] == 2
    assert fixed["possible_call_mismatches"] == []


def test_preexisting_folder_is_never_overwritten(tmp_path):
    folder = tmp_path / "existing"
    folder.mkdir()
    (folder / "valuable.txt").write_text("keep")
    with pytest.raises(FileExistsError, match="Destination exists"):
        demo.prepare(folder)
    assert (folder / "valuable.txt").read_text() == "keep"


def test_fix_rejects_unrelated_user_edit(tmp_path):
    folder = tmp_path / "demo"
    demo.prepare(folder)
    (folder / "service.py").write_text("custom user code\n")
    with pytest.raises(ValueError, match="refusing to overwrite"):
        demo.fix(folder)
