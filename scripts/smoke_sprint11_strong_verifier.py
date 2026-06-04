from __future__ import annotations

import json

import numpy as np
from app.core.cv.strong_verifier import StrongGeometricVerifier


def main() -> None:
    xs = np.linspace(20.0, 180.0, 6)
    ys = np.linspace(20.0, 140.0, 5)
    source = np.array([[x, y] for y in ys for x in xs], dtype=np.float64)
    target = source + np.array([11.0, 6.0], dtype=np.float64)
    result = StrongGeometricVerifier().verify_points(
        source,
        target,
        image_width=200,
        image_height=160,
    )
    if not result.accepted or result.metrics is None:
        raise SystemExit(
            json.dumps(
                {"status": "error", "result": result.to_json()},
                ensure_ascii=False,
            )
        )
    print(
        json.dumps(
            {
                "status": "ok",
                "decision": result.status.value,
                "method": result.metrics.method,
                "inliers": result.metrics.inlier_count,
                "inlier_ratio": round(result.metrics.inlier_ratio, 3),
                "rmse_px": result.metrics.rmse_px,
                "quadrants": result.metrics.quadrants_covered,
                "convex_hull_area_ratio": round(result.metrics.convex_hull_area_ratio, 3),
                "leave_one_out_rmse_px": result.metrics.leave_one_out_rmse_px,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
