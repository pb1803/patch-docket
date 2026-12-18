"""Create an unbiased-within-stratum public-code reference review queue.

Never labels the generated records. Two independent human reviewers must
annotate actual target resolution and identify observed downstream failures
separately before performance estimates are allowed.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from patch_docket.gitio import git, snapshot
from patch_docket.python_graph import build_graph, parse


def generate(repo: Path, slug: str, seed: int = 17,
             per_stratum: int = 20) -> list[dict]:
    if not 1 <= per_stratum <= 200:
        raise ValueError("per_stratum must be from 1 to 200")
    snap = snapshot(repo)
    if snap.changes:
        raise ValueError("Review source must be a clean Git index")
    sha = git(snap.root, "rev-parse", "HEAD").decode().strip()
    modules = {p: parse(p, code) for p, code in snap.sources_after.items()}
    edges = build_graph(modules, "index")
    by_site: dict[tuple[str, str, int], set[str]] = {}
    for edge in edges:
        if edge.kind == "calls":
            by_site.setdefault((edge.source.split("::", 1)[0],
                                edge.source, edge.line), set()).add(edge.target)
    positives, unresolved = [], []
    for path, module in sorted(modules.items()):
        if module.error:
            continue
        for ref in module.references:
            if ref.kind != "calls":
                continue
            owner = path + "::" + ref.owner
            resolved = sorted(by_site.get((path, owner, ref.line), set()))
            value = {
                "repository": slug,
                "sha": sha,
                "source_file": path,
                "caller": owner,
                "line": ref.line,
                "expression": ref.expr,
                "predicted_targets": resolved,
                "sample_stratum": "has_static_edge" if resolved else "no_static_edge",
                "reviewer_a_label": None,
                "reviewer_b_label": None,
                "observed_runtime_failure": None,
                "review_status": "needs_independent_review",
                "scope": "source-call-resolution-not-observed-runtime-breakage",
            }
            (positives if resolved else unresolved).append(value)
    rng = random.Random(seed)
    rng.shuffle(positives)
    rng.shuffle(unresolved)
    # Deduplicate identical call sites, then explicitly sample two strata.
    selected = []
    for pool in (positives, unresolved):
        unique = set()
        for item in pool:
            identity = (item["source_file"], item["caller"], item["line"],
                        item["expression"])
            if identity in unique:
                continue
            unique.add(identity)
            selected.append(item)
            if len([r for r in selected if r["sample_stratum"] == item["sample_stratum"]]) >= per_stratum:
                break
    return selected


def review_summary(records: list[dict]) -> dict:
    """Do not derive graph accuracy from annotation-less input."""
    statuses = {"pending": 0, "agreement": 0, "disagreement": 0}
    finalized = []
    allowed = {"correct_target", "incorrect_target", "incomplete_targets", "unresolvable"}
    for record in records:
        a, b = record.get("reviewer_a_label"), record.get("reviewer_b_label")
        if a is None or b is None:
            statuses["pending"] += 1
            continue
        if a not in allowed or b not in allowed:
            raise ValueError("Review label is outside documented annotation vocabulary")
        if a != b:
            statuses["disagreement"] += 1
            continue
        statuses["agreement"] += 1
        finalized.append(record)
    if statuses["pending"] or statuses["disagreement"]:
        score = None
    else:
        score = sum(
            rec["reviewer_a_label"] == "correct_target" for rec in finalized
        ) / len(finalized) if finalized else None
    return {
        "total": len(records), **statuses,
        "fully_adjudicated": statuses["pending"] == 0 and statuses["disagreement"] == 0,
        "fully_reviewed_fraction_correct": score,
        "caveat": (
            "Even fully reviewed, this stratified call-expression sample is not "
            "global precision/recall or observed change-impact detection. "
            "Report sampling denominators and independent reviewer agreement."
        ),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, action="append", required=True)
    parser.add_argument("--slug", action="append", required=True)
    parser.add_argument("--per-stratum", type=int, default=20)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if len(args.repo) != len(args.slug):
        raise ValueError("Exactly one --slug required per --repo")
    records = []
    for path, slug in zip(args.repo, args.slug):
        records.extend(generate(path, slug, args.seed, args.per_stratum))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as target:
        for record in records:
            target.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps({
        "output": str(args.output),
        "review_queue_summary": review_summary(records),
        "note": "Unlabeled public-source review candidates. No accuracy inferred."
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
