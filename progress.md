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

## 2026-12-17: completed first verified experiment
- GitHub Actions successfully downloaded and validated 360,463 labeled rows / 48 repositories (42,123 heuristic positives).
- Trained histogram gradient boosting with repo-disjoint splits: 231,316 train / 88,501 val / 40,646 test.
- Held-out test: ROC-AUC 0.8069, AP 0.4071, F1 0.4359 at validation threshold 0.275; positive prevalence 0.1304.
- All 14 initial CI tests passed.
- Model, metrics, dataset audit, dependency versions and source manifest saved to the first GitHub Actions training artifact, run 50027655594.
- Added metadata-only PR case collection (unlabeled, reviewed evidence required before any graph supervision).

## 2026-12-17: verified follow-up
- A second training workflow succeeded after the downloader safety fix (run 50028034910; artifact 17102784677).
- Updated automated suite passed **17 tests** (run 50028035055).
- The PR candidate collector completed successfully: **45 unlabeled merged PR case candidates**, 15 each from Flask, pytest and FastAPI (run 50028035048; artifact 17101949628). No impact labels fabricated.

## 2026-12-17: Phase 2 Python structural-impact engine
- Implemented index-vs-HEAD snapshot scanning with Git object IDs, rename and deletion handling.
- Implemented AST symbol signatures and bodies, imports and module-level semantic comparison.
- Implemented alias-aware calls (relative imports, src-layout modules, local method calls).
- Implemented graph edges with source/target/line/snapshot provenance; reverse bounded BFS.
- Implemented potentially affected files/symbols, test recommendations, text and JSON output.
- Added repository fixture integration tests for staging isolation, transitive calls, deletion/rename, syntax, no-op comments.
- Explicitly separated review-priority heuristic from trained SZZ risk score.
- CI result: see the Phase 2 GitHub Actions run for verification.

## 2026-12-17: argument compatibility hardening
- Added source-line provenance for imported-module edges; lexically shadowed import names are not resolved as certain calls.
- Added conservative, static argument-mismatch checks (positional/keyword/required defaults, bound self, no unpacked/decorated claims).
- Linked newly introduced mismatches to staged function-contract changes, with separate report fields and triage weighting.
- Added downloadable self-contained demonstration of staged auth-function change and affected test (GitHub Actions demo run 50029752950).
- Baseline graph CI passed 36 tests (run 50029753013); argument-mismatch CI result follows in Actions.

