# Evaluation strategy and current scientific limitations

## What is already evaluated

- **Model ranking:** 360,463 historical commits from 48 public repositories with a repository-disjoint split; held-out ROC-AUC 0.806914, average precision 0.407085 against **SZZ weak labels**. See RESULTS.md.
- **Static graphs:** authored Python/JS/TS/C++ break/fix fixtures, selected public-source callsites and historical Python bugfix test-target replay. These do not measure unbiased production accuracy.
- **Cross-stack feature parity:** measured against Git statistics and 40 sampled published Go commit values.
- **Frontend:** React component and API tests, responsive build and explicit error/status labels.
- **npm:** zero-dependency CLI unit tests plus packaging smoke test (publication is separate).

## New continuous gates

Run `python -m patch_docket.eval_suite` to generate `artifacts/evals/latest.json`.

The report contains explicitly labeled synthetic positive and negative static-call cases, validation of unsafe URL rejections, a manifest-inferred architecture assertion and review-priority behavior. It is an **engineering regression acceptance report**, not real-world model precision or recall.

Github Actions workflow `evals.yml` runs the suite on source changes and uploads JSON evidence. Main `ci.yml` continues Windows/Linux unit/integration and frontend checks; the `train.yml` workflow evaluates SZZ model accuracy and subgroup drift separately. Never mix those targets in a headline score.

## Missing before claiming production-level risk predictions

1. Independently review representative real-world dependency/caller impact labels for Python/JS/TS/C++.
2. Ground the specific question 'does this commit break anything?' in observed tests/build failures, not commit-size heuristics.
3. Evaluate a public historical commit replay on truly unseen repositories and report abstentions, recall, false positives, build outcomes and test execution costs.
4. Compare trained risk model calibration and drift on recent unseen projects and live staged/PR changes; retrain only when independent validation supports improvement.
5. Ensure any deployment safely handles API rate limits, resource quotas and code provenance.

**No classifier is perfect.** The existing trained model is an optional experimental SZZ risk ranker; public-repository metadata triage is currently deterministic, not model inference.

## Independent external CI-outcome evaluation (completed December 22, 2026)

[External evaluation run and raw JSON](https://github.com/pb1803/patch-docket/actions/runs/51115207200) evaluated 40 recent commits across four independent public repositories. 33 received both usable check-outcome labels and complete model features. The original model achieved **ROC-AUC 0.4596 and F1 0.0** against this *different* CI-outcome proxy. This is negative evidence for generalizing the SZZ model to CI-failure predictions. It does not measure actual defect-label precision/recall. Full cohort, missingness, confusion matrix and interpretation: [EXTERNAL_CI_EVAL.md](EXTERNAL_CI_EVAL.md).

Do not advertise SZZ model scores as a production release gate. **The external evaluation is complete as a scoped proxy experiment, but human-labeled defect validation remains an unfulfilled scientific requirement rather than a metric to invent.**
