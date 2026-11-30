from __future__ import annotations

from typing import Callable

import httpx
import pytest

from app.config import Settings
from app.deps import get_tmdb_client
from app.main import create_app
from app.tmdb import TMDBClient


@pytest.fixture
def settings() -> Settings:
    return Settings(
        tmdb_token="test-token",
        allowed_origins=("http://localhost:5173",),
    )


@pytest.fixture
def app(settings: Settings):
    return create_app(settings)


@pytest.fixture
async def api(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


def make_tmdb(handler: Callable[[httpx.Request], httpx.Response]) -> TMDBClient:
    return TMDBClient(
        "test-token",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        retry_delay=0.0,
    )


def wire(app, *, tmdb: TMDBClient | None = None) -> None:
    if tmdb is not None:
        app.dependency_overrides[get_tmdb_client] = lambda: tmdb
