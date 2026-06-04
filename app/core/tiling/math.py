from __future__ import annotations

from math import atan, cos, degrees, floor, log, pi, radians, sinh, tan

from app.core.tiling.types import TileCoord
from app.domain.geometry import Bounds, bounds_to_epsg3857, bounds_to_epsg4326

_WEB_MERCATOR_LIMIT_LAT = 85.0511287798066


def lonlat_to_tile_fraction(lon: float, lat: float, zoom: int) -> tuple[float, float]:
    clipped_lat = min(max(lat, -_WEB_MERCATOR_LIMIT_LAT), _WEB_MERCATOR_LIMIT_LAT)
    scale = 2**zoom
    x = (lon + 180.0) / 360.0 * scale
    lat_rad = radians(clipped_lat)
    y = (1.0 - log(tan(lat_rad) + 1.0 / cos(lat_rad)) / pi) / 2.0 * scale
    return x, y


def tile_x_to_lon(x: float, zoom: int) -> float:
    return float(x / 2**zoom * 360.0 - 180.0)


def tile_y_to_lat(y: float, zoom: int) -> float:
    n = pi - 2.0 * pi * y / 2**zoom
    return float(degrees(atan(sinh(n))))


def tile_bounds(coord: TileCoord) -> Bounds:
    return Bounds(
        minx=tile_x_to_lon(float(coord.x), coord.z),
        miny=tile_y_to_lat(float(coord.y + 1), coord.z),
        maxx=tile_x_to_lon(float(coord.x + 1), coord.z),
        maxy=tile_y_to_lat(float(coord.y), coord.z),
        crs="EPSG:4326",
    )


def tile_bounds_epsg3857(coord: TileCoord) -> Bounds:
    """Retorna o bbox Web Mercator nativo do tile XYZ/quadkey."""

    return bounds_to_epsg3857(tile_bounds(coord))


def iter_tiles(bounds: Bounds, zoom_min: int, zoom_max: int) -> list[TileCoord]:
    bounds = bounds_to_epsg4326(bounds)
    coords: list[TileCoord] = []
    for zoom in range(zoom_min, zoom_max + 1):
        min_tx, max_ty_float = lonlat_to_tile_fraction(bounds.minx, bounds.miny, zoom)
        max_tx_float, min_ty = lonlat_to_tile_fraction(bounds.maxx, bounds.maxy, zoom)
        max_index = 2**zoom - 1
        x0 = max(0, min(max_index, floor(min_tx)))
        x1 = max(0, min(max_index, floor(max_tx_float)))
        y0 = max(0, min(max_index, floor(min_ty)))
        y1 = max(0, min(max_index, floor(max_ty_float)))
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for y in range(min(y0, y1), max(y0, y1) + 1):
                coords.append(TileCoord(z=zoom, x=x, y=y))
    return coords


def xyz_to_tms_y(y: int, zoom: int) -> int:
    return int((2**zoom - 1) - y)


def tile_coord_to_quadkey(coord: TileCoord) -> str:
    quadkey: list[str] = []
    for level in range(coord.z, 0, -1):
        digit = 0
        mask = 1 << (level - 1)
        if coord.x & mask:
            digit += 1
        if coord.y & mask:
            digit += 2
        quadkey.append(str(digit))
    return "".join(quadkey)


__all__ = [
    "iter_tiles",
    "lonlat_to_tile_fraction",
    "tile_bounds",
    "tile_bounds_epsg3857",
    "tile_coord_to_quadkey",
    "tile_x_to_lon",
    "tile_y_to_lat",
    "xyz_to_tms_y",
]
