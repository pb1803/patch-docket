# Patch Docket: cross-stack roadmap and Phase 3 evidence limits

**Target:** arbitrary Git-based repositories, including Python, JavaScript/TypeScript, Java, C/C++, Go, Rust and mixed monorepos.

| Capability | Python | JS/TS | Java/C++/Go/Rust and others |
|---|---|---|---|
| Staged Git diff/feature extraction | Implemented | Implemented | Implemented |
| Experimental historic SZZ risk ranking | Available with trusted trained model | Same | Same |
| Changed-file and extension classification | Implemented | Implemented | Implemented |
| Symbol-level dependency/AST edges | Implemented | Not implemented | Not implemented |
| Observed downstream failure prediction | Not validated | Not validated | Not validated |

A file's language label is **not** parser support. Git statistics are language-agnostic but AST resolution is not.

## Additional Phase 3 engineering

- Cached parsed Python ASTs by `(path, Git object SHA)` across HEAD and index, preventing duplicate parse work for identical blobs. Full graph recomputation still occurs.
- Optional Random Forest joins the existing dummy prior, Logistic Regression and scikit-learn Histogram Gradient Boosting comparison. It competes on the same **validation repositories**, not the held-out test; no XGBoost was used. Training workflow enables `--random-forest`.
- `python -m patch_docket.feature_parity --repo PATH --strict` compares staged Git patch features against separately parsed `git diff --numstat -z` data; real Git fixtures cover Python, TypeScript, C++, Java, Go and Rust.
- This Git consistency test **does not prove equivalence to the original upstream publisher's build.py**. That still requires matched real-commit extraction checks.
- The pinned public-source benchmark exports `independent_reference_review_queue.jsonl` sampled from AST-resolved and unresolved call expressions with a fixed seed. All reference labels remain NULL for independent human annotation.

## What Phase 3 cannot responsibly claim finished

- No independently double-reviewed, representative real-source impact labels yet; existing 17 positive/4 negative lines were selected during development.
- No verified real downstream test-failure benchmark for changed public commits.
- No exact source-feature parity with the dataset publisher's extraction implementation across matched commits.
- No full incremental dependency graph or trustworthy process RSS benchmarks for huge monorepos.
- No statistically validated failure-probability thresholds. SZZ labels are weak bug-introduction heuristics.

This code is a working **research and developer prototype**. Until external review, measured real-world impact precision and recall are **unknown**, not 100% and not equal to SZZ ROC-AUC.
