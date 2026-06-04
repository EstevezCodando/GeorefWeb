from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.artifacts.checksum import sha256_file
from app.domain.geometry import Bounds


def write_stac_item(
    path: str | Path,
    *,
    item_id: str,
    bounds: Bounds,
    cog_path: str | Path,
    assets: dict[str, str | Path],
    properties: dict[str, Any] | None = None,
) -> Path:
    """Escreve metadados STAC-like mínimos para outputs do job."""
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cog = Path(cog_path)
    asset_payload: dict[str, dict[str, Any]] = {
        "cog": {
            "href": str(cog),
            "type": "image/tiff; application=geotiff; profile=cloud-optimized",
            "roles": ["data"],
            "checksum:sha256": sha256_file(cog),
            "file:size": cog.stat().st_size,
        }
    }
    for key, asset_path in assets.items():
        p = Path(asset_path)
        asset_payload[key] = {
            "href": str(p),
            "type": _media_type_for_path(p),
            "roles": ["metadata" if p.suffix.lower() == ".json" else "data"],
            "checksum:sha256": sha256_file(p),
            "file:size": p.stat().st_size,
        }

    payload: dict[str, Any] = {
        "stac_version": "1.0.0-like",
        "type": "Feature",
        "id": item_id,
        "bbox": [bounds.minx, bounds.miny, bounds.maxx, bounds.maxy],
        "geometry": bounds.to_geojson_geometry(),
        "properties": {
            "datetime": datetime.now(UTC).isoformat(),
            "proj:epsg": _epsg_from_crs(bounds.crs),
            "proj:wkt2": bounds.crs,
            **(properties or {}),
        },
        "links": [],
        "assets": asset_payload,
    }
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return output_path


def _media_type_for_path(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".geojson":
        return "application/geo+json"
    if suffix == ".gpkg":
        return "application/geopackage+sqlite3"
    if suffix == ".json":
        return "application/json"
    if suffix in {".tif", ".tiff"}:
        return "image/tiff; application=geotiff"
    return "application/octet-stream"


def _epsg_from_crs(crs: str) -> int | None:
    if crs.upper().startswith("EPSG:"):
        try:
            return int(crs.split(":", maxsplit=1)[1])
        except ValueError:
            return None
    return None


__all__ = ["write_stac_item"]
