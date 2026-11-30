"""Caching backends. Only an in-memory cache is used now that Cosmos is gone."""

from __future__ import annotations

import time
from typing import Any, Protocol


class CacheBackend(Protocol):
    async def get(self, key: str) -> dict[str, Any] | None: ...
    async def set(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None: ...
    async def close(self) -> None: ...


class MemoryCache:
    def __init__(self) -> None:
        self._store: dict[str, tuple[float, dict[str, Any]]] = {}

    @property
    def name(self) -> str:
        return "memory"

    async def get(self, key: str) -> dict[str, Any] | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            self._store.pop(key, None)
            return None
        return value

    async def set(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        self._store[key] = (time.monotonic() + max(1, ttl_seconds), value)

    async def close(self) -> None:
        self._store.clear()


def build_cache(settings: Any = None) -> CacheBackend:
    return MemoryCache()
