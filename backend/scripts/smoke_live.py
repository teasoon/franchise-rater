"""Live end-to-end smoke test against real TMDB data.

    cd backend
    .\\.venv\\Scripts\\python.exe scripts\\smoke_live.py "dune"
    .\\.venv\\Scripts\\python.exe scripts\\smoke_live.py --type tv --id 1399
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.main import app


def fail(message: str, response=None) -> None:
    print(f"FAIL: {message}")
    if response is not None:
        print(f"  HTTP {response.status_code}: {response.text[:600]}")
    raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("query", nargs="?", default="dune")
    parser.add_argument("--type", choices=["movie", "tv"], default=None)
    parser.add_argument("--id", type=int, default=None)
    args = parser.parse_args()

    with TestClient(app) as client:
        health = client.get("/api/health")
        print(f"health: {health.json()}")
        if health.status_code != 200 or not health.json().get("tmdb_configured"):
            fail("TMDB_TOKEN is not configured (set it in backend/.env)", health)

        media_type, tmdb_id = args.type, args.id
        if not media_type or not tmdb_id:
            search = client.get("/api/search", params={"q": args.query})
            if search.status_code != 200:
                fail("search failed", search)
            results = search.json()["results"]
            if not results:
                fail(f"no search results for {args.query!r}")
            pick = results[0]
            media_type, tmdb_id = pick["media_type"], pick["id"]
            print(f"search: {len(results)} results, picked {pick['title']} ({pick['year']}) {media_type}/{tmdb_id}")

        franchise = client.get(f"/api/franchise/{media_type}/{tmdb_id}")
        if franchise.status_code != 200:
            fail("franchise failed", franchise)
        data = franchise.json()
        stats = data["stats"]

        print(f"\nfranchise: {data['title']} ({data['year']})")
        print(f"  entries: {stats['entry_count']}")
        print(f"  weighted rating: {stats['weighted_average_rating']}")
        print(f"  total runtime: {stats['total_runtime_hours']}h")
        print(f"  trend: {stats['trend']} (slope {stats['trend_slope']})")
        for entry in data["entries"]:
            runtime = f"{entry['runtime']}m" if entry["runtime"] else "?"
            print(f"  - {entry['title']} ({entry['year']}) {entry['rating']} {runtime}")


if __name__ == "__main__":
    main()
