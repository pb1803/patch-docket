# Patch Docket — development log

## 2026-12-17: ML/data foundation
- Initialized public GitHub repository `pb1803/patch-docket`.
- Inspected `pb1803/preflight` (UnifyCI's Preflight component), reviewed mining, cleaning, feature extraction, training and reported drift limitations.
- Selected a distinct weak-supervision dataset for bug-inducing changes (not CI-failure labels).
- Implemented streaming public dataset acquisition and SHA256 provenance.
- Implemented shared Git diff features, group-disjoint evaluation, model selection and test-threshold safeguards.
- Added CLI scan and automated tests.
- Added dataset audit, CI and training workflow.
- **Not yet claimed:** successful full-data training, verified impact graph, calibrated probabilities, or production-level accuracy. See GitHub Actions logs/artifacts for actual execution status.
