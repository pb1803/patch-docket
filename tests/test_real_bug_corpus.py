from pathlib import Path
import pytest
from patch_docket.real_bug_corpus import run


def test_rejects_normal_worktree_without_disposable_marker(tmp_path):
    (tmp_path / "projects" / "fastapi" / "bugs").mkdir(parents=True)
    with pytest.raises(ValueError, match="disposable-checkout marker"):
        run(tmp_path, tmp_path)


def test_rejects_bad_limits(tmp_path):
    with pytest.raises(ValueError, match="1..500"):
        run(tmp_path, tmp_path, limit=0)
