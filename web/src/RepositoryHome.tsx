import { useState, type FormEvent } from "react";
import { ArrowRight, ArrowUpRight, Copy, Check, Terminal, GitBranch, Layers3, Search, ShieldCheck } from "lucide-react";
import AdvancedApp from "./App";
import PublicArchitectureGraph from "./PublicArchitectureGraph";
import SystemArchitectureGraph, {type ArchitectureSystem} from "./SystemArchitectureGraph";
import RepositoryInsights from "./RepositoryInsights";
import RepositoryOverview from "./RepositoryOverview";
import "./repository-overview.css";
import "./repository-insights.css";
import "./system-architecture.css";
import "./repository-home.css";

type Commit = { sha: string; short_sha: string; message: string; date: string | null; url: string;
  stats: { additions: number; deletions: number; files_changed: number };
  checks?: { state: string; note: string; checks: { name: string; status: string; conclusion: string; url?: string }[] };
  model_risk?: { status: string; experimental_szz_rank_score?: number; review_band?: string; reason?: string };
  review: { level: string; reasons: string[]; test_files_touched: boolean; basis: string }; };
type Report = {
  repository: { full_name: string; description: string; url: string; stars: number; default_branch: string };
  architecture: { tracked_file_count: number; tree_truncated: boolean; technologies: string[];
    languages: { name: string; files: number }[];
    components: { name: string; file_count: number; languages: string[] }[];
    source_relationships?: { edges: { from: string; to: string; evidence_line: number }[]; sources_inspected: number; scope: string };
    system?: ArchitectureSystem };
  commits: Commit[];
  assessment: { result: string; message: string; ci_summary?: {failed:number;passed:number;pending:number;unverified:number;checked_commits:number;verdict:string;explanation:string} };
};
function humanDate(raw: string | null): string {
  if (!raw) return "Unknown date";
  const date = new Date(raw);
  return Number.isNaN(date.getTime()) ? "Unknown date" : date.toLocaleDateString();
}
const INSTALL_COMMAND = "npm install -g patch-docket-cli@0.6.1";
const USAGE_COMMAND = "patch-docket scan";
const ARCHITECTURE_COMMAND = "patch-docket architecture";
export default function RepositoryHome() {
  const [localMode, setLocalMode] = useState(false);
  const isLocalHost = typeof window !== "undefined" && ["localhost", "127.0.0.1"].includes(window.location.hostname);
  const [url, setUrl] = useState("");
  const [commitScope, setCommitScope] = useState<5 | 10 | "all">(5);
  const [historyPage,setHistoryPage] = useState(1);
  const [historyHasMore,setHistoryHasMore] = useState(false);
  const [historyLoading,setHistoryLoading] = useState(false);
  const [report, setReport] = useState<Report | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState("");
  const [copied, setCopied] = useState<"install" | "run" | "architecture" | null>(null);
  async function copyCommand(kind: "install" | "run" | "architecture") {
    try {
      await navigator.clipboard.writeText(kind === "install" ? INSTALL_COMMAND : kind === "run" ? USAGE_COMMAND : ARCHITECTURE_COMMAND);
      setCopied(kind);
    } catch { setError("Clipboard permission denied. Select and copy the command manually."); }
  }
  if (localMode) return <div className="pd-advanced">
    <button className="pd-return" onClick={() => setLocalMode(false)}>← Repository explorer</button>
    <AdvancedApp />
  </div>;
  async function search(event: FormEvent) {
    event.preventDefault();
    if (!url.trim()) return;
    setWorking(true); setError(""); setReport(null); setSelected("");setHistoryPage(1);setHistoryHasMore(false);
    try {
      const response = await fetch("/api/public/analyze", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repository_url: url.trim(), recent_commits: commitScope === "all" ? 10 : commitScope }),
      });
      const result: unknown = await response.json();
      if (!response.ok) {
        const detail = result && typeof result === "object" && "detail" in result
          ? String((result as { detail: unknown }).detail) : "GitHub request failed";
        throw new Error(detail);
      }
      if (!result || typeof result !== "object" || !("architecture" in result) || !("commits" in result)) {
        throw new Error("Unexpected report returned from the server");
      }
      setReport(result as Report);
      setHistoryHasMore(commitScope==="all" && (result as Report).commits.length===10);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to analyze repository");
    } finally { setWorking(false); }
  }

  async function loadMoreHistory(){
    if(!report||historyLoading||!historyHasMore)return;
    setHistoryLoading(true);setError("");
    try {
      const next=historyPage+1;
      const response=await fetch("/api/public/history",{
        method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({repository_url:report.repository.full_name,page:next}),
      });
      const payload=await response.json();
      if(!response.ok)throw Error(payload.detail||"History page request failed");
      if(!Array.isArray(payload.commits))throw Error("Unexpected history response");
      const seen=new Set(report.commits.map(c=>c.sha));
      setReport({...report,commits:[...report.commits,...payload.commits.filter((c:Commit)=>!seen.has(c.sha))]});
      setHistoryPage(next);
      setHistoryHasMore(Boolean(payload.has_more));
    } catch(e){setError(e instanceof Error?e.message:"History unavailable. Retry.");}
    finally{setHistoryLoading(false);}
  }

  const active = report?.commits.find(commit => commit.sha === selected);
  return <div className="pd-public">
    <header className="pd-nav">
      <div className="pd-brand"><span className="pd-brandmark"><GitBranch size={16}/></span>patch docket<span className="pd-purple">.</span></div>
      <div className="pd-actions">
        <a href="https://github.com/pb1803/patch-docket" target="_blank" rel="noreferrer">GitHub <ArrowUpRight size={13}/></a>
        {isLocalHost ? <button onClick={() => setLocalMode(true)}>Local analysis <ArrowRight size={14}/></button> : <a href="https://github.com/pb1803/patch-docket/blob/main/docs/PHASE5_RELEASE.md" target="_blank" rel="noreferrer">Local engine <ArrowUpRight size={14}/></a>}
      </div>
    </header>
    <main>
      <section className="pd-entry-grid" aria-label="Patch Docket entry points">
        <div className="pd-cli-column">
          <div className="pd-cli-intro">
          <span className="pd-kicker">PATCH DOCKET / DEVELOPER TOOL</span>
          <h1>Understand what changed.<span>Before it ships.</span></h1>
          <p>Inspect staged Git changes from your terminal. Then explore public repositories in the browser.</p>
        </div>
          <div className="pd-terminal-card">
          <div className="pd-command-kicker"><Terminal size={16}/> 01 / INSTALL THE CLI <span>Node.js 20+</span></div>
          <div className="pd-command-line"><code>{INSTALL_COMMAND}</code><button aria-label="Copy CLI install command" onClick={() => copyCommand("install")}>{copied === "install" ? <Check size={17}/> : <Copy size={17}/>} {copied === "install" ? "Copied" : "Copy"}</button></div>
          <p>Published on npm. Local analysis works offline; remote ML scoring is optional.</p>
          <div className="pd-secondary-command"><span>02 / RUN</span><code>{USAGE_COMMAND}</code><button aria-label="Copy CLI run command" onClick={() => copyCommand("run")}>{copied === "run" ? <Check size={15}/> : <Copy size={15}/>}</button></div>
          <div className="pd-secondary-command"><span>03 / ARCHITECTURE</span><code>{ARCHITECTURE_COMMAND}</code><button aria-label="Copy architecture command" onClick={() => copyCommand("architecture")}>{copied === "architecture" ? <Check size={15}/> : <Copy size={15}/>}</button></div>
          <p className="pd-compiler-note">Try <code>patch-docket psf/requests</code> for public commits. The CLI uses the full Python engine automatically when installed in your active environment.</p>
        </div>
        </div>
      <section className="pd-hero pd-hero-entry" aria-label="Public repository explorer">
        <span className="pd-kicker">REPOSITORY INTELLIGENCE</span>
        <h2>Explore any public project.<span>Understand its structure.</span></h2>
        <p>Explore how a public GitHub project is organized, and find recent changes worth reviewing.</p>
        <form className="pd-search" onSubmit={search}>
          <Search size={20}/>
          <input aria-label="Public GitHub repository URL" placeholder="Paste any public GitHub repository URL" value={url} onChange={e => setUrl(e.target.value)}/>
          <button type="submit" disabled={!url.trim() || working}>{working ? "Analyzing…" : "Analyze repo"} <ArrowRight size={16}/></button>
        </form>
        <div className="pd-commit-scope"><label htmlFor="pd-commit-count">Commit history</label><select id="pd-commit-count" value={commitScope} onChange={e => setCommitScope(e.target.value === "all" ? "all" : e.target.value === "10" ? 10 : 5)}><option value="5">Last 5 commits</option><option value="10">Last 10 commits</option><option value="all">Full history · load in pages</option></select><span>{commitScope==="all"?"Review history 10 commits at a time to respect GitHub quotas.":"Available CI evidence is inspected for selected commits."}</span></div>
        <div className="pd-privacy"><ShieldCheck size={14}/> Public repositories only · Read-only · Never executes project code</div>
        {error && <div className="pd-error" role="alert">{error}</div>}
      </section>
      </section>
      {!report && <div className="pd-explain">
        <div><Layers3 size={21}/><strong>Structure</strong><p>Explore folders, languages and frameworks inferred from tracked files.</p></div>
        <div><GitBranch size={21}/><strong>Recent changes</strong><p>Inspect commit sizes, touched files and review signals.</p></div>
        <div><ShieldCheck size={21}/><strong>Source-level analysis</strong><p>Use the separately installed local engine for staged Git and dependency paths.</p></div>
      </div>}
      {report && <div className="pd-report">
        <div className="pd-report-title"><div><span className="pd-eyebrow">REPOSITORY REPORT</span><h2>{report.repository.full_name}</h2><p>{report.repository.description || "Public GitHub repository"}</p></div><a href={report.repository.url} target="_blank" rel="noreferrer">Open on GitHub <ArrowUpRight size={14}/></a></div>
        <div className="pd-stats">
          <div><span>Files inspected</span><strong>{report.architecture.tracked_file_count}{report.architecture.tree_truncated ? "+" : ""}</strong></div>
          <div><span>Languages</span><strong>{report.architecture.languages.length}</strong></div>
          <div><span>Commits sampled</span><strong>{report.commits.length}</strong></div>
          <div><span>GitHub stars</span><strong>{report.repository.stars}</strong></div>
        </div>
        <RepositoryInsights commits={report.commits} languages={report.architecture.languages} ci={report.assessment.ci_summary}/>
        {report.architecture.system && <RepositoryOverview system={report.architecture.system} repository={report.repository.full_name} branch={report.repository.default_branch}/>}
        <div className="pd-columns">
          <section className="pd-panel"><span className="pd-eyebrow">01 / PROJECT STRUCTURE</span><h3>Architecture overview</h3>
            <p className="pd-hint">A typed evidence-backed architecture model. Select components to inspect declarations and source links; the graph is not a verified runtime topology.</p>
            <div className="pd-tags">{report.architecture.technologies.map(t => <span key={t}>{t}</span>)}</div>
            {report.architecture.components.map(folder => <div className="pd-folder" key={folder.name}>
              <Layers3 size={17}/><div><strong>{folder.name}</strong><small>{folder.languages.join(", ") || "Mixed file types"}</small></div><span>{folder.file_count} files</span>
            </div>)}
            {report.architecture.system && <SystemArchitectureGraph system={report.architecture.system} repository={report.repository.full_name} branch={report.repository.default_branch}/>}
            {report.architecture.source_relationships?.edges?.length ? <div className="pd-source-graph"><strong>Source dependency diagram</strong><small>Static imports in sampled files, not runtime service topology.</small><PublicArchitectureGraph relations={report.architecture.source_relationships.edges} repository={report.repository.full_name}/></div> : null}
            {report.architecture.source_relationships && <div className="pd-relationships">
              <strong>Observed source relationships</strong>
              <small>{report.architecture.source_relationships.sources_inspected} source files inspected · bounded sample</small>
              {report.architecture.source_relationships.edges.slice(0, 12).map((edge, index) => <div className="pd-relation" key={index}><code>{edge.from}</code><ArrowRight size={13}/><code>{edge.to}</code><span>line {edge.evidence_line}</span></div>)}
              {report.architecture.source_relationships.edges.length === 0 && <p>No resolvable local imports found in sampled sources.</p>}
            </div>}
            {report.architecture.tree_truncated && <p className="pd-caution">Large repository: only a partial file tree was inspected.</p>}
          </section>
          <section className="pd-panel"><span className="pd-eyebrow">02 / CHANGE HISTORY</span><h3>Recent commits</h3>
            <p className="pd-hint">Transparent metadata-based review priority, not an ML failure prediction.</p>
            {report.commits.map(commit => <button className="pd-commit" key={commit.sha} onClick={() => setSelected(selected === commit.sha ? "" : commit.sha)} aria-expanded={selected === commit.sha}>
              <div><strong>{commit.message}</strong><small>{commit.short_sha} · {humanDate(commit.date)} · {commit.stats.files_changed} files</small></div>
              <span>{commit.checks?.state === "failing_checks_observed" ? "CI failed" : commit.checks?.state === "checks_passed" ? "CI passed" : commit.checks?.state === "pending" ? "CI pending" : commit.review.level + " review"}</span>
            </button>)}
            {commitScope==="all"&&historyHasMore&&<button type="button" className="pd-history-more" disabled={historyLoading} onClick={loadMoreHistory}>{historyLoading?"Loading next 10…":"Load next 10 commits"} <ArrowRight size={15}/></button>}
            {commitScope==="all"&&!historyHasMore&&report.commits.length>0&&<p className="pd-history-finished">History complete or configured page limit reached. Results are based on publicly available GitHub metadata.</p>}
            {active && <div className="pd-selected"><strong>Review evidence</strong><p>{active.review.reasons.join(" · ") || "No notable patch-size signals."}</p>
              <small>+{active.stats.additions} / −{active.stats.deletions} lines · CI: {active.checks?.state?.replaceAll("_", " ") || "not checked"}</small>
              {active.checks?.checks?.slice(0, 8).map((check, index) => <div className="pd-check-detail" key={index}><span>{check.name}</span><strong>{check.conclusion || check.status}</strong>{check.url && <a href={check.url} target="_blank" rel="noreferrer">Evidence <ArrowUpRight size={12}/></a>}</div>)}
              {active.model_risk && <div className="pd-model-evidence"><strong>Trained model</strong>{active.model_risk.status === "scored" ? <p>Experimental SZZ review rank: {active.model_risk.experimental_szz_rank_score?.toFixed(3)} · {active.model_risk.review_band?.replaceAll("_", " ")}</p> : <p>Model abstained: {active.model_risk.reason}</p>}<small>Weak historical labels; not a runtime-failure probability.</small></div>}
              <p>Observed check results do not guarantee complete runtime correctness.</p>
              <a target="_blank" rel="noreferrer" href={active.url}>View original commit <ArrowUpRight size={13}/></a>
            </div>}
          </section>
        </div>
        <div className="pd-notice"><ShieldCheck size={20}/><div><strong>Release readiness: not verified</strong><p>The explorer does not run builds, tests or vulnerability scans. A commit review indicator is not evidence of an actual error.</p></div></div>
      </div>}
    </main>
    <footer className="pd-footer"><span>PATCH DOCKET</span><span>Evidence first. No imaginary guarantees.</span></footer>
  </div>;
}
