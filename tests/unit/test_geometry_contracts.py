import math

import pytest
from app.api.schemas import BoundsSchema, GeoPolygonSchema
from app.domain.geometry import Bounds, GeometryValidationError, GeoPolygon
from pydantic import ValidationError

RIO_POLYGON = {
    "type": "Polygon",
    "coordinates": [
        [
            [-43.21, -22.93],
            [-43.16, -22.93],
            [-43.16, -22.88],
            [-43.21, -22.88],
            [-43.21, -22.93],
        ]
    ],
}


def test_bounds_rejects_inverted_bbox() -> None:
    with pytest.raises(GeometryValidationError, match="minx"):
        Bounds(minx=10, miny=0, maxx=5, maxy=1, crs="EPSG:4326")


def test_geojson_polygon_epsg4326_area_km2() -> None:
    polygon = GeoPolygon.from_geojson(RIO_POLYGON, "EPSG:4326")

    assert polygon.area_km2() > 20
    assert polygon.area_km2() < 40


def test_geojson_polygon_epsg3857_area_km2() -> None:
    schema = GeoPolygonSchema(
        crs="EPSG:3857",
        geometry={
            "type": "Polygon",
            "coordinates": [[ [0, 0], [1000, 0], [1000, 1000], [0, 1000], [0, 0] ]],
        },
    )

    assert math.isclose(schema.to_domain().area_km2(), 1.0)


def test_invalid_geometry_returns_clear_validation_error() -> None:
    with pytest.raises(ValidationError, match="geometry deve ser GeoJSON Polygon"):
        GeoPolygonSchema(crs="EPSG:4326", geometry={"type": "Point", "coordinates": [0, 0]})


def test_missing_crs_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Field required"):
        GeoPolygonSchema.model_validate({"geometry": RIO_POLYGON})


def test_bounds_schema_rejects_invalid_latitude() -> None:
    with pytest.raises(ValidationError, match="latitude"):
        BoundsSchema(minx=-43, miny=-100, maxx=-42, maxy=-95, crs="EPSG:4326")
