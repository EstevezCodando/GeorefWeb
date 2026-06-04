from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from app.domain.assets import ImageAsset
from app.domain.geometry import Bounds
from app.domain.matching import MatchSet
from app.domain.status import JobStatus


class GeoreferenceOrigin(StrEnum):
    PRIMARY_REFERENCE = "georeferenced_primary_reference"
    AI_ASSISTED = "georeferenced_ai_assisted"
    BATCH_PROPAGATION = "georeferenced_batch_propagation"


@dataclass(frozen=True, slots=True)
class GeoreferenceResult:
    """Resultado final por imagem com origem e métricas auditáveis."""

    image: ImageAsset
    status: JobStatus
    origin: GeoreferenceOrigin | None = None
    output_uri: str | None = None
    output_bounds: Bounds | None = None
    output_crs: str | None = None
    match_set: MatchSet | None = None
    quality_score: float | None = None
    report_uri: str | None = None
    warnings: tuple[str, ...] = field(default_factory=tuple)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if self.quality_score is not None and not 0 <= self.quality_score <= 1:
            msg = "quality_score deve estar entre 0 e 1."
            raise ValueError(msg)
