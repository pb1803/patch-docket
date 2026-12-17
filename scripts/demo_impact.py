"""Create a safe, repeatable staged-impact example with an actual temporary Git repo.

No fixture repository is executed; only Git metadata and Python AST are read.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from patch_docket.impact import analyze, format_text


def run_git(repo: Path, *args: str):
    result = subprocess.run(["git", *args], cwd=repo, check=True,
                            capture_output=True, text=True, timeout=15)
    return result.stdout


def write(repo: Path, path: str, content: str):
    file = repo / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content, encoding="utf-8")


def demo(output: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="patch-docket-demo-") as tmp:
        repo = Path(tmp)
        run_git(repo, "init")
        run_git(repo, "config", "user.email", "demo@example.invalid")
        run_git(repo, "config", "user.name", "Patch Docket Example")
        write(repo, "service/__init__.py", "")
        write(repo, "service/auth.py",
              "def verify_token(token):\n"
              "    return bool(token)\n")
        write(repo, "service/api.py",
              "from .auth import verify_token as verify\n"
              "def request_handler(token):\n"
              "    return verify(token)\n")
        write(repo, "tests/test_api.py",
              "from service.api import request_handler\n"
              "def test_request_handler():\n"
              "    assert request_handler('abc')\n")
        run_git(repo, "add", ".")
        run_git(repo, "commit", "-m", "before")
        # A potentially incompatible signature change is staged.
        write(repo, "service/auth.py",
              "def verify_token(token, strict):\n"
              "    return bool(token) if strict else True\n")
        run_git(repo, "add", "service/auth.py")
        report = analyze(repo)
        if not any(x["file"] == "tests/test_api.py" for x in report["impacts"]):
            raise RuntimeError("Smoke demonstration did not reach the dependent test")
        if not any(f["kind"] == "contract_changed" for f in report["findings"]):
            raise RuntimeError("Smoke demonstration did not identify the signature change")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("artifacts/demo_impact.json"))
    args = parser.parse_args()
    report = demo(args.output)
    print(format_text(report))
    print(f"\nStructured output saved to {args.output}")


if __name__ == "__main__":
    main()
