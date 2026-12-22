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
- [x] Catalog 501 BugsInPy and 453 BugsJS independent published historical bug records.
- [x] Replay 39 historical Python bugfixes and compare recommendations against published revealing tests, reporting every miss.
- [ ] Reproduce observed public runtime test failures and verify real downstream impact separately from static test-path suggestions.
- [x] Profile the 9 PR-comparable fields from 45 **unlabeled merged PRs** against the historical commit training distribution; exclude unavailable `hunks`.
- [x] Check all seven staged diff features against independent Git numstat in mixed-language fixture repositories.
- [x] Verify seven features against published source-record values for 40 actual AdGuardHome Go commits: 280/280 feature comparisons exact after extractor fixes.
- [ ] Expand this exact record-parity test to more language ecosystems and projects.
- [x] Repo-disjoint model subgroup evaluation for 8 unseen test repositories, including calibration/ECE and test-versus-train feature shift.
- [x] Measure full graph scan wall time and peak traced Python allocations for three pinned public projects.
- [x] Reuse unchanged Python AST parses by `(path, Git object SHA)` on HEAD and index.
- [ ] Evaluate true incremental graph recalculation and peak process RSS at large-repo scale.
- [x] Mark mixed-stack Git and Python/JS/TS/limited-C++ capability boundaries in JSON reports.
- [x] Compare Random Forest on the same fixed validation split (Histogram Gradient Boosting remains chosen).
- [x] Pin the historical SZZ dataset Parquet by SHA256 before training.
- [ ] Validate impact ranking thresholds on independently adjudicated actual impact data.

## Phase 4 — API and light-theme visual application — IMPLEMENTED
- [x] FastAPI loopback-only backend with validated read-only staged scans, graph report and integration tests.
- [x] Responsive React/TypeScript dashboard, light white/cream/blue design and optional night theme.
- [x] React Flow dependency graph, evidence inspector, filterable change/affected-file results and suggested tests.
- [x] Local launcher, report JSON import/export, explicit sample data, error handling and scoped language support.
- [x] Opt-in GitHub PR artifact workflow gated by the patch-docket label; read-only permissions and no automated comments.
- [x] Cross-platform Python CI, TypeScript/Vite production build and React interaction tests added.
- [ ] Optional final live UI walkthrough on the developer's Windows machine and live labeled-PR smoke test; no live PR run claimed.

## Phase 5 — Language coverage, reliability, packaging, release — IN PROGRESS
- [x] Tree-sitter JS/JSX/TS/TSX adapter: source syntax parsing, relative ESM named imports, staged signatures, direct call graph, argument checks and regression tests.
- [x] Conservative C++ local quoted-header/free-function graph, excluding ambiguous overloads, with staged-change regression coverage.
- [x] Integrate all supported language graphs with the same Git-index reporting engine, API, dashboard and test recommendations.
- [x] Bounded file count/blob read size, local Host/Origin checks and demo-session caps.
- [x] Build version 0.5.0 Python source/wheel archives and React dist bundle; verify installing wheel into a clean environment.
- [x] Create real before/after TypeScript and C++ staged-index demos and publish JSON evidence artifacts through CI.
- [x] Publish install documentation, language scope table, limitations and portfolio-ready proof notes.
- [ ] Independently review representative JS/TS and C++ graph target labels; measure precision/recall (fixtures are not enough).
- [ ] Run large mixed-monorepo RSS/incremental benchmark and full security review.
- [ ] Publish tagged public release and consider optional private desktop packaging; no public web scanner claimed.

## Final product handoff — VERIFIED CAPABILITIES / OPEN SCIENTIFIC GATES
- [x] Public CLI-first landing page and copyable GitHub-source npm install.
- [x] Hosted public GitHub explorer with sampled source dependency graph and GitHub CI check evidence.
- [x] Local whole-Git-index static source architecture command, even without a staged change.
- [x] Deployed original portable SZZ model with 256/256 exact numerical parity checks.
- [x] External hosted contract run against Requests and Flask with nonempty static source graphs.
- [x] Tested standalone npm package candidate and source-global installation.
- [ ] npm registry publication (requires authenticated npm publisher).
- [ ] Independently adjudicated real-world impact precision/recall and observed runtime outcome evaluation.
- [ ] Unbounded complete architecture for arbitrary ecosystems (not a defensible current claim).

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


### Phase 3 measured outcome (2026-12-18)
- [x] 954 independent published real-bug metadata records (Python + JavaScript).
- [x] 39 historical Python bugfixes replayed in disposable Git indexes: FastAPI 3/16 and Black 22/23 cases with at least one published test suggested.
- [x] All seven Git features matched publisher source-record values on 40/40 sampled real Go commits, after fixing domain inconsistencies.
- [x] Windows and Linux integration tests, synthetic observed failure/repair and multi-stack metadata checks.
- [ ] Independent double-reviewed source-reference and downstream-impact gold truth remains unavailable.
- [ ] External buggy/fixed tests have not been executed; historical fix-patch test-path coverage is NOT real breakage prediction.
- [ ] Incremental graph recomputation, process RSS, and cross-language symbol-level parsers remain future engineering work.

**Status:** Phase 3 evaluation framework implemented and real-source measurements reported; independent external impact validity is not yet established. Do not claim production precision.
