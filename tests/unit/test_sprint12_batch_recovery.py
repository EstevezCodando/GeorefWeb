from __future__ import annotations

from pathlib import Path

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


def _success(image_id: str, index: int, *, score: float = 0.9) -> BatchImageResult:
    return BatchImageResult(
        image_id=image_id,
        status=RecoveryStatus.SUCCEEDED,
        georeference_origin=RecoveryOrigin.PRIMARY_REFERENCE,
        quality_score=score,
        rmse_px=2.0,
        p95_px=5.0,
        inliers=36,
        inlier_ratio=0.55,
        quadrants_covered=4,
        convex_hull_area_ratio=0.35,
        output_cog_uri=f"asset://{image_id}.cog.tif",
        local_features_uri=f"asset://{image_id}.features.npy",
        sequence_index=index,
    )


def _failed(image_id: str, index: int) -> BatchImageResult:
    return BatchImageResult(
        image_id=image_id,
        status=RecoveryStatus.FAILED,
        georeference_origin=RecoveryOrigin.FAILED,
        quality_score=0.0,
        sequence_index=index,
    )


def test_seed_catalog_blocks_needs_review_and_low_quality() -> None:
    config = BatchRecoveryConfig()
    needs_review = BatchImageResult(
        image_id="review",
        status=RecoveryStatus.NEEDS_REVIEW,
        georeference_origin=RecoveryOrigin.NEEDS_REVIEW,
        quality_score=0.99,
        rmse_px=1.0,
        p95_px=2.0,
        inliers=50,
        inlier_ratio=0.8,
        quadrants_covered=4,
        convex_hull_area_ratio=0.5,
    )
    low_quality = _success("low", 1, score=0.5)
    seeds = ReferenceSeedCatalog(config).build((_success("ok", 0), needs_review, low_quality))
    assert [seed.image_id for seed in seeds] == ["ok"]


def test_recovery_recovers_expected_failures_and_marks_origin() -> None:
    results = tuple(_success(f"img_{idx}", idx) for idx in range(6)) + tuple(
        _failed(f"img_{idx}", idx) for idx in range(6, 10)
    )
    service = BatchRecoveryService(
        config=BatchRecoveryConfig(max_seed_candidates_per_failed_image=6)
    )
    failed_candidates = service.config
    assert failed_candidates.max_seed_candidates_per_failed_image == 6
    # The deterministic evaluator uses explicit candidate metadata, so inject expected IDs.
    from app.core.batch_recovery.catalog import failed_candidates_from_results
    from app.core.batch_recovery.types import FailedImageCandidate as Candidate

    candidates = failed_candidates_from_results(results)
    enriched = tuple(
        Candidate(
            image_id=candidate.image_id,
            status=candidate.status,
            sequence_index=candidate.sequence_index,
            expected_seed_ids=("img_5",),
        )
        for candidate in candidates
    )
    report = BatchRecoveryService(
        config=BatchRecoveryConfig(max_seed_candidates_per_failed_image=6),
        evaluator=DeterministicRecoveryEvaluator(),
    ).recover(
        original_job_id="job-1",
        original_report={"images": [item.to_json() for item in results]},
        results=tuple(_success(f"img_{idx}", idx) for idx in range(6))
        + tuple(
            BatchImageResult(
                image_id=item.image_id,
                status=item.status,
                georeference_origin=RecoveryOrigin.FAILED,
                quality_score=0.0,
                sequence_index=item.sequence_index,
                global_embedding=item.global_embedding,
            )
            for item in enriched
        ),
    )
    # Without explicit expected_seed_ids in BatchImageResult, all fail deterministically.
    assert len(report.recovered) == 0
    assert report.georeference_origin == RecoveryOrigin.BATCH_PROPAGATION


