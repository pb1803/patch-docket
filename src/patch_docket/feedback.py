"""Opt-in, local-only finding feedback. Never train from predictions alone.

Feedback records are explicit user labels, not confirmed ground truth until
reviewed. Source code and diffs are never recorded.
"""
from __future__ import annotations
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from patch_docket.gitio import root

ALLOWED = {"correct", "false_positive", "unresolved"}
MAX_RECORDS = 100_000
FINDING_ID = re.compile(r"^[A-Za-z0-9_.:/#@-]{1,160}$")
SHA = re.compile(r"^[a-f0-9]{40}$")


def storage_dir(repo: str | Path) -> Path:
    directory = root(Path(repo).expanduser().resolve()) / ".patch-docket"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def record(repo: str | Path, finding_id: str, verdict: str,
           sha: str | None = None, note: str = "") -> dict:
    if not FINDING_ID.fullmatch(finding_id):
        raise ValueError("Finding ID should contain only safe path/symbol characters, <=160")
    if verdict not in ALLOWED:
        raise ValueError("Verdict must be correct, false_positive or unresolved")
    if sha is not None and not SHA.fullmatch(sha):
        raise ValueError("Commit SHA must be exactly 40 lowercase hex characters")
    if len(note) > 200 or "\n" in note or "\r" in note:
        raise ValueError("Note must be a single line no longer than 200 characters")
    path = storage_dir(repo) / "feedback.jsonl"
    if path.exists() and sum(1 for _ in path.open(encoding="utf8")) >= MAX_RECORDS:
        raise ValueError("Feedback file full; export and rotate manually")
    item = {
        "schema_version": 1, "finding_id": finding_id, "verdict": verdict,
        "commit": sha, "note": note, "reviewed": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    with path.open("a", encoding="utf8", newline="\n") as file:
        file.write(json.dumps(item, ensure_ascii=False) + "\n")
    return item


def read(repo: str | Path) -> list[dict]:
    path = storage_dir(repo) / "feedback.jsonl"
    if not path.exists():
        return []
    records = []
    for number, line in enumerate(path.read_text(encoding="utf8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid local feedback JSON at line {number}") from exc
        if item.get("verdict") not in ALLOWED:
            raise ValueError(f"Invalid feedback verdict at line {number}")
        records.append(item)
    return records


def summary(repo: str | Path) -> dict:
    rows = read(repo)
    breakdown = Counter(row["verdict"] for row in rows)
    # Records must be manually adjudicated before being considered training labels.
    normalized = "\n".join(json.dumps(row, sort_keys=True) for row in rows)
    return {
        "count": len(rows),
        "breakdown": {key: breakdown[key] for key in sorted(ALLOWED)},
        "dataset_sha256": hashlib.sha256(normalized.encode("utf8")).hexdigest(),
        "eligible_for_training": sum(bool(row.get("reviewed")) for row in rows),
        "warning": "Unreviewed feedback is not ground truth and does not retrain the deployed model.",
    }
