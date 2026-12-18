# Phase 3 — evidence quality and runtime evaluation

## What was built

1. **Static-graph gold fixtures** — 14 small, independently authored Python scenarios with expected call edges. The harness uses exact source/target symbol pairs to compute true-positive, extra-edge and missing-edge counts and fixture precision/recall.
2. **Public repository performance benchmark** — clones and reads Flask, pytest and FastAPI source at their *checked-out public SHA*, logs parser errors, file counts, syntactic calls, resolved static edges and wall-clock performance.
3. **Resolution improvements** — recognizes direct explicit re-exports from Python package `__init__.py` files, chained explicit re-exports, nested lexical function references, and uses dotted prefix lookup for speed.

## Running the fixture benchmark

```bash
python -m patch_docket.evaluate --suite tests/fixtures/graph_gold.json \
  --output artifacts/graph_gold_metrics.json --fail-on-mismatch
```

The fixture set is small, selected by us, and created as a development regression tool. A fixture precision of 100% does not mean the model has 100% production precision. It does **not** establish real-world impact accuracy.

## Reproducible public benchmark

GitHub Actions → **Public Python graph performance benchmark**.

The workflow checks out **three pinned commits** from public repositories using GitHub Actions and records the SHA in the report. The reference set is Flask `49943b5`, pytest `d5cef25`, and FastAPI `be15411`. It measures:

- tracked vs parsed Python files and parse problems;
- AST symbol counts;
- syntactic call expressions and resolved static call edges;
- module import edges, graph node counts;
- Git snapshot loading, AST parsing, graph build and total wall time.

The pinned checkouts are clean (no staged changes), and application code is parsed but never executed or imported. The workflow also writes a fixture-gold report so both outputs can be downloaded in one artifact.

**Interpretation:** resolved call-edge count divided by syntactic call expressions is an approximate *resolution rate*, **not measured precision or recall**. This is deliberately not training data, a downstream-impact gold set, runtime bug evidence, a risk probability, or ML defect ground truth.

## What still needs evidence

- Build a **manually audited** open-source symbol-reference and true-change-impact dataset, with at least two reviewers for uncertain cases. Document denominator, agreement, negative examples and precision@k.
- Validate SZZ dataset feature extraction vs real staged-diff feature semantics; perform error analysis by unseen repository and file type.
- Measure total scan memory, CI reproducibility, incremental graph rebuild cost, and real-world resolution errors on a fixed SHA corpus.
- Avoid conflating AST call reference, imported module, executing caller, and observed runtime failure.

## Privacy and safety

The benchmark reads public checkouts from GitHub Actions using Git object APIs and AST parsing. It runs no application code, tests, imports or arbitrary hooks. Artifacts contain aggregate counts, SHA and error filenames, not raw source code.
