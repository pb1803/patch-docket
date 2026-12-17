"""Minimal local staged-change scan; graph impact analysis comes next."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from patch_docket.features import MODEL_FEATURE_COLUMNS, add_derived_features, parse_patch


def scan_staged(cwd: Path | None = None) -> dict:
    """Use the staged index; never read uncommitted unstaged edits as staged."""
    result = subprocess.run(
        ["git", "diff", "--cached", "--no-ext-diff", "--no-textconv",
         "--no-color", "--find-renames", "--unified=0"],
        cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
        check=False, timeout=45,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Unable to read staged Git changes")
    return add_derived_features(parse_patch(result.stdout))


def predict(features: dict, model_path: Path) -> dict:
    import joblib

    if not model_path.is_file():
        raise FileNotFoundError(f"No model at {model_path}. Train or download a model artifact first.")
    # Only load artifacts built by this repository: joblib/pickle is executable.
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
        "warning": "SZZ weak-label score; not a calibrated probability of failure or a proof of impact.",
    }


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="patch-docket")
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan", help="Analyze staged Git changes")
    scan.add_argument("--repo", type=Path, default=Path.cwd())
    scan.add_argument("--model", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.command == "scan":
        features = scan_staged(args.repo)
        result = {"status": "ok", "stage": "staged_git_diff", "features": features}
        if features["nfiles"] == 0:
            result["message"] = "No staged changes. Run git add first."
        if args.model and features["nfiles"]:
            result["prediction"] = predict(features, args.model)
        elif not args.model:
            result["message"] = "Diff features extracted. Supply --model to score defect risk."
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
