from __future__ import annotations

from app.core.auto_aoi.exports import (
    auto_aoi_attempt_feature_count,
    auto_aoi_final_geojson_feature_count,
    build_auto_aoi_final_geojson,
    build_auto_aoi_final_report,
    write_auto_aoi_attempts_gpkg,
    write_auto_aoi_final_gpkg,
    write_auto_aoi_preview_geojson,
    write_auto_aoi_preview_gpkg,
)
from app.core.auto_aoi.policy import consensus_score_tolerance, default_auto_aoi_policy
from app.core.auto_aoi.service import derive_auto_aoi_decisions
from app.core.auto_aoi.types import (
    AutoAoiConfidence,
    AutoAoiDecision,
    AutoAoiMode,
    AutoAoiPolicy,
    AutoAoiResult,
    AutoAoiStrategy,
    AutoAoiSummary,
)

__all__ = [
    "AutoAoiConfidence",
    "AutoAoiDecision",
    "AutoAoiMode",
    "AutoAoiPolicy",
    "AutoAoiResult",
    "AutoAoiStrategy",
    "AutoAoiSummary",
    "auto_aoi_attempt_feature_count",
    "auto_aoi_final_geojson_feature_count",
    "build_auto_aoi_final_geojson",
    "build_auto_aoi_final_report",
    "consensus_score_tolerance",
    "default_auto_aoi_policy",
    "derive_auto_aoi_decisions",
    "write_auto_aoi_attempts_gpkg",
    "write_auto_aoi_final_gpkg",
    "write_auto_aoi_preview_geojson",
    "write_auto_aoi_preview_gpkg",
]
