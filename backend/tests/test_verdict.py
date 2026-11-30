from __future__ import annotations

import asyncio
import json

import pytest

from app.cache import MemoryCache
from app.schemas import VerdictRequest
from app.verdict import SYSTEM_PROMPT, VerdictService

from .conftest import (
    VALID_VERDICT,
    FakeAnthropic,
    verdict_request_body,
    wire,
)


def make_service(settings, replies: list[str]):
    cache = MemoryCache()
    service = VerdictService(settings, cache)
    fake = FakeAnthropic(replies)
    service._client = fake  # type: ignore[assignment]
    return service, fake, cache


async def test_verdict_is_validated_and_cached(app, api, settings):
    service, fake, cache = make_service(settings, [json.dumps(VALID_VERDICT)])
    wire(app, service=service)

    response = await api.post("/api/verdict", json=verdict_request_body())
    assert response.status_code == 200
    body = response.json()
    assert body["cached"] is False
    assert body["model"] == "claude-sonnet-5-5"
    assert body["verdict"] == {
        "score": 4.0,
        "verdict": "Strong start, shaky sequels",
        "reasoning": VALID_VERDICT["reasoning"],
        "best_entries": ["The Matrix"],
        "skip": [],
        "confidence": "high",
    }
    assert await cache.get("movie:603") is not None

    call = fake.messages.calls[0]
    assert call["temperature"] == 0.2
    assert call["model"] == "claude-sonnet-5-5"
    assert call["system"] == SYSTEM_PROMPT
    assert call["max_tokens"] <= 1000

    prompt = call["messages"][0]["content"]
    data = json.loads(prompt.split("\n", 1)[1])
    # Stats are recomputed server-side; the tampered "entry_count": 99 is ignored.
    assert data["computed_stats"]["entry_count"] == 2
    assert data["computed_stats"]["weighted_average_rating"] == pytest.approx(7.88)
    assert [e["title"] for e in data["entries"]] == ["The Matrix", "The Matrix Reloaded"]

    again = await api.post("/api/verdict", json=verdict_request_body())
    assert again.status_code == 200
    assert again.json()["cached"] is True
    assert len(fake.messages.calls) == 1


async def test_fenced_json_is_accepted(app, api, settings):
    fenced = "```json\n" + json.dumps(VALID_VERDICT) + "\n```"
    service, _, _ = make_service(settings, [fenced])
    wire(app, service=service)

    response = await api.post("/api/verdict", json=verdict_request_body())
    assert response.status_code == 200
    assert response.json()["verdict"]["score"] == 4.0


async def test_invalid_json_is_retried_once(app, api, settings):
    service, fake, _ = make_service(
        settings, ["I think it is pretty good!", json.dumps(VALID_VERDICT)]
    )
    wire(app, service=service)

    response = await api.post("/api/verdict", json=verdict_request_body())
    assert response.status_code == 200
    assert len(fake.messages.calls) == 2

    repair_messages = fake.messages.calls[1]["messages"]
    assert len(repair_messages) == 3
    assert repair_messages[1]["role"] == "assistant"
    assert "ONLY the JSON object" in repair_messages[2]["content"]


async def test_schema_violation_is_retried(app, api, settings):
    bad_score = dict(VALID_VERDICT, score=4.3)
    service, fake, _ = make_service(
        settings, [json.dumps(bad_score), json.dumps(VALID_VERDICT)]
    )
    wire(app, service=service)

    response = await api.post("/api/verdict", json=verdict_request_body())
    assert response.status_code == 200
    assert len(fake.messages.calls) == 2


async def test_double_failure_returns_502(app, api, settings):
    service, fake, _ = make_service(settings, ["nope", "still nope"])
    wire(app, service=service)

    response = await api.post("/api/verdict", json=verdict_request_body())
    assert response.status_code == 502
    assert len(fake.messages.calls) == 2


async def test_missing_api_key_returns_503(app, api, settings):
    service = VerdictService(
        type(settings)(
            tmdb_token="test-token",
            anthropic_api_key="",
            anthropic_model=settings.anthropic_model,
            allowed_origins=settings.allowed_origins,
        ),
        MemoryCache(),
    )
    wire(app, service=service)

    response = await api.post("/api/verdict", json=verdict_request_body())
    assert response.status_code == 503


async def test_verdict_rate_limit(app, api, settings):
    service, _, _ = make_service(settings, [json.dumps(VALID_VERDICT)])
    wire(app, service=service, limit=2)

    first = await api.post("/api/verdict", json=verdict_request_body())
    second = await api.post("/api/verdict", json=verdict_request_body())
    third = await api.post("/api/verdict", json=verdict_request_body())

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
    assert third.headers["retry-after"] == "60"


async def test_concurrent_requests_share_one_model_call(settings):
    service, fake, cache = make_service(settings, [json.dumps(VALID_VERDICT)])
    request = VerdictRequest(**verdict_request_body())

    first, second = await asyncio.gather(service.evaluate(request), service.evaluate(request))

    assert len(fake.messages.calls) == 1
    assert first.verdict.score == second.verdict.score == 4.0
    assert await cache.get("movie:603") is not None


async def test_empty_entries_are_rejected(app, api, settings):
    service, _, _ = make_service(settings, [json.dumps(VALID_VERDICT)])
    wire(app, service=service)
    body = verdict_request_body()
    body["entries"] = []
    response = await api.post("/api/verdict", json=body)
    assert response.status_code == 422


async def test_upstream_rejection_logs_reason_but_hides_it(app, api, settings, caplog):
    import anthropic
    import httpx

    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.BadRequestError(
        "Your credit balance is too low to access the Anthropic API.",
        response=httpx.Response(400, request=request),
        body=None,
    )

    class Rejecting:
        async def create(self, **kwargs):
            raise error

    service = VerdictService(settings, MemoryCache())
    service._client = type("Client", (), {"messages": Rejecting()})()  # type: ignore[assignment]
    wire(app, service=service)

    with caplog.at_level("ERROR", logger="app.verdict"):
        response = await api.post("/api/verdict", json=verdict_request_body())

    assert response.status_code == 502
    assert response.json()["detail"] == "The rating engine could not process this title"
    assert "credit balance is too low" in caplog.text
