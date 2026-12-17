# Python staged-change impact engine (v0.2)

## Runtime contract
- Python 3.10+; no extra parser library needed.
- Read **HEAD** and the **staged index** through Git blobs; **do not** import code, execute tests, follow symlinks or inspect unstaged edits.
- Comparison ignores whitespace and comments because AST structures omit formatting.
- The current product scope is Python. Other changed languages are listed as unsupported and never silently analyzed.

## Algorithm

1. Use NUL-separated Git listings to locate indexed and committed Python source files. Reject unresolved index merges and very large source sets.
2. Parse both snapshots with the standard-library AST. Index functions, async functions, methods, classes, module-level expressions, imports and source line numbers.
3. Detect added/removed declarations, changed signatures/decorators/classes, implementation changes, module-level expression and import differences, module moves/deletions and syntax errors.
4. Build directed edges (**consumer → dependency**) for an AST-resolved function/method call, plus separate broader **module import** relationships. Local resolution supports import aliases, relative imports and src-layout packages.
5. Start at changed symbols; also use prior snapshot edges to reach callers of removed or renamed definitions. Reverse breadth-first traverse up to the configured hop limit.
6. Group impacted symbols into potentially affected *files*, carrying hop counts, source/target nodes, originating change, edge type, reference line and whether evidence came from HEAD or the Git index.
7. For changed function signatures, compare resolvable staged calls against required/optional positional and keyword parameters. Exclude runtime-unknown unpacking and decorated wrappers; report only mismatches not already present in HEAD, with call-site evidence.
8. Recommend tracked test paths reached by dependency edges; use filename similarity only as a lower-confidence fallback.
9. Export a deterministic JSON report with nodes/edges, findings, attention score, warnings and limitations, or a text rendering.

## Interpreting results
- \`static_call_reference\`: syntactically resolved AST call expression. It is **not** proven runtime execution or breakage.
- \`potential_module_dependency\`: an imported-module relationship. Its downstream exposure is weaker evidence than an observed call.
- \`structural_attention_score\`: a deterministic triage heuristic from change categories, affected files and tests, **not** a failure probability, not an ML model.
- Optional \`prediction.experimental_risk_score\`: separately trained historical SZZ classifier from Phase 1; its output is **not** ground truth for graph impact.

### Example
\`pkg/core.py::validate\` changed signature.

\`\`\`text
pkg/service.py::authorize  --calls (line 3)--> pkg/core.py::validate
pkg/routes.py::handle      --calls (line 3)--> pkg/service.py::authorize
tests/test_routes.py::test_handle --calls--> pkg/routes.py::handle
\`\`\`

Reverse traversal: changed \`validate\` → \`authorize\` → \`handle\` → \`test_handle\`; suggested test: \`tests/test_routes.py\`.

## Current limitations and next benchmark
Python is dynamic. The analyzer does not yet reliably resolve star imports, decorators as implicit calls, reflection (\`getattr\`), dynamic importlib usage, framework dependency injection, higher-order/indirect calls, custom import hooks, re-exports, dynamically rebound aliases, or type-aware virtual dispatch. Evidence may contain false positives from shadowed names and miss true runtime edges. Import root resolution is heuristic, especially in monorepos. Very large repositories are refused rather than silently truncated; oversized or undecodable tracked files are disclosed in warnings. No project tests or code execute.

Before claiming precision/recall, create a manually reviewed gold set; use \`docs/IMPACT_ANNOTATION.md\` and the 45 collected public PR candidate cases. Graph accuracy and runtime latency must be measured on real open-source repositories, not just synthetic unit-test fixtures.

## Usage
\`\`\`bash
pip install -e ".[dev]"
pytest -q
patch-docket scan --repo /path/to/repo --format text
patch-docket scan --repo /path/to/repo --format json -o report.json --max-hops 5
\`\`\`

For optional trained ranking supply \`--model /path/to/risk_model.joblib\` only from your trusted training run.
