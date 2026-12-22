"""External public-service smoke against two independently maintained repos.

This checks API availability and evidence-contract completeness, not ground
truth precision/recall of bug detection. Run from a GitHub runner with internet.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import requests

REPOS = ("psf/requests", "pallets/flask")


def run(base: str = "https://patch-docket.vercel.app") -> dict:
    session = requests.Session()
    model_response = session.get(base + "/api/model/score", timeout=25)
    model_response.raise_for_status()
    model = model_response.json()
    if model.get("status") != "deployed" or model.get("numerical_parity", {}).get("max_abs_error", 1) > 1e-12:
        raise AssertionError("Deployed model provenance/parity not verified")
    feature_example = {
        "nfiles": 3, "la": 40, "ld": 17, "hunks": 5,
        "ndirs": 2, "nexts": 2, "test_ratio": 1 / 3,
    }
    inference = session.post(base + "/api/model/score",
                             json={"features": feature_example}, timeout=30)
    inference.raise_for_status()
    score = inference.json()
    if not (0 <= score["experimental_szz_rank_score"] <= 1):
        raise AssertionError("Invalid deployed model output")
    results = []
    for repo in REPOS:
        response = session.post(
            base + "/api/public/analyze",
            json={"repository_url": repo, "recent_commits": 3},
            timeout=80,
        )
        if response.status_code == 429:
            results.append({"repo": repo, "status": "inconclusive_rate_limited"})
            continue
        response.raise_for_status()
        report = response.json()
        arch = report["architecture"]
        commits = report["commits"]
        if not commits or report["repository"]["full_name"] != repo:
            raise AssertionError(f"Invalid metadata result: {repo}")
        if arch["tracked_file_count"] < 1:
            raise AssertionError(f"Missing project architecture: {repo}")
        if not all("checks" in item and "model_risk" in item
                   for item in commits):
            raise AssertionError(f"Commit evidence contract incomplete: {repo}")
        results.append({
            "repo": repo, "status": "verified_contract",
            "files": arch["tracked_file_count"],
            "static_edges": len(arch.get("source_relationships", {}).get("edges", [])),
            "commits": len(commits),
            "check_data_states": [item["checks"]["state"] for item in commits],
            "model_scored": sum(item["model_risk"]["status"] == "scored" for item in commits),
            "model_abstained": sum(item["model_risk"]["status"] == "abstained" for item in commits),
        })
    print("EXTERNAL ARCHITECTURE EVIDENCE:", json.dumps(results, indent=2))
    if not any(r.get("static_edges", 0) > 0 for r in results):
        raise AssertionError("No externally observed source import edges; architecture needs refinement")
    return {
        "schema_version": "1.0",
        "scope": "External live API contract check, NOT independently labeled defect accuracy",
        "model": {"status": "deployed", "parity_cases": model["numerical_parity"]["cases"],
                  "parity_error": model["numerical_parity"]["max_abs_error"],
                  "inference_score_example": score["experimental_szz_rank_score"]},
        "repositories": results,
        "complete": all(item["status"] == "verified_contract" for item in results),
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="https://patch-docket.vercel.app")
    parser.add_argument("--output", type=Path, default=Path("artifacts/evals/public_live_smoke.json"))
    args = parser.parse_args(argv)
    report = run(args.base.rstrip("/"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
