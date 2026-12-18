# Patch Docket — Master roadmap (five phases)

Last reviewed: 2026-12-18. This is the **single canonical checklist** for project status. A check means implementation exists and is verified, not merely planned. The status of the latest Phase 3 CI is in GitHub Actions.

## Phase 1 — Historical data & ML foundation — COMPLETE
- [x] Public historical JIT defect dataset with licensing and cryptographic provenance.
- [x] Dataset quality checks, group-disjoint train/validation/test splits and documented label caveats.
- [x] Three compared model candidates; selection and threshold tuning without using held-out tests.
- [x] Actual trained model, metrics, model card and downloadable GitHub Actions artifacts.
- [x] Local staged-diff feature contract with optional *experimental* SZZ ranking.
- [x] PR metadata candidate collection with labels explicitly left unassigned.

## Phase 2 — Python staged-code impact analyzer — COMPLETE
- [x] Compare HEAD with actual staged index (ignore unstaged code).
- [x] Python AST declarations, imports, aliases, calls, classes and methods.
- [x] Cross-file symbol/call graph and reverse transitive dependency paths with line evidence.
- [x] Handle additions, deletions, module renames, syntax errors, no-op whitespace changes.
- [x] Identify possible argument mismatches, affected files and suggested tests.
- [x] CLI text and JSON reports, runnable demo and reproducible integration suite.
- [x] Cross-platform GitHub Actions and developer Windows verification.

## Phase 3 — Evidence, quality and benchmarking — IN PROGRESS
- [x] 14 handcrafted positive/negative static-call regression scenarios.
- [x] Graph accuracy improvements for nested functions, explicit re-exports and ambiguous imports.
- [x] Baseline graph runtime measurements on pinned Flask, pytest and FastAPI SHAs.
- [x] Repeatable source-inspected annotation harness, with evidence lines and source-SHA checks.
- [x] Index-only synthetic contract-change probes with guaranteed index restoration.
- [x] Optional peak Python allocation profiling in a separate instrumented scan.
- [ ] Confirm source-inspected callsite annotation results and probes on pinned public CI checkouts.
- [ ] Obtain independently reviewed, representative real-source labels with negatives for a defensible real-world graph precision/recall estimate.
- [ ] Confirm downstream *observed* impact (tests, actual symptoms) in a reviewed corpus; no fabricated labels.
- [ ] Test equivalence/feature-domain shift of seven training features with original upstream computation.
- [ ] Repository-by-repository model subgroup error/calibration and generalization audit.
- [ ] Evaluate incremental graph scanning and peak process RSS at larger project scale.
- [ ] Establish evidence-based thresholds for confidence and impact ranking; no pseudo ML impact targets.

## Phase 4 — API and light-theme visual application — NOT STARTED
- [ ] FastAPI local backend for read-only staged scan and graph report.
- [ ] React/TypeScript light/cream user interface with optional night theme.
- [ ] Interactive dependency graph, evidence inspection, filterable affected files, relevant tests.
- [ ] Usable local-first workflow with import/report export and usable error messages.
- [ ] GitHub PR check integration requiring explicit opt-in, no blind publishing.

## Phase 5 — Language coverage, reliability, packaging, release — NOT STARTED
- [ ] Add TypeScript/JavaScript static support with a separate validated resolver.
- [ ] Evaluate C++ syntax support for practical demonstration if justified by precision testing.
- [ ] Security/performance review, controlled resource limits and installation docs.
- [ ] Publish a versioned release, build clean install/test demo and deployment (where practical).
- [ ] Final portfolio-grade documentation, measured demos, comparisons and resume bullet proofs.

## Scientific guardrails
- A *static code reference* is not proof of executed code or breakage.
- A synthetic index-only change is not a confirmed real-world bug.
- SZZ heuristic labels are not observed CI failure labels, and they must not train impact ranking without independently labeled impact examples.
- 14 handcrafted fixtures and selected public callsites cannot justify global precision/recall claims.
- Store benchmark artifacts by run, pin public source commits, never commit large dataset or pickle model binaries.
