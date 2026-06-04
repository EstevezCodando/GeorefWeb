from __future__ import annotations

import ast
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.auto_aoi import default_auto_aoi_policy, derive_auto_aoi_decisions  # noqa: E402
from app.core.auto_aoi.exports import (  # noqa: E402
    auto_aoi_attempt_feature_count,
    auto_aoi_final_geojson_feature_count,
    build_auto_aoi_final_geojson,
    build_auto_aoi_final_report,
    write_auto_aoi_attempts_gpkg,
    write_auto_aoi_final_gpkg,
    write_auto_aoi_preview_geojson,
    write_auto_aoi_preview_gpkg,
)
from app.domain.geometry import Bounds  # noqa: E402


@dataclass(frozen=True, slots=True)
class SmokeCandidate:
    candidate_id: str
    patch_id: str
    rank: int
    bounds: Bounds
    score_total: float
    score_visual: float
    score_geom: float


@dataclass(frozen=True, slots=True)
class SmokeImage:
    image_id: str
    candidates: tuple[SmokeCandidate, ...]
    original_filename: str | None


@dataclass(frozen=True, slots=True)
class SmokeCluster:
    cluster_id: str
    supporting_images: tuple[str, ...]
    bbox: Bounds


@dataclass(frozen=True, slots=True)
class SmokeBatch:
    images: tuple[SmokeImage, ...]
    clusters: tuple[SmokeCluster, ...]
    outliers: tuple[dict[str, object], ...]


def _candidate(
    rank: int,
    bounds: Bounds,
    score_total: float,
    score_visual: float,
) -> SmokeCandidate:
    return SmokeCandidate(
        candidate_id=f"cand-{rank}",
        patch_id=f"patch-{rank}",
        rank=rank,
        bounds=bounds,
        score_total=score_total,
        score_visual=score_visual,
        score_geom=1.0,
    )


def _sample_batch() -> SmokeBatch:
    image_id = "upload://smoke-img-001"
    return SmokeBatch(
        images=(
            SmokeImage(
                image_id=image_id,
                original_filename="smoke_img_001.tif",
                candidates=(
                    _candidate(1, Bounds(1000, 1000, 2000, 2000, "EPSG:3857"), 0.91, 0.90),
                    _candidate(2, Bounds(2200, 2200, 3000, 3000, "EPSG:3857"), 0.86, 0.85),
                    _candidate(3, Bounds(3100, 3100, 3800, 3800, "EPSG:3857"), 0.84, 0.83),
                ),
            ),
        ),
        clusters=(
            SmokeCluster(
                cluster_id="cluster-smoke-001",
                supporting_images=(image_id, "upload://smoke-img-002"),
                bbox=Bounds(900, 900, 2100, 2100, "EPSG:3857"),
            ),
        ),
        outliers=(),
    )


def _fake_per_image_results(decisions: list[dict[str, object]]) -> list[dict[str, object]]:
    decision = decisions[0]
    bounds = decision["bounds"]
    return [
        {
            "image_index": 1,
            "asset_uri": decision["asset_uri"],
            "filename": decision["filename"],
            "status": "succeeded",
            "auto_aoi": {
                "enabled": True,
                "decision_found": True,
                "strategy": decision["strategy"],
                "confidence": decision["confidence"],
                "selected": decision["selected"],
                "selected_bounds": bounds,
                "effective_initial_bounds": bounds,
                "source_candidate_id": decision["source_candidate_id"],
                "source_patch_id": decision["source_patch_id"],
                "source_rank": decision["source_rank"],
                "score_total": decision["score_total"],
                "score_visual": decision["score_visual"],
                "score_geom": decision["score_geom"],
                "rank_gap": decision["rank_gap"],
                "cluster_id": decision["cluster_id"],
                "cluster_supported": decision["cluster_supported"],
                "was_outlier": decision["was_outlier"],
                "reason": "auto_aoi_selected_bounds_applied",
                "decision_reason": decision["reason"],
                "successful_fallback_level": "initial",
                "attempt_count": 1,
                "policy": {"mode": "balanced", "buffer_percent": 0.15, "min_buffer_m": 300},
                "attempts": [
                    {
                        "attempt_no": 1,
                        "attempt_name": "initial",
                        "source": "selected",
                        "bounds": bounds,
                        "status": "succeeded",
                        "quality_passed": True,
                        "inliers": 42,
                        "inlier_ratio": 0.35,
                        "rmse_px": 2.4,
                        "p95_px": 4.9,
                        "patch_id": decision["source_patch_id"],
                    }
                ],
            },
        }
    ]


