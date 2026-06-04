from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, cast

from app.core.auto_aoi.geometry import (
    bounds_area_m2,
    bounds_intersects,
    bounds_union,
    finalize_operational_bounds,
    reproject_bounds,
)
from app.core.auto_aoi.policy import consensus_score_tolerance, default_auto_aoi_policy
from app.core.auto_aoi.types import (
    AutoAoiConfidence,
    AutoAoiDecision,
    AutoAoiPolicy,
    AutoAoiResult,
    AutoAoiStrategy,
    AutoAoiSummary,
)
from app.domain.geometry import Bounds, bounds_to_epsg3857


class CandidateLike(Protocol):
    candidate_id: str
    patch_id: str
    rank: int
    bounds: Bounds
    score_total: float
    score_visual: float
    score_geom: float


class ImageCandidatesLike(Protocol):
    image_id: str
    candidates: Sequence[CandidateLike]
    original_filename: str | None


class ConsensusClusterLike(Protocol):
    cluster_id: str
    supporting_images: Sequence[str]
    bbox: Bounds


class BatchLocationSearchLike(Protocol):
    images: Sequence[ImageCandidatesLike]
    clusters: Sequence[ConsensusClusterLike]
    outliers: Sequence[Mapping[str, object]]


def derive_auto_aoi_decisions(
    *,
    batch_result: object,
    original_aoi: Bounds,
    policy: AutoAoiPolicy | None = None,
) -> AutoAoiResult:
    resolved_policy = policy or default_auto_aoi_policy("balanced")
    batch = cast(BatchLocationSearchLike, batch_result)
    outlier_keys = _outlier_keys(batch.outliers)
    decisions = tuple(
        _decide_for_image(
            image=image,
            clusters=batch.clusters,
            outlier_keys=outlier_keys,
            original_aoi=original_aoi,
            policy=resolved_policy,
        )
        for image in batch.images
    )
    return AutoAoiResult(
        policy=resolved_policy,
        original_aoi=original_aoi,
        decisions=decisions,
        summary=_summarize(decisions),
    )


def _decide_for_image(
    *,
    image: ImageCandidatesLike,
    clusters: Sequence[ConsensusClusterLike],
    outlier_keys: set[tuple[str, int | None, str | None]],
    original_aoi: Bounds,
    policy: AutoAoiPolicy,
) -> AutoAoiDecision:
    candidates = tuple(sorted(image.candidates, key=lambda candidate: candidate.rank))
    if not candidates:
        return _fallback_decision(
            image=image,
            original_aoi=original_aoi,
            policy=policy,
            strategy="original_aoi_fallback",
            reason="imagem_sem_candidatos; usando AOI original",
            rank_gap=None,
        )

    ranked = tuple(
        _CandidateState(
            candidate=candidate,
            cluster_id=_candidate_cluster_id(image.image_id, candidate, clusters),
            was_outlier=_is_outlier(image.image_id, candidate, outlier_keys),
        )
        for candidate in candidates
    )
    rank1 = ranked[0]
    rank_gap = _rank_gap(candidates)

    if _is_rank1_strong(rank1, rank_gap, policy):
        confidence: AutoAoiConfidence = "high" if rank1.cluster_id is not None else "medium"
        return _candidate_decision(
            image=image,
            state=rank1,
            ranked=ranked,
            original_aoi=original_aoi,
            policy=policy,
            strategy="rank1_strong",
            confidence=confidence,
            rank_gap=rank_gap,
            reason="rank1 forte, não outlier e com gap suficiente",
        )

    if policy.prefer_consensus_candidate:
        consensus_state = _best_consensus_candidate(ranked, policy)
        if consensus_state is not None:
            confidence = _consensus_confidence(consensus_state, rank_gap, policy)
            return _candidate_decision(
                image=image,
                state=consensus_state,
                ranked=ranked,
                original_aoi=original_aoi,
                policy=policy,
                strategy="consensus_candidate",
                confidence=confidence,
                rank_gap=rank_gap,
                reason="melhor candidato da imagem dentro do seu cluster de consenso",
            )

    if _topk_is_allowed(ranked, rank_gap, policy):
        return _topk_decision(
            image=image,
            ranked=ranked,
            original_aoi=original_aoi,
            policy=policy,
            rank_gap=rank_gap,
        )

    return _fallback_decision(
        image=image,
        original_aoi=original_aoi,
        policy=policy,
        strategy="rejected_low_score",
        reason="candidatos abaixo dos limiares ou sem suporte operacional suficiente",
        rank_gap=rank_gap,
        rank1=rank1.candidate,
        cluster_id=rank1.cluster_id,
        was_outlier=rank1.was_outlier,
    )