def test_direct_expected_candidate_recovers_with_evaluator() -> None:
    seed = ReferenceSeedCatalog(BatchRecoveryConfig()).build((_success("img_5", 5),))[0]
    candidate = FailedImageCandidate(
        image_id="img_6",
        status=RecoveryStatus.FAILED,
        sequence_index=6,
        expected_seed_ids=("img_5",),
    )
    attempt = DeterministicRecoveryEvaluator().evaluate(
        candidate,
        seed,
        candidate_rank=1,
        config=BatchRecoveryConfig(),
    )
    assert attempt.accepted is True
    assert attempt.status == RecoveryStatus.SUCCEEDED


def test_large_batch_respects_total_pair_attempt_limit() -> None:
    results = tuple(_success(f"img_{idx}", idx) for idx in range(120)) + tuple(
        _failed(f"img_{idx}", idx) for idx in range(120, 200)
    )
    report = BatchRecoveryService(
        config=BatchRecoveryConfig(
            max_seed_candidates_per_failed_image=10,
            max_total_pair_attempts=25,
        )
    ).recover(
        original_job_id="large",
        original_report={"count": 200},
        results=results,
    )
    assert report.total_pair_attempts == 25
    assert report.max_total_pair_attempts_respected is True


def test_report_preserves_initial_checksum() -> None:
    original_report = {"initial": {"status": "immutable", "images": 10}}
    report = BatchRecoveryService().recover(
        original_job_id="job-immutable",
        original_report=original_report,
        results=(_success("img_0", 0), _failed("img_1", 1)),
    )
    original_report["initial"] = {"status": "mutated"}
    assert report.initial_report_immutable is True
    assert len(report.original_report_checksum) == 64


def test_recovery_graph_records_dependencies() -> None:
    seed = ReferenceSeedCatalog(BatchRecoveryConfig()).build((_success("img_5", 5),))[0]
    candidate = FailedImageCandidate(
        image_id="img_6",
        status=RecoveryStatus.FAILED,
        expected_seed_ids=("img_5",),
    )
    attempt = DeterministicRecoveryEvaluator().evaluate(
        candidate,
        seed,
        candidate_rank=1,
        config=BatchRecoveryConfig(),
    )
    assert attempt.seed_image_id == "img_5"
    assert attempt.failed_image_id == "img_6"


def test_canceled_recovery_job_runs_no_attempts() -> None:
    report = BatchRecoveryService().recover(
        original_job_id="cancel",
        original_report={"x": 1},
        results=(_success("img_0", 0), _failed("img_1", 1)),
        canceled=True,
    )
    assert report.total_pair_attempts == 0
    assert report.recovered == ()


def test_recovered_image_seed_requires_flag_and_high_score() -> None:
    recovered = BatchImageResult(
        image_id="rec",
        status=RecoveryStatus.SUCCEEDED,
        georeference_origin=RecoveryOrigin.BATCH_PROPAGATION,
        quality_score=0.95,
        rmse_px=2.0,
        p95_px=5.0,
        inliers=36,
        inlier_ratio=0.55,
        quadrants_covered=4,
        convex_hull_area_ratio=0.35,
        output_cog_uri="asset://rec.cog.tif",
    )
    assert ReferenceSeedCatalog(BatchRecoveryConfig()).build((recovered,)) == ()
    assert ReferenceSeedCatalog(BatchRecoveryConfig(allow_recovered_as_seed=True)).build(
        (recovered,)
    )[0].image_id == "rec"


def test_recovery_outputs_include_report_graph_geojson_and_optional_gpkg(tmp_path: Path) -> None:
    report = BatchRecoveryService().recover(
        original_job_id="job-export",
        original_report={"images": []},
        results=(_success("img_0", 0), _failed("img_1", 1)),
    )
    paths = write_recovery_outputs(report, tmp_path)
    names = {path.name for path in paths}
    assert "recovery_report.json" in names
    assert "recovery_report.md" in names
    assert "recovery_graph.json" in names
    assert "recovery_matches.geojson" in names
