from __future__ import annotations

from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.cv.image_utils import ensure_uint8_image
from app.core.cv.types import FloatArray, UInt8Array


def warp_perspective(
    image: NDArray[Any],
    homography: FloatArray,
    output_size: tuple[int, int],
    border_value: int = 0,
) -> UInt8Array:
    """Aplica homografia em imagem com tamanho de saída `(width, height)`."""
    if homography.shape != (3, 3):
        msg = "Homografia deve ter shape (3, 3)."
        raise ValueError(msg)
    width, height = output_size
    if width <= 0 or height <= 0:
        msg = "output_size deve conter largura e altura positivas."
        raise ValueError(msg)
    normalized = ensure_uint8_image(image)
    warped = cv2.warpPerspective(
        cast(cv2.typing.MatLike, normalized),
        cast(cv2.typing.MatLike, homography),
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(float(border_value),) * 4,
    )
    return cast(UInt8Array, warped)


def crop_valid_area(image: NDArray[Any], nodata: int = 0) -> UInt8Array:
    """Recorta bordas vazias por máscara de pixels diferentes de `nodata`."""
    normalized = ensure_uint8_image(image)
    if normalized.ndim == 2:
        mask = normalized != nodata
    else:
        mask = np.any(normalized != nodata, axis=2)
    coords = np.argwhere(mask)
    if coords.size == 0:
        return normalized
    min_y, min_x = coords.min(axis=0)
    max_y, max_x = coords.max(axis=0)
    cropped = normalized[int(min_y) : int(max_y) + 1, int(min_x) : int(max_x) + 1]
    return cropped.copy()
