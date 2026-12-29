import { architectureModel } from "./architecture-model.mjs";
import model from "../../model/risk_v1.json" with { type: "json" };
import { portableScore } from "../model/scorer.mjs";
/* Public read-only Vercel endpoint. Not the private Python staged-Git backend.
   No arbitrary URLs, checkouts, repository execution or model deserialization. */
const LANG = { ".py":"Python", ".ts":"TypeScript", ".tsx":"TypeScript", ".js":"JavaScript",
  ".jsx":"JavaScript", ".cpp":"C++", ".hpp":"C++", ".h":"C++", ".go":"Go",
  ".rs":"Rust", ".java":"Java", ".cs":"C#" };
const MANIFESTS = { "package.json":"Node.js packages", "pyproject.toml":"Python package",
  "requirements.txt":"Python dependencies", "cargo.toml":"Rust package",
  "go.mod":"Go modules", "dockerfile":"Container build",
  "compose.yml":"Container services", "vite.config.ts":"Vite frontend" };
const suffix = path => { const name = path.split("/").pop() || ""; return name.includes(".") ? "." + name.split(".").pop().toLowerCase() : ""; };
function repositorySlug(raw) {
  let value = String(raw || "").trim();
  if (value.startsWith("https://")) {
    const url = new URL(value);
    if (!["github.com", "www.github.com"].includes(url.hostname) || url.username ||
        url.password || url.search || url.hash || url.port) throw Error("Only public HTTPS github.com repositories");
    value = url.pathname.replace(/^\/|\/$/g, "");
  }
  const pieces = value.split("/");
  if (pieces.length !== 2 || pieces.some(p => !/^[a-zA-Z0-9_.-]{1,100}$/.test(p) || p === "." || p === ".."))
    throw Error("Use github.com/owner/repository");
  return [pieces[0], pieces[1].replace(/\.git$/, "")];
}
async function github(path, query = "") {
  const url = "https://api.github.com/repos/" + path + query;
  const token = process.env.GITHUB_TOKEN || process.env.PATCH_DOCKET_GITHUB_TOKEN;
  const headers = { "Accept": "application/vnd.github+json", "User-Agent": "patch-docket-explorer" };
  if (token) headers.Authorization = "Bearer " + token;
  const response = await fetch(url, {
    redirect: "error", signal: AbortSignal.timeout(9500),
    headers,
  });
  if (!response.ok) {
    const status = response.status === 403 ? 429 : response.status;
    const error = Error(status === 429 ? "Public GitHub API rate limit reached" : "GitHub returned " + response.status);
    error.status = status;
    throw error;
  }
  return response.json();
}
function architecture(paths, truncated) {
  const folders = new Map(), langs = new Map(), technologies = new Set();
  for (const path of paths) {
    const folder = path.includes("/") ? path.split("/")[0] : "(root)";
    const group = folders.get(folder) || [];
    group.push(path);
    folders.set(folder, group);
    const lang = LANG[suffix(path)];
    if (lang) langs.set(lang, (langs.get(lang) || 0) + 1);
    const manifest = MANIFESTS[(path.split("/").pop() || "").toLowerCase()];
    if (manifest) technologies.add(manifest);
  }
  return {
    tracked_file_count: paths.length, tree_truncated: truncated,
    technologies: [...technologies].sort(),
    languages: [...langs].sort((a,b) => b[1] - a[1]).slice(0,6).map(([name,files]) => ({name,files})),
    components: [...folders].sort((a,b) => b[1].length - a[1].length).slice(0,12).map(([name,items]) => ({
      name, file_count:items.length,
      languages:[...new Set(items.map(x=>LANG[suffix(x)]).filter(Boolean))].slice(0,3)
    })),
  };
}
function priority(files, stats) {
  const count = files.length, size = (stats.additions || 0) + (stats.deletions || 0);
  let score = 0;
  const reasons = [];
  if (count >= 12) {score += 2; reasons.push("Touches at least 12 files");}
  else if (count >= 5) {score++; reasons.push("Touches several files");}
  if (size >= 1000) {score += 2; reasons.push("Large patch");}
  else if (size >= 250) {score++; reasons.push("Moderate patch");}
  const testFiles = files.some(f => /(^|\/)(tests?|__tests__)\/|\.test\.|\.spec\.|test_|_test\./i.test(f.filename || ""));
  if (!testFiles && size >= 100) {score++; reasons.push("No test-file change detected");}
  return { level:score >= 3 ? "higher" : score ? "moderate" : "lower",
    reasons, test_files_touched:testFiles, basis:"Heuristic review priority, not a defect prediction." };
}

