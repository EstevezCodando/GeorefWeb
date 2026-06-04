from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

from app.core.cv.types import UInt8Array
from app.domain.geometry import Bounds

ColorSpace = Literal["RGB", "BGR", "GRAY"]


class ReferenceRenderError(RuntimeError):
    """Erro controlado na renderização de referência."""


@dataclass(frozen=True, slots=True)
class RenderedReference:
    """Imagem de referência renderizada com metadados geoespaciais mínimos."""

    image: UInt8Array
    bounds: Bounds
    crs: str
    pixel_size_x: float
    pixel_size_y: float
    color_space: ColorSpace = "RGB"
    source_type: str = "unknown"
    metadata: dict[str, str | int | float | bool] = field(default_factory=dict)

    @property
    def width(self) -> int:
        return int(self.image.shape[1])

    @property
    def height(self) -> int:
        return int(self.image.shape[0])


class ReferenceRenderer(Protocol):
    """Contrato comum para renderizadores de referência independentes de QGIS."""

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
        """Renderiza uma janela de referência para a bbox e dimensões solicitadas."""

    def cache_key(self) -> str:
        """Identificador estável da fonte de referência para cache local."""
