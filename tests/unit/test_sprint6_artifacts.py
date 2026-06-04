from __future__ import annotations

import json
from pathlib import Path

import fiona  # type: ignore[import-untyped]
import numpy as np
import rasterio  # type: ignore[import-untyped]
from app.core.artifacts.checksum import sha256_file
from app.core.artifacts.geojson import read_geojson_object, write_matches_geojson
from app.core.artifacts.gpkg import write_matches_gpkg
from app.core.artifacts.manifest import ManifestArtifact, load_manifest, write_artifact_manifest
from app.core.artifacts.stac import write_stac_item
from app.core.raster.cog import export_cog, validate_cog
from app.domain.geometry import Bounds
from app.domain.matching import MatchCandidate, MatchSet


def test_export_cog_has_crs_tiling_and_overviews(tmp_path: Path) -> None:
    bounds = Bounds(minx=-43.3, miny=-23.0, maxx=-43.1, maxy=-22.8, crs="EPSG:4326")
    image = np.zeros((1024, 1024, 3), dtype=np.uint8)
    image[:, :, 0] = np.arange(1024, dtype=np.uint8)[None, :]
    image[:, :, 1] = np.arange(1024, dtype=np.uint8)[:, None]

    path = export_cog(image, tmp_path / "out.cog.tif", bounds)
    validation = validate_cog(path)

    assert validation["readable"] is True
    assert validation["crs"] == "EPSG:4326"
    assert validation["tiled"] is True
    assert validation["errors"] == []
    assert any(len(levels) > 0 for levels in validation["overviews"])
    with rasterio.open(path) as dataset:
        assert dataset.crs is not None
        assert dataset.crs.to_string() == "EPSG:4326"
        assert dataset.width == 1024
        assert dataset.height == 1024
        assert dataset.is_tiled
        assert dataset.checksum(1) is not None


def test_geojson_schema_and_gpkg_preserve_quality_fields(tmp_path: Path) -> None:
    bounds = Bounds(minx=0, miny=0, maxx=10, maxy=10, crs="EPSG:4326")
    match_set = _match_set()

    geojson_path = write_matches_geojson(
        tmp_path / "matches.geojson",
        match_set,
        bounds=bounds,
        reference_width=100,
        reference_height=100,
        georeference_origin="georeferenced_primary_reference",
    )
    gpkg_path = write_matches_gpkg(
        tmp_path / "matches.gpkg",
        match_set,
        bounds=bounds,
        reference_width=100,
        reference_height=100,
        georeference_origin="georeferenced_primary_reference",
    )

    geojson = read_geojson_object(geojson_path)
    assert geojson["type"] == "FeatureCollection"
    assert len(geojson["features"]) == 2
    first = geojson["features"][0]
    assert first["geometry"]["type"] == "Point"
    assert first["properties"]["confidence"] == 0.9
    assert first["properties"]["georeference_origin"] == "georeferenced_primary_reference"

    with fiona.open(gpkg_path, layer="gcps_matches") as source:
        assert len(source) == 2
        feature = next(iter(source))
        assert feature["properties"]["confidence"] == 0.9
        assert feature["properties"]["origin"] == "georeferenced_primary_reference"


def test_manifest_and_stac_include_checksums_and_sizes(tmp_path: Path) -> None:
    bounds = Bounds(minx=-1, miny=-1, maxx=1, maxy=1, crs="EPSG:4326")
    image = np.zeros((1024, 1024), dtype=np.uint8)
    cog_path = export_cog(image, tmp_path / "out.cog.tif", bounds)
    geojson_path = write_matches_geojson(
        tmp_path / "matches.geojson",
        _match_set(),
        bounds=bounds,
        reference_width=100,
        reference_height=100,
        georeference_origin="georeferenced_primary_reference",
    )
    stac_path = write_stac_item(
        tmp_path / "stac_item.json",
        item_id="test-item",
        bounds=bounds,
        cog_path=cog_path,
        assets={"gcps_geojson": geojson_path},
    )
    manifest_path = write_artifact_manifest(
        tmp_path / "artifact_manifest.json",
        job_id="job-1",
        artifacts=(
            ManifestArtifact("out.cog.tif", cog_path, "image/tiff", "data"),
            ManifestArtifact("matches.geojson", geojson_path, "application/geo+json", "gcps"),
            ManifestArtifact("stac_item.json", stac_path, "application/json", "metadata"),
        ),
    )

    manifest = load_manifest(manifest_path)
    artifacts = manifest["artifacts"]
    assert isinstance(artifacts, list)
    assert len(artifacts) == 3
    for artifact in artifacts:
        assert artifact["checksum_sha256"]
        assert artifact["size_bytes"] > 0
    assert artifacts[0]["checksum_sha256"] == sha256_file(cog_path)

    stac = json.loads(stac_path.read_text(encoding="utf-8"))
    assert stac["type"] == "Feature"
    assert stac["bbox"] == [-1, -1, 1, 1]
    assert stac["assets"]["cog"]["checksum:sha256"] == sha256_file(cog_path)
    assert stac["assets"]["gcps_geojson"]["file:size"] == geojson_path.stat().st_size


def _match_set() -> MatchSet:
    return MatchSet(
        matcher_name="unit-test",
        candidates=(
            MatchCandidate(
                image_x=1,
                image_y=2,
                reference_x=10,
                reference_y=20,
                distance=0.2,
                confidence=0.9,
                accepted=True,
            ),
            MatchCandidate(
                image_x=3,
                image_y=4,
                reference_x=30,
                reference_y=40,
                distance=0.4,
                confidence=0.8,
                accepted=True,
            ),
        ),
        raw_match_count=2,
        inlier_count=2,
        inlier_ratio=1.0,
        rmse_px=1.5,
        median_error_px=1.2,
        p95_error_px=2.2,
    )
