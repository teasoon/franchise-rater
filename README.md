# Franchise Rater

TMDB data, stats, and charts for movie franchises and TV shows. Search a title,
see the weighted rating, total runtime, trend, and a runtime × rating scatter
plot, then compare two franchises side by side. Filter and sort the entry ledger, export
the visible rows to CSV, and use browser back/forward to revisit recent searches.
Runs as a web app or as a self-contained Windows executable.

## Stack

- **Backend:** Python 3.13, FastAPI, httpx, pydantic
- **Frontend:** React 19, Vite 7, Recharts
- **Data:** TMDB only. No Letterboxd API and no scraping; Letterboxd pages are
  linked out to.

## Quick start

Prerequisites: Python 3.13, Node 20+, and a [TMDB v4 read token](https://www.themoviedb.org/settings/api).

### Backend

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# edit .env: TMDB_TOKEN=...
uvicorn app.main:app --reload --port 8000
```

API docs: <http://127.0.0.1:8000/docs> · health: <http://127.0.0.1:8000/api/health>

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to `127.0.0.1:8000`, so you do
not need `VITE_API_BASE_URL` locally. For a deployed API, set it in
`frontend/.env` (or in CI) to the API origin.

### Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q

cd ..\frontend
npm test
```

TMDB is mocked in backend tests; no network or API keys are needed.

### Live smoke test

Once `backend/.env` has a real token:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\smoke_live.py "dune"
.\.venv\Scripts\python.exe scripts\smoke_live.py --type tv --id 1399
```

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `TMDB_TOKEN` | — | TMDB v4 read access token |
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated browser origins allowed to call the API |

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Liveness + TMDB configuration flag |
| `GET` | `/api/search?q=...&page=1` | Multi-search (movies, TV, people filtered out) |
| `GET` | `/api/franchise/{movie\|tv}/{tmdb_id}` | Franchise entries + computed stats |

## How the numbers are computed

- **Weighted rating:** `sum(rating × vote_count) / sum(vote_count)` over entries with
  both. Entries with no votes are excluded.
- **Unweighted rating:** simple mean of entry ratings.
- **Total runtime:** sum of entry runtimes (minutes and hours).
- **Rating per hour:** weighted rating ÷ total hours.
- **Trend:** least-squares slope of rating over release order; classified as
  improving (≥ 0.05), declining (≤ -0.05), or flat.
- **Best/worst:** entries by rating (vote_count used as tie-break).

## Building a Windows executable

The repo ships a PyInstaller spec so you can produce a single-folder Windows
build that bundles the Python backend and the built React frontend. Users only
need to double-click `FranchiseRater.exe`; it starts a local server on
`127.0.0.1` and opens the browser.

```powershell
# From the repo root, in PowerShell:
.\scripts\build_windows.ps1
# Output: dist\FranchiseRater\FranchiseRater.exe
```

Before distributing, put a `TMDB_TOKEN` in a
`.env` file next to `FranchiseRater.exe`, or set it as an environment variable.
Without `TMDB_TOKEN` the app still runs but search returns "TMDB is not
configured".

To publish a release, push a tag:

```powershell
git tag v1.0.0
git push origin v1.0.0
```

The `release` workflow builds the executable on `windows-latest` and attaches
`FranchiseRater-windows.zip` to the GitHub release automatically.

## Cost and safety controls

- CORS allowlist (no wildcard origins).
- Validation caps: 40 entries max, 200-char titles, bounded runtimes.
- Search and franchise endpoints are read-only; TMDB GET responses use a bounded TTL cache.
- CSV exports quote fields and neutralize spreadsheet formula prefixes in external titles.
- TMDB responses cached in-process with a 24-hour TTL and bounded concurrency.
- TMDB 429/5xx responses retried with `Retry-After` handling.
- Generic error messages; no upstream payloads leaked to clients.
- CSP allows the bundled Google Fonts stylesheet and font files; everything else
  stays same-origin.

## Design

The interface follows `DESIGN.md` — a "Projection Ledger" direction: warm ink-dark
ground, cream programme text, projection-bulb amber, oxblood stamps, filmstrip
perforations. Three families (Gloock, Archivo, IBM Plex Mono), two radii, one shadow
approach. `prefers-reduced-motion` and WCAG 2.2 AA are built in.

Three design skills are vendored under `.opencode/skills/`:
- `make-interfaces-feel-better` — polish rules (concentric radii, tabular nums,
  exact transitions, hit areas, press feedback).
- `frontend-design-deslop` — non-generic UI strategy and the slop audit.
- `better-design` — art direction, DESIGN.md contract, AI-slop catalog, motion probe.

The motion probe reports zero errors on the landing and results pages.

## Known limitations

- The in-process cache is per process; running multiple workers does not share it.
- TMDB collection membership changes over time; results reflect the current state.
- Some unreleased entries have no rating; they are excluded from averages but
  counted in runtime.
- No authentication; all data is anonymous.
- Data and stats only: no model-generated opinions.

## CI

- `test` workflow runs backend pytest and frontend build + tests on every push/PR.
- `release` workflow builds the Windows executable on `v*` tags.

See [IMPROVEMENTS.md](IMPROVEMENTS.md) for the changes in this maintenance pass and validation notes.
