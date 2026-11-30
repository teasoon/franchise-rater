from __future__ import annotations

import httpx

from .conftest import make_tmdb, wire

MATRIX_ROOT = {
    "id": 603,
    "title": "The Matrix",
    "release_date": "1999-03-30",
    "poster_path": "/matrix.jpg",
    "vote_average": 8.2,
    "vote_count": 25000,
    "runtime": 136,
    "belongs_to_collection": {"id": 2344, "name": "The Matrix Collection"},
}

MATRIX_ENTRIES = {
    603: MATRIX_ROOT,
    604: {
        "id": 604,
        "title": "The Matrix Reloaded",
        "release_date": "2003-05-15",
        "poster_path": "/reloaded.jpg",
        "vote_average": 7.2,
        "vote_count": 12000,
        "runtime": 138,
    },
    605: {
        "id": 605,
        "title": "The Matrix Revolutions",
        "release_date": "2003-11-05",
        "poster_path": None,
        "vote_average": 6.7,
        "vote_count": 11000,
        "runtime": 129,
    },
}

COLLECTION = {
    "id": 2344,
    "name": "The Matrix Collection",
    "parts": [
        {"id": 605, "title": "The Matrix Revolutions", "release_date": "2003-11-05", "vote_average": 6.7, "vote_count": 11000},
        {"id": 603, "title": "The Matrix", "release_date": "1999-03-30", "vote_average": 8.2, "vote_count": 25000},
        {"id": 604, "title": "The Matrix Reloaded", "release_date": "2003-05-15", "vote_average": 7.2, "vote_count": 12000},
    ],
}


def movie_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/3/collection/2344":
        return httpx.Response(200, json=COLLECTION)
    if path.startswith("/3/movie/"):
        movie_id = int(path.rsplit("/", 1)[1])
        if movie_id in MATRIX_ENTRIES:
            return httpx.Response(200, json=MATRIX_ENTRIES[movie_id])
        return httpx.Response(404, json={"status_message": "not found"})
    return httpx.Response(404, json={})


async def test_movie_franchise_returns_collection_in_release_order(app, api):
    wire(app, tmdb=make_tmdb(movie_handler))
    response = await api.get("/api/franchise/movie/603")

    assert response.status_code == 200
    assert response.headers["cache-control"].startswith("public")
    body = response.json()

    assert body["title"] == "The Matrix"
    assert body["franchise"] == {"id": 2344, "name": "The Matrix Collection"}
    assert body["letterboxd_url"] == "https://letterboxd.com/film/the-matrix/"
    assert [e["title"] for e in body["entries"]] == [
        "The Matrix",
        "The Matrix Reloaded",
        "The Matrix Revolutions",
    ]
    assert [e["runtime"] for e in body["entries"]] == [136, 138, 129]
    assert body["stats"]["total_runtime_minutes"] == 403
    assert body["stats"]["trend"] == "declining"
    assert body["stats"]["best_entry"]["title"] == "The Matrix"
    assert body["stats"]["worst_entry"]["title"] == "The Matrix Revolutions"


