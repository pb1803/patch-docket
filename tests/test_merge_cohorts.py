import json
import pytest
from patch_docket.merge_cohorts import merge


def cohort(path,label,sha):
    path.write_text(json.dumps({
        "label":"observed GitHub check-run outcome, NOT confirmed runtime bug",
        "samples":[{"repo":"team/service","sha":sha,"observed_ci_failure":label,
                    "features":{"nfiles":2,"la":3,"ld":1,"hunks":1,"ndirs":1,"nexts":1,"test_ratio":0}}]
    }))
    return path


def test_deduplicate_same_commit_across_runs(tmp_path):
    first=cohort(tmp_path/"a.json",0,"a"*40)
    second=cohort(tmp_path/"b.json",0,"a"*40)
    report=merge([first,second])
    assert report["sample_count"]==1 and report["conflicts_excluded"]==0


def test_conflicting_labels_excluded(tmp_path):
    first=cohort(tmp_path/"a.json",0,"a"*40)
    second=cohort(tmp_path/"b.json",1,"a"*40)
    report=merge([first,second])
    assert report["sample_count"]==0
    assert report["conflicts_excluded"]==1


def test_bad_target_rejected(tmp_path):
    file=tmp_path/"wrong.json"
    file.write_text(json.dumps({"label":"confirmed production defects","samples":[]}))
    with pytest.raises(ValueError):
        merge([file])
