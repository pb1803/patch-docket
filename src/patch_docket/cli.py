"""Patch Docket local CLI: AST impact evidence plus optional experimental ML score."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from patch_docket.features import MODEL_FEATURE_COLUMNS, add_derived_features, parse_patch
from patch_docket.gitio import GitReadError, git, root
from patch_docket.impact import analyze, format_text
from patch_docket.architecture import analyze_architecture, to_mermaid
from patch_docket.feedback import record as save_feedback, summary as feedback_summary


def scan_staged(cwd: Path | None = None) -> dict:
    """Backward-compatible staged features with explicit Git worktree validation.

    Git diff can sometimes exit successfully with an empty output outside a
    repository (notably on Windows installations). Resolve the Git worktree
    first so a bad path always raises, regardless of platform or Git version.
    """
    repository = root(cwd if cwd is not None else Path.cwd())
    raw = git(
        repository, "diff", "--cached", "--no-ext-diff", "--no-textconv",
        "--no-color", "--find-renames", "--unified=0",
    )
    return add_derived_features(parse_patch(raw.decode("utf-8", "replace")))


def predict(features: dict, model_path: Path) -> dict:
    import joblib

    if not model_path.is_file():
        raise FileNotFoundError(f"No model at {model_path}. Train or download a model artifact first.")
    # Only deserialize a trusted model: joblib/pickle is executable.
    bundle = joblib.load(model_path)
    expected = list(MODEL_FEATURE_COLUMNS)
    if bundle.get("features") != expected:
        raise ValueError("Model feature contract differs from this version of Patch Docket")
    import pandas as pd

    row = pd.DataFrame([{key: features[key] for key in expected}])
    rank = float(bundle["model"].predict_proba(row)[:, 1][0])
    return {
        "experimental_risk_score": round(rank, 4),
        "threshold_from_validation": float(bundle["threshold"]),
        "classification": "elevated" if rank >= bundle["threshold"] else "not_elevated",
        "warning": "SZZ weak-label score; not a calibrated failure probability or proof of impact.",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="patch-docket")
    parser.add_argument("--version", action="version", version="0.6.0")
    subs = parser.add_subparsers(dest="command", required=True)
    scan = subs.add_parser("scan", help="Inspect staged Git changes and reverse dependencies")
    scan.add_argument("--repo", type=Path, default=Path.cwd())
    scan.add_argument("--model", type=Path, default=None, help="Trusted trained artifact; optional")
    scan.add_argument("--format", choices=("json", "text"), default="json")
    scan.add_argument("--output", "-o", type=Path, help="Write JSON report to a file")
    scan.add_argument("--max-hops", type=int, default=5, help="1..12; default 5")
    scan.add_argument("--no-graph", action="store_true", help="Omit full graph from JSON")
    architecture = subs.add_parser("architecture", help="Trace all tracked supported source modules, no staged changes needed")
    architecture.add_argument("--repo", type=Path, default=Path.cwd())
    architecture.add_argument("--format", choices=("json", "mermaid"), default="json")
    architecture.add_argument("--output", "-o", type=Path)
    feedback = subs.add_parser("feedback", help="Record local explicit findings (never auto-trains)")
    feedback.add_argument("--repo", type=Path, default=Path.cwd())
    feedback_sub = feedback.add_subparsers(dest="feedback_action", required=True)
    add = feedback_sub.add_parser("add", help="Record a developer verdict")
    add.add_argument("--finding", required=True)
    add.add_argument("--verdict", choices=("correct", "false_positive", "unresolved"), required=True)
    add.add_argument("--sha", default=None)
    add.add_argument("--note", default="")
    feedback_sub.add_parser("summary", help="Show counts and dataset fingerprint")
    args = parser.parse_args(argv)

    try:
        if args.command == "feedback":
            if args.feedback_action == "summary":
                print(json.dumps(feedback_summary(args.repo), indent=2))
            else:
                result = save_feedback(args.repo, args.finding, args.verdict, args.sha, args.note)
                print(f"Saved local, unreviewed feedback: {result['finding_id']} = {result['verdict']}")
            return 0
        if args.command == "architecture":
            report = analyze_architecture(args.repo)
            output = to_mermaid(report) if args.format == "mermaid" else json.dumps(report, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(output + ("" if output.endswith("\n") else "\n"), encoding="utf8")
            print(output)
            return 0
        report = analyze(args.repo, max_hops=args.max_hops, include_graph=not args.no_graph)
        if args.model and report["staged_files"]:
            report["prediction"] = predict(report["features"], args.model)
        output = json.dumps(report, indent=2, ensure_ascii=False)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(output + "\n", encoding="utf-8")
            print(f"Saved report: {args.output}", file=sys.stderr)
        print(format_text(report) if args.format == "text" else output)
        return 0
    except (GitReadError, ValueError, OSError, subprocess.SubprocessError, RuntimeError) as exc:
        print(f"patch-docket: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
