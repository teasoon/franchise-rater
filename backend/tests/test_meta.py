from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_reports_tmdb_and_cache(app) -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["tmdb_configured"] is True
    assert body["cache"] == "memory"


def test_security_headers_allow_bundled_fonts(app) -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")

    csp = response.headers["content-security-policy"]
    assert "https://fonts.googleapis.com" in csp
    assert "https://fonts.gstatic.com" in csp
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
