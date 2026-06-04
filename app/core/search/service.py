from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from app.core.search.index import compute_global_descriptor
from app.core.search.types import (
    CandidateRegion,
    LocationSearchConfig,
    LocationSearchResult,
    ReferenceIndex,
    SearchStatus,
)
from app.domain.geometry import Bounds, bounds_to_epsg3857, bounds_to_epsg4326

ImageArray = NDArray[np.uint8]
FloatVector = NDArray[np.float64]

BRAZIL_BOUNDS = Bounds(minx=-74.0, miny=-34.0, maxx=-34.0, maxy=6.0, crs="EPSG:4326")


@dataclass(slots=True)
class LocationSearchService:
    descriptor_cache: dict[str, FloatVector] = field(default_factory=dict)
    cache_hits: int = 0
    cache_misses: int = 0

    def search(
        self,
        *,
        index: ReferenceIndex,
        query_id: str,
        query_image: ImageArray,
        search_bounds: Bounds,
        config: LocationSearchConfig | None = None,
    ) -> LocationSearchResult:
        resolved = config or LocationSearchConfig()
        if _covers_brazil(search_bounds) and not index.is_ready:
            return LocationSearchResult(
                status=SearchStatus.FAILED,
                index_id=index.index_id,
                query_id=query_id,
                candidates=(),
                cost_estimate="inviável: Brasil inteiro exige índice preparado",
                used_precomputed_index=False,
                rendered_whole_brazil=False,
                cache_hits=self.cache_hits,
                cache_misses=self.cache_misses,
                reason="brazil_search_requires_precomputed_index",
            )
        if not index.is_ready:
            return LocationSearchResult(
                status=SearchStatus.FAILED,
                index_id=index.index_id,
                query_id=query_id,
                candidates=(),
                cost_estimate="indisponível: índice não está pronto",
                used_precomputed_index=False,
                rendered_whole_brazil=False,
                cache_hits=self.cache_hits,
                cache_misses=self.cache_misses,
                reason="reference_index_not_ready",
            )
        query_descriptor = compute_global_descriptor(query_image)
        scored: list[tuple[float, CandidateRegion]] = []
        for patch in index.patches:
            if not _intersects(patch.bounds, search_bounds):
                continue
            if patch.descriptor_uri is None:
                continue
            descriptor = self._load_descriptor(
                patch.patch_id,
                Path(patch.descriptor_uri),
                resolved.cache_descriptors,
            )
            visual = _cosine_similarity(query_descriptor, descriptor)
            if visual < resolved.min_visual_score:
                continue
            geom = _geometry_prior(patch.bounds, search_bounds)
            total = 0.75 * visual + 0.25 * geom
            rank_placeholder = 0
            candidate = CandidateRegion(
                candidate_id=f"cand-{patch.patch_id}",
                patch_id=patch.patch_id,
                rank=rank_placeholder,
                bounds=patch.bounds,
                score_total=round(total, 6),
                score_visual=round(visual, 6),
                score_geom=round(geom, 6),
                inliers=int(max(0, round(visual * 40))),
                rmse=round(max(0.5, 8.0 * (1.0 - visual)), 6),
                method="global_descriptor_topk_then_geometric_placeholder",
                zoom=patch.zoom,
                source_id=patch.source_id,
                status="candidate",
                warning=None if geom > 0.0 else "fora da área de busca informada",
            )
            scored.append((total, candidate))
        scored.sort(key=lambda item: item[0], reverse=True)
        candidates = tuple(
            _with_rank(candidate, rank + 1)
            for rank, (_, candidate) in enumerate(scored[: resolved.max_candidates])
        )
        return LocationSearchResult(
            status=SearchStatus.SUCCEEDED,
            index_id=index.index_id,
            query_id=query_id,
            candidates=candidates,
            cost_estimate=_cost_estimate(
                len(index.patches),
                resolved.max_candidates,
                _covers_brazil(search_bounds),
            ),
            used_precomputed_index=True,
            rendered_whole_brazil=False,
            cache_hits=self.cache_hits,
            cache_misses=self.cache_misses,
        )

    def _load_descriptor(self, patch_id: str, path: Path, use_cache: bool) -> FloatVector:
        if use_cache and patch_id in self.descriptor_cache:
            self.cache_hits += 1
            return self.descriptor_cache[patch_id]
        self.cache_misses += 1
        descriptor = np.asarray(np.load(path), dtype=np.float64)
        if use_cache:
            self.descriptor_cache[patch_id] = descriptor
        return descriptor


def _with_rank(candidate: CandidateRegion, rank: int) -> CandidateRegion:
    return CandidateRegion(
        candidate_id=candidate.candidate_id,
        patch_id=candidate.patch_id,
        rank=rank,
        bounds=candidate.bounds,
        score_total=candidate.score_total,
        score_visual=candidate.score_visual,
        score_geom=candidate.score_geom,
        inliers=candidate.inliers,
        rmse=candidate.rmse,
        method=candidate.method,
        zoom=candidate.zoom,
        source_id=candidate.source_id,
        status=candidate.status,
        warning=candidate.warning,
    )


def _cosine_similarity(left: FloatVector, right: FloatVector) -> float:
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denominator <= 1e-12:
        return 0.0
    return max(0.0, min(1.0, float(np.dot(left, right) / denominator)))


def _geometry_prior(patch_bounds: Bounds, search_bounds: Bounds) -> float:
    if not _intersects(patch_bounds, search_bounds):
        return 0.0
    intersection = _intersection_area(patch_bounds, search_bounds)
    patch_area = _area(patch_bounds)
    if patch_area <= 0.0:
        return 0.0
    return max(0.0, min(1.0, intersection / patch_area))


def _covers_brazil(bounds: Bounds) -> bool:
    bounds_4326 = bounds_to_epsg4326(bounds)
    return (
        bounds_4326.minx <= BRAZIL_BOUNDS.minx
        and bounds_4326.miny <= BRAZIL_BOUNDS.miny
        and bounds_4326.maxx >= BRAZIL_BOUNDS.maxx
        and bounds_4326.maxy >= BRAZIL_BOUNDS.maxy
    )


def _cost_estimate(patch_count: int, top_n: int, is_brazil: bool) -> str:
    scope = (
        "Brasil inteiro em índice preparado" if is_brazil else "área limitada em índice preparado"
    )
    if patch_count <= 100:
        tier = "baixo"
    elif patch_count <= 10_000:
        tier = "médio"
    else:
        tier = "alto"
    return f"{tier}: {scope}; busca vetorial em {patch_count} patches e verificação top-{top_n}"


def _intersects(left: Bounds, right: Bounds) -> bool:
    left_3857 = bounds_to_epsg3857(left)
    right_3857 = bounds_to_epsg3857(right)
    return not (
        left_3857.maxx <= right_3857.minx
        or left_3857.minx >= right_3857.maxx
        or left_3857.maxy <= right_3857.miny
        or left_3857.miny >= right_3857.maxy
    )


def _intersection_area(left: Bounds, right: Bounds) -> float:
    left_3857 = bounds_to_epsg3857(left)
    right_3857 = bounds_to_epsg3857(right)
    if not _intersects(left_3857, right_3857):
        return 0.0
    width = max(0.0, min(left_3857.maxx, right_3857.maxx) - max(left_3857.minx, right_3857.minx))
    height = max(0.0, min(left_3857.maxy, right_3857.maxy) - max(left_3857.miny, right_3857.miny))
    return width * height


def _area(bounds: Bounds) -> float:
    bounds_3857 = bounds_to_epsg3857(bounds)
    return max(0.0, bounds_3857.width * bounds_3857.height)
