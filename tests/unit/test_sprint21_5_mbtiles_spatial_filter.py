from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import cv2
import numpy as np
from app.core.search.mbtiles_index import (
    bbox_to_tile_range,
    build_mbtiles_patch_inputs,
    mbtiles_query_tiles_in_range,
)
from app.core.tiling.math import tile_bounds, xyz_to_tms_y
from app.core.tiling.types import TileCoord
from app.domain.geometry import Bounds
from numpy.typing import NDArray


def _tile_png(value: int) -> bytes:
    image: NDArray[np.uint8] = np.full((8, 8, 3), value, dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise AssertionError("failed to encode test tile")
    return bytes(encoded)


def _inside_tile_bounds(coord: TileCoord) -> Bounds:
    bounds = tile_bounds(coord)
    pad_x = bounds.width * 0.20
    pad_y = bounds.height * 0.20
    return Bounds(
        minx=bounds.minx + pad_x,
        miny=bounds.miny + pad_y,
        maxx=bounds.maxx - pad_x,
        maxy=bounds.maxy - pad_y,
        crs="EPSG:4326",
    )


def _write_mbtiles(
    path: Path,
    *,
    scheme: str = "tms",
    coords: tuple[TileCoord, ...],
) -> None:
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE metadata (name TEXT, value TEXT)")
        connection.execute(
            "CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER, "
            "tile_row INTEGER, tile_data BLOB)"
        )
        connection.execute("INSERT INTO metadata VALUES (?, ?)", ("scheme", scheme))
        for index, coord in enumerate(coords, start=1):
            stored_y = coord.y if scheme == "xyz" else xyz_to_tms_y(coord.y, coord.z)
            connection.execute(
                "INSERT INTO tiles VALUES (?, ?, ?, ?)",
                (coord.z, coord.x, stored_y, _tile_png(index * 30)),
            )
        connection.commit()


def test_bbox_to_tile_range_targets_expected_tile() -> None:
    coord = TileCoord(z=3, x=2, y=3)
    tile_range = bbox_to_tile_range(_inside_tile_bounds(coord), coord.z)

    assert tile_range.zoom == 3
    assert tile_range.x_min == coord.x
    assert tile_range.x_max == coord.x
    assert tile_range.y_min == coord.y
    assert tile_range.y_max == coord.y


def test_mbtiles_without_bounds_keeps_full_scan_behavior(tmp_path: Path) -> None:
    coords = (
        TileCoord(z=3, x=2, y=2),
        TileCoord(z=3, x=2, y=3),
        TileCoord(z=3, x=3, y=2),
        TileCoord(z=3, x=3, y=3),
    )
    mbtiles = tmp_path / "reference.mbtiles"
    _write_mbtiles(mbtiles, coords=coords)

    patches = build_mbtiles_patch_inputs(
        mbtiles,
        zoom=3,
        source_id="test-mbtiles",
        mosaic_radii=(0,),
    )

    assert len(patches) == 4
    assert {patch.patch_id for patch in patches} == {
        "mbtiles-z3-x2-y2",
        "mbtiles-z3-x2-y3",
        "mbtiles-z3-x3-y2",
        "mbtiles-z3-x3-y3",
    }


def test_small_bounds_return_mbtiles_subset(tmp_path: Path) -> None:
    coords = (
        TileCoord(z=3, x=2, y=2),
        TileCoord(z=3, x=2, y=3),
        TileCoord(z=3, x=3, y=2),
        TileCoord(z=3, x=3, y=3),
    )
    mbtiles = tmp_path / "reference.mbtiles"
    _write_mbtiles(mbtiles, coords=coords)

    patches = build_mbtiles_patch_inputs(
        mbtiles,
        zoom=3,
        source_id="test-mbtiles",
        mosaic_radii=(0,),
        bounds=_inside_tile_bounds(TileCoord(z=3, x=2, y=3)),
        fallback_to_full_scan_on_empty=False,
    )

    assert [patch.patch_id for patch in patches] == ["mbtiles-z3-x2-y3"]


def test_tms_scheme_converts_y_before_querying(tmp_path: Path) -> None:
    coord = TileCoord(z=3, x=2, y=3)
    mbtiles = tmp_path / "reference.mbtiles"
    _write_mbtiles(mbtiles, scheme="tms", coords=(coord,))
    tile_range = bbox_to_tile_range(_inside_tile_bounds(coord), coord.z)

    with closing(sqlite3.connect(mbtiles)) as connection:
        rows = mbtiles_query_tiles_in_range(
            connection,
            zoom=coord.z,
            max_tiles=10,
            tile_range=tile_range,
            scheme="tms",
        )

    assert len(rows) == 1
    assert rows[0][0] == coord.x
    assert rows[0][1] == xyz_to_tms_y(coord.y, coord.z)


def test_xyz_scheme_keeps_y_before_querying(tmp_path: Path) -> None:
    coord = TileCoord(z=3, x=2, y=3)
    mbtiles = tmp_path / "reference.mbtiles"
    _write_mbtiles(mbtiles, scheme="xyz", coords=(coord,))
    tile_range = bbox_to_tile_range(_inside_tile_bounds(coord), coord.z)

    with closing(sqlite3.connect(mbtiles)) as connection:
        rows = mbtiles_query_tiles_in_range(
            connection,
            zoom=coord.z,
            max_tiles=10,
            tile_range=tile_range,
            scheme="xyz",
        )

    assert len(rows) == 1
    assert rows[0][0] == coord.x
    assert rows[0][1] == coord.y


def test_bounds_outside_coverage_return_controlled_empty_result(tmp_path: Path) -> None:
    mbtiles = tmp_path / "reference.mbtiles"
    _write_mbtiles(mbtiles, coords=(TileCoord(z=3, x=2, y=3),))
    outside_bounds = _inside_tile_bounds(TileCoord(z=3, x=7, y=7))

    with closing(sqlite3.connect(mbtiles)) as connection:
        rows = mbtiles_query_tiles_in_range(
            connection,
            zoom=3,
            max_tiles=10,
            tile_range=bbox_to_tile_range(outside_bounds, 3),
            scheme="tms",
        )

    assert rows == []
