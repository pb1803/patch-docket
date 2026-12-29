"""Read-only public GitHub repository discovery and recent-commit triage.

This is a metadata-based exploration product, not the local staged-code analyzer.
Only api.github.com is contacted; URL input is parsed as owner/repo and is
never used as an outbound request URL. We do not clone or execute repositories.
"""
from __future__ import annotations

from collections import Counter
from pathlib import PurePosixPath
import re
import base64
from urllib.parse import urlparse

import requests

USER_AGENT = "Patch-Docket/0.6-public-explorer"
REPO_SLUG = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
MAX_COMMITS = 10
MAX_FILES = 3000
REQUEST_TIMEOUT = (4, 10)


class PublicRepositoryError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def parse_repository(value: str) -> tuple[str, str]:
    """Allow GitHub HTTPS repo URLs or owner/repo, not arbitrary web requests."""
    raw = value.strip()
    if not raw:
        raise PublicRepositoryError("Paste a public GitHub repository URL.")
    if raw.startswith(("https://", "http://")):
        parsed = urlparse(raw)
        if (parsed.scheme != "https" or parsed.netloc.lower() not in
                {"github.com", "www.github.com"} or parsed.username or parsed.password
                or parsed.query or parsed.fragment):
            raise PublicRepositoryError("Only HTTPS github.com repository URLs are supported.")
        pieces = [p for p in parsed.path.split("/") if p]
    else:
        if "://" in raw or raw.startswith(("/", ".", "\\")):
            raise PublicRepositoryError("Use https://github.com/owner/repository.")
        pieces = raw.split("/")
    if len(pieces) != 2:
        raise PublicRepositoryError("Use a repository root URL, such as github.com/owner/repo.")
    owner, name = pieces
    name = name.removesuffix(".git")
    if (not REPO_SLUG.fullmatch(owner) or not REPO_SLUG.fullmatch(name)
            or owner in (".", "..") or name in (".", "..")):
        raise PublicRepositoryError("Invalid GitHub owner or repository name.")
    return owner, name


def _get(session, url: str, params: dict | None = None) -> dict | list:
    response = session.get(
        url, params=params, timeout=REQUEST_TIMEOUT,
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": USER_AGENT},
        allow_redirects=False,
    )
    if response.status_code == 404:
        raise PublicRepositoryError("Public repository or commit not found.", 404)
    if response.status_code in (403, 429):
        raise PublicRepositoryError(
            "GitHub's public API rate limit was reached. Try again later or use local staged analysis.",
            429,
        )
    if response.status_code != 200:
        raise PublicRepositoryError(f"GitHub returned HTTP {response.status_code}.", 502)
    data = response.json()
    if not isinstance(data, (dict, list)):
        raise PublicRepositoryError("GitHub returned unexpected metadata.", 502)
    return data


LANGUAGE_SUFFIXES = {
    ".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript",
    ".cpp": "C++", ".cc": "C++", ".h": "C++", ".hpp": "C++",
    ".go": "Go", ".rs": "Rust", ".java": "Java", ".kt": "Kotlin",
    ".cs": "C#", ".php": "PHP", ".rb": "Ruby", ".swift": "Swift",
}
TEST_MARKERS = ("/tests/", "/test/", "/__tests__/", ".test.", ".spec.", "test_", "_test.")
MANIFESTS = {
    "package.json": "Node.js packages", "pyproject.toml": "Python package",
    "requirements.txt": "Python dependencies", "cargo.toml": "Rust package",
    "go.mod": "Go modules", "pom.xml": "Maven project",
    "build.gradle": "Gradle project", "dockerfile": "Container build",
    "docker-compose.yml": "Multi-service container", "compose.yml": "Container services",
    "vercel.json": "Vercel deployment", "next.config.js": "Next.js framework",
    "next.config.mjs": "Next.js framework", "vite.config.ts": "Vite frontend",
    "vite.config.js": "Vite frontend", "manage.py": "Django entry point",
}


def is_test(path: str) -> bool:
    value = "/" + path.lower()
    return any(part in value for part in TEST_MARKERS)


