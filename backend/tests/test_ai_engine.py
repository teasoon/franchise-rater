from __future__ import annotations

from app.ai.engine import AnalyticsStore, _features


def _franchise(identifier: int, ratings: list[float]) -> dict:
    return {
        "id": identifier,
        "media_type": "movie",
        "title": f"Series {identifier}",
        "entries": [
            {"id": identifier * 100 + i, "title": f"Film {i}", "year": 2000 + i * 3,
             "rating": rating, "vote_count": 1000 + i * 100, "runtime": 110}
            for i, rating in enumerate(ratings)
        ],
    }


def test_features_use_prior_entries_and_infer_release_gap():
    prior = [
        {"rating": 7.0, "vote_count": 100, "runtime": 100, "year": 2000},
        {"rating": 8.0, "vote_count": 200, "runtime": 120, "year": 2004},
    ]
    features = _features(prior)
    assert len(features) == 8
    assert features[0] == 7.5
    assert features[-1] == 4


def test_capture_persists_and_analysis_returns_forecast_and_outliers(tmp_path):
    store = AnalyticsStore(tmp_path / "analytics.sqlite3")
    franchise = _franchise(1, [8.0, 8.2, 3.0, 8.1, 8.0])
    store.capture(franchise)
    result = store.analyze(franchise)
    assert result["prediction"] is not None
    assert result["prediction"]["method"] == "local linear trend baseline"
    assert result["descriptive"]["rated_entries"] == 5
    assert result["anomalies"]
    assert store.status()["captured_franchises"] == 1


def test_training_requires_sufficient_rolling_origin_examples(tmp_path):
    store = AnalyticsStore(tmp_path / "analytics.sqlite3")
    store.capture(_franchise(1, [7.0, 7.2, 7.4]))
    result = store.train()
    assert result["trained"] is False
    assert result["training_rows"] == 1


def test_training_fits_model_from_captured_franchises(tmp_path):
    store = AnalyticsStore(tmp_path / "analytics.sqlite3")
    for i in range(1, 9):
        store.capture(_franchise(i, [6.0 + i * .1, 6.2 + i * .1, 6.4 + i * .1, 6.3 + i * .1, 6.5 + i * .1]))
    result = store.train()
    assert result["trained"] is True
    assert result["training_rows"] >= 8
    assert result["metrics"]["mae"] >= 0
    analysis = store.analyze(_franchise(20, [7.0, 7.2, 7.4]))
    assert analysis["prediction"]["method"] == result["model"]


def test_trained_model_is_persisted_and_reloaded(tmp_path):
    db_path = tmp_path / "analytics.sqlite3"
    store = AnalyticsStore(db_path)
    for i in range(1, 9):
        store.capture(_franchise(i, [6.0 + i * .1, 6.2 + i * .1, 6.4 + i * .1, 6.3 + i * .1, 6.5 + i * .1]))
    result = store.train()
    assert result["trained"]
    restored = AnalyticsStore(db_path)
    assert restored.status()["trained"] is True
    assert restored.status()["model"] == result["model"]


def test_ai_routes_are_registered(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as client:
        status = client.get("/api/ai/status")
        clusters = client.get("/api/ai/clusters")
    assert status.status_code == 200
    assert status.json()["trained"] is False
    assert clusters.status_code == 200
    assert "clusters" in clusters.json()


def test_kmeans_cluster_groups_captured_franchises(tmp_path):
    store = AnalyticsStore(tmp_path / "analytics.sqlite3")
    store.capture(_franchise(1, [8.0, 8.1, 8.2]))
    store.capture(_franchise(2, [8.2, 8.3, 8.4]))
    store.capture(_franchise(3, [4.0, 4.2, 4.1]))
    result = store.clusters()
    assert result["algorithm"] == "K-Means"
    assert sum(cluster["count"] for cluster in result["clusters"]) == 3


def test_capture_keeps_history_but_training_uses_latest_snapshot(tmp_path):
    store = AnalyticsStore(tmp_path / "analytics.sqlite3")
    first = _franchise(9, [6.0, 6.2, 6.4])
    store.capture(first)
    updated = _franchise(9, [7.0, 7.2, 7.4])
    store.capture(updated)
    assert len(store.datasets()) == 1
    assert store.datasets()[0]["entries"][0]["rating"] == 7.0
    with store._connect() as db:
        assert db.execute("SELECT COUNT(*) FROM franchise_snapshots").fetchone()[0] == 2


def test_ai_mutation_endpoints_can_be_protected_by_admin_token(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    monkeypatch.setenv("FRANCHISE_RATER_DATA_DIR", str(tmp_path))
    app = create_app(Settings(tmdb_token="test-token", ai_admin_token="secret"))
    with TestClient(app) as client:
        assert client.post("/api/ai/train").status_code == 403
        allowed = client.post("/api/ai/train", headers={"X-AI-Admin-Token": "secret"})
    assert allowed.status_code == 200
    assert allowed.json()["trained"] is False


class _BrokenModel:
    def predict(self, _values):
        raise ValueError("incompatible model")


def test_stale_saved_model_falls_back_to_trend_baseline(tmp_path):
    store = AnalyticsStore(tmp_path / "analytics.sqlite3")
    store.capture(_franchise(1, [7.0, 7.2, 7.4]))
    store.model = _BrokenModel()
    store.model_name = "legacy model"
    result = store.analyze(_franchise(1, [7.0, 7.2, 7.4]))
    assert result["prediction"]["method"] == "local linear trend baseline"
    assert any("saved model" in note.lower() for note in result["notes"])


def test_malformed_captured_payload_is_skipped(tmp_path):
    store = AnalyticsStore(tmp_path / "analytics.sqlite3")
    with store._connect() as db:
        db.execute(
            "INSERT INTO franchise_snapshots(media_type,tmdb_id,title,payload) VALUES(?,?,?,?)",
            ("movie", 999, "Broken", "{not valid json"),
        )
    assert store.datasets() == []
    assert store.status()["captured_franchises"] == 0


def test_corrupt_database_is_quarantined_and_recreated(tmp_path):
    db_path = tmp_path / "analytics.sqlite3"
    db_path.write_bytes(b"this is not a sqlite database")
    store = AnalyticsStore(db_path)
    assert store.status()["captured_franchises"] == 0
    assert list(tmp_path.glob("analytics.sqlite3.corrupt-*"))
