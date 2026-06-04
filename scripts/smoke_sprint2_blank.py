from __future__ import annotations

import numpy as np
from app.core.cv.pipeline import ClassicalGeoreferencingPipeline


def main() -> None:
    image_a = np.zeros((300, 300, 3), dtype=np.uint8)
    image_b = np.zeros((300, 300, 3), dtype=np.uint8)

    result = ClassicalGeoreferencingPipeline().run(
        source_image=image_a,
        reference_image=image_b,
    )

    print("status:", result.status.value)
    print("accepted:", result.verification.accepted)
    print("reasons:", result.verification.reasons)
    print("homography:", result.homography)

    print("\nphase logs:")
    for log in result.phase_logs:
        print(log)


if __name__ == "__main__":
    main()