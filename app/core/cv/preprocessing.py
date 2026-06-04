from __future__ import annotations

from typing import Literal, TypeAlias, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.cv.image_utils import to_grayscale_uint8
from app.core.cv.types import UInt8Array

PreprocessMode: TypeAlias = Literal[
    "gray",
    "gray_clahe",
    "gray_edges",
    "gray_clahe_edges",
]

VALID_PREPROCESS_MODES: tuple[PreprocessMode, ...] = (
    "gray",
    "gray_clahe",
    "gray_edges",
    "gray_clahe_edges",
)


def normalize_preprocess_mode(
    value: str | None,
    default: PreprocessMode = "gray_clahe",
) -> PreprocessMode:
    mode = (value or default).strip().lower()
    if mode == "gray":
        return "gray"
    if mode == "gray_clahe":
        return "gray_clahe"
    if mode == "gray_edges":
        return "gray_edges"
    if mode == "gray_clahe_edges":
        return "gray_clahe_edges"
    return default


def normalize_preprocess_modes(
    values: object,
    default: tuple[PreprocessMode, ...],
) -> tuple[PreprocessMode, ...]:
    if isinstance(values, str):
        raw_values = [part.strip() for part in values.split(",")]
    elif isinstance(values, list | tuple):
        raw_values = [str(item).strip() for item in values]
    else:
        raw_values = []
    normalized: list[PreprocessMode] = []
    for value in raw_values:
        mode = normalize_preprocess_mode(value, default=default[0] if default else "gray_clahe")
        if mode not in normalized:
            normalized.append(mode)
    return tuple(normalized) or default


def apply_clahe_gray(
    gray: NDArray[np.uint8],
    *,
    clip_limit: float = 2.0,
    tile_grid_size: tuple[int, int] = (8, 8),
) -> UInt8Array:
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_grid_size)
    return cast(UInt8Array, clahe.apply(gray))


def edge_mask_gray(
    gray: NDArray[np.uint8],
    *,
    canny_low: int = 50,
    canny_high: int = 150,
    dilation_kernel: int = 5,
) -> UInt8Array:
    kernel_size = max(1, int(dilation_kernel))
    edges = cv2.Canny(gray, int(canny_low), int(canny_high))
    kernel = np.ones((kernel_size, kernel_size), dtype=np.uint8)
    dilated = cv2.dilate(edges, kernel, iterations=1)
    masked = cv2.bitwise_and(gray, gray, mask=dilated)
    return cast(UInt8Array, masked)


def preprocess_for_matching(
    image: NDArray[np.uint8],
    *,
    mode: PreprocessMode = "gray_clahe",
) -> UInt8Array:
    gray = to_grayscale_uint8(image)
    if mode == "gray":
        return gray
    if mode == "gray_clahe":
        return apply_clahe_gray(gray)
    if mode == "gray_edges":
        return edge_mask_gray(gray)
    enhanced = apply_clahe_gray(gray)
    return edge_mask_gray(enhanced)


__all__ = [
    "VALID_PREPROCESS_MODES",
    "PreprocessMode",
    "apply_clahe_gray",
    "edge_mask_gray",
    "normalize_preprocess_mode",
    "normalize_preprocess_modes",
    "preprocess_for_matching",
]
