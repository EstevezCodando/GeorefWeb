from __future__ import annotations

import cv2
import numpy as np
import pytest
from app.core.cv import (
    ClassicalGeoreferencingPipeline,
    ClassicalStatus,
    FeatureSet,
    FLANNMatcher,
    GeometricVerifier,
    RansacHomographyEstimator,
    RootSIFTDetector,
)
from app.core.cv.homography import HomographyResult
from app.core.cv.image_utils import ImageValidationError, to_grayscale_uint8


def _synthetic_image(size: int = 420) -> np.ndarray:
    image = np.zeros((size, size), dtype=np.uint8)
    for y in range(50, size - 50, 45):
        for x in range(45, size - 45, 55):
            radius = 7 + ((x + y) // 25) % 9
            cv2.circle(image, (x, y), radius, 180 + ((x * y) % 70), -1)
            cv2.line(image, (x - 10, y), (x + 12, y + 4), 80 + ((x + y) % 120), 2)
    cv2.rectangle(image, (75, 300), (190, 360), 230, 3)
    cv2.putText(image, "GEO", (235, 110), cv2.FONT_HERSHEY_SIMPLEX, 1.2, 210, 3)
    return image


def test_classical_pipeline_estimates_known_homography() -> None:
    source = _synthetic_image()
    expected_h = np.array(
        [[1.0, 0.035, 24.0], [-0.025, 1.0, 18.0], [0.00008, -0.00004, 1.0]],
        dtype=np.float32,
    )
    reference = cv2.warpPerspective(source, expected_h, (source.shape[1], source.shape[0]))

    pipeline = ClassicalGeoreferencingPipeline(
        detector=RootSIFTDetector(nfeatures=2_000, contrast_threshold=0.005),
        matcher=FLANNMatcher(ratio_threshold=0.78),
        estimator=RansacHomographyEstimator(min_matches=8, reprojection_threshold_px=4.0),
        verifier=GeometricVerifier(min_inliers=12, min_inlier_ratio=0.2, max_rmse_px=3.5),
    )

    result = pipeline.run(source, reference)

    assert result.status == ClassicalStatus.SUCCEEDED
    assert result.homography is not None
    assert result.verification.inlier_count >= 12
    assert result.verification.rmse_px is not None
    assert result.verification.rmse_px <= 3.5
    normalized = result.homography / result.homography[2, 2]
    expected = expected_h / expected_h[2, 2]
    assert np.allclose(normalized, expected, atol=3.0)
    assert {entry["phase"] for entry in result.phase_logs} == {
        "detect",
        "match",
        "estimate_homography",
        "verify_geometry",
    }


def test_blank_image_fails_without_generic_exception() -> None:
    blank = np.zeros((256, 256), dtype=np.uint8)
    pipeline = ClassicalGeoreferencingPipeline()

    result = pipeline.run(blank, blank)

    assert result.status == ClassicalStatus.FAILED
    assert result.verification.accepted is False
    assert result.verification.raw_match_count == 0
    assert result.verification.reasons


def test_corrupted_empty_image_returns_controlled_error() -> None:
    with pytest.raises(ImageValidationError, match="Imagem vazia"):
        to_grayscale_uint8(np.array([], dtype=np.uint8))


@pytest.mark.parametrize(
    "image",
    [
        np.zeros((16, 16), dtype=np.uint8),
        np.zeros((16, 16, 3), dtype=np.uint8),
        np.zeros((16, 16, 4), dtype=np.uint8),
        np.zeros((16, 16), dtype=np.float32),
        np.zeros((16, 16), dtype=np.uint16),
    ],
)
def test_image_dtype_and_channels_are_normalized(image: np.ndarray) -> None:
    gray = to_grayscale_uint8(image)

    assert gray.dtype == np.uint8
    assert gray.shape == (16, 16)


def test_rootsift_is_deterministic_for_same_image() -> None:
    image = _synthetic_image(260)
    detector = RootSIFTDetector(nfeatures=800)

    first = detector.detect_and_compute(image)
    second = detector.detect_and_compute(image)

    assert first.count == second.count
    assert np.array_equal(first.keypoints_xy, second.keypoints_xy)
    assert np.array_equal(first.descriptors, second.descriptors)


def test_geometric_verifier_rejects_few_inliers() -> None:
    result = HomographyResult(
        status=ClassicalStatus.SUCCEEDED,
        homography=np.eye(3, dtype=np.float32),
        inlier_count=3,
        inlier_ratio=0.5,
        raw_match_count=6,
        good_match_count=6,
        rmse_px=1.0,
    )

    verification = GeometricVerifier(min_inliers=8).verify(result)

    assert verification.status == ClassicalStatus.FAILED
    assert verification.accepted is False
    assert any("inliers abaixo" in reason for reason in verification.reasons)


def test_feature_set_empty_count() -> None:
    features = FeatureSet(
        keypoints_xy=np.empty((0, 2), dtype=np.float32),
        descriptors=np.empty((0, 128), dtype=np.float32),
    )

    assert features.count == 0
