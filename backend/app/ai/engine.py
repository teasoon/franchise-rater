from __future__ import annotations

import json
import math
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

FEATURES = ["prior_mean", "prior_weighted", "prior_slope", "prior_volatility", "prior_count", "prior_votes_log", "mean_runtime", "release_gap"]


def _as_float(value: Any) -> float | None:
    """Coerce stored/upstream numbers without raising on junk values."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _slope(values: list[float]) -> float:
    import numpy as np
    if len(values) < 2:
        return 0.0
    x = np.arange(len(values), dtype=float)
    return float(np.polyfit(x, np.asarray(values, dtype=float), 1)[0])


def _features(prior: list[dict[str, Any]], next_year: int | None = None) -> list[float]:
    import numpy as np
    ratings = [r for r in (_as_float(e.get("rating")) for e in prior) if r is not None]
    votes = [
        max(0, int(_as_float(e.get("vote_count")) or 0))
        for e in prior
        if _as_float(e.get("rating")) is not None
    ]
    weighted = sum(r * v for r, v in zip(ratings, votes)) / sum(votes) if sum(votes) else (mean(ratings) if ratings else 0)
    runtimes = [r for r in (_as_float(e.get("runtime")) for e in prior) if r and r > 0]
    years = [int(y) for y in (_as_float(e.get("year")) for e in prior) if y]
    if next_year and years:
        gap = max(0, next_year - years[-1])
    elif len(years) > 1:
        intervals = [b - a for a, b in zip(years, years[1:]) if b >= a]
        gap = float(np.median(intervals)) if intervals else 0
    else:
        gap = 0
    return [mean(ratings) if ratings else 0, weighted, _slope(ratings), pstdev(ratings) if len(ratings) > 1 else 0, len(ratings), math.log1p(sum(votes)), mean(runtimes) if runtimes else 0, float(gap)]


class AnalyticsStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.model: Any = None
        self.model_name: str | None = None
        self.metrics: dict[str, float] | None = None
        self.feature_importance: list[dict[str, Any]] = []
        self.training_rows = 0
        self.model_file = self.path.with_name("rating_model.joblib")
        if self.model_file.exists():
            try:
                import joblib
                saved = joblib.load(self.model_file)
                self.model = saved.get("model")
                self.model_name = saved.get("model_name")
                self.metrics = saved.get("metrics")
                self.feature_importance = saved.get("feature_importance", [])
                self.training_rows = int(saved.get("training_rows", 0))
            except Exception:
                # A corrupt or incompatible local model is ignored; users can retrain.
                self.model = None
                self.model_name = None
                self.metrics = None
        try:
            self._ensure_schema()
        except sqlite3.DatabaseError:
            # A corrupt local database should never brick the app: move it aside
            # and start fresh. Captured training data is disposable.
            try:
                self.path.replace(self.path.with_name(f"{self.path.name}.corrupt-{int(time.time())}"))
            except OSError:
                pass
            self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._connect() as db:
            columns = {row["name"] for row in db.execute("PRAGMA table_info(franchise_snapshots)").fetchall()}
            if columns and "snapshot_id" not in columns:
                db.execute("ALTER TABLE franchise_snapshots RENAME TO franchise_snapshots_legacy")
            db.execute("CREATE TABLE IF NOT EXISTS franchise_snapshots (snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT, media_type TEXT NOT NULL, tmdb_id INTEGER NOT NULL, title TEXT NOT NULL, captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, payload TEXT NOT NULL)")
            if columns and "snapshot_id" not in columns:
                db.execute("INSERT INTO franchise_snapshots(media_type,tmdb_id,title,captured_at,payload) SELECT media_type,tmdb_id,title,captured_at,payload FROM franchise_snapshots_legacy")
                db.execute("DROP TABLE franchise_snapshots_legacy")
            db.execute("CREATE INDEX IF NOT EXISTS idx_franchise_snapshots_lookup ON franchise_snapshots(media_type, tmdb_id, captured_at)")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def capture(self, data: dict[str, Any]) -> dict[str, Any]:
        payload = data.model_dump() if hasattr(data, "model_dump") else data
        with self._connect() as db:
            db.execute("INSERT INTO franchise_snapshots(media_type,tmdb_id,title,payload) VALUES(?,?,?,?)", (payload["media_type"], payload["id"], payload["title"], json.dumps(payload)))
        return {"captured": True, "title": payload["title"], "entries": len(payload.get("entries", []))}

    def datasets(self) -> list[dict[str, Any]]:
        try:
            with self._connect() as db:
                rows = db.execute("SELECT media_type, tmdb_id, payload FROM franchise_snapshots ORDER BY captured_at, snapshot_id").fetchall()
        except sqlite3.DatabaseError:
            return []
        latest: dict[tuple[str, int], dict[str, Any]] = {}
        for row in rows:
            try:
                payload = json.loads(row["payload"])
            except (TypeError, ValueError):
                continue
            if isinstance(payload, dict):
                latest[(row["media_type"], row["tmdb_id"])] = payload
        return list(latest.values())

    def train(self) -> dict[str, Any]:
        import joblib
        import numpy as np
        from sklearn.cluster import KMeans
        from sklearn.ensemble import GradientBoostingRegressor, IsolationForest, RandomForestRegressor
        from sklearn.impute import SimpleImputer
        from sklearn.inspection import permutation_importance
        from sklearn.linear_model import Ridge
        from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
        from sklearn.model_selection import GroupShuffleSplit
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        X: list[list[float]] = []
        y: list[float] = []
        groups: list[str] = []
        for franchise in self.datasets():
            entries = sorted(franchise.get("entries", []), key=lambda e: (e.get("year") or 9999, e.get("id") or 0))
            for i in range(2, len(entries)):
                target = entries[i]
                if target.get("rating") is None:
                    continue
                prior = [e for e in entries[:i] if e.get("rating") is not None]
                if len(prior) < 2:
                    continue
                X.append(_features(prior, target.get("year")))
                y.append(float(target["rating"]))
                groups.append(f"{franchise['media_type']}:{franchise['id']}")
        self.training_rows = len(y)
        if len(y) < 8 or len(set(groups)) < 3:
            return {"trained": self.model is not None, "training_rows": len(y), "captured_franchises_with_examples": len(set(groups)), "message": "Capture at least three distinct franchises and collect at least eight rolling-origin examples. The previously trained model, if any, remains available."}
        Xn, yn = np.asarray(X), np.asarray(y)
        # Keep every franchise entirely in either train or validation to avoid
        # optimistic scores from seeing sibling entries in both partitions.
        splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
        train_idx, test_idx = next(splitter.split(Xn, yn, groups))
        candidates = {
            "Ridge regression": make_pipeline(SimpleImputer(), StandardScaler(), Ridge(alpha=1.0)),
            "Random forest": make_pipeline(SimpleImputer(), RandomForestRegressor(n_estimators=180, min_samples_leaf=2, random_state=42, n_jobs=-1)),
            "Gradient boosting": make_pipeline(SimpleImputer(), GradientBoostingRegressor(n_estimators=120, learning_rate=0.035, max_depth=2, loss="huber", random_state=42)),
        }
        scored = []
        for name, candidate in candidates.items():
            candidate.fit(Xn[train_idx], yn[train_idx])
            pred = np.clip(candidate.predict(Xn[test_idx]), 0, 10)
            scored.append((mean_absolute_error(yn[test_idx], pred), name, candidate, pred))
        mae, name, selected_model, pred = min(scored, key=lambda row: row[0])
        self.model = candidates[name].fit(Xn, yn)
        self.model_name = name
        self.metrics = {"mae": round(float(mae), 3), "rmse": round(float(mean_squared_error(yn[test_idx], pred) ** 0.5), 3), "r2": round(float(r2_score(yn[test_idx], pred)), 3) if len(test_idx) > 1 else 0.0, "validation_rows": int(len(test_idx))}
        importance = permutation_importance(selected_model, Xn[test_idx], yn[test_idx], n_repeats=8, random_state=42, scoring="neg_mean_absolute_error")
        self.feature_importance = sorted(
            [{"feature": feature, "importance": round(float(value), 4)} for feature, value in zip(FEATURES, importance.importances_mean)],
            key=lambda item: item["importance"], reverse=True,
        )
        joblib.dump({"model": self.model, "model_name": self.model_name, "metrics": self.metrics, "training_rows": self.training_rows, "feature_importance": self.feature_importance}, self.model_file)
        return {"trained": True, "model": name, "training_rows": len(y), "metrics": self.metrics, "feature_importance": self.feature_importance, "validation": "franchise-grouped holdout; rolling-origin features"}

    def analyze(self, franchise: dict[str, Any]) -> dict[str, Any]:
        import numpy as np
        from sklearn.cluster import KMeans
        from sklearn.ensemble import IsolationForest
        from sklearn.preprocessing import StandardScaler

        entries = sorted(
            (e for e in (franchise.get("entries") or []) if isinstance(e, dict)),
            key=lambda e: (e.get("year") or 9999, e.get("id") or 0),
        )
        rated = [e for e in entries if _as_float(e.get("rating")) is not None]
        ratings = [r for r in (_as_float(e.get("rating")) for e in rated) if r is not None]
        notes: list[str] = []

        anomalies: list[dict[str, Any]] = []
        if len(ratings) >= 4:
            try:
                values = np.asarray(ratings).reshape(-1, 1)
                labels = IsolationForest(contamination="auto", random_state=42).fit_predict(values)
                center = mean(ratings)
                for entry, label in zip(rated, labels):
                    if label == -1:
                        anomalies.append({"id": entry.get("id"), "title": entry.get("title"), "rating": entry.get("rating"), "deviation": round(float(entry["rating"]) - center, 2), "reason": "Statistical rating outlier relative to this franchise"})
            except Exception as exc:  # noqa: BLE001 - one analysis must not break the page
                notes.append(f"Outlier detection was skipped ({type(exc).__name__}).")

        forecast = None
        if len(ratings) >= 2:
            prior = [e for e in entries if _as_float(e.get("rating")) is not None]
            estimate: float | None = None
            method = "local linear trend baseline"
            confidence = "exploratory; capture franchises and train a model for cross-franchise prediction"
            if self.model is not None:
                try:
                    estimate = float(self.model.predict(np.asarray([_features(prior)]))[0])
                    method = self.model_name or "trained model"
                    confidence = "trained model"
                except Exception as exc:  # noqa: BLE001 - stale model must fall back
                    notes.append(
                        f"The saved model could not be applied ({type(exc).__name__}); "
                        "using the trend baseline instead. Retrain the model to refresh it."
                    )
                    estimate = None
            if estimate is None:
                estimate = ratings[-1] + _slope(ratings)
            estimate = float(np.clip(estimate, 0, 10))
            residual_scale = self.metrics.get("mae", 0.8) if isinstance(self.metrics, dict) else None
            if not residual_scale:
                residual_scale = pstdev(ratings) if len(ratings) > 2 else 0.8
            forecast = {"predicted_rating": round(estimate, 2), "lower_bound": round(max(0, estimate - 1.96 * residual_scale), 2), "upper_bound": round(min(10, estimate + 1.96 * residual_scale), 2), "method": method, "confidence_note": confidence}

        trend = _slope(ratings)
        cluster = None
        if len(ratings) >= 2:
            try:
                target_vector = self._profile(franchise)
                profiles = [(item, self._profile(item)) for item in self.datasets()]
                if len(profiles) >= 3:
                    matrix = np.asarray([row for _, row in profiles] + [target_vector], dtype=float)
                    # Cluster count is bounded so small datasets remain interpretable.
                    k = min(4, max(2, int(round(math.sqrt(len(profiles) / 2)))))
                    k = min(k, len(matrix) - 1)
                    scaled = StandardScaler().fit_transform(matrix)
                    labels = KMeans(n_clusters=k, random_state=42, n_init=10).fit_predict(scaled)
                    label = int(labels[-1])
                    members = [matrix[i] for i, value in enumerate(labels[:-1]) if int(value) == label]
                    centroid = np.mean(members, axis=0) if members else matrix[-1]
                    cluster = self._cluster_label(centroid)
                else:
                    cluster = self._cluster_label(np.asarray(target_vector)) + " (provisional; needs more franchises)"
            except Exception as exc:  # noqa: BLE001 - clustering is optional
                notes.append(f"Franchise clustering was skipped ({type(exc).__name__}).")

        return {"franchise": {"id": franchise.get("id"), "media_type": franchise.get("media_type"), "title": franchise.get("title")}, "descriptive": {"rated_entries": len(rated), "average_rating": round(mean(ratings), 2) if ratings else None, "rating_volatility": round(pstdev(ratings), 2) if len(ratings) > 1 else 0, "trend_per_entry": round(trend, 3), "trend_direction": "improving" if trend > .05 else "declining" if trend < -.05 else "flat"}, "prediction": forecast, "anomalies": anomalies, "cluster": cluster, "notes": notes, "model": self.status(), "methodology": "Predictions use only preceding rated entries. TMDB currently exposes present-day ratings, not historical rating snapshots; retrospective training therefore cannot fully eliminate temporal leakage. Predictions are exploratory, not guarantees."}

    @staticmethod
    def _profile(franchise: dict[str, Any]) -> list[float]:
        entries = [e for e in (franchise.get("entries") or []) if isinstance(e, dict)]
        values = [r for r in (_as_float(e.get("rating")) for e in entries) if r is not None]
        return [mean(values) if values else 0.0, pstdev(values) if len(values) > 1 else 0.0, _slope(values), float(len(values))]

    @staticmethod
    def _cluster_label(centroid: Any) -> str:
        import numpy as np
        _ = np
        average, volatility, slope, _count = [float(v) for v in centroid]
        if average >= 7.5 and volatility < 1.2:
            return "Consistently high-rated"
        if average <= 5.5:
            return "Lower-rated catalogue"
        if volatility >= 1.3:
            return "High-variance franchise"
        if slope >= .2:
            return "Upward-trending catalogue"
        if slope <= -.2:
            return "Downward-trending catalogue"
        return "Mixed / stable franchise"

    def clusters(self) -> dict[str, Any]:
        import numpy as np
        from sklearn.cluster import KMeans
        from sklearn.preprocessing import StandardScaler
        datasets = self.datasets()
        usable = [
            item
            for item in datasets
            if len([e for e in (item.get("entries") or []) if isinstance(e, dict) and _as_float(e.get("rating")) is not None]) >= 2
        ]
        if len(usable) < 3:
            return {"clusters": [], "captured_franchises": len(datasets), "message": "Capture at least three rated franchises to form clusters."}
        try:
            matrix = np.asarray([self._profile(item) for item in usable], dtype=float)
            k = min(4, max(2, int(round(math.sqrt(len(usable) / 2)))))
            scaled = StandardScaler().fit_transform(matrix)
            labels = KMeans(n_clusters=min(k, len(usable)), random_state=42, n_init=10).fit_predict(scaled)
            grouped: dict[str, list[dict[str, Any]]] = {}
            for item, label in zip(usable, labels):
                label_name = self._cluster_label(np.mean(matrix[labels == label], axis=0))
                grouped.setdefault(label_name, []).append({"id": item.get("id"), "media_type": item.get("media_type"), "title": item.get("title")})
        except Exception as exc:  # noqa: BLE001 - clustering is optional
            return {"clusters": [], "captured_franchises": len(datasets), "message": f"Clustering unavailable ({type(exc).__name__}). Capture more franchises and retry."}
        return {"clusters": [{"label": label, "franchises": items, "count": len(items)} for label, items in grouped.items()], "captured_franchises": len(datasets), "algorithm": "K-Means"}

    def status(self) -> dict[str, Any]:
        try:
            captured = len(self.datasets())
        except Exception:  # noqa: BLE001
            captured = 0
        return {"trained": self.model is not None, "model": self.model_name, "training_rows": self.training_rows, "metrics": self.metrics, "feature_importance": self.feature_importance, "captured_franchises": captured}
