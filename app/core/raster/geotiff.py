from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import rasterio  # type: ignore[import-untyped]
from numpy.typing import NDArray
from rasterio.transform import Affine  # type: ignore[import-untyped]

from app.core.cv.image_utils import ensure_uint8_image
from app.domain.geometry import Bounds


def save_geotiff(
    image: NDArray[Any],
    output_path: str | Path,
    bounds: Bounds,
    dtype: str = "uint8",
) -> Path:
    """Salva GeoTIFF simples com transform derivado de `Bounds`."""
    normalized = ensure_uint8_image(image)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    height, width = normalized.shape[:2]
    transform = Affine.translation(bounds.minx, bounds.maxy) * Affine.scale(
        bounds.width / width,
        -bounds.height / height,
    )
    if normalized.ndim == 2:
        data = normalized.reshape(1, height, width)
    else:
        data = np.moveaxis(normalized, -1, 0)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=int(data.shape[0]),
        dtype=dtype,
        crs=bounds.crs,
        transform=transform,
        tiled=True,
        compress="deflate",
    ) as dataset:
        dataset.write(data)
    return path
