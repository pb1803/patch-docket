# Phase 3 — Historical evidence and honest status (18 December 2026)

## Multi-stack product goal
Patch Docket is intended for Git projects of any tech stack. File change/risk features and language classification already work across Python, JavaScript/TypeScript, C/C++, Java, Go and Rust. **Detailed AST symbol-level dependency analysis is currently Python-only.** Support for other languages requires separate analyzers and real benchmarks.

## Historical ML model and data
- Training source: 360,463 historical Git commits from 48 multi-language repositories (amazeng-co/git-jit-defects), with 42,123 SZZ heuristic positive labels.
- Training input Parquet SHA256 frozen to 0463ed5ee01ec3b5ba68a986f37fbaaa9fe14ad5c818ace7778b6585e7b1e80d.
- Compared dummy prior, Logistic Regression, Random Forest, and scikit-learn Histogram Gradient Boosting on the original repo-disjoint validation partition. **Histogram Gradient Boosting was selected again**.
- Historical held-out SZZ test: 40,646 commits across 8 unseen repositories; ROC-AUC about 0.8069 and AP about 0.4071. Those do not measure actual breakage probability or dependency impact.
- Forty-five public PR metadata comparisons remain **unlabeled**, not injected into training.

## Independently curated real-bug metadata — NOT training labels
- BugsInPy: **501 historical Python bugs** across 17 projects; each has a published bugfix patch. 168 have abbreviated commit hashes, to resolve against a full checkout.
- BugsJS: **453 historical JavaScript bugs** across 10 projects; 359 have source-author-published nonzero failing-test counts.
- Together **954 independent historical bug records**. These are separate from the weak SZZ training data, not direct graph edge ground truth. No application code was executed in the registry.
- [BugsInPy and BugsJS registry run](https://github.com/pb1803/patch-docket/actions/runs/50233445636).

## Real historical bugfix static replay (independent published test targets)
The evaluator checks out each known historical buggy commit, stages its published **fix patch** in a disposable Git index, runs the Patch Docket analyzer, compares suggested test filenames with independently published revealing tests, then restores the checkout. Public application code and tests are never executed.

| Python project | Recorded fixes replayed | Cases with at least one published test suggested | Cases with all published tests suggested | Individual published test paths matched |
|---|---:|---:|---:|---:|
| FastAPI | 16/16 | **3/16 (18.75%)** | 2/16 (12.5%) | 3/18 |
| Black | 23/23 | **22/23 (95.65%)** | 10/23 (43.48%) | 22/35 |
| **Combined** | **39/39** | **25/39 (64.10%)** | **12/39 (30.77%)** | **25/53 (47.17%)** |

The two projects differ sharply: Black has a prominent broad/shared test module while FastAPI has many more specialized tests. The combined case hit rate is not a general impact recall, ML accuracy, an observed failure rate, or a causal defect prediction. In particular, these are **historical fix changes** and are not examples of the earlier bug-introduction events.
- [FastAPI 16-case evidence](https://github.com/pb1803/patch-docket/actions/runs/50234344515)
- [Black 23-case evidence](https://github.com/pb1803/patch-docket/actions/runs/50234344575)

## Seven-feature upstream data parity on real Go history
The frozen source dataset contains AdguardTeam/AdGuardHome. We sampled 40 actual source commit SHAs and independently recomputed the seven fields from Git history.
- Original analyzer: **23/40** matched all seven recorded features.
- Diagnosis: nested directory identities, Go *_test.go filenames, dotfile extension categories and test-related shell scripts were handled differently.
- After compatible extraction fixes: **40/40 commits, 280/280 individual comparisons match** the published source-record values.
- This is single-repository record parity (not an audit of every language/repo in the source corpus). It confirms matching dataset outputs on the measured commits, not internal source implementation equality.
- [Verified actual historical commit parity run](https://github.com/pb1803/patch-docket/actions/runs/50235634482)

## Other engineering results
- Four model families compared with fixed repo-disjoint validation; no XGBoost is claimed.
- A SHA-pinned public graph benchmark parsed Flask, pytest and FastAPI source, measured time/memory, and confirmed selected code references.
- AST parsing reuses unchanged Git blobs between HEAD and staged index; full incremental graph recomputation is not implemented.
- 120 unlabeled source callsite review candidates are prepared for independent human annotation; selected perfect fixture scores must not be treated as real graph precision.
- A self-authored disposable Python test verified that one static missing-argument warning predicts a real local TypeError, and fixing the caller makes the test pass. This is NOT a public regression benchmark.

## Remaining Phase 3 scientific acceptance gates
1. Two independent human reviewers must annotate a representative source-target and downstream impact gold set with negatives and adjudication.
2. Reproduce published public buggy/fixed tests under controlled dependencies to establish observed runtime outcomes, rather than relying on test file names.
3. Expand matched-commit seven-feature parity beyond one Go project to other language ecosystems.
4. Evaluate large-repository process RSS and true incremental graph recalculation.
5. Tune impact ranking and thresholds only after valid actual-impact labels exist.

**Honest milestone status:** The Phase 3 engineering/evaluation infrastructure and substantial experiments are complete, but independent real-world impact validation is **not fully complete**. Phases 4–5 (web UI and language-specific analyzers/release) have not started.