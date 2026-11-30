"""Claude verdict generation: rubric prompt, strict validation, one repair retry."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

import anthropic
from pydantic import ValidationError

from .cache import CacheBackend
from .config import Settings
from .schemas import Entry, VerdictPayload, VerdictRequest, VerdictResponse
from .stats import compute_stats

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a movie and franchise rating engine. You receive JSON data (ratings, vote counts, runtimes, years). Judge how worth the viewer's time it is. Weigh average rating (discount entries with few votes), runtime vs quality (high rating + long runtime is fine, low rating + long runtime is a heavy penalty), consistency across the franchise, and total time commitment. Use ONLY the data provided. If data is thin, say so and lower confidence. Respond with JSON only:
{score (1-5, half points allowed), verdict (short phrase), reasoning (2-3 sentences), best_entries, skip, confidence (low|medium|high)}

Return exactly one JSON object with these keys:
- score: number from 1 to 5 in 0.5 steps
- verdict: short phrase, at most 60 characters
- reasoning: 2-3 sentences, at most 700 characters
- best_entries: up to 3 exact titles copied from the data (may be empty)
- skip: up to 3 exact titles copied from the data (may be empty)
- confidence: "low", "medium", or "high"

No markdown, no code fences, no extra keys, no commentary."""


class VerdictError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class VerdictService:
    def __init__(self, settings: Settings, cache: CacheBackend) -> None:
        self._settings = settings
        self._cache = cache
        self._client: anthropic.AsyncAnthropic | None = None
        # Concurrent identical requests share one paid Claude call.
        self._inflight: dict[str, asyncio.Task[VerdictResponse]] = {}

    async def evaluate(self, request: VerdictRequest) -> VerdictResponse:
        key = f"{request.media_type}:{request.id}"

        cached = await self._cache.get(key)
        if cached:
            try:
                return VerdictResponse.model_validate(cached).model_copy(update={"cached": True})
            except ValidationError:
                logger.warning("Discarding stale cached verdict with old schema (%s)", key)

        task = self._inflight.get(key)
        if task is None:
            task = asyncio.create_task(self._evaluate_and_cache(request, key))
            self._inflight[key] = task
            task.add_done_callback(lambda _task, k=key: self._inflight.pop(k, None))

        return (await task).model_copy(update={"cached": False})

    async def _evaluate_and_cache(
        self, request: VerdictRequest, key: str
    ) -> VerdictResponse:
        stats = compute_stats(request.entries)
        verdict = await self._generate(_build_prompt(request, stats))
        result = VerdictResponse(
            id=request.id,
            media_type=request.media_type,
            model=self._settings.anthropic_model,
            generated_at=datetime.now(timezone.utc),
            verdict=verdict,
        )
        try:
            await self._cache.set(
                key,
                result.model_dump(mode="json"),
                self._settings.verdict_ttl_seconds,
            )
        except Exception as exc:  # noqa: BLE001 - caching must never fail a request
            logger.warning("Could not cache verdict %s: %s", key, exc)
        return result

    async def _generate(self, prompt: str) -> VerdictPayload:
        messages: list[dict[str, Any]] = [{"role": "user", "content": prompt}]
        last_error: Exception | None = None

        for attempt in range(2):
            raw = await self._complete(messages)
            try:
                return VerdictPayload.model_validate(_load_json(raw))
            except (ValueError, ValidationError) as exc:
                last_error = exc
                logger.warning("Invalid verdict JSON (attempt %d): %s", attempt + 1, exc)
                if attempt == 0:
                    messages = messages + [
                        {"role": "assistant", "content": raw[:4000]},
                        {
                            "role": "user",
                            "content": (
                                "That reply was rejected because it did not match the schema "
                                f"({_brief(exc)}). Reply again with ONLY the JSON object, "
                                "no code fences and no commentary."
                            ),
                        },
                    ]

        raise VerdictError("The rating engine returned an invalid verdict", 502) from last_error

    async def _complete(self, messages: list[dict[str, Any]]) -> str:
        client = self._get_client()
        try:
            message = await client.messages.create(
                model=self._settings.anthropic_model,
                max_tokens=700,
                temperature=0.2,
                system=SYSTEM_PROMPT,
                messages=messages,  # type: ignore[arg-type]
            )
        except anthropic.APITimeoutError as exc:
            raise VerdictError("The rating engine timed out, try again", 504) from exc
        except anthropic.RateLimitError as exc:
            raise VerdictError("The rating engine is busy, try again shortly", 503) from exc
        except anthropic.AuthenticationError as exc:
            logger.error("Anthropic rejected the API key")
            raise VerdictError("The rating engine is not configured correctly", 503) from exc
        except anthropic.NotFoundError as exc:
            logger.error("Anthropic model %r is unavailable", self._settings.anthropic_model)
            raise VerdictError("The configured rating model is unavailable", 503) from exc
        except anthropic.BadRequestError as exc:
            # Actionable for the operator (billing, bad params) but never shown
            # to end users.
            logger.error(
                "Anthropic rejected the request: %s",
                getattr(exc, "message", None) or type(exc).__name__,
            )
            raise VerdictError("The rating engine could not process this title", 502) from exc
        except anthropic.APIError as exc:
            logger.error(
                "Anthropic API error: %s: %s",
                type(exc).__name__,
                getattr(exc, "message", None) or exc,
            )
            raise VerdictError("The rating engine failed, try again", 502) from exc

        if getattr(message, "stop_reason", None) == "refusal":
            raise VerdictError("The rating engine declined to rate this title", 502)

        text = "".join(
            block.text for block in message.content if getattr(block, "type", "") == "text"
        ).strip()
        if not text:
            raise VerdictError("The rating engine returned an empty response", 502)
        return text

    def _get_client(self) -> anthropic.AsyncAnthropic:
        if self._client is None:
            if not self._settings.anthropic_api_key:
                raise VerdictError("Verdicts are not configured on this server", 503)
            self._client = anthropic.AsyncAnthropic(
                api_key=self._settings.anthropic_api_key,
                timeout=30.0,
                max_retries=1,
            )
        return self._client


