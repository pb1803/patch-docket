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
- [x] Verified the pinned public audit: 17/17 preselected positive and 4/4 negative sites; 5/5 synthetic index-only caller probes.
- [x] Produce SHA-pinned, stratified, unlabeled review packets for double human annotation.
- [ ] Obtain independently reviewed, representative real-source labels for defensible graph precision/recall.
- [ ] Confirm downstream *observed* impact (tests, actual symptoms) in a reviewed corpus; no fabricated labels.
- [x] Profile the 9 PR-comparable fields from 45 **unlabeled merged PRs** against the historical commit training distribution; exclude unavailable `hunks`.
- [x] Check all seven staged diff features against independent Git numstat in mixed-language fixture repositories.
- [ ] Validate semantics against the upstream data publisher's extraction on matched real commits.
- [x] Repo-disjoint model subgroup evaluation for 8 unseen test repositories, including calibration/ECE and test-versus-train feature shift.
- [x] Measure full graph scan wall time and peak traced Python allocations for three pinned public projects.
- [x] Reuse unchanged Python AST parses by `(path, Git object SHA)` on HEAD and index.
- [ ] Evaluate true incremental graph recalculation and peak process RSS at large-repo scale.
- [x] Mark mixed-stack Git vs Python-only symbol support explicitly in JSON reports.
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


### Latest completed engineering verification (2026-12-18)
- [x] **66 unit/integration tests passed on Linux and Windows** in [CI run 50230213596](https://github.com/pb1803/patch-docket/actions/runs/50230213596).
- [x] [Public audit run 50230213587](https://github.com/pb1803/patch-docket/actions/runs/50230213587): 17/17 selected source references and 4/4 selected negative sites; 5/5 synthetic staged-only callsite propagation checks.
- [x] [Model audit run 50230213646](https://github.com/pb1803/patch-docket/actions/runs/50230213646): 8 held-out repositories, 40,646 test commits, 45 unlabeled PR comparison cases, preserving the SZZ label caveat.
- [ ] Obtain independent-reviewed and representative real-world downstream impact ground truth. This is the remaining evidence threshold before claiming graph impact precision/recall.

See [the latest measured Phase 3 results](docs/PHASE3_RESULTS_2026-12-18.md).
