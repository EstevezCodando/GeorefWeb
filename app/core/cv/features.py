from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core.cv.image_utils import to_grayscale_uint8
from app.core.cv.types import FeatureSet


@dataclass(frozen=True, slots=True)
class RootSIFTDetector:
    """Detector SIFT com normalização RootSIFT."""

    nfeatures: int = 4_000
    contrast_threshold: float = 0.01
    edge_threshold: float = 10.0
    sigma: float = 1.6
    eps: float = 1e-7

    def detect_and_compute(self, image: NDArray[Any]) -> FeatureSet:
        gray = to_grayscale_uint8(image)
        sift_factory = cast(Callable[..., Any] | None, getattr(cv2, "SIFT_create", None))
        if sift_factory is None:
            msg = "OpenCV foi instalado sem suporte a SIFT. Use opencv-contrib-python-headless."
            raise RuntimeError(msg)
        sift = sift_factory(
            nfeatures=self.nfeatures,
            contrastThreshold=self.contrast_threshold,
            edgeThreshold=self.edge_threshold,
            sigma=self.sigma,
        )
        keypoints, descriptors_raw = sift.detectAndCompute(gray, None)
        if descriptors_raw is None or not keypoints:
            return FeatureSet(
                keypoints_xy=np.empty((0, 2), dtype=np.float32),
                descriptors=np.empty((0, 128), dtype=np.float32),
            )
        descriptors = cast(NDArray[np.float32], descriptors_raw.astype(np.float32, copy=False))
        l1_norm = np.linalg.norm(descriptors, ord=1, axis=1, keepdims=True)
        descriptors = descriptors / np.maximum(l1_norm, self.eps)
        descriptors = np.sqrt(descriptors).astype(np.float32)
        points = np.array([kp.pt for kp in keypoints], dtype=np.float32)
        return FeatureSet(keypoints_xy=points, descriptors=descriptors)
