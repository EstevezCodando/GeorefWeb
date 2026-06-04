from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from app.core.tiling.persistent_cache import PersistentTileCacheService, read_progress
from app.core.tiling.types import TileCacheRequest, TileSource, TileSourceKind
from app.domain.geometry import Bounds


def _request(path: Path) -> TileCacheRequest:
    return TileCacheRequest(
        source=TileSource(
            id="mock_xyz",
            kind=TileSourceKind.XYZ,
            url_template="mock://tiles/{z}/{x}/{y}.png",
            accepted_terms=True,
        ),
        bounds=Bounds(minx=-48.2, miny=-16.1, maxx=-47.7, maxy=-15.6, crs="EPSG:4326"),
        zoom_min=3,
        zoom_max=3,
        output_path=str(path),
        max_tiles=16,
        allow_demo=True,
    )


def test_persistent_mbtiles_cache_resumes_failed_tile(tmp_path: Path) -> None:
    mbtiles = tmp_path / "reference.mbtiles"
    request = _request(mbtiles)

    first = PersistentTileCacheService().create_or_resume(request)
    assert first.complete is True
    assert first.downloaded_tiles == first.requested_tiles

    with closing(sqlite3.connect(mbtiles)) as connection:
        row = connection.execute("SELECT z, x, y FROM tile_download_state LIMIT 1").fetchone()
        assert row is not None
        z, x, y = (int(row[0]), int(row[1]), int(row[2]))
        tms_y = (2**z - 1) - y
        connection.execute(
            "DELETE FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?",
            (z, x, tms_y),
        )
        connection.execute(
            "UPDATE tile_download_state SET status='failed' WHERE z=? AND x=? AND y=?",
            (z, x, y),
        )
        connection.commit()

    resumed = PersistentTileCacheService().create_or_resume(request)
    progress = read_progress(mbtiles)

    assert resumed.complete is True
    assert progress.failed_tiles == 0
    assert progress.pending_tiles == 0
