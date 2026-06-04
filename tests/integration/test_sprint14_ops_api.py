from __future__ import annotations

from app.main import app
from fastapi.testclient import TestClient


def test_ops_dashboard_and_metrics_endpoints() -> None:
    client = TestClient(app)
    dashboard = client.get("/api/v1/ops/dashboard")
    assert dashboard.status_code == 200
    payload = dashboard.json()
    assert "dashboard" in payload
    assert "resource_usage" in payload["dashboard"]
    metrics = client.get("/api/v1/ops/metrics")
    assert metrics.status_code == 200
    metrics_payload = metrics.json()
    assert metrics_payload["otel_event"]["attributes"]["token"] == "***REDACTED***"


def test_upload_size_limit_returns_413(monkeypatch: object) -> None:
    from app.core.config import get_settings

    get_settings.cache_clear()
    assert hasattr(monkeypatch, "setenv")
    monkeypatch.setenv("GEORREF_MAX_UPLOAD_SIZE_MB", "1")
    client = TestClient(app)
    data = b"x" * (1024 * 1024 + 1)
    response = client.post(
        "/api/v1/uploads/images",
        files={"file": ("big.png", data, "image/png")},
    )
    assert response.status_code == 413
    get_settings.cache_clear()
