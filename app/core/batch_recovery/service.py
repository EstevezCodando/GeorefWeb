from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from app.core.batch_recovery.catalog import ReferenceSeedCatalog, failed_candidates_from_results
from app.core.batch_recovery.evaluator import (
    DeterministicRecoveryEvaluator,
    attempt_passes_stricter_validation,
)
from app.core.batch_recovery.selector import CandidateSelector
from app.core.batch_recovery.types import (
    BatchImageResult,
    BatchRecoveryConfig,
    BatchRecoveryReport,
    FailedImageCandidate,
    RecoveryAttempt,
    RecoveryAttemptEvaluator,
    RecoveryGraph,
    RecoveryGraphEdge,
    RecoveryOrigin,
    RecoveryStatus,
    ReferenceSeed,
    stable_checksum,
)


@dataclass(frozen=True, slots=True)
class BatchRecoveryService:
    config: BatchRecoveryConfig = field(default_factory=BatchRecoveryConfig)
    evaluator: RecoveryAttemptEvaluator = field(default_factory=DeterministicRecoveryEvaluator)

    def recover(
        self,
        *,
        original_job_id: str,
        original_report: dict[str, object],
        results: tuple[BatchImageResult, ...],
        recovery_job_id: str | None = None,
        canceled: bool = False,
    ) -> BatchRecoveryReport:
        recovery_id = recovery_job_id or str(uuid.uuid4())
        checksum_before = stable_checksum(original_report)
        seeds = ReferenceSeedCatalog(self.config).build(results)
        failed = failed_candidates_from_results(results)
        selector = CandidateSelector(self.config)
        attempts: list[RecoveryAttempt] = []
        recovered: list[BatchImageResult] = []
        needs_review: set[str] = {
            item.image_id for item in failed if item.status == RecoveryStatus.NEEDS_REVIEW
        }
        still_failed: set[str] = {
            item.image_id for item in failed if item.status == RecoveryStatus.FAILED
        }
        graph_edges: list[RecoveryGraphEdge] = []
        active_seeds = list(seeds)
        attempts_used = 0

        if canceled:
            return self._report(
                original_job_id,
                recovery_id,
                checksum_before,
                seeds,
                failed,
                attempts,
                recovered,
                tuple(sorted(still_failed)),
                tuple(sorted(needs_review)),
                graph_edges,
                attempts_used,
            )

        for _iteration in range(max(self.config.max_iterations, 0)):
            changed = False
            for candidate in failed:
                if (
                    candidate.image_id not in still_failed
                    and candidate.image_id not in needs_review
                ):
                    continue
                selected = selector.select(candidate, tuple(active_seeds))
                for rank, seed in enumerate(selected, start=1):
                    if attempts_used >= self.config.max_total_pair_attempts:
                        break
                    attempts_used += 1
                    attempt = self.evaluator.evaluate(
                        candidate,
                        seed,
                        candidate_rank=rank,
                        config=self.config,
                    )
                    attempts.append(attempt)
                    quality = _quality_from_attempt(attempt)
                    graph_edges.append(
                        RecoveryGraphEdge(
                            source_seed_id=seed.image_id,
                            target_image_id=candidate.image_id,
                            status=attempt.status,
                            accepted=attempt.accepted,
                            matcher_used=attempt.matcher_used,
                            quality_score=quality,
                            reason=attempt.rejection_reason,
                        )
                    )
                    if attempt_passes_stricter_validation(attempt, self.config):
                        result = BatchImageResult(
                            image_id=candidate.image_id,
                            status=RecoveryStatus.SUCCEEDED,
                            georeference_origin=RecoveryOrigin.BATCH_PROPAGATION,
                            quality_score=quality,
                            rmse_px=attempt.rmse_px,
                            p95_px=attempt.p95_px,
                            inliers=attempt.inliers,
                            inlier_ratio=attempt.inlier_ratio,
                            quadrants_covered=attempt.quadrants_covered,
                            convex_hull_area_ratio=attempt.convex_hull_area_ratio,
                            output_cog_uri=f"asset://{candidate.image_id}.cog.tif",
                            local_features_uri=candidate.local_features_uri,
                            thumbnail_uri=candidate.thumbnail_uri,
                            global_embedding=candidate.global_embedding,
                            sequence_index=candidate.sequence_index,
                            eligible_as_seed=self.config.allow_recovered_as_seed,
                        )
                        recovered.append(result)
                        still_failed.discard(candidate.image_id)
                        needs_review.discard(candidate.image_id)
                        changed = True
                        if self.config.allow_recovered_as_seed and ReferenceSeedCatalog(
                            self.config
                        ).is_eligible(result):
                            active_seeds.append(_seed_from_recovered(result))
                        break
                if attempts_used >= self.config.max_total_pair_attempts:
                    break
            if attempts_used >= self.config.max_total_pair_attempts or not changed:
                break

        return self._report(
            original_job_id,
            recovery_id,
            checksum_before,
            seeds,
            failed,
            attempts,
            recovered,
            tuple(sorted(still_failed)),
            tuple(sorted(needs_review)),
            graph_edges,
            attempts_used,
        )

    def _report(
        self,
        original_job_id: str,
        recovery_job_id: str,
        checksum: str,
        seeds: tuple[ReferenceSeed, ...],
        failed: tuple[FailedImageCandidate, ...],
        attempts: list[RecoveryAttempt],
        recovered: list[BatchImageResult],
        still_failed: tuple[str, ...],
        needs_review: tuple[str, ...],
        graph_edges: list[RecoveryGraphEdge],
        attempts_used: int,
    ) -> BatchRecoveryReport:
        node_ids = sorted(
            {seed.image_id for seed in seeds}
            | {candidate.image_id for candidate in failed}
            | {item.image_id for item in recovered}
        )
        return BatchRecoveryReport(
            original_job_id=original_job_id,
            recovery_job_id=recovery_job_id,
            original_report_checksum=checksum,
            config=self.config,
            seeds=seeds,
            failed_candidates=failed,
            attempts=tuple(attempts),
            recovered=tuple(recovered),
            still_failed=still_failed,
            needs_review=needs_review,
            graph=RecoveryGraph(nodes=tuple(node_ids), edges=tuple(graph_edges)),
            total_pair_attempts=attempts_used,
            max_total_pair_attempts_respected=attempts_used <= self.config.max_total_pair_attempts,
        )


def _quality_from_attempt(attempt: RecoveryAttempt) -> float:
    if not attempt.accepted or attempt.rmse_px is None or attempt.p95_px is None:
        return 0.0
    error_score = max(0.0, 1.0 - (attempt.rmse_px / 10.0))
    return min(1.0, (attempt.inlier_ratio + error_score + attempt.convex_hull_area_ratio) / 2.2)


def _seed_from_recovered(result: BatchImageResult) -> ReferenceSeed:
    return ReferenceSeed(
        image_id=result.image_id,
        output_cog_uri=result.output_cog_uri or f"asset://{result.image_id}.cog.tif",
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
        recovered_seed=True,
    )


__all__ = ["BatchRecoveryService"]