def architecture(paths: list[str], truncated: bool = False) -> dict:
    """Infer visible structure from tracked filenames; do not invent runtime links."""
    grouped: dict[str, list[str]] = {}
    for name in paths:
        if not name or name.endswith("/"):
            continue
        top = name.split("/", 1)[0] if "/" in name else "(root)"
        grouped.setdefault(top, []).append(name)
    components = []
    for directory, files in sorted(grouped.items(),
                                   key=lambda item: (-len(item[1]), item[0]))[:12]:
        suffixes = Counter(
            LANGUAGE_SUFFIXES.get(PurePosixPath(f).suffix.lower(), "Other")
            for f in files
        )
        components.append({
            "name": directory,
            "file_count": len(files),
            "languages": [name for name, count in suffixes.most_common(3)
                          if name != "Other"],
            "example_paths": sorted(files)[:3],
            "kind": ("tests" if directory.lower() in ("tests", "test", "__tests__")
                     else "directory" if directory != "(root)" else "root"),
        })
    manifest_hits = sorted({
        MANIFESTS[PurePosixPath(p).name.lower()]
        for p in paths if PurePosixPath(p).name.lower() in MANIFESTS
    })
    labels = Counter(LANGUAGE_SUFFIXES[PurePosixPath(p).suffix.lower()]
                     for p in paths if PurePosixPath(p).suffix.lower() in LANGUAGE_SUFFIXES)
    return {
        "components": components,
        "technologies": manifest_hits,
        "languages": [{"name": name, "files": count} for name, count in labels.most_common(6)],
        "tracked_file_count": len(paths),
        "tree_truncated": truncated,
        "interpretation": ("Folders and manifest files provide architectural clues, "
                           "not verified service-to-service dependencies."),
    }



def component_for_path(path: str) -> str:
    parts = path.split("/")
    if len(parts) == 1:
        return "(root)"
    if parts[0] in {"apps", "packages", "services", "projects"} and len(parts) >= 3:
        return "/".join(parts[:2])
    if parts[0] == "src" and len(parts) >= 3 and parts[1] in {"api", "frontend", "backend", "client", "server"}:
        return "/".join(parts[:2])
    if parts[:2] == ["web", "api"]:
        return "web/api"
    return parts[0]


def typed_architecture(paths: list[str], imports: list[dict]) -> dict:
    """Same conservative graph contract as hosted explorer.

    Local mode has fewer source/manifest capabilities, and reports coverage.
    """
    grouped: dict[str, list[str]] = {}
    for path in paths:
        grouped.setdefault(component_for_path(path), []).append(path)
    nodes, edges = [], []
    for folder, files in sorted(grouped.items(), key=lambda x: -len(x[1]))[:45]:
        role = ("frontend" if "web" in folder or "frontend" in folder else
                "api" if "api" in folder or "backend" in folder else
                "tests" if "test" in folder else "module")
        nodes.append({
            "id": "component:" + folder, "title": folder, "kind": role,
            "description": "Tracked component, role inferred from path",
            "file_count": len(files), "confidence": "observed",
            "layer": "component",
            "evidence": [{"path": files[0], "line": 1, "method": "tracked_path"}],
        })
    for path in paths:
        name = PurePosixPath(path).name.lower()
        if name not in MANIFESTS:
            continue
        kind = "infrastructure" if name in {"compose.yml", "docker-compose.yml", "vercel.json"} else "package"
        nodes.append({
            "id": "manifest:" + path, "title": name, "kind": kind,
            "description": MANIFESTS[name], "file_count": 1,
            "confidence": "observed", "layer": "manifest",
            "evidence": [{"path": path, "line": 1, "method": "tracked_path"}],
        })
        edges.append({
            "id": "contains:" + path, "from": "component:" + component_for_path(path),
            "to": "manifest:" + path, "kind": "contains_manifest",
            "confidence": "observed",
            "evidence": [{"path": path, "line": 1, "method": "tracked_path"}],
        })
    for item in imports:
        left, right = component_for_path(item["from"]), component_for_path(item["to"])
        if left == right:
            continue
        edges.append({
            "id": "import:" + item["from"] + ":" + item["to"],
            "from": "component:" + left, "to": "component:" + right,
            "kind": "static_import", "confidence": "observed",
            "evidence": [{"path": item["from"], "line": item.get("evidence_line", 1),
                          "method": "static_import"}],
        })
    nodes = list({node["id"]: node for node in nodes}.values())[:100]
    ids = {node["id"] for node in nodes}
    edges = [edge for edge in edges if edge["from"] in ids and edge["to"] in ids][:180]
    return {
        "schema_version": "2.0", "nodes": nodes, "edges": edges,
        "coverage": {
            "tracked_paths_considered": len(paths), "manifest_bodies_read": 0,
            "resolved_imports": len(imports), "total_components": len(grouped),
            "displayed_nodes": len(nodes), "displayed_edges": len(edges),
            "capped": len(grouped) > 45,
        },
        "interpretation": "Evidence-backed tracked components and imports. Not a verified runtime architecture.",
        "limitations": ["Local mode does not read remote manifest contents or detect framework routes.",
                        "Folder roles are inferred, not confirmed running services.",
                        "Imports are a bounded sample, not a verified runtime topology."],
    }


