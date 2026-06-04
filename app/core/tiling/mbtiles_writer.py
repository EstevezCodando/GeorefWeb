from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from app.core.tiling.math import xyz_to_tms_y
from app.core.tiling.types import CachedTile, TileCacheRequest, TileCacheSummary
from app.domain.geometry import bounds_to_epsg3857, bounds_to_epsg4326


@dataclass(frozen=True, slots=True)
class MBTilesWriter:
    path: Path

    def initialize(self, request: TileCacheRequest) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            self.path.unlink()
        with closing(sqlite3.connect(self.path)) as connection:
            connection.execute("CREATE TABLE metadata (name TEXT, value TEXT)")
            connection.execute(
                "CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER, "
                "tile_row INTEGER, tile_data BLOB)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX tile_index ON tiles "
                "(zoom_level, tile_column, tile_row)"
            )
            metadata = self._metadata(request)
            connection.executemany("INSERT INTO metadata VALUES (?, ?)", metadata.items())
            connection.commit()

    def write_tile(self, tile: CachedTile) -> None:
        with closing(sqlite3.connect(self.path)) as connection:
            connection.execute(
                "INSERT OR REPLACE INTO tiles VALUES (?, ?, ?, ?)",
                (
                    tile.coord.z,
                    tile.coord.x,
                    xyz_to_tms_y(tile.coord.y, tile.coord.z),
                    tile.content,
                ),
            )
            connection.commit()

    def update_summary_metadata(self, summary: TileCacheSummary) -> None:
        with closing(sqlite3.connect(self.path)) as connection:
            connection.execute(
                "INSERT INTO metadata VALUES (?, ?)",
                ("georref:summary", json.dumps(summary_to_json(summary), ensure_ascii=False)),
            )
            connection.commit()

    def _metadata(self, request: TileCacheRequest) -> dict[str, str]:
        source = request.source
        bounds_4326 = bounds_to_epsg4326(request.bounds)
        bounds_3857 = bounds_to_epsg3857(request.bounds)
        return {
            "name": source.name or source.id,
            "type": "baselayer",
            "version": "1.1",
            "format": "png" if "png" in source.image_format.lower() else "jpg",
            "bounds": (
                f"{bounds_4326.minx},{bounds_4326.miny},"
                f"{bounds_4326.maxx},{bounds_4326.maxy}"
            ),
            "georref:bounds_epsg3857": (
                f"{bounds_3857.minx},{bounds_3857.miny},"
                f"{bounds_3857.maxx},{bounds_3857.maxy}"
            ),
            "minzoom": str(request.zoom_min),
            "maxzoom": str(request.zoom_max),
            "attribution": source.attribution or "",
            "georref:source_id": source.id,
            "georref:source_kind": source.kind.value,
            "georref:provider": source.provider or "",
            "georref:license_url": source.license_url or "",
            "georref:accepted_terms": str(source.accepted_terms).lower(),
            "georref:user_agent": request.user_agent,
        }


def summary_to_json(summary: TileCacheSummary) -> dict[str, object]:
    return {
        "mbtiles_path": summary.mbtiles_path,
        "source_id": summary.source_id,
        "zoom_min": summary.zoom_min,
        "zoom_max": summary.zoom_max,
        "requested_tiles": summary.requested_tiles,
        "written_tiles": summary.written_tiles,
        "missing_tiles": summary.missing_tiles,
        "skipped_tiles": summary.skipped_tiles,
        "size_bytes": summary.size_bytes,
        "bounds": {
            "minx": summary.bounds.minx,
            "miny": summary.bounds.miny,
            "maxx": summary.bounds.maxx,
            "maxy": summary.bounds.maxy,
            "crs": summary.bounds.crs,
        },
        "warnings": list(summary.warnings),
    }


__all__ = ["MBTilesWriter", "summary_to_json"]