async def test_standalone_movie_returns_single_entry(app, api):
    standalone = {
        "id": 77,
        "title": "Memento",
        "release_date": "2000-10-11",
        "vote_average": 8.2,
        "vote_count": 14000,
        "runtime": 113,
        "belongs_to_collection": None,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/3/movie/77":
            return httpx.Response(200, json=standalone)
        return httpx.Response(404, json={})

    wire(app, tmdb=make_tmdb(handler))
    response = await api.get("/api/franchise/movie/77")

    assert response.status_code == 200
    body = response.json()
    assert body["franchise"] is None
    assert len(body["entries"]) == 1
    assert body["entries"][0]["runtime"] == 113
    assert body["stats"]["entry_count"] == 1


async def test_missing_title_returns_404(app, api):
    wire(app, tmdb=make_tmdb(movie_handler))
    response = await api.get("/api/franchise/movie/999")
    assert response.status_code == 404


async def test_failed_part_detail_still_returns_entry(app, api):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/3/collection/2344":
            return httpx.Response(200, json=COLLECTION)
        if request.url.path == "/3/movie/604":
            return httpx.Response(500, json={})
        return movie_handler(request)

    wire(app, tmdb=make_tmdb(handler))
    response = await api.get("/api/franchise/movie/603")

    assert response.status_code == 200
    entries = {e["id"]: e for e in response.json()["entries"]}
    assert entries[604]["runtime"] is None
    assert entries[604]["rating"] == 7.2


TV_ROOT = {
    "id": 136315,
    "name": "The Bear",
    "first_air_date": "2022-06-23",
    "poster_path": "/bear.jpg",
    "episode_run_time": [30],
    "seasons": [
        {"id": 900, "season_number": 0, "name": "Specials", "episode_count": 2, "air_date": "2022-01-01"},
        {"id": 901, "season_number": 1, "name": "Season 1", "episode_count": 8, "air_date": "2022-06-23", "vote_average": 8.0},
        {"id": 902, "season_number": 2, "name": "Season 2", "episode_count": 10, "air_date": "2023-06-22", "vote_average": 7.5},
    ],
}

SEASON_ONE = {
    "id": 901,
    "air_date": "2022-06-23",
    "vote_average": 8.0,
    "vote_count": 500,
    "episodes": [{"runtime": 30, "vote_average": 8.0} for _ in range(8)],
}

SEASON_TWO = {
    "id": 902,
    "air_date": "2023-06-22",
    "vote_average": 7.5,
    "episodes": [
        {"runtime": 32, "vote_average": 7.5, "vote_count": 5} for _ in range(10)
    ],
}


def tv_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/3/tv/136315":
        return httpx.Response(200, json=TV_ROOT)
    if path == "/3/tv/136315/season/1":
        return httpx.Response(200, json=SEASON_ONE)
    if path == "/3/tv/136315/season/2":
        return httpx.Response(200, json=SEASON_TWO)
    return httpx.Response(404, json={})


async def test_tv_show_returns_seasons_without_specials(app, api):
    wire(app, tmdb=make_tmdb(tv_handler))
    response = await api.get("/api/franchise/tv/136315")

    assert response.status_code == 200
    body = response.json()
    assert body["media_type"] == "tv"
    assert body["franchise"] is None
    assert len(body["entries"]) == 2
    first, second = body["entries"]
    assert first["title"] == "Season 1"
    assert first["runtime"] == 240
    assert first["episode_count"] == 8
    assert first["letterboxd_url"] == "https://letterboxd.com/tv/the-bear/"
    assert second["runtime"] == 320
    assert second["vote_count"] == 50  # summed from episodes when TMDB omits it
    assert body["stats"]["total_runtime_minutes"] == 560
    assert body["stats"]["trend"] == "declining"


async def test_invalid_media_type_is_rejected(app, api):
    wire(app, tmdb=make_tmdb(tv_handler))
    response = await api.get("/api/franchise/book/136315")
    assert response.status_code == 422


async def test_non_positive_id_is_rejected(app, api):
    wire(app, tmdb=make_tmdb(tv_handler))
    response = await api.get("/api/franchise/tv/0")
    assert response.status_code == 422


def test_malformed_optional_movie_numbers_do_not_break_entry_conversion():
    from app.routers.franchise import _movie_entry

    entry = _movie_entry({
        "id": 123,
        "title": "Odd Metadata",
        "runtime": "not-a-number",
        "vote_count": "unknown",
        "vote_average": "not-a-rating",
    })

    assert entry.id == 123
    assert entry.runtime is None
    assert entry.vote_count == 0
    assert entry.rating is None


def test_malformed_optional_episode_numbers_do_not_break_season_conversion():
    from app.routers.franchise import _season_entry

    entry = _season_entry(
        999,
        "https://letterboxd.com/tv/example/",
        {"season_number": 1, "name": "Season 1", "episode_count": 2},
        {"episodes": [{"runtime": "bad", "vote_count": "bad"}]},
        None,
    )

    assert entry.runtime is None
    assert entry.vote_count == 0
