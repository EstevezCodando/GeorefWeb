from __future__ import annotations

from dataclasses import dataclass

from app.core.cv.types import ClassicalStatus, HomographyResult, VerificationResult


@dataclass(frozen=True, slots=True)
class GeometricVerifier:
    """Verificador geométrico básico do Sprint 2."""

    min_inliers: int = 12
    min_inlier_ratio: float = 0.2
    max_rmse_px: float = 6.0

    def verify(self, result: HomographyResult) -> VerificationResult:
        reasons: list[str] = []
        if result.status != ClassicalStatus.SUCCEEDED or result.homography is None:
            reasons.append(result.message or "Homografia não estimada.")
        if result.inlier_count < self.min_inliers:
            reasons.append(f"inliers abaixo do mínimo: {result.inlier_count} < {self.min_inliers}.")
        if result.inlier_ratio < self.min_inlier_ratio:
            reasons.append(
                f"inlier_ratio abaixo do mínimo: {result.inlier_ratio:.3f} < "
                f"{self.min_inlier_ratio:.3f}."
            )
        if result.rmse_px is None:
            reasons.append("RMSE ausente.")
        elif result.rmse_px > self.max_rmse_px:
            reasons.append(f"RMSE acima do máximo: {result.rmse_px:.3f} > {self.max_rmse_px:.3f}.")
        accepted = not reasons
        status = ClassicalStatus.SUCCEEDED if accepted else ClassicalStatus.FAILED
        return VerificationResult(
            status=status,
            accepted=accepted,
            reasons=tuple(reasons),
            raw_match_count=result.raw_match_count,
            good_match_count=result.good_match_count,
            inlier_count=result.inlier_count,
            inlier_ratio=result.inlier_ratio,
            rmse_px=result.rmse_px,
            median_error_px=result.median_error_px,
            p95_error_px=result.p95_error_px,
        )
