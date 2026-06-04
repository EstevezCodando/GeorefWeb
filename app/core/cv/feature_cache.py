from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from app.core.cv.features import RootSIFTDetector
from app.core.cv.preprocessing import PreprocessMode, preprocess_for_matching
from app.core.cv.types import FeatureSet

ImageArray = NDArray[np.uint8]


def image_cache_key(image: ImageArray) -> str:
    array = np.ascontiguousarray(image)
    digest = hashlib.sha256()
    digest.update(str(array.shape).encode("ascii"))
    digest.update(str(array.dtype).encode("ascii"))
    digest.update(array.tobytes())
    return digest.hexdigest()[:24]


def safe_cache_name(value: str) -> str:
    return "".join(char if char.isalnum() or char in "._-" else "_" for char in value)


@dataclass(slots=True)
class FeatureCache:
    root: Path
    hits: int = 0
    misses: int = 0

    def get_or_compute(
        self,
        *,
        image: ImageArray,
        identity: str,
        mode: PreprocessMode,
        detector: RootSIFTDetector,
    ) -> tuple[FeatureSet, bool, int]:
        cache_dir = self.root / mode
        cache_dir.mkdir(parents=True, exist_ok=True)
        path = cache_dir / f"{safe_cache_name(identity)}.npz"
        if path.exists():
            with np.load(path) as data:
                features = FeatureSet(
                    keypoints_xy=np.asarray(data["keypoints_xy"], dtype=np.float32),
                    descriptors=np.asarray(data["descriptors"], dtype=np.float32),
                )
            self.hits += 1
            return features, True, features.count

        prepared = preprocess_for_matching(image, mode=mode)
        features = detector.detect_and_compute(prepared)
        np.savez_compressed(
            path,
            keypoints_xy=features.keypoints_xy.astype(np.float32, copy=False),
            descriptors=features.descriptors.astype(np.float32, copy=False),
        )
        self.misses += 1
        return features, False, features.count


__all__ = ["FeatureCache", "image_cache_key", "safe_cache_name"]
