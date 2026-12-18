# Phase 3 — source-inspected public-call annotation & reversible change probes

## Motivation

Handwritten code fixtures check implementation assumptions, not generalization. This phase adds a separate, source-based audit of **pinned real repositories** and an **index-only signature-edit experiment** on those repositories.

## Call-site audit

- Catalog: `tests/fixtures/public_source_references.json`.
- Source files were inspected at the exact pinned SHAs, recording the caller symbol, expected declaration, original line number and a source fragment.
- 17 selected expected positive call sites and 4 negative/non-call sites from Flask, pytest, FastAPI.
- The audit verifies Git SHA, precise source snippet, target declaration, caller/target/line graph edge, and absence of unexpected call edges at preselected negative sites.
- Results: `artifacts/public_source_reference_audit.json` when the pinned benchmark workflow runs.
- These examples are **source-inspected annotations**, NOT independently adjudicated or representative real-world labels.

The audit's **selected-positive hit rate** is not true global recall. Its negative-site score is not precision. Only a tiny set of preselected sites is evaluated. This should never be advertised as proof of general production correctness.

## Staged signature edits in disposable cloned checkouts

- Manifest: `tests/fixtures/public_staged_probes.json`.
- The runner verifies exact SHA, clean Git index, unchanged target file and unique signature anchor.
- A changed signature is written to a new Git blob; **only the index** is updated. The working-tree source remains untouched.
- The existing staged-impact analyzer runs against the index/HEAD versions.
- The audit checks that specific source-inspected callers are identified as potential missing-argument sites.
- A `finally` block restores the original index object even if analysis throws. No application code runs and **no real defect is introduced or demonstrated**.

Results: `artifacts/public_staged_impact_probes.json`. The resulting selected callsite detection rate is only an experimental static propagation check.

## Reproduce with GitHub Actions

Go to **Actions → Public Python graph performance benchmark** and download the run artifact; it contains:

1. `graph_gold_metrics.json` — small handcrafted AST edge fixtures.
2. `public_source_reference_audit.json` — pinned real-source line-level checks.
3. `public_staged_impact_probes.json` — synthetic staged-only change propagation.
4. `public_graph_benchmark.json` — timing, graph counts, SHA and optional instrumented Python allocation peak.

All public files are checked out at explicit SHA. No cloned application source is imported or executed. The benchmark machine reads public source but does not transmit its content to external services.

## Remaining research

A defensible independent real-world quality claim requires sampling by project and file type, double-reviewing random positive/negative cases, measuring inter-reviewer agreement, and comparing predictions to agreed annotations. Actual observed test failures should be kept in a separate target with reproducible evidence. No such exhaustive or independently adjudicated labels have been claimed yet.
