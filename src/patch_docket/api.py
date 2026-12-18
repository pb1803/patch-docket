"""Local-first FastAPI service for staged Git scans.

The service is deliberately bound to 127.0.0.1 by the launcher. It never
executes code from the repository, checks out branches, modifies Git state,
or uploads source content. Only trusted user-selected models are loaded.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from patch_docket.cli import predict
from patch_docket.gitio import GitReadError, root
from patch_docket.impact import analyze

APP_VERSION = "0.4.0"
ALLOWED_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
)
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="patch-docket")
_scan_slots = BoundedSemaphore(value=2)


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
    repository = root(Path(payload.repository_path).expanduser())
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
        "other_languages": "git_diff_only",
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
