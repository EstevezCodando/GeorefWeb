"""Benchmark de matchers clássicos (RootSIFT/FLANN).

O benchmark de matchers IA foi removido junto com o módulo legado
`app.core.ai_matchers`. Para benchmarks IA, use `FakeAIMatcher` diretamente
ou integre `AIMatcherRegistry` ao pipeline de avaliação.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter

import numpy as np
from numpy.typing import NDArray

from app.core.cv.features import RootSIFTDetector
from app.core.cv.matching import FLANNMatcher
from app.core.cv.types import DescriptorMatch

ImageArray = NDArray[np.uint8]


@dataclass(frozen=True, slots=True)
class BenchmarkItem:
    """Par de imagens para benchmarking."""

    name: str
    source_image: ImageArray
    target_image: ImageArray


@dataclass(frozen=True, slots=True)
class MethodBenchmarkResult:
    """Resultado de um método de matching em um item de benchmark."""

    method: str
    item: str
    status: str
    match_count: int
    elapsed_seconds: float
    metrics: dict[str, object] = field(default_factory=dict)

    def to_json(self) -> dict[str, object]:
        return {
            "method": self.method,
            "item": self.item,
            "status": self.status,
            "match_count": self.match_count,
            "elapsed_seconds": self.elapsed_seconds,
            "metrics": self.metrics,
        }


def run_rootsift_baseline(item: BenchmarkItem) -> MethodBenchmarkResult:
    """Executa RootSIFT + FLANN como baseline de matching clássico."""
    start = perf_counter()
    detector = RootSIFTDetector(nfeatures=800)
    matcher = FLANNMatcher()
    source_features = detector.detect_and_compute(item.source_image)
    target_features = detector.detect_and_compute(item.target_image)
    matches: tuple[DescriptorMatch, ...] = matcher.match(source_features, target_features)
    elapsed = perf_counter() - start
    return MethodBenchmarkResult(
        method="rootsift_flann",
        item=item.name,
        status="succeeded" if matches else "failed",
        match_count=len(matches),
        elapsed_seconds=elapsed,
        metrics={
            "source_features": source_features.count,
            "target_features": target_features.count,
        },
    )


__all__ = ["BenchmarkItem", "MethodBenchmarkResult", "run_rootsift_baseline"]
