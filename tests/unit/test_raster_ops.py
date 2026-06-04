from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import rasterio  # type: ignore[import-untyped]
from app.core.raster import crop_valid_area, save_geotiff, warp_perspective
from app.domain.geometry import Bounds


def test_warp_perspective_preserves_requested_size() -> None:
    image = np.zeros((40, 40), dtype=np.uint8)
    cv2.rectangle(image, (8, 8), (24, 24), 255, -1)
    homography = np.array([[1.0, 0.0, 4.0], [0.0, 1.0, 3.0], [0.0, 0.0, 1.0]], dtype=np.float32)

    warped = warp_perspective(image, homography, output_size=(50, 45))

    assert warped.shape == (45, 50)
    assert warped.dtype == np.uint8
    assert int(warped.max()) == 255


def test_crop_valid_area_removes_zero_border() -> None:
    image = np.zeros((20, 24), dtype=np.uint8)
    image[5:15, 7:18] = 255

    cropped = crop_valid_area(image)

    assert cropped.shape == (10, 11)
    assert int(cropped.min()) == 255


def test_crop_valid_area_handles_rgb() -> None:
    image = np.zeros((20, 24, 3), dtype=np.uint8)
    image[3:12, 4:10, 1] = 120

    cropped = crop_valid_area(image)

    assert cropped.shape == (9, 6, 3)


def test_save_geotiff_writes_readable_raster(tmp_path: Path) -> None:
    image = np.zeros((10, 12), dtype=np.uint8)
    image[2:8, 3:9] = 200
    bounds = Bounds(minx=-45.0, miny=-23.0, maxx=-44.0, maxy=-22.0, crs="EPSG:4326")
    path = tmp_path / "out.tif"

    output = save_geotiff(image, path, bounds)

    assert output == path
    with rasterio.open(output) as dataset:
        assert dataset.width == 12
        assert dataset.height == 10
        assert dataset.count == 1
        assert str(dataset.crs) == "EPSG:4326"
        data = dataset.read(1)
    assert data.shape == (10, 12)
    assert int(data.max()) == 200