def _is_rank1_strong(
    state: _CandidateState,
    rank_gap: float | None,
    policy: AutoAoiPolicy,
) -> bool:
    if state.was_outlier:
        return False
    candidate = state.candidate
    return (
        candidate.score_visual >= policy.min_score_visual
        and candidate.score_total >= policy.min_score_total
        and _gap_ok(rank_gap, policy)
    )


def _gap_ok(rank_gap: float | None, policy: AutoAoiPolicy) -> bool:
    return rank_gap is None or rank_gap >= policy.min_rank_gap


def _best_consensus_candidate(
    ranked: Sequence[_CandidateState],
    policy: AutoAoiPolicy,
) -> _CandidateState | None:
    tolerance = consensus_score_tolerance(policy)
    eligible = [
        state
        for state in ranked[: policy.top_k_union]
        if not state.was_outlier
        and state.cluster_id is not None
        and state.candidate.score_visual >= max(0.0, policy.min_score_visual - tolerance)
        and state.candidate.score_total >= max(0.0, policy.min_score_total - tolerance)
    ]
    if not eligible:
        return None
    return max(eligible, key=lambda state: (state.candidate.score_total, -state.candidate.rank))


def _consensus_confidence(
    state: _CandidateState,
    rank_gap: float | None,
    policy: AutoAoiPolicy,
) -> AutoAoiConfidence:
    candidate = state.candidate
    if (
        candidate.score_visual >= policy.min_score_visual
        and candidate.score_total >= policy.min_score_total
        and _gap_ok(rank_gap, policy)
    ):
        return "high"
    return "medium"


def _topk_is_allowed(
    ranked: Sequence[_CandidateState],
    rank_gap: float | None,
    policy: AutoAoiPolicy,
) -> bool:
    if len(ranked) < 2 or policy.top_k_union < 2:
        return False
    rank1 = ranked[0]
    tolerance = consensus_score_tolerance(policy)
    score_ok = (
        rank1.candidate.score_visual >= max(0.0, policy.min_score_visual - tolerance)
        and rank1.candidate.score_total >= max(0.0, policy.min_score_total - tolerance)
    )
    if not score_ok:
        return False
    return rank_gap is None or rank_gap < policy.min_rank_gap or rank1.was_outlier


def _candidate_decision(
    *,
    image: ImageCandidatesLike,
    state: _CandidateState,
    ranked: Sequence[_CandidateState],
    original_aoi: Bounds,
    policy: AutoAoiPolicy,
    strategy: AutoAoiStrategy,
    confidence: AutoAoiConfidence,
    rank_gap: float | None,
    reason: str,
) -> AutoAoiDecision:
    candidate = state.candidate
    finalized = _finalize_and_validate(candidate.bounds, original_aoi, policy)
    if finalized is None:
        return _fallback_decision(
            image=image,
            original_aoi=original_aoi,
            policy=policy,
            strategy="rejected_empty_geometry",
            reason="AOI derivada vazia ou sem interseção com a AOI original",
            rank_gap=rank_gap,
            rank1=candidate,
            cluster_id=state.cluster_id,
            was_outlier=state.was_outlier,
        )
    final_bounds, area_ratio = finalized
    if area_ratio > policy.max_auto_aoi_area_ratio:
        return _fallback_decision(
            image=image,
            original_aoi=original_aoi,
            policy=policy,
            strategy="rejected_large_union",
            reason="AOI derivada excede razão máxima em relação à AOI original",
            rank_gap=rank_gap,
            rank1=candidate,
            cluster_id=state.cluster_id,
            was_outlier=state.was_outlier,
            metadata={"area_ratio": area_ratio},
        )
    return AutoAoiDecision(
        image_id=image.image_id,
        asset_uri=image.image_id,
        filename=image.original_filename,
        selected=True,
        strategy=strategy,
        confidence=confidence,
        bounds=reproject_bounds(final_bounds, original_aoi.crs),
        source_candidate_id=candidate.candidate_id,
        source_patch_id=candidate.patch_id,
        source_rank=candidate.rank,
        score_total=candidate.score_total,
        score_visual=candidate.score_visual,
        score_geom=candidate.score_geom,
        rank_gap=rank_gap,
        cluster_id=state.cluster_id,
        cluster_supported=state.cluster_id is not None,
        was_outlier=state.was_outlier,
        reason=reason,
        metadata=_metadata_with_topk_bounds(
            ranked=ranked,
            original_aoi=original_aoi,
            policy=policy,
            base={"area_ratio": area_ratio, **_scope_metadata(state.cluster_id)},
        ),
    )


