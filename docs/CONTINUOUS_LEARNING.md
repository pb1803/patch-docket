# Continuous learning: implemented controls and non-negotiable validation boundaries

Patch Docket has **two different prediction targets**:

1. **Historical SZZ weak-label ranking**, trained on historical commits and deployed as a parity-verified portable model on Vercel. It was not externally validated as a predictor of GitHub CI failures.
2. **Observed GitHub CI-check outcomes**, a different proxy target. An independent 33-commit study produced ROC-AUC about 0.46 for the SZZ model against this target; it should not decide release safety.

We must not train the SZZ model on its own predictions. A developer marking a static finding as a false positive does not by itself establish that a commit is bug-free or that CI will pass.

## Local feedback (explicit, private by default)

After installing the Python engine, run inside a Git repository:

```powershell
python -m patch_docket feedback add --finding "core.py::verify" --verdict false_positive
python -m patch_docket feedback summary
```

Records are appended to `.patch-docket/feedback.jsonl` and ignored by Git. They contain finding IDs, optional commit SHA, explicit verdict, time, and an unreviewed label. Source code/diffs are not stored. Records are **never auto-promoted into trusted labels**.

## External CI cohort and candidate model

The GitHub Actions [external CI evaluation](../.github/workflows/external-ci-evaluation.yml) samples independently hosted repositories and records observable GitHub checks with abstentions for missing data. A weekly schedule provides new time-window snapshots as workflow artifacts, not an always-running model update.

Combine archived cohort outputs only after downloading them for review:

```powershell
python -m patch_docket.merge_cohorts artifacts/evals/external_ci_proxy_*.json --output artifacts/evals/merged_ci_cohort.json
python -m patch_docket.ml_lifecycle --dataset artifacts/evals/merged_ci_cohort.json --output artifacts/evals/ci_candidate_gate.json
```

The candidate trainer requires at least **240 valid commits, eight repositories, 60 positive and 60 negative observed outcomes**, plus enough labeled cases in a repository-disjoint holdout. It compares a logistic baseline and histogram gradient boosting, and tests AUC, average precision and Brier score against predeclared thresholds.

If accepted, only a **quarantined candidate artifact** is written. A human must inspect dataset provenance, assess temporal drift, secure the serialized artifact and approve promotion. No automated production deployment is wired. This is the correct boundary for a developer tool whose models affect risk communication.

Do not describe this as a model that continuously rewrites itself or is guaranteed to improve. It is a **repeatable evidence collection and controlled retraining pipeline**, with safeguards. The current public model remains the original experimental SZZ baseline.

## Deployment responsibilities

The Vercel model service only performs on-demand inference. It needs no always-on Render service; it does not hold a continuously updating training state. Persistent online learning would require authenticated, durable label storage, a job queue, dataset/privacy management and explicit release approval.
