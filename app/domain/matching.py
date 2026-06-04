from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class MatchCandidate:
    """Correspondência candidata entre pixel da imagem e pixel/referência."""

    image_x: float
    image_y: float
    reference_x: float
    reference_y: float
    distance: float | None = None
    confidence: float | None = None
    accepted: bool = False
    rejection_reason: str | None = None

    def __post_init__(self) -> None:
        if self.distance is not None and self.distance < 0:
            msg = "distance não pode ser negativa."
            raise ValueError(msg)
        if self.confidence is not None and not 0 <= self.confidence <= 1:
            msg = "confidence deve estar entre 0 e 1."
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class MatchSet:
    """Conjunto serializável de matches e métricas agregadas."""

    matcher_name: str
    candidates: tuple[MatchCandidate, ...] = field(default_factory=tuple)
    raw_match_count: int = 0
    inlier_count: int = 0
    inlier_ratio: float = 0.0
    rmse_px: float | None = None
    median_error_px: float | None = None
    p95_error_px: float | None = None

    def __post_init__(self) -> None:
        if not self.matcher_name:
            msg = "matcher_name é obrigatório."
            raise ValueError(msg)
        if self.raw_match_count < 0 or self.inlier_count < 0:
            msg = "Contagens de matches não podem ser negativas."
            raise ValueError(msg)
        if not 0 <= self.inlier_ratio <= 1:
            msg = "inlier_ratio deve estar entre 0 e 1."
            raise ValueError(msg)
        if self.inlier_count > self.raw_match_count:
            msg = "inlier_count não pode ser maior que raw_match_count."
            raise ValueError(msg)