function sourceCandidates(paths) {
  const eligible = paths.filter(p => /\.(py|js|jsx|ts|tsx|cpp|hpp|h)$/.test(p)
    && !/(^|\/)(tests?|__tests__)\/|\.test\.|\.spec\./i.test(p)
    && p.split("/").length <= 6);
  const score = p => (p.startsWith("src/") ? 10 : 0) +
    (p.includes("/__init__.py") ? 5 : 0) +
    (/\/(app|core|service|main|index|api)\./.test(p) ? 3 : 0) +
    (p.endsWith(".py") ? 2 : 0) - p.split("/").length;
  return eligible.sort((a,b) => score(b) - score(a) || a.localeCompare(b)).slice(0, 12);
}
function resolveSourceImport(path, spec, available, extensions) {
  let candidates = [];
  if (path.endsWith(".py")) {
    const origin = path.split("/").slice(0,-1);
    if (spec.startsWith(".")) {
      const dots = (spec.match(/^\.+/) || [""])[0].length;
      for (let i=1; i<dots; i++) origin.pop();
      const suffix = spec.slice(dots).split(".").filter(Boolean);
      const stem = [...origin, ...suffix].join("/");
      candidates = [stem+".py", stem+"/__init__.py"];
    } else {
      const stem = spec.replace(/\./g, "/");
      candidates = [stem+".py", stem+"/__init__.py",
        "src/"+stem+".py", "src/"+stem+"/__init__.py"];
    }
  } else if (spec.startsWith(".") || spec.includes("/")) {
    const origin = path.split("/").slice(0,-1);
    for (const part of spec.split("/")) {
      if (part === "..") origin.pop();
      else if (part !== "." && part) origin.push(part);
    }
    const stem = origin.join("/");
    candidates = [stem, ...extensions.map(ext => stem+ext),stem+"/index.ts",stem+"/index.js"];
  }
  return candidates.find(candidate => available.has(candidate)) || null;
}
async function sourceGraph(slug, paths) {
  const sample = sourceCandidates(paths);
  const available = new Set(paths);
  const extensions = [".ts",".tsx",".js",".jsx",".py",".cpp",".hpp",".h"];
  const retrieved = await Promise.all(sample.map(async path => {
    try {
      const result = await github(slug + "/contents/" + path.split("/").map(encodeURIComponent).join("/"));
      if (result.encoding !== "base64" || result.size > 50000) return null;
      return {path, source: Buffer.from(result.content,"base64").toString("utf8")};
    } catch { return null; }
  }));
  const edges = [];
  const routes = [];
  for (const entry of retrieved) {
    if (!entry) continue;
    const {path,source} = entry;
    // Bounded syntax evidence only. Framework routing resolution and runtime
    // registration are not verified by this extractor.
    const routePattern=/(?:@(?:app|router|api|bp)\.(get|post|put|patch|delete)\s*\(\s*|\b(?:app|router|server)\.(get|post|put|patch|delete)\s*\(\s*)["'](\/[^"'\n]{0,120})["']/g;
    for(const match of source.matchAll(routePattern)){
      routes.push({path,method:(match[1]||match[2]).toUpperCase(),route:match[3],
        evidence_line:source.slice(0,match.index||0).split("\n").length,
        evidence_kind:"route_declaration_syntax"});
      if(routes.length>=24)break;
    }
    const expressions = [
      /(?:^|\n)\s*(?:import\s+[^;\n]+?\s+from\s*|export\s+[^;\n]+?\s+from\s*)["']([^"']+)["']/g,
      /(?:^|\n)\s*from\s+([\w.]+)\s+import\s+/g,
      /(?:^|\n)\s*#\s*include\s+"([^"]+)"/g,
      /(?:^|\n)\s*(?:const|let|var)\s+\w+\s*=\s*require\(["']([^"']+)["']\)/g,
    ];
    for (const expression of expressions) {
      for (const match of source.matchAll(expression)) {
        const resolved = resolveSourceImport(path,match[1],available,extensions);
        if (resolved && resolved !== path) edges.push({
          from:path,to:resolved,kind:"static_import",
          evidence_line:source.slice(0,match.index || 0).split("\n").length
        });
        if (edges.length >= 60) break;
      }
      if (edges.length >= 60) break;
    }
    if (edges.length >= 60) break;
  }
  return { edges, routes:routes.slice(0,24), sources_inspected: retrieved.filter(Boolean).length,
    eligible_sources_sampled: sample.length,
    scope:"Bounded observed source imports, not complete runtime architecture." };
}


async function readManifestBodies(slug, paths) {
  // A small, bounded set of configuration sources gives the component model
  // verifiable identities without fetching and interpreting arbitrary files.
  const chosen = paths.filter(path =>
    /(^|\/)(package\.json|docker-compose\.ya?ml|compose\.ya?ml|pyproject\.toml|go\.mod|cargo\.toml)$/i.test(path)
    && !/\/(node_modules|vendor|dist|build)\//i.test("/"+path)
    && path.split("/").length <= 4
  ).slice(0,6);
  const contents = await Promise.all(chosen.map(async path => {
    try {
      const data = await github(slug + "/contents/" + path.split("/").map(encodeURIComponent).join("/"));
      if(data.encoding !== "base64" || data.size > 30000) return null;
      return [path,Buffer.from(data.content,"base64").toString("utf8")];
    } catch {return null;}
  }));
  return Object.fromEntries(contents.filter(Boolean));
}

async function observedChecks(slug, sha) {
  try {
    const result = await github(slug + "/commits/" + sha + "/check-runs", "?per_page=50");
    const checks = (result.check_runs || []).slice(0, 50).map(item => ({
      name: item.name, status: item.status, conclusion: item.conclusion, url: item.html_url,
    }));
    if (!checks.length) {
      try {
        const status = await github(slug + "/commits/" + sha + "/status");
        const statuses=(status.statuses||[]).slice(0,50).map(item=>({
          name:item.context||"Legacy CI status",status:item.state==="pending"?"in_progress":"completed",
          conclusion:item.state==="success"?"success":item.state==="failure"||item.state==="error"?"failure":null,
          url:item.target_url||null
        }));
        if(statuses.length){
          const state= status.state==="success"?"checks_passed":
            status.state==="failure"||status.state==="error"?"failing_checks_observed":
            status.state==="pending"?"pending":"unknown";
          return {state,checks:statuses,
            note:"Observed legacy GitHub commit statuses; no tests were executed by Patch Docket."};
        }
      } catch { /* status endpoint may be rate-limited or unavailable */ }
    }
    const state = !checks.length ? "no_checks_reported" :
      checks.some(item => ["failure", "timed_out", "cancelled", "action_required"].includes(item.conclusion)) ? "failing_checks_observed" :
      checks.some(item => item.status !== "completed") ? "pending" :
      checks.every(item => ["success", "neutral", "skipped"].includes(item.conclusion)) ? "checks_passed" : "unknown";
    return { state, checks, note: "Observed GitHub checks; application code was not executed here." };
  } catch {
    return { state: "unavailable", checks: [],
      note: "GitHub check evidence unavailable, possibly due to rate limits." };
  }
}


function commitFeatures(files) {
  if (!files.length || files.length > 300) return null;
  const paths = files.map(f => f.filename).filter(Boolean);
  if (paths.length !== files.length) return null;
  // The GitHub API sometimes omits patches for large, binary or truncated
  // commits. Abstain from ML scoring when a required hunk count is missing.
  if (files.some(f => f.patch == null && ((f.additions || 0) + (f.deletions || 0)) > 0)) return null;
  const ext = path => {
    const name = path.split("/").pop() || "";
    if (name.startsWith(".") && name.indexOf(".", 1) === -1) return name.toLowerCase();
    return name.includes(".") ? "." + name.split(".").pop().toLowerCase() : "[no-extension]";
  };
  const testFile = path => /(^|\/)(tests?|__tests__)(\/|$)/i.test(path) ||
    /(^|\/)test_[^/]+|(?:_test\.py|_test\.go|\.test\.js|\.spec\.js|\.test\.ts|\.spec\.ts)$/i.test(path);
  const additions = files.reduce((sum, f) => sum + (f.additions || 0), 0);
  const deletions = files.reduce((sum, f) => sum + (f.deletions || 0), 0);
  const hunks = files.reduce((sum, f) =>
    sum + ((f.patch || "").match(/^@@@? /gm) || []).length, 0);
  return {
    nfiles: paths.length, la: additions, ld: deletions, hunks,
    ndirs: new Set(paths.map(path => path.includes("/") ? path.split("/").slice(0,-1).join("/") : ".")).size,
    nexts: new Set(paths.map(ext)).size,
    test_ratio: paths.filter(testFile).length / paths.length,
  };
}
function observedModelRisk(files) {
  const features = commitFeatures(files);
  if (!features) return {
    status: "abstained", reason: "GitHub commit diff incomplete or truncated; cannot compute all model features."
  };
  try {
    return {status:"scored", ...portableScore(model, features)};
  } catch (error) {
    return {status:"abstained", reason: String(error.message)};
  }
}

export default async function handler(req,res) {
  res.setHeader("Cache-Control","no-store");
  if (req.method !== "POST") return res.status(405).json({detail:"Use POST"});
  try {
    const { repository_url, recent_commits = 5 } = req.body || {};
    const [owner,repo] = repositorySlug(repository_url);
    const slug = encodeURIComponent(owner) + "/" + encodeURIComponent(repo);
    const info = await github(slug);
    if (info.private) return res.status(403).json({detail:"Private repositories are not supported"});
    const max = Number(recent_commits);
    if (![5,10].includes(max)) return res.status(400).json({detail:"Select last 5 or 10 commits. Full history requires a background job."});
    const latest = await github(slug + "/commits", "?per_page=" + max);
    const tree = await github(slug + "/git/trees/" + encodeURIComponent(info.default_branch), "?recursive=1");
    const tracked = (tree.tree || []).filter(x => x.type === "blob" && typeof x.path === "string").map(x=>x.path);
    const truncated = Boolean(tree.truncated) || tracked.length > 3000;
    const trackedPaths = tracked.slice(0, 3000);
    const [relationGraph,manifestBodies] = await Promise.all([sourceGraph(slug, trackedPaths),readManifestBodies(slug,trackedPaths)]);
    const architectureV2 = architectureModel(trackedPaths, relationGraph.edges, manifestBodies,relationGraph.routes);
    const commits = [];
    // Bound concurrency to avoid a single large sequential serverless request.
    const commitBatches = [];
    for(let offset=0;offset<latest.length;offset+=3) commitBatches.push(latest.slice(offset,offset+3));
    for(const batch of commitBatches){
      const batchResults = await Promise.all(batch.map(async recent => {
      const sha = recent.sha;
      if (!/^[a-f0-9]{40}$/.test(sha)) return null;
      const [detail,checks] = await Promise.all([
        github(slug + "/commits/" + sha),
        observedChecks(slug,sha)
      ]);
      const files = detail.files || [], stats = detail.stats || {};
      return {
        sha,short_sha:sha.slice(0,7),
        message:(recent.commit?.message || "").split("\n")[0].slice(0,180),
        date:recent.commit?.author?.date || null,
        url:"https://github.com/" + owner + "/" + repo + "/commit/" + sha,
        stats:{additions:stats.additions || 0,deletions:stats.deletions || 0,files_changed:files.length},
        review:priority(files,stats),
        model_risk: observedModelRisk(files),
        ci_status: checks.state,
        checks,
      };
      }));
      commits.push(...batchResults.filter(Boolean));
    }
    const observed = commits.map(c=>c.checks.state);
    const ci_summary = {
      failed: observed.filter(x=>x==="failing_checks_observed").length,
      passed: observed.filter(x=>x==="checks_passed").length,
      pending: observed.filter(x=>x==="pending").length,
      unverified: observed.filter(x=>!["failing_checks_observed","checks_passed","pending"].includes(x)).length,
      checked_commits: commits.length,
      verdict: observed.some(x=>x==="failing_checks_observed")?
        "upstream_ci_failures_observed":"not_verified",
      explanation: observed.some(x=>x==="failing_checks_observed")?
        "At least one sampled commit has reported failing GitHub checks or statuses. Investigate the linked jobs.":
        "No sampled CI failures were reported. This does not prove builds or runtime behavior are correct."
    };
    return res.status(200).json({
      repository:{full_name:owner+"/"+repo,description:info.description || "",name:repo,
        url:"https://github.com/"+owner+"/"+repo,stars:info.stargazers_count || 0,
        default_branch:info.default_branch,archived:Boolean(info.archived)},
      architecture:{...architecture(trackedPaths,truncated),source_relationships:relationGraph, system:architectureV2},commits,
      assessment:{result:ci_summary.verdict,message:ci_summary.explanation,ci_summary},
      limits:["Selected commits sampled; available checks queried for every selected commit",
        "Source imports are a bounded sample, not complete runtime architecture",
        "GitHub checks are observed evidence. Optional experimental model scores use historical weak labels, not runtime-failure predictions"],
    });
  } catch (error) {
    return res.status(error.status || 400).json({detail:error.message || "GitHub analysis failed"});
  }
}

export { priority, commitFeatures };
