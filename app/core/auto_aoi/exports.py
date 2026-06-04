from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, cast

import fiona  # type: ignore[import-untyped]
from fiona.crs import CRS  # type: ignore[import-untyped]

from app.core._payload_utils import bounds_polygon_3857 as _bounds_polygon_3857
from app.core.auto_aoi.types import AutoAoiDecision, AutoAoiResult
from app.domain.geometry import Bounds


def write_auto_aoi_preview_geojson(path: Path, result: AutoAoiResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    features = [
        {
            "type": "Feature",
            "geometry": _bounds_polygon_3857(decision.bounds),
            "properties": _decision_properties(decision, result),
        }
        for decision in result.decisions
    ]
    payload = {
        "type": "FeatureCollection",
        "name": "auto_image_aois_preview",
        "features": features,
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def write_auto_aoi_preview_gpkg(path: Path, result: AutoAoiResult) -> None:

    path.parent.mkdir(parents=True, exist_ok=True)
    schema = _auto_aoi_schema()
    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer="auto_image_aois",
        schema=schema,
        crs=CRS.from_epsg(3857),
    ) as sink:
        for decision in result.decisions:
            props = _decision_properties(decision, result)
            sink.write(
                {
                    "type": "Feature",
                    "geometry": _bounds_polygon_3857(decision.bounds),
                    "properties": _auto_aoi_properties_for_gpkg(
                        image_index=0,
                        asset_uri=decision.asset_uri,
                        props=props,
                        fallback="" if decision.confidence != "fallback" else "original_aoi",
                    ),
                }
            )


def build_auto_aoi_final_report(
    *,
    job_id: str,
    enabled: bool,
    mode: str | None,
    policy: Mapping[str, object],
    summary: Mapping[str, object],
    per_image_results: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    images = list(per_image_results)
    decisions = [_final_decision_payload(item) for item in images]
    attempts = [attempt for item in images for attempt in _final_attempt_payloads(item)]
    final_summary = _auto_aoi_final_summary(
        image_count=len(images),
        summary=summary,
        decisions=decisions,
        attempts=attempts,
        per_image_results=images,
    )
    return {
        "job_id": job_id,
        "enabled": enabled,
        "mode": mode,
        "summary": final_summary,
        "policy": dict(policy),
        "decisions": decisions,
        "attempts": attempts,
    }


def build_auto_aoi_final_geojson(
    per_image_results: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "name": "auto_image_aois",
        "features": [
            feature
            for item in per_image_results
            if (feature := _auto_aoi_feature(item)) is not None
        ],
    }


def write_auto_aoi_final_gpkg(
    path: Path,
    per_image_results: Iterable[Mapping[str, Any]],
) -> None:
    
    path.parent.mkdir(parents=True, exist_ok=True)
    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer="auto_image_aois",
        schema=_auto_aoi_schema(),
        crs=CRS.from_epsg(3857),
    ) as sink:
        for item in per_image_results:
            feature = _auto_aoi_feature(item)
            if feature is None:
                continue
            sink.write(feature)


def write_auto_aoi_attempts_gpkg(
    path: Path,
    per_image_results: Iterable[Mapping[str, Any]],
) -> None:

    path.parent.mkdir(parents=True, exist_ok=True)
    schema = {
        "geometry": "Polygon",
        "properties": {
            "image_idx": "int",
            "filename": "str:160",
            "attempt_no": "int",
            "attempt": "str:80",
            "source": "str:80",
            "bounds_crs": "str:32",
            "status": "str:40",
            "quality": "int",
            "inliers": "int",
            "ratio": "float",
            "rmse_px": "float",
            "p95_px": "float",
            "reason": "str:254",
            "buffer_pct": "float",
        },
    }
    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer="auto_image_aoi_attempts",
        schema=schema,
        crs=CRS.from_epsg(3857),
    ) as sink:
        for item in per_image_results:
            for attempt in _attempt_features(item):
                sink.write(attempt)


def auto_aoi_final_geojson_feature_count(
    per_image_results: Iterable[Mapping[str, Any]],
) -> int:
    return sum(1 for item in per_image_results if _auto_aoi_feature(item) is not None)


def auto_aoi_attempt_feature_count(
    per_image_results: Iterable[Mapping[str, Any]],
) -> int:
    return sum(1 for item in per_image_results for _attempt in _attempt_features(item))


