from __future__ import annotations

from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.cv.types import UInt8Array


class ImageValidationError(ValueError):
    """Erro controlado para imagens inválidas ou corrompidas."""


def ensure_uint8_image(image: NDArray[Any]) -> UInt8Array:
    """Normaliza imagem grayscale/RGB/RGBA para uint8 preservando canais."""
    if image.size == 0:
        msg = "Imagem vazia ou corrompida."
        raise ImageValidationError(msg)
    if image.ndim not in (2, 3):
        msg = "Imagem deve ter 2 dimensões ou 3 dimensões com canais."
        raise ImageValidationError(msg)
    if image.ndim == 3 and image.shape[2] not in (1, 3, 4):
        msg = "Imagem deve ter 1, 3 ou 4 canais."
        raise ImageValidationError(msg)
    if image.dtype == np.uint8:
        return cast(UInt8Array, image.copy())
    if np.issubdtype(image.dtype, np.floating):
        finite = image[np.isfinite(image)]
        if finite.size == 0:
            msg = "Imagem float não contém valores finitos."
            raise ImageValidationError(msg)
        min_value = float(finite.min())
        max_value = float(finite.max())
        if max_value <= min_value:
            return np.zeros(image.shape, dtype=np.uint8)
        float_scaled = (image.astype(np.float32) - min_value) / (max_value - min_value) * 255.0
        return cast(UInt8Array, np.clip(float_scaled, 0, 255).astype(np.uint8))
    if np.issubdtype(image.dtype, np.integer):
        info = np.iinfo(image.dtype)
        integer_scaled = (
            (image.astype(np.float32) - float(info.min))
            / float(info.max - info.min)
            * 255.0
        )
        return cast(UInt8Array, np.clip(integer_scaled, 0, 255).astype(np.uint8))
    msg = f"dtype de imagem não suportado: {image.dtype}."
    raise ImageValidationError(msg)


def to_grayscale_uint8(image: NDArray[Any]) -> UInt8Array:
    """Converte imagem grayscale/RGB/RGBA para grayscale uint8 para OpenCV."""
    normalized = ensure_uint8_image(image)
    if normalized.ndim == 2:
        return normalized
    if normalized.shape[2] == 1:
        return normalized[:, :, 0].copy()
    if normalized.shape[2] == 3:
        converted = cv2.cvtColor(normalized, cv2.COLOR_RGB2GRAY)
        return cast(UInt8Array, converted)
    converted = cv2.cvtColor(normalized, cv2.COLOR_RGBA2GRAY)
    return cast(UInt8Array, converted)
