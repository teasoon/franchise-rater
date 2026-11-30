"""Pydantic models for search and franchise responses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

MediaType = Literal["movie", "tv"]
Trend = Literal["improving", "declining", "flat"]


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
