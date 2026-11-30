"""Verdict cache: in-process for local dev, Cosmos DB in Azure, null fallback."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Protocol, runtime_checkable

from .config import Settings

logger = logging.getLogger(__name__)


@runtime_checkable
class CacheBackend(Protocol):
    name: str

    async def get(self, key: str) -> dict[str, Any] | None: ...

    async def set(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None: ...

    async def close(self) -> None: ...


class MemoryCache:
    """Process-local cache. Lost on restart and per-worker; fine for local dev."""

    name = "memory"

    def __init__(self, max_entries: int = 2000) -> None:
        self._data: dict[str, tuple[float, dict[str, Any]]] = {}
        self._max = max_entries

    async def get(self, key: str) -> dict[str, Any] | None:
        item = self._data.get(key)
        if item is None:
            return None
        expires_at, value = item
        if expires_at < time.monotonic():
            self._data.pop(key, None)
            return None
        return value

    async def set(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        if len(self._data) >= self._max:
            # Drop the entry closest to expiry; cheap and good enough.
            oldest = min(self._data, key=lambda k: self._data[k][0])
            self._data.pop(oldest, None)
        self._data[key] = (time.monotonic() + ttl_seconds, value)

    async def close(self) -> None:
        self._data.clear()


class NullCache:
    name = "none"

    async def get(self, key: str) -> dict[str, Any] | None:
        return None

    async def set(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        return None

    async def close(self) -> None:
        return None


class CosmosCache:
    """Cosmos DB cache with per-item TTL. Degrades to no-cache on any failure."""

    name = "cosmos"

    def __init__(
        self,
        endpoint: str,
        key: str,
        database: str,
        container: str,
        *,
        timeout: float = 3.0,
    ) -> None:
        # Imported lazily so local dev never needs the Azure SDK configured.
        from azure.cosmos.aio import CosmosClient
        from azure.identity.aio import DefaultAzureCredential

        credential: Any
        self._credential = None
        if key:
            credential = key
        else:
            self._credential = DefaultAzureCredential()
            credential = self._credential

        self._client = CosmosClient(endpoint, credential=credential)
        # No control-plane calls: infra/deploy.sh provisions the database and
        # container, so the app only needs the data-plane role.
        self._container_client = (
            self._client.get_database_client(database).get_container_client(container)
        )
        self._timeout = timeout
        self._retry_at = 0.0

    async def close(self) -> None:
        try:
            await self._client.close()
        finally:
            if self._credential is not None:
                await self._credential.close()

    def _container(self):
        if time.monotonic() < self._retry_at:
            return None
        return self._container_client

    def _degrade(self, exc: Exception) -> None:
        # Stop hammering an unreachable account; retry after a cool-down.
        self._retry_at = time.monotonic() + 60
        logger.warning("Cosmos unavailable, continuing without cache: %s", exc)

    async def get(self, key: str) -> dict[str, Any] | None:
        container = self._container()
        if container is None:
            return None
        try:
            item = await asyncio.wait_for(
                container.read_item(item=key, partition_key=key), timeout=self._timeout
            )
        except Exception as exc:  # noqa: BLE001 - includes 404s
            if getattr(exc, "status_code", None) != 404:
                self._degrade(exc)
            return None
        payload = item.get("payload") if isinstance(item, dict) else None
        return payload if isinstance(payload, dict) else None

    async def set(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        container = self._container()
        if container is None:
            return None
        body = {
            "id": key,
            "payload": value,
            "ttl": max(60, int(ttl_seconds)),
            "cached_at": time.time(),
        }
        try:
            await asyncio.wait_for(container.upsert_item(body=body), timeout=self._timeout)
        except Exception as exc:  # noqa: BLE001
            self._degrade(exc)
        return None


def build_cache(settings: Settings) -> CacheBackend:
    if settings.cache_backend == "cosmos":
        if not settings.cosmos_endpoint:
            logger.warning("CACHE_BACKEND=cosmos but COSMOS_ENDPOINT is unset; caching disabled")
            return NullCache()
        try:
            return CosmosCache(
                endpoint=settings.cosmos_endpoint,
                key=settings.cosmos_key,
                database=settings.cosmos_database,
                container=settings.cosmos_container,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not initialise Cosmos cache; caching disabled: %s", exc)
            return NullCache()
    return MemoryCache()
