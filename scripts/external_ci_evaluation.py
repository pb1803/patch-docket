"""External evaluation against observed GitHub check outcomes (proxy labels).

The target here is *observed failing GitHub checks*, not SZZ labels and not
runtime bugs. This measures out-of-domain signal usefulness; it must never
be reported as precision/recall of code defects.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import statistics
import time

import requests

REPOS = ("psf/requests", "pallets/flask", "encode/httpx", "pydantic/pydantic")
NEGATIVE_CONCLUSIONS = {"failure", "timed_out", "cancelled", "action_required"}
PASS_CONCLUSIONS = {"success", "neutral", "skipped"}
REQUIRED = ("nfiles", "la", "ld", "hunks", "ndirs", "nexts", "test_ratio")
MAX_FILES = 300


def test_path(path: str) -> bool:
    low = path.lower()
    basename = low.rsplit("/", 1)[-1]
    return any(x in "/" + low for x in ("/test/", "/tests/", "/__tests__/")) or (
        basename.startswith("test_") or basename.endswith(
            ("_test.py", "_test.go", ".test.js", ".test.ts", ".spec.js", ".spec.ts")
        )
    )


def extension(path: str) -> str:
    name = path.rsplit("/", 1)[-1].lower()
    if name.startswith(".") and name.count(".") == 1:
        return name
    return "." + name.rsplit(".", 1)[-1] if "." in name else "[no-extension]"


def github_features(files: list[dict]) -> dict | None:
    """Require complete changed-file metadata; explicit abstention on patches."""
    if not files or len(files) > MAX_FILES:
        return None
    paths = [f.get("filename", "") for f in files]
    if any(not path for path in paths):
        return None
    if any(f.get("patch") is None and (f.get("additions", 0) + f.get("deletions", 0)) > 0
           for f in files):
        return None
    additions = sum(f.get("additions", 0) for f in files)
    deletions = sum(f.get("deletions", 0) for f in files)
    if any(not isinstance(x, int) or x < 0 for x in (additions, deletions)):
        return None
    hunks = sum(sum(line.startswith(("@@ ", "@@@ ")) for line in f.get("patch", "").splitlines())
                for f in files)
    return {
        "nfiles": len(paths),
        "la": additions, "ld": deletions, "hunks": hunks,
        "ndirs": len({p.rpartition("/")[0] or "." for p in paths}),
        "nexts": len({extension(p) for p in paths}),
        "test_ratio": sum(test_path(p) for p in paths) / len(paths),
    }


def known_ci_label(checks: list[dict]) -> int | None:
    """Zero = all observed checks passed; one = at least one reported failure."""
    if not checks:
        return None
    conclusions = {item.get("conclusion") for item in checks}
    if conclusions & NEGATIVE_CONCLUSIONS:
        return 1
    if all(item.get("status") == "completed" and item.get("conclusion") in PASS_CONCLUSIONS
           for item in checks):
        return 0
    return None


def metrics(rows: list[dict], threshold: float) -> dict:
    """Metrics only when both external check-outcome classes were observed."""
    if not rows:
        return {"status": "no_labeled_samples", "n": 0}
    labels = [item["observed_ci_failure"] for item in rows]
    scores = [item["experimental_szz_score"] for item in rows]
    positives = sum(labels)
    result = {
        "status": "single_class" if positives in (0, len(labels)) else "two_classes",
        "n": len(rows), "positives": positives, "negative": len(rows) - positives,
        "positive_rate": positives / len(rows),
        "brier_against_ci_proxy": statistics.mean((s - y) ** 2 for s, y in zip(scores, labels)),
    }
    if positives in (0, len(labels)):
        result.update({"roc_auc": None, "average_precision": None,
                       "precision": None, "recall": None, "f1": None})
        return result
    positives_pairs = [(score, label) for score, label in zip(scores, labels) if label]
    negatives_pairs = [(score, label) for score, label in zip(scores, labels) if not label]
    wins = sum((p[0] > n[0]) + 0.5 * (p[0] == n[0])
               for p in positives_pairs for n in negatives_pairs)
    result["roc_auc"] = wins / (len(positives_pairs) * len(negatives_pairs))
    ordered = sorted(zip(scores, labels), key=lambda item: item[0], reverse=True)
    observed = 0
    average_precision = 0.0
    for rank, (_, label) in enumerate(ordered, 1):
        if label:
            observed += 1
            average_precision += observed / rank
    result["average_precision"] = average_precision / positives
    tp = sum(s >= threshold and y == 1 for s, y in zip(scores, labels))
    fp = sum(s >= threshold and y == 0 for s, y in zip(scores, labels))
    fn = positives - tp
    result["precision"] = tp / (tp + fp) if tp + fp else 0.0
    result["recall"] = tp / (tp + fn) if tp + fn else 0.0
    result["f1"] = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0
    result["threshold"] = threshold
    result["confusion_matrix"] = [[len(rows)-positives-fp, fp], [fn, tp]]
    return result


class GithubReader:
    def __init__(self, token: str = ""):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/vnd.github+json",
            "User-Agent": "patch-docket-external-evaluation",
        })
        if token:
            self.session.headers["Authorization"] = "Bearer " + token

    def get(self, endpoint: str, params: dict | None = None):
        response = self.session.get("https://api.github.com/" + endpoint,
                                    params=params, timeout=(5, 20),
                                    allow_redirects=False)
        if response.status_code in (403, 429):
            raise RuntimeError("GitHub rate limit or permissions prevented external evaluation")
        response.raise_for_status()
        return response.json()


def run(*, endpoint: str = "https://patch-docket.vercel.app",
        commits_per_repo: int = 20, token: str = "") -> dict:
    if not 1 <= commits_per_repo <= 40:
        raise ValueError("commits-per-repo must be between 1 and 40")
    reader = GithubReader(token)
    rows, coverage = [], []
    for repo in REPOS:
        history = reader.get("repos/" + repo + "/commits", {"per_page": commits_per_repo})
        repo_stats = {"repository": repo, "commits_seen": len(history), "labeled": 0,
                      "scored": 0, "incomplete_diff": 0, "unknown_checks": 0}
        for commit in history:
            sha = commit["sha"]
            detail = reader.get("repos/" + repo + "/commits/" + sha)
            checks = reader.get("repos/" + repo + "/commits/" + sha + "/check-runs",
                                {"per_page": 100}).get("check_runs", [])
            label = known_ci_label(checks)
            if label is None:
                repo_stats["unknown_checks"] += 1
                continue
            repo_stats["labeled"] += 1
            features = github_features(detail.get("files") or [])
            if features is None:
                repo_stats["incomplete_diff"] += 1
                continue
            response = reader.session.post(
                endpoint.rstrip("/") + "/api/model/score",
                json={"features": features}, timeout=(5, 20))
            response.raise_for_status()
            result = response.json()
            score = result.get("experimental_szz_rank_score")
            if not isinstance(score, (int, float)) or not math.isfinite(score) or not 0 <= score <= 1:
                raise RuntimeError("Model inference did not produce a bounded score")
            rows.append({
                "repo": repo, "sha": sha,
                "observed_ci_failure": label,
                "experimental_szz_score": score,
                "features": features,
            })
            repo_stats["scored"] += 1
        coverage.append(repo_stats)
    model_info_response = reader.session.get(endpoint.rstrip("/") + "/api/model/score",
                                              timeout=(5, 20))
    model_info_response.raise_for_status()
    info = model_info_response.json()
    threshold = float(info.get("threshold_from_validation", 0.275))
    return {
        "schema_version": "1.0",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "label": "observed GitHub check-run outcome, NOT confirmed runtime bug",
        "model_target": "historical SZZ weak labels, different from GitHub checks",
        "cohort": list(REPOS), "commits_per_repository_requested": commits_per_repo,
        "method": "Cross-repository external CI outcome proxy; no model fitting or threshold tuning",
        "coverage": coverage,
        "metrics": metrics(rows, threshold),
        "parity": info.get("numerical_parity"),
        "limitations": [
            "CI failures can be flaky or unrelated to a code defect; success does not prove correctness.",
            "GitHub check visibility and missing patch data cause non-random abstention.",
            "This is not ground-truth accuracy for bug introduction or static dependency impact.",
            "Historical weak-label model threshold must not be tuned on this small external cohort.",
        ],
        "samples": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--commits-per-repo", type=int, default=20)
    parser.add_argument("--output", type=Path, default=Path("artifacts/evals/external_ci_proxy.json"))
    parser.add_argument("--base", default="https://patch-docket.vercel.app")
    args = parser.parse_args(argv)
    report = run(endpoint=args.base, commits_per_repo=args.commits_per_repo,
                 token=os.getenv("GITHUB_TOKEN", ""))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"coverage": report["coverage"], "metrics": report["metrics"],
                      "scope": report["label"]}, indent=2))
    return 0 if report["metrics"].get("n", 0) else 2


if __name__ == "__main__":
    raise SystemExit(main())
