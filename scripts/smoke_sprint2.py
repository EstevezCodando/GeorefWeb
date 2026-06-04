from __future__ import annotations

import cv2
import numpy as np
from app.core.cv.pipeline import ClassicalGeoreferencingPipeline


def make_synthetic_image(size: int = 420) -> np.ndarray:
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


def main() -> None:
    reference = make_synthetic_image()

    homography = np.array(
        [
            [0.98, 0.04, 18.0],
            [-0.03, 1.01, 24.0],
            [0.00002, -0.00003, 1.0],
        ],
        dtype=np.float64,
    )

    source = cv2.warpPerspective(
        reference,
        homography,
        (reference.shape[1], reference.shape[0]),
    )

    pipeline = ClassicalGeoreferencingPipeline()
    result = pipeline.run(source_image=source, reference_image=reference)

    print("status:", result.status.value)
    print("accepted:", result.verification.accepted)
    print("reasons:", result.verification.reasons)
    print("homography:")
    print(result.homography)

    print("\nphase logs:")
    for log in result.phase_logs:
        print(log)


if __name__ == "__main__":
    main()