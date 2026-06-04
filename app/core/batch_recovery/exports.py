from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.batch_recovery.types import BatchRecoveryReport


def write_recovery_outputs(report: BatchRecoveryReport, output_dir: Path) -> tuple[Path, ...]:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_json = output_dir / "recovery_report.json"
    graph_json = output_dir / "recovery_graph.json"
    report_md = output_dir / "recovery_report.md"
    geojson = output_dir / "recovery_matches.geojson"
    gpkg = output_dir / "recovery_matches.gpkg"
    report_json.write_text(_dumps(report.to_json()), encoding="utf-8")
    graph_json.write_text(_dumps(report.graph.to_json()), encoding="utf-8")
    report_md.write_text(report.to_markdown(), encoding="utf-8")
    geojson.write_text(_dumps(_to_geojson(report)), encoding="utf-8")
    _write_optional_gpkg(report, gpkg)
    paths = [report_json, graph_json, report_md, geojson]
    if gpkg.exists():
        paths.append(gpkg)
    return tuple(paths)


def _to_geojson(report: BatchRecoveryReport) -> dict[str, Any]:
    features: list[dict[str, Any]] = []
    for edge in report.graph.edges:
        features.append(
            {
                "type": "Feature",
                "geometry": None,
                "properties": {
                    "source_seed_id": edge.source_seed_id,
                    "target_image_id": edge.target_image_id,
                    "status": edge.status.value,
                    "accepted": edge.accepted,
                    "matcher_used": edge.matcher_used,
                    "quality_score": edge.quality_score,
                    "reason": edge.reason,
                    "origin": "georeferenced_batch_propagation",
                },
            }
        )
    return {
        "type": "FeatureCollection",
        "name": "batch_recovery_matches",
        "features": features,
    }


def _write_optional_gpkg(report: BatchRecoveryReport, path: Path) -> None:
    try:
        import fiona  # type: ignore[import-untyped]
    except Exception:
        return
    schema = {
        "geometry": "Unknown",
        "properties": {
            "source_id": "str",
            "target_id": "str",
            "status": "str",
            "accepted": "int",
            "matcher": "str",
            "quality": "float",
            "origin": "str",
        },
    }
    with fiona.open(
        path,
        mode="w",
        driver="GPKG",
        layer="recovery_matches",
        schema=schema,
        crs="EPSG:4326",
    ) as collection:
        for edge in report.graph.edges:
            collection.write(
                {
                    "geometry": None,
                    "properties": {
                        "source_id": edge.source_seed_id,
                        "target_id": edge.target_image_id,
                        "status": edge.status.value,
                        "accepted": 1 if edge.accepted else 0,
                        "matcher": edge.matcher_used,
                        "quality": edge.quality_score,
                        "origin": "georeferenced_batch_propagation",
                    },
                }
            )


def _dumps(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)


__all__ = ["write_recovery_outputs"]