def _assert_static_contracts() -> None:
    required_tokens = {
        ROOT / "app/api/location_search.py": [
            "/api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview",
            "preview_auto_aois_for_batch",
        ],
        ROOT / "app/web/static/index.html": [
            "Gerar AOIs por imagem/cluster",
            "auto-aoi",
        ],
        ROOT / "app/web/static/app.js": [
            "autoAoiPreview",
            "config.auto_aoi",
            "renderAutoAoiLayer",
        ],
        ROOT / "app/workers/tasks.py": [
            "_run_auto_aoi_fallbacks",
            "auto_aoi_report.json",
            "auto_image_aois.gpkg",
            "auto_image_aoi_attempts.gpkg",
        ],
        ROOT / "app/core/search/mbtiles_index.py": [
            "bbox_to_tile_range",
            "mbtiles_query_tiles_in_range",
            "filter_patch_inputs_by_bounds",
        ],
        ROOT / "README.md": [
            "Busca provável por localização",
            "AOIs automáticas auditáveis",
            "Busca provável + consenso + AOI automática",
        ],
        ROOT / "docs/SPRINT_21.md": [
            "Patch 21.7",
            "scripts/smoke_sprint21_auto_aoi.py",
        ],
    }
    for path, tokens in required_tokens.items():
        text = path.read_text(encoding="utf-8")
        for token in tokens:
            if token not in text:
                raise AssertionError(f"Token ausente em {path.relative_to(ROOT)}: {token}")
        if path.suffix == ".py":
            ast.parse(text)


def main() -> None:
    _assert_static_contracts()
    original_aoi = Bounds(0, 0, 10_000, 10_000, "EPSG:3857")
    preview = derive_auto_aoi_decisions(
        batch_result=_sample_batch(),
        original_aoi=original_aoi,
        policy=default_auto_aoi_policy("balanced"),
    )
    decisions = [decision.to_json() for decision in preview.decisions]
    if preview.summary.image_count != 1 or not decisions:
        raise AssertionError("Prévia de AOI automatizada não retornou uma decisão por imagem")
    metadata = decisions[0].get("metadata")
    if not isinstance(metadata, dict) or "top3_bounds" not in metadata:
        raise AssertionError("Decisão não contém metadata top3_bounds para fallback top-k")

    with tempfile.TemporaryDirectory(prefix="georref_sprint21_auto_aoi_") as tmp:
        root = Path(tmp)
        write_auto_aoi_preview_geojson(root / "auto_image_aois_preview.geojson", preview)
        write_auto_aoi_preview_gpkg(root / "auto_image_aois_preview.gpkg", preview)

        per_image_results = _fake_per_image_results(decisions)
        report = build_auto_aoi_final_report(
            job_id="smoke-job-001",
            enabled=True,
            mode="balanced",
            policy=preview.policy.to_json(),
            summary=preview.summary.to_json(),
            per_image_results=per_image_results,
        )
        final_geojson = build_auto_aoi_final_geojson(per_image_results)
        write_auto_aoi_final_gpkg(root / "auto_image_aois.gpkg", per_image_results)
        write_auto_aoi_attempts_gpkg(root / "auto_image_aoi_attempts.gpkg", per_image_results)

        if auto_aoi_final_geojson_feature_count(per_image_results) != 1:
            raise AssertionError("auto_image_aois final deveria conter 1 feição")
        if auto_aoi_attempt_feature_count(per_image_results) != 1:
            raise AssertionError("auto_image_aoi_attempts deveria conter 1 tentativa")
        if not (root / "auto_image_aois.gpkg").exists():
            raise AssertionError("auto_image_aois.gpkg não foi gerado")
        if not (root / "auto_image_aoi_attempts.gpkg").exists():
            raise AssertionError("auto_image_aoi_attempts.gpkg não foi gerado")
        serialized_report = json.dumps(report, ensure_ascii=False, sort_keys=True)
        if "descriptor" in serialized_report or "image_data" in serialized_report:
            raise AssertionError("auto_aoi_report.json contém payload pesado indevido")
        if len(final_geojson["features"]) != 1:
            raise AssertionError("GeoJSON final deveria conter 1 feição")

    print("Sprint 21 auto AOI smoke OK")


if __name__ == "__main__":
    main()