def _auto_aoi_schema() -> dict[str, object]:
    return {
        "geometry": "Polygon",
        "properties": {
            "image_id": "str:160",
            "image_idx": "int",
            "filename": "str:160",
            "asset_uri": "str:254",
            "strategy": "str:80",
            "confidence": "str:40",
            "selected": "int",
            "rank": "int",
            "score": "float",
            "visual": "float",
            "geom": "float",
            "gap": "float",
            "cluster_id": "str:80",
            "outlier": "int",
            "buffer_pct": "float",
            "min_buf_m": "float",
            "fallback": "str:80",
            "status": "str:80",
            "reason": "str:254",
        },
    }


def _decision_properties(decision: AutoAoiDecision, result: AutoAoiResult) -> dict[str, Any]:
    status = "fallback" if decision.confidence == "fallback" else "selected"
    return {
        "image_id": decision.image_id,
        "asset_uri": decision.asset_uri,
        "filename": decision.filename,
        "strategy": decision.strategy,
        "confidence": decision.confidence,
        "selected": decision.selected,
        "source_candidate_id": decision.source_candidate_id,
        "source_patch_id": decision.source_patch_id,
        "rank": decision.source_rank,
        "score": decision.score_total,
        "visual": decision.score_visual,
        "geom": decision.score_geom,
        "rank_gap": decision.rank_gap,
        "cluster_id": decision.cluster_id,
        "cluster_supported": decision.cluster_supported,
        "outlier": decision.was_outlier,
        "buffer_pct": result.policy.buffer_percent,
        "min_buf_m": result.policy.min_buffer_m,
        "status": status,
        "reason": decision.reason,
    }


def _auto_aoi_feature(item: Mapping[str, Any]) -> dict[str, object] | None:
    auto_aoi = _mapping(item.get("auto_aoi"))
    if not auto_aoi:
        return None
    bounds = _bounds_from_payload(
        auto_aoi.get("selected_bounds") or auto_aoi.get("effective_initial_bounds")
    )
    if bounds is None:
        return None
    props = _auto_aoi_properties(item, auto_aoi)
    return {
        "type": "Feature",
        "geometry": _bounds_polygon_3857(bounds),
        "properties": _auto_aoi_properties_for_gpkg(
            image_index=_int_or_zero(item.get("image_index")),
            asset_uri=str(item.get("asset_uri") or auto_aoi.get("asset_uri") or ""),
            props=props,
            fallback=str(auto_aoi.get("successful_fallback_level") or ""),
        ),
    }


def _auto_aoi_properties(
    item: Mapping[str, Any],
    auto_aoi: Mapping[str, Any],
) -> dict[str, Any]:
    policy = _mapping(auto_aoi.get("policy"))
    decision_found = bool(auto_aoi.get("decision_found", True))
    confidence = str(auto_aoi.get("confidence") or "fallback")
    return {
        "image_id": str(auto_aoi.get("image_id") or item.get("image_index") or ""),
        "asset_uri": str(item.get("asset_uri") or ""),
        "filename": str(auto_aoi.get("filename") or item.get("filename") or ""),
        "strategy": str(auto_aoi.get("strategy") or "original_aoi_fallback"),
        "confidence": confidence,
        "selected": bool(auto_aoi.get("selected", decision_found)),
        "rank": _optional_int(auto_aoi.get("source_rank")),
        "score": _optional_float(auto_aoi.get("score_total")),
        "visual": _optional_float(auto_aoi.get("score_visual")),
        "geom": _optional_float(auto_aoi.get("score_geom")),
        "rank_gap": _optional_float(auto_aoi.get("rank_gap")),
        "cluster_id": str(auto_aoi.get("cluster_id") or ""),
        "outlier": bool(auto_aoi.get("was_outlier", False)),
        "buffer_pct": _optional_float(policy.get("buffer_percent")),
        "min_buf_m": _optional_float(policy.get("min_buffer_m")),
        "status": "fallback" if confidence == "fallback" else "selected",
        "reason": str(auto_aoi.get("decision_reason") or auto_aoi.get("reason") or ""),
    }


