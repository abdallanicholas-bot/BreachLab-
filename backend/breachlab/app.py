import logging
import sys
import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .evidence import router as evidence_router
from .observations import backfill
from .inventory import router as inventory_router
from .scenarios import router as scenario_router
from .workflows import router as workflows_router
from .graph import router as graph_router
from .intel import router as intel_router
from .inspection import router as inspection_router
from .boundary import LocalBoundary
from .mail.service import router as mail_router
from .timeline import router as timeline_router
from .labs import router as labs_router
from .exercises import router as exercises_router
from . import vault
from .retention import router as retention_router
from .reports import router as reports_router
from .storage import initialize
from .watchlist import read_indicators
from .workspace import router as workspace_router

log = logging.getLogger("uvicorn.error")


def create_app(path: Path, key: str, operator_name="Local analyst") -> FastAPI:
    if not key:
        raise ValueError("A workspace key is required")
    initialize(path)
    if vault.locked(path):
        raise ValueError("Unlock the protected workspace before starting.")
    backfill(path)
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.state.external = True
    app.state.desktop = False
    app.state.database = path
    app.state.indicators = read_indicators(os.environ.get("BREACHLAB_INDICATORS"))
    dist = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2])) / "frontend" / "dist"
    app.state.dist = dist
    app.add_middleware(LocalBoundary, key=key, path=path, operator_name=operator_name)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        return JSONResponse({"detail": "Check the supplied fields and try again."}, 422)

    @app.exception_handler(vault.pyrage.DecryptError)
    async def unreadable(request: Request, exc):
        return JSONResponse({"detail": "Protected evidence cannot be verified. Review the backup."}, 409)

    @app.exception_handler(sqlite3.Error)
    async def storage_error(request: Request, exc: sqlite3.Error):
        log.error("Workspace database error (%s)", type(exc).__name__)
        return JSONResponse({"detail": "Storage unavailable. Check the local server."}, 503)

    app.include_router(workspace_router)
    app.include_router(mail_router)
    app.include_router(inspection_router)
    app.include_router(scenario_router)
    app.include_router(workflows_router)
    app.include_router(graph_router)
    app.include_router(intel_router)
    app.include_router(inventory_router)
    app.include_router(evidence_router)
    app.include_router(retention_router)
    app.include_router(timeline_router)
    app.include_router(labs_router)
    app.include_router(exercises_router)
    app.include_router(reports_router)

    @app.get("/")
    def index():
        return FileResponse(dist / "index.html")

    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"))
    return app
