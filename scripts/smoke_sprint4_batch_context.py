from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from app.application import (
    ReferenceContextBuilder,
    ReferenceFeatureCache,
    batch_georeference_with_context,
)
from app.core.reference.types import RenderedReference
from app.domain.geometry import Bounds
from numpy.typing import NDArray


@dataclass(slots=True)
class SmokeRenderer:
    image: NDArray[Any]
    calls: int = 0

    def cache_key(self) -> str:
        return "smoke-sprint4-renderer"

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
        self.calls += 1
        return RenderedReference(
            image=cv2.resize(self.image, (width, height)),
            bounds=bounds,
            crs=bounds.crs,
            pixel_size_x=bounds.width / width,
            pixel_size_y=bounds.height / height,
            source_type="synthetic",
        )


def make_reference(size: int = 420) -> NDArray[Any]:
    image = np.zeros((size, size, 3), dtype=np.uint8)
    rng = np.random.default_rng(42)
    for _ in range(80):
        center = tuple(int(v) for v in rng.integers(30, size - 30, size=2))
        radius = int(rng.integers(4, 13))
        color = tuple(int(v) for v in rng.integers(80, 255, size=3))
        cv2.circle(image, center, radius, color, -1)
    cv2.putText(
        image,
        "SPRINT4",
        (55, 220),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.3,
        (255, 255, 255),
        3,
        cv2.LINE_AA,
    )
    return image


def warp(reference: NDArray[Any], shift: float) -> NDArray[Any]:
    homography = np.array(
        [[0.99, 0.03, 12.0 + shift], [-0.02, 1.01, 18.0 + shift], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    return cv2.warpPerspective(reference, homography, (reference.shape[1], reference.shape[0]))


def main() -> None:
    reference = make_reference()
    renderer = SmokeRenderer(reference)
    bounds = Bounds(0, 0, 100, 100, "EPSG:3857")
    context = ReferenceContextBuilder(
        renderer=renderer,
        feature_cache=ReferenceFeatureCache(Path("workdir/smoke_sprint4/features")),
    ).build(bounds=bounds, width=420, height=420)

    images = tuple((f"img-{index}", warp(reference, float(index))) for index in range(7))
    report = batch_georeference_with_context(images, context, perform_warp=False)

    print("reference renderer calls:", renderer.calls)
    print("reference feature count:", context.context.feature_count)
    print("reference cache hit:", context.cache_hit)
    print("total images:", report.total_images)
    print("succeeded:", report.succeeded)
    print("failed:", report.failed)
    print("estimated saved renders:", report.estimated_saved_reference_renders)
    print("estimated saved descriptor runs:", report.estimated_saved_reference_descriptor_runs)
    print("reference build seconds:", round(report.reference_build_seconds, 6))
    print("total elapsed seconds:", round(report.total_elapsed_seconds, 6))

    for result in report.results:
        print(
            result.image_id,
            result.status.value,
            "inliers=",
            result.verification.inlier_count,
            "rmse=",
            result.verification.rmse_px,
        )


if __name__ == "__main__":
    main()