def _auto_aoi_properties_for_gpkg(
    *,
    image_index: int,
    asset_uri: str,
    props: Mapping[str, Any],
    fallback: str,
) -> dict[str, object]:
    return {
        "image_id": _trunc(props.get("image_id"), 160),
        "image_idx": image_index,
        "filename": _trunc(props.get("filename"), 160),
        "asset_uri": _trunc(asset_uri or props.get("asset_uri"), 254),
        "strategy": _trunc(props.get("strategy"), 80),
        "confidence": _trunc(props.get("confidence"), 40),
        "selected": 1 if bool(props.get("selected")) else 0,
        "rank": _int_or_zero(props.get("rank")),
        "score": _nullable_float(props.get("score")),
        "visual": _nullable_float(props.get("visual")),
        "geom": _nullable_float(props.get("geom")),
        "gap": _nullable_float(props.get("rank_gap")),
        "cluster_id": _trunc(props.get("cluster_id"), 80),
        "outlier": 1 if bool(props.get("outlier")) else 0,
        "buffer_pct": _nullable_float(props.get("buffer_pct")),
        "min_buf_m": _nullable_float(props.get("min_buf_m")),
        "fallback": _trunc(fallback, 80),
        "status": _trunc(props.get("status"), 80),
        "reason": _trunc(props.get("reason"), 254),
    }


def _attempt_features(item: Mapping[str, Any]) -> list[dict[str, object]]:
    auto_aoi = _mapping(item.get("auto_aoi"))
    attempts = auto_aoi.get("attempts")
    if not isinstance(attempts, list | tuple):
        return []
    policy = _mapping(auto_aoi.get("policy"))
    features: list[dict[str, object]] = []
    for raw in attempts:
        if not isinstance(raw, Mapping):
            continue
        attempt = cast(Mapping[str, Any], raw)
        bounds = _bounds_from_payload(attempt.get("bounds"))
        if bounds is None:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": _bounds_polygon_3857(bounds),
                "properties": {
                    "image_idx": _int_or_zero(item.get("image_index")),
                    "filename": _trunc(item.get("filename"), 160),
                    "attempt_no": _int_or_zero(attempt.get("attempt_no")),
                    "attempt": _trunc(attempt.get("attempt_name"), 80),
                    "source": _trunc(attempt.get("source"), 80),
                    "bounds_crs": _trunc(bounds.crs, 32),
                    "status": _trunc(attempt.get("status"), 40),
                    "quality": 1 if bool(attempt.get("quality_passed")) else 0,
                    "inliers": _int_or_zero(attempt.get("inliers")),
                    "ratio": _nullable_float(attempt.get("inlier_ratio")),
                    "rmse_px": _nullable_float(attempt.get("rmse_px")),
                    "p95_px": _nullable_float(attempt.get("p95_px")),
                    "reason": _trunc(attempt.get("reason") or attempt.get("note"), 254),
                    "buffer_pct": _nullable_float(policy.get("buffer_percent")),
                },
            }
        )
    return features


def _final_decision_payload(item: Mapping[str, Any]) -> dict[str, Any]:
    auto_aoi = _mapping(item.get("auto_aoi"))
    payload = {
        "image_index": _int_or_zero(item.get("image_index")),
        "asset_uri": item.get("asset_uri"),
        "status": item.get("status"),
        "enabled": bool(auto_aoi.get("enabled", False)),
        "decision_found": bool(auto_aoi.get("decision_found", False)),
        "strategy": auto_aoi.get("strategy"),
        "confidence": auto_aoi.get("confidence"),
        "selected": auto_aoi.get("selected"),
        "selected_bounds": auto_aoi.get("selected_bounds"),
        "effective_initial_bounds": auto_aoi.get("effective_initial_bounds"),
        "source_candidate_id": auto_aoi.get("source_candidate_id"),
        "source_patch_id": auto_aoi.get("source_patch_id"),
        "source_rank": auto_aoi.get("source_rank"),
        "score_total": auto_aoi.get("score_total"),
        "score_visual": auto_aoi.get("score_visual"),
        "score_geom": auto_aoi.get("score_geom"),
        "rank_gap": auto_aoi.get("rank_gap"),
        "cluster_id": auto_aoi.get("cluster_id"),
        "cluster_supported": auto_aoi.get("cluster_supported"),
        "was_outlier": auto_aoi.get("was_outlier"),
        "successful_fallback_level": auto_aoi.get("successful_fallback_level"),
        "attempt_count": auto_aoi.get("attempt_count"),
        "reason": auto_aoi.get("reason"),
        "decision_reason": auto_aoi.get("decision_reason"),
        "warnings": auto_aoi.get("warnings"),
    }
    return _strip_none(payload)


