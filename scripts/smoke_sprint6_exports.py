from __future__ import annotations

# ruff: noqa: E402, I001

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import fiona  # type: ignore[import-untyped]
import numpy as np
import rasterio  # type: ignore[import-untyped]
from app.core.artifacts.checksum import sha256_file
from app.core.artifacts.geojson import write_matches_geojson
from app.core.artifacts.gpkg import write_matches_gpkg
from app.core.artifacts.manifest import ManifestArtifact, write_artifact_manifest
from app.core.artifacts.stac import write_stac_item
from app.core.raster.cog import export_cog, validate_cog
from app.domain.geometry import Bounds
from app.domain.matching import MatchCandidate, MatchSet


def main() -> None:
    output_dir = Path(tempfile.mkdtemp(prefix="georref_sprint6_"))
    try:
        bounds = Bounds(minx=-43.25, miny=-22.95, maxx=-43.15, maxy=-22.85, crs="EPSG:4326")
        image = np.zeros((1024, 1024, 3), dtype=np.uint8)
        image[:, :, 0] = np.arange(1024, dtype=np.uint8)[None, :]
        image[:, :, 1] = np.arange(1024, dtype=np.uint8)[:, None]
        match_set = MatchSet(
            matcher_name="smoke-sprint6",
            candidates=tuple(
                MatchCandidate(
                    image_x=float(100 + idx * 20),
                    image_y=float(120 + idx * 15),
                    reference_x=float(105 + idx * 20),
                    reference_y=float(118 + idx * 15),
                    distance=0.2,
                    confidence=0.9,
                    accepted=True,
                )
                for idx in range(12)
            ),
            raw_match_count=12,
            inlier_count=12,
            inlier_ratio=1.0,
            rmse_px=1.1,
        )

        cog_path = export_cog(image, output_dir / "output.cog.tif", bounds)
        validation = validate_cog(cog_path)
        if validation["errors"]:
            raise RuntimeError(validation["errors"])
        with rasterio.open(cog_path) as dataset:
            assert dataset.crs is not None
            assert dataset.is_tiled
            assert any(dataset.overviews(index) for index in range(1, dataset.count + 1))

        geojson_path = write_matches_geojson(
            output_dir / "gcps_matches.geojson",
            match_set,
            bounds=bounds,
            reference_width=1024,
            reference_height=1024,
            georeference_origin="georeferenced_primary_reference",
        )
        geojson = json.loads(geojson_path.read_text(encoding="utf-8"))
        assert geojson["type"] == "FeatureCollection"
        assert len(geojson["features"]) == 12

        gpkg_path = write_matches_gpkg(
            output_dir / "gcps_matches.gpkg",
            match_set,
            bounds=bounds,
            reference_width=1024,
            reference_height=1024,
            georeference_origin="georeferenced_primary_reference",
        )
        with fiona.open(gpkg_path, layer="gcps_matches") as source:
            assert len(source) == 12
            assert next(iter(source))["properties"]["confidence"] == 0.9

        stac_path = write_stac_item(
            output_dir / "stac_item.json",
            item_id="smoke-sprint6",
            bounds=bounds,
            cog_path=cog_path,
            assets={"gcps_geojson": geojson_path, "gcps_gpkg": gpkg_path},
        )
        manifest_path = write_artifact_manifest(
            output_dir / "artifact_manifest.json",
            job_id="smoke-sprint6",
            artifacts=(
                ManifestArtifact("output.cog.tif", cog_path, "image/tiff", "data"),
                ManifestArtifact(
                    "gcps_matches.geojson",
                    geojson_path,
                    "application/geo+json",
                    "gcps",
                ),
                ManifestArtifact(
                    "gcps_matches.gpkg",
                    gpkg_path,
                    "application/geopackage+sqlite3",
                    "gcps",
                ),
                ManifestArtifact("stac_item.json", stac_path, "application/json", "metadata"),
            ),
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert all(item["checksum_sha256"] for item in manifest["artifacts"])
        assert manifest["artifacts"][0]["checksum_sha256"] == sha256_file(cog_path)
        print(json.dumps({"status": "ok", "output_dir": str(output_dir)}, ensure_ascii=False))
    finally:
        shutil.rmtree(output_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
