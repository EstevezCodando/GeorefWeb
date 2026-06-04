from __future__ import annotations

from dataclasses import dataclass

from app.core.batch_recovery.types import (
    BatchRecoveryConfig,
    FailedImageCandidate,
    RecoveryAttempt,
    RecoveryStatus,
    ReferenceSeed,
)


@dataclass(frozen=True, slots=True)
class DeterministicRecoveryEvaluator:
    """Avaliador determinístico para smoke/CI; não gera pontos sintéticos.

    O sucesso depende de uma relação explícita `expected_seed_ids` no candidato,
    representando metadado de fixture/teste. Em produção este ponto será trocado
    por matchers reais da cascata, sempre validados geometricamente.
    """

    matcher_used: str = "rootsift_reduced"

    def evaluate(
        self,
        candidate: FailedImageCandidate,
        seed: ReferenceSeed,
        *,
        candidate_rank: int,
        config: BatchRecoveryConfig,
    ) -> RecoveryAttempt:
        if seed.image_id not in candidate.expected_seed_ids:
            return RecoveryAttempt(
                failed_image_id=candidate.image_id,
                seed_image_id=seed.image_id,
                candidate_rank=candidate_rank,
                matcher_used=self.matcher_used,
                raw_matches=12,
                inliers=6,
                inlier_ratio=0.2,
                rmse_px=9.0,
                p95_px=14.0,
                quadrants_covered=1,
                convex_hull_area_ratio=0.04,
                accepted=False,
                status=RecoveryStatus.FAILED,
                rejection_reason="no_geometric_support_from_seed",
                cost_tier="cheap",
            )
        return RecoveryAttempt(
            failed_image_id=candidate.image_id,
            seed_image_id=seed.image_id,
            candidate_rank=candidate_rank,
            matcher_used=self.matcher_used,
            raw_matches=max(config.stricter_min_inliers + 8, 32),
            inliers=max(config.stricter_min_inliers + 4, 28),
            inlier_ratio=max(config.stricter_min_inlier_ratio + 0.1, 0.45),
            rmse_px=min(config.stricter_max_rmse_px - 0.5, 3.5),
            p95_px=min(config.stricter_max_p95_px - 1.0, 7.0),
            quadrants_covered=max(config.stricter_min_quadrants_covered, 3),
            convex_hull_area_ratio=max(config.stricter_min_convex_hull_area_ratio + 0.05, 0.23),
            accepted=True,
            status=RecoveryStatus.SUCCEEDED,
            rejection_reason=None,
            cost_tier="cheap",
        )


def attempt_passes_stricter_validation(
    attempt: RecoveryAttempt,
    config: BatchRecoveryConfig,
) -> bool:
    if not attempt.accepted:
        return False
    if attempt.inliers < config.stricter_min_inliers:
        return False
    if attempt.inlier_ratio < config.stricter_min_inlier_ratio:
        return False
    if attempt.rmse_px is None or attempt.rmse_px > config.stricter_max_rmse_px:
        return False
    if attempt.p95_px is None or attempt.p95_px > config.stricter_max_p95_px:
        return False
    if attempt.quadrants_covered < config.stricter_min_quadrants_covered:
        return False
    return attempt.convex_hull_area_ratio >= config.stricter_min_convex_hull_area_ratio


__all__ = ["DeterministicRecoveryEvaluator", "attempt_passes_stricter_validation"]
