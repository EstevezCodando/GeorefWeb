"""Helpers compartilhados de coerção de payload e geometria.

Consolida funções antes duplicadas byte-a-byte em vários módulos
(location_search, tasks, tile_cache, persistent_cache, auto_aoi/exports).
Os call-sites originais mantêm aliases privados de retrocompatibilidade.
"""
from __future__ import annotations

import os
import sqlite3

from app.core.tiling.types import TileSourceKind
from app.domain.geometry import Bounds, bounds_to_epsg3857


def as_int(value: object, default: int) -> int:
    """Coage `value` para int, retornando `default` em entradas inválidas."""
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return default
    return default


def as_float(value: object, default: float) -> float:
    """Coage `value` para float, retornando `default` em entradas inválidas."""
    if isinstance(value, bool) or value is None:
        return default
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return default
    return default


def tile_kind(value: str) -> TileSourceKind:
    """Normaliza o nome do tipo de fonte de tile para o enum TileSourceKind."""
    normalized = value.lower()
    if normalized == "quadkey":
        return TileSourceKind.QUADKEY
    if normalized == "wms":
        return TileSourceKind.WMS
    if normalized == "wmts":
        return TileSourceKind.WMTS
    return TileSourceKind.XYZ


def unlink_temp(path: str) -> None:
    """Remove um arquivo temporário silenciosamente, ignorando erros de I/O."""
    try:
        os.unlink(path)
    except OSError:
        pass


def metadata_value(connection: sqlite3.Connection, key: str) -> str | None:
    """Lê um valor da tabela `metadata` de um MBTiles SQLite, ou None."""
    row = connection.execute("SELECT value FROM metadata WHERE name=?", (key,)).fetchone()
    return None if row is None else str(row[0])


def bounds_polygon_3857(bounds: Bounds) -> dict[str, object]:
    """Converte Bounds para um anel de polígono GeoJSON em EPSG:3857."""
    b = bounds_to_epsg3857(bounds)
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [b.minx, b.miny],
                [b.maxx, b.miny],
                [b.maxx, b.maxy],
                [b.minx, b.maxy],
                [b.minx, b.miny],
            ]
        ],
    }


__all__ = [
    "as_float",
    "as_int",
    "bounds_polygon_3857",
    "metadata_value",
    "tile_kind",
    "unlink_temp",
]
