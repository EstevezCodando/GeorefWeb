from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray

FloatArray: TypeAlias = NDArray[np.float32]
UInt8Array: TypeAlias = NDArray[np.uint8]
BoolArray: TypeAlias = NDArray[np.bool_]


class ClassicalStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


@dataclass(frozen=True, slots=True)
class FeatureSet:
    """Keypoints e descritores locais em formato serializável/numérico."""

    keypoints_xy: FloatArray
    descriptors: FloatArray

    @property
    def count(self) -> int:
        return int(self.keypoints_xy.shape[0])


@dataclass(frozen=True, slots=True)
class DescriptorMatch:
    """Match bruto entre descritor da imagem de entrada e da referência."""

    query_index: int
    train_index: int
    distance: float
    ratio: float | None = None


@dataclass(frozen=True, slots=True)
class HomographyResult:
    """Resultado robusto da estimação de homografia."""

    status: ClassicalStatus
    homography: FloatArray | None = None
    inlier_mask: BoolArray | None = None
    raw_match_count: int = 0
    good_match_count: int = 0
    inlier_count: int = 0
    inlier_ratio: float = 0.0
    rmse_px: float | None = None
    median_error_px: float | None = None
    p95_error_px: float | None = None
    message: str | None = None


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """Decisão básica de qualidade geométrica."""

    status: ClassicalStatus
    accepted: bool
    reasons: tuple[str, ...] = field(default_factory=tuple)
    raw_match_count: int = 0
    good_match_count: int = 0
    inlier_count: int = 0
    inlier_ratio: float = 0.0
    rmse_px: float | None = None
    median_error_px: float | None = None
    p95_error_px: float | None = None


@dataclass(frozen=True, slots=True)
class ClassicalGeoreferenceResult:
    """Resultado agregado do pipeline clássico."""

    status: ClassicalStatus
    verification: VerificationResult
    homography: FloatArray | None = None
    phase_logs: tuple[dict[str, object], ...] = field(default_factory=tuple)
