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
