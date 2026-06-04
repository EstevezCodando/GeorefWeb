from __future__ import annotations

import sqlite3
import warnings
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from math import floor
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.reference.normalization import to_rgb_uint8
from app.core.search.index import PatchInput
from app.core.tiling.math import lonlat_to_tile_fraction, tile_bounds_epsg3857, xyz_to_tms_y
from app.core.tiling.types import TileCoord
from app.domain.geometry import Bounds, bounds_to_epsg3857, bounds_to_epsg4326

ImageArray = NDArray[np.uint8]
MBTilesScheme = Literal["tms", "xyz"]


@dataclass(frozen=True, slots=True)
class TileRange:
    """Faixa inclusiva de tiles XYZ usada para filtrar MBTiles local."""

    zoom: int
    x_min: int
    x_max: int
    y_min: int
    y_max: int

    def expand(self, radius: int) -> TileRange:
        max_index = 2**self.zoom - 1
        margin = max(0, int(radius))
        return TileRange(
            zoom=self.zoom,
            x_min=max(0, self.x_min - margin),
            x_max=min(max_index, self.x_max + margin),
            y_min=max(0, self.y_min - margin),
            y_max=min(max_index, self.y_max + margin),
        )

    def contains(self, *, x: int, y: int) -> bool:
        return self.x_min <= x <= self.x_max and self.y_min <= y <= self.y_max


def build_mbtiles_patch_inputs(
    mbtiles_path: Path,
    *,
    zoom: int,
    source_id: str,
    max_patches: int = 100_000,
    mosaic_radii: tuple[int, ...] = (0,),
    bounds: Bounds | None = None,
    fallback_to_full_scan_on_empty: bool = True,
) -> tuple[PatchInput, ...]:
    """Monta patches de índice visual a partir de MBTiles.

    `mosaic_radii=(0, 1, 2)` gera descritores 1x1, 3x3 e 5x5. Os mosaicos
    só entram no índice visual; o MBTiles original não é regravado.

    Quando `bounds` é informado, a leitura do MBTiles é filtrada por faixa
    espacial z/x/y em XYZ. A consulta é expandida pelo maior raio de mosaico
    para permitir montar contextos nas bordas, mas os patches emitidos ainda
    precisam intersectar a AOI operacional.
    """
    if not mbtiles_path.exists():
        raise FileNotFoundError(f"MBTiles não encontrado: {mbtiles_path}")
    requested_radii = tuple(sorted(set(max(0, int(radius)) for radius in mosaic_radii))) or (0,)
    requested_range = bbox_to_tile_range(bounds, zoom) if bounds is not None else None
    query_range = (
        requested_range.expand(max(requested_radii))
        if requested_range is not None
        else None
    )

    with closing(sqlite3.connect(mbtiles_path)) as connection:
        scheme = _read_mbtiles_scheme(connection)
        rows = mbtiles_query_tiles_in_range(
            connection,
            zoom=zoom,
            max_tiles=max_patches + 1,
            tile_range=query_range,
            scheme=scheme,
        )
        if not rows and query_range is not None and fallback_to_full_scan_on_empty:
            warnings.warn(
                (
                    "Filtro espacial MBTiles não retornou tiles; "
                    "usando leitura sem filtro como fallback."
                ),
                RuntimeWarning,
                stacklevel=2,
            )
            rows = mbtiles_query_tiles_in_range(
                connection,
                zoom=zoom,
                max_tiles=max_patches + 1,
                tile_range=None,
                scheme=scheme,
            )
    if len(rows) > max_patches:
        raise ValueError(f"Quantidade de tiles base excede limite: {len(rows)} > {max_patches}.")
    if not rows:
        raise ValueError("MBTiles não possui tiles no zoom solicitado.")

    tile_by_xy: dict[tuple[int, int], ImageArray] = {}
    for tile_column, tile_row, tile_data in rows:
        x = int(tile_column)
        y = _stored_row_to_xyz_y(int(tile_row), zoom=zoom, scheme=scheme)
        tile_by_xy[(x, y)] = _decode_tile(bytes(tile_data))

    patches: list[PatchInput] = []
    for (x, y), image in sorted(tile_by_xy.items()):
        if requested_range is not None and not requested_range.expand(
            max(requested_radii)
        ).contains(x=x, y=y):
            continue
        for radius in requested_radii:
            if radius == 0:
                patch_image: ImageArray = image
                patch_bounds = tile_bounds_epsg3857(TileCoord(z=zoom, x=x, y=y))
                patch_id = f"mbtiles-z{zoom}-x{x}-y{y}"
            else:
                mosaic_image = _assemble_mosaic(tile_by_xy, x=x, y=y, radius=radius)
                if mosaic_image is None:
                    continue
                patch_image = mosaic_image
                patch_bounds = _mosaic_bounds(zoom=zoom, x=x, y=y, radius=radius)
                size = radius * 2 + 1
                patch_id = f"mbtiles-z{zoom}-x{x}-y{y}-mosaic_{size}x{size}"
            if bounds is not None and not _bounds_intersect(patch_bounds, bounds):
                continue
            patches.append(
                PatchInput(
                    patch_id=patch_id,
                    image=patch_image,
                    bounds=patch_bounds,
                    source_id=source_id,
                    zoom=zoom,
                    quality_score=_quality_score(patch_image),
                )
            )
    if not patches:
        if bounds is not None and fallback_to_full_scan_on_empty:
            warnings.warn(
                (
                    "Filtro espacial MBTiles não gerou patches válidos; "
                    "usando leitura sem filtro como fallback."
                ),
                RuntimeWarning,
                stacklevel=2,
            )
            return build_mbtiles_patch_inputs(
                mbtiles_path,
                zoom=zoom,
                source_id=source_id,
                max_patches=max_patches,
                mosaic_radii=mosaic_radii,
                bounds=None,
                fallback_to_full_scan_on_empty=False,
            )
        raise ValueError("MBTiles não possui tiles suficientes para os mosaicos solicitados.")
    return tuple(patches)


