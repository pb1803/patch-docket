"""Collect *unlabeled* PR impact cases from public GitHub projects.

Only metadata and changed paths are stored. No contributor identities or
source-code patches are downloaded, and no defect labels are invented.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

DEFAULT_REPOS = ("pallets/flask", "pytest-dev/pytest", "fastapi/fastapi")
BASE = "https://api.github.com"


def request_json(session, path: str, params: dict) -> object:
    for attempt in range(3):
        try:
            response = session.get(f"{BASE}{path}", params=params, timeout=30)
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(1 + attempt * 2)
            continue
        if response.status_code in (403, 429):
            raise RuntimeError(
                "GitHub rate limit or API access blocked; use GITHUB_TOKEN or retry later. "
                f"Endpoint: {path}"
            )
        response.raise_for_status()
        return response.json()
    raise RuntimeError("GitHub request failed")


def collect_repos(
    output: Path,
    repos: list[str],
    per_repo: int = 15,
    token: str | None = None,
    session=None,
) -> dict:
    if per_repo < 1 or per_repo > 100:
        raise ValueError("per_repo must be between 1 and 100")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if session is None:
        session = requests.Session()
    session.headers.update({
        "Accept": "application/vnd.github+json",
        "User-Agent": "patch-docket-impact-candidates/0.1",
    })
    if token:
        session.headers["Authorization"] = f"Bearer {token}"

    collected = []
    seen = set()
    for repo in repos:
        if len(repo.split("/")) != 2 or not all(repo.split("/")):
            raise ValueError(f"Bad repository full name: {repo!r}")
        count = page = 0
        while count < per_repo and page < 5:
            page += 1
            pulls = request_json(session, f"/repos/{repo}/pulls", {
                "state": "closed", "sort": "updated", "direction": "desc",
                "per_page": 100, "page": page,
            })
            if not pulls:
                break
            for pr in pulls:
                if count >= per_repo:
                    break
                if not pr.get("merged_at") or (repo, pr["number"]) in seen:
                    continue
                nfiles = int(pr.get("changed_files") or 0)
                if nfiles > 100:
                    continue
                files = request_json(session, f"/repos/{repo}/pulls/{pr['number']}/files", {
                    "per_page": 100, "page": 1,
                })
                if not isinstance(files, list) or len(files) < nfiles:
                    continue
                record = {
                    "data_type": "unlabeled_impact_candidate",
                    "repo": repo,
                    "pr_number": int(pr["number"]),
                    "url": pr["html_url"],
                    "created_at": pr.get("created_at"),
                    "merged_at": pr["merged_at"],
                    "base_sha": pr.get("base", {}).get("sha"),
                    "head_sha": pr.get("head", {}).get("sha"),
                    "changed_files": len(files),
                    "file_changes": [{
                        "path": item["filename"],
                        "status": item.get("status"),
                        "additions": item.get("additions"),
                        "deletions": item.get("deletions"),
                    } for item in files],
                    "impact_annotation": None,
                    "label_status": "unlabeled",
                }
                seen.add((repo, pr["number"]))
                collected.append(record)
                count += 1

    with output.open("w", encoding="utf-8") as handle:
        for record in collected:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    report = {
        "collected_utc": datetime.now(timezone.utc).isoformat(),
        "cases": len(collected),
        "repos": repos,
        "source": "GitHub public merged pull request metadata",
        "label_status": "unlabeled: NOT used for supervised training",
        "data_minimization": "Paths/counts/PR links only; no contributor names, PR text or patches.",
    }
    output.with_suffix(".manifest.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Collect review cases without inventing impact labels")
    parser.add_argument("--output", type=Path, default=Path("data/candidates/impact_pr_candidates.jsonl"))
    parser.add_argument("--repo", action="append", dest="repos")
    parser.add_argument("--per-repo", type=int, default=15)
    args = parser.parse_args(argv)
    result = collect_repos(
        output=args.output,
        repos=args.repos or list(DEFAULT_REPOS),
        per_repo=args.per_repo,
        token=os.getenv("GITHUB_TOKEN"),
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
