"""Launch the local FastAPI service and Vite dashboard from this checkout.

Run: python scripts/run_dashboard.py
Dependencies: pip install -e ".[dev,web]"; cd web && npm install
"""
from __future__ import annotations
import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def find_dashboard(checkout: Path) -> Path:
    web = checkout / "web"
    if not (web / "package.json").is_file():
        raise FileNotFoundError(
            "Run the dashboard launcher from the source checkout containing web/package.json"
        )
    if not (web / "node_modules").is_dir():
        raise FileNotFoundError(
            "Frontend packages missing. Run: cd web; npm install"
        )
    return web


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Start local Patch Docket dashboard")
    p.add_argument("--checkout", type=Path, default=Path.cwd())
    args = p.parse_args(argv)
    project = args.checkout.resolve()
    web = find_dashboard(project)
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm not found; install Node.js 20+")
    processes = []
    try:
        processes.append(subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "patch_docket.api:app",
             "--host", "127.0.0.1", "--port", "8765"],
            cwd=project
        ))
        processes.append(subprocess.Popen([npm, "run", "dev"], cwd=web))
        print(
            "Dashboard: http://127.0.0.1:5173\n"
            "Local API: http://127.0.0.1:8765/api/health\n"
            "Ctrl+C stops both processes.\n",
            flush=True
        )
        while all(proc.poll() is None for proc in processes):
            try:
                processes[0].wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                pass
        return 1 if any(proc.returncode not in (None, 0) for proc in processes) else 0
    except KeyboardInterrupt:
        return 0
    finally:
        for proc in processes:
            if proc.poll() is None:
                proc.terminate()
        for proc in processes:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