def bbox_to_tile_range(bounds: Bounds, zoom: int) -> TileRange:
    """Converte bbox EPSG:4326/EPSG:3857 em faixa inclusiva XYZ no zoom."""

    if zoom < 0:
        raise ValueError("zoom deve ser maior ou igual a zero.")
    bounds_4326 = bounds_to_epsg4326(bounds)
    max_index = 2**zoom - 1
    min_tx, max_ty_float = lonlat_to_tile_fraction(bounds_4326.minx, bounds_4326.miny, zoom)
    max_tx_float, min_ty = lonlat_to_tile_fraction(bounds_4326.maxx, bounds_4326.maxy, zoom)
    x_min = _clamp_tile_index(floor(min(min_tx, max_tx_float)), max_index)
    x_max = _clamp_tile_index(floor(max(min_tx, max_tx_float)), max_index)
    y_min = _clamp_tile_index(floor(min(min_ty, max_ty_float)), max_index)
    y_max = _clamp_tile_index(floor(max(min_ty, max_ty_float)), max_index)
    return TileRange(zoom=zoom, x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max)


def mbtiles_query_tiles_in_range(
    connection: sqlite3.Connection,
    *,
    zoom: int,
    max_tiles: int,
    tile_range: TileRange | None,
    scheme: MBTilesScheme,
) -> list[tuple[int, int, bytes]]:
    """Consulta tiles MBTiles no zoom/faixa informados.

    A faixa de entrada é sempre XYZ. Para MBTiles TMS, convertemos y para
    `tile_row` armazenado antes de consultar o SQLite.
    """

    if tile_range is None:
        raw_rows = connection.execute(
            "SELECT tile_column, tile_row, tile_data FROM tiles WHERE zoom_level=? "
            "ORDER BY tile_column, tile_row LIMIT ?",
            (zoom, max_tiles),
        ).fetchall()
    else:
        row_min, row_max = _tile_row_bounds_for_scheme(tile_range, scheme=scheme)
        raw_rows = connection.execute(
            "SELECT tile_column, tile_row, tile_data FROM tiles "
            "WHERE zoom_level=? AND tile_column BETWEEN ? AND ? AND tile_row BETWEEN ? AND ? "
            "ORDER BY tile_column, tile_row LIMIT ?",
            (zoom, tile_range.x_min, tile_range.x_max, row_min, row_max, max_tiles),
        ).fetchall()
    rows: list[tuple[int, int, bytes]] = []
    for tile_column, tile_row, tile_data in raw_rows:
        rows.append((int(tile_column), int(tile_row), bytes(tile_data)))
    return rows


def filter_patch_inputs_by_bounds(
    patches: Sequence[PatchInput],
    bounds: Bounds,
) -> tuple[PatchInput, ...]:
    """Mantém apenas patches cujo bbox intersecta `bounds`."""

    return tuple(patch for patch in patches if _bounds_intersect(patch.bounds, bounds))