def classify_commit(files: list[dict], stats: dict) -> dict:
    """Deterministic review-priority heuristic; never an ML/failure probability."""
    additions = max(0, int(stats.get("additions") or 0))
    deletions = max(0, int(stats.get("deletions") or 0))
    size = additions + deletions
    paths = [f.get("filename", "") for f in files if isinstance(f, dict)]
    tests_touched = any(is_test(p) for p in paths)
    reasons = []
    score = 0
    if len(paths) >= 12:
        score += 2
        reasons.append("Touches at least 12 files")
    elif len(paths) >= 5:
        score += 1
        reasons.append("Touches several files")
    if size >= 1000:
        score += 2
        reasons.append("Large patch")
    elif size >= 250:
        score += 1
        reasons.append("Moderate patch")
    if not tests_touched and size >= 100:
        score += 1
        reasons.append("No test-file change detected in this patch")
    if any(p.lower().endswith((".lock", "lock.json")) for p in paths):
        reasons.append("Dependency lockfile touched")
    return {
        "level": "higher" if score >= 3 else "moderate" if score else "lower",
        "reasons": reasons,
        "test_files_touched": tests_touched,
        "basis": "Heuristic review priority from GitHub commit metadata; not a defect prediction.",
    }



SOURCE_EXTENSIONS = (".py", ".ts", ".tsx", ".js", ".jsx", ".cpp", ".hpp", ".h")
SOURCE_IMPORTS = re.compile(
    r'^\s*(?:from\s+([A-Za-z0-9_.]+)\s+import\s+|'
    r'import\s+([A-Za-z0-9_.]+)(?:\s|$)|'
    r'import\s+.+?\s+from\s+["\x27]([^"\x27]+)["\x27]|'
    r'(?:import|require)\s*\(\s*["\x27]([^"\x27]+)["\x27]\s*\)|'
    r'#\s*include\s+"([^"]+)")',
    re.MULTILINE,
)


def source_relationships(paths: list[str], api: str, session) -> dict:
    """Bounded source-evidenced imports; never claim complete architecture."""
    candidates = [p for p in paths if p.endswith(SOURCE_EXTENSIONS)
                  and not is_test(p) and p.count("/") <= 4][:8]
    selected = set(paths)
    relations, inspected = [], 0
    for path in candidates:
        try:
            result = _get(session, api + "/contents/" + path)
            if not isinstance(result, dict) or result.get("encoding") != "base64":
                continue
            blob = base64.b64decode(result.get("content", ""), validate=False)
            if len(blob) > 50_000:
                continue
            code = blob.decode("utf-8", "replace")
        except (PublicRepositoryError, OSError, ValueError):
            continue
        inspected += 1
        for match in SOURCE_IMPORTS.finditer(code):
            spec = next((name for name in match.groups() if name), "")
            targets = []
            if spec.startswith(".") or "/" in spec:
                import posixpath
                stem = posixpath.normpath(posixpath.join(posixpath.dirname(path), spec))
                targets = [stem, *[stem + ext for ext in SOURCE_EXTENSIONS],
                           stem + "/index.ts", stem + "/index.js"]
            elif path.endswith(".py"):
                stem = spec.replace(".", "/")
                targets = [stem + ".py", stem + "/__init__.py"]
            exact = next((candidate for candidate in targets if candidate in selected), None)
            if exact:
                relations.append({"from": path, "to": exact,
                                  "kind": "static_import",
                                  "evidence_line": code.count("\n", 0, match.start()) + 1})
            if len(relations) >= 60:
                break
        if len(relations) >= 60:
            break
    return {"edges": relations, "sources_inspected": inspected,
            "eligible_sources_sampled": len(candidates),
            "scope": "Bounded directly observed source import strings; not full runtime architecture."}


def github_checks(api: str, sha: str, session) -> dict:
    """Observed GitHub check runs, distinct from inferred risk."""
    try:
        runs = _get(session, api + "/commits/" + sha + "/check-runs",
                    {"per_page": 50})
        if not isinstance(runs, dict):
            return {"state": "unknown", "checks": [], "note": "Check data unavailable"}
        checks = []
        for item in runs.get("check_runs", [])[:50]:
            status, conclusion = item.get("status"), item.get("conclusion")
            checks.append({"name": str(item.get("name") or "")[:100],
                           "status": status, "conclusion": conclusion,
                           "url": item.get("html_url")})
        if not checks:
            state = "no_checks_reported"
        elif any(c["conclusion"] in {"failure", "timed_out", "cancelled", "action_required"}
                 for c in checks):
            state = "failing_checks_observed"
        elif any(c["status"] != "completed" for c in checks):
            state = "pending"
        elif all(c["conclusion"] in {"success", "neutral", "skipped"} for c in checks):
            state = "checks_passed"
        else:
            state = "unknown"
        return {"state": state, "checks": checks,
                "note": "Reported GitHub check runs; not independently executed tests."}
    except PublicRepositoryError:
        return {"state": "unavailable", "checks": [],
                "note": "GitHub check data unavailable, possibly due to rate limits."}


