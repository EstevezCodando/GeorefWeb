from __future__ import annotations

from app.main import app
from fastapi.testclient import TestClient


def test_location_search_api_builds_index_and_returns_candidates() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/v1/location-search/indexes",
        json={"index_id": "api-fixture", "mode": "demo", "allow_demo": True},
    )
    assert created.status_code == 200
    index_payload = created.json()
    assert index_payload["status"] == "ready"
    assert index_payload["patch_count"] == 3

    searched = client.post(
        "/api/v1/location-search/jobs",
        json={
            "index_id": "api-fixture",
            "query_kind": "brasilia",
            "max_candidates": 2,
            "allow_demo": True,
        },
    )
    assert searched.status_code == 200
    payload = searched.json()
    assert payload["used_precomputed_index"] is True
    assert payload["rendered_whole_brazil"] is False
    assert payload["candidates"][0]["patch_id"] == "brasilia-001"
