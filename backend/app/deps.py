"""FastAPI dependencies backed by app.state (set during lifespan)."""

from __future__ import annotations

from fastapi import HTTPException, Request

from .cache import CacheBackend
from .ratelimit import SlidingWindowLimiter
from .tmdb import TMDBClient
from .verdict import VerdictService


def _state(request: Request, name: str, label: str):
    value = getattr(request.app.state, name, None)
    if value is None:
        raise HTTPException(status_code=503, detail=f"{label} is not initialised")
    return value


def get_tmdb_client(request: Request) -> TMDBClient:
    return _state(request, "tmdb", "TMDB client")


def get_cache(request: Request) -> CacheBackend:
    return _state(request, "cache", "Cache")


def get_verdict_service(request: Request) -> VerdictService:
    return _state(request, "verdict_service", "Verdict service")


def get_verdict_limiter(request: Request) -> SlidingWindowLimiter:
    return _state(request, "verdict_limiter", "Rate limiter")


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        candidate = forwarded.split(",")[0].strip()
        if candidate:
            return candidate
    return request.client.host if request.client else "unknown"
