from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from app.core.mosaic import (
    DiagnosticMosaicBuilder,
    MosaicConfig,
    MosaicImage,
    PairMatch,
    evaluate_homography_distortion,
    write_mosaic_outputs,
)
from numpy.typing import NDArray


def _grid_image(width: int = 160, height: int = 120, *, offset: int = 0) -> NDArray[np.uint8]:
    image = np.zeros((height, width, 3), dtype=np.uint8)
    for y in range(10 + offset, height, 24):
        image[max(y - 1, 0):min(y + 2, height), :, :] = 180
    for x in range(12 + offset, width, 28):
        image[:, max(x - 1, 0):min(x + 2, width), :] = 220
    image[25:50, 35:70, 0] = 255
    image[65:95, 95:130, 1] = 240
    image[45:80, 15:30, 2] = 210
    return image


def _translation(tx: float, ty: float) -> NDArray[np.float64]:
    return np.array(
        [[1.0, 0.0, tx], [0.0, 1.0, ty], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )


def _pair(
    *,
    source_id: str = "img-2",
    target_id: str = "img-1",
    homography: NDArray[np.float64] | None = None,
    confidence: float = 0.92,
    inliers: int = 42,
    rmse_px: float = 1.3,
    overlap_ratio: float = 0.45,
    repetitive_score: float = 0.0,
) -> PairMatch:
    return PairMatch(
        source_id=source_id,
        target_id=target_id,
        homography=_translation(-92.0, 0.0) if homography is None else homography,
        confidence=confidence,
        inliers=inliers,
        rmse_px=rmse_px,
        overlap_ratio=overlap_ratio,
        matcher_name="synthetic-test",
        repetitive_score=repetitive_score,
    )


def test_mosaic_pair_with_known_homography_creates_global_layout(tmp_path: Path) -> None:
    images = (
        MosaicImage("img-1", _grid_image()),
        MosaicImage("img-2", _grid_image(offset=4)),
    )
    result = DiagnosticMosaicBuilder().build(images, (_pair(),))

    assert result.accepted is True
    assert result.status == "diagnostic_mosaic_created"
    assert result.anchor_id in {"img-1", "img-2"}
    assert result.accepted_edge_count == 1
    assert result.rejected_edge_count == 0
    assert result.mosaic_image is not None
    assert result.canvas_width_px > images[0].width
    assert result.feature_count_after >= result.feature_count_before_max

    report_path, image_path = write_mosaic_outputs(result, tmp_path)
    assert report_path.exists()
    assert image_path is not None and image_path.exists()
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    assert payload["mode"] == "diagnostic_mosaic_not_georeferencing_evidence"
    assert "não usar como evidência única" in payload["warning"]


def test_mosaic_rejects_pair_without_overlap() -> None:
    images = (
        MosaicImage("img-1", _grid_image()),
        MosaicImage("img-2", _grid_image(offset=4)),
    )
    result = DiagnosticMosaicBuilder().build(
        images,
        (_pair(confidence=0.30, inliers=5, rmse_px=12.0, overlap_ratio=0.0),),
    )

    assert result.accepted is False
    assert result.status == "diagnostic_mosaic_rejected"
    assert result.reason == "no_pair_passed_quality_thresholds"
    assert result.decisions[0].status == "rejected"
    assert result.mosaic_image is None


def test_mosaic_rejects_repetitive_urban_false_positive_risk() -> None:
    images = (
        MosaicImage("urban-a", _grid_image()),
        MosaicImage("urban-b", _grid_image()),
    )
    result = DiagnosticMosaicBuilder().build(
        images,
        (_pair(source_id="urban-b", target_id="urban-a", repetitive_score=0.95),),
    )

    assert result.accepted is False
    assert result.decisions[0].reason == "repetitive_urban_false_positive_risk"


def test_mosaic_rejects_canvas_memory_exceeded() -> None:
    images = (
        MosaicImage("img-1", _grid_image()),
        MosaicImage("img-2", _grid_image(offset=4)),
    )
    builder = DiagnosticMosaicBuilder(config=MosaicConfig(max_canvas_pixels=50_000))
    result = builder.build(images, (_pair(homography=_translation(-1000.0, 0.0)),))

    assert result.accepted is False
    assert result.reason == "canvas_memory_limit_exceeded"
    assert result.accepted_edge_count == 1


def test_distortion_metrics_reject_implausible_scale() -> None:
    homography = np.array(
        [[3.5, 0.0, 0.0], [0.0, 3.5, 0.0], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    metrics = evaluate_homography_distortion(homography, width=160, height=120)

    assert metrics.scale_max > 2.0
    images = (
        MosaicImage("img-1", _grid_image()),
        MosaicImage("img-2", _grid_image()),
    )
    result = DiagnosticMosaicBuilder().build(images, (_pair(homography=homography),))
    assert result.accepted is False
    assert result.decisions[0].reason == "implausible_scale_change"