def _assemble_mosaic(
    tile_by_xy: dict[tuple[int, int], ImageArray],
    *,
    x: int,
    y: int,
    radius: int,
) -> ImageArray | None:
    rows: list[ImageArray] = []
    target_shape = tile_by_xy[(x, y)].shape
    for yy in range(y - radius, y + radius + 1):
        row_tiles: list[ImageArray] = []
        for xx in range(x - radius, x + radius + 1):
            tile = tile_by_xy.get((xx, yy))
            if tile is None or tile.shape != target_shape:
                return None
            row_tiles.append(tile)
        rows.append(np.concatenate(row_tiles, axis=1))
    return np.concatenate(rows, axis=0)


def _mosaic_bounds(*, zoom: int, x: int, y: int, radius: int) -> Bounds:
    min_coord = TileCoord(z=zoom, x=x - radius, y=y - radius)
    max_coord = TileCoord(z=zoom, x=x + radius, y=y + radius)
    min_bounds = tile_bounds_epsg3857(min_coord)
    max_bounds = tile_bounds_epsg3857(max_coord)
    return Bounds(
        minx=min_bounds.minx,
        miny=max_bounds.miny,
        maxx=max_bounds.maxx,
        maxy=min_bounds.maxy,
        crs="EPSG:3857",
    )


def _decode_tile(content: bytes) -> ImageArray:
    buffer = np.frombuffer(content, dtype=np.uint8)
    decoded = cv2.imdecode(buffer, cv2.IMREAD_UNCHANGED)
    if decoded is None:
        raise ValueError("Tile MBTiles inválido ou não decodificável.")
    input_order = "BGR" if decoded.ndim == 3 else "RGB"
    return to_rgb_uint8(decoded, input_order=input_order)


def _quality_score(image: ImageArray) -> float:
    array = np.asarray(image)
    if array.ndim == 3:
        gray = array.astype(np.float32).mean(axis=2)
    else:
        gray = array.astype(np.float32)

    max_side = max(int(gray.shape[0]), int(gray.shape[1]))
    if max_side > 512:
        scale = 512.0 / float(max_side)
        new_width = max(1, round(float(gray.shape[1]) * scale))
        new_height = max(1, round(float(gray.shape[0]) * scale))
        gray = cv2.resize(
            gray,
            (new_width, new_height),
            interpolation=cv2.INTER_AREA,
        )

    std = float(np.std(gray, dtype=np.float32)) / 128.0
    return max(0.05, min(1.0, std))


def _read_mbtiles_scheme(connection: sqlite3.Connection) -> MBTilesScheme:
    try:
        row = connection.execute(
            "SELECT value FROM metadata WHERE name='scheme' LIMIT 1"
        ).fetchone()
    except sqlite3.Error:
        return "tms"
    if row is None:
        return "tms"
    value = str(row[0]).strip().lower()
    return "xyz" if value == "xyz" else "tms"


def _stored_row_to_xyz_y(tile_row: int, *, zoom: int, scheme: MBTilesScheme) -> int:
    if scheme == "xyz":
        return tile_row
    return xyz_to_tms_y(tile_row, zoom)


def _tile_row_bounds_for_scheme(tile_range: TileRange, *, scheme: MBTilesScheme) -> tuple[int, int]:
    if scheme == "xyz":
        return tile_range.y_min, tile_range.y_max
    row_for_y_min = xyz_to_tms_y(tile_range.y_min, tile_range.zoom)
    row_for_y_max = xyz_to_tms_y(tile_range.y_max, tile_range.zoom)
    return min(row_for_y_min, row_for_y_max), max(row_for_y_min, row_for_y_max)


def _clamp_tile_index(value: int, max_index: int) -> int:
    return max(0, min(max_index, value))


def _bounds_intersect(left: Bounds, right: Bounds) -> bool:
    left_3857 = bounds_to_epsg3857(left)
    right_3857 = bounds_to_epsg3857(right)
    return not (
        left_3857.maxx <= right_3857.minx
        or left_3857.minx >= right_3857.maxx
        or left_3857.maxy <= right_3857.miny
        or left_3857.miny >= right_3857.maxy
    )


__all__ = [
    "TileRange",
    "bbox_to_tile_range",
    "build_mbtiles_patch_inputs",
    "filter_patch_inputs_by_bounds",
    "mbtiles_query_tiles_in_range",
]
