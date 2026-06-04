from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Any

from app.domain.geometry import Bounds


class AssetKind(StrEnum):
    IMAGE = "image"
    REFERENCE = "reference"


class ReferenceType(StrEnum):
    RASTER = "raster"
    COG = "cog"
    MBTILES = "mbtiles"
    WMS = "wms"
    WMTS = "wmts"
    XYZ = "xyz"


@dataclass(frozen=True, slots=True)
class ImageAsset:
    """Imagem de entrada independente de tipos QGIS."""

    asset_id: str
    uri: str
    filename: str
    media_type: str
    size_bytes: int
    width: int | None = None
    height: int | None = None
    checksum_sha256: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if not self.asset_id:
            msg = "asset_id da imagem é obrigatório."
            raise ValueError(msg)
        if not self.uri:
            msg = "uri da imagem é obrigatória."
            raise ValueError(msg)
        if self.size_bytes < 0:
            msg = "size_bytes da imagem não pode ser negativo."
            raise ValueError(msg)
        if self.width is not None and self.width <= 0:
            msg = "width da imagem deve ser positivo."
            raise ValueError(msg)
        if self.height is not None and self.height <= 0:
            msg = "height da imagem deve ser positivo."
            raise ValueError(msg)

    @property
    def suffix(self) -> str:
        return PurePosixPath(self.filename).suffix.lower()


@dataclass(frozen=True, slots=True)
class ReferenceAsset:
    """Fonte de referência serializável e sem dependência de QGIS."""

    asset_id: str
    reference_type: ReferenceType
    uri: str
    crs: str | None = None
    bounds: Bounds | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.asset_id:
            msg = "asset_id da referência é obrigatório."
            raise ValueError(msg)
        if not self.uri:
            msg = "uri da referência é obrigatória."
            raise ValueError(msg)
