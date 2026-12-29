from patch_docket.ml_lifecycle import evaluate_candidate,validate_samples


def sample(repo, n, label):
    return {"repo":repo,"sha":format(n,"040x"),
            "observed_ci_failure":label,
            "features":{"nfiles":2,"la":18 if label else 2,
                        "ld":9 if label else 0,"hunks":4 if label else 1,
                        "ndirs":1,"nexts":2,"test_ratio":0.5},
            "experimental_szz_score":0.2}


def test_few_external_observations_do_not_train():
    report=evaluate_candidate([sample("org/project",i,i%2) for i in range(40)])
    assert report["gate"]=="insufficient_data"
    assert report["candidate"] is None
    assert report["promoted"] is False


def test_duplicate_and_wrong_labels_filtered():
    rows=[sample("owner/repo",5,1),sample("owner/repo",5,1),
          {**sample("owner/repo",6,1),"observed_ci_failure":"maybe"}]
    accepted,rejected=validate_samples(rows)
    assert len(accepted)==1
    assert rejected["duplicate_sha"]==1
    assert rejected["bad_label"]==1


def test_multirepository_candidate_has_disjoint_evaluation(tmp_path):
    rows=[sample("project%02d"%j,j*1000+i, int(i%2==0))
          for j in range(10) for i in range(50)]
    report=evaluate_candidate(rows, output=tmp_path/"gate.json")
    assert report["candidate"] is not None
    assert len(report["candidate"]["held_out_repositories"])>=2
    assert report["promoted"] is False
    assert report["gate"] in ("passed_pending_human_review","candidate_rejected")
    assert (tmp_path/"gate.json").is_file()
