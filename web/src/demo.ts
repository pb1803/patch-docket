import type { ScanReport } from "./types";

/** Deliberately synthetic sample for UI exploration, never a real scan. */
export const sampleReport: ScanReport = {
  schema_version: "0.2.0",
  repository: "sample-workspace",
  staged_files: 1,
  features: { nfiles: 1, la: 2, ld: 1, hunks: 1, ndirs: 1, nexts: 1, test_ratio: 0, churn: 3, add_ratio: 0.667, churn_per_file: 3 },
  summary: {
    staged_files: 1, changed_symbols: 1, affected_files: 2,
    direct_dependents: 1, transitive_dependents: 1, suggested_tests: 1,
    possible_call_mismatches: 1, structural_attention_score: 45,
    structural_attention: "medium",
  },
  findings: [{
    file: "src/auth.py", previous_file: "src/auth.py", kind: "contract_changed",
    symbol: "verify_token", line: 4,
    description: "Function verify_token gained a required argument.",
  }],
  impacts: [
    {
      node: "src/service.py::login", file: "src/service.py", symbol: "login",
      hops: 1, origin: "src/auth.py::verify_token", change: "contract_changed",
      relationship: "static_call_reference",
      evidence: [{ source: "src/service.py::login", target: "src/auth.py::verify_token", kind: "calls", line: 13, snapshot: "index" }],
      explanation: "A static call references the changed function; this does not prove a failure.",
    },
    {
      node: "tests/test_service.py::test_login", file: "tests/test_service.py", symbol: "test_login",
      hops: 2, origin: "src/auth.py::verify_token", change: "contract_changed",
      relationship: "static_call_reference",
      evidence: [
        { source: "tests/test_service.py::test_login", target: "src/service.py::login", kind: "calls", line: 8, snapshot: "index" },
        { source: "src/service.py::login", target: "src/auth.py::verify_token", kind: "calls", line: 13, snapshot: "index" },
      ],
      explanation: "A transitive source-level reference; the test has not been executed.",
    },
  ],
  affected_symbols: [],
  suggested_tests: [{
    file: "tests/test_service.py", reason: "dependency_trace", hops: 2,
    evidence: [{ source: "tests/test_service.py::test_login", target: "src/service.py::login", kind: "calls", line: 8, snapshot: "index" }],
  }],
  possible_call_mismatches: [{
    caller: "src/service.py::login", file: "src/service.py",
    target: "src/auth.py::verify_token", line: 13,
    issue: "Potential missing required parameter: strict",
    interpretation: "Static mismatch only; not a verified runtime failure.",
  }],
  graph: {
    direction: "consumer_to_dependency",
    nodes: [
      { id: "src/auth.py::verify_token", file: "src/auth.py", symbol: "verify_token", changed: true },
      { id: "src/service.py::login", file: "src/service.py", symbol: "login", changed: false },
      { id: "tests/test_service.py::test_login", file: "tests/test_service.py", symbol: "test_login", changed: false },
    ],
    edges: [
      { source: "src/service.py::login", target: "src/auth.py::verify_token", kind: "calls", line: 13, snapshot: "index" },
      { source: "tests/test_service.py::test_login", target: "src/service.py::login", kind: "calls", line: 8, snapshot: "index" },
    ],
  },
  language_coverage: {
    staged_files: [{ path: "src/auth.py", language: "Python", status: "M", detail_level: "python_ast_symbols", is_build_or_dependency_manifest: false }],
    python_symbol_analyzer_files: 1, git_diff_only_files: 0,
    unique_language_labels: ["Python"], notice: "Example only; not a real repository scan.",
  },
  warnings: [],
  limitations: [
    "Demo report is synthetic.",
    "Static edges are not proof of runtime execution or bugs.",
    "Detailed symbol analysis currently supports Python only.",
  ],
};
