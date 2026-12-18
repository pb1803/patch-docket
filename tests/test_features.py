from patch_docket.features import add_derived_features, is_test_file, parse_patch

PATCH = """diff --git a/src/auth.py b/src/auth.py
index f123..a456 100644
--- a/src/auth.py
+++ b/src/auth.py
@@ -1 +1,2 @@
-def login(x):
+def login(x, strict=True):
+    return True
diff --git a/tests/test_auth.py b/tests/test_auth.py
index f123..a456 100644
--- a/tests/test_auth.py
+++ b/tests/test_auth.py
@@ -2 +2 @@
-assert True
+assert login(1)
"""


def test_parse_patch_and_exclude_metadata():
    values = parse_patch(PATCH)
    assert values == {
        "nfiles": 2.0, "la": 3.0, "ld": 2.0,
        "hunks": 2.0, "ndirs": 2.0, "nexts": 1.0, "test_ratio": 0.5,
    }


def test_derived_features():
    values = add_derived_features(parse_patch(PATCH))
    assert values["churn"] == 5
    assert values["churn_per_file"] == 2.5
    assert values["add_ratio"] == 0.6


def test_no_staged_content():
    values = add_derived_features(parse_patch(""))
    assert values["churn"] == 0
    assert values["test_ratio"] == 0
    assert values["add_ratio"] == 0


def test_binary_and_rename_changes_count_as_files():
    patch = "diff --git a/img/a.png b/img/b.png\nsimilarity index 100%\nrename from img/a.png\nrename to img/b.png\n"
    assert parse_patch(patch)["nfiles"] == 1


def test_test_filename_heuristic():
    assert is_test_file("tests/core.py")
    assert is_test_file("src/lib/foo.spec.ts")
    assert not is_test_file("src/contest.py")



def test_test_directory_helpers_are_not_runnable_tests():
    from patch_docket.features import is_runnable_test_file
    assert is_test_file("tests/utils.py")
    assert not is_runnable_test_file("tests/utils.py")
    assert not is_runnable_test_file("tests/conftest.py")
    assert is_runnable_test_file("tests/test_api.py")
    assert is_runnable_test_file("web/calculate.spec.ts")
