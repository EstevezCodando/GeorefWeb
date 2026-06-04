from __future__ import annotations

import uuid

import cv2
from app.core.search.mock_tiles import mock_tile_image
from app.core.tiling.math import tile_bounds
from app.core.tiling.types import TileCoord
from app.main import app
from fastapi.testclient import TestClient


def _png_bytes(coord: TileCoord) -> bytes:
    image = mock_tile_image(coord)
    ok, encoded = cv2.imencode(".png", cv2.cvtColor(image, cv2.COLOR_RGB2BGR))
    assert ok
    return bytes(encoded)


def test_real_location_search_api_uses_uploaded_image_against_real_index() -> None:
    client = TestClient(app)
    coord = TileCoord(z=3, x=2, y=3)
    bounds = tile_bounds(coord)
    suffix = uuid.uuid4().hex[:8]

    uploaded = client.post(
        "/api/v1/uploads/images",
        files={"file": ("query.png", _png_bytes(coord), "image/png")},
    )
    assert uploaded.status_code == 201
    asset_uri = uploaded.json()["asset_uri"]

    created = client.post(
        "/api/v1/location-search/indexes",
        json={
            "index_id": f"real-mock-{suffix}",
            "mode": "real",
            "source_id": "mock_xyz",
            "kind": "xyz",
            "url_template": "mock://tiles/{z}/{x}/{y}",
            "accepted_terms": True,
            "bounds": {
                "minx": bounds.minx,
                "miny": bounds.miny,
                "maxx": bounds.maxx,
                "maxy": bounds.maxy,
                "crs": bounds.crs,
            },
            "zoom": coord.z,
            "max_tiles": 4,
            "allow_demo": True,
        },
    )
    assert created.status_code == 200
    assert created.json()["real_reference_index"] is True

    searched = client.post(
        "/api/v1/location-search/jobs",
        json={
            "index_id": created.json()["index_id"],
            "query_asset_uri": asset_uri,
            "max_candidates": 3,
        },
    )
    assert searched.status_code == 200
    payload = searched.json()
    assert payload["real_reference_index"] is True
    assert payload["candidates"][0]["patch_id"] == "mock_xyz-z3-x2-y3"
    assert payload["candidates"][0]["score_visual"] > 0.99
