from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from app.core.mosaic import DiagnosticMosaicBuilder, MosaicImage, PairMatch, write_mosaic_outputs
from numpy.typing import NDArray


def synthetic_image(width: int = 180, height: int = 120, *, offset: int = 0) -> NDArray[np.uint8]:
    image = np.zeros((height, width, 3), dtype=np.uint8)
    for y in range(12 + offset, height, 26):
        image[max(0, y - 1):min(height, y + 2), :, :] = 180
    for x in range(16 + offset, width, 30):
        image[:, max(0, x - 1):min(width, x + 2), :] = 220
    image[20:48, 25:72, 0] = 255
    image[60:95, 100:145, 1] = 235
    image[50:85, 18:36, 2] = 215
    return image


def translation(tx: float, ty: float) -> NDArray[np.float64]:
    return np.array(
        [[1.0, 0.0, tx], [0.0, 1.0, ty], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )


def main() -> None:
    images = (
        MosaicImage("frame-001", synthetic_image()),
        MosaicImage("frame-002", synthetic_image(offset=5)),
        MosaicImage("frame-003", synthetic_image(offset=9)),
    )
    pairs = (
        PairMatch(
            source_id="frame-002",
            target_id="frame-001",
            homography=translation(-105.0, 0.0),
            confidence=0.94,
            inliers=46,
            rmse_px=1.4,
            overlap_ratio=0.42,
            matcher_name="synthetic-smoke",
        ),
        PairMatch(
            source_id="frame-003",
            target_id="frame-002",
            homography=translation(-105.0, 0.0),
            confidence=0.91,
            inliers=39,
            rmse_px=1.8,
            overlap_ratio=0.38,
            matcher_name="synthetic-smoke",
        ),
        PairMatch(
            source_id="frame-003",
            target_id="frame-001",
            homography=translation(-900.0, 0.0),
            confidence=0.88,
            inliers=32,
            rmse_px=2.0,
            overlap_ratio=0.01,
            matcher_name="synthetic-smoke",
            repetitive_score=0.92,
        ),
    )
    result = DiagnosticMosaicBuilder().build(images, pairs)
    if not result.accepted:
        raise AssertionError(f"Mosaico diagnóstico foi rejeitado: {result.reason}")
    with tempfile.TemporaryDirectory(prefix="georref_sprint8_") as tmp:
        report_path, image_path = write_mosaic_outputs(result, Path(tmp))
        payload = result.to_json()
        if image_path is None or not image_path.exists():
            raise AssertionError("PNG do mosaico diagnóstico não foi gerado.")
        print(
            json.dumps(
                {
                    "status": "ok",
                    "accepted": result.accepted,
                    "accepted_edges": result.accepted_edge_count,
                    "rejected_edges": result.rejected_edge_count,
                    "canvas": [result.canvas_width_px, result.canvas_height_px],
                    "report": str(report_path),
                    "mosaic": str(image_path),
                    "warning": payload["warning"],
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
