from __future__ import annotations

import asyncio
import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Response

from ..deps import get_tmdb_client
from ..schemas import Entry, FranchiseRef, FranchiseResponse, MediaType
from ..stats import compute_stats
from ..tmdb import (
    TMDBClient,
    TMDBError,
    letterboxd_url,
    poster_url,
    rating_or_none,
    year_from,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["franchise"])

MAX_ENTRIES = 40
DETAIL_CONCURRENCY = 8


@router.get("/franchise/{media_type}/{tmdb_id}", response_model=FranchiseResponse)
async def get_franchise(
    media_type: MediaType,
    response: Response,
    tmdb_id: int = Path(gt=0, le=10_000_000),
    tmdb: TMDBClient = Depends(get_tmdb_client),
) -> FranchiseResponse:
    response.headers["Cache-Control"] = "public, max-age=60"
    try:
        if media_type == "movie":
            return await asyncio.wait_for(_movie_franchise(tmdb, tmdb_id), timeout=25)
        return await asyncio.wait_for(_tv_franchise(tmdb, tmdb_id), timeout=25)
    except asyncio.TimeoutError as exc:
        raise HTTPException(status_code=504, detail="Franchise data took too long to load") from exc


# ------------------------------------------------------------------ movies


async def _movie_franchise(tmdb: TMDBClient, movie_id: int) -> FranchiseResponse:
    root = await tmdb.movie(movie_id)
    title = str(root.get("title") or root.get("name") or "Untitled")
    collection = root.get("belongs_to_collection")

    franchise: FranchiseRef | None = None
    entries: list[Entry]

    if collection and collection.get("id"):
        collection_id = int(collection["id"])
        parts_data: list[dict] = []
        try:
            parts_data = (await tmdb.collection(collection_id)).get("parts") or []
        except TMDBError as exc:
            logger.warning("Collection %s unavailable: %s", collection_id, exc.message)

        if parts_data:
            ordered = sorted(
                (p for p in parts_data if p.get("id")),
                key=lambda p: (p.get("release_date") or "9999-99-99"),
            )[:MAX_ENTRIES]
            entries = await _load_movie_entries(tmdb, ordered)
            franchise = FranchiseRef(
                id=collection_id,
                name=str(collection.get("name") or "Collection"),
            )
        else:
            entries = [_movie_entry(root)]
    else:
        entries = [_movie_entry(root)]

    return FranchiseResponse(
        id=movie_id,
        media_type="movie",
        title=title,
        year=year_from(root.get("release_date")),
        poster_url=poster_url(root.get("poster_path")),
        letterboxd_url=letterboxd_url("movie", title),
        franchise=franchise,
        entries=entries,
        stats=compute_stats(entries),
    )


async def _load_movie_entries(tmdb: TMDBClient, parts: list[dict]) -> list[Entry]:
    semaphore = asyncio.Semaphore(DETAIL_CONCURRENCY)

    async def load(part: dict) -> Entry:
        async with semaphore:
            try:
                detail = await tmdb.movie(int(part["id"]))
            except TMDBError:
                detail = part  # keep the entry, just without runtime
            return _movie_entry(detail)

    entries = await asyncio.gather(*(load(part) for part in parts))
    entries.sort(key=lambda e: (e.year or 9999, e.id))
    return entries


def _safe_int(value: object, default: int = 0) -> int:
    """Parse optional upstream numeric fields without failing a whole franchise."""
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def _movie_entry(data: dict) -> Entry:
    runtime = _safe_int(data.get("runtime"), 0)
    title = str(data.get("title") or data.get("name") or "Untitled")
    return Entry(
        id=_safe_int(data.get("id")),
        title=title,
        year=year_from(data.get("release_date")),
        rating=rating_or_none(data.get("vote_average")),
        vote_count=max(0, _safe_int(data.get("vote_count"))),
        runtime=runtime if runtime > 0 else None,
        poster_url=poster_url(data.get("poster_path")),
        letterboxd_url=letterboxd_url("movie", title),
    )


# ---------------------------------------------------------------------- tv


async def _tv_franchise(tmdb: TMDBClient, tv_id: int) -> FranchiseResponse:
    root = await tmdb.tv(tv_id)
    title = str(root.get("name") or root.get("original_name") or "Untitled")
    fallback_runtime = _first_runtime(root.get("episode_run_time"))
    show_url = letterboxd_url("tv", title)

    seasons = [
        s
        for s in (root.get("seasons") or [])
        if isinstance(s, dict)
        and _safe_int(s.get("season_number")) > 0
        and _safe_int(s.get("episode_count")) > 0
    ]
    seasons.sort(key=lambda s: _safe_int(s.get("season_number")))
    seasons = seasons[:MAX_ENTRIES]

    semaphore = asyncio.Semaphore(DETAIL_CONCURRENCY)

    async def load(season: dict) -> tuple[dict, dict | None]:
        async with semaphore:
            try:
                return season, await tmdb.season(tv_id, _safe_int(season.get("season_number")))
            except (TMDBError, KeyError, TypeError, ValueError):
                return season, None

    loaded = await asyncio.gather(*(load(season) for season in seasons))
    entries = [
        _season_entry(tv_id, show_url, season, detail, fallback_runtime)
        for season, detail in loaded
    ]
    entries.sort(key=lambda e: (e.year or 9999, e.id))

    return FranchiseResponse(
        id=tv_id,
        media_type="tv",
        title=title,
        year=year_from(root.get("first_air_date")),
        poster_url=poster_url(root.get("poster_path")),
        letterboxd_url=show_url,
        franchise=None,
        entries=entries,
        stats=compute_stats(entries),
    )


def _season_entry(
    tv_id: int,
    show_url: str,
    season: dict,
    detail: dict | None,
    fallback_runtime: int | None,
) -> Entry:
    number = _safe_int(season.get("season_number"))
    source = detail or {}
    episodes = source.get("episodes") or []
    runtimes = [
        _safe_int(ep.get("runtime"))
        for ep in episodes
        if isinstance(ep, dict) and _safe_int(ep.get("runtime")) > 0
    ]
    if runtimes:
        runtime: int | None = sum(runtimes)
    else:
        episode_count = _safe_int(season.get("episode_count"))
        runtime = episode_count * fallback_runtime if fallback_runtime and episode_count else None

    episode_count = len(episodes) or _safe_int(season.get("episode_count")) or None
    raw_id = source.get("id") or season.get("id") or (tv_id * 100 + number)
    episode_votes = sum(
        max(0, _safe_int(ep.get("vote_count"))) for ep in episodes if isinstance(ep, dict)
    )

    return Entry(
        id=_safe_int(raw_id, tv_id * 100 + number),
        title=str(season.get("name") or f"Season {number}"),
        year=year_from(source.get("air_date") or season.get("air_date")),
        rating=rating_or_none(source.get("vote_average") or season.get("vote_average")),
        vote_count=max(0, _safe_int(
            source.get("vote_count") or season.get("vote_count") or episode_votes or 0
        )),
        runtime=runtime,
        episode_count=episode_count,
        poster_url=poster_url(source.get("poster_path") or season.get("poster_path")),
        letterboxd_url=show_url,
    )


def _first_runtime(values: object) -> int | None:
    if not isinstance(values, list):
        return None
    for value in values:
        try:
            runtime = int(value)
        except (TypeError, ValueError):
            continue
        if runtime > 0:
            return runtime
    return None
