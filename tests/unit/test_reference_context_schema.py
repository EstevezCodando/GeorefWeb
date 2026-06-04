import json

import pytest
from app.api.schemas import BoundsSchema, ReferenceAssetSchema, ReferenceContextSchema
from app.domain.assets import ReferenceType
from pydantic import ValidationError


def build_reference_context_schema() -> ReferenceContextSchema:
    bounds = BoundsSchema(minx=-43.3, miny=-23.0, maxx=-43.1, maxy=-22.8, crs="EPSG:4326")
    reference = ReferenceAssetSchema(
        asset_id="ref-1",
        reference_type=ReferenceType.MBTILES,
        uri="asset://references/rio.mbtiles",
        crs="EPSG:4326",
        bounds=bounds,
        metadata={"source": "fixture"},
    )
    return ReferenceContextSchema(
        context_id="ctx-1",
        reference=reference,
        rendered_image_uri="asset://contexts/ctx-1/reference.png",
        bounds=bounds,
        crs="EPSG:4326",
        pixel_size_x=1.0,
        pixel_size_y=1.0,
        width=512,
        height=512,
        feature_count=128,
        descriptors_uri="asset://contexts/ctx-1/descriptors.npz",
        keypoints_uri="asset://contexts/ctx-1/keypoints.parquet",
        metadata={"renderer": "fixture"},
    )


def test_reference_context_roundtrip_serializes_metadata_only() -> None:
    schema = build_reference_context_schema()
    payload = schema.model_dump(mode="json")
    encoded = json.dumps(payload)
    restored = ReferenceContextSchema.model_validate_json(encoded)

    assert restored.to_domain().context_id == "ctx-1"
    assert restored.descriptors_uri is not None
    assert "descriptors" not in payload["metadata"]
    assert "keypoints" not in payload["metadata"]


def test_reference_context_rejects_heavy_arrays_in_metadata() -> None:
    schema = build_reference_context_schema()
    payload = schema.model_dump(mode="json")
    payload["metadata"]["descriptors"] = [[1.0, 2.0, 3.0]]

    with pytest.raises(ValidationError, match="arrays pesados"):
        ReferenceContextSchema.model_validate(payload)
