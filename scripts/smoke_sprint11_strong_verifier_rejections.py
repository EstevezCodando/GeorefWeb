from __future__ import annotations

import json

import numpy as np
from app.core.cv.strong_verifier import StrongGeometricVerifier, StrongVerificationConfig
from app.core.cv.types import ClassicalStatus


def _cluster_case() -> tuple[str, tuple[str, ...]]:
    source = np.array(
        [[20.0 + col * 3.0, 20.0 + row * 3.0] for row in range(5) for col in range(6)],
        dtype=np.float64,
    )
    target = source + np.array([4.0, 5.0], dtype=np.float64)
    result = StrongGeometricVerifier(StrongVerificationConfig(min_inliers=12)).verify_points(
        source,
        target,
        image_width=200,
        image_height=160,
    )
    return result.status.value, result.reasons


def _reflection_case() -> tuple[str, tuple[str, ...]]:
    xs = np.linspace(20.0, 180.0, 6)
    ys = np.linspace(20.0, 140.0, 5)
    source = np.array([[x, y] for y in ys for x in xs], dtype=np.float64)
    target = source.copy()
    target[:, 0] = 200.0 - target[:, 0]
    result = StrongGeometricVerifier().verify_points(
        source,
        target,
        image_width=200,
        image_height=160,
    )
    return result.status.value, result.reasons


def _outlier_case() -> tuple[str, tuple[str, ...]]:
    rng = np.random.default_rng(7)
    base = np.array(
        [[20.0 + col * 18.0, 20.0 + row * 18.0] for row in range(4) for col in range(5)],
        dtype=np.float64,
    )
    inlier_target = base + np.array([5.0, 3.0], dtype=np.float64)
    source = np.vstack((base, rng.uniform(0.0, 200.0, size=(80, 2)))).astype(np.float64)
    target = np.vstack((inlier_target, rng.uniform(0.0, 200.0, size=(80, 2)))).astype(np.float64)
    result = StrongGeometricVerifier().verify_points(
        source,
        target,
        image_width=200,
        image_height=160,
    )
    return result.status.value, result.reasons


def main() -> None:
    cluster_status, cluster_reasons = _cluster_case()
    reflection_status, reflection_reasons = _reflection_case()
    outlier_status, outlier_reasons = _outlier_case()
    if cluster_status != ClassicalStatus.NEEDS_REVIEW.value:
        raise SystemExit(json.dumps({"status": "error", "cluster": cluster_status}))
    if reflection_status != ClassicalStatus.FAILED.value:
        raise SystemExit(json.dumps({"status": "error", "reflection": reflection_status}))
    if outlier_status != ClassicalStatus.FAILED.value:
        raise SystemExit(json.dumps({"status": "error", "outliers": outlier_status}))
    print(
        json.dumps(
            {
                "status": "ok",
                "cluster_status": cluster_status,
                "cluster_reasons": list(cluster_reasons),
                "reflection_status": reflection_status,
                "reflection_reasons": list(reflection_reasons),
                "outlier_status": outlier_status,
                "outlier_reasons": list(outlier_reasons),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
