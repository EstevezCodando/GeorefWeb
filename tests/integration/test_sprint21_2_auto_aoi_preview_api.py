from __future__ import annotations

import uuid

import cv2
import numpy as np
from app.main import app
from fastapi.testclient import TestClient


def _query_png_bytes(value: int = 180) -> bytes:
    image = np.full((32, 32, 3), value, dtype=np.uint8)
    image[8:24, 14:18, :] = min(255, value + 40)
    image[14:18, 8:24, :] = max(0, value - 40)
    ok, encoded = cv2.imencode(".png", cv2.cvtColor(image, cv2.COLOR_RGB2BGR))
    assert ok
    return bytes(encoded)


def _upload(client: TestClient, filename: str) -> str:
    response = client.post(
        "/api/v1/uploads/images",
        files={"file": (filename, _query_png_bytes(), "image/png")},
    )
    assert response.status_code == 201
    return str(response.json()["asset_uri"])


def test_auto_aoi_preview_endpoint_returns_decision_per_batch_image_and_artifacts() -> None:
    client = TestClient(app)
    suffix = uuid.uuid4().hex[:8]

    created = client.post(
        "/api/v1/location-search/indexes",
        json={"index_id": f"auto-aoi-preview-{suffix}", "mode": "demo", "allow_demo": True},
    )
    assert created.status_code == 200
    index_id = str(created.json()["index_id"])

    asset_1 = _upload(client, f"query_a_{suffix}.png")
    asset_2 = _upload(client, f"query_b_{suffix}.png")

    batch = client.post(
        "/api/v1/location-search/batch-jobs",
        json={
            "index_id": index_id,
            "query_asset_uris": [asset_1, asset_2],
            "max_candidates_per_image": 3,
            "cluster_distance_meters": 1_000.0,
            "min_images_supporting_cluster": 2,
        },
    )
    assert batch.status_code == 200
    batch_payload = batch.json()
    assert batch_payload["clusters"]

    preview = client.post(
        f"/api/v1/location-search/batch-jobs/{batch_payload['job_id']}/auto-aois/preview",
        json={"mode": "balanced", "export_artifacts": True},
    )
    assert preview.status_code == 200
    payload = preview.json()

    assert payload["job_id"] == batch_payload["job_id"]
    assert payload["index_id"] == index_id
    assert payload["mode"] == "balanced"
    assert len(payload["decisions"]) == 2
    assert payload["summary"]["image_count"] == len(payload["decisions"])
    assert payload["summary"]["auto_aoi_count"] + payload["summary"]["fallback_count"] == 2
    assert any(name.endswith(".geojson") for name in payload["artifacts"])
    assert any(name.endswith(".gpkg") for name in payload["artifacts"])
    assert any(decision["bounds"]["crs"] for decision in payload["decisions"])
