from __future__ import annotations

import json
import logging
import logging.handlers
import os
import sys
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .cache import build_cache
from .config import Settings
from .tmdb import TMDBClient, TMDBError

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("franchise_rater")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if getattr(record, "request_id", None):
            payload["request_id"] = record.request_id
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload)


for _handler in logging.root.handlers:
    _handler.setFormatter(JsonFormatter())


def _log_dir() -> Path:
    configured = os.getenv("FRANCHISE_RATER_LOG_DIR", "").strip()
    if configured:
        return Path(configured).expanduser()
    if getattr(sys, "frozen", False):
        return Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "FranchiseRater" / "logs"
    return Path(__file__).resolve().parents[1] / "logs"


LOG_FILE: Path | None = None


def _configure_file_logging() -> None:
    """Persist logs so a crash in the packaged app can be diagnosed later."""
    global LOG_FILE
    if LOG_FILE is not None:
        return
    try:
        directory = _log_dir()
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "franchise-rater.log"
        handler = logging.handlers.RotatingFileHandler(
            path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        handler.setFormatter(JsonFormatter())
        logging.root.addHandler(handler)
        LOG_FILE = path
    except Exception:  # noqa: BLE001 - logging must never block startup
        LOG_FILE = None


def _frontend_dist() -> Path | None:
    """Locate the built frontend, whether running from source or a PyInstaller bundle."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        candidates += [meipass / "frontend_dist", meipass / "static"]
    here = Path(__file__).resolve().parent
    repo_root = here.parent.parent
    candidates += [
        repo_root / "frontend" / "dist",
        repo_root / "static",
        here.parent / "frontend" / "dist",
        here.parent / "static",
        Path.cwd() / "frontend" / "dist",
        Path.cwd() / "static",
    ]
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate
    return None


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    _configure_file_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        tmdb = TMDBClient(settings.tmdb_token)
        cache = build_cache(settings)
        app.state.tmdb = tmdb
        app.state.cache = cache
        try:
            yield
        finally:
            await tmdb.aclose()
            await cache.close()

    app = FastAPI(
        title="Franchise Rater API",
        version="1.1.0",
        description="TMDB franchise statistics with predictive and analytical machine learning.",
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "X-AI-Admin-Token"],
        max_age=600,
    )

    @app.middleware("http")
    async def security_and_request_id(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' https://image.tmdb.org data:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; "
            "script-src 'self'; connect-src 'self' https://api.themoviedb.org"
        )
        if response.status_code >= 500:
            logger.warning(
                "%s %s failed with %s (request %s)",
                request.method,
                request.url.path,
                response.status_code,
                request_id,
            )
        return response

    from .ai.engine import AnalyticsStore
    from .routers import ai_router, franchise_router, search_router

    configured_data_dir = os.getenv("FRANCHISE_RATER_DATA_DIR", "").strip()
    if configured_data_dir:
        analytics_dir = Path(configured_data_dir).expanduser()
    elif getattr(sys, "frozen", False):
        analytics_dir = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "FranchiseRater" / "data"
    else:
        analytics_dir = Path(__file__).resolve().parents[1] / "data"
    app.state.analytics = AnalyticsStore(analytics_dir / "analytics.sqlite3")
    app.include_router(search_router)
    app.include_router(franchise_router)
    app.include_router(ai_router)

    @app.exception_handler(TMDBError)
    async def _tmdb_error(_: Request, exc: TMDBError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.warning("TMDB failure: %s", exc.message)
        return JSONResponse({"detail": exc.message}, status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        ref = getattr(request.state, "request_id", None)
        logger.exception("Unhandled error: %s", type(exc).__name__)
        detail = f"Internal server error ({type(exc).__name__}: {exc})"
        if ref:
            detail += f" [ref {ref}]"
        return JSONResponse(
            {"detail": detail, "request_id": ref, "log": str(LOG_FILE) if LOG_FILE else None},
            status_code=500,
        )

    @app.get("/api/health", tags=["meta"])
    async def health(request: Request) -> dict:
        cache = getattr(request.app.state, "cache", None)
        return {
            "app": "franchise-rater",
            "status": "ok",
            "tmdb_configured": bool(settings.tmdb_token),
            "cache": getattr(cache, "name", "none"),
            "log": str(LOG_FILE) if LOG_FILE else None,
        }

    static_dir = _frontend_dist()

    if static_dir is not None:
        from fastapi.staticfiles import StaticFiles

        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
        logger.info("Serving frontend from %s", static_dir)
    else:

        @app.get("/", include_in_schema=False)
        async def root() -> dict:
            return {"name": "Franchise Rater API", "docs": "/docs", "health": "/api/health"}

    return app


app = create_app()
