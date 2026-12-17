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

## Phase 2 — structural impact analysis
1. Parse Python using the standard-library AST; retain symbol source locations and import aliases.
2. Build file import and symbol-call dependency graphs.
3. Traverse **reverse** dependencies from changed functions, preserving edge provenance.
4. Classify edges as confirmed syntax references vs conservative / unresolved dynamic cases.
5. Produce top affected files and associated test paths; build integration fixtures.
6. Extend to TypeScript via tree-sitter or TypeScript compiler API only after Python precision is measured.

## Phase 3 — rigorous experimental research
1. Validate our extracted seven features against upstream dataset extraction code on sampled commits.
2. Measure distribution shift between labeled commits and local staged PR-sized changes.
3. Compare AP, ROC-AUC, F1, Brier, subgroup metrics, prevalence and calibration by repository.
4. Curate manually reviewed change-impact cases with *actual downstream evidence*.
5. Test incremental graph updates; measure latency, memory, precision@k and false positives.
6. Optional multitask model for ranking touched dependencies **only after collecting labels**.

## Phase 4 — product integration
- FastAPI local-first service for graph and scoring reports.
- TypeScript/React light-theme graph explorer and change explanation.
- CLI JSON output and GitHub PR checks (no blind comments/actions).
- Release installable package and documented evaluation/demo.

## Boundaries
Never claim SZZ = confirmed runtime failure. Never train on the held-out test. Do not use downstream CI outcomes, author SZZ history, or future fix labels as prediction-time features. Do not copy Preflight labels into this model. Track dataset hashes and library versions. Do not push a binary model or massive raw data to Git.
