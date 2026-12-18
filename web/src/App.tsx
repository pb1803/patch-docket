import { useEffect, useMemo, useRef, useState, type ChangeEvent, type DragEvent, type ReactNode } from "react";
import {
  Activity, AlertCircle, ArrowDownRight, ArrowRight, Braces,
  Check, CheckCircle2, ChevronDown, ChevronRight, CircleHelp,
  Code2, Download, FileCode2, FileJson, FileSearch, FileText,
  FolderGit2, GitBranch, GitCompareArrows, LayoutDashboard, LockKeyhole,
  Menu, Moon, Play, RefreshCw, Search, Settings2, ShieldAlert, ShieldCheck,
  Sparkles, Sun, Terminal, Upload, X, Zap,
} from "lucide-react";
import { DependencyGraph } from "./Graph";
import { sampleReport } from "./demo";
import type { ImpactItem, ScanReport } from "./types";
import { isScanReport } from "./types";

type Page = "overview" | "graph" | "changes" | "tests";
const NAV: { page: Page; text: string; icon: typeof LayoutDashboard }[] = [
  { page: "overview", text: "Overview", icon: LayoutDashboard },
  { page: "graph", text: "Dependency graph", icon: GitBranch },
  { page: "changes", text: "Change analysis", icon: GitCompareArrows },
  { page: "tests", text: "Test recommendations", icon: CheckCircle2 },
];
const lowercase = (v: string | undefined | null) => (v || "").toLowerCase();
const compact = (v: number) => Number.isFinite(v) ? v.toLocaleString() : "—";
const basename = (s: string) => s.split("/").pop() || s;
const kindText = (s: string) => s.replace(/_/g, " ");
const humanReason = (s: string) => s === "dependency_trace" ? "Dependency trace" : "Filename heuristic";

function Metric({ label, value, icon: Icon, meta, tone }: {
  label: string; value: number | string; icon: typeof FileCode2; meta: string; tone?: string;
}) {
  return (
    <article className="metric-card">
      <div className="metric-head"><span>{label}</span><span className={"metric-icon " + (tone || "")}><Icon size={17}/></span></div>
      <div className="metric-value">{typeof value === "number" ? compact(value) : value}</div>
      <div className="metric-meta">{meta}</div>
    </article>
  );
}
function SectionTitle({ eyebrow, title, sub, right }: {
  eyebrow?: string; title: string; sub?: string; right?: ReactNode;
}) {
  return <div className="section-title">
    <div><div className="eyebrow">{eyebrow}</div><h2>{title}</h2>{sub && <p>{sub}</p>}</div>
    {right}
  </div>;
}
function EmptyState({ icon: Icon, title, description }: { icon: typeof GitBranch; title: string; description: string }) {
  return <div className="empty-state"><div className="empty-icon"><Icon size={25}/></div><h3>{title}</h3><p>{description}</p></div>;
}

function Evidence({ item }: { item: ImpactItem }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="impact-item">
      <button className="impact-item-button" onClick={() => setOpen(v => !v)} aria-expanded={open}>
        <span className="file-icon"><FileCode2 size={16}/></span>
        <span className="impact-main"><strong title={item.file}>{item.file}</strong><span className="mono muted">{item.symbol} · references {item.origin}</span></span>
        <span className="tag">{item.hops} {item.hops === 1 ? "hop" : "hops"}</span>
        <span className="tag tag-muted">{item.relationship === "static_call_reference" ? "Static call" : "Module relation"}</span>
        {open ? <ChevronDown size={17}/> : <ChevronRight size={17}/>}
      </button>
      {open && <div className="evidence-expanded">
        <p>{item.explanation}</p>
        <div className="evidence-steps">
          {item.evidence.map((edge, i) => (
            <div className="evidence-step" key={i}>
              <span className="step-count">{i + 1}</span>
              <div>
                <div className="mono break">{edge.source}</div>
                <div className="edge-caption"><ArrowRight size={12}/> {edge.kind}, {edge.snapshot || "index"}{edge.line != null ? ", line " + edge.line : ""}</div>
                <div className="mono break">{edge.target}</div>
              </div>
            </div>
          ))}
        </div>
      </div>}
    </div>
  );
}

