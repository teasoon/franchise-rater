"""Environment-driven settings. No secrets ever live in source."""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()


def _origins_env() -> tuple[str, ...]:
    raw = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return tuple(o.strip().rstrip("/") for o in raw.split(",") if o.strip())


class Settings:  # kept as a plain class for easy test construction
    def __init__(
        self,
        tmdb_token: str = "",
        allowed_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173"),
    ) -> None:
        self.tmdb_token = tmdb_token.strip() if isinstance(tmdb_token, str) else tmdb_token
        self.allowed_origins = allowed_origins

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            tmdb_token=os.getenv("TMDB_TOKEN", "").strip(),
            allowed_origins=_origins_env(),
        )
