"""CLI entry point for the reusable Patch Docket controlled demo.

Use the existing project virtual environment:
  .\.venv\Scripts\python.exe scripts/phase4_demo.py prepare
  .\.venv\Scripts\python.exe scripts/phase4_demo.py fix
"""
from patch_docket.demo import prepare, verify, fix, save_report, main

if __name__ == "__main__":
    raise SystemExit(main())
