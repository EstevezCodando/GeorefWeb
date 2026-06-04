from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from numpy.typing import NDArray

from app.core.cv.features import RootSIFTDetector
from app.core.cv.homography import RansacHomographyEstimator
from app.core.cv.logging import phase_log
from app.core.cv.matching import FLANNMatcher
from app.core.cv.types import ClassicalGeoreferenceResult, ClassicalStatus
from app.core.cv.verifier import GeometricVerifier


@dataclass(frozen=True, slots=True)
class ClassicalGeoreferencingPipeline:
    """Pipeline clássico: RootSIFT → FLANN → RANSAC → verificação básica."""

    detector: RootSIFTDetector = field(default_factory=RootSIFTDetector)
    matcher: FLANNMatcher = field(default_factory=FLANNMatcher)
    estimator: RansacHomographyEstimator = field(default_factory=RansacHomographyEstimator)
    verifier: GeometricVerifier = field(default_factory=GeometricVerifier)

    def run(
        self,
        source_image: NDArray[Any],
        reference_image: NDArray[Any],
    ) -> ClassicalGeoreferenceResult:
        logs: list[dict[str, object]] = []
        source_features = self.detector.detect_and_compute(source_image)
        reference_features = self.detector.detect_and_compute(reference_image)
        logs.append(
            phase_log(
                "detect",
                "succeeded",
                source_features=source_features.count,
                reference_features=reference_features.count,
            )
        )
        matches = self.matcher.match(source_features, reference_features)
        logs.append(phase_log("match", "succeeded", matches=len(matches)))
        homography = self.estimator.estimate(source_features, reference_features, matches)
        logs.append(
            phase_log(
                "estimate_homography",
                homography.status.value,
                inliers=homography.inlier_count,
                inlier_ratio=homography.inlier_ratio,
                rmse_px=homography.rmse_px,
            )
        )
        verification = self.verifier.verify(homography)
        logs.append(
            phase_log(
                "verify_geometry",
                verification.status.value,
                accepted=verification.accepted,
                reasons="; ".join(verification.reasons),
            )
        )
        status = ClassicalStatus.SUCCEEDED if verification.accepted else ClassicalStatus.FAILED
        return ClassicalGeoreferenceResult(
            status=status,
            verification=verification,
            homography=homography.homography,
            phase_logs=tuple(logs),
        )