def _topk_decision(
    *,
    image: ImageCandidatesLike,
    ranked: Sequence[_CandidateState],
    original_aoi: Bounds,
    policy: AutoAoiPolicy,
    rank_gap: float | None,
) -> AutoAoiDecision:
    selected_states = tuple(ranked[: policy.top_k_union])
    union = bounds_union(tuple(state.candidate.bounds for state in selected_states))
    if union is None:
        return _fallback_decision(
            image=image,
            original_aoi=original_aoi,
            policy=policy,
            strategy="rejected_empty_geometry",
            reason="união top-k vazia",
            rank_gap=rank_gap,
            rank1=ranked[0].candidate,
            cluster_id=ranked[0].cluster_id,
            was_outlier=ranked[0].was_outlier,
        )
    finalized = _finalize_and_validate(union, original_aoi, policy)
    if finalized is None:
        return _fallback_decision(
            image=image,
            original_aoi=original_aoi,
            policy=policy,
            strategy="rejected_empty_geometry",
            reason="união top-k sem interseção válida com a AOI original",
            rank_gap=rank_gap,
            rank1=ranked[0].candidate,
            cluster_id=ranked[0].cluster_id,
            was_outlier=ranked[0].was_outlier,
        )
    final_bounds, area_ratio = finalized
    if area_ratio > policy.max_auto_aoi_area_ratio:
        return _fallback_decision(
            image=image,
            original_aoi=original_aoi,
            policy=policy,
            strategy="rejected_large_union",
            reason="união top-k excede razão máxima em relação à AOI original",
            rank_gap=rank_gap,
            rank1=ranked[0].candidate,
            cluster_id=ranked[0].cluster_id,
            was_outlier=ranked[0].was_outlier,
            metadata={"area_ratio": area_ratio},
        )

    rank1 = ranked[0].candidate
    common_cluster_id = _common_cluster_id(selected_states)
    return AutoAoiDecision(
        image_id=image.image_id,
        asset_uri=image.image_id,
        filename=image.original_filename,
        selected=True,
        strategy="topk_union",
        confidence="medium" if not ranked[0].was_outlier else "low",
        bounds=reproject_bounds(final_bounds, original_aoi.crs),
        source_candidate_id=None,
        source_patch_id=None,
        source_rank=None,
        score_total=rank1.score_total,
        score_visual=rank1.score_visual,
        score_geom=rank1.score_geom,
        rank_gap=rank_gap,
        cluster_id=common_cluster_id,
        cluster_supported=common_cluster_id is not None,
        was_outlier=any(state.was_outlier for state in selected_states),
        reason="rank1 ambíguo; usando união top-k com buffer",
        metadata=_metadata_with_topk_bounds(
            ranked=ranked,
            original_aoi=original_aoi,
            policy=policy,
            base={
                "area_ratio": area_ratio,
                "top_k": len(selected_states),
                "source_candidate_ids": [
                    state.candidate.candidate_id for state in selected_states
                ],
                "source_patch_ids": [state.candidate.patch_id for state in selected_states],
                "source_ranks": [state.candidate.rank for state in selected_states],
                **_scope_metadata(common_cluster_id),
            },
        ),
    )


