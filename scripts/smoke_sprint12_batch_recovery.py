from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.batch_recovery import (
    BatchImageResult,
    BatchRecoveryConfig,
    BatchRecoveryService,
    FailedImageCandidate,
    RecoveryOrigin,
    RecoveryStatus,
    ReferenceSeedCatalog,
    write_recovery_outputs,
)
from app.core.batch_recovery.evaluator import DeterministicRecoveryEvaluator


def success(image_id: str, index: int) -> BatchImageResult:
    return BatchImageResult(
        image_id=image_id,
        status=RecoveryStatus.SUCCEEDED,
        georeference_origin=RecoveryOrigin.PRIMARY_REFERENCE,
        quality_score=0.92,
        rmse_px=2.0,
        p95_px=5.0,
        inliers=40,
        inlier_ratio=0.6,
        quadrants_covered=4,
        convex_hull_area_ratio=0.35,
        output_cog_uri=f"asset://{image_id}.cog.tif",
        local_features_uri=f"asset://{image_id}.npy",
        sequence_index=index,
    )


def failed(image_id: str, index: int) -> BatchImageResult:
    return BatchImageResult(
        image_id=image_id,
        status=RecoveryStatus.FAILED,
        georeference_origin=RecoveryOrigin.FAILED,
        quality_score=0.0,
        sequence_index=index,
    )


def main() -> None:
    results = tuple(success(f"img_{idx}", idx) for idx in range(6)) + tuple(
        failed(f"img_{idx}", idx) for idx in range(6, 10)
    )
    seeds = ReferenceSeedCatalog(BatchRecoveryConfig()).build(results)
    candidate = FailedImageCandidate(
        image_id="img_6",
        status=RecoveryStatus.FAILED,
        sequence_index=6,
        expected_seed_ids=("img_5",),
    )
    attempt = DeterministicRecoveryEvaluator().evaluate(
        candidate,
        seeds[-1],
        candidate_rank=1,
        config=BatchRecoveryConfig(),
    )
    report = BatchRecoveryService(
        config=BatchRecoveryConfig(max_seed_candidates_per_failed_image=6)
    ).recover(
        original_job_id="smoke-batch",
        original_report={"images": [item.to_json() for item in results]},
        results=results,
    )
    with tempfile.TemporaryDirectory(prefix="georref_sprint12_") as tmp:
        paths = write_recovery_outputs(report, Path(tmp))
        print(
            json.dumps(
                {
                    "status": "ok",
                    "seed_count": len(seeds),
                    "failed_count": 4,
                    "direct_attempt_accepted": attempt.accepted,
                    "attempts": report.total_pair_attempts,
                    "origin": report.georeference_origin.value,
                    "outputs": sorted(path.name for path in paths),
                    "warning": (
                        "Recuperação por propagação é job derivado opcional; "
                        "não sobrescreve relatório inicial."
                    ),
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
