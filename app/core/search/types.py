from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from app.domain.geometry import Bounds


class ReferenceIndexStatus(StrEnum):
    BUILDING = "building"
    READY = "ready"
    CANCELED = "canceled"


class SearchStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"


@dataclass(frozen=True, slots=True)
class ReferencePatch:
    patch_id: str
    bounds: Bounds
    image_uri: str | None = None
    descriptor_uri: str | None = None
    embedding_uri: str | None = None
    feature_count: int = 0
    quality_score: float = 0.0
    source_id: str = "unknown"
    zoom: int = 0

    def to_json(self) -> dict[str, object]:
        return {
            "patch_id": self.patch_id,
            "bbox": [self.bounds.minx, self.bounds.miny, self.bounds.maxx, self.bounds.maxy],
            "crs": self.bounds.crs,
            "image_uri": self.image_uri,
            "descriptor_uri": self.descriptor_uri,
            "embedding_uri": self.embedding_uri,
            "feature_count": self.feature_count,
            "quality_score": self.quality_score,
            "source_id": self.source_id,
            "zoom": self.zoom,
        }


@dataclass(frozen=True, slots=True)
class ReferenceIndex:
    index_id: str
    version: str
    source_id: str
    crs: str
    storage_dir: Path
    status: ReferenceIndexStatus
    patches: tuple[ReferencePatch, ...]
    descriptor_dimension: int
    created_by_job_id: str | None = None
    terms_metadata: dict[str, str] = field(default_factory=dict)
    cache_hits: int = 0
    cache_misses: int = 0
    index_kind: str = "demo"
    real_reference_index: bool = False

    @property
    def is_ready(self) -> bool:
        return self.status == ReferenceIndexStatus.READY

    def to_json(self) -> dict[str, object]:
        return {
            "index_id": self.index_id,
            "version": self.version,
            "source_id": self.source_id,
            "crs": self.crs,
            "storage_dir": str(self.storage_dir),
            "status": self.status.value,
            "patch_count": len(self.patches),
            "descriptor_dimension": self.descriptor_dimension,
            "created_by_job_id": self.created_by_job_id,
            "terms_metadata": dict(self.terms_metadata),
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "index_kind": self.index_kind,
            "real_reference_index": self.real_reference_index,
            "patches": [patch.to_json() for patch in self.patches],
        }


@dataclass(frozen=True, slots=True)
class ReferenceIndexSummary:
    index_id: str
    status: ReferenceIndexStatus
    patch_count: int
    descriptor_dimension: int
    storage_dir: Path
    cache_hits: int = 0
    cache_misses: int = 0
    index_kind: str = "demo"
    real_reference_index: bool = False

    def to_json(self) -> dict[str, object]:
        return {
            "index_id": self.index_id,
            "status": self.status.value,
            "patch_count": self.patch_count,
            "descriptor_dimension": self.descriptor_dimension,
            "storage_dir": str(self.storage_dir),
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "index_kind": self.index_kind,
            "real_reference_index": self.real_reference_index,
        }


@dataclass(frozen=True, slots=True)
class CandidateRegion:
    candidate_id: str
    patch_id: str
    rank: int
    bounds: Bounds
    score_total: float
    score_visual: float
    score_geom: float
    inliers: int
    rmse: float
    method: str
    zoom: int
    source_id: str
    status: str
    warning: str | None = None

    def to_json(self) -> dict[str, object]:
        return {
            "candidate_id": self.candidate_id,
            "patch_id": self.patch_id,
            "rank": self.rank,
            "bbox": [self.bounds.minx, self.bounds.miny, self.bounds.maxx, self.bounds.maxy],
            "crs": self.bounds.crs,
            "score_total": self.score_total,
            "score_visual": self.score_visual,
            "score_geom": self.score_geom,
            "inliers": self.inliers,
            "rmse": self.rmse,
            "method": self.method,
            "zoom": self.zoom,
            "source_id": self.source_id,
            "status": self.status,
            "warning": self.warning,
        }


@dataclass(frozen=True, slots=True)
class LocationSearchConfig:
    max_candidates: int = 10
    allow_brazil_without_prepared_index: bool = False
    min_visual_score: float = 0.0
    cache_descriptors: bool = True


@dataclass(frozen=True, slots=True)
class LocationSearchResult:
    status: SearchStatus
    index_id: str
    query_id: str
    candidates: tuple[CandidateRegion, ...]
    cost_estimate: str
    used_precomputed_index: bool
    rendered_whole_brazil: bool
    cache_hits: int
    cache_misses: int
    reason: str | None = None

    def to_json(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "index_id": self.index_id,
            "query_id": self.query_id,
            "candidates": [candidate.to_json() for candidate in self.candidates],
            "cost_estimate": self.cost_estimate,
            "used_precomputed_index": self.used_precomputed_index,
            "rendered_whole_brazil": self.rendered_whole_brazil,
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "reason": self.reason,
        }
