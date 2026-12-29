#!/usr/bin/env node
// Patch Docket npm entrypoint: zero third-party runtime dependencies.
// Uses Git's own metadata for local snapshots. Detailed AST analysis remains
// available through the separately installed Python engine.
import { spawnSync } from "node:child_process";
import { pathToFileURL } from "node:url";

export function parseArgs(argv) {
  if (!argv.length) return { mode: "scan", ml: false };
  if (argv[0] === "scan" && argv.slice(1).every(a => a === "--ml")) return { mode: "scan", ml: argv.includes("--ml") };
  if (argv[0] === "architecture") return { mode: "architecture" };
  if (argv[0] === "feedback") return { mode: "feedback", arguments: argv.slice(1) };
  if (["--help", "-h", "help"].includes(argv[0])) return { mode: "help" };
  if (["--version", "-v"].includes(argv[0])) return { mode: "version" };
  if (argv.length === 1 && /^(https:\/\/github\.com\/|[a-zA-Z0-9_.-]+\/)/.test(argv[0]))
    return { mode: "public", repository: argv[0] };
  return { mode: "invalid" };
}

export function parseGithubRepo(value) {
  let raw = value.trim();
  if (raw.startsWith("https://")) {
    const url = new URL(raw);
    if (url.hostname !== "github.com" || url.username || url.password ||
        url.search || url.hash) throw new Error("Only public github.com repository URLs are accepted");
    raw = url.pathname.replace(/^\/|\/$/g, "");
  }
  const parts = raw.split("/");
  if (parts.length !== 2 || parts.some(p => !/^[a-zA-Z0-9_.-]+$/.test(p) || p === "." || p === ".."))
    throw new Error("Enter an owner/repository or https://github.com/owner/repository");
  return { owner: parts[0], repo: parts[1].replace(/\.git$/, "") };
}

function git(...args) {
  const run = spawnSync("git", args, { encoding: "utf8", maxBuffer: 5_000_000,
                                     windowsHide: true, timeout: 20000 });
  if (run.error || run.status !== 0) throw new Error("Git unavailable or this directory is not a Git repository");
  return run.stdout;
}

export function parseNumstat(raw) {
  return raw.split(/\r?\n/).filter(Boolean).map(line => {
    const [added, deleted, ...path] = line.split("\t");
    return { path: path.join("\t"), additions: /^\d+$/.test(added) ? Number(added) : null,
             deletions: /^\d+$/.test(deleted) ? Number(deleted) : null };
  }).filter(x => x.path);
}

export function localSnapshot() {
  const root = git("rev-parse", "--show-toplevel").trim();
  const changes = parseNumstat(git("diff", "--cached", "--numstat", "--no-ext-diff",
                                    "--no-textconv", "--no-color"));
  return { root, stagedFiles: changes.length, changes };
}

async function api(path, params) {
  const url = new URL("https://api.github.com/" + path);
  if (params) for (const [key, value] of Object.entries(params)) url.searchParams.set(key, String(value));
  const controller = new AbortController();
  const deadline = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch(url, { headers: { "Accept": "application/vnd.github+json",
      "User-Agent": "patch-docket-cli" }, signal: controller.signal, redirect: "error" });
    if (!response.ok) throw new Error("GitHub API status " + response.status + " (public API limits may apply)");
    return await response.json();
  } finally { clearTimeout(deadline); }
}

// Explicitly opt-in to sending seven numerical diff features to the deployed model.
// No source code, repository URL, path, patch, token or Git identity is transmitted.
export function extractModelFeatures(patch, changes) {
  const text = patch.replace(/\r\n/g, "\n");
  const dirs = new Set(changes.map(x => x.path.includes("/") ? x.path.slice(0, x.path.lastIndexOf("/")) : "."));
  const exts = new Set(changes.map(x => x.path.split("/").pop().split(".").pop().toLowerCase()));
  const count = changes.length;
  const testFiles = changes.filter(x => /(^|\/)(tests?|__tests__)(\/|$)|(?:^|[._-])test(?:[._-]|$)|\.spec\./i.test(x.path)).length;
  return {
    nfiles: count,
    la: changes.reduce((n, x) => n + (x.additions || 0), 0),
    ld: changes.reduce((n, x) => n + (x.deletions || 0), 0),
    hunks: (text.match(/^@@ /gm) || []).length,
    ndirs: dirs.size,
    nexts: exts.size,
    test_ratio: count ? testFiles / count : 0,
  };
}
async function remoteRiskScore(features) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch("https://patch-docket.vercel.app/api/model/score", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ features }),
      signal: controller.signal,
      redirect: "error",
    });
    if (!response.ok) throw new Error("Model endpoint HTTP " + response.status);
    return await response.json();
  } finally { clearTimeout(timeout); }
}

