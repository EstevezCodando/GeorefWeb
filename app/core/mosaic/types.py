from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from numpy.typing import NDArray

MosaicStatus = Literal["accepted", "rejected"]


@dataclass(frozen=True, slots=True)
class MosaicImage:
    """Imagem de entrada para mosaico diagnóstico não georreferenciado."""

    image_id: str
    image: NDArray[np.uint8]

    @property
    def width(self) -> int:
        return int(self.image.shape[1])

    @property
    def height(self) -> int:
        return int(self.image.shape[0])


@dataclass(frozen=True, slots=True)
class PairMatch:
    """Aresta candidata entre duas imagens.

    A homografia mapeia coordenadas da imagem `source_id` para coordenadas da imagem
    `target_id`. A aceitação final da aresta é decidida pelo verificador do mosaico.
    """

    source_id: str
    target_id: str
    homography: NDArray[np.float64]
    confidence: float
    inliers: int
    rmse_px: float
    overlap_ratio: float
    matcher_name: str = "synthetic"
    repetitive_score: float = 0.0


@dataclass(frozen=True, slots=True)
class DistortionMetrics:
    """Métricas geométricas usadas para rejeitar transformações distorcivas."""

    scale_min: float
    scale_max: float
    shear_ratio: float
    area_ratio: float
    condition_number: float
    output_width_px: int
    output_height_px: int
    output_area_px: int

    def to_json(self) -> dict[str, float | int]:
        return {
            "scale_min": self.scale_min,
            "scale_max": self.scale_max,
            "shear_ratio": self.shear_ratio,
            "area_ratio": self.area_ratio,
            "condition_number": self.condition_number,
            "output_width_px": self.output_width_px,
            "output_height_px": self.output_height_px,
            "output_area_px": self.output_area_px,
        }


@dataclass(frozen=True, slots=True)
class PairDecision:
    """Decisão de aceitação/rejeição para uma aresta do grafo."""

    pair: PairMatch
    status: MosaicStatus
    reason: str
    distortion: DistortionMetrics | None = None

    def to_json(self) -> dict[str, Any]:
        return {
            "source_id": self.pair.source_id,
            "target_id": self.pair.target_id,
            "status": self.status,
            "reason": self.reason,
            "confidence": self.pair.confidence,
            "inliers": self.pair.inliers,
            "rmse_px": self.pair.rmse_px,
            "overlap_ratio": self.pair.overlap_ratio,
            "matcher_name": self.pair.matcher_name,
            "repetitive_score": self.pair.repetitive_score,
            "distortion": self.distortion.to_json() if self.distortion is not None else None,
        }


@dataclass(frozen=True, slots=True)
class MosaicConfig:
    """Limites conservadores para o mosaico diagnóstico."""

    min_confidence: float = 0.60
    min_inliers: int = 12
    max_rmse_px: float = 5.0
    min_overlap_ratio: float = 0.08
    max_repetitive_score: float = 0.80
    min_scale: float = 0.50
    max_scale: float = 2.00
    max_shear_ratio: float = 0.35
    min_area_ratio: float = 0.35
    max_area_ratio: float = 3.00
    max_condition_number: float = 80.0
    max_canvas_pixels: int = 8_000_000
    feather_radius_px: int = 24


@dataclass(frozen=True, slots=True)
class MosaicLayout:
    """Transformações globais estimadas em relação à imagem âncora."""

    anchor_id: str
    transforms_to_anchor: dict[str, NDArray[np.float64]]
    selected_edges: tuple[PairDecision, ...]


@dataclass(frozen=True, slots=True)
class MosaicResult:
    """Resultado final do mosaico diagnóstico."""

    accepted: bool
    status: str
    reason: str
    anchor_id: str | None
    decisions: tuple[PairDecision, ...]
    layout: MosaicLayout | None = None
    mosaic_image: NDArray[np.uint8] | None = None
    source_image_count: int = 0
    accepted_edge_count: int = 0
    rejected_edge_count: int = 0
    feature_count_before_max: int = 0
    feature_count_after: int = 0
    canvas_width_px: int = 0
    canvas_height_px: int = 0

    def to_json(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "status": self.status,
            "reason": self.reason,
            "mode": "diagnostic_mosaic_not_georeferencing_evidence",
            "warning": (
                "Mosaico diagnóstico: não usar como evidência única de georreferenciamento "
                "automático. Validar contra referência geoespacial depois."
            ),
            "anchor_id": self.anchor_id,
            "source_image_count": self.source_image_count,
            "accepted_edge_count": self.accepted_edge_count,
            "rejected_edge_count": self.rejected_edge_count,
            "feature_count_before_max": self.feature_count_before_max,
            "feature_count_after": self.feature_count_after,
            "canvas_width_px": self.canvas_width_px,
            "canvas_height_px": self.canvas_height_px,
            "decisions": [decision.to_json() for decision in self.decisions],
            "transforms_to_anchor": _transforms_to_json(self.layout),
        }


def _transforms_to_json(layout: MosaicLayout | None) -> dict[str, list[list[float]]]:
    if layout is None:
        return {}
    return {
        image_id: matrix.astype(float).round(8).tolist()
        for image_id, matrix in layout.transforms_to_anchor.items()
    }
