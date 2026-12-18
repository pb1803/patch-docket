# Phase 3 — Model generalization and feature-shift audit

## Method

The `Train risk baseline` GitHub workflow now generates `artifacts/model_subgroups_and_feature_shift.json` after fitting the original trained model. The auditor validates the source dataset SHA256 and replays the original repository-disjoint split, using the **already selected** model and validation threshold. It does not tune against the held-out test.

### Reported diagnostics

- Per held-out repository: SZZ positive prevalence, average precision and ROC-AUC where both classes occur, Brier, F1, precision, recall, confusion matrix, mean score and ten reliability bins.
- Historical train versus unseen-repository test feature distributions with 10th/50th/90th percentiles and a descriptive population stability index.
- If the public merged-PR metadata collector succeeds: partial PR-vs-commit feature shift for fields actually available in both sources.
- The PR metadata does **not** have the training feature `hunks`. It is left unavailable, not fabricated; no model inference is performed on incomplete PR feature vectors.

## Interpreting these experiments

SZZ labels are weak heuristics of bug-inducing commits, not confirmed runtime failures. Reliability bins and Brier scores refer to those labels, **not probabilities of a real breakage**. Historical commits and merged pull requests are different units of analysis. PSI uses reference quantile bins and a small pseudocount; it is a descriptive measure, not a hypothesis test.

These model diagnostics are separate from the Python AST dependency graph; no JIT model statistic is ground truth for which function or file is affected by a code change.

The workflow's GitHub PR candidate collection is best-effort and unlabeled; the subgroup report remains valid if collection is unavailable.