from __future__ import annotations

import math
from dataclasses import dataclass

from app.core.batch_recovery.types import BatchRecoveryConfig, FailedImageCandidate, ReferenceSeed


@dataclass(frozen=True, slots=True)
class CandidateSelector:
    """Seleciona top-K sementes antes de acionar matchers caros."""

    config: BatchRecoveryConfig

    def select(
        self,
        candidate: FailedImageCandidate,
        seeds: tuple[ReferenceSeed, ...],
    ) -> tuple[ReferenceSeed, ...]:
        ranked = sorted(
            seeds,
            key=lambda seed: (
                self._score(candidate, seed),
                seed.quality_score,
                seed.image_id,
            ),
            reverse=True,
        )
        return tuple(ranked[: self.config.max_seed_candidates_per_failed_image])

    def _score(self, candidate: FailedImageCandidate, seed: ReferenceSeed) -> float:
        score = seed.quality_score
        if candidate.sequence_index is not None:
            try:
                seed_index = int(seed.image_id.rsplit("_", 1)[-1])
            except ValueError:
                seed_index = None
            if seed_index is not None:
                score += 1.0 / (1.0 + abs(candidate.sequence_index - seed_index))
        if candidate.global_embedding and seed.global_embedding:
            score += _cosine(candidate.global_embedding, seed.global_embedding)
        if seed.local_features_uri and candidate.local_features_uri:
            score += 0.1
        return score


def _cosine(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    size = min(len(left), len(right))
    if size == 0:
        return 0.0
    dot = sum(left[i] * right[i] for i in range(size))
    nl = math.sqrt(sum(left[i] * left[i] for i in range(size)))
    nr = math.sqrt(sum(right[i] * right[i] for i in range(size)))
    if nl == 0.0 or nr == 0.0:
        return 0.0
    return dot / (nl * nr)


__all__ = ["CandidateSelector"]