def _build_prompt(request: VerdictRequest, stats: Any) -> str:
    ordered = sorted(request.entries, key=lambda e: (e.year is None, e.year or 0))
    entries = [_entry_for_prompt(entry) for entry in ordered]
    data = {
        "title": request.title,
        "media_type": request.media_type,
        "entries": entries,
        "computed_stats": stats.model_dump(exclude_none=True),
        "notes": [
            "Entries are in release order.",
            "runtime_minutes is the total runtime for that entry; for TV seasons it "
            "covers all episodes in the season.",
            "Ratings are TMDB averages out of 10.",
            "Copy titles for best_entries and skip exactly as they appear in entries; "
            "do not paraphrase, translate, or append years.",
            "Entries with a null rating are not yet released: exclude them from "
            "quality averages and trend, but mention them in reasoning.",
            "Discount entries with fewer than 1000 votes when judging quality.",
            "Consistency matters: a single weak entry in an otherwise strong "
            "franchise should be flagged in skip, not dominate the score.",
            "Confidence should be 'low' when fewer than 3 entries have ratings or "
            "any entry has under 1000 votes; 'medium' otherwise; 'high' only when "
            "data is rich and consistent.",
            "reasoning must be 2-3 sentences and at most 700 characters; verdict at "
            "most 60 characters; score uses only 0.5 increments between 1 and 5.",
        ],
    }
    return (
        "Rate this title using only this data. Return JSON only.\n"
        + json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    )


def _entry_for_prompt(entry: Entry) -> dict[str, Any]:
    return {
        "title": entry.title,
        "year": entry.year,
        "rating": entry.rating,
        "vote_count": entry.vote_count,
        "runtime_minutes": entry.runtime,
        "episodes": entry.episode_count,
    }


def _load_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("no JSON object found")
    parsed = json.loads(text[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("expected a JSON object")
    return parsed


def _brief(error: Exception) -> str:
    return str(error).replace("\n", " ")[:240]
