# Franchise Rater

Search a movie, show, or whole franchise. The app pulls ratings, runtimes, and
release years from TMDB, computes the stats in Python, and asks Claude for a
"worth it" score out of 5. A scatter plot shows runtime × rating so a long,
low-rated entry is impossible to miss.

The full design lives in [PLAN.md](PLAN.md).

## Stack

| Layer | Tech |
|---|---|
| API | Python 3.13, FastAPI, httpx, Anthropic SDK |
| UI | React 19, Vite, Recharts |
| Data | TMDB API (no Letterboxd API, no scraping) |
| Azure | App Service, Static Web Apps, Key Vault, Cosmos DB serverless |

## Quick start

Prerequisites: Python 3.13, Node 20+, a [TMDB v4 read token](https://www.themoviedb.org/settings/api),
and an Anthropic API key.

### Backend

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# edit .env: TMDB_TOKEN=... and ANTHROPIC_API_KEY=...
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
`frontend/.env` (or in CI) to the App Service origin.

### Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

TMDB and Anthropic are mocked; no network or API keys are needed.

### Live smoke test

Once `backend/.env` has real keys, one command exercises search → franchise →
Claude verdict through the real app (it makes one paid model call):

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\smoke_live.py "dune"      # or: --type tv --id 1399
```

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `TMDB_TOKEN` | — | TMDB v4 read access token |
| `ANTHROPIC_API_KEY` | — | Anthropic key (server-side only) |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | Model id; change if your key exposes a different one |
| `ALLOWED_ORIGINS` | localhost:5173 | Comma-separated CORS allowlist |
| `CACHE_BACKEND` | `memory` | `memory` or `cosmos` |
| `COSMOS_ENDPOINT` | — | Cosmos SQL endpoint (keyless via managed identity) |
| `COSMOS_KEY` | — | Optional local Cosmos key; omit in Azure |
| `COSMOS_DATABASE` / `COSMOS_CONTAINER` | `franchise_rater` / `verdicts` | Cache location |
| `VERDICT_TTL_SECONDS` | `2592000` (30 days) | Verdict cache lifetime |
| `VERDICT_RATE_LIMIT` | `10` | Verdict requests per minute per IP |
| `VITE_API_BASE_URL` | empty | Frontend → API origin (frontend only) |

> The brief specifies `claude-sonnet-5-5`. If that exact id is not available to
> your key, set `ANTHROPIC_MODEL` to a current Sonnet id. The API returns a clear
> `503 "model unavailable"` rather than a generic failure.

## API

| Method | Path | Notes |
|---|---|---|
| `GET` | `/api/health` | Config flags, cache backend, no secrets |
| `GET` | `/api/search?q=&page=` | Movies + TV, people filtered out |
| `GET` | `/api/franchise/{media_type}/{tmdb_id}` | `movie` or `tv`; collection or single title |
| `POST` | `/api/verdict` | Validated franchise payload → cached Claude verdict |

Request/response shapes and the exact verdict JSON schema are in
[PLAN.md §2–3](PLAN.md).

### How the numbers are computed

- **Weighted rating** = Σ(rating × votes) / Σ(votes), ignoring unrated entries.
- **Total runtime** = summed TMDB runtimes; for TV a season's runtime is the sum
  of its episode runtimes.
- **Rating per hour** = weighted rating ÷ total hours (quality per hour of
  commitment).
- **Trend** = least-squares slope of rating over release order; ±0.05 is "flat".
- **Best/worst** = rating, tie-broken by vote count.

## Azure deployment

`infra/deploy.sh` creates one resource group containing the App Service (Linux,
Python, system-assigned identity), Static Web App (Free), Key Vault (RBAC), and
Cosmos DB serverless. Secrets are stored in Key Vault and surfaced to the app as
`@Microsoft.KeyVault(...)` references; Cosmos is accessed keylessly through the
same managed identity. Nothing is created until you run it.

```bash
export TMDB_TOKEN='...'
export ANTHROPIC_API_KEY='...'
az login
bash infra/deploy.sh
```

Run it in Azure Cloud Shell, WSL, or Git Bash. It prints the API URL, the
frontend URL, and the GitHub settings for CI.

### CI/CD

`.github/workflows/deploy.yml` runs backend tests on every push to `main`, then
deploys the API (`azure/webapps-deploy`) and the pre-built frontend
(`Azure/static-web-apps-deploy`).

Repository **variables**: `AZURE_WEBAPP_NAME`, `API_BASE_URL`.
Repository **secrets**: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`,
`AZURE_SUBSCRIPTION_ID` (OIDC federated credential for `main`), and
`AZURE_STATIC_WEB_APPS_API_TOKEN`.

CORS is already restricted to the Static Web App hostname by `deploy.sh`; do not
widen `ALLOWED_ORIGINS` unless you add another frontend.

## Cost and safety controls

- 30-day verdict cache, plus in-flight de-duplication so concurrent identical
  requests share one Claude call.
- 10 verdicts/minute/IP (in-process, per worker) and `max_tokens=700`.
- TMDB GETs are cached in-process for 24 hours, with bounded concurrency (8)
  when resolving collection parts or seasons.
- Request bodies are capped at 50 entries; all numeric fields are range-checked.
- Upstream error text is never echoed to clients; only safe messages are.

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

Before distributing, put a `TMDB_TOKEN` (and optionally `ANTHROPIC_API_KEY`) in a
`.env` file next to `FranchiseRater.exe`, or set them as environment variables.
Without `TMDB_TOKEN` the app still runs but search returns "TMDB is not
configured".

To publish a release, push a tag:

```powershell
git tag v1.0.0
git push origin v1.0.0
```

The `release` workflow builds the executable on `windows-latest` and attaches
`FranchiseRater-windows.zip` to the GitHub release automatically.

## Known limitations

- Letterboxd links are best-effort title slugs. Letterboxd disambiguates
  duplicates (`-2`), so a link can occasionally land on a 404 — it is a plain
  outbound link, never scraped.
- TV entries are seasons, so one dot can represent 8–10 hours. That is the real
  time commitment, but it dwarfs a single film on the scatter.
- The rate limiter is per process; use APIM/Front Door for a strict global cap.
- Verdict cache keys are `{media_type}:{tmdb_id}` because TMDB movie and TV ids
  overlap.
- `POST /api/verdict` trusts the franchise payload sent by the client, as
  specified. Entries are capped and schema-validated, but a hostile client could
  cache a misleading verdict for a real id. For a public, high-traffic launch,
  have the endpoint re-fetch the franchise from TMDB by `{media_type, id}` and
  ignore client-supplied entries.
