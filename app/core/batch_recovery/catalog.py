from __future__ import annotations

from dataclasses import dataclass

from app.core.batch_recovery.types import (
    BatchImageResult,
    BatchRecoveryConfig,
    FailedImageCandidate,
    RecoveryOrigin,
    RecoveryStatus,
    ReferenceSeed,
)


@dataclass(frozen=True, slots=True)
class ReferenceSeedCatalog:
    """Seleciona apenas resultados de alta confiança como sementes internas."""

    config: BatchRecoveryConfig

    def build(self, results: tuple[BatchImageResult, ...]) -> tuple[ReferenceSeed, ...]:
        seeds: list[ReferenceSeed] = []
        for result in results:
            if self.is_eligible(result):
                seeds.append(
                    ReferenceSeed(
                        image_id=result.image_id,
                        output_cog_uri=result.output_cog_uri or f"asset://{result.image_id}",
                        bbox=result.bbox,
                        crs=result.crs,
                        quality_score=result.quality_score,
                        georeference_origin=result.georeference_origin,
                        rmse_px=float(result.rmse_px or 0.0),
                        p95_px=float(result.p95_px or 0.0),
                        inliers=result.inliers,
                        inlier_ratio=result.inlier_ratio,
                        quadrants_covered=result.quadrants_covered,
                        convex_hull_area_ratio=result.convex_hull_area_ratio,
                        local_features_uri=result.local_features_uri,
                        thumbnail_uri=result.thumbnail_uri,
                        global_embedding=result.global_embedding,
                        recovered_seed=result.georeference_origin
                        == RecoveryOrigin.BATCH_PROPAGATION,
                    )
                )
        return tuple(seeds)

    def is_eligible(self, result: BatchImageResult) -> bool:
        if result.eligible_as_seed is False:
            return False
        if result.status != RecoveryStatus.SUCCEEDED:
            return False
        if result.georeference_origin == RecoveryOrigin.NEEDS_REVIEW:
            return False
        if result.georeference_origin == RecoveryOrigin.BATCH_PROPAGATION:
            if not self.config.allow_recovered_as_seed:
                return False
            if result.quality_score < self.config.recovered_seed_quality_threshold:
                return False
        if result.quality_score < self.config.seed_quality_threshold:
            return False
        if result.rmse_px is None or result.rmse_px > self.config.stricter_max_rmse_px:
            return False
        if result.p95_px is None or result.p95_px > self.config.stricter_max_p95_px:
            return False
        if result.inliers < self.config.stricter_min_inliers:
            return False
        if result.inlier_ratio < self.config.stricter_min_inlier_ratio:
            return False
        if result.quadrants_covered < self.config.stricter_min_quadrants_covered:
            return False
        return result.convex_hull_area_ratio >= self.config.stricter_min_convex_hull_area_ratio


def failed_candidates_from_results(
    results: tuple[BatchImageResult, ...]
) -> tuple[FailedImageCandidate, ...]:
    candidates: list[FailedImageCandidate] = []
    for result in results:
        if result.status in {RecoveryStatus.FAILED, RecoveryStatus.NEEDS_REVIEW}:
            candidates.append(
                FailedImageCandidate(
                    image_id=result.image_id,
                    status=result.status,
                    sequence_index=result.sequence_index,
                    thumbnail_uri=result.thumbnail_uri,
                    global_embedding=result.global_embedding,
                    local_features_uri=result.local_features_uri,
                )
            )
    return tuple(candidates)


__all__ = ["ReferenceSeedCatalog", "failed_candidates_from_results"]
