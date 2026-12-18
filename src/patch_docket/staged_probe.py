"""Index-only synthetic compatibility probes on pinned public repository clones.

Never changes the worktree, never executes imported code or actual tests.
The caller outcomes are AST diagnostics, NOT runtime failure confirmations.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from patch_docket.gitio import git, root
from patch_docket.impact import analyze


def _run(repo: Path, *args: str, data: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args], input=data, capture_output=True,
        check=False, timeout=30
    )


def probe(path: Path, spec: dict) -> dict:
    repo = root(path)
    sha = git(repo, "rev-parse", "HEAD").decode().strip()
    if sha != spec["revision"]:
        raise ValueError(f"{spec['slug']}: wrong revision: {sha}")
    # No repository metadata or user edits should be altered in a real
    # project. This tool only operates on explicitly supplied clean clones.
    if _run(repo, "diff", "--cached", "--quiet").returncode != 0:
        raise ValueError("Index must be completely clean before synthetic probe")
    if _run(repo, "diff", "--quiet", "--", spec["path"]).returncode != 0:
        raise ValueError("Target worktree file must be unmodified")
    record = git(repo, "ls-files", "--stage", "--", spec["path"]).strip()
    if not record:
        raise ValueError(f"Untracked file: {spec['path']}")
    metadata, tracked_path = record.split(b"\t", 1)
    mode, original_oid, stage = metadata.split()
    if tracked_path.decode("utf-8") != spec["path"] or stage != b"0":
        raise ValueError("Unmerged or unexpected index record")
    original = git(repo, "show", ":" + spec["path"]).decode("utf-8")
    if original.count(spec["old"]) != 1:
        raise ValueError("Probe declaration is not unique at pinned SHA")
    anchor_line = original[:original.index(spec["old"])].count("\n") + 1
    added_lines = (spec["replacement"].count("\n") - spec["old"].count("\n"))
    updated = original.replace(spec["old"], spec["replacement"], 1)
    saved = _run(repo, "hash-object", "-w", "--stdin", data=updated.encode("utf-8"))
    if saved.returncode:
        raise RuntimeError(saved.stderr.decode("utf-8", "replace"))
    new_oid = saved.stdout.strip().decode("ascii")

    try:
        change = _run(repo, "update-index", "--cacheinfo", mode.decode(), new_oid,
                      spec["path"])
        if change.returncode:
            raise RuntimeError(change.stderr.decode("utf-8", "replace"))
        result = analyze(repo, max_hops=5, include_graph=False)
        mismatches = result["possible_call_mismatches"]
        found = {(m["caller"], m["line"], m["target"]) for m in mismatches}
        selected = []
        for expected in spec["expected_callers"]:
            # Catalog records original HEAD line positions. A multiline
            # staged signature edit shifts callers later in that *same file*.
            # Index diagnostics correctly refer to the revised source line.
            index_line = expected["line"]
            if (expected["caller"].split("::", 1)[0] == spec["path"]
                    and expected["line"] > anchor_line):
                index_line += added_lines
            selected.append({
                "caller": expected["caller"],
                "line_at_head": expected["line"],
                "line_in_staged_index": index_line,
                "target": spec["target"],
                "found": (expected["caller"], index_line, spec["target"]) in found,
            })
        return {
            "repository": spec["slug"], "source_sha": sha, "change_kind": "index_only",
            "modified_declaration": spec["target"],
            "expected_callsite_checks": selected,
            "found_selected_callsite_checks": sum(e["found"] for e in selected),
            "selected_callsite_count": len(selected),
            "reported_mismatch_count": len(mismatches),
            "reported_mismatch_sites": [
                {"caller": m["caller"], "line": m["line"],
                 "target": m["target"], "issue": m["issue"]}
                for m in mismatches
            ],
            "report_summary": result["summary"],
            "warnings": result["warnings"],
            "interpretation": (
                "Synthetic API-signature edit with static argument checks only. "
                "No public bug was caused, run, or observed."
            ),
        }
    finally:
        restore = _run(repo, "update-index", "--cacheinfo", mode.decode(),
                       original_oid.decode(), spec["path"])
        if restore.returncode:
            raise RuntimeError(f"Unable to restore Git index: {restore.stderr!r}")


def evaluate(probes: list[dict], repos: list[Path]) -> dict:
    if len(probes) != len(repos):
        raise ValueError("One public repo checkout required per probe")
    results = [probe(repo, spec) for repo, spec in zip(repos, probes)]
    total = sum(r["selected_callsite_count"] for r in results)
    found = sum(r["found_selected_callsite_checks"] for r in results)
    return {
        "type": "synthetic_index_only_change_propagation",
        "checked": total, "found": found, "missed": total - found,
        "selected_callsite_hit_rate": found / total if total else None,
        "limitations": (
            "Selected public-source call sites, not general-purpose change "
            "impact precision/recall, live failures, or measured bug risk."
        ),
        "repositories": results,
    }


def main(argv=None) -> int:
    cli = argparse.ArgumentParser()
    cli.add_argument("--manifest", type=Path, required=True)
    cli.add_argument("--repo", action="append", type=Path, required=True)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--strict", action="store_true")
    args = cli.parse_args(argv)
    data = json.loads(args.manifest.read_text(encoding="utf-8"))
    result = evaluate(data["probes"], args.repo)
    text = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return int(args.strict and result["missed"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
