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



def test_historical_feature_semantics_go_tests_nested_dirs_and_dotfiles():
    from patch_docket.features import is_test_file, file_extension, parse_patch
    assert is_test_file("internal/net/net_test.go")
    assert is_test_file("internal/auth/auth_internal_test.go")
    assert file_extension(".gitignore") == ".gitignore"
    assert file_extension("Makefile") == "[no-extension]"
    sample = (
        "diff --git a/internal/a/config.go b/internal/a/config.go\n"
        "--- a/internal/a/config.go\n+++ b/internal/a/config.go\n"
        "@@ -1 +1 @@\n-old\n+new\n"
        "diff --git a/internal/b/config_test.go b/internal/b/config_test.go\n"
        "--- a/internal/b/config_test.go\n+++ b/internal/b/config_test.go\n"
        "@@ -1 +1 @@\n-old\n+new\n"
        "diff --git a/.gitignore b/.gitignore\n"
        "--- a/.gitignore\n+++ b/.gitignore\n"
        "@@ -1 +1 @@\n-old\n+new\n"
    )
    result = parse_patch(sample)
    assert result["ndirs"] == 3  # internal/a, internal/b, root
    assert result["nexts"] == 2  # .go and named dotfile
    assert result["test_ratio"] == 1/3



def test_test_name_token_for_shell_script_in_real_history():
    from patch_docket.features import is_test_file
    assert is_test_file("scripts/make/go-test.sh")
    assert not is_test_file("bamboo-specs/test.yaml")
    assert not is_test_file("scripts/make/go-lint.sh")
    assert not is_test_file("src/latest.go")
