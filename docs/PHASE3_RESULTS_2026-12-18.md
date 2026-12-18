# Phase 3 — Verified Engineering Results (2026-12-18)

## Repeatable CI and sample summary

- Code commit: `404b52ebeff368e27dcc60288eb5eb3ad06ce9b9`.
- CI: [run 50230213596](https://github.com/pb1803/patch-docket/actions/runs/50230213596): **66 tests passed on Ubuntu and 66 on Windows**.
- Public benchmark: [run 50230213587](https://github.com/pb1803/patch-docket/actions/runs/50230213587), [artifact](https://github.com/pb1803/patch-docket/actions/runs/50230213587/artifacts/17197736216):
  - **17 of 17** source-inspected *selected positive call sites* matched the Python AST graph, and **4 of 4** preselected negative sites had no unwanted resolved call edges.
  - **5 of 5** manually selected callers were flagged after **synthetic staged-only** function signature modifications on disposable pinned public repo checkouts.
  - The stage benchmark originally reported 4/5 because the test assumed HEAD line numbers remained unchanged after inserting a line in the staged index. Fixed the benchmark to map HEAD lines to index lines. No application code was executed.
- ML audit: [run 50230213646](https://github.com/pb1803/patch-docket/actions/runs/50230213646), [model and audit artifact](https://github.com/pb1803/patch-docket/actions/runs/50230213646/artifacts/17197205920):
  - Held-out evaluation covers **8 repository-disjoint projects** comprising **40,646 historical SZZ-labelled commits**.
  - Individual repository metrics, reliability bins and train-vs-unseen-repository feature profiles were saved.
  - **45 unlabeled merged-PR metadata cases** were collected for partial feature-distribution comparison. `hunks` is missing and **was not invented**; no PR defect labels were created.

## Measured static graph time and Python allocations

On a GitHub-hosted Linux runner using pinned public Git SHA checkouts:

| Public project | Parsed Python files | Total full-graph scan seconds | Peak traced Python allocations (MiB) |
|---|---:|---:|---:|
| Flask | 83 | 0.3654 | 8.526 |
| pytest | 274 | 1.8737 | 36.811 |
| FastAPI | 1,244 | 3.4722 | 32.978 |

Total timing is from an **uninstrumented** pass; Python allocation peaks came from **a separately repeated, instrumented** pass with `tracemalloc`. Peak traced allocations exclude unmanaged native resident-memory usage. Times are not Windows or incremental change-analysis times; the scanned repositories had clean Git indexes.

## Evidence boundaries

These positive cases are **selected source-reference annotations, not a random sample**. The negative cases are likewise preselected. Thus **17/17 and 4/4 are fixture selection results only**, not a claim of production precision, recall, calibrated defect probability, or real downstream impact.

The staged probes create **synthetic changes in disposable indexes**. A static missing-argument diagnostic is not a reproduced runtime bug. The SZZ model ranks a different historical weak-label task and cannot validate graph impact claims. Merged PR metadata is unlabeled, its unit differs from commits, and its hunk counts are unavailable.

## Remaining research before phase 3 can be declared complete

1. Independently audit a representative real source-edge and downstream-impact gold set with reviewers and negatives. Report reviewer agreement and unbiased sampling.
2. Establish source extraction feature parity on actual public commit diffs, then assess staging/PR domain shift for all seven model inputs.
3. Measure true observed failures (in a separate label set), SZZ calibration limitations, large-repo process RSS and incremental graph latency.
4. Revisit rule-based triage indicator weighting only after defensible evidence exists.

**Source checkouts pinned:**

- Flask `49943b5a94413a530761350f04e896f76e8d620e`
- pytest `d5cef25fd01bbd87a51b9840ff30b4bd646793b2`
- FastAPI `be154114d8e42cb8700f6da5e674581ee45acca0`
