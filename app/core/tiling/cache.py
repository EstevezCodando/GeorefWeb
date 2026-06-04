from __future__ import annotations

from pathlib import Path

from app.core.tiling.fetcher import RateLimiter, TileFetcher
from app.core.tiling.math import iter_tiles
from app.core.tiling.mbtiles_writer import MBTilesWriter
from app.core.tiling.types import TileCacheError, TileCacheRequest, TileCacheSummary


class TileCacheService:
    """Create MBTiles caches from user-declared WMS/WMTS/XYZ sources."""

    def create_mbtiles(self, request: TileCacheRequest) -> TileCacheSummary:
        request.validate()
        coords = iter_tiles(request.bounds, request.zoom_min, request.zoom_max)
        if len(coords) > request.max_tiles:
            raise TileCacheError(
                f"Cota excedida: {len(coords)} tiles solicitados > limite {request.max_tiles}."
            )

        output_path = Path(request.output_path)
        writer = MBTilesWriter(output_path)
        writer.initialize(request)
        fetcher = TileFetcher(
            source=request.source,
            timeout_seconds=request.timeout_seconds,
            retries=request.retries,
            backoff_seconds=request.backoff_seconds,
            user_agent=request.user_agent,
            rate_limiter=RateLimiter(request.min_interval_seconds),
        )

        written = 0
        missing = 0
        skipped = 0
        warnings: list[str] = []
        max_bytes = int(request.max_mb * 1024 * 1024)
        for coord in coords:
            tile = fetcher.fetch(coord)
            if tile is None:
                missing += 1
                continue
            current_size = output_path.stat().st_size if output_path.exists() else 0
            if current_size + len(tile.content) > max_bytes:
                skipped += 1
                warnings.append("max_mb_exceeded")
                break
            writer.write_tile(tile)
            written += 1

        size = output_path.stat().st_size if output_path.exists() else 0
        summary = TileCacheSummary(
            mbtiles_path=str(output_path),
            source_id=request.source.id,
            zoom_min=request.zoom_min,
            zoom_max=request.zoom_max,
            requested_tiles=len(coords),
            written_tiles=written,
            missing_tiles=missing,
            skipped_tiles=skipped,
            size_bytes=size,
            bounds=request.bounds,
            warnings=tuple(dict.fromkeys(warnings)),
        )
        writer.update_summary_metadata(summary)
        return summary


__all__ = ["TileCacheService"]
