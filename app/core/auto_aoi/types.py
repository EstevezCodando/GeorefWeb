from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.domain.geometry import Bounds

AutoAoiMode = Literal["conservative", "balanced", "aggressive"]
AutoAoiStrategy = Literal[
    "rank1_strong",
    "consensus_candidate",
    "topk_union",
    "original_aoi_fallback",
    "rejected_empty_geometry",
    "rejected_low_score",
    "rejected_large_union",
]
AutoAoiConfidence = Literal["high", "medium", "low", "fallback"]


@dataclass(frozen=True, slots=True)
class AutoAoiPolicy:
    mode: AutoAoiMode
    buffer_percent: float
    min_buffer_m: float
    max_buffer_m: float | None
    min_score_visual: float
    min_score_total: float
    min_rank_gap: float
    top_k_union: int
    max_auto_aoi_area_ratio: float
    clamp_to_original_aoi: bool
    prefer_consensus_candidate: bool
    fallback_to_original_aoi: bool

    def __post_init__(self) -> None:
        if self.buffer_percent < 0.0:
            raise ValueError("buffer_percent deve ser maior ou igual a zero.")
        if self.min_buffer_m < 0.0:
            raise ValueError("min_buffer_m deve ser maior ou igual a zero.")
        if self.max_buffer_m is not None and self.max_buffer_m < self.min_buffer_m:
            raise ValueError("max_buffer_m deve ser maior ou igual a min_buffer_m.")
        if not 0.0 <= self.min_score_visual <= 1.0:
            raise ValueError("min_score_visual deve estar entre 0 e 1.")
        if not 0.0 <= self.min_score_total <= 1.0:
            raise ValueError("min_score_total deve estar entre 0 e 1.")
        if self.min_rank_gap < 0.0:
            raise ValueError("min_rank_gap deve ser maior ou igual a zero.")
        if self.top_k_union < 1:
            raise ValueError("top_k_union deve ser maior ou igual a 1.")
        if not 0.0 < self.max_auto_aoi_area_ratio <= 1.0:
            raise ValueError("max_auto_aoi_area_ratio deve estar no intervalo (0, 1].")

    def to_json(self) -> dict[str, object]:
        return {
            "mode": self.mode,
            "buffer_percent": self.buffer_percent,
            "min_buffer_m": self.min_buffer_m,
            "max_buffer_m": self.max_buffer_m,
            "min_score_visual": self.min_score_visual,
            "min_score_total": self.min_score_total,
            "min_rank_gap": self.min_rank_gap,
            "top_k_union": self.top_k_union,
            "max_auto_aoi_area_ratio": self.max_auto_aoi_area_ratio,
            "clamp_to_original_aoi": self.clamp_to_original_aoi,
            "prefer_consensus_candidate": self.prefer_consensus_candidate,
            "fallback_to_original_aoi": self.fallback_to_original_aoi,
        }


@dataclass(frozen=True, slots=True)
class AutoAoiDecision:
    image_id: str
    asset_uri: str
    filename: str | None
    selected: bool
    strategy: AutoAoiStrategy
    confidence: AutoAoiConfidence
    bounds: Bounds
    source_candidate_id: str | None
    source_patch_id: str | None
    source_rank: int | None
    score_total: float | None
    score_visual: float | None
    score_geom: float | None
    rank_gap: float | None
    cluster_id: str | None
    cluster_supported: bool
    was_outlier: bool
    reason: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return {
            "image_id": self.image_id,
            "asset_uri": self.asset_uri,
            "filename": self.filename,
            "selected": self.selected,
            "strategy": self.strategy,
            "confidence": self.confidence,
            "bounds": _bounds_to_json(self.bounds),
            "source_candidate_id": self.source_candidate_id,
            "source_patch_id": self.source_patch_id,
            "source_rank": self.source_rank,
            "score_total": self.score_total,
            "score_visual": self.score_visual,
            "score_geom": self.score_geom,
            "rank_gap": self.rank_gap,
            "cluster_id": self.cluster_id,
            "cluster_supported": self.cluster_supported,
            "was_outlier": self.was_outlier,
            "reason": self.reason,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True, slots=True)
class AutoAoiSummary:
    image_count: int
    auto_aoi_count: int
    consensus_candidate_count: int
    topk_union_count: int
    fallback_original_count: int
    fallback_count: int
    high_confidence_count: int
    medium_confidence_count: int
    low_confidence_count: int
    consensus_cluster_count: int
    images_with_consensus_cluster_count: int
    multiple_consensus_clusters: bool
    consensus_cluster_ids: tuple[str, ...]
    strategy_counts: dict[str, int]

    def to_json(self) -> dict[str, object]:
        return {
            "image_count": self.image_count,
            "auto_aoi_count": self.auto_aoi_count,
            "consensus_candidate_count": self.consensus_candidate_count,
            "topk_union_count": self.topk_union_count,
            "fallback_original_count": self.fallback_original_count,
            "fallback_count": self.fallback_count,
            "high_confidence_count": self.high_confidence_count,
            "medium_confidence_count": self.medium_confidence_count,
            "low_confidence_count": self.low_confidence_count,
            "consensus_cluster_count": self.consensus_cluster_count,
            "images_with_consensus_cluster_count": self.images_with_consensus_cluster_count,
            "multiple_consensus_clusters": self.multiple_consensus_clusters,
            "consensus_cluster_ids": list(self.consensus_cluster_ids),
            "strategy_counts": dict(self.strategy_counts),
        }


@dataclass(frozen=True, slots=True)
class AutoAoiResult:
    policy: AutoAoiPolicy
    original_aoi: Bounds
    decisions: tuple[AutoAoiDecision, ...]
    summary: AutoAoiSummary

    def to_json(self) -> dict[str, Any]:
        return {
            "policy": self.policy.to_json(),
            "original_aoi": _bounds_to_json(self.original_aoi),
            "summary": self.summary.to_json(),
            "decisions": [decision.to_json() for decision in self.decisions],
        }


def _bounds_to_json(bounds: Bounds) -> dict[str, object]:
    return {
        "minx": bounds.minx,
        "miny": bounds.miny,
        "maxx": bounds.maxx,
        "maxy": bounds.maxy,
        "crs": bounds.crs,
    }