def _final_attempt_payloads(item: Mapping[str, Any]) -> list[dict[str, Any]]:
    auto_aoi = _mapping(item.get("auto_aoi"))
    attempts = auto_aoi.get("attempts")
    if not isinstance(attempts, list | tuple):
        return []
    cleaned: list[dict[str, Any]] = []
    for raw in attempts:
        if not isinstance(raw, Mapping):
            continue
        attempt = cast(Mapping[str, Any], raw)
        payload = {
            "image_index": _int_or_zero(item.get("image_index")),
            "asset_uri": item.get("asset_uri"),
            "attempt_no": attempt.get("attempt_no"),
            "attempt_name": attempt.get("attempt_name"),
            "source": attempt.get("source"),
            "bounds": attempt.get("bounds"),
            "status": attempt.get("status"),
            "quality_passed": attempt.get("quality_passed"),
            "inliers": attempt.get("inliers"),
            "inlier_ratio": attempt.get("inlier_ratio"),
            "rmse_px": attempt.get("rmse_px"),
            "p95_px": attempt.get("p95_px"),
            "reason": attempt.get("reason"),
            "note": attempt.get("note"),
            "patch_id": attempt.get("patch_id"),
        }
        cleaned.append(_strip_none(payload))
    return cleaned


def _auto_aoi_final_summary(
    *,
    image_count: int,
    summary: Mapping[str, object],
    decisions: list[dict[str, Any]],
    attempts: list[dict[str, Any]],
    per_image_results: list[Mapping[str, Any]],
) -> dict[str, object]:
    fallback_original_count = sum(
        1
        for item in decisions
        if item.get("strategy") == "original_aoi_fallback"
        or item.get("successful_fallback_level") == "original_aoi"
    )
    succeeded_with_auto_aoi = sum(
        1
        for item in per_image_results
        if item.get("status") == "succeeded"
        and _mapping(item.get("auto_aoi")).get("successful_fallback_level") == "initial"
    )
    succeeded_after_expansion = sum(
        1
        for item in per_image_results
        if item.get("status") == "succeeded"
        and _mapping(item.get("auto_aoi")).get("successful_fallback_level")
        not in {None, "initial", "original_aoi"}
    )
    succeeded_with_original_aoi = sum(
        1
        for item in per_image_results
        if item.get("status") == "succeeded"
        and _mapping(item.get("auto_aoi")).get("successful_fallback_level") == "original_aoi"
    )
    failed_count = sum(1 for item in per_image_results if item.get("status") != "succeeded")
    final_summary: dict[str, object] = dict(summary)
    final_summary.update(
        {
            "image_count": image_count,
            "selected_count": sum(1 for item in decisions if item.get("selected") is True),
            "fallback_original_count": fallback_original_count,
            "succeeded_with_auto_aoi": succeeded_with_auto_aoi,
            "succeeded_after_expansion": succeeded_after_expansion,
            "succeeded_with_original_aoi": succeeded_with_original_aoi,
            "failed_count": failed_count,
            "decision_count": len(decisions),
            "attempt_count": len(attempts),
        }
    )
    return final_summary


def _bounds_from_payload(value: object) -> Bounds | None:
    if not isinstance(value, Mapping):
        return None
    try:
        return Bounds(
            minx=float(value["minx"]),
            miny=float(value["miny"]),
            maxx=float(value["maxx"]),
            maxy=float(value["maxy"]),
            crs=str(value.get("crs") or "EPSG:4326"),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _strip_none(payload: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in payload.items() if value is not None}


def _mapping(value: object) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return cast(Mapping[str, Any], value)
    return {}


def _optional_float(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int | float):
        return float(value)
    try:
        return float(str(value))
    except ValueError:
        return None


def _nullable_float(value: object) -> float:
    parsed = _optional_float(value)
    return 0.0 if parsed is None else parsed


def _optional_int(value: object) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    try:
        return int(str(value))
    except ValueError:
        return None


def _int_or_zero(value: object) -> int:
    parsed = _optional_int(value)
    return 0 if parsed is None else parsed


def _trunc(value: object, max_len: int) -> str:
    return str(value or "")[:max_len]
