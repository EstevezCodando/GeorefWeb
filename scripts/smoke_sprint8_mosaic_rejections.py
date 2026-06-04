from __future__ import annotations

import json
import sys

import numpy as np
from app.core.mosaic import DiagnosticMosaicBuilder, MosaicConfig, MosaicImage, PairMatch
from numpy.typing import NDArray


def synthetic_image(width: int = 120, height: int = 90) -> NDArray[np.uint8]:
    image = np.zeros((height, width, 3), dtype=np.uint8)
    image[15:30, 20:45, 0] = 255
    image[40:70, 70:95, 1] = 230
    image[:, 10:13, :] = 180
    image[50:53, :, :] = 210
    return image


def translation(tx: float, ty: float) -> NDArray[np.float64]:
    return np.array(
        [[1.0, 0.0, tx], [0.0, 1.0, ty], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )


def main() -> None:
    images = (
        MosaicImage("a", synthetic_image()),
        MosaicImage("b", synthetic_image()),
    )

    no_overlap = DiagnosticMosaicBuilder().build(
        images,
        (
            PairMatch(
                source_id="b",
                target_id="a",
                homography=translation(-80.0, 0.0),
                confidence=0.20,
                inliers=4,
                rmse_px=18.0,
                overlap_ratio=0.0,
                matcher_name="synthetic-rejection",
            ),
        ),
    )
    if no_overlap.accepted or no_overlap.reason != "no_pair_passed_quality_thresholds":
        raise AssertionError(f"Rejeição por não sobreposição falhou: {no_overlap.to_json()}")

    repetitive = DiagnosticMosaicBuilder().build(
        images,
        (
            PairMatch(
                source_id="b",
                target_id="a",
                homography=translation(-80.0, 0.0),
                confidence=0.92,
                inliers=45,
                rmse_px=1.2,
                overlap_ratio=0.42,
                matcher_name="synthetic-rejection",
                repetitive_score=0.96,
            ),
        ),
    )
    if repetitive.accepted:
        raise AssertionError("Par repetitivo foi aceito indevidamente.")

    canvas = DiagnosticMosaicBuilder(config=MosaicConfig(max_canvas_pixels=40_000)).build(
        images,
        (
            PairMatch(
                source_id="b",
                target_id="a",
                homography=translation(-1000.0, 0.0),
                confidence=0.92,
                inliers=45,
                rmse_px=1.2,
                overlap_ratio=0.42,
                matcher_name="synthetic-rejection",
            ),
        ),
    )
    if canvas.accepted or canvas.reason != "canvas_memory_limit_exceeded":
        raise AssertionError(f"Limite de canvas não foi respeitado: {canvas.to_json()}")

    print(
        json.dumps(
            {
                "status": "ok",
                "no_overlap_reason": no_overlap.reason,
                "repetitive_reason": repetitive.decisions[0].reason,
                "canvas_reason": canvas.reason,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(
            json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False),
            file=sys.stderr,
        )
        raise
