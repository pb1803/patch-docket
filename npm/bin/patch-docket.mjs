#!/usr/bin/env node
// Patch Docket npm entrypoint: zero third-party runtime dependencies.
// Uses Git's own metadata for local snapshots. Detailed AST analysis remains
// available through the separately installed Python engine.
import { spawnSync } from "node:child_process";
import { pathToFileURL } from "node:url";

export function parseArgs(argv) {
  if (!argv.length || argv[0] === "scan") return { mode: "scan" };
  if (argv[0] === "architecture") return { mode: "architecture" };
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

export async function main(argv = process.argv.slice(2)) {
  const parsed = parseArgs(argv);
  if (parsed.mode === "help") {
    console.log("Patch Docket — concise repository intelligence");
    console.log("  patch-docket scan                     Inspect staged Git changes (Python engine if installed)");
    console.log("  patch-docket architecture             Full tracked source graph (Python engine required)");
    console.log("  patch-docket owner/repository         Inspect a public GitHub project");
    console.log("  patch-docket --help                   Show commands");
    console.log("  Source-level Python/JS/TS/C++ impact: install the Python engine for full output.");
    return 0;
  }
  if (parsed.mode === "version") { console.log("0.6.0"); return 0; }
  if (parsed.mode === "invalid") throw new Error("Run npx patch-docket-cli --help");
  if (parsed.mode === "architecture") {
    const args = ["-m", "patch_docket", "architecture", "--repo", ".", "--format", "mermaid"];
    const run = spawnSync("python", args, { encoding: "utf8", windowsHide: true,
      timeout: 90000, maxBuffer: 8_000_000 });
    if (run.status !== 0) throw Error("Full architecture requires the Python engine. Install it with pip install patch-docket[languages]");
    process.stdout.write(run.stdout);
    return 0;
  }
  if (parsed.mode === "scan") {
    // When the real Python source engine is installed in the active venv,
    // use its richer report; otherwise remain a dependency-free Git tool.
    const engine = spawnSync("python", ["-m", "patch_docket", "scan", "--repo", ".", "--format", "text"],
      { encoding: "utf8", windowsHide: true, timeout: 60000, maxBuffer: 8_000_000 });
    if (engine.status === 0 && engine.stdout) {
      process.stdout.write(engine.stdout);
      return 0;
    }
    const result = localSnapshot();
    console.log("Patch Docket — staged Git overview");
    console.log("Repository:", result.root);
    console.log("Staged files:", result.stagedFiles);
    for (const file of result.changes.slice(0, 30)) {
      console.log(" ", file.path, "| +" + (file.additions ?? "?"),
                  "−" + (file.deletions ?? "?"));
    }
    console.log("Detailed symbol graph requires the Python analyzer; this command reads Git metadata only.");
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
