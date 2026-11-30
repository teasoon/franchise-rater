# Franchise Rater — Plan

Search a movie, show, or franchise. Pull TMDB data, compute stats, ask Claude for a
"worth it" verdict out of 5, and visualize runtime vs. rating.

**Stack:** FastAPI (Python 3.13) · httpx · Anthropic SDK · React 19 + Vite + Recharts
**Data:** TMDB API only. No Letterboxd API or scraping — outbound links only.
**Hosting:** Azure App Service (API), Static Web Apps (UI), Key Vault (secrets),
Cosmos DB serverless (verdict cache).

---

## 1. Folder structure

```
vsmemes/
├── PLAN.md
├── README.md
├── .gitignore
├── backend/
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── .env.example
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py            # app factory, CORS, lifespan, error handlers
│   │   ├── config.py          # env-driven settings (no secrets in code)
│   │   ├── deps.py            # get_tmdb_client, rate limiters
│   │   ├── schemas.py         # Pydantic request/response + Verdict models
│   │   ├── tmdb.py            # async TMDB client (retry, 429, TTL cache)
│   │   ├── stats.py           # pure functions: weighted avg, trend, best/worst
│   │   ├── verdict.py         # prompt, Anthropic call, JSON repair, validation
│   │   ├── cache.py           # CacheBackend: MemoryCache | CosmosCache
│   │   ├── ratelimit.py       # in-process sliding window (cost control)
│   │   └── routers/
│   │       ├── __init__.py
│   │       ├── search.py
│   │       ├── franchise.py
│   │       └── verdict.py
│   └── tests/
│       ├── conftest.py        # ASGI client + mocked TMDB transport
│       ├── test_search.py
│       ├── test_franchise.py
│       ├── test_stats.py
│       └── test_verdict.py
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   ├── .env.example
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── api.js
│       ├── styles.css
│       └── components/
│           ├── SearchBar.jsx
│           ├── ResultsView.jsx
│           ├── VerdictCard.jsx
│           ├── EntryTable.jsx
│           ├── RuntimeScatter.jsx
│           ├── TrendLine.jsx
│           └── CompareBar.jsx
├── infra/
│   └── deploy.sh              # Azure CLI, idempotent, no secrets in repo
└── .github/
    └── workflows/
        └── deploy.yml
```

## 2. API endpoints

All JSON. Errors use `{"detail": "message"}` with 4xx/5xx status.

### `GET /api/health`
```json
{ "status": "ok", "tmdb_configured": true, "anthropic_configured": true, "cache": "cosmos" }
```

### `GET /api/search?q=dune&page=1`
`q` 1–120 chars, `page` 1–5. Returns movies + TV, people filtered out.

```json
{
  "query": "dune",
  "page": 1,
  "results": [
    {
      "id": 438631, "media_type": "movie", "title": "Dune", "year": 2021,
      "poster_url": "https://image.tmdb.org/t/p/w342/abc.jpg",
      "rating": 7.8, "vote_count": 12431
    }
  ]
}
```

### `GET /api/franchise/{media_type}/{id}`
`media_type` = `movie` | `tv`. (TMDB ids collide across types, so the type is in the
path rather than a query param.)

Movies return the TMDB collection (`belongs_to_collection`) or the single title.
TV shows return one entry per season (specials excluded; total season runtime).

```json
{
  "id": 438631,
  "media_type": "movie",
  "title": "Dune",
  "year": 2021,
  "poster_url": "https://image.tmdb.org/t/p/w342/abc.jpg",
  "letterboxd_url": "https://letterboxd.com/film/dune/",
  "franchise": { "id": 726871, "name": "Dune Collection" },
  "entries": [
    {
      "id": 438631, "title": "Dune", "year": 2021, "rating": 7.8,
      "vote_count": 12431, "runtime": 155, "episode_count": null,
      "poster_url": "https://image.tmdb.org/t/p/w342/abc.jpg",
      "letterboxd_url": "https://letterboxd.com/film/dune/"
    }
  ],
  "stats": {
    "entry_count": 3,
    "weighted_average_rating": 7.62,
    "unweighted_average_rating": 7.70,
    "total_runtime_minutes": 466,
    "total_runtime_hours": 7.77,
    "rating_per_hour": 0.98,
    "trend": "improving",
    "trend_slope": 0.18,
    "best_entry": { "id": 693134, "title": "Dune: Part Two", "rating": 8.2 },
    "worst_entry": { "id": 438631, "title": "Dune", "rating": 7.8 }
  }
}
```

`franchise` is `null` for standalone titles. `rating`/`runtime` may be `null` when
TMDB has no value; stats ignore those entries and expose counts via `entry_count`.