def _scope_metadata(cluster_id: str | None) -> dict[str, object]:
    return {
        "aoi_scope": "per_image",
        "consensus_scope": "per_image_cluster" if cluster_id else "per_image_candidate",
        "uses_global_first_image_consensus": False,
    }


def _metadata_with_topk_bounds(
    *,
    ranked: Sequence[_CandidateState],
    original_aoi: Bounds,
    policy: AutoAoiPolicy,
    base: Mapping[str, object],
) -> dict[str, object]:
    metadata = dict(base)
    for top_k in (3, 5, policy.top_k_union):
        if top_k < 2:
            continue
        bounds = _topk_operational_bounds(
            ranked=ranked,
            original_aoi=original_aoi,
            policy=policy,
            top_k=top_k,
        )
        if bounds is None:
            continue
        key = f"top{top_k}_bounds"
        metadata[key] = _bounds_payload(bounds)
        if top_k == policy.top_k_union:
            metadata["topk_bounds"] = _bounds_payload(bounds)
    return metadata


def _topk_operational_bounds(
    *,
    ranked: Sequence[_CandidateState],
    original_aoi: Bounds,
    policy: AutoAoiPolicy,
    top_k: int,
) -> Bounds | None:
    if len(ranked) < 2:
        return None
    selected_states = tuple(ranked[:top_k])
    union = bounds_union(tuple(state.candidate.bounds for state in selected_states))
    if union is None:
        return None
    finalized = _finalize_and_validate(union, original_aoi, policy)
    if finalized is None:
        return None
    final_bounds, area_ratio = finalized
    if area_ratio > policy.max_auto_aoi_area_ratio:
        return None
    return reproject_bounds(final_bounds, original_aoi.crs)


def _bounds_payload(bounds: Bounds) -> dict[str, object]:
    return {
        "minx": bounds.minx,
        "miny": bounds.miny,
        "maxx": bounds.maxx,
        "maxy": bounds.maxy,
        "crs": bounds.crs,
    }


def _fallback_decision(
    *,
    image: ImageCandidatesLike,
    original_aoi: Bounds,
    policy: AutoAoiPolicy,
    strategy: AutoAoiStrategy,
    reason: str,
    rank_gap: float | None,
    rank1: CandidateLike | None = None,
    cluster_id: str | None = None,
    was_outlier: bool = False,
    metadata: Mapping[str, object] | None = None,
) -> AutoAoiDecision:
    return AutoAoiDecision(
        image_id=image.image_id,
        asset_uri=image.image_id,
        filename=image.original_filename,
        selected=policy.fallback_to_original_aoi,
        strategy=strategy,
        confidence="fallback",
        bounds=original_aoi,
        source_candidate_id=rank1.candidate_id if rank1 is not None else None,
        source_patch_id=rank1.patch_id if rank1 is not None else None,
        source_rank=rank1.rank if rank1 is not None else None,
        score_total=rank1.score_total if rank1 is not None else None,
        score_visual=rank1.score_visual if rank1 is not None else None,
        score_geom=rank1.score_geom if rank1 is not None else None,
        rank_gap=rank_gap,
        cluster_id=cluster_id,
        cluster_supported=cluster_id is not None,
        was_outlier=was_outlier,
        reason=reason,
        metadata={**_scope_metadata(cluster_id), **dict(metadata or {})},
    )


def _finalize_and_validate(
    base_bounds: Bounds,
    original_aoi: Bounds,
    policy: AutoAoiPolicy,
) -> tuple[Bounds, float] | None:
    final_bounds = finalize_operational_bounds(
        base_bounds,
        original_aoi=original_aoi,
        buffer_percent=policy.buffer_percent,
        min_buffer_m=policy.min_buffer_m,
        max_buffer_m=policy.max_buffer_m,
        clamp_to_original_aoi=policy.clamp_to_original_aoi,
    )
    if final_bounds is None:
        return None
    original_area = bounds_area_m2(original_aoi)
    final_area = bounds_area_m2(final_bounds)
    if original_area <= 0.0 or final_area <= 0.0:
        return None
    return final_bounds, round(final_area / original_area, 6)


