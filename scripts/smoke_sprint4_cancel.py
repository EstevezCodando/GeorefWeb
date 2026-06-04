from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from app.application import CancellationToken, ReferenceContextBuilder, ReferenceFeatureCache
from app.application.reference_context import georeference_image_with_context
from app.core.cv.types import HomographyResult, VerificationResult
from app.core.cv.verifier import GeometricVerifier
from app.core.reference.types import RenderedReference
from app.domain.geometry import Bounds
from numpy.typing import NDArray


@dataclass(slots=True)
class SmokeRenderer:
    image: NDArray[Any]

    def cache_key(self) -> str:
        return "smoke-sprint4-cancel-renderer"

    def render(self, bounds: Bounds, width: int, height: int) -> RenderedReference:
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
    rng = np.random.default_rng(7)
    for _ in range(80):
        center = tuple(int(v) for v in rng.integers(30, size - 30, size=2))
        radius = int(rng.integers(4, 13))
        color = tuple(int(v) for v in rng.integers(80, 255, size=3))
        cv2.circle(image, center, radius, color, -1)
    cv2.putText(
        image,
        "CANCEL",
        (65, 220),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.3,
        (255, 255, 255),
        3,
        cv2.LINE_AA,
    )
    return image


def main() -> None:
    reference = make_reference()
    homography = np.array(
        [[0.99, 0.03, 12.0], [-0.02, 1.01, 18.0], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    source = cv2.warpPerspective(reference, homography, (reference.shape[1], reference.shape[0]))
    token = CancellationToken()

    class CancelAfterVerifyVerifier(GeometricVerifier):
        def verify(self, result: HomographyResult) -> VerificationResult:
            verification = super().verify(result)
            token.cancel()
            return verification

    context = ReferenceContextBuilder(
        renderer=SmokeRenderer(reference),
        feature_cache=ReferenceFeatureCache(Path("workdir/smoke_sprint4_cancel/features")),
    ).build(Bounds(0, 0, 100, 100, "EPSG:3857"), 420, 420)

    result = georeference_image_with_context(
        "img-cancel-before-warp",
        source,
        context,
        verifier=CancelAfterVerifyVerifier(),
        cancellation_token=token,
        perform_warp=True,
    )

    print("status:", result.status.value)
    print("accepted:", result.verification.accepted)
    print("warped image:", result.warped_image is not None)
    print("error:", result.error_message)
    print("phase logs:")
    for log in result.phase_logs:
        print(log)


if __name__ == "__main__":
    main()
