from __future__ import annotations

from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.cv.image_utils import ensure_uint8_image
from app.core.cv.types import UInt8Array


def to_rgb_uint8(image: NDArray[Any], *, input_order: str = "RGB") -> UInt8Array:
    """Normaliza imagem para uint8 RGB com três canais."""
    normalized = ensure_uint8_image(image)
    if normalized.ndim == 2:
        return cast(UInt8Array, cv2.cvtColor(normalized, cv2.COLOR_GRAY2RGB))
    if normalized.shape[2] == 1:
        return cast(UInt8Array, cv2.cvtColor(normalized[:, :, 0], cv2.COLOR_GRAY2RGB))
    if normalized.shape[2] == 4:
        if input_order.upper() == "BGRA":
            return cast(UInt8Array, cv2.cvtColor(normalized, cv2.COLOR_BGRA2RGB))
        return cast(UInt8Array, cv2.cvtColor(normalized, cv2.COLOR_RGBA2RGB))
    if input_order.upper() == "BGR":
        return cast(UInt8Array, cv2.cvtColor(normalized, cv2.COLOR_BGR2RGB))
    return normalized[:, :, :3].copy()


def bands_first_to_rgb(data: NDArray[Any]) -> UInt8Array:
    """Converte array rasterio bands-first para RGB uint8."""
    if data.ndim != 3:
        msg = "Array raster deve estar no formato bandas x altura x largura."
        raise ValueError(msg)
    bands = int(data.shape[0])
    if bands == 1:
        return to_rgb_uint8(data[0])
    moved = np.moveaxis(data[: min(bands, 4)], 0, -1)
    return to_rgb_uint8(moved)
