from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from app.application import (
    CancellationToken,
    ReferenceContextBuilder,
    ReferenceFeatureCache,
    batch_georeference_with_context,
    georeference_image_with_context,
)
from app.core.cv.features import RootSIFTDetector
from app.core.cv.types import FeatureSet, HomographyResult, VerificationResult
from app.core.cv.verifier import GeometricVerifier
from app.core.reference.types import RenderedReference
from app.domain.geometry import Bounds
from numpy.typing import NDArray


@dataclass(slots=True)
class CountingRenderer:
    image: NDArray[Any]
    calls: int = 0

    def cache_key(self) -> str:
        return "counting-renderer"

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
        self.calls += 1
        return RenderedReference(
            image=cv2.resize(self.image, (width, height)),
            bounds=bounds,
            crs=bounds.crs,
            pixel_size_x=bounds.width / width,
            pixel_size_y=bounds.height / height,
            source_type="raster",
        )


@dataclass(slots=True)
class CountingDetector:
    real: RootSIFTDetector
    calls: int = 0

    def detect_and_compute(self, image: NDArray[Any]) -> FeatureSet:
        self.calls += 1
        return self.real.detect_and_compute(image)


@dataclass(slots=True)
class ExplodingDetector:
    calls: int = 0

    def detect_and_compute(self, image: NDArray[Any]) -> FeatureSet:
        self.calls += 1
        if self.calls == 2:
            msg = "falha simulada no detector"
            raise RuntimeError(msg)
        return RootSIFTDetector().detect_and_compute(image)


def synthetic_reference(size: int = 420) -> NDArray[Any]:
    image = np.zeros((size, size, 3), dtype=np.uint8)
    rng = np.random.default_rng(42)
    for _ in range(80):
        center = tuple(int(v) for v in rng.integers(30, size - 30, size=2))
        radius = int(rng.integers(4, 13))
        color = tuple(int(v) for v in rng.integers(80, 255, size=3))
        cv2.circle(image, center, radius, color, -1)
    for _ in range(25):
        pt1 = tuple(int(v) for v in rng.integers(10, size - 10, size=2))
        pt2 = tuple(int(v) for v in rng.integers(10, size - 10, size=2))
        color = tuple(int(v) for v in rng.integers(80, 255, size=3))
        cv2.line(image, pt1, pt2, color, 2)
    cv2.putText(
        image,
        "GEORREF",
        (70, 220),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.4,
        (255, 255, 255),
        3,
        cv2.LINE_AA,
    )
    return image


def warp_source(reference: NDArray[Any], tx: float = 18.0, ty: float = 24.0) -> NDArray[Any]:
    homography = np.array(
        [[0.98, 0.04, tx], [-0.03, 1.01, ty], [0.00002, -0.00003, 1.0]],
        dtype=np.float64,
    )
    return cv2.warpPerspective(reference, homography, (reference.shape[1], reference.shape[0]))


def test_reference_context_builder_renders_and_describes_once_for_batch(tmp_path: Path) -> None:
    reference = synthetic_reference()
    renderer = CountingRenderer(reference)
    detector = CountingDetector(RootSIFTDetector())
    bounds = Bounds(0, 0, 100, 100, "EPSG:3857")
    context = ReferenceContextBuilder(
        renderer=renderer,
        detector=detector,  # type: ignore[arg-type]
        feature_cache=ReferenceFeatureCache(tmp_path),
    ).build(bounds, 420, 420)

    images = tuple(
        (f"img-{index}", warp_source(reference, 10 + index, 12 + index))
        for index in range(7)
    )
    report = batch_georeference_with_context(images, context, perform_warp=False)

    assert renderer.calls == 1
    assert detector.calls == 1
    assert report.reference_render_count == 1
    assert report.reference_descriptor_count == 1
    assert report.estimated_saved_reference_renders == 6
    assert report.estimated_saved_reference_descriptor_runs == 6
    assert report.total_images == 7
    assert report.succeeded >= 5


def test_reference_feature_cache_hit_avoids_descriptor_recompute(tmp_path: Path) -> None:
    reference = synthetic_reference()
    renderer = CountingRenderer(reference)
    detector = CountingDetector(RootSIFTDetector())
    bounds = Bounds(0, 0, 100, 100, "EPSG:3857")
    cache = ReferenceFeatureCache(tmp_path)
    builder = ReferenceContextBuilder(
        renderer=renderer,
        detector=detector,  # type: ignore[arg-type]
        feature_cache=cache,
    )

    first = builder.build(bounds, 420, 420)
    second = builder.build(bounds, 420, 420)

    assert first.cache_hit is False
    assert second.cache_hit is True
    assert renderer.calls == 2
    assert detector.calls == 1
    assert first.context.feature_count == second.context.feature_count


def test_cancellation_before_warp_returns_failed_without_warp(tmp_path: Path) -> None:
    reference = synthetic_reference()
    renderer = CountingRenderer(reference)
    bounds = Bounds(0, 0, 100, 100, "EPSG:3857")
    context = ReferenceContextBuilder(
        renderer=renderer,
        feature_cache=ReferenceFeatureCache(tmp_path),
    ).build(bounds, 420, 420)
    source = warp_source(reference)
    token = CancellationToken()

    class CancelAfterVerifyVerifier(GeometricVerifier):
        def verify(self, result: HomographyResult) -> VerificationResult:
            verification = super().verify(result)
            token.cancel()
            return verification

    canceled = georeference_image_with_context(
        "img-canceled",
        source,
        context,
        verifier=CancelAfterVerifyVerifier(),
        cancellation_token=token,
        perform_warp=True,
    )

    assert canceled.status.value == "failed"
    assert canceled.warped_image is None
    assert canceled.error_message is not None
    assert "warp" in canceled.error_message


def test_batch_partial_failure_does_not_stop_later_images(tmp_path: Path) -> None:
    reference = synthetic_reference()
    renderer = CountingRenderer(reference)
    bounds = Bounds(0, 0, 100, 100, "EPSG:3857")
    context = ReferenceContextBuilder(
        renderer=renderer,
        feature_cache=ReferenceFeatureCache(tmp_path),
    ).build(bounds, 420, 420)
    good = warp_source(reference)
    images = (("ok-1", good), ("boom", good), ("ok-2", good))
    detector = ExplodingDetector()

    report = batch_georeference_with_context(
        images,
        context,
        detector=detector,  # type: ignore[arg-type]
        perform_warp=False,
    )

    assert report.total_images == 3
    assert report.errors == 1
    assert len(report.results) == 3
    assert report.results[0].status.value == "succeeded"
    assert report.results[1].status.value == "failed"
    assert report.results[2].status.value == "succeeded"


def test_blank_image_fails_with_context_without_exception(tmp_path: Path) -> None:
    reference = synthetic_reference()
    renderer = CountingRenderer(reference)
    bounds = Bounds(0, 0, 100, 100, "EPSG:3857")
    context = ReferenceContextBuilder(
        renderer=renderer,
        feature_cache=ReferenceFeatureCache(tmp_path),
    ).build(bounds, 420, 420)
    blank = np.zeros_like(reference)

    result = georeference_image_with_context("blank", blank, context, perform_warp=False)

    assert result.status.value == "failed"
    assert result.verification.accepted is False
    assert result.error_message is None
