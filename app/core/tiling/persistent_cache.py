from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np

from app.core.runtime import reject_mock_tile_source_if_disabled
from app.core.search.mock_tiles import mock_tile_image
from app.core.tiling.fetcher import RateLimiter, TileFetcher
from app.core.tiling.math import iter_tiles, xyz_to_tms_y
from app.core.tiling.types import (
    CachedTile,
    TileCacheError,
    TileCacheRequest,
    TileCoord,
)
from app.domain.geometry import bounds_to_epsg3857, bounds_to_epsg4326


@dataclass(frozen=True, slots=True)
class PersistentTileCacheProgress:
    mbtiles_path: str
    source_id: str
    requested_tiles: int
    downloaded_tiles: int
    failed_tiles: int
    pending_tiles: int
    skipped_tiles: int
    percent_complete: float
    complete: bool
    warnings: tuple[str, ...] = ()

    def to_json(self) -> dict[str, object]:
        return {
            "mbtiles_path": self.mbtiles_path,
            "source_id": self.source_id,
            "requested_tiles": self.requested_tiles,
            "downloaded_tiles": self.downloaded_tiles,
            "failed_tiles": self.failed_tiles,
            "pending_tiles": self.pending_tiles,
            "skipped_tiles": self.skipped_tiles,
            "percent_complete": self.percent_complete,
            "complete": self.complete,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True, slots=True)
class PersistentTileCacheService:
    """Cria e retoma MBTiles com estado persistente por tile."""

    def create_or_resume(
        self,
        request: TileCacheRequest,
        *,
        should_cancel: Callable[[], bool] | None = None,
    ) -> PersistentTileCacheProgress:
        request.validate()
        try:
            reject_mock_tile_source_if_disabled(
                request.source.url_template,
                allow_demo=request.allow_demo,
            )
        except ValueError as exc:
            raise TileCacheError(str(exc)) from exc
        coords = iter_tiles(request.bounds, request.zoom_min, request.zoom_max)
        if len(coords) > request.max_tiles:
            raise TileCacheError(
                f"Cota excedida: {len(coords)} tiles solicitados > limite {request.max_tiles}."
            )
        output_path = Path(request.output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        _initialize_schema(output_path, request)
        _ensure_state_rows(output_path, coords)

        fetcher = TileFetcher(
            source=request.source,
            timeout_seconds=request.timeout_seconds,
            retries=request.retries,
            backoff_seconds=request.backoff_seconds,
            user_agent=request.user_agent,
            rate_limiter=RateLimiter(request.min_interval_seconds),
        )
        max_bytes = int(request.max_mb * 1024 * 1024)
        warnings: list[str] = []
        for coord in _pending_or_failed_coords(output_path):
            if should_cancel is not None and should_cancel():
                warnings.append("cancel_requested")
                break
            current_size = output_path.stat().st_size if output_path.exists() else 0
            if current_size > max_bytes:
                warnings.append("max_mb_exceeded")
                break
            try:
                tile: CachedTile | None
                if _is_mock(request):
                    tile = _mock_cached_tile(request, coord)
                else:
                    tile = fetcher.fetch(coord)

                if tile is None:
                    _update_state(output_path, coord, "failed", "tile_missing")
                    continue

                if current_size + len(tile.content) > max_bytes:
                    _update_state(output_path, coord, "skipped", "max_mb_exceeded")
                    warnings.append("max_mb_exceeded")
                    break
                _write_tile(output_path, tile)
                _update_state(output_path, coord, "downloaded", None)
            except Exception as exc:
                _update_state(output_path, coord, "failed", str(exc))
        progress = read_progress(output_path, source_id=request.source.id)
        _write_summary_metadata(output_path, progress, warnings=tuple(dict.fromkeys(warnings)))
        return read_progress(output_path, source_id=request.source.id)


def read_progress(path: Path, *, source_id: str | None = None) -> PersistentTileCacheProgress:
    if not path.exists():
        raise FileNotFoundError(f"MBTiles não encontrado: {path}")
    with closing(sqlite3.connect(path)) as connection:
        rows = connection.execute(
            "SELECT status, COUNT(*) FROM tile_download_state GROUP BY status"
        ).fetchall()
        counts = {str(status): int(count) for status, count in rows}
        total = sum(counts.values())
        downloaded = counts.get("downloaded", 0)
        failed = counts.get("failed", 0)
        pending = counts.get("pending", 0)
        skipped = counts.get("skipped", 0)
        metadata_source = source_id or _metadata_value(connection, "georref:source_id") or "unknown"
    percent = 0.0 if total == 0 else round(downloaded / total * 100.0, 4)
    return PersistentTileCacheProgress(
        mbtiles_path=str(path),
        source_id=metadata_source,
        requested_tiles=total,
        downloaded_tiles=downloaded,
        failed_tiles=failed,
        pending_tiles=pending,
        skipped_tiles=skipped,
        percent_complete=percent,
        complete=total > 0 and downloaded == total,
    )


def _initialize_schema(path: Path, request: TileCacheRequest) -> None:
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS metadata (name TEXT, value TEXT)")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS tiles ("
            "zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB)"
        )
        connection.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS tile_index ON tiles "
            "(zoom_level, tile_column, tile_row)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS tile_download_state ("
            "z INTEGER NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL, "
            "status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, "
            "last_error TEXT, updated_at TEXT NOT NULL, PRIMARY KEY (z, x, y))"
        )
        bounds_4326 = bounds_to_epsg4326(request.bounds)
        bounds_3857 = bounds_to_epsg3857(request.bounds)
        metadata = {
            "name": request.source.name or request.source.id,
            "type": "baselayer",
            "version": "1.1",
            "format": "png" if "png" in request.source.image_format.lower() else "jpg",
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
            "attribution": request.source.attribution or "",
            "georref:source_id": request.source.id,
            "georref:source_kind": request.source.kind.value,
            "georref:provider": request.source.provider or "",
            "georref:accepted_terms": str(request.source.accepted_terms).lower(),
            "georref:user_agent": request.user_agent,
            "georref:persistent_cache": "true",
        }
        for key, value in metadata.items():
            connection.execute("DELETE FROM metadata WHERE name=?", (key,))
            connection.execute("INSERT INTO metadata VALUES (?, ?)", (key, value))
        connection.commit()