export default function App() {
  const [page, setPage] = useState<Page>("overview");
  const [report, setReport] = useState<ScanReport | null>(null);
  const [source, setSource] = useState<"live" | "import" | "sample" | null>(null);
  const [path, setPath] = useState("");
  const [maxHops, setMaxHops] = useState(5);
  const [modelPath, setModelPath] = useState("");
  const [trustModel, setTrustModel] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [isScanning, setIsScanning] = useState(false);
  const [demoToken, setDemoToken] = useState<string | null>(null);
  const [demoStage, setDemoStage] = useState<"broken" | "fixed" | null>(null);
  const [isPreparingDemo, setIsPreparingDemo] = useState(false);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState("all");
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const fileRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    fetch("/api/health", { signal: AbortSignal.timeout(3500) })
      .then(r => { if (r.ok) setConnected(true); })
      .catch(() => setConnected(false));
  }, []);

  async function scan() {
    setError(null);
    setIsScanning(true);
    try {
      const response = await fetch("/api/scan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          repository_path: path.trim(),
          max_hops: maxHops,
          include_graph: true,
          model_path: modelPath.trim() || null,
          trust_model: trustModel,
        }),
      });
      const payload: unknown = await response.json();
      if (!response.ok) {
        const message = typeof payload === "object" && payload !== null &&
          "detail" in payload ? JSON.stringify((payload as { detail: unknown }).detail) : response.statusText;
        throw new Error(message);
      }
      if (!isScanReport(payload)) throw new Error("The API returned an unexpected report format.");
      setReport(payload);
      setSource("live");
      setConnected(true);
      setPage("overview");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to complete scan.");
      if (cause instanceof TypeError) setConnected(false);
    } finally {
      setIsScanning(false);
    }
  }

  async function manageDemo(action: "prepare" | "fix") {
    setError(null);
    setIsPreparingDemo(true);
    try {
      const response = await fetch("/api/demo/" + action, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(action === "fix" ? { demo_token: demoToken } : {}),
      });
      const payload: unknown = await response.json();
      if (!response.ok) {
        const detail = typeof payload === "object" && payload !== null &&
          "detail" in payload ? String((payload as { detail: unknown }).detail) : response.statusText;
        throw new Error(detail);
      }
      if (typeof payload !== "object" || payload === null) {
        throw new Error("Unexpected response from the demo service.");
      }
      const result = payload as {
        repository_path?: unknown; demo_token?: unknown; report?: unknown;
      };
      if (typeof result.repository_path !== "string" ||
          typeof result.demo_token !== "string" || !isScanReport(result.report)) {
        throw new Error("Demo API returned an invalid scan report.");
      }
      setReport(result.report);
      setSource("live");
      setPath(result.repository_path);
      setDemoToken(result.demo_token);
      setDemoStage(action === "prepare" ? "broken" : "fixed");
      setPage("overview");
      setConnected(true);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not prepare the demo.");
    } finally {
      setIsPreparingDemo(false);
    }
  }

  async function importFile(file: File) {
    setError(null);
    if (file.size > 12 * 1024 * 1024) {
      setError("JSON report exceeds the 12 MB import limit.");
      return;
    }
    try {
      const content: unknown = JSON.parse(await file.text());
      if (!isScanReport(content)) throw new Error("This does not look like a Patch Docket impact report.");
      setReport(content);
      setSource("import");
      setPage("overview");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not read report.");
    }
  }

  function onFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) void importFile(file);
    e.target.value = "";
  }

  function onDrop(e: DragEvent<HTMLElement>) {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0];
    if (file) void importFile(file);
  }

  function exportReport() {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const href = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = href;
    anchor.download = "patch-docket-" + (report.repository.replace(/[^a-z0-9_-]/gi, "-") || "report") + ".json";
    anchor.click();
    URL.revokeObjectURL(href);
  }

  const current = report || sampleReport;
  const inSample = report === null || source === "sample";
  const ready = report !== null;
  const allKinds = useMemo(() => Array.from(new Set(current.findings.map(f => f.kind))).sort(), [current]);
  const visibleFindings = useMemo(() => current.findings.filter(f =>
    (kind === "all" || kind === f.kind) &&
    lowercase(f.file + " " + f.symbol + " " + f.description).includes(lowercase(search))
  ), [current, kind, search]);
  const visibleImpacts = useMemo(() => current.impacts.filter(f =>
    lowercase(f.file + " " + f.symbol + " " + f.origin).includes(lowercase(search))
  ), [current, search]);
  const visibleTests = useMemo(() => current.suggested_tests.filter(t =>
    lowercase(t.file + " " + t.reason).includes(lowercase(search))
  ), [current, search]);

  function go(next: Page) {
    setPage(next);
    setSearch("");
    setSidebarOpen(false);
  }

  return (
    <div className="app-shell" onDragOver={e => e.preventDefault()} onDrop={onDrop}>
      <aside className={"sidebar" + (sidebarOpen ? " sidebar-open" : "")}>
        <div className="brand">
          <div className="brand-logo"><Braces size={23} strokeWidth={2.8}/></div>
          <div><strong>Patch Docket</strong><small>CHANGE INTELLIGENCE</small></div>
          <button className="mobile-close icon-button" onClick={() => setSidebarOpen(false)} aria-label="Close menu"><X size={18}/></button>
        </div>
        <div className="sidebar-label">WORKSPACE</div>
        <nav className="sidebar-nav">
          {NAV.map(item => {
            const Icon = item.icon;
            return <button key={item.page} className={"nav-link" + (page === item.page ? " nav-active" : "")} onClick={() => go(item.page)}>
              <Icon size={18}/><span>{item.text}</span>{page === item.page && <span className="nav-indicator"/>}
            </button>;
          })}
        </nav>
        <div className="sidebar-label sidebar-project-label">CURRENT PROJECT</div>
        <div className="project-tile">
          <div className="project-tile-logo"><FolderGit2 size={18}/></div>
          <div><strong title={current.repository}>{current.repository}</strong><small>{inSample ? "Example workspace" : "Loaded repository report"}</small></div>
        </div>
        <div className="sidebar-spacer"/>
        <div className="sidebar-info">
          <div className="sidebar-info-title"><Sparkles size={16}/> Interpretable by design</div>
          <p>Every potential impact is backed by a source reference, not an invented failure probability.</p>
          <span>PYTHON · JS/TS · C++ AST</span>
        </div>
        <div className="sidebar-footer"><span className="version-tag">v0.5 · LOCAL</span><span className="privacy-mark"><LockKeyhole size={13}/> Private by default</span></div>
      </aside>
      {sidebarOpen && <button className="sidebar-overlay" onClick={() => setSidebarOpen(false)} aria-label="Close sidebar"/>}

      <div className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            <button className="icon-button mobile-menu" onClick={() => setSidebarOpen(true)} aria-label="Open menu"><Menu size={21}/></button>
            <span className="crumb-muted">Workspace</span><ChevronRight size={15}/><strong>{NAV.find(x => x.page === page)?.text}</strong>
          </div>
          <div className="topbar-right">
            <span className={"connection-badge " + (connected ? "connection-online" : "")}><span className="status-dot"/>{connected ? "Engine connected" : "Offline / import mode"}</span>
            <button className="icon-button" onClick={() => setTheme(v => v === "light" ? "dark" : "light")} title="Toggle appearance" aria-label="Toggle appearance">{theme === "light" ? <Moon size={18}/> : <Sun size={18}/>}</button>
            <button className="icon-button" title="About local-first privacy" onClick={() => window.alert("Patch Docket reads your local Git index. The server runs on 127.0.0.1. Your code is not uploaded to a hosted service.")}><CircleHelp size={18}/></button>
            <div className="avatar">PD</div>
          </div>
        </header>

        <main className="content-area">
          <div className="page-heading">
            <div>
              <div className="eyebrow"><span className="eyebrow-line"/> ENGINEERING WORKSPACE / {page.toUpperCase()}</div>
              <h1>{page === "overview" ? "Understand every change." : NAV.find(x => x.page === page)?.text}</h1>
              <p>{page === "overview"
                ? "Trace how your staged code changes ripple across a project—with evidence, not guesswork."
                : "Explore the latest local scan or an imported Patch Docket report."}</p>
            </div>
            <div className="page-actions">
              <button className="button button-outline" onClick={() => fileRef.current?.click()}><Upload size={16}/> Import report</button>
              <button className="button button-primary" disabled={!ready} onClick={exportReport}><Download size={16}/> Export JSON</button>
              <input ref={fileRef} type="file" accept=".json,application/json" hidden onChange={onFileChange}/>
            </div>
          </div>

          {inSample && (
            <div className="sample-banner"><Sparkles size={17}/><div><strong>Previewing sample data.</strong> This is a synthetic demonstration, not a scan of your files. Enter a local Git path or import a report to see real results.</div><button onClick={() => {setReport(sampleReport);setSource("sample");}}>Use example</button></div>
          )}
          {error && <div className="error-banner" role="alert"><AlertCircle size={18}/><span>{error}</span><button onClick={() => setError(null)} aria-label="Dismiss error"><X size={17}/></button></div>}

          <section className="guided-demo" aria-label="Ready-to-run real demo">
            <div className="guided-demo-icon"><GitBranch size={20}/></div>
            <div className="guided-demo-body">
              <strong>Try a real staged-change demo</strong>
              <p>
                {demoStage === "broken"
                  ? "A separate Git project is staged with a missing-password argument. Inspect the detected impact, then apply the fix."
                  : demoStage === "fixed"
                    ? "The demo caller is repaired and staged. The static mismatch warning should now be gone."
                    : "One click creates an isolated Git project, stages a real breaking change, and displays the actual analyzer results—no manual files or Git commands."}
              </p>
              {demoStage && <span className="mono break guided-demo-path">{path}</span>}
            </div>
            <div className="guided-demo-actions">
              {demoStage !== "fixed" && <button
                className="button button-outline"
                onClick={() => void manageDemo("prepare")}
                disabled={isPreparingDemo}
              ><Play size={15}/>{isPreparingDemo ? "Preparing..." : demoStage ? "New demo" : "Generate real test project"}</button>}
              {demoStage === "broken" && <button
                className="button button-primary"
                onClick={() => void manageDemo("fix")}
                disabled={isPreparingDemo}
              ><Check size={15}/> Apply fix & rescan</button>}
              {demoStage === "fixed" && <span className="guided-demo-success"><CheckCircle2 size={16}/> Repair scanned</span>}
            </div>
          </section>

          <section className="scan-panel">
            <div className="scan-panel-header">
              <div className="scan-panel-title"><span className="scan-icon"><Terminal size={19}/></span><div><h2>New staged-change analysis</h2><p>Enter the absolute path of a Git repository on this computer.</p></div></div>
              <span className="scan-local-label"><ShieldCheck size={15}/> Read only · Local</span>
            </div>
            <form className="scan-form" onSubmit={e => {e.preventDefault();void scan();}}>
              <label className="repo-field"><span>REPOSITORY PATH</span><div className="repo-field-input"><FolderGit2 size={19}/><input aria-label="Repository path" value={path} onChange={e => setPath(e.target.value)} required placeholder="E:\resume\patch-docket\patch-docket"/><span className="field-key">LOCAL</span></div></label>
              <button className="button button-primary scan-button" type="submit" disabled={isScanning || !path.trim()}>{isScanning ? <RefreshCw className="spin" size={17}/> : <Play size={16} fill="currentColor"/>}{isScanning ? "Analyzing..." : "Run analysis"}</button>
            </form>
            <div className="scan-bottom">
              <button className="text-button" onClick={() => setShowAdvanced(v => !v)}><Settings2 size={15}/> Advanced options <ChevronDown size={14} className={showAdvanced ? "rotate" : ""}/></button>
              <span><Activity size={14}/> Reads staged changes (git add), never executes project code</span>
            </div>
            {showAdvanced && <div className="advanced-options">
              <label>Max dependency hops <select value={maxHops} onChange={e => setMaxHops(Number(e.target.value))}>{[2,3,4,5,6,8,10,12].map(x => <option key={x}>{x}</option>)}</select></label>
              <label className="advanced-model">Optional trusted model (.joblib)<input value={modelPath} onChange={e => {setModelPath(e.target.value);setTrustModel(false);}} placeholder="Absolute path to your own model"/></label>
              {modelPath && <label className="trust-label"><input type="checkbox" checked={trustModel} onChange={e => setTrustModel(e.target.checked)}/> I trust this model. Joblib files can execute code when loaded.</label>}
              <p>ML output describes weak historical SZZ labels, not the probability of a real-world failure.</p>
            </div>}
          </section>

          <div className="report-context">
            <span><span className="context-circle"><FileJson size={14}/></span><strong>{current.repository}</strong> · {inSample ? "Demo preview" : source === "import" ? "Imported JSON report" : "Live Git scan"}</span>
            <span className="context-right"><span className="context-dot"/> {ready && source !== "sample" ? "Latest report loaded" : "Sample report"} <span className="context-divider"/> <Code2 size={14}/> Python / JS / TS / C++ source graph</span>
          </div>

          {page === "overview" && <>
            <div className="metrics-grid">
              <Metric label="Staged files" value={current.summary.staged_files} icon={FileCode2} meta="Files in Git index" tone="tone-blue"/>
              <Metric label="Changed symbols" value={current.summary.changed_symbols} icon={Braces} meta="Python / JS / TS / C++ declarations" tone="tone-violet"/>
              <Metric label="Affected files" value={current.summary.affected_files} icon={GitBranch} meta="Potential downstream references" tone="tone-orange"/>
              <Metric label="Suggested tests" value={current.summary.suggested_tests} icon={CheckCircle2} meta="Candidates; not executed" tone="tone-green"/>
            </div>
            <div className="dashboard-grid">
              <section className="card attention-card">
                <SectionTitle eyebrow="REVIEW PRIORITY" title="Change attention" sub="Explainable structural heuristic · not a failure probability"/>
                <div className="attention-body">
                  <div className="score-ring" style={{"--percent": current.summary.structural_attention_score + "%"} as React.CSSProperties}>
                    <div><strong>{current.summary.structural_attention_score}</strong><span>/ 100</span></div>
                  </div>
                  <div className="attention-info">
                    <span className="eyebrow">ATTENTION LEVEL</span>
                    <div className="attention-name">{kindText(current.summary.structural_attention)}</div>
                    <p>Based on the types of changed symbols and potential dependencies—not observed failures.</p>
                    <button className="inline-link" onClick={() => go("changes")}>Review detected changes <ArrowRight size={15}/></button>
                  </div>
                </div>
                {current.prediction ? <div className="ml-note"><Sparkles size={17}/><span><strong>Experimental SZZ score: {(current.prediction.experimental_risk_score * 100).toFixed(1)}%</strong><br/>This is a weak-label ranking score, not a calibrated probability of failure.</span></div> :
                  <div className="ml-note"><Zap size={17}/><span><strong>ML model not loaded</strong><br/>The structural analyzer runs independently of machine learning.</span></div>}
              </section>
              <section className="card activity-card">
                <SectionTitle eyebrow="CHANGE BREAKDOWN" title="Where changes propagate" sub="Based on static source references only" right={<button className="inline-link" onClick={() => go("graph")}>View graph <ArrowRight size={14}/></button>}/>
                <div className="breakdown-list">
                  <div><div className="breakdown-text"><span><i className="legend-dot blue"/> Direct dependents</span><strong>{current.summary.direct_dependents}</strong></div><div className="bar-track"><div className="bar-fill blue" style={{width: (current.summary.direct_dependents / Math.max(current.summary.direct_dependents + current.summary.transitive_dependents, 1) * 100) + "%"}}/></div></div>
                  <div><div className="breakdown-text"><span><i className="legend-dot purple"/> Transitive dependents</span><strong>{current.summary.transitive_dependents}</strong></div><div className="bar-track"><div className="bar-fill purple" style={{width: (current.summary.transitive_dependents / Math.max(current.summary.direct_dependents + current.summary.transitive_dependents, 1) * 100) + "%"}}/></div></div>
                  <div><div className="breakdown-text"><span><i className="legend-dot orange"/> Possible call mismatches</span><strong>{current.summary.possible_call_mismatches}</strong></div><div className="bar-track"><div className="bar-fill orange" style={{width: Math.min(100, current.summary.possible_call_mismatches * 25) + "%"}}/></div></div>
                </div>
                <div className="breakdown-footer"><span><GitCompareArrows size={16}/> {current.findings.length} change findings</span><span>{current.graph?.edges.length || 0} observed graph edges</span></div>
              </section>
            </div>
            <div className="dashboard-grid dashboard-grid-lower">
              <section className="card findings-preview">
                <SectionTitle eyebrow="LATEST FINDINGS" title="Changes that deserve a look" right={<button className="inline-link" onClick={() => go("changes")}>View all <ArrowRight size={14}/></button>}/>
                {current.findings.length ? current.findings.slice(0, 4).map((f,i) => <div className="finding-preview-item" key={i}><span className={"finding-square " + (f.kind === "contract_changed" || f.kind === "removed" ? "finding-warn" : "")}><FileCode2 size={17}/></span><div><strong>{f.symbol}</strong><span>{f.file}</span><p>{f.description}</p></div><span className="tag tag-muted">{kindText(f.kind)}</span></div>) :
                  <EmptyState icon={FileSearch} title="No Python findings" description="There are no changed symbols in this report."/>}
              </section>
              <section className="card test-preview">
                <SectionTitle eyebrow="NEXT TO VERIFY" title="Recommended test files" right={<button className="inline-link" onClick={() => go("tests")}>See all <ArrowRight size={14}/></button>}/>
                {current.suggested_tests.length ? current.suggested_tests.slice(0, 5).map((t,i) => <div className="test-preview-row" key={i}><span className="test-check"><Check size={15}/></span><div><strong>{basename(t.file)}</strong><span className="mono">{t.file}</span></div><span className="tag">{humanReason(t.reason)}</span></div>) :
                  <EmptyState icon={CheckCircle2} title="No specific tests identified" description="Try a staged Python edit with traceable callers."/>}
                <div className="card-hint"><ShieldAlert size={15}/> Recommendations do not mean tests were executed or failed.</div>
              </section>
            </div>
            <div className="coverage-panel"><span className="coverage-symbol"><Activity size={20}/></span><div><strong>Multi-stack visibility</strong><p>{current.language_coverage?.python_symbol_analyzer_files ?? 0} Python files · {current.language_coverage?.js_ts_symbol_analyzer_files ?? 0} JS/TS files · {current.language_coverage?.cpp_symbol_analyzer_files ?? 0} C++ files (bounded) · {current.language_coverage?.git_diff_only_files ?? 0} files with Git-only coverage. Dynamic dispatch and tsconfig aliases remain outside static resolution.</p></div><span className="pill pill-blue">Transparent coverage</span></div>
          </>}

          {page === "graph" && <DependencyGraph report={current}/>}

          {page === "changes" && <>
            <SectionTitle eyebrow="STAGED CODE" title="Findings and impacted files" sub="Structural differences from HEAD to Git index, with traceable evidence."/>
            <div className="filterbar">
              <div className="search-field"><Search size={17}/><input placeholder="Filter files, symbols, changes..." value={search} onChange={e => setSearch(e.target.value)}/></div>
              <select aria-label="Filter change type" value={kind} onChange={e => setKind(e.target.value)}>
                <option value="all">All change types</option>
                {allKinds.map(k => <option key={k} value={k}>{kindText(k)}</option>)}
              </select>
            </div>
            <div className="two-col">
              <section className="card list-card">
                <div className="list-heading"><h3>Changed code</h3><span>{visibleFindings.length} findings</span></div>
                {visibleFindings.length ? visibleFindings.map((f, i) => <div className="change-row" key={i}><div className="change-row-top"><span className={"pill " + (f.kind === "contract_changed" || f.kind === "removed" ? "pill-orange" : "pill-blue")}>{kindText(f.kind)}</span><span className="muted small">{f.line != null ? "Line " + f.line : "Module-wide"}</span></div><strong>{f.symbol}</strong><div className="mono break muted">{f.file}</div><p>{f.description}</p></div>) :
                  <EmptyState icon={FileSearch} title="No matching findings" description="Try changing your search terms or filter."/>}
              </section>
              <section className="card list-card">
                <div className="list-heading"><h3>Potentially affected files</h3><span>{visibleImpacts.length} files</span></div>
                {visibleImpacts.length ? visibleImpacts.map((item, i) => <Evidence key={i} item={item}/>) :
                  <EmptyState icon={GitBranch} title="No matching dependencies" description="Static analysis has not identified downstream references."/>}
              </section>
            </div>
            {current.possible_call_mismatches.length > 0 && <section className="card mismatches-panel">
              <SectionTitle eyebrow="API CONTRACT CHECKS" title="Potential call incompatibilities" sub="Static argument checks only; not runtime-verified failures."/>
              {current.possible_call_mismatches.map((m, i) => <div className="mismatch-row" key={i}><span className="mismatch-icon"><AlertCircle size={19}/></span><div><strong>{m.issue}</strong><span className="mono break">{m.caller} → {m.target}</span><p>{m.file} · line {m.line}</p></div></div>)}
            </section>}
          </>}

          {page === "tests" && <>
            <SectionTitle eyebrow="TEST SELECTION" title="What should you test next?" sub="Candidate tests based on source references and conservative filename heuristics."/>
            <div className="filterbar"><div className="search-field"><Search size={17}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search suggested test paths..."/></div><span className="tag">{visibleTests.length} candidates</span></div>
            <section className="card list-card">
              <div className="list-heading"><h3>Recommended test files</h3><span>No tests executed</span></div>
              {visibleTests.length ? visibleTests.map((t,i) => <div key={i} className="recommendation-row"><div className="recommendation-icon"><FileText size={19}/></div><div className="recommendation-content"><strong>{t.file}</strong><p>{t.reason === "dependency_trace" ? "Statically connected to a changed symbol" : "Filename heuristic; connection is not confirmed"}</p><span className="tag">{humanReason(t.reason)}</span>{t.hops && <span className="tag tag-muted">{t.hops} hops</span>}</div></div>) :
                <EmptyState icon={CheckCircle2} title="No candidate tests found" description="No statically traceable or matching-named test paths were found in this report."/>}
            </section>
            <div className="coverage-panel"><span className="coverage-symbol"><ShieldAlert size={20}/></span><div><strong>Why no automatic testing?</strong><p>Patch Docket reads code without executing untrusted repositories. Test results and actual runtime failures require a separate explicit test run.</p></div></div>
          </>}

          <footer className="page-footer"><span><LockKeyhole size={14}/> Local analysis. No source upload.</span><span>Patch Docket · Experimental change intelligence</span><a href="https://github.com/pb1803/patch-docket" target="_blank" rel="noreferrer">GitHub <ArrowDownRight size={14}/></a></footer>
        </main>
      </div>
    </div>
  );
}
