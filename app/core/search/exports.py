from __future__ import annotations

import json
from pathlib import Path

from app.core.search.types import CandidateRegion, LocationSearchResult


def candidates_to_geojson(candidates: tuple[CandidateRegion, ...]) -> dict[str, object]:
    return {
        "type": "FeatureCollection",
        "features": [_candidate_feature(candidate) for candidate in candidates],
    }


def write_candidates_geojson(result: LocationSearchResult, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = candidates_to_geojson(result.candidates)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return path


def write_candidates_gpkg(
    result: LocationSearchResult,
    path: Path,
    *,
    layer: str = "candidates",
) -> Path:
    import fiona  # type: ignore[import-untyped]
    from fiona.crs import CRS  # type: ignore[import-untyped]

    path.parent.mkdir(parents=True, exist_ok=True)
    schema = {
        "geometry": "Polygon",
        "properties": {
            "candidate": "str:80",
            "patch_id": "str:80",
            "rank": "int",
            "score": "float",
            "visual": "float",
            "geom": "float",
            "inliers": "int",
            "rmse": "float",
            "method": "str:80",
            "source_id": "str:80",
            "status": "str:40",
        },
    }
    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer=layer,
        schema=schema,
        crs=CRS.from_epsg(4326),
    ) as sink:
        for candidate in result.candidates:
            feature = _candidate_feature(candidate)
            properties = feature["properties"]
            assert isinstance(properties, dict)
            feature["properties"] = {key: properties[key] for key in schema["properties"]}
            sink.write(feature)
    return path


def _candidate_feature(candidate: CandidateRegion) -> dict[str, object]:
    b = candidate.bounds
    return {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [b.minx, b.miny],
                    [b.maxx, b.miny],
                    [b.maxx, b.maxy],
                    [b.minx, b.maxy],
                    [b.minx, b.miny],
                ]
            ],
        },
        "properties": {
            "candidate": candidate.candidate_id,
            "patch_id": candidate.patch_id,
            "rank": candidate.rank,
            "score": candidate.score_total,
            "visual": candidate.score_visual,
            "geom": candidate.score_geom,
            "inliers": candidate.inliers,
            "rmse": candidate.rmse,
            "method": candidate.method,
            "zoom": candidate.zoom,
            "source_id": candidate.source_id,
            "status": candidate.status,
            "warning": candidate.warning,
        },
    }
