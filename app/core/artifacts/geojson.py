from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, TypedDict

from app.domain.geometry import Bounds
from app.domain.matching import MatchCandidate, MatchSet

JsonScalar = None | bool | int | float | str
JsonValue = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]
JsonObject = dict[str, JsonValue]


class _Feature(TypedDict):
    type: Literal["Feature"]
    geometry: JsonObject
    properties: JsonObject


class _FeatureCollection(TypedDict):
    type: Literal["FeatureCollection"]
    name: str
    features: list[_Feature]


def reference_pixel_to_world(
    *,
    reference_x: float,
    reference_y: float,
    reference_width: int,
    reference_height: int,
    bounds: Bounds,
) -> tuple[float, float]:
    """Converte coordenada de pixel da referência para coordenada geográfica/projetada."""
    if reference_width <= 0 or reference_height <= 0:
        msg = "Dimensões da referência devem ser positivas."
        raise ValueError(msg)
    x = bounds.minx + (reference_x / float(reference_width)) * bounds.width
    y = bounds.maxy - (reference_y / float(reference_height)) * bounds.height
    return x, y


def match_to_feature(
    match: MatchCandidate,
    *,
    index: int,
    bounds: Bounds,
    reference_width: int,
    reference_height: int,
    matcher_name: str,
    georeference_origin: str,
) -> _Feature:
    lon_or_x, lat_or_y = reference_pixel_to_world(
        reference_x=match.reference_x,
        reference_y=match.reference_y,
        reference_width=reference_width,
        reference_height=reference_height,
        bounds=bounds,
    )
    properties: JsonObject = {
        "match_id": index,
        "matcher": matcher_name,
        "accepted": match.accepted,
        "image_x": match.image_x,
        "image_y": match.image_y,
        "reference_x": match.reference_x,
        "reference_y": match.reference_y,
        "distance": match.distance,
        "confidence": match.confidence,
        "rejection_reason": match.rejection_reason,
        "crs": bounds.crs,
        "georeference_origin": georeference_origin,
    }
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon_or_x, lat_or_y]},
        "properties": properties,
    }


def matches_to_geojson(
    match_set: MatchSet,
    *,
    bounds: Bounds,
    reference_width: int,
    reference_height: int,
    georeference_origin: str,
    name: str = "gcps_matches",
) -> _FeatureCollection:
    features = [
        match_to_feature(
            match,
            index=index,
            bounds=bounds,
            reference_width=reference_width,
            reference_height=reference_height,
            matcher_name=match_set.matcher_name,
            georeference_origin=georeference_origin,
        )
        for index, match in enumerate(match_set.candidates, start=1)
    ]
    return {"type": "FeatureCollection", "name": name, "features": features}


def write_matches_geojson(
    path: str | Path,
    match_set: MatchSet,
    *,
    bounds: Bounds,
    reference_width: int,
    reference_height: int,
    georeference_origin: str,
    name: str = "gcps_matches",
) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    collection = matches_to_geojson(
        match_set,
        bounds=bounds,
        reference_width=reference_width,
        reference_height=reference_height,
        georeference_origin=georeference_origin,
        name=name,
    )
    output_path.write_text(
        json.dumps(collection, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return output_path


def read_geojson_object(path: str | Path) -> JsonObject:
    return dict(json.loads(Path(path).read_text(encoding="utf-8")))


__all__ = [
    "JsonObject",
    "JsonValue",
    "match_to_feature",
    "matches_to_geojson",
    "read_geojson_object",
    "reference_pixel_to_world",
    "write_matches_geojson",
]
