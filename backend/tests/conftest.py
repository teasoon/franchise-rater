from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any, Callable

import httpx
import pytest

from app.config import Settings
from app.deps import (
    get_tmdb_client,
    get_verdict_limiter,
    get_verdict_service,
)
from app.main import create_app
from app.ratelimit import SlidingWindowLimiter
from app.tmdb import TMDBClient


@pytest.fixture
def settings() -> Settings:
    return Settings(
        tmdb_token="test-token",
        anthropic_api_key="test-key",
        anthropic_model="claude-sonnet-5-5",
        allowed_origins=("http://localhost:5173",),
        verdict_rate_limit=100,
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


def wire(app, *, tmdb: TMDBClient | None = None, service: Any = None, limit: int = 100) -> None:
    if tmdb is not None:
        app.dependency_overrides[get_tmdb_client] = lambda: tmdb
    if service is not None:
        app.dependency_overrides[get_verdict_service] = lambda: service
    limiter = SlidingWindowLimiter(limit)
    app.dependency_overrides[get_verdict_limiter] = lambda: limiter


def verdict_request_body() -> dict:
    return {
        "id": 603,
        "media_type": "movie",
        "title": "The Matrix",
        "entries": [
            {
                "id": 603,
                "title": "The Matrix",
                "year": 1999,
                "rating": 8.2,
                "vote_count": 25000,
                "runtime": 136,
            },
            {
                "id": 604,
                "title": "The Matrix Reloaded",
                "year": 2003,
                "rating": 7.2,
                "vote_count": 12000,
                "runtime": 138,
            },
        ],
        "stats": {"entry_count": 99},  # deliberately wrong: server must recompute
    }


VALID_VERDICT = {
    "score": 4.0,
    "verdict": "Strong start, shaky sequels",
    "reasoning": (
        "The first film is excellent and the runtime is reasonable. "
        "The follow-up drops in quality without adding much time."
    ),
    "best_entries": ["The Matrix"],
    "skip": [],
    "confidence": "high",
}


class FakeMessages:
    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.calls: list[dict] = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        await asyncio.sleep(0.01)  # let concurrent callers interleave
        reply = self.replies.pop(0)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=reply)],
            stop_reason="end_turn",
        )


class FakeAnthropic:
    def __init__(self, replies: list[str]) -> None:
        self.messages = FakeMessages(replies)