**Stat definitions**
- `weighted_average_rating` = Σ(rating × votes) / Σ(votes), ratings ≥ 0.5 only.
- `total_runtime_hours` = Σ runtime minutes / 60.
- `rating_per_hour` = weighted average rating / total hours.
- `trend` = least-squares slope of rating over release order; improving > +0.05,
  declining < −0.05, else flat. `trend_slope` is rating points per entry.
- `best_entry` / `worst_entry` by rating, tie-break higher vote count.

### `POST /api/verdict`
Body is the franchise payload (at least `id`, `media_type`, `title`, `entries`,
`stats`); server re-validates and caps at 50 entries. Cached 30 days by
`{media_type}:{id}`.

```json
{
  "id": 438631, "media_type": "movie", "title": "Dune",
  "entries": [], "stats": {}
}
```
→ `200`
```json
{
  "id": 438631, "media_type": "movie",
  "cached": false,
  "model": "claude-sonnet-5-5",
  "generated_at": "2026-11-29T12:00:00Z",
  "verdict": {
    "score": 4.5,
    "verdict": "Worth the trip",
    "reasoning": "Two films, both strong and consistent, under six hours total.",
    "best_entries": ["Dune: Part Two"],
    "skip": [],
    "confidence": "high"
  }
}
```

| Status | Meaning |
|---|---|
| 400 | Malformed body / no entries |
| 422 | Schema validation failed |
| 429 | Rate limited (10 verdicts/min/IP) |
| 502 | Anthropic unavailable or returned invalid JSON twice |
| 504 | Anthropic timeout |

## 3. Claude verdict schema (exact)

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["score", "verdict", "reasoning", "best_entries", "skip", "confidence"],
  "properties": {
    "score":       { "type": "number", "minimum": 1, "maximum": 5, "multipleOf": 0.5 },
    "verdict":     { "type": "string", "minLength": 2, "maxLength": 60 },
    "reasoning":   { "type": "string", "minLength": 40, "maxLength": 700 },
    "best_entries":{ "type": "array", "maxItems": 3, "items": { "type": "string", "maxLength": 120 } },
    "skip":        { "type": "array", "maxItems": 3, "items": { "type": "string", "maxLength": 120 } },
    "confidence":  { "type": "string", "enum": ["low", "medium", "high"] }
  }
}
```

`best_entries` / `skip` contain exact titles from the supplied data; `skip` may be
empty. Enforced by Pydantic, with one JSON-repair retry.

**System prompt** (verbatim, from the brief):
> You are a movie and franchise rating engine. You receive JSON data (ratings, vote
> counts, runtimes, years). Judge how worth the viewer's time it is. Weigh average
> rating (discount entries with few votes), runtime vs quality (high rating + long
> runtime is fine, low rating + long runtime is a heavy penalty), consistency across
> the franchise, and total time commitment. Use ONLY the data provided. If data is
> thin, say so and lower confidence. Respond with JSON only:
> {score (1-5, half points allowed), verdict (short phrase), reasoning (2-3
> sentences), best_entries, skip, confidence (low|medium|high)}

**Score rubric**
| Score | Meaning |
|---|---|
| 4.5–5 | Essential; strong across the board for the time cost |
| 3.5–4 | Worth it; clear highlights, minor drag |
| 2.5–3 | Mixed; selective viewing advised |
| 1.5–2 | Only for completists; time cost outweighs quality |
| 1 | Avoid |

## 4. Build checklist

1. Scaffold `backend/` + `frontend/`, env examples, gitignore, README.
2. `GET /api/search` via TMDB multi-search; async httpx; 429/5xx retry; tests.
3. `GET /api/franchise/{type}/{id}`: collection parts + runtimes (movies),
   seasons (TV); no-franchise fallback.
4. Python stats: weighted average, runtime totals, rating/hour, trend, best/worst.
5. `POST /api/verdict`: rubric prompt, temp 0.2, Pydantic validation, one retry,
   in-memory cache, mocked tests.
6. React search (debounced, abortable), results page, verdict card, entry table,
   Letterboxd link.
7. Recharts scatter (runtime × rating, green/red zones) + rating trend line.
8. Compare mode: second title overlaid on the same scatter.
9. Backend review: CORS allowlist, validation caps, rate limit, timeouts,
   no secret leakage; apply fixes with tests.
10. `infra/deploy.sh`: resource group, App Service + managed identity, Static Web
    App, Key Vault (RBAC, KV references), Cosmos serverless.
11. Swap memory cache for Cosmos DB (30-day TTL, graceful no-cache fallback).
12. GitHub Actions: test → deploy API + SWA; frontend `VITE_API_BASE_URL`; CORS
    restricted to the deployed origin; document secrets.
13. Deploy, smoke test `/api/health`, verify one verdict end-to-end.
14. Review 3–4 live verdicts for consistency; tighten prompt; UX polish pass.

**Non-goals:** user accounts, ratings aggregation from other sources, Letterboxd
scraping, client-side API keys, server-side rendering.
