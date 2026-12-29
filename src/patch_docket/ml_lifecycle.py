"""Controlled CI-outcome candidate model training, never an auto-deploy loop.

This trains for *observed CI failures*, not the unrelated historical SZZ
target. Requires substantial multi-repository labels and disjoint evaluation.
No model is promoted without passing explicit, recorded acceptance gates.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

FEATURES = ("nfiles", "la", "ld", "hunks", "ndirs", "nexts", "test_ratio")
MIN_SAMPLES = 240
MIN_REPOSITORIES = 8
MIN_POSITIVES = 60
MIN_NEGATIVES = 60


def validate_samples(samples: list[dict]) -> tuple[list[dict], dict]:
    clean = []
    seen = set()
    rejected = Counter()
    for sample in samples:
        key = (sample.get("repo"), sample.get("sha"))
        if not isinstance(key[0], str) or not isinstance(key[1], str) or len(key[1]) != 40:
            rejected["bad_provenance"] += 1
            continue
        if key in seen:
            rejected["duplicate_sha"] += 1
            continue
        seen.add(key)
        label = sample.get("observed_ci_failure")
        if type(label) is not int or label not in (0, 1):
            rejected["bad_label"] += 1
            continue
        values = sample.get("features")
        if not isinstance(values, dict):
            rejected["missing_features"] += 1
            continue
        try:
            row = [float(values[field]) for field in FEATURES]
        except (KeyError, ValueError, TypeError):
            rejected["missing_features"] += 1
            continue
        from math import isfinite
        if any(not isfinite(value) or value < 0 for value in row):
            rejected["invalid_features"] += 1
            continue
        if row[0] == 0 or row[-1] > 1 or row[4] > row[0] or row[5] > row[0]:
            rejected["inconsistent_features"] += 1
            continue
        clean.append({"repo": key[0], "sha": key[1], "label": label, "features": row,
                      "baseline_szz_score": sample.get("experimental_szz_score")})
    return clean, dict(rejected)


def evaluate_candidate(samples: list[dict], *, output: Path | None = None) -> dict:
    validated, rejected = validate_samples(samples)
    repos = sorted(set(row["repo"] for row in validated))
    positives = sum(row["label"] for row in validated)
    negatives = len(validated) - positives
    report = {
        "schema_version": "1.0", "created_at": datetime.now(timezone.utc).isoformat(),
        "target": "observed upstream GitHub CI failure (NOT confirmed code defect)",
        "data": {"valid": len(validated), "positive": positives, "negative": negatives,
                 "repositories": len(repos), "rejected": rejected},
        "requirements": {"min_samples": MIN_SAMPLES, "min_repositories": MIN_REPOSITORIES,
                         "min_positives": MIN_POSITIVES, "min_negatives": MIN_NEGATIVES},
        "promoted": False, "candidate": None, "gate": "insufficient_data",
        "limitations": ["CI failures may be flaky or unrelated to source defects.",
                        "Repository-disjoint holdout is required. No self-predictions are used as labels.",
                        "Evaluation passing creates a candidate artifact; publishing still requires human approval."],
    }
    if (len(validated) < MIN_SAMPLES or len(repos) < MIN_REPOSITORIES or
            positives < MIN_POSITIVES or negatives < MIN_NEGATIVES):
        report["reason"] = "Not enough diverse observed CI labels to train a defensible candidate."
        return report
    # Split by whole repositories. Evaluating against the same repositories
    # used for fitting would overstate generalization.
    test_count = max(2, len(repos) // 4)
    holdout_repos = set(repos[-test_count:])
    train = [row for row in validated if row["repo"] not in holdout_repos]
    test = [row for row in validated if row["repo"] in holdout_repos]
    if min(sum(x["label"] for x in train),len(train)-sum(x["label"] for x in train),
           sum(x["label"] for x in test),len(test)-sum(x["label"] for x in test)) < 15:
        report["gate"] = "insufficient_holdout_classes"
        report["reason"] = "Repository-disjoint holdout lacks enough positives and negatives."
        return report
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    import numpy as np

    Xtr = np.asarray([x["features"] for x in train])
    ytr = np.asarray([x["label"] for x in train])
    Xte = np.asarray([x["features"] for x in test])
    yte = np.asarray([x["label"] for x in test])
    models = {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=500, class_weight="balanced")),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            learning_rate=0.06, max_iter=70, max_leaf_nodes=12,
            min_samples_leaf=12, l2_regularization=1, random_state=42),
    }
    outcomes = {}
    for name, model in models.items():
        model.fit(Xtr,ytr)
        score = model.predict_proba(Xte)[:,1]
        outcomes[name] = {
            "roc_auc": float(roc_auc_score(yte,score)),
            "average_precision": float(average_precision_score(yte,score)),
            "brier": float(brier_score_loss(yte,score)),
            "model": model,
        }
    winner = max(outcomes, key=lambda name: outcomes[name]["roc_auc"])
    metrics = {name:{k:v for k,v in result.items() if k!="model"}
               for name,result in outcomes.items()}
    prevalence = float(yte.mean())
    selected = metrics[winner]
    report["candidate"] = {"name": winner, "metrics": selected,
                           "compared_models": metrics,
                           "held_out_repositories": sorted(holdout_repos),
                           "train_count":len(train),"test_count":len(test),
                           "test_positive":int(yte.sum()),"test_negative":int(len(yte)-yte.sum()),
                           "test_positive_rate":prevalence}
    gates = {
        "heldout_auc_at_least_0_65": selected["roc_auc"] >= 0.65,
        "average_precision_over_prevalence_plus_0_10": selected["average_precision"] >= prevalence + 0.10,
        "brier_less_than_constant_baseline": selected["brier"] < prevalence*(1-prevalence),
        "heldout_size_at_least_60": len(test) >= 60,
    }
    report["acceptance_gates"] = gates
    report["gate"] = "passed_pending_human_review" if all(gates.values()) else "candidate_rejected"
    if report["gate"] == "passed_pending_human_review" and output:
        # A candidate is never written to production: it is for offline,
        # trusted review only. The deployed research model is unchanged.
        import joblib
        artifact = output.with_suffix(".candidate.joblib")
        artifact.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": outcomes[winner]["model"],
                     "feature_names": list(FEATURES),
                     "label_target": report["target"],
                     "held_out_repositories": sorted(holdout_repos)}, artifact)
        report["candidate_artifact"] = {
            "path": str(artifact),
            "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
            "status": "quarantined_pending_human_review",
        }
    report["dataset_sha256"] = hashlib.sha256(
        json.dumps(sorted(validated,key=lambda x:(x["repo"],x["sha"])),sort_keys=True).encode("utf8")
    ).hexdigest()
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", type=Path, required=True,
                   help="Output JSON from independently observed external CI evaluation")
    p.add_argument("--output", type=Path, default=Path("artifacts/evals/ci_candidate_gate.json"))
    args = p.parse_args(argv)
    data = json.loads(args.dataset.read_text(encoding="utf8"))
    if data.get("label") != "observed GitHub check-run outcome, NOT confirmed runtime bug":
        raise SystemExit("Dataset target/provenance mismatch; refusing candidate training")
    result = evaluate_candidate(data.get("samples",[]), output=args.output)
    if not args.output.exists():
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    print(json.dumps({"gate":result["gate"],"data":result["data"],
                      "candidate":result["candidate"],"output":str(args.output)},indent=2))
    return 0 if result["gate"]=="passed_pending_human_review" else 2


if __name__=="__main__":
    raise SystemExit(main())
