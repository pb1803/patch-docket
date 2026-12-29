"""Local-first FastAPI service for staged Git scans.

The service is deliberately bound to 127.0.0.1 by the launcher. It never
executes code from the repository, checks out branches, modifies Git state,
or uploads source content. Only trusted user-selected models are loaded.
"""
from __future__ import annotations

from pathlib import Path
from threading import BoundedSemaphore
import secrets
import tempfile
import subprocess

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from patch_docket.cli import predict
from patch_docket.demo import prepare as prepare_demo, fix as fix_demo
from patch_docket.gitio import GitReadError, root
from patch_docket.impact import analyze
from patch_docket.public_explorer import analyze_public, PublicRepositoryError

APP_VERSION = "0.5.0"
ALLOWED_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
)
_scan_slots = BoundedSemaphore(value=2)
_demo_root = Path(tempfile.gettempdir())
_demo_sessions: dict[str, Path] = {}
_MAX_DEMO_SESSIONS = 8


class ScanRequest(BaseModel):
    repository_path: str = Field(min_length=1, max_length=4096)
    max_hops: int = Field(default=5, ge=1, le=12)
    include_graph: bool = True
    model_path: str | None = Field(default=None, max_length=4096)
    trust_model: bool = False

    @field_validator("repository_path")
    @classmethod
    def strip_repository(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Specify a local Git repository directory")
        return value

    @field_validator("model_path")
    @classmethod
    def normalize_model(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


def _scan(payload: ScanRequest) -> dict:
    requested = Path(payload.repository_path).expanduser().resolve()
    repository = root(requested)
    # A Git worktree may contain arbitrary nested directories. The local API
    # accepts only a repository root selected by the user, not an unrelated
    # temp folder that happens to live under a parent worktree.
    if requested != repository:
        raise GitReadError(
            f"Select the Git repository root ({repository}), not a subdirectory: {requested}"
        )
    report = analyze(repository, max_hops=payload.max_hops,
                     include_graph=payload.include_graph)
    if payload.model_path:
        if not payload.trust_model:
            raise ValueError("Loading joblib is unsafe: explicitly trust your own model file")
        if report["staged_files"]:
            report["prediction"] = predict(
                report["features"], Path(payload.model_path).expanduser()
            )
    return report


app = FastAPI(
    title="Patch Docket Local API",
    version=APP_VERSION,
    description="Read-only staged Git change-impact reporting, running locally.",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(ALLOWED_ORIGINS),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["content-type"],
)


@app.middleware("http")
async def require_local_browser_origin(request: Request, call_next):
    # CORS alone does not protect server mutations from untrusted browser
    # origins. Reject disallowed origins before the scan is run.
    origin = request.headers.get("origin")
    # Defend localhost JSON endpoints against DNS rebinding via an external
    # hostname. Starlette TestClient uses testserver during integration tests.
    host = request.headers.get("host", "").split(":", 1)[0].lower()
    if host not in {"localhost", "127.0.0.1", "testserver"}:
        return __import__("fastapi").responses.JSONResponse(
            status_code=403, content={"detail": "Localhost access only"}
        )
    if origin is not None and origin not in ALLOWED_ORIGINS:
        return __import__("fastapi").responses.JSONResponse(
            status_code=403,
            content={"detail": "Only the local Patch Docket dashboard can call this API"},
        )
    return await call_next(request)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": APP_VERSION,
        "mode": "local_read_only",
        "model_optional": True,
        "python_symbol_analysis": True,
        "other_languages": "js_ts_ast_and_git_diff",
        "javascript_typescript_symbol_analysis": True,
    }


@app.post("/api/scan")
def scan(payload: ScanRequest) -> dict:
    if not _scan_slots.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Two scans already running")
    try:
        # FastAPI executes sync endpoints in a thread pool. The analyzer is
        # CPU-bound but scans are bounded to two to avoid resource storms.
        return _scan(payload)
    except (GitReadError, FileNotFoundError, NotADirectoryError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=422, detail=f"Cannot read repository: {exc}") from exc
    finally:
        _scan_slots.release()



class PublicAnalyzeRequest(BaseModel):
    repository_url: str = Field(min_length=3, max_length=512)
    recent_commits: int = Field(default=5, ge=1, le=10)


@app.post("/api/public/analyze")
def public_analyze(payload: PublicAnalyzeRequest) -> dict:
    """Inspect public GitHub metadata only. No cloning, checkout or code execution."""
    if not _scan_slots.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Two scans already running")
    try:
        return analyze_public(payload.repository_url,
                              max_commits=payload.recent_commits, deep=True)
    except PublicRepositoryError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    except (OSError, ValueError, __import__("requests").RequestException) as exc:
        raise HTTPException(status_code=502, detail="GitHub request failed: " + str(exc)) from exc
    finally:
        _scan_slots.release()


class DemoFixRequest(BaseModel):
    demo_token: str = Field(min_length=16, max_length=128)


@app.post("/api/demo/prepare")
def demo_prepare() -> dict:
    """User-initiated demo; creates an isolated temp Git repo, no code execution."""
    if len(_demo_sessions) >= _MAX_DEMO_SESSIONS:
        raise HTTPException(status_code=429, detail="Demo session limit reached; restart the local API to reset.")
    token = secrets.token_urlsafe(24)
    folder = _demo_root / ("patch-docket-demo-" + secrets.token_hex(8))
    try:
        report = prepare_demo(folder)
    except (OSError, subprocess.CalledProcessError, ValueError, AssertionError) as exc:
        raise HTTPException(status_code=500, detail=f"Could not prepare isolated demo: {exc}") from exc
    _demo_sessions[token] = folder
    return {
        "demo_token": token,
        "repository_path": str(folder),
        "scenario": "intentional_argument_mismatch",
        "report": report,
        "message": (
            "Real staged Git change in an independently created temporary repository. "
            "The dashboard does not execute any tests."
        ),
    }


@app.post("/api/demo/fix")
def demo_repair(payload: DemoFixRequest) -> dict:
    """Fix only a Git repository we created during this server session."""
    folder = _demo_sessions.get(payload.demo_token)
    if folder is None:
        raise HTTPException(
            status_code=404,
            detail="Demo session not found. Create a fresh demo after restarting the API.",
        )
    try:
        report = fix_demo(folder, execute_test=False)
    except (OSError, subprocess.CalledProcessError, ValueError, AssertionError) as exc:
        raise HTTPException(status_code=409, detail=f"Demo cannot be fixed safely: {exc}") from exc
    return {
        "demo_token": payload.demo_token,
        "repository_path": str(folder),
        "scenario": "repaired_caller",
        "report": report,
        "message": "Only the controlled demo caller was changed and staged; no tests were executed.",
    }
