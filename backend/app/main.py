from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .cache import build_cache
from .config import Settings
from .ratelimit import SlidingWindowLimiter
from .routers import franchise_router, search_router, verdict_router
from .tmdb import TMDBClient, TMDBError
from .verdict import VerdictError, VerdictService

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def _frontend_dist() -> Path | None:
    """Locate the built frontend, whether running from source or a PyInstaller bundle."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        candidates += [meipass / "frontend_dist", meipass / "static"]
    here = Path(__file__).resolve().parent
    candidates += [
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

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        tmdb = TMDBClient(settings.tmdb_token)
        cache = build_cache(settings)
        app.state.tmdb = tmdb
        app.state.cache = cache
        app.state.verdict_service = VerdictService(settings, cache)
        app.state.verdict_limiter = SlidingWindowLimiter(settings.verdict_rate_limit)
        try:
            yield
        finally:
            await tmdb.aclose()
            await cache.close()

    app = FastAPI(
        title="Franchise Rater API",
        version="1.0.0",
        description="TMDB data + Claude verdicts for movie franchises and TV shows.",
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
        max_age=600,
    )

    app.include_router(search_router)
    app.include_router(franchise_router)
    app.include_router(verdict_router)

    @app.exception_handler(TMDBError)
    async def _tmdb_error(_: Request, exc: TMDBError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.warning("TMDB failure: %s", exc.message)
        return JSONResponse({"detail": exc.message}, status_code=exc.status_code)

    @app.exception_handler(VerdictError)
    async def _verdict_error(_: Request, exc: VerdictError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.warning("Verdict failure: %s", exc.message)
        return JSONResponse({"detail": exc.message}, status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error: %s", type(exc).__name__)
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    @app.get("/api/health", tags=["meta"])
    async def health(request: Request) -> dict:
        cache = getattr(request.app.state, "cache", None)
        return {
            "status": "ok",
            "tmdb_configured": bool(settings.tmdb_token),
            "anthropic_configured": bool(settings.anthropic_api_key),
            "cache": getattr(cache, "name", "none"),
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
