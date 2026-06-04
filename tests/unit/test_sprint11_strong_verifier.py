from __future__ import annotations

import numpy as np
from app.core.cv.strong_verifier import StrongGeometricVerifier, StrongVerificationConfig
from app.core.cv.types import ClassicalStatus


def _grid_points(
    *,
    cols: int = 6,
    rows: int = 5,
    width: int = 200,
    height: int = 160,
) -> np.ndarray:
    xs = np.linspace(20.0, float(width - 20), cols)
    ys = np.linspace(20.0, float(height - 20), rows)
    return np.array([[x, y] for y in ys for x in xs], dtype=np.float64)


def test_strong_verifier_accepts_well_distributed_translation() -> None:
    source = _grid_points()
    target = source + np.array([12.0, 7.0], dtype=np.float64)
    result = StrongGeometricVerifier().verify_points(
        source,
        target,
        image_width=200,
        image_height=160,
    )
    assert result.status == ClassicalStatus.SUCCEEDED
    assert result.accepted is True
    assert result.metrics is not None
    assert result.metrics.method in {"USAC_MAGSAC", "USAC_DEFAULT", "RANSAC"}
    assert result.metrics.quadrants_covered == 4
    assert result.metrics.convex_hull_area_ratio > 0.18
    assert result.metrics.leave_one_out_rmse_px is not None
    assert result.to_json()["accepted"] is True


def test_clustered_matches_need_review_even_with_low_rmse() -> None:
    source = np.array(
        [[20.0 + col * 3.0, 20.0 + row * 3.0] for row in range(5) for col in range(6)],
        dtype=np.float64,
    )
    target = source + np.array([6.0, 4.0], dtype=np.float64)
    verifier = StrongGeometricVerifier(
        StrongVerificationConfig(
            min_inliers=12,
            min_inlier_ratio=0.8,
            min_convex_hull_area_ratio=0.18,
        )
    )
    result = verifier.verify_points(source, target, image_width=200, image_height=160)
    assert result.status == ClassicalStatus.NEEDS_REVIEW
    assert result.accepted is False
    assert "too_few_quadrants_covered" in result.reasons
    assert "low_convex_hull_area_ratio" in result.reasons


def test_degenerate_collinear_matches_are_rejected() -> None:
    source = np.array([[20.0 + index * 5.0, 80.0] for index in range(30)], dtype=np.float64)
    target = source + np.array([8.0, 0.0], dtype=np.float64)
    result = StrongGeometricVerifier().verify_points(
        source,
        target,
        image_width=200,
        image_height=160,
    )
    assert result.status == ClassicalStatus.FAILED
    assert result.accepted is False
    assert result.reasons


def test_reflection_or_axis_flip_is_rejected() -> None:
    source = _grid_points()
    target = source.copy()
    target[:, 0] = 200.0 - target[:, 0]
    result = StrongGeometricVerifier().verify_points(
        source,
        target,
        image_width=200,
        image_height=160,
    )
    assert result.status == ClassicalStatus.FAILED
    assert (
        "implausible_reflection_or_axis_flip" in result.reasons
        or "homography_estimation_failed" in result.reasons
    )


def test_severe_outliers_are_rejected_by_inlier_ratio() -> None:
    rng = np.random.default_rng(42)
    inlier_source = _grid_points(cols=5, rows=4)
    inlier_target = inlier_source + np.array([5.0, 3.0], dtype=np.float64)
    outlier_source = rng.uniform(0.0, 200.0, size=(80, 2))
    outlier_target = rng.uniform(0.0, 200.0, size=(80, 2))
    source = np.vstack((inlier_source, outlier_source)).astype(np.float64)
    target = np.vstack((inlier_target, outlier_target)).astype(np.float64)
    result = StrongGeometricVerifier().verify_points(
        source,
        target,
        image_width=200,
        image_height=160,
    )
    assert result.status == ClassicalStatus.FAILED
    assert "low_inlier_ratio" in result.reasons or "too_few_inliers" in result.reasons


def test_few_quadrants_need_review() -> None:
    xs = np.linspace(20.0, 180.0, 12)
    ys = np.linspace(20.0, 55.0, 3)
    source = np.array([[x, y] for y in ys for x in xs], dtype=np.float64)
    target = source + np.array([7.0, 2.0], dtype=np.float64)
    config = StrongVerificationConfig(
        min_inliers=20,
        min_inlier_ratio=0.8,
        min_convex_hull_area_ratio=0.05,
    )
    result = StrongGeometricVerifier(config).verify_points(
        source,
        target,
        image_width=200,
        image_height=160,
    )
    assert result.status == ClassicalStatus.NEEDS_REVIEW
    assert "too_few_quadrants_covered" in result.reasons
