from __future__ import annotations

from app.core.auto_aoi.types import AutoAoiMode, AutoAoiPolicy


def default_auto_aoi_policy(mode: AutoAoiMode = "balanced") -> AutoAoiPolicy:
    if mode == "conservative":
        return AutoAoiPolicy(
            mode="conservative",
            buffer_percent=0.15,
            min_buffer_m=300.0,
            max_buffer_m=3000.0,
            min_score_visual=0.85,
            min_score_total=0.82,
            min_rank_gap=0.05,
            top_k_union=3,
            max_auto_aoi_area_ratio=0.40,
            clamp_to_original_aoi=True,
            prefer_consensus_candidate=True,
            fallback_to_original_aoi=True,
        )
    if mode == "aggressive":
        return AutoAoiPolicy(
            mode="aggressive",
            buffer_percent=0.15,
            min_buffer_m=300.0,
            max_buffer_m=3000.0,
            min_score_visual=0.72,
            min_score_total=0.70,
            min_rank_gap=0.01,
            top_k_union=3,
            max_auto_aoi_area_ratio=0.75,
            clamp_to_original_aoi=True,
            prefer_consensus_candidate=True,
            fallback_to_original_aoi=True,
        )
    return AutoAoiPolicy(
        mode="balanced",
        buffer_percent=0.15,
        min_buffer_m=300.0,
        max_buffer_m=3000.0,
        min_score_visual=0.80,
        min_score_total=0.78,
        min_rank_gap=0.03,
        top_k_union=3,
        max_auto_aoi_area_ratio=0.60,
        clamp_to_original_aoi=True,
        prefer_consensus_candidate=True,
        fallback_to_original_aoi=True,
    )


def consensus_score_tolerance(policy: AutoAoiPolicy) -> float:
    if policy.mode == "conservative":
        return 0.0
    if policy.mode == "aggressive":
        return 0.05
    return 0.03
