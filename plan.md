# Patch Docket — implementation plan

## Goal
Build a developer-grade, evidence-based change-impact analyzer with an optional trained defect-risk *ranking*.

## Completed foundation
- Public data source identified, license documented, streaming downloader with integrity manifest.
- Unified diff feature contract shared between local staged scan and model input.
- No-network local scan; experimental ranking only if a trusted trained model is supplied.
- Source-data quality audit.
- Three candidate estimators: dummy prior, balanced logistic regression, histogram gradient boosting.
- Repo-disjoint train/validation/test, validation-only selection and threshold, held-out test evaluation.
- CI unit tests and an Actions training workflow.

## Phase 2 — structural impact analysis (Python core IMPLEMENTED)
1. [x] Parse Python from Git index and HEAD using standard-library AST with symbol source lines.
2. [x] Build file import and alias-resolved symbol-call graphs, including local method and relative imports.
3. [x] Traverse reverse dependencies with source/target and line provenance, before/after snapshots and hop limits.
4. [x] Separate static call evidence from conservative module dependencies; do not claim runtime breakage.
5. [x] Produce affected files/symbols, relevant test paths, deterministic JSON/text, integration fixtures.
6. [x] Handle deletions, renames, invalid Python, unstaged edits and whitespace changes.
7. [~] Added hand-authored static reference gold fixtures plus external open-source graph performance/coverage measurements; real-world precision/recall annotations still pending.
8. [ ] Extend to TypeScript after measured Python quality.

## Phase 3 — rigorous experimental research
1. Validate our extracted seven features against upstream dataset extraction code on sampled commits.
2. Measure distribution shift between labeled commits and local staged PR-sized changes.
3. Compare AP, ROC-AUC, F1, Brier, subgroup metrics, prevalence and calibration by repository.
4. Curate manually reviewed change-impact cases with *actual downstream evidence*.
5. [~] Added public repository latency and graph-coverage benchmark plus fixture false-positive/missed-edge metrics; incremental updates, actual memory and real-world impact precision@k still pending.
6. Optional multitask model for ranking touched dependencies **only after collecting labels**.

## Phase 4 — product integration
- [x] Versioned local CLI JSON graph output, text explanation, optional on-disk report.
- [ ] FastAPI local-first service for graph and scoring reports.
- [ ] TypeScript/React light-theme graph explorer.
- [ ] GitHub PR checks (no blind comments/actions).
- [ ] Release and measured evaluation/demo.

## Boundaries
Never claim SZZ = confirmed runtime failure. Never train on the held-out test. Do not use downstream CI outcomes, author SZZ history, or future fix labels as prediction-time features. Do not copy Preflight labels into this model. Track dataset hashes and library versions. Do not push a binary model or massive raw data to Git.
