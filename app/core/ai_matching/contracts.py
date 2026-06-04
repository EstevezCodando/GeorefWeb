from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, TypeAlias

import numpy as np
from numpy.typing import NDArray

from app.core.search.index import PatchInput
from app.domain.matching import MatchCandidate

JsonScalar: TypeAlias = None | bool | int | float | str
JsonValue: TypeAlias = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]
JsonObject: TypeAlias = dict[str, JsonValue]
ImageArray = NDArray[np.uint8]


@dataclass(frozen=True, slots=True)
class AIMatchingInput:
    """Entrada normalizada para um matcher IA operar sobre um par já delimitado."""

    source_image: ImageArray
    reference_image: ImageArray
    patch: PatchInput
    image_index: int | None
    candidate_rank: int
    source_asset_uri: str | None
    classical_attempt: dict[str, object] | None
    max_image_side: int
    max_matches: int
    device: str

    def metadata(self) -> JsonObject:
        return {
            "image_index": self.image_index,
            "candidate_rank": self.candidate_rank,
            "source_asset_uri": self.source_asset_uri,
            "patch_id": self.patch.patch_id,
            "patch_zoom": self.patch.zoom,
            "input_source_shape": [int(item) for item in self.source_image.shape],
            "input_reference_shape": [int(item) for item in self.reference_image.shape],
            "max_image_side": self.max_image_side,
            "max_matches": self.max_matches,
            "device": self.device,
        }


@dataclass(frozen=True, slots=True)
class AIMatchingOutput:
    """Saída auditável de um matcher IA, antes da decisão geométrica final."""

    matcher_name: str
    matcher_family: str
    status: str
    candidates: tuple[MatchCandidate, ...]
    raw_match_count: int
    inference_seconds: float
    device: str
    model_name: str
    model_version: str | None
    confidence_stats: dict[str, float]
    error_message: str | None = None
    production_safe: bool = True
    warnings: tuple[str, ...] = field(default_factory=tuple)
    diagnostic_metadata: JsonObject = field(default_factory=dict)

    def to_json(self) -> JsonObject:
        return {
            "matcher_name": self.matcher_name,
            "matcher_family": self.matcher_family,
            "status": self.status,
            "raw_match_count": self.raw_match_count,
            "inference_seconds": self.inference_seconds,
            "device": self.device,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "confidence_stats": dict(self.confidence_stats),
            "error_message": self.error_message,
            "production_safe": self.production_safe,
            "warnings": list(self.warnings),
            "candidate_count": len(self.candidates),
            "diagnostic_metadata": dict(self.diagnostic_metadata),
        }


class AIMatcher(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    def is_available(self) -> bool: ...

    def match(self, payload: AIMatchingInput) -> AIMatchingOutput: ...


__all__ = [
    "AIMatcher",
    "AIMatchingInput",
    "AIMatchingOutput",
    "ImageArray",
    "JsonObject",
    "JsonValue",
]
