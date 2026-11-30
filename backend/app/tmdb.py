"""Async TMDB client: retries, 429 handling, small in-process TTL cache."""

from __future__ import annotations

import asyncio
import logging
import re
import time
import unicodedata
from collections import OrderedDict
from typing import Any
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

TMDB_BASE = "https://api.themoviedb.org/3"
IMAGE_BASE = "https://image.tmdb.org/t/p/w342"


class TMDBError(Exception):
    """Upstream failure already translated into an API-friendly status."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class TMDBNotFound(TMDBError):
    def __init__(self, message: str = "Title not found on TMDB") -> None:
        super().__init__(message, 404)


class TTLDict:
    """Tiny bounded TTL cache for TMDB GETs (cuts repeat calls and cost)."""

    def __init__(self, ttl: float = 86400.0, max_entries: int = 1000) -> None:
        self._ttl = ttl
        self._max = max_entries
        self._data: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def get(self, key: str) -> Any | None:
        item = self._data.get(key)
        if item is None:
            return None
        expires, value = item
        if expires < time.monotonic():
            self._data.pop(key, None)
            return None
        self._data.move_to_end(key)
        return value

    def set(self, key: str, value: Any) -> None:
        self._data[key] = (time.monotonic() + self._ttl, value)
        self._data.move_to_end(key)
        while len(self._data) > self._max:
            self._data.popitem(last=False)


class TMDBClient:
    def __init__(
        self,
        token: str,
        client: httpx.AsyncClient | None = None,
        *,
        timeout: float = 10.0,
        retry_delay: float = 0.3,
    ) -> None:
        self._token = token
        self._http = client or httpx.AsyncClient(timeout=timeout)
        self._owns_client = client is None
        self._retry_delay = retry_delay
        self._cache = TTLDict()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._http.aclose()

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self._token:
            raise TMDBError("TMDB is not configured on this server", 503)

        cache_key = path + "?" + "&".join(f"{k}={v}" for k, v in sorted((params or {}).items()))
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        url = f"{TMDB_BASE}{path}"
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        }
        last_error: TMDBError | None = None

        for attempt in range(2):
            try:
                response = await self._http.get(url, params=params, headers=headers)
            except httpx.TimeoutException:
                last_error = TMDBError("TMDB timed out", 504)
                continue
            except httpx.HTTPError:
                last_error = TMDBError("Could not reach TMDB", 502)
                continue

            if response.status_code == 429:
                if attempt == 0:
                    await asyncio.sleep(_retry_after(response))
                    continue
                raise TMDBError("TMDB rate limit exceeded, try again shortly", 429)
            if response.status_code in (401, 403):
                # Do not leak token details to the client.
                raise TMDBError("TMDB rejected the server credentials", 503)
            if response.status_code == 404:
                raise TMDBNotFound()
            if response.status_code >= 500:
                last_error = TMDBError("TMDB is unavailable", 502)
                if attempt == 0:
                    await asyncio.sleep(self._retry_delay)
                    continue
                raise last_error
            if response.status_code >= 400:
                raise TMDBError(f"TMDB request failed ({response.status_code})", 502)

            try:
                data = response.json()
            except ValueError as exc:
                raise TMDBError("TMDB returned malformed data", 502) from exc
            if not isinstance(data, dict):
                raise TMDBError("TMDB returned malformed data", 502)
            self._cache.set(cache_key, data)
            return data

        raise last_error or TMDBError("TMDB request failed", 502)

    # ------------------------------------------------------------ lookups

    async def search_multi(self, query: str, page: int = 1) -> list[dict[str, Any]]:
        data = await self._get(
            "/search/multi",
            {"query": query, "page": page, "include_adult": "false"},
        )
        results = data.get("results") or []
        return [r for r in results if isinstance(r, dict)]

    async def movie(self, movie_id: int) -> dict[str, Any]:
        return await self._get(f"/movie/{movie_id}")

    async def collection(self, collection_id: int) -> dict[str, Any]:
        return await self._get(f"/collection/{collection_id}")

    async def tv(self, tv_id: int) -> dict[str, Any]:
        return await self._get(f"/tv/{tv_id}")

    async def season(self, tv_id: int, season_number: int) -> dict[str, Any]:
        return await self._get(f"/tv/{tv_id}/season/{season_number}")


def _retry_after(response: httpx.Response) -> float:
    try:
        return min(max(float(response.headers.get("Retry-After", "1")), 0.0), 2.0)
    except ValueError:
        return 1.0


# --------------------------------------------------------------- helpers


def year_from(date_string: str | None) -> int | None:
    if not date_string or len(date_string) < 4:
        return None
    try:
        year = int(date_string[:4])
    except ValueError:
        return None
    return year if 1880 <= year <= 2100 else None


def poster_url(path: str | None) -> str | None:
    return f"{IMAGE_BASE}{path}" if path else None


def rating_or_none(value: Any) -> float | None:
    try:
        rating = float(value)
    except (TypeError, ValueError):
        return None
    return round(rating, 1) if rating > 0 else None


def slugify(title: str) -> str:
    text = unicodedata.normalize("NFKD", title)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.lower().replace("&", "and")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "unknown"


def letterboxd_url(media_type: str, title: str) -> str:
    """Best-effort deep link. Letterboxd de-dupes slugs (e.g. -2), so it can miss."""
    slug = slugify(title)
    if media_type == "tv":
        return f"https://letterboxd.com/tv/{quote(slug)}/"
    return f"https://letterboxd.com/film/{quote(slug)}/"
