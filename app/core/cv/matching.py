from __future__ import annotations

from dataclasses import dataclass

import cv2

from app.core.cv.types import DescriptorMatch, FeatureSet


@dataclass(frozen=True, slots=True)
class FLANNMatcher:
    """Matcher FLANN com ratio test de Lowe."""

    ratio_threshold: float = 0.75
    trees: int = 5
    checks: int = 64

    def match(self, source: FeatureSet, target: FeatureSet) -> tuple[DescriptorMatch, ...]:
        if source.count == 0 or target.count == 0:
            return ()
        if source.descriptors.shape[0] < 2 or target.descriptors.shape[0] < 2:
            return ()
        index_params: dict[str, bool | int | float | str] = {"algorithm": 1, "trees": self.trees}
        search_params: dict[str, bool | int | float | str] = {"checks": self.checks}
        matcher = cv2.FlannBasedMatcher(index_params, search_params)
        knn_matches = matcher.knnMatch(source.descriptors, target.descriptors, k=2)
        accepted: list[DescriptorMatch] = []
        for pair in knn_matches:
            if len(pair) < 2:
                continue
            first = pair[0]
            second = pair[1]
            if second.distance <= 0:
                continue
            ratio = float(first.distance / second.distance)
            if ratio <= self.ratio_threshold:
                accepted.append(
                    DescriptorMatch(
                        query_index=int(first.queryIdx),
                        train_index=int(first.trainIdx),
                        distance=float(first.distance),
                        ratio=ratio,
                    )
                )
        return tuple(accepted)
