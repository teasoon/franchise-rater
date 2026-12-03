# Franchise Rater
TMDB data, stats, and charts for movie franchises and TV shows. Search a title,
see the weighted rating, total runtime, trend, and a runtime × rating scatter
plot, then compare two franchises side by side. Filter and sort the entry ledger, export
the visible rows to CSV, and use browser back/forward to revisit recent searches.
Runs as a web app or as a self-contained Windows executable.

**Live demo:** <https://franchise-rater.onrender.com> (free hosting: the first load after a quiet period can take about a minute while the server wakes up).

## Stack

- **Backend:** Python 3.13, FastAPI, httpx, pydantic, NumPy, scikit-learn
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
| `FRANCHISE_RATER_DATA_DIR` | `backend/data` in source mode; Local AppData in Windows build | Optional directory for the local AI database and model |
| `AI_ADMIN_TOKEN` | — | Optional secret protecting AI dataset capture and model training endpoints; set before public deployment |

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Liveness + TMDB configuration flag |
| `GET` | `/api/search?q=...&page=1` | Multi-search (movies, TV, people filtered out) |
| `GET` | `/api/franchise/{movie\|tv}/{tmdb_id}` | Franchise entries + computed stats |
| `GET` | `/api/ai/analyze/{movie\|tv}/{tmdb_id}` | Descriptive analytics, rating forecast, outlier detection, franchise cluster |
| `POST` | `/api/ai/capture/{movie\|tv}/{tmdb_id}` | Save a franchise snapshot to the local model-training dataset |
| `POST` | `/api/ai/train` | Compare and train regression models on captured franchise snapshots |
| `GET` | `/api/ai/status` | Model state, dataset size, validation metrics, and feature importance |
| `GET` | `/api/ai/clusters` | K-Means grouping of locally captured franchises |

## How the numbers are computed

- **Weighted rating:** `sum(rating × vote_count) / sum(vote_count)` over entries with
  both. Entries with no votes are excluded.
- **Unweighted rating:** simple mean of entry ratings.
- **Total runtime:** sum of entry runtimes (minutes and hours).
- **Rating per hour:** weighted rating ÷ total hours.
- **Trend:** least-squares slope of rating over release order; classified as
  improving (≥ 0.05), declining (≤ -0.05), or flat.
- **Best/worst:** entries by rating (vote_count used as tie-break).


## Predictive and analytical engine

The AI panel adds a transparent, local machine-learning workflow:

- **Predictive regression:** rolling-origin examples predict the next entry's TMDB rating using only preceding rated entries. Ridge regression, Random Forest, and Gradient Boosting are compared; the model with the lowest validation MAE is retained.
- **Validation and explainability:** franchise-grouped holdout validation keeps a franchise's training examples together rather than putting sibling entries in both train and test partitions. MAE, RMSE, R², and permutation-based feature importance are reported. Small datasets fall back to a clearly labelled local linear-trend baseline.
- **Descriptive analytics:** average rating, rating volatility, and rating trend.
- **Anomaly detection:** Isolation Forest flags ratings that differ statistically from the franchise's other entries. These are review candidates, not errors.
- **Unsupervised clustering:** K-Means groups captured franchises by average rating, volatility, trend, and rated-entry count; clusters are given human-readable labels.
- **Persistence:** captured TMDB snapshots are stored in `backend/data/analytics.sqlite3`; the fitted scikit-learn pipeline is stored locally in `backend/data/rating_model.joblib` and reloaded on startup.

To build a useful training corpus, open several franchises in the app and select **Add franchise to training data** on each one. Then select **Train / refresh model**. The engine requires at least three distinct franchises and eight rolling-origin examples so validation can hold out entire franchises. The database and model remain local to the backend installation. If the API is publicly reachable, configure a strong `AI_ADMIN_TOKEN`; the AI panel provides a password field for it. Without a token configured, the capture and training endpoints remain open for local development.

**Interpretation and data limitations:** TMDB exposes current aggregate ratings, not historical rating snapshots. The rolling-origin design prevents later entries in a franchise from being used as features for earlier targets, but it cannot reconstruct what earlier TMDB vote averages were at each historical release date. Treat retrospective metrics and forecasts as exploratory. A forecast is not a guarantee of audience reception.

## Running the web app locally

GitHub stores the source code; it does not host a running instance of the app.
To use the web app on your own machine:

```powershell
# Backend (from the repo root):
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then put your TMDB_TOKEN in .env
python -m uvicorn app.main:app --reload
# API + built frontend: http://127.0.0.1:8000

# Frontend dev server (optional, in a second terminal):
cd frontend
npm install
npm run dev            # http://localhost:5173, proxies /api to the backend
```

For a no-Python, no-build experience, use the Windows executable
(`dist\FranchiseRater\FranchiseRater.exe`) instead.

## Deploying to Render

