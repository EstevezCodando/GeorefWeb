from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from app.domain.geometry import Bounds


class TileSourceKind(StrEnum):
    """Supported remote source families for safe tile caching."""

    XYZ = "xyz"
    WMTS = "wmts"
    WMS = "wms"
    QUADKEY = "quadkey"


class TileCacheError(RuntimeError):
    """Raised when a tile cache job is rejected or fails."""


@dataclass(frozen=True, slots=True)
class TileSource:
    """User-configurable tile source with legal/operational guardrails.

    `accepted_terms` is intentionally mandatory for caching external sources.
    Google/Bing can be used as user-accepted technical connectors, but the project
    does not grant licenses for third-party imagery.
    """

    id: str
    kind: TileSourceKind
    url_template: str
    accepted_terms: bool
    name: str | None = None
    attribution: str | None = None
    license_url: str | None = None
    provider: str | None = None
    api_key: str | None = None
    layers: str | None = None
    styles: str = ""
    image_format: str = "image/png"
    version: str = "1.1.1"
    headers: dict[str, str] = field(default_factory=dict)

    def validate_for_cache(self) -> None:
        if not self.id.strip():
            raise TileCacheError("TileSource.id não pode ser vazio.")
        if not self.url_template.strip():
            raise TileCacheError("TileSource.url_template não pode ser vazio.")
        if not self.accepted_terms:
            raise TileCacheError(
                "Cache bloqueado: usuário precisa declarar aceite/licença da fonte."
            )
        if self.kind in {TileSourceKind.XYZ, TileSourceKind.WMTS}:
            required = ("{z}", "{x}", "{y}")
            missing = [
                placeholder for placeholder in required if placeholder not in self.url_template
            ]
            if missing:
                raise TileCacheError(
                    f"Template {self.kind.value.upper()} sem placeholders obrigatórios: {missing}."
                )
        if self.kind == TileSourceKind.QUADKEY and "{q}" not in self.url_template:
            raise TileCacheError("Template QUADKEY exige placeholder {q}.")
        if self.kind == TileSourceKind.WMS and not self.layers:
            raise TileCacheError("WMS exige `layers` para GetMap.")


@dataclass(frozen=True, slots=True)
class TileCacheRequest:
    source: TileSource
    bounds: Bounds
    zoom_min: int
    zoom_max: int
    output_path: str
    max_tiles: int = 256
    max_mb: float = 128.0
    timeout_seconds: float = 10.0
    retries: int = 1
    backoff_seconds: float = 0.05
    min_interval_seconds: float = 0.0
    user_agent: str = "georref-saas/0.1 (+https://example.invalid/georref)"
    tile_size: int = 256
    allow_demo: bool = False

    def validate(self) -> None:
        self.source.validate_for_cache()
        if self.bounds.crs.upper() not in {"EPSG:4326", "EPSG:3857"}:
            raise TileCacheError("Cache de tiles espera bbox em EPSG:4326 ou EPSG:3857.")
        if self.zoom_min < 0 or self.zoom_max < self.zoom_min:
            raise TileCacheError("Intervalo de zoom inválido.")
        if self.max_tiles <= 0:
            raise TileCacheError("max_tiles deve ser positivo.")
        if self.max_mb <= 0:
            raise TileCacheError("max_mb deve ser positivo.")
        if self.tile_size <= 0:
            raise TileCacheError("tile_size deve ser positivo.")


@dataclass(frozen=True, slots=True)
class TileCoord:
    z: int
    x: int
    y: int  # XYZ row


@dataclass(frozen=True, slots=True)
class CachedTile:
    coord: TileCoord
    content: bytes
    content_type: str
    url: str


@dataclass(frozen=True, slots=True)
class TileCacheSummary:
    mbtiles_path: str
    source_id: str
    zoom_min: int
    zoom_max: int
    requested_tiles: int
    written_tiles: int
    missing_tiles: int
    skipped_tiles: int
    size_bytes: int
    bounds: Bounds
    warnings: tuple[str, ...]


__all__ = [
    "CachedTile",
    "TileCacheError",
    "TileCacheRequest",
    "TileCacheSummary",
    "TileCoord",
    "TileSource",
    "TileSourceKind",
]
