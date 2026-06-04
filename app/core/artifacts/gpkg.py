from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any, cast

from app.core.artifacts.geojson import matches_to_geojson
from app.domain.geometry import Bounds
from app.domain.matching import MatchSet


def write_matches_gpkg(
    path: str | Path,
    match_set: MatchSet,
    *,
    bounds: Bounds,
    reference_width: int,
    reference_height: int,
    georeference_origin: str,
    layer: str = "gcps_matches",
) -> Path:
    """Escreve matches em GeoPackage quando Fiona estiver disponível."""
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()

    collection = matches_to_geojson(
        match_set,
        bounds=bounds,
        reference_width=reference_width,
        reference_height=reference_height,
        georeference_origin=georeference_origin,
        name=layer,
    )

    fiona = importlib.import_module("fiona")
    schema: dict[str, Any] = {
        "geometry": "Point",
        "properties": {
            "match_id": "int",
            "matcher": "str:80",
            "accepted": "int",
            "image_x": "float",
            "image_y": "float",
            "reference_x": "float",
            "reference_y": "float",
            "distance": "float",
            "confidence": "float",
            "reject_reason": "str:160",
            "crs": "str:80",
            "origin": "str:80",
        },
    }
    open_collection = fiona.open
    with open_collection(
        output_path,
        mode="w",
        driver="GPKG",
        layer=layer,
        schema=schema,
        crs=bounds.crs,
    ) as sink:
        for feature in collection["features"]:
            properties = feature["properties"]
            sink.write(
                {
                    "type": "Feature",
                    "geometry": feature["geometry"],
                    "properties": {
                        "match_id": int(cast(int, properties["match_id"])),
                        "matcher": str(properties["matcher"]),
                        "accepted": int(bool(properties["accepted"])),
                        "image_x": float(cast(float, properties["image_x"])),
                        "image_y": float(cast(float, properties["image_y"])),
                        "reference_x": float(cast(float, properties["reference_x"])),
                        "reference_y": float(cast(float, properties["reference_y"])),
                        "distance": _optional_float(properties.get("distance")),
                        "confidence": _optional_float(properties.get("confidence")),
                        "reject_reason": _optional_string(properties.get("rejection_reason")),
                        "crs": str(properties["crs"]),
                        "origin": str(properties["georeference_origin"]),
                    },
                }
            )
    return output_path


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, int | float | str):
        return float(value)
    msg = "Valor não pode ser convertido para float."
    raise TypeError(msg)


def _optional_string(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def gpkg_is_readable(path: str | Path, *, layer: str = "gcps_matches") -> bool:
    fiona = importlib.import_module("fiona")
    open_collection = fiona.open
    with open_collection(path, layer=layer) as source:
        return len(source) >= 0


__all__ = ["gpkg_is_readable", "write_matches_gpkg"]
