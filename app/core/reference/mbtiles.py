from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from math import atan, cos, degrees, floor, log, pi, radians, sinh, tan
from pathlib import Path
from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.cv.types import UInt8Array
from app.core.reference.normalization import to_rgb_uint8
from app.core.reference.types import ReferenceRenderError, RenderedReference
from app.domain.geometry import Bounds, bounds_to_epsg4326

_WEB_MERCATOR_LIMIT_LAT = 85.0511287798066


def _lonlat_to_tile_fraction(lon: float, lat: float, zoom: int) -> tuple[float, float]:
    clipped_lat = min(max(lat, -_WEB_MERCATOR_LIMIT_LAT), _WEB_MERCATOR_LIMIT_LAT)
    scale = 2**zoom
    x = (lon + 180.0) / 360.0 * scale
    lat_rad = radians(clipped_lat)
    y = (1.0 - log(tan(lat_rad) + 1.0 / cos(lat_rad)) / pi) / 2.0 * scale
    return x, y


def _tile_x_to_lon(x: float, zoom: int) -> float:
    return float(x / 2**zoom * 360.0 - 180.0)


def _tile_y_to_lat(y: float, zoom: int) -> float:
    n = pi - 2.0 * pi * y / 2**zoom
    return float(degrees(atan(sinh(n))))


def _tile_bounds(x: int, y: int, zoom: int) -> Bounds:
    return Bounds(
        minx=_tile_x_to_lon(float(x), zoom),
        miny=_tile_y_to_lat(float(y + 1), zoom),
        maxx=_tile_x_to_lon(float(x + 1), zoom),
        maxy=_tile_y_to_lat(float(y), zoom),
        crs="EPSG:4326",
    )


def _decode_tile(tile_data: bytes) -> UInt8Array:
    encoded = np.frombuffer(tile_data, dtype=np.uint8)
    decoded = cast(NDArray[Any] | None, cv2.imdecode(encoded, cv2.IMREAD_UNCHANGED))
    if decoded is None:
        msg = "Tile MBTiles inválido ou não decodificável."
        raise ReferenceRenderError(msg)
    return to_rgb_uint8(decoded, input_order="BGR" if decoded.ndim == 3 else "RGB")


@dataclass(frozen=True, slots=True)
class MBTilesRenderer:
    """Renderiza bbox raster MBTiles com tile math Web Mercator/XYZ.

    A bbox de entrada pode estar em EPSG:3857 ou EPSG:4326. Para localizar tiles,
    a função converte temporariamente para lon/lat; a georreferência retornada
    preserva o CRS de entrada, portanto o fluxo operacional MBTiles continua em
    EPSG:3857 quando a AOI/job chega em Web Mercator.
    """

    mbtiles_path: Path
    zoom: int
    tile_size: int = 256
    max_tiles: int = 256

    def __init__(
        self,
        mbtiles_path: str | Path,
        zoom: int,
        tile_size: int = 256,
        max_tiles: int = 256,
    ) -> None:
        object.__setattr__(self, "mbtiles_path", Path(mbtiles_path))
        object.__setattr__(self, "zoom", zoom)
        object.__setattr__(self, "tile_size", tile_size)
        object.__setattr__(self, "max_tiles", max_tiles)

    def cache_key(self) -> str:
        return f"mbtiles:{self.mbtiles_path.resolve()}:z{self.zoom}"

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
        tile_bounds = bounds_to_epsg4326(bounds)
        if width <= 0 or height <= 0:
            msg = "Dimensões de renderização devem ser positivas."
            raise ReferenceRenderError(msg)
        if not self.mbtiles_path.exists():
            msg = f"MBTiles não encontrado: {self.mbtiles_path}."
            raise ReferenceRenderError(msg)

        min_tx, max_ty_float = _lonlat_to_tile_fraction(
            tile_bounds.minx,
            tile_bounds.miny,
            self.zoom,
        )
        max_tx_float, min_ty = _lonlat_to_tile_fraction(
            tile_bounds.maxx,
            tile_bounds.maxy,
            self.zoom,
        )
        x0 = floor(min_tx)
        x1 = floor(max_tx_float)
        y0 = floor(min_ty)
        y1 = floor(max_ty_float)
        tile_count = (x1 - x0 + 1) * (y1 - y0 + 1)
        if tile_count <= 0 or tile_count > self.max_tiles:
            msg = f"Quantidade de tiles excede limite: {tile_count} > {self.max_tiles}."
            raise ReferenceRenderError(msg)

        canvas = np.zeros(
            ((y1 - y0 + 1) * self.tile_size, (x1 - x0 + 1) * self.tile_size, 3),
            dtype=np.uint8,
        )
        try:
            with closing(sqlite3.connect(self.mbtiles_path)) as connection:
                for tile_y in range(y0, y1 + 1):
                    for tile_x in range(x0, x1 + 1):
                        tms_y = (2**self.zoom - 1) - tile_y
                        row = connection.execute(
                            "SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? "
                            "AND tile_row=?",
                            (self.zoom, tile_x, tms_y),
                        ).fetchone()
                        if row is None:
                            continue
                        tile = _decode_tile(bytes(row[0]))
                        tile_resized = cv2.resize(
                            tile,
                            (self.tile_size, self.tile_size),
                            interpolation=cv2.INTER_AREA,
                        )
                        y_offset = (tile_y - y0) * self.tile_size
                        x_offset = (tile_x - x0) * self.tile_size
                        canvas[
                            y_offset : y_offset + self.tile_size,
                            x_offset : x_offset + self.tile_size,
                        ] = tile_resized
        except ReferenceRenderError:
            raise
        except sqlite3.Error as exc:
            msg = f"Falha ao ler MBTiles: {exc}."
            raise ReferenceRenderError(msg) from exc

        stitched_bounds = _tile_bounds(x0, y0, self.zoom)
        lower_right = _tile_bounds(x1, y1, self.zoom)
        full_bounds = Bounds(
            minx=stitched_bounds.minx,
            miny=lower_right.miny,
            maxx=lower_right.maxx,
            maxy=stitched_bounds.maxy,
            crs="EPSG:4326",
        )
        cropped = _crop_lonlat_canvas(canvas, full_bounds, tile_bounds)
        resized = cv2.resize(cropped, (width, height), interpolation=cv2.INTER_AREA)
        return RenderedReference(
            image=to_rgb_uint8(resized),
            bounds=bounds,
            crs=bounds.crs,
            pixel_size_x=bounds.width / width,
            pixel_size_y=bounds.height / height,
            color_space="RGB",
            source_type="mbtiles",
            metadata={"path": str(self.mbtiles_path), "zoom": self.zoom, "tiles": tile_count},
        )


def _crop_lonlat_canvas(
    canvas: NDArray[Any],
    full_bounds: Bounds,
    requested_bounds: Bounds,
) -> UInt8Array:
    height, width = canvas.shape[:2]
    left = round((requested_bounds.minx - full_bounds.minx) / full_bounds.width * width)
    right = round((requested_bounds.maxx - full_bounds.minx) / full_bounds.width * width)
    top = round((full_bounds.maxy - requested_bounds.maxy) / full_bounds.height * height)
    bottom = round((full_bounds.maxy - requested_bounds.miny) / full_bounds.height * height)
    left = max(0, min(width - 1, left))
    right = max(left + 1, min(width, right))
    top = max(0, min(height - 1, top))
    bottom = max(top + 1, min(height, bottom))
    return to_rgb_uint8(canvas[top:bottom, left:right])


__all__ = ["MBTilesRenderer"]
