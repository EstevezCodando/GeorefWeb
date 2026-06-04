from __future__ import annotations

from pathlib import Path
from typing import Annotated

import fiona  # type: ignore[import-untyped]
from fastapi import APIRouter, Depends, HTTPException
from shapely.geometry import mapping, shape

from app.core.config import Settings, get_settings

router = APIRouter(prefix="/api/v1/reference-grid", tags=["reference-grid"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _grid_path() -> Path:
    return Path(__file__).resolve().parents[1] / "data" / "mi_100k.gpkg"


@router.get("/mi-100k")
def get_mi_100k_grid(settings: SettingsDep) -> dict[str, object]:
    del settings
    path = _grid_path()
    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="Grade MI 100k não encontrada em app/data/mi_100k.gpkg.",
        )

    features: list[dict[str, object]] = []

    with fiona.open(path) as src:
        epsg = src.crs.to_epsg() if src.crs else None
        crs_name = f"EPSG:{epsg}" if epsg else "EPSG:3857"

        for item in src:
            props = dict(item.get("properties") or {})
            mi_value = props.get("mi") or props.get("MI") or props.get("Mi")

            geom = shape(item["geometry"])
            features.append(
                {
                    "type": "Feature",
                    "geometry": mapping(geom),
                    "properties": {"mi": mi_value},
                }
            )

    return {
        "type": "FeatureCollection",
        "name": "mi_100k",
        "crs": {"type": "name", "properties": {"name": crs_name}},
        "features": features,
    }


__all__ = ["router"]