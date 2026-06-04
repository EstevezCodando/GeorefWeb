from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.domain.assets import ReferenceAsset
from app.domain.geometry import Bounds


@dataclass(frozen=True, slots=True)
class ReferenceContext:
    """Metadados reutilizáveis da referência renderizada em lote.

    Arrays pesados, descritores e imagens renderizadas devem ser persistidos fora do
    JSON e referenciados apenas por URI/path.
    """

    context_id: str
    reference: ReferenceAsset
    rendered_image_uri: str
    bounds: Bounds
    crs: str
    pixel_size_x: float
    pixel_size_y: float
    width: int
    height: int
    feature_count: int | None = None
    descriptors_uri: str | None = None
    keypoints_uri: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if not self.context_id:
            msg = "context_id é obrigatório."
            raise ValueError(msg)
        if not self.rendered_image_uri:
            msg = "rendered_image_uri é obrigatório."
            raise ValueError(msg)
        if self.width <= 0 or self.height <= 0:
            msg = "ReferenceContext requer width e height positivos."
            raise ValueError(msg)
        if self.pixel_size_x <= 0 or self.pixel_size_y <= 0:
            msg = "ReferenceContext requer pixel size positivo."
            raise ValueError(msg)
        if self.feature_count is not None and self.feature_count < 0:
            msg = "feature_count não pode ser negativo."
            raise ValueError(msg)
