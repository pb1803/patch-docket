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
  const response = await fetch(url, {
    redirect: "error", signal: AbortSignal.timeout(9500),
    headers: { "Accept": "application/vnd.github+json", "User-Agent": "patch-docket-explorer" },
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
export default async function handler(req,res) {
  res.setHeader("Cache-Control","no-store");
  if (req.method !== "POST") return res.status(405).json({detail:"Use POST"});
  try {
    const { repository_url, recent_commits = 5 } = req.body || {};
    const [owner,repo] = repositorySlug(repository_url);
    const slug = encodeURIComponent(owner) + "/" + encodeURIComponent(repo);
    const info = await github(slug);
    if (info.private) return res.status(403).json({detail:"Private repositories are not supported"});
    const max = Math.min(Math.max(Number(recent_commits) || 5, 1), 6);
    const latest = await github(slug + "/commits", "?per_page=" + max);
    const tree = await github(slug + "/git/trees/" + encodeURIComponent(info.default_branch), "?recursive=1");
    const tracked = (tree.tree || []).filter(x => x.type === "blob" && typeof x.path === "string").map(x=>x.path);
    const truncated = Boolean(tree.truncated) || tracked.length > 3000;
    const commits = [];
    for (const recent of latest) {
      const sha = recent.sha;
      if (!/^[a-f0-9]{40}$/.test(sha)) continue;
      const detail = await github(slug + "/commits/" + sha);
      const files = detail.files || [], stats = detail.stats || {};
      commits.push({
        sha,short_sha:sha.slice(0,7),
        message:(recent.commit?.message || "").split("\n")[0].slice(0,180),
        date:recent.commit?.author?.date || null,
        url:"https://github.com/" + owner + "/" + repo + "/commit/" + sha,
        stats:{additions:stats.additions || 0,deletions:stats.deletions || 0,files_changed:files.length},
        review:priority(files,stats),
        ci_status:"not_checked",
      });
    }
    return res.status(200).json({
      repository:{full_name:owner+"/"+repo,description:info.description || "",name:repo,
        url:"https://github.com/"+owner+"/"+repo,stars:info.stargazers_count || 0,
        default_branch:info.default_branch,archived:Boolean(info.archived)},
      architecture:architecture(tracked.slice(0,3000),truncated),commits,
      assessment:{result:"not_verified",message:"Repository metadata only. Tests/builds/security not verified."},
      limits:["Latest commits sampled","Architecture inferred from filenames",
        "No test execution or model-based failure prediction"],
    });
  } catch (error) {
    return res.status(error.status || 400).json({detail:error.message || "GitHub analysis failed"});
  }
}