def _candidate_cluster_id(
    image_id: str,
    candidate: CandidateLike,
    clusters: Sequence[ConsensusClusterLike],
) -> str | None:
    candidate_bounds = bounds_to_epsg3857(candidate.bounds)
    center_x = (candidate_bounds.minx + candidate_bounds.maxx) / 2.0
    center_y = (candidate_bounds.miny + candidate_bounds.maxy) / 2.0
    for cluster in clusters:
        if image_id not in cluster.supporting_images:
            continue
        cluster_bounds = bounds_to_epsg3857(cluster.bbox)
        center_inside = (
            cluster_bounds.minx <= center_x <= cluster_bounds.maxx
            and cluster_bounds.miny <= center_y <= cluster_bounds.maxy
        )
        if center_inside or bounds_intersects(candidate.bounds, cluster.bbox):
            return cluster.cluster_id
    return None


def _outlier_keys(
    outliers: Sequence[Mapping[str, object]],
) -> set[tuple[str, int | None, str | None]]:
    keys: set[tuple[str, int | None, str | None]] = set()
    for outlier in outliers:
        image_id = str(outlier.get("image_id") or "")
        if not image_id:
            continue
        candidate_rank = _optional_int(outlier.get("candidate_rank"))
        patch_id = _optional_str_raw(outlier.get("patch_id"))
        keys.add((image_id, candidate_rank, patch_id))
    return keys


def _is_outlier(
    image_id: str,
    candidate: CandidateLike,
    outlier_keys: set[tuple[str, int | None, str | None]],
) -> bool:
    exact_key = (image_id, candidate.rank, candidate.patch_id)
    rank_only_key = (image_id, candidate.rank, None)
    patch_only_key = (image_id, None, candidate.patch_id)
    return (
        exact_key in outlier_keys
        or rank_only_key in outlier_keys
        or patch_only_key in outlier_keys
    )


def _rank_gap(candidates: Sequence[CandidateLike]) -> float | None:
    if len(candidates) < 2:
        return None
    return round(candidates[0].score_total - candidates[1].score_total, 6)


def _common_cluster_id(states: Sequence[_CandidateState]) -> str | None:
    cluster_ids = {state.cluster_id for state in states if state.cluster_id is not None}
    if len(cluster_ids) != 1:
        return None
    return next(iter(cluster_ids))


def _summarize(decisions: Sequence[AutoAoiDecision]) -> AutoAoiSummary:
    strategy_counts: dict[str, int] = {}
    for decision in decisions:
        strategy_counts[decision.strategy] = strategy_counts.get(decision.strategy, 0) + 1
    fallback_strategies = {
        "original_aoi_fallback",
        "rejected_empty_geometry",
        "rejected_low_score",
        "rejected_large_union",
    }
    fallback_count = sum(1 for decision in decisions if decision.strategy in fallback_strategies)
    cluster_ids = {
        decision.cluster_id for decision in decisions if decision.cluster_id is not None
    }
    consensus_cluster_ids = tuple(sorted(cluster_ids))
    return AutoAoiSummary(
        image_count=len(decisions),
        auto_aoi_count=sum(
            1 for decision in decisions if decision.strategy not in fallback_strategies
        ),
        consensus_candidate_count=strategy_counts.get("consensus_candidate", 0),
        topk_union_count=strategy_counts.get("topk_union", 0),
        fallback_original_count=fallback_count,
        fallback_count=fallback_count,
        high_confidence_count=sum(1 for decision in decisions if decision.confidence == "high"),
        medium_confidence_count=sum(1 for decision in decisions if decision.confidence == "medium"),
        low_confidence_count=sum(1 for decision in decisions if decision.confidence == "low"),
        consensus_cluster_count=len(consensus_cluster_ids),
        images_with_consensus_cluster_count=sum(
            1 for decision in decisions if decision.cluster_id is not None
        ),
        multiple_consensus_clusters=len(consensus_cluster_ids) > 1,
        consensus_cluster_ids=consensus_cluster_ids,
        strategy_counts=strategy_counts,
    )


def _optional_int(value: object) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _optional_str_raw(value: object) -> str | None:
    if value is None:
        return None
    parsed = str(value)
    return parsed or None


@dataclass(frozen=True, slots=True)
class _CandidateState:
    candidate: CandidateLike
    cluster_id: str | None
    was_outlier: bool