export async function main(argv = process.argv.slice(2)) {
  const parsed = parseArgs(argv);
  if (parsed.mode === "help") {
    console.log("Patch Docket — concise repository intelligence");
    console.log("  patch-docket scan                     Inspect staged Git changes (Python engine if installed)"); console.log("  patch-docket scan --ml                Opt-in remote SZZ research score; sends 7 numeric features only");
    console.log("  patch-docket architecture             Full tracked source graph (Python engine required)");
    console.log("  patch-docket feedback add --finding ID --verdict correct|false_positive|unresolved");
    console.log("  patch-docket feedback summary          Local label counts and dataset fingerprint");
    console.log("  patch-docket owner/repository         Inspect a public GitHub project");
    console.log("  patch-docket --help                   Show commands");
    console.log("  Source-level Python/JS/TS/C++ impact: install the Python engine for full output.");
    return 0;
  }
  if (parsed.mode === "version") { console.log("0.6.2"); return 0; }
  if (parsed.mode === "invalid") throw new Error("Run npx patch-docket-cli --help");
  if (parsed.mode === "feedback") {
    const inputs = parsed.arguments;
    if(!["add", "summary"].includes(inputs[0]) || inputs.some(x => x.length > 300))
      throw Error("Use patch-docket feedback add --finding ID --verdict correct|false_positive|unresolved, or feedback summary");
    const allowed = new Set(["--finding","--verdict","--sha","--note"]);
    if(inputs[0] === "add" && inputs.slice(1).some((item,index,arr)=>index%2===0 && !allowed.has(item)))
      throw Error("Invalid feedback option");
    const run = spawnSync("python", ["-m", "patch_docket", "feedback", "--repo", ".", ...inputs],
      { encoding:"utf8",windowsHide:true,timeout:20000,maxBuffer:100000 });
    if(run.status !== 0) throw Error("Feedback requires the locally installed Python engine. " + (run.stderr||""));
    process.stdout.write(run.stdout);
    return 0;
  }
  if (parsed.mode === "architecture") {
    const args = ["-m", "patch_docket", "architecture", "--repo", ".", "--format", "mermaid"];
    const run = spawnSync("python", args, { encoding: "utf8", windowsHide: true,
      timeout: 90000, maxBuffer: 8_000_000 });
    if (run.status !== 0) throw Error("Full architecture requires the Python engine. Install it with pip install patch-docket[languages]");
    process.stdout.write(run.stdout);
    return 0;
  }
  if (parsed.mode === "scan") {
    const result = localSnapshot();
    // Keep the normal CLI concise. Full source analysis stays available via
    // python -m patch_docket scan --format text.
    console.log("Patch Docket — staged change overview");
    console.log("Repository:", result.root);
    console.log("Staged files:", result.stagedFiles);
    for (const file of result.changes.slice(0, 15))
      console.log(" ", file.path, "| +" + (file.additions ?? "?"), "−" + (file.deletions ?? "?"));
    if (result.changes.length > 15)
      console.log(" ...", result.changes.length - 15, "more files");
    console.log("For full symbol-level analysis: python -m patch_docket scan --format text");
    if (parsed.ml) {
      if (!result.stagedFiles) {
        console.log("ML score skipped: no staged changes.");
      } else if (result.changes.some(x => x.additions === null || x.deletions === null)) {
        console.log("ML score abstained: binary diff features are incomplete.");
      } else {
        const patch = git("diff", "--cached", "--no-ext-diff", "--no-textconv", "--no-color", "--unified=0");
        const features = extractModelFeatures(patch, result.changes);
        console.log("Remote ML: sending only 7 numerical Git diff features (no source or paths).");
        try {
          const score = await remoteRiskScore(features);
          console.log("Experimental SZZ model:", JSON.stringify(score));
          console.log("Not a calibrated defect probability or CI failure prediction.");
        } catch (error) {
          console.log("Remote ML unavailable:", error.message, "— local scan remains valid.");
        }
      }
    }
    return 0;
  }
  const { owner, repo } = parseGithubRepo(parsed.repository);
  const info = await api("repos/" + owner + "/" + repo);
  if (info.private) throw new Error("Private repositories are not supported");
  const commits = await api("repos/" + owner + "/" + repo + "/commits", { per_page: 5 });
  console.log("Patch Docket — public repository snapshot");
  console.log("Project:", info.full_name, "|", info.description || "");
  console.log("Language:", info.language || "Unknown", "| Stars:", info.stargazers_count || 0);
  console.log("Recent commits (not runtime-validated):");
  for (const item of commits) {
    console.log(" ", item.sha.slice(0, 7), "|", item.commit.message.split("\n")[0].slice(0, 110));
  }
  console.log("Readiness: NOT VERIFIED. No tests, builds or security scans were executed.");
  return 0;
}

if (import.meta.url === pathToFileURL(process.argv[1] || "").href) {
  main().catch(error => { console.error("patch-docket:", error.message); process.exitCode = 1; });
}
