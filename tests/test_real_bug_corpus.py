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



def test_split_revealing_tests_does_not_count_two_tests_as_one():
    from patch_docket.real_bug_corpus import split_published_tests
    assert split_published_tests(
        "tests/test_union_body.py;tests/test_union_inherited_body.py"
    ) == ["tests/test_union_body.py", "tests/test_union_inherited_body.py"]
    assert split_published_tests("single.py") == ["single.py"]



def test_corpus_rejects_unapproved_project(tmp_path):
    with pytest.raises(ValueError, match="fastapi or black"):
        run(tmp_path, tmp_path, project="anything")
