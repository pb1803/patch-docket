import pytest

from patch_docket.real_bug_registry import (
    collect_bugsinpy, collect_bugsjs, summarize, _kv
)


def test_parse_real_bug_metadata_without_shell_execution():
    meta = _kv(
        'python_version="3.8.3"\n'
        'buggy_commit_id="a' + '1' * 39 + '"\n'
        'fixed_commit_id="' + 'b' * 40 + '"\n'
        'test_file="tests/test_sample.py"\n'
    )
    assert meta["test_file"] == "tests/test_sample.py"


def test_bugsinpy_real_metadata_is_not_training_label(tmp_path):
    d = tmp_path / "projects" / "fastapi" / "bugs" / "1"
    d.mkdir(parents=True)
    (d / "bug.info").write_text(
        'buggy_commit_id="' + 'a' * 40 + '"\n'
        'fixed_commit_id="' + 'b' * 40 + '"\n'
        'test_file="tests/test_sample.py"\n'
    )
    result = collect_bugsinpy(tmp_path)
    assert len(result) == 1
    assert result[0]["project"] == "fastapi"
    assert result[0]["metadata_valid"] is True
    assert result[0]["impact_label"] is None
    assert result[0]["test_reproduced_by_patch_docket"] is False


def test_bugsjs_precomputed_test_counts_without_loading_zips():
    from patch_docket.real_bug_registry import BUGSJS_RAW
    sources = {
        BUGSJS_RAW + "Projects.csv":
            "Name;Repository url;Number of bugs\nExpress;https://github.com/BugsJS/express;1\n",
        BUGSJS_RAW + "Projects/Express/Express_bugs.csv":
            "ID;Number of tests;Number of failed tests;Bug category\n1;12;3;example\n",
    }
    class Response:
        def __init__(self, text):
            self.text = text
        def raise_for_status(self):
            return None
    class Session:
        def get(self, url, timeout):
            return Response(sources[url])
    results = collect_bugsjs(session=Session())
    assert results[0]["reported_failed_test_count"] == 3
    assert results[0]["impact_label"] is None
    assert summarize([], results)["sources"]["BugsJS"]["metadata_records"] == 1


def test_bugsjs_rejects_invalid_test_counts():
    from patch_docket.real_bug_registry import BUGSJS_RAW
    sources = {
        BUGSJS_RAW + "Projects.csv":
            "Name;Repository url;Number of bugs\nExpress;https://example.invalid;1\n",
        BUGSJS_RAW + "Projects/Express/Express_bugs.csv":
            "ID;Number of tests;Number of failed tests\n1;5;9\n",
    }
    class Response:
        def __init__(self, text):
            self.text = text
        def raise_for_status(self):
            pass
    class Session:
        def get(self, url, timeout):
            return Response(sources[url])
    with pytest.raises(ValueError, match="Invalid BugsJS"):
        collect_bugsjs(session=Session())



def test_bugsinpy_short_git_ids_are_valid_but_not_full_sha(tmp_path):
    d = tmp_path / "projects" / "pandas" / "bugs" / "1"
    d.mkdir(parents=True)
    (d / "bug.info").write_text(
        'buggy_commit_id="3fd150c"\n'
        'fixed_commit_id="' + "a" * 40 + '"\n'
        'test_file="pandas/tests/dtypes/test_dtypes.py"\n'
    )
    records = collect_bugsinpy(tmp_path)
    assert records[0]["metadata_valid"]
    assert records[0]["abbreviated_sha"]
    stats = summarize(records, [])
    assert stats["sources"]["BugsInPy"]["valid_buggy_fixed_sha_pairs"] == 1
    assert stats["sources"]["BugsInPy"]["abbreviated_sha_cases_need_resolution"] == 1
    assert stats["sources"]["BugsInPy"]["fully_qualified_sha_pairs"] == 0



def test_historical_real_fix_patch_features_are_not_defect_labels(tmp_path):
    d = tmp_path / "projects" / "fastapi" / "bugs" / "3"
    d.mkdir(parents=True)
    (d / "bug.info").write_text(
        'buggy_commit_id="' + "f" * 40 + '"\n'
        'fixed_commit_id="' + "a" * 40 + '"\n'
        'test_file="tests/test_bug.py"\n')
    (d / "bug_patch.txt").write_text(
        "diff --git a/src/app.py b/src/app.py\n"
        "--- a/src/app.py\n+++ b/src/app.py\n"
        "@@ -1 +1,2 @@\n-old\n+new\n+extra\n"
    )
    results = collect_bugsinpy(tmp_path)
    assert results[0]["historical_fix_patch_git_features"]["la"] == 2
    assert results[0]["historical_fix_patch_git_features"]["nfiles"] == 1
    assert results[0]["impact_label"] is None
    assert summarize(results, [])["sources"]["BugsInPy"]["cases_with_historical_fix_patch"] == 1
