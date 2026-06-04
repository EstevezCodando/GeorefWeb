from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from app.core.reference.mbtiles import MBTilesRenderer
from app.domain.geometry import Bounds


def create_test_mbtiles(path: Path) -> None:
    tile = np.zeros((256, 256, 3), dtype=np.uint8)
    tile[:, :, 0] = 40
    tile[:, :, 1] = np.tile(np.arange(256, dtype=np.uint8), (256, 1))
    tile[:, :, 2] = np.tile(np.arange(256, dtype=np.uint8).reshape(256, 1), (1, 256))

    success, encoded = cv2.imencode(".png", tile)
    if not success:
        raise RuntimeError("Falha ao codificar tile PNG.")

    with closing(sqlite3.connect(path)) as connection:
        connection.execute(
            "CREATE TABLE metadata (name TEXT NOT NULL, value TEXT NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE tiles ("
            "zoom_level INTEGER NOT NULL, "
            "tile_column INTEGER NOT NULL, "
            "tile_row INTEGER NOT NULL, "
            "tile_data BLOB NOT NULL)"
        )
        connection.execute("INSERT INTO metadata VALUES (?, ?)", ("format", "png"))
        connection.execute("INSERT INTO metadata VALUES (?, ?)", ("name", "smoke"))
        connection.execute(
            "INSERT INTO tiles VALUES (?, ?, ?, ?)",
            (0, 0, 0, encoded.tobytes()),
        )
        connection.commit()


def main() -> None:
    with TemporaryDirectory() as temp_dir:
        mbtiles_path = Path(temp_dir) / "reference.mbtiles"
        create_test_mbtiles(mbtiles_path)

        bounds = Bounds(
            minx=-20.0,
            miny=-20.0,
            maxx=20.0,
            maxy=20.0,
            crs="EPSG:4326",
        )

        renderer = MBTilesRenderer(mbtiles_path, zoom=0, max_tiles=4)
        try:
            rendered = renderer.render(bounds, width=128, height=128)

            print("shape:", rendered.image.shape)
            print("source type:", rendered.source_type)
            print("crs:", rendered.crs)
            print("bounds:", rendered.bounds)
            print("pixel size:", rendered.pixel_size_x, rendered.pixel_size_y)
            print("metadata:", rendered.metadata)
            print("mean pixel:", rendered.image.mean(axis=(0, 1)).round(2).tolist())
        finally:
            close = getattr(renderer, "close", None)
            if callable(close):
                close()
            del renderer


if __name__ == "__main__":
    main()