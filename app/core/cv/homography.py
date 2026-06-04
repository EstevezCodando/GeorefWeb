from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast

import cv2
import numpy as np

from app.core.cv.types import (
    BoolArray,
    ClassicalStatus,
    DescriptorMatch,
    FeatureSet,
    FloatArray,
    HomographyResult,
)


@dataclass(frozen=True, slots=True)
class RansacHomographyEstimator:
    """Estima homografia por RANSAC e calcula métricas residuais."""

    min_matches: int = 8
    reprojection_threshold_px: float = 4.0
    confidence: float = 0.995
    max_iterations: int = 4_000

    def estimate(
        self,
        source: FeatureSet,
        target: FeatureSet,
        matches: tuple[DescriptorMatch, ...],
    ) -> HomographyResult:
        raw_count = len(matches)
        if raw_count < self.min_matches:
            return HomographyResult(
                status=ClassicalStatus.FAILED,
                raw_match_count=raw_count,
                good_match_count=raw_count,
                message="Matches insuficientes para estimar homografia.",
            )
        src = np.array([source.keypoints_xy[m.query_index] for m in matches], dtype=np.float32)
        dst = np.array([target.keypoints_xy[m.train_index] for m in matches], dtype=np.float32)
        find_homography = cast(Any, cv2.findHomography)
        homography_raw, mask_raw = cast(
            tuple[object | None, object | None],
            find_homography(
                src,
                dst,
                cv2.RANSAC,
                ransacReprojThreshold=self.reprojection_threshold_px,
                maxIters=self.max_iterations,
                confidence=self.confidence,
            ),
        )
        if homography_raw is None or mask_raw is None:
            return HomographyResult(
                status=ClassicalStatus.FAILED,
                raw_match_count=raw_count,
                good_match_count=raw_count,
                message="RANSAC não encontrou homografia estável.",
            )
        homography = cast(FloatArray, np.asarray(homography_raw, dtype=np.float32))
        inlier_mask = cast(BoolArray, np.asarray(mask_raw).ravel().astype(bool))
        inlier_count = int(np.count_nonzero(inlier_mask))
        inlier_ratio = inlier_count / raw_count if raw_count else 0.0
        if inlier_count == 0:
            return HomographyResult(
                status=ClassicalStatus.FAILED,
                homography=homography,
                inlier_mask=inlier_mask,
                raw_match_count=raw_count,
                good_match_count=raw_count,
                inlier_count=0,
                inlier_ratio=0.0,
                message="Homografia sem inliers.",
            )
        projected_raw = cv2.perspectiveTransform(src.reshape(-1, 1, 2), homography).reshape(-1, 2)
        projected = cast(FloatArray, projected_raw.astype(np.float32))
        errors = np.linalg.norm(projected - dst, axis=1)
        inlier_errors = errors[inlier_mask]
        rmse = float(np.sqrt(np.mean(np.square(inlier_errors))))
        median = float(np.median(inlier_errors))
        p95 = float(np.percentile(inlier_errors, 95))
        return HomographyResult(
            status=ClassicalStatus.SUCCEEDED,
            homography=homography,
            inlier_mask=inlier_mask,
            raw_match_count=raw_count,
            good_match_count=raw_count,
            inlier_count=inlier_count,
            inlier_ratio=float(inlier_ratio),
            rmse_px=rmse,
            median_error_px=median,
            p95_error_px=p95,
        )