## 2026-12-17: Phase 2 final verification
- **41 automated tests passed** (GitHub Actions CI run [50030119743](https://github.com/pb1803/patch-docket/actions/runs/50030119743)).
- **Example impact report generated successfully** (demo run [50030119766](https://github.com/pb1803/patch-docket/actions/runs/50030119766); artifact `17103956658`).
- Demo: a staged required argument change in service/auth.py is traced to service/api.py and tests/test_api.py, with a static possible missing-argument warning for strict at service/api.py:3.
- Confirmed all tested features and graph serialization work without executing application source.
- **Phase 2 Python engine complete**. Remaining future projects: real-world graph precision/recall evaluation, TypeScript support, API/frontend, incremental large-repo optimization, and manually reviewed impact labels.

## 2026-12-17: Windows local regression
- Windows PowerShell run confirmed the real staged-impact demo works; 40/41 initial local tests passed.
- `test_invalid_repo_raises` exposed a platform-dependent legacy helper behavior: `scan_staged()` only checked `git diff --cached`'s exit code rather than validating the worktree explicitly.
- Updated `scan_staged()` to reuse `gitio.root()` and `gitio.git()`, which reject invalid working directories before analyzing staged diffs.
- Added nested-worktree regression coverage. GitHub CI confirms the Linux suite; the user should rerun the suite locally on Windows after pulling this fix.

## 2026-12-17: second Windows regression investigation
- User confirmed the prior commit c35fbcc still failed on Windows: 41 passed, 1 failed, `test_invalid_repo_raises`.
- Root detection needed more than checking a successful `git rev-parse --show-toplevel` result: Git environment overrides can report a repository from a completely different directory.
- Hardened root resolution: existing directory, nonempty response, requested path must be inside detected root, root must include Git metadata, and Git must report an actual working tree.
- Made the invalid-repository test independent of parent Git discovery using a Git search ceiling, and added regression fixtures for unrelated `GIT_DIR` / `GIT_WORK_TREE` overrides, malformed responses, missing metadata, nested valid folders, and nonexistent paths.
- Automated CI verifies this change on Linux; user must confirm the Windows fix after pulling.

## 2026-12-17: Windows developer-environment test isolation
- User's latest local run: 46 passed, 1 failed, only `test_invalid_repo_raises`, while Windows GitHub CI passed.
- Root cause at the test boundary: `tmp_path` was assumed to be outside any Git repository; this is not universally guaranteed. The test did not validate that precondition.
- Replaced the invalid-repository case with deterministic fake-Git rejection that checks the error propagates as `GitReadError` (a `RuntimeError` subtype).
- Added controlled positive test proving a nested directory under an enclosing real worktree is valid and must not raise. Existing integration tests still verify actual Git behavior and staged index reading.
- Windows + Linux GitHub Actions matrix remains enabled; local user verification is still important.

## 2026-12-18: Phase 3 initial evaluation and graph accuracy engineering
- Added 14 independently specified code-fixture cases for syntactic call edges (positive/negative alias, shadowing, nested calls, relative imports, src-layout packages, re-exports, dynamic behavior).
- Implemented `patch_docket.evaluate` with explicit TP/FP/FN and fixture precision/recall; output labeled as **toy fixture quality only**.
- Improved Python graph resolution for explicitly imported package re-exports and nested local function calls. Removed O(file_count) per-reference module prefix scans.
- Added an isolated, opt-in/public-source GitHub Actions graph benchmark for Flask, pytest and FastAPI: record exact repository SHA, syntax parse coverage, graph edge counts and wall-clock timings. Never execute cloned application modules.
- Pending verification: Actions CI and public benchmark artifacts; real-world labeled impact precision, domain shift and full model auditing remain unfinished.


## 2026-12-18: Phase 3 deeper evaluation implementation
- Created [ROADMAP.md](ROADMAP.md), the canonical 5-phase checklist.
- Inspected pinned Flask, pytest and FastAPI source to curate 17 expected static callsites and 4 negative sites at documented lines.
- Added SHA-guarded source-evidence evaluation, comparing caller/target/line edges, and stating sample-selection limits.
- Added three synthetic contract-change scenarios in disposable public index snapshots (5 selected callers); both Git index and worktree must remain unchanged after reporting. These are **not actual observed defects**.
- Added optionally measured peak Python allocations via separately instrumented complete graph scan, without contaminating the earlier uninstrumented time estimates.
- CI workflow now stores four artifacts for the baseline, audited callsites, synthetic changed-index propagation and memory/performance.
- Pending actual workflow results and independent external impact-label review. Dataset-to-Git feature-shift and per-repo SZZ calibration remain future research.


## 2026-12-18: Phase 3 audits verified
- Run 50230213596: **66/66 tests pass on Linux and 66/66 on Windows**.
- Run 50230213587: exact-SHA pinned Flask, pytest and FastAPI public audit succeeds: 17/17 selected positive references, 4/4 selected negative sites; 5/5 synthetic staged-index callsite diagnostics. Revised the probe to account for source line shifts without changing the actual static results.
- Measured full clean-index graph runtime and separately instrumented Python allocation peaks: Flask 0.3654 s / 8.526 MiB; pytest 1.8737 s / 36.811 MiB; FastAPI 3.4722 s / 32.978 MiB.
- Run 50230213646: retraining and subgroup audit succeeds over 8 held-out repositories (40,646 SZZ-heuristic samples); partial PR domain shift with 45 explicitly unlabeled cases; no hunk count fabrication or PR scoring.
- A permanent five-phase checklist is maintained in `ROADMAP.md`; Phase 3 remains **in progress**, pending independently reviewed actual impact data, upstream extraction parity and incremental/large-repo system profiling.


## 2026-12-18: Extended Phase 3 cross-stack research engineering
- Added content-addressed AST parse reuse across unchanged HEAD/staged files, with a counter-based regression test.
- Added explicit mixed-language file support metadata: Git features for any staged file, Python-only symbol-level AST for now.
- Added independent Git numstat vs patch parser consistency check with Python, JS/TS, Java, C++, Go and Rust test fixtures.
- Added optional Random Forest estimator, compared on validation before selecting and evaluating the held-out repository test.
- Added source-inspected, SHA-pinned stratified **unlabeled** review queue generator; no human annotations invented.
- Research gaps remain independently reviewed impact labels, actual observed bugs, complete publisher feature parity and true incremental graph/RSS profiling.


## 2026-12-18: Phase 3 extended research implementation
- Established independent BugsInPy/BugsJS metadata corpus (954 historical bug records), separate from the SZZ risk-training dataset.
- Replayed 16 FastAPI historical fixes and 23 Black historical fixes, checking recommended tests against independent published revealing filenames. Results 3/16 and 22/23 cases with any published test suggested; zero public tests executed.
- Repaired Windows Git patch newline handling by using exact raw diff bytes, and made historical multi-test reporting avoid treating semicolon-separated tests as one filename.
- Added real historical Go commit feature parity against publisher parquet: first 23/40 matched all seven fields; aligned nested directory counts, Go test suffixes, dotfile types, shell test naming; final 40/40 commits (280/280 fields) matched.
- Frozen source training SHA256 and ran Random Forest comparison on the fixed repository-disjoint validation split; histogram gradient boosting remained selected.
- Phase 3 engineering/evaluation implemented, but independent external impact labels and observed failure reproduction remain open. See docs/PHASE3_HISTORICAL_VALIDATION.md.


## 2026-12-18 — Phase 4 implementation
- Implemented local FastAPI GET /api/health and POST /api/scan, bounded read-only scans with actionable error responses and browser origin restrictions. Loading a joblib risk model requires an explicit trust flag.
- Implemented full React/TypeScript Vite dashboard with a white/cream/blue light palette, dark mode, responsive sidebar, four live views, summary score, change inspector and React Flow dependency graph.
- Added search/filter, expandable evidence, staged/HEAD graph toggle, test-file recommendations and conservative model-risk labels.
- Added JSON report import/export with a synthetic example clearly labeled; no report is uploaded to any hosted site.
- Added single-command local launch script, setup guide, backend integration tests, frontend contract and interaction tests, and CI web build.
- Added opt-in PR impact workflow activated by the patch-docket label, using base-code analyzer, read-only GitHub permissions and no project code execution.
- Scientific Phase 3 external-label gaps remain documented independently of Phase 4 product engineering.


## Phase 4 — live acceptance demo automation
- Added a guarded generator of a separate Git repository with a working HEAD baseline and a staged missing-argument defect; verifies the real static call graph, affected files and test recommendation.
- Added a controlled fix action that stages the corrected caller without writing to unrelated projects.
- Added backend endpoints /api/demo/prepare and /api/demo/fix and a prominent dashboard flow that runs both actions without manual Git commands.
- Added end-to-end CLI checks that execute only the generated self-authored pytest fixture: TypeError before fix; passing after fix.
- Added dedicated CI acceptance workflow that exports real before/after JSON reports. The dashboard API never executes scanned user projects.


## Phase 5 — Cross-language engineering (2026-12-18)
- Integrated Tree-sitter JS/TS import/call graph, staged signature findings, shadow checks and module-level change detection.
- Integrated bounded C++ quoted-header/free-function parser, static call graph and ambiguity abstention.
- Added real staged TypeScript before/after demo and CI JSON artifacts.
- Hardened local API Host/Origin policy and demo session count; clean-install build workflow generates wheel, sdist and web bundle.
- Open: external accuracy labels, full monorepo security/performance review, tagged public Release.

- Added a separate C++ free-function/header staged-index demo (broken and repaired) and verified the before/after CI workflow; target code was not compiled or executed.
