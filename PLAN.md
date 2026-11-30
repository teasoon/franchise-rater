# Franchise Rater — Plan (TMDB-only)

## Goal
React + Vite frontend and FastAPI backend that pulls TMDB data, computes franchise
stats, and plots runtime vs. rating. Optional self-contained Windows executable.

TMDB data and statistics only.

## Folder layout

```
franchise-rater/
├── PLAN.md
├── README.md
├── .gitignore
├── .github/workflows/        (test + release)
├── backend/
│   ├── app/
│   │   ├── main.py           (app factory, CORS, security headers, static serving)
│   │   ├── config.py
│   │   ├── tmdb.py
│   │   ├── stats.py
│   │   ├── cache.py          (in-memory only)
│   │   ├── deps.py
│   │   ├── routers/
│   │   │   ├── search.py
│   │   │   └── franchise.py
│   │   └── schemas.py
│   ├── launcher.py           (PyInstaller entry point)
│   ├── tests/
│   ├── scripts/smoke_live.py
│   └── requirements.txt
├── frontend/
│   └── src/...
├── scripts/build_windows.ps1
└── franchise-rater.spec
```

## Endpoints

- `GET /api/health` → `{status, tmdb_configured, cache}`
- `GET /api/search?q=&page=` → `{query, page, results:[{id, media_type, title, year, poster_url, rating, vote_count}]}`
- `GET /api/franchise/{movie|tv}/{tmdb_id}` → `{id, media_type, title, year, poster_url, letterboxd_url, franchise?, entries, stats}`

## Stats
- Weighted rating, unweighted rating, total runtime (min/h), rating per hour,
  trend (improving/declining/flat) + slope, best/worst entry.

## Security/cost
- CORS allowlist, validation caps (50 entries), TMDB TTL cache (24h), retry with
  backoff, generic error messages, security headers (CSP, nosniff, frame deny).

## CI
- `test` workflow: backend pytest + frontend build/test on push/PR.
- `release` workflow: builds Windows exe on `v*` tags.

## Checklist
- [x] Scaffold backend + frontend
- [x] Search endpoint
- [x] Franchise endpoint (movies + TV)
- [x] Stats module
- [x] Frontend (search, results, table, scatter, trend, compare)
- [x] Responsive + accessibility improvements
- [x] Empty/error states
- [x] Frontend tests (Vitest)
- [x] Windows executable build
- [x] README + PLAN
- [x] Vibrant UI: aurora background, spotlight hero, score ring, count-up stats,
      vibe chip, animated charts, sortable table
- [x] Design system: Projection Ledger direction, DESIGN.md, vendored design
      skills, motion probe passing
- [ ] (Optional) Observability, auth, saved franchises
