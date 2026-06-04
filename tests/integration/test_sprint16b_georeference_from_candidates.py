from __future__ import annotations

from pathlib import Path

from app.application.jobs import JobService
from app.core.tiling.math import tile_bounds
from app.core.tiling.types import TileCoord
from app.infra.artifact_storage import LocalArtifactStorage
from app.infra.job_repository import JsonJobRepository
from app.workers.tasks import process_georeferencing_job_with_repositories


def test_worker_exports_real_cog_when_candidate_passes_strong_verifier(tmp_path: Path) -> None:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    service = JobService(repository, storage, None)
    coord = TileCoord(z=3, x=2, y=3)
    bounds = tile_bounds(coord)

    job = service.create_georeferencing_job(
        {
            "images": ["asset://synthetic-sprint16b"],
            "reference": {
                "source_id": "mock_xyz",
                "type": "xyz",
                "kind": "xyz",
                "uri": "mock://tiles/{z}/{x}/{y}",
                "url_template": "mock://tiles/{z}/{x}/{y}",
                "provider": "mock",
                "accepted_terms": True,
            },
            "aoi": {
                "crs": "EPSG:4326",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [bounds.minx, bounds.miny],
                            [bounds.maxx, bounds.miny],
                            [bounds.maxx, bounds.maxy],
                            [bounds.minx, bounds.maxy],
                            [bounds.minx, bounds.miny],
                        ]
                    ],
                },
            },
            "config": {
                "accepted_reference_terms": True,
                "candidate_zoom": coord.z,
                "max_tiles": 4,
                "max_candidates": 3,
                "strict_validation": False,
                "allow_synthetic_demo": True,
            },
        }
    )

    process_georeferencing_job_with_repositories(job.job_id, repository, storage)
    completed = repository.get(job.job_id)

    assert completed.status.value == "succeeded"
    assert completed.result_payload is not None
    assert completed.result_payload["artifact_origin"] == "georeferenced_candidate_reference"
    assert completed.result_payload["real_matches_count"] >= 8
    names = {artifact.name for artifact in completed.artifacts}
    assert "georeferenced_output.cog.tif" in names
    assert "gcps_matches.geojson" in names
    assert "gcps_matches.gpkg" in names
