from __future__ import annotations

import json
from pathlib import Path

import fiona
from app.core.auto_aoi.exports import (
    auto_aoi_attempt_feature_count,
    auto_aoi_final_geojson_feature_count,
    build_auto_aoi_final_geojson,
    build_auto_aoi_final_report,
    write_auto_aoi_attempts_gpkg,
    write_auto_aoi_final_gpkg,
)


def _per_image_results() -> list[dict[str, object]]:
    return [
        {
            "image_index": 1,
            "asset_uri": "upload://img-001",
            "status": "succeeded",
            "auto_aoi": {
                "enabled": True,
                "decision_found": True,
                "strategy": "rank1_strong",
                "confidence": "high",
                "selected": True,
                "selected_bounds": {
                    "minx": -43.8,
                    "miny": -22.8,
                    "maxx": -43.7,
                    "maxy": -22.7,
                    "crs": "EPSG:4326",
                },
                "effective_initial_bounds": {
                    "minx": -43.8,
                    "miny": -22.8,
                    "maxx": -43.7,
                    "maxy": -22.7,
                    "crs": "EPSG:4326",
                },
                "source_rank": 1,
                "score_total": 0.91,
                "score_visual": 0.89,
                "score_geom": 1.0,
                "rank_gap": 0.06,
                "cluster_id": "cluster-001",
                "cluster_supported": True,
                "was_outlier": False,
                "reason": "auto_aoi_selected_bounds_applied",
                "decision_reason": "rank1 forte",
                "successful_fallback_level": "initial",
                "attempt_count": 1,
                "policy": {"mode": "balanced", "buffer_percent": 0.15, "min_buffer_m": 300},
                "attempts": [
                    {
                        "attempt_no": 1,
                        "attempt_name": "initial",
                        "source": "selected",
                        "bounds": {
                            "minx": -43.8,
                            "miny": -22.8,
                            "maxx": -43.7,
                            "maxy": -22.7,
                            "crs": "EPSG:4326",
                        },
                        "status": "succeeded",
                        "quality_passed": True,
                        "inliers": 48,
                        "inlier_ratio": 0.34,
                        "rmse_px": 2.1,
                        "p95_px": 4.7,
                        "patch_id": "mbtiles-z15-x1-y2",
                    }
                ],
            },
        },
        {
            "image_index": 2,
            "asset_uri": "upload://img-002",
            "status": "failed",
            "auto_aoi": {
                "enabled": True,
                "decision_found": True,
                "strategy": "original_aoi_fallback",
                "confidence": "fallback",
                "selected": True,
                "effective_initial_bounds": {
                    "minx": -44.0,
                    "miny": -23.0,
                    "maxx": -43.0,
                    "maxy": -22.0,
                    "crs": "EPSG:4326",
                },
                "reason": "auto_aoi_decision_not_found; using_original_aoi",
                "successful_fallback_level": None,
                "attempt_count": 1,
                "policy": {"mode": "balanced", "buffer_percent": 0.15, "min_buffer_m": 300},
                "attempts": [
                    {
                        "attempt_no": 1,
                        "attempt_name": "original_aoi",
                        "source": "original",
                        "bounds": {
                            "minx": -44.0,
                            "miny": -23.0,
                            "maxx": -43.0,
                            "maxy": -22.0,
                            "crs": "EPSG:4326",
                        },
                        "status": "failed",
                        "quality_passed": False,
                        "reason": "insufficient_inliers",
                    }
                ],
            },
        },
    ]


def test_auto_aoi_report_summary_matches_results() -> None:
    report = build_auto_aoi_final_report(
        job_id="job-001",
        enabled=True,
        mode="balanced",
        policy={"mode": "balanced", "buffer_percent": 0.15},
        summary={"images_with_auto_aoi_payload": 2},
        per_image_results=_per_image_results(),
    )

    assert report["enabled"] is True
    assert report["summary"]["image_count"] == 2
    assert report["summary"]["selected_count"] == 2
    assert report["summary"]["fallback_original_count"] == 1
    assert report["summary"]["succeeded_with_auto_aoi"] == 1
    assert report["summary"]["failed_count"] == 1
    assert len(report["decisions"]) == 2
    assert len(report["attempts"]) == 2


def test_auto_aoi_report_does_not_embed_heavy_arrays() -> None:
    report = build_auto_aoi_final_report(
        job_id="job-001",
        enabled=True,
        mode="balanced",
        policy={"mode": "balanced"},
        summary={},
        per_image_results=_per_image_results(),
    )
    payload = json.dumps(report)

    assert "descriptor" not in payload
    assert "image_data" not in payload
    assert "warped_image" not in payload
    assert "match_points" not in payload


def test_auto_aoi_geojson_contains_one_feature_per_image() -> None:
    results = _per_image_results()
    geojson = build_auto_aoi_final_geojson(results)

    assert auto_aoi_final_geojson_feature_count(results) == 2
    assert len(geojson["features"]) == 2


def test_auto_aoi_final_gpkg_contains_auto_image_aois_layer(tmp_path: Path) -> None:
    path = tmp_path / "auto_image_aois.gpkg"

    write_auto_aoi_final_gpkg(path, _per_image_results())

    assert path.exists()
    assert "auto_image_aois" in fiona.listlayers(path)
    with fiona.open(path, layer="auto_image_aois") as layer:
        assert len(layer) == 2


def test_auto_aoi_attempts_gpkg_contains_attempt_layer(tmp_path: Path) -> None:
    path = tmp_path / "auto_image_aoi_attempts.gpkg"
    results = _per_image_results()

    write_auto_aoi_attempts_gpkg(path, results)

    assert auto_aoi_attempt_feature_count(results) == 2
    assert path.exists()
    assert "auto_image_aoi_attempts" in fiona.listlayers(path)
    with fiona.open(path, layer="auto_image_aoi_attempts") as layer:
        assert len(layer) == 2
