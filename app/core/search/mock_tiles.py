from __future__ import annotations

from typing import Protocol

import numpy as np
from numpy.typing import NDArray

ImageArray = NDArray[np.uint8]


class TileLike(Protocol):
    @property
    def z(self) -> int: ...

    @property
    def x(self) -> int: ...

    @property
    def y(self) -> int: ...


def mock_tile_image(coord: TileLike) -> ImageArray:
    base = int((coord.x * 37 + coord.y * 17 + coord.z * 11) % 180 + 40)
    image = np.full((64, 64, 3), base, dtype=np.uint8)
    image[8:56, 28:36, :] = min(255, base + 55)
    image[28:36, 8:56, :] = max(0, base - 55)
    image[:, :, 1] = np.clip(image[:, :, 1].astype(np.int16) + coord.x % 30, 0, 255).astype(
        np.uint8
    )
    image[:, :, 2] = np.clip(image[:, :, 2].astype(np.int16) + coord.y % 30, 0, 255).astype(
        np.uint8
    )
    return image


__all__ = ["mock_tile_image"]