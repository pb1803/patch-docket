"""SZZ publisher feature consistency uses actual Git commit revisions."""
import subprocess

import pandas as pd
import pytest

from patch_docket.features import parse_patch
from patch_docket.upstream_feature_parity import compare


def _git(repo, *args):
    p = subprocess.run(["git", *args], cwd=repo, check=True,
                       capture_output=True)
    return p.stdout.decode().strip()


def test_real_commit_values_match_recorded_training_example(tmp_path):
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "parity@example.invalid")
    _git(tmp_path, "config", "user.name", "Parity Test")
    (tmp_path / "main.go").write_text("package main\nfunc run() {}\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "start")
    first = _git(tmp_path, "rev-parse", "HEAD")
    (tmp_path / "main.go").write_text(
        "package main\nfunc run() { println(1) }\n"
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "change")
    sha = _git(tmp_path, "rev-parse", "HEAD")
    diff = _git(tmp_path, "diff", "--no-ext-diff", "--no-textconv",
                "--no-color", "--find-renames", "--unified=0", first, sha)
    base = parse_patch(diff)
    path = tmp_path / "test.parquet"
    pd.DataFrame([{"repo": "sample/go", "sha": sha, "y": 1, **base}]).to_parquet(path)
    # Training loader demands at least 7 repos for cross-project learning,
    # but the parity checker works on a single filtered repository. The
    # checker therefore must inspect raw feature rows without training.
    result = compare(path, tmp_path, "sample/go", 10)
    assert result["evaluated"] == 1
    assert result["all_seven_features_exact"] == 1
    assert all(x == 1 for x in result["per_feature_exact_match_counts"].values())


def test_parity_rejects_missing_source_repo(tmp_path):
    import pandas as pd
    data = tmp_path / "data.parquet"
    pd.DataFrame([{"repo":"other/repo", "sha":"a"*40,"y":0,"nfiles":1,
                   "la":1,"ld":1,"hunks":1,"ndirs":1,
                   "nexts":1,"test_ratio":0.0}]).to_parquet(data)
    _git(tmp_path, "init")
    with pytest.raises(ValueError, match="no records"):
        compare(data, tmp_path, "missing/repo")
