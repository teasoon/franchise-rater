"""Environment-driven settings. No secrets ever live in source."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


def _origins_env() -> tuple[str, ...]:
    raw = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return tuple(o.strip().rstrip("/") for o in raw.split(",") if o.strip())


@dataclass(frozen=True, slots=True)
class Settings:
    tmdb_token: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    allowed_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    cache_backend: str = "memory"
    cosmos_endpoint: str = ""
    cosmos_key: str = ""
    cosmos_database: str = "franchise_rater"
    cosmos_container: str = "verdicts"
    verdict_ttl_seconds: int = 30 * 24 * 3600
    verdict_rate_limit: int = 10
    verdict_entry_cap: int = 50

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            tmdb_token=os.getenv("TMDB_TOKEN", "").strip(),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
            anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5").strip()
            or "claude-sonnet-5-5",
            allowed_origins=_origins_env(),
            cache_backend=os.getenv("CACHE_BACKEND", "memory").strip().lower(),
            cosmos_endpoint=os.getenv("COSMOS_ENDPOINT", "").strip(),
            cosmos_key=os.getenv("COSMOS_KEY", "").strip(),
            cosmos_database=os.getenv("COSMOS_DATABASE", "franchise_rater").strip(),
            cosmos_container=os.getenv("COSMOS_CONTAINER", "verdicts").strip(),
            verdict_ttl_seconds=max(60, _int_env("VERDICT_TTL_SECONDS", 30 * 24 * 3600)),
            verdict_rate_limit=max(1, _int_env("VERDICT_RATE_LIMIT", 10)),
            verdict_entry_cap=50,
        )
