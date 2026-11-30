"""Pydantic models for every request, response and the Claude verdict."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MediaType = Literal["movie", "tv"]
Trend = Literal["improving", "declining", "flat"]
Confidence = Literal["low", "medium", "high"]


# ---------------------------------------------------------------- search


class SearchResult(BaseModel):
    id: int
    media_type: MediaType
    title: str
    year: int | None = None
    poster_url: str | None = None
    rating: float | None = None
    vote_count: int = 0


class SearchResponse(BaseModel):
    query: str
    page: int
    results: list[SearchResult]


# ------------------------------------------------------------- franchise


class Entry(BaseModel):
    id: int
    title: str = Field(min_length=1, max_length=200)
    year: int | None = None
    rating: float | None = Field(default=None, ge=0, le=10)
    vote_count: int = Field(default=0, ge=0)
    runtime: int | None = Field(default=None, ge=0, le=20000)
    episode_count: int | None = Field(default=None, ge=0, le=2000)
    poster_url: str | None = None
    letterboxd_url: str | None = None


class RankedEntry(BaseModel):
    id: int
    title: str
    rating: float


class Stats(BaseModel):
    entry_count: int
    weighted_average_rating: float | None = None
    unweighted_average_rating: float | None = None
    total_runtime_minutes: int = 0
    total_runtime_hours: float = 0.0
    rating_per_hour: float | None = None
    trend: Trend = "flat"
    trend_slope: float = 0.0
    best_entry: RankedEntry | None = None
    worst_entry: RankedEntry | None = None


class FranchiseRef(BaseModel):
    id: int
    name: str


class FranchiseResponse(BaseModel):
    id: int
    media_type: MediaType
    title: str
    year: int | None = None
    poster_url: str | None = None
    letterboxd_url: str | None = None
    franchise: FranchiseRef | None = None
    entries: list[Entry]
    stats: Stats


# --------------------------------------------------------------- verdict


ShortTitle = Annotated[str, Field(min_length=1, max_length=120)]


class VerdictPayload(BaseModel):
    """Exactly the JSON contract we ask Claude to return."""

    model_config = ConfigDict(extra="forbid")

    score: float = Field(ge=1, le=5, multiple_of=0.5)
    verdict: str = Field(min_length=2, max_length=80)
    reasoning: str = Field(min_length=40, max_length=900)
    best_entries: list[ShortTitle] = Field(default_factory=list, max_length=3)
    skip: list[ShortTitle] = Field(default_factory=list, max_length=3)
    confidence: Confidence

    @field_validator("verdict", "reasoning")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class VerdictRequest(BaseModel):
    id: int = Field(gt=0)
    media_type: MediaType
    title: str = Field(min_length=1, max_length=200)
    entries: list[Entry] = Field(min_length=1, max_length=50)
    # Accepted for API compatibility; the server always recomputes stats.
    stats: Stats | None = None


class VerdictResponse(BaseModel):
    id: int
    media_type: MediaType
    cached: bool = False
    model: str
    generated_at: datetime
    verdict: VerdictPayload
