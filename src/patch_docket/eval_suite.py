"""Reproducible evaluation gates for source-level impact and public triage.

The corpus here consists of *authored synthetic cases* with explicit labels.
They are engineering regression tests, not independently reviewed public
impact ground truth or ML model generalization evidence.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from patch_docket.impact import analyze
from patch_docket.public_explorer import architecture, classify_commit, parse_repository, PublicRepositoryError


def _git(repo: Path, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout


def _write(repo, filename, source):
    target = repo / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf8")


def static_case(ext: str, broken: bool) -> dict:
    with tempfile.TemporaryDirectory(prefix="patch-docket-eval-") as temp:
        repo = Path(temp)
        _git(repo, "init")
        _git(repo, "config", "user.name", "Evaluation")
        _git(repo, "config", "user.email", "evaluation@example.invalid")
        if ext == "py":
            old = "def verify(token):\n    return bool(token)\n"
            updated = ("def verify(token, strict):\n    return bool(token)\n" if broken
                       else "def verify(token, strict=True):\n    return bool(token)\n")
            caller = "from core import verify\ndef login():\n    return verify('abc')\n"
            prefix = ""
            target = "core.py"
            consumer = "client.py"
        else:
            old = "export function verify(token: string) { return !!token; }\n"
            updated = ("export function verify(token: string, strict: boolean) { return !!token; }\n"
                       if broken else
                       "export function verify(token: string, strict = true) { return !!token; }\n")
            caller = "import { verify } from './core';\nexport function login() { return verify('abc'); }\n"
            target = "src/core.ts"
            consumer = "src/client.ts"
        _write(repo, target, old)
        _write(repo, consumer, caller)
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "baseline")
        _write(repo, target, updated)
        _git(repo, "add", target)
        report = analyze(repo)
        mismatch = bool(report["possible_call_mismatches"])
        paths = {item["file"] for item in report["impacts"]}
        return {"language": "Python" if ext == "py" else "TypeScript",
                "expected_mismatch": broken, "predicted_mismatch": mismatch,
                "dependent_reached": consumer in paths,
                "pass": mismatch == broken and consumer in paths}


def run() -> dict:
    cases = [static_case("py", True), static_case("py", False),
             static_case("ts", True), static_case("ts", False)]
    # URL validation itself is a separate security acceptance gate.
    hostile = ["http://github.com/foo/bar", "https://evil.example/foo/bar",
               "https://github.com/foo/bar?token=x", "../foo"]
    rejected = 0
    for value in hostile:
        try:
            parse_repository(value)
        except PublicRepositoryError:
            rejected += 1
    filetree = architecture(["src/core.ts", "tests/core.test.ts", "package.json"])
    priority = classify_commit(
        [{"filename": "src/" + str(i) + ".ts"} for i in range(12)],
        {"additions": 700, "deletions": 400},
    )
    checks = {
        "authored_static_cases": all(case["pass"] for case in cases),
        "hostile_urls_rejected": rejected == len(hostile),
        "architecture_manifest_detected": "Node.js packages" in filetree["technologies"],
        "large_commit_flagged_for_review": priority["level"] == "higher",
        "no_failure_probability_claim": "not a defect prediction" in priority["basis"],
    }
    positives = [case for case in cases if case["expected_mismatch"]]
    negatives = [case for case in cases if not case["expected_mismatch"]]
    return {
        "schema_version": "1.0",
        "corpus": "authored_synthetic_fixtures",
        "scientific_scope": ("Engineering regression gates only. Not measured "
                             "precision or recall on real-world downstream bugs."),
        "counts": {"cases": len(cases), "positive_cases": len(positives),
                   "negative_cases": len(negatives),
                   "passed": sum(case["pass"] for case in cases)},
        "cases": cases, "checks": checks, "accepted": all(checks.values()),
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=Path("artifacts/evals/latest.json"))
    args = p.parse_args(argv)
    report = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"passed": report["counts"]["passed"],
                      "total": report["counts"]["cases"],
                      "accepted": report["accepted"], "report": str(args.output)}))
    return 0 if report["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
