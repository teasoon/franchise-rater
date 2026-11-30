# Improvement notes

This implementation preserves the existing FastAPI + React/Vite architecture, TMDB data model, and original franchise-search workflow while adding a complete local predictive and analytical feature set.

## Predictive and analytical engine

- Added rolling-origin regression examples using only entries preceding each prediction target.
- Added model comparison across Ridge regression, Random Forest, and Gradient Boosting; the selected model is chosen by validation MAE.
- Added franchise-grouped holdout validation, MAE/RMSE/R² metrics, and permutation-based feature importance.
- Added a local linear-trend fallback when the captured dataset is too small to train a general model.
- Added K-Means franchise clustering and Isolation Forest rating-outlier detection.
- Added SQLite persistence for captured TMDB snapshots and Joblib persistence for trained models.
- Added AI analysis, dataset capture, model training, model status, and cluster API endpoints.
- Added an integrated AI insights panel with forecast, exploratory range, cluster label, anomaly list, model metrics, feature importance, and training controls.
- Added an optional `AI_ADMIN_TOKEN` to protect dataset capture and model-training endpoints when the API is publicly reachable.
- Updated the Windows PyInstaller spec to collect scikit-learn, SciPy, and NumPy dependencies; packaged builds store local model data under the user's Local AppData directory.

## Reliability and validation

- Existing franchise and search behavior is retained.
- SQLite connections are closed deterministically; repeated captures are retained while training uses the latest snapshot for each franchise.
- Backend test suite: `python -m pytest -q` — **33 passed**.
- Backend compile check: `python -m compileall -q app tests` — passed.
- Frontend build and Vitest suite could not be executed in this environment because npm dependency installation timed out while contacting the package registry. The frontend source and lockfile were not dependency-updated.
- Windows PyInstaller packaging was not executed in this Linux environment.

## Data interpretation caveat

TMDB provides current aggregate ratings rather than historical vote-average snapshots. The rolling-origin feature construction prevents later franchise entries from being used to predict earlier entries, and group-based validation prevents franchise siblings from appearing across train/test partitions. However, the underlying current ratings cannot reconstruct the historical information available at each original release date. Treat the forecasts and retrospective metrics as exploratory.

## Local verification commands

From `backend/`:

```powershell
python -m pytest -q
python -m compileall -q app tests
```

From `frontend/`:

```powershell
npm ci
npm test
npm run build
```
