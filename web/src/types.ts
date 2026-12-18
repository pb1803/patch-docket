export interface GitEdge {
  source: string;
  target: string;
  kind: string;
  snapshot?: string;
  line?: number | null;
  call_issue?: string | null;
}

export interface GraphNode {
  id: string;
  file: string;
  symbol: string;
  changed: boolean;
}

export interface ImpactFinding {
  file: string;
  previous_file?: string;
  kind: string;
  symbol: string;
  line: number | null;
  description: string;
}

export interface ImpactItem {
  node: string;
  file: string;
  symbol: string;
  hops: number;
  relationship: string;
  origin: string;
  change: string;
  evidence: GitEdge[];
  explanation: string;
}

export interface SuggestedTest {
  file: string;
  reason: string;
  hops: number | null;
  evidence: GitEdge[];
}

export interface LanguageFile {
  path: string;
  language: string;
  status: string;
  detail_level: string;
  is_build_or_dependency_manifest: boolean;
}

export interface ScanReport {
  schema_version: string;
  repository: string;
  staged_files: number;
  summary: {
    staged_files: number;
    changed_symbols: number;
    affected_files: number;
    direct_dependents: number;
    transitive_dependents: number;
    suggested_tests: number;
    possible_call_mismatches: number;
    structural_attention_score: number;
    structural_attention: string;
  };
  features: Record<string, number>;
  language_coverage?: {
    staged_files: LanguageFile[];
    python_symbol_analyzer_files: number;
    js_ts_symbol_analyzer_files?: number;
    cpp_symbol_analyzer_files?: number;
    git_diff_only_files: number;
    unique_language_labels: string[];
    notice: string;
  };
  findings: ImpactFinding[];
  impacts: ImpactItem[];
  affected_symbols: ImpactItem[];
  suggested_tests: SuggestedTest[];
  possible_call_mismatches: {
    caller: string;
    file: string;
    target: string;
    line: number;
    issue: string;
    interpretation: string;
  }[];
  graph: {
    direction: string;
    nodes: GraphNode[];
    edges: GitEdge[];
  } | null;
  warnings: string[];
  limitations: string[];
  prediction?: {
    experimental_risk_score: number;
    threshold_from_validation: number;
    classification: string;
    warning: string;
  };
}

export function isScanReport(value: unknown): value is ScanReport {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return (
    typeof v.repository === "string" &&
    typeof v.staged_files === "number" &&
    typeof v.summary === "object" &&
    v.summary !== null &&
    Array.isArray(v.findings) &&
    Array.isArray(v.impacts) &&
    Array.isArray(v.suggested_tests) &&
    Array.isArray(v.possible_call_mismatches) &&
    Array.isArray(v.warnings) &&
    ("graph" in v) &&
    (v.graph === null || (
      typeof v.graph === "object" && v.graph !== null &&
      Array.isArray((v.graph as { nodes?: unknown }).nodes) &&
      Array.isArray((v.graph as { edges?: unknown }).edges)
    ))
  );
}