def analyze_public(value: str, *, session=None, max_commits: int = MAX_COMMITS,
                   deep: bool = False) -> dict:
    owner, name = parse_repository(value)
    max_commits = max(1, min(int(max_commits), MAX_COMMITS))
    client = session or requests.Session()
    api = f"https://api.github.com/repos/{owner}/{name}"
    info = _get(client, api)
    if not isinstance(info, dict):
        raise PublicRepositoryError("Unexpected repository metadata.", 502)
    if info.get("private"):
        raise PublicRepositoryError("Private repositories are not supported.", 403)
    branch = info.get("default_branch") or "main"
    recent = _get(client, api + "/commits", {"per_page": max_commits})
    if not isinstance(recent, list):
        raise PublicRepositoryError("Unexpected commit response.", 502)

    # GitHub's recursive tree API caps large trees; all summaries label truncation.
    tree = _get(client, api + "/git/trees/" + branch, {"recursive": 1})
    if not isinstance(tree, dict):
        raise PublicRepositoryError("Unexpected repository tree response.", 502)
    entries = tree.get("tree") or []
    if not isinstance(entries, list):
        raise PublicRepositoryError("Unexpected tree entries.", 502)
    all_blobs = [e.get("path") for e in entries if isinstance(e, dict) and
                 e.get("type") == "blob" and isinstance(e.get("path"), str)]
    truncated = bool(tree.get("truncated")) or len(all_blobs) > MAX_FILES
    paths = all_blobs[:MAX_FILES]
    graph = source_relationships(paths, api, client) if deep else {
        "edges": [], "sources_inspected": 0, "eligible_sources_sampled": 0,
        "scope": "Source import inspection not requested."
    }
    commits = []
    for index, item in enumerate(recent):
        if not isinstance(item, dict):
            continue
        sha = item.get("sha")
        if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
            continue
        commit = _get(client, api + "/commits/" + sha)
        if not isinstance(commit, dict):
            continue
        patch_files = commit.get("files") or []
        if not isinstance(patch_files, list):
            patch_files = []
        if len(patch_files) > 300:
            patch_files = patch_files[:300]
        stats = commit.get("stats") or {}
        if not isinstance(stats, dict):
            stats = {}
        message = (item.get("commit") or {}).get("message", "")
        checks = (commit.get("commit") or {}).get("verification") or {}
        commits.append({
            "sha": sha, "short_sha": sha[:7],
            "message": str(message).split("\n", 1)[0][:180],
            "date": (((item.get("commit") or {}).get("author") or {}).get("date")),
            "url": f"https://github.com/{owner}/{name}/commit/{sha}",
            "stats": {"additions": stats.get("additions", 0),
                      "deletions": stats.get("deletions", 0),
                      "files_changed": len(patch_files)},
            "files": [{"path": f.get("filename"), "status": f.get("status")}
                      for f in patch_files[:15] if isinstance(f, dict)],
            "review": classify_commit(patch_files, stats),
            "commit_signature_verified": checks.get("verified") if isinstance(checks, dict) else None,
            "ci_status": "not_checked",
            "checks": github_checks(api, sha, client) if deep and index < max_commits else {
                "state": "not_checked", "checks": [], "note": "Commit checks not requested."},
        })
    return {
        "repository": {
            "owner": owner, "name": name, "full_name": owner + "/" + name,
            "url": f"https://github.com/{owner}/{name}",
            "description": info.get("description") or "",
            "default_branch": branch,
            "stars": info.get("stargazers_count", 0),
            "updated_at": info.get("pushed_at"),
            "archived": bool(info.get("archived")),
        },
        "architecture": {**architecture(paths, truncated), "source_relationships": graph,
                         "system": typed_architecture(paths, graph["edges"])},
        "commits": commits,
        "assessment": {
            "result": "not_verified",
            "message": ("Repository files and commit metadata were inspected. "
                        "Tests, builds, dependency vulnerabilities and runtime correctness "
                        "have not been verified; no go/no-go claim is made."),
        },
        "limits": [
            "Only the most recent commits are sampled; full history is not audited.",
            "Available check-run evidence was inspected for each selected commit.",
            "Architecture is inferred from tracked paths and manifests, not an execution graph.",
            "Review priority is a transparent heuristic, not a trained-model score.",
            "GitHub API availability and rate limits may restrict public inspection.",
        ],
    }