def _ensure_state_rows(path: Path, coords: list[TileCoord]) -> None:
    now = _utc_now()
    with closing(sqlite3.connect(path)) as connection:
        connection.executemany(
            "INSERT OR IGNORE INTO tile_download_state "
            "(z, x, y, status, attempts, last_error, updated_at) VALUES (?, ?, ?, ?, 0, NULL, ?)",
            ((coord.z, coord.x, coord.y, "pending", now) for coord in coords),
        )
        connection.commit()


def _pending_or_failed_coords(path: Path) -> tuple[TileCoord, ...]:
    with closing(sqlite3.connect(path)) as connection:
        rows = connection.execute(
            "SELECT z, x, y FROM tile_download_state WHERE status IN ('pending', 'failed') "
            "ORDER BY z, x, y"
        ).fetchall()
    return tuple(TileCoord(z=int(z), x=int(x), y=int(y)) for z, x, y in rows)


def _write_tile(path: Path, tile: CachedTile) -> None:
    with closing(sqlite3.connect(path)) as connection:
        connection.execute(
            "INSERT OR REPLACE INTO tiles VALUES (?, ?, ?, ?)",
            (tile.coord.z, tile.coord.x, xyz_to_tms_y(tile.coord.y, tile.coord.z), tile.content),
        )
        connection.commit()


def _update_state(path: Path, coord: TileCoord, status: str, error: str | None) -> None:
    with closing(sqlite3.connect(path)) as connection:
        connection.execute(
            "UPDATE tile_download_state SET status=?, attempts=attempts+1, last_error=?, "
            "updated_at=? WHERE z=? AND x=? AND y=?",
            (status, error, _utc_now(), coord.z, coord.x, coord.y),
        )
        connection.commit()


def _write_summary_metadata(
    path: Path,
    progress: PersistentTileCacheProgress,
    *,
    warnings: tuple[str, ...],
) -> None:
    payload = progress.to_json() | {"warnings": list(warnings)}
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("DELETE FROM metadata WHERE name=?", ("georref:progress",))
        connection.execute(
            "INSERT INTO metadata VALUES (?, ?)",
            ("georref:progress", json.dumps(payload, ensure_ascii=False, sort_keys=True)),
        )
        connection.commit()


def _metadata_value(connection: sqlite3.Connection, key: str) -> str | None:
    row = connection.execute("SELECT value FROM metadata WHERE name=?", (key,)).fetchone()
    return None if row is None else str(row[0])


def _is_mock(request: TileCacheRequest) -> bool:
    return request.source.url_template.startswith(("mock://", "fixture://"))


def _mock_cached_tile(request: TileCacheRequest, coord: TileCoord) -> CachedTile:
    image = mock_tile_image(coord)
    ok, encoded = cv2.imencode(".png", cv2.cvtColor(image, cv2.COLOR_RGB2BGR))
    if not ok:
        raise TileCacheError("Falha ao codificar tile mock.")
    return CachedTile(
        coord=coord,
        content=np.asarray(encoded).tobytes(),
        content_type="image/png",
        url=request.source.url_template,
    )


def _utc_now() -> str:
    return datetime.now(tz=UTC).isoformat()


__all__ = [
    "PersistentTileCacheProgress",
    "PersistentTileCacheService",
    "read_progress",
]
