"""Safe Git-index/HEAD readers. No hooks, checkouts, or repository code execution."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess

SOURCE_LIMIT = 2_000_000
FILE_LIMIT = 2_500


class GitReadError(RuntimeError):
    pass


def git(repo: Path, *args: str, allow_failure: bool = False) -> bytes:
    try:
        process = subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, timeout=45, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GitReadError(f"Git read failed: {exc}") from exc
    if process.returncode:
        if allow_failure:
            return b""
        raise GitReadError(process.stderr.decode("utf-8", "replace").strip() or
                           f"git {args[0]} failed")
    return process.stdout


def root(path: str | Path) -> Path:
    """Resolve an actual Git worktree containing *path*, not an unrelated one.

    Git can report a different worktree when GIT_DIR/GIT_WORK_TREE are set in
    the parent process. Merely running 'git rev-parse --show-toplevel' is
    therefore insufficient to validate the requested directory.
    """
    folder = Path(path).expanduser().resolve()
    if not folder.is_dir():
        raise GitReadError(f"Not an existing directory: {folder}")
    output = git(folder, "rev-parse", "--show-toplevel").decode(
        "utf-8", "surrogateescape"
    ).strip()
    if not output:
        raise GitReadError(f"Git did not return a worktree root for: {folder}")
    worktree = Path(output).resolve()
    if folder != worktree and worktree not in folder.parents:
        raise GitReadError(
            f"Requested path {folder} is outside the detected Git worktree {worktree}. "
            "Check GIT_DIR and GIT_WORK_TREE environment variables."
        )
    if not (worktree / ".git").exists():
        raise GitReadError(
            f"Detected worktree {worktree} has no .git directory or gitdir file. "
            "Check the Git environment variables and repository path."
        )
    is_worktree = git(folder, "rev-parse", "--is-inside-work-tree").strip()
    if is_worktree != b"true":
        raise GitReadError(f"Not inside a Git worktree: {folder}")
    return worktree


def _decode(raw: bytes) -> str:
    return raw.decode("utf-8", "surrogateescape")


@dataclass
class Snapshot:
    root: Path
    base_oids: dict[str, str]
    staged_oids: dict[str, str]
    changes: list[dict]
    sources_before: dict[str, str]
    sources_after: dict[str, str]
    skipped: list[dict]


def _index(repo: Path) -> dict[str, str]:
    result = {}
    for record in git(repo, "ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        meta, filename = record.split(b"\t", 1)
        mode, oid, stage = meta.split()
        if stage != b"0":
            raise GitReadError("Unmerged index; resolve conflicts before scanning.")
        if mode in (b"100644", b"100755"):
            result[_decode(filename)] = oid.decode("ascii")
    return result


def _base(repo: Path) -> dict[str, str]:
    if not git(repo, "rev-parse", "--verify", "HEAD", allow_failure=True):
        return {}
    result = {}
    for record in git(repo, "ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if not record:
            continue
        meta, filename = record.split(b"\t", 1)
        mode, obj_type, oid = meta.split()
        if obj_type == b"blob" and mode in (b"100644", b"100755"):
            result[_decode(filename)] = oid.decode("ascii")
    return result


def _changes(repo: Path) -> list[dict]:
    values = git(repo, "diff", "--cached", "--name-status", "-z", "-M").split(b"\0")
    values = [item for item in values if item]
    changes = []
    idx = 0
    while idx < len(values):
        status = _decode(values[idx])
        idx += 1
        if status[:1] in ("R", "C"):
            if idx + 1 >= len(values):
                raise GitReadError("Malformed rename in git diff.")
            previous, current = _decode(values[idx]), _decode(values[idx + 1])
            idx += 2
        else:
            if idx >= len(values):
                raise GitReadError("Malformed record in git diff.")
            previous = None
            current = _decode(values[idx])
            idx += 1
        changes.append({"status": status[:1], "path": current, "previous_path": previous})
    return changes


def snapshot(path: str | Path) -> Snapshot:
    repo = root(path)
    before = _base(repo)
    after = _index(repo)
    changes = _changes(repo)
    from patch_docket.js_graph import supported as js_supported
    from patch_docket.cpp_graph import supported as cpp_supported
    paths = sorted({p for p in (set(before) | set(after)) if p.endswith(".py") or js_supported(p) or cpp_supported(p)})
    if len(paths) > FILE_LIMIT:
        raise GitReadError(
            f"{len(paths)} analyzable files exceed safety cap of {FILE_LIMIT}; "
            "use a smaller repository or split monorepo analysis."
        )
    cache: dict[str, str | None] = {}
    skipped: list[dict] = []

    def read(oid: str | None, filename: str) -> str | None:
        if oid is None:
            return None
        if oid not in cache:
            # Avoid loading oversized Git blobs into Python.
            size = git(repo, "cat-file", "-s", oid).strip()
            if int(size) > SOURCE_LIMIT:
                cache[oid] = None
            else:
                raw = git(repo, "cat-file", "blob", oid)
                try:
                    cache[oid] = raw.decode("utf-8")
                except UnicodeDecodeError:
                    cache[oid] = None
        if cache[oid] is None:
            skipped.append({"file": filename, "reason": "oversize_or_non_utf8"})
        return cache[oid]

    # Parse only the staged/index snapshot for normal graph analysis. The
    # historical graph must include all HEAD modules to follow deleted symbols.
    old_sources = {p: src for p, oid in before.items()
                   if (p.endswith(".py") or js_supported(p) or cpp_supported(p)) and (src := read(oid, p)) is not None}
    new_sources = {p: src for p, oid in after.items()
                   if (p.endswith(".py") or js_supported(p) or cpp_supported(p)) and (src := read(oid, p)) is not None}
    return Snapshot(repo, before, after, changes, old_sources, new_sources, skipped)