The live demo runs on [Render](https://render.com) as a single Python web service. FastAPI serves the API and the built React frontend from `frontend/dist`.

| Setting | Value |
|---|---|
| Runtime | Python |
| Build command | `cd frontend && npm ci && npm run build && cd ../backend && pip install -r requirements.txt` |
| Start command | `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| `PYTHON_VERSION` | `3.13.0` |
| `TMDB_TOKEN` | your TMDB v4 read token (set as a secret in the Render dashboard) |
| `AI_ADMIN_TOKEN` | a long random secret; protects the capture and train endpoints |
| `ALLOWED_ORIGINS` | `https://franchise-rater.onrender.com` |

Notes for the free tier:

- **Cold starts:** the service sleeps after about 15 minutes without traffic. The next request wakes it up, which takes about a minute.
- **Temporary storage:** the disk is wiped on every restart or redeploy, so captured franchises (`analytics.sqlite3`) and the trained model (`rating_model.joblib`) are lost. Re-capture at least three franchises and select **Train / refresh model** again after a restart. A paid plan with a persistent disk, pointed at by `FRANCHISE_RATER_DATA_DIR`, removes this limitation.
- **Auto-deploy:** pushing to `main` triggers an automatic redeploy.

## Building a Windows executable

The repo ships a PyInstaller spec so you can produce a single-folder Windows
build that bundles the Python backend and the built React frontend. Users only
need to double-click `FranchiseRater.exe`; it starts a local server on
`127.0.0.1` and opens the browser.

```powershell
# From the repo root, in PowerShell. If script execution is disabled on your
# machine (the default on many Windows installs), use one of these instead:
.\scripts\build_windows.ps1                 # works only if scripts are allowed
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
# Or simply double-click build.bat in the repo root.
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

## Troubleshooting

**"Request failed (500)" / "Internal server error"**

Error messages now include the exception type and a short request reference, and
the full traceback is written to a log file:

- Windows build: `%LOCALAPPDATA%\FranchiseRater\logs\franchise-rater.log`
- Running from source: `backend\logs\franchise-rater.log`

**The app opens on port 8001 instead of 8000**

Something else (usually a leftover `python`/`uvicorn` from an earlier run) is
holding port 8000. If it is another Franchise Rater, the new launch just opens
it instead of starting a second copy. To clear stale servers:

```powershell
Get-Process FranchiseRater,python -ErrorAction SilentlyContinue | Stop-Process -Force
```

The frontend dev server (`npm run dev`) always proxies to port 8000, so make
sure no old backend is still sitting there.

**Search says "TMDB is not configured"**

There is no `TMDB_TOKEN`. Create `.env` next to the executable (or in `backend\`
when running from source) containing `TMDB_TOKEN=<v4 read access token>` and
restart.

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
- TMDB ratings are current aggregates; the model cannot reconstruct historical vote-average snapshots.
- Predictions are exploratory and depend on the size and diversity of the locally captured franchise dataset.

## CI

- `test` workflow runs backend pytest and frontend build + tests on every push/PR.
- `release` workflow builds the Windows executable on `v*` tags.

See [IMPROVEMENTS.md](IMPROVEMENTS.md) for the changes in this maintenance pass and validation notes.

## API access

This app needs a free TMDB **API Read Access Token** (the long `eyJ…` value,
not the short v3 key). Get one at
https://www.themoviedb.org/settings/api and put it in `.env`:

```
TMDB_TOKEN=your_token_here
```

Never commit the real token. If a token was ever committed or shared, revoke it
on the TMDB site and generate a new one.

## How the stats are computed

All values are derived from TMDB data in `backend/app/stats.py`. Nothing is
estimated or model-generated.

### Ratings

Entries are sorted by release year first. Only entries with a rating > 0 count as
`rated`.

- **Unweighted average** = `Σ rating / len(rated)`
- **Total votes** = `Σ vote_count` (clamped to ≥ 0)
- **Weighted average** = `Σ (rating × vote_count) / total_votes`  
  (falls back to the unweighted average when total votes = 0)
- **Best entry** = the rated entry with the highest `(rating, vote_count)`
- **Worst entry** = the rated entry with the lowest `(rating, -vote_count)`

### Runtime

- **Total runtime (minutes)** = `Σ runtime` over all entries with runtime > 0
- **Total runtime (hours)** = `minutes / 60`
- **Rating per hour** = `weighted_average / hours` (only when both exist and hours > 0)

### Trend

A least-squares line is fit to `(release_order_index, rating)` over the rated
entries:

slope = (n·Σxy − Σx·Σy) / (n·Σx² − (Σx)²)

With `TREND_FLAT_BAND = 0.05`:

- slope > +0.05 → **Improving**
- slope < −0.05 → **Declining**
- otherwise → **Flat**

## How the AI engine builds features

The predictive layer (`backend/app/ai/engine.py`) uses rolling-origin examples: for
each entry, only entries released before it are used as inputs, so no future data
leaks into a prediction.

| Feature | Meaning |
|---|---|
| `prior_mean` | Mean rating of prior rated entries |
| `prior_weighted` | Vote-weighted mean of prior entries |
| `prior_slope` | Trend slope of prior ratings |
| `prior_volatility` | Population std dev of prior ratings (0 if fewer than 2) |
| `prior_count` | Number of prior rated entries |
| `prior_votes_log` | `log1p(Σ prior votes)` |
| `mean_runtime` | Mean runtime of prior entries with runtime data |
| `release_gap` | Years since the previous entry (or median interval, else 0) |

Validation is grouped by franchise so siblings never appear in both train and test.
Forecasts are exploratory: TMDB exposes current aggregate ratings, not historical
snapshots.
