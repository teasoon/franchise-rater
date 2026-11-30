"""Live end-to-end smoke test against real TMDB + Anthropic.

Uses the app's own ASGI stack (no network mocking), so it exercises exactly the
code paths the deployed API uses. Costs one Claude verdict call per run.

    cd backend
    .\\.venv\\Scripts\\python.exe scripts\\smoke_live.py "dune"
    .\\.venv\\Scripts\\python.exe scripts\\smoke_live.py --type tv --id 1399
    .\\.venv\\Scripts\\python.exe scripts\\smoke_live.py "dune" --no-verdict
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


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
    parser.add_argument("--no-verdict", action="store_true", help="skip the paid Claude call")
    args = parser.parse_args()

    with TestClient(app) as client:
        health = client.get("/api/health")
        print(f"health: {health.json()}")
        if health.status_code != 200:
            fail("health check failed", health)
        if not health.json().get("tmdb_configured"):
            fail("TMDB_TOKEN is not configured (set it in backend/.env)")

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
            for item in results[:5]:
                print(f"  - {item['title']} ({item['year']}) {item['media_type']}/{item['id']}")

        franchise = client.get(f"/api/franchise/{media_type}/{tmdb_id}")
        if franchise.status_code != 200:
            fail("franchise failed", franchise)
        data = franchise.json()
        stats = data["stats"]

        print(f"\nfranchise: {data['title']} ({data['year']}) [{data['franchise'] and data['franchise']['name'] or 'standalone'}]")
        print(f"  entries: {stats['entry_count']}")
        print(f"  weighted rating: {stats['weighted_average_rating']}")
        print(f"  total runtime: {stats['total_runtime_hours']}h")
        print(f"  trend: {stats['trend']} (slope {stats['trend_slope']})")
        for entry in data["entries"]:
            runtime = f"{entry['runtime']}m" if entry["runtime"] else "?"
            print(f"  - {entry['title']} ({entry['year']}) {entry['rating']} {runtime}")

        if args.no_verdict:
            print("\nverdict: skipped (--no-verdict)")
            return
        if not health.json().get("anthropic_configured"):
            fail("ANTHROPIC_API_KEY is not configured (set it in backend/.env)")

        payload = {
            "id": data["id"],
            "media_type": data["media_type"],
            "title": data["title"],
            "entries": data["entries"],
            "stats": stats,
        }
        verdict = client.post("/api/verdict", json=payload)
        if verdict.status_code != 200:
            fail("verdict failed", verdict)
        body = verdict.json()
        print(f"\nverdict ({body['model']}, cached={body['cached']}):")
        print(json.dumps(body["verdict"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
