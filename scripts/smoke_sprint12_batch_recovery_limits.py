from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.batch_recovery import (
    BatchImageResult,
    BatchRecoveryConfig,
    BatchRecoveryService,
    RecoveryOrigin,
    RecoveryStatus,
    ReferenceSeedCatalog,
)


def result(image_id: str, idx: int, ok: bool) -> BatchImageResult:
    if ok:
        return BatchImageResult(
            image_id=image_id,
            status=RecoveryStatus.SUCCEEDED,
            georeference_origin=RecoveryOrigin.PRIMARY_REFERENCE,
            quality_score=0.9,
            rmse_px=2.0,
            p95_px=5.0,
            inliers=40,
            inlier_ratio=0.6,
            quadrants_covered=4,
            convex_hull_area_ratio=0.35,
            output_cog_uri=f"asset://{image_id}.cog.tif",
            sequence_index=idx,
        )
    return BatchImageResult(
        image_id=image_id,
        status=RecoveryStatus.FAILED,
        georeference_origin=RecoveryOrigin.FAILED,
        quality_score=0.0,
        sequence_index=idx,
    )


def main() -> None:
    large = tuple(result(f"img_{idx}", idx, idx < 120) for idx in range(200))
    config = BatchRecoveryConfig(
        max_seed_candidates_per_failed_image=10,
        max_total_pair_attempts=37,
        allow_recovered_as_seed=False,
    )
    report = BatchRecoveryService(config=config).recover(
        original_job_id="large-smoke",
        original_report={"count": 200},
        results=large,
    )
    review = BatchImageResult(
        image_id="review",
        status=RecoveryStatus.NEEDS_REVIEW,
        georeference_origin=RecoveryOrigin.NEEDS_REVIEW,
        quality_score=1.0,
        rmse_px=1.0,
        p95_px=2.0,
        inliers=50,
        inlier_ratio=0.8,
        quadrants_covered=4,
        convex_hull_area_ratio=0.6,
    )
    seeds = ReferenceSeedCatalog(config).build((review, result("ok", 1, True)))
    print(
        json.dumps(
            {
                "status": "ok",
                "large_batch_size": len(large),
                "attempt_limit": config.max_total_pair_attempts,
                "attempts_executed": report.total_pair_attempts,
                "limit_respected": report.max_total_pair_attempts_respected,
                "needs_review_seed_blocked": all(seed.image_id != "review" for seed in seeds),
                "allow_recovered_as_seed": config.allow_recovered_as_seed,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
