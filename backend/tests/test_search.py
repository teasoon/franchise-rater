from __future__ import annotations

import httpx

from .conftest import make_tmdb, wire

SEARCH_PAYLOAD = {
    "page": 1,
    "results": [
        {
            "id": 438631,
            "media_type": "movie",
            "title": "Dune",
            "release_date": "2021-09-15",
            "poster_path": "/dune.jpg",
            "vote_average": 7.8,
            "vote_count": 12431,
        },
        {
            "id": 100088,
            "media_type": "tv",
            "name": "Dune: Prophecy",
            "first_air_date": "2024-11-17",
            "poster_path": None,
            "vote_average": 7.1,
            "vote_count": 300,
        },
        {"id": 12345, "media_type": "person", "name": "Denis Villeneuve"},
    ],
}


async def test_search_maps_movies_and_tv_and_skips_people(app, api):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["auth"] = request.headers.get("authorization")
        seen["query"] = request.url.params.get("query")
        return httpx.Response(200, json=SEARCH_PAYLOAD)

    wire(app, tmdb=make_tmdb(handler))
    response = await api.get("/api/search", params={"q": "dune"})

    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "dune"
    assert len(body["results"]) == 2
    first, second = body["results"]
    assert first == {
        "id": 438631,
        "media_type": "movie",
        "title": "Dune",
        "year": 2021,
        "poster_url": "https://image.tmdb.org/t/p/w342/dune.jpg",
        "rating": 7.8,
        "vote_count": 12431,
    }
    assert second["media_type"] == "tv"
    assert second["year"] == 2024
    assert second["poster_url"] is None
    assert seen["path"] == "/3/search/multi"
    assert seen["auth"] == "Bearer test-token"
    assert seen["query"] == "dune"


async def test_blank_query_is_rejected(app, api):
    wire(app, tmdb=make_tmdb(lambda request: httpx.Response(200, json={"results": []})))
    response = await api.get("/api/search", params={"q": "   "})
    assert response.status_code == 400


async def test_query_length_is_validated(app, api):
    wire(app, tmdb=make_tmdb(lambda request: httpx.Response(200, json={"results": []})))
    response = await api.get("/api/search", params={"q": "x" * 121})
    assert response.status_code == 422


async def test_auth_failure_does_not_leak_details(app, api):
    wire(app, tmdb=make_tmdb(lambda request: httpx.Response(401, json={"status_message": "bad token"})))
    response = await api.get("/api/search", params={"q": "dune"})
    assert response.status_code == 503
    assert "bad token" not in response.text


async def test_rate_limit_is_retried_then_reported(app, api):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, headers={"Retry-After": "0"}, json={})

    wire(app, tmdb=make_tmdb(handler))
    response = await api.get("/api/search", params={"q": "dune"})
    assert response.status_code == 429
    assert calls["n"] == 2


async def test_transient_500_is_retried(app, api):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(500, json={})
        return httpx.Response(200, json=SEARCH_PAYLOAD)

    wire(app, tmdb=make_tmdb(handler))
    response = await api.get("/api/search", params={"q": "dune"})
    assert response.status_code == 200
    assert calls["n"] == 2


async def test_repeated_searches_hit_the_ttl_cache(app, api):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json=SEARCH_PAYLOAD)

    wire(app, tmdb=make_tmdb(handler))
    assert (await api.get("/api/search", params={"q": "dune"})).status_code == 200
    assert (await api.get("/api/search", params={"q": "dune"})).status_code == 200
    assert calls["n"] == 1
