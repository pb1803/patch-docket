# Experiment 001 — full-source training and held-out project evaluation

**Date:** 2026-12-17
**GitHub Actions run:** https://github.com/pb1803/patch-docket/actions/runs/50027655594
**Source commit:** adaca4d770511106944b2a30d0098df4556c5bfe
**Artifact:** https://github.com/pb1803/patch-docket/actions/runs/50027655594/artifacts/17101938510

## Provenance
- Dataset: amazeng-co/git-jit-defects (CC BY 4.0, Kus 2026).
- URL: https://huggingface.co/datasets/amazeng-co/git-jit-defects
- Downloaded file SHA256: 0463ed5ee01ec3b5ba68a986f37fbaaa9fe14ad5c818ace7778b6585e7b1e80d
- Validated rows: **360,463** across **48** repositories.
- SZZ heuristic positives: **42,123** (11.69%).
- Model: histogram gradient boosting, selected using **validation average precision**.
- Test repositories were absent from both train and validation (group-disjoint split).

## Partition sizes
| Partition | Labeled commits |
| --- | ---: |
| Train | 231,316 |
| Validation | 88,501 |
| Held-out test | 40,646 |

## Held-out test (not in model selection)
| Metric | Measured value |
| --- | ---: |
| Test positive prevalence | 0.130394 |
| ROC-AUC | 0.806914 |
| Average precision (PR-AUC) | 0.407085 |
| Brier score | 0.094790 |
| Precision | 0.368359 |
| Recall | 0.533774 |
| F1 | 0.435901 |
| Threshold from validation | 0.275 |

Confusion matrix, rows actual (clean/inducing), columns predicted:

| | Predicted clean | Predicted inducing |
| --- | ---: | ---: |
| Actual clean | 30,495 | 4,851 |
| Actual inducing | 2,471 | 2,829 |

Average precision should be compared with test positive prevalence (13.04%), **not** with 50% or 100%.

## Interpretation
The model ranks historical *SZZ-labeled* bug-inducing commits better than random ordering on held-out repositories. This does **not** yet establish deployment accuracy on staged working trees or identify actual downstream dependency effects. SZZ labels, feature extraction conventions and commit-vs-staged-change distribution shift remain significant limitations. Risk scores must not be described as calibrated failure probabilities.

For the complete machine-readable metrics, input SHA, package lock and model file, use the run artifact linked above.
