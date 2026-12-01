from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from ..deps import get_tmdb_client
from ..schemas import SearchResponse, SearchResult
from ..tmdb import TMDBClient, poster_url, rating_or_none, year_from

router = APIRouter(prefix="/api", tags=["search"])

MAX_RESULTS = 20


def _safe_int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return default


@router.get("/search", response_model=SearchResponse)
async def search(
    response: Response,
    q: str = Query(..., min_length=1, max_length=120),
    page: int = Query(1, ge=1, le=5),
    tmdb: TMDBClient = Depends(get_tmdb_client),
) -> SearchResponse:
    query = q.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Search query cannot be empty")

    raw = await tmdb.search_multi(query, page)
    results: list[SearchResult] = []
    seen: set[tuple[str, int]] = set()

    for item in raw:
        media_type = item.get("media_type")
        if media_type not in ("movie", "tv"):
            continue  # skip people and malformed rows
        try:
            item_id = int(item["id"])
        except (KeyError, TypeError, ValueError):
            continue
        title = item.get("title") or item.get("name")
        if not title:
            continue
        key = (media_type, item_id)
        if key in seen:
            continue
        seen.add(key)
        results.append(
            SearchResult(
                id=item_id,
                media_type=media_type,
                title=str(title),
                year=year_from(item.get("release_date") or item.get("first_air_date")),
                poster_url=poster_url(item.get("poster_path")),
                rating=rating_or_none(item.get("vote_average")),
                vote_count=max(0, _safe_int(item.get("vote_count"))),
            )
        )

    response.headers["Cache-Control"] = "public, max-age=120"
    return SearchResponse(query=query, page=page, results=results[:MAX_RESULTS])
