from __future__ import annotations

import json
import tempfile
from pathlib import Path

from app.application.jobs import JobService
from app.core.tiling.math import tile_bounds
from app.core.tiling.types import TileCoord
from app.infra.artifact_storage import LocalArtifactStorage
from app.infra.job_repository import JsonJobRepository
from app.workers.tasks import process_georeferencing_job_with_repositories


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="georref_sprint18_3_") as raw_tmp:
        tmp = Path(raw_tmp)
        repository = JsonJobRepository(tmp / "jobs")
        storage = LocalArtifactStorage(tmp / "artifacts")
        service = JobService(repository, storage, None)
        coord = TileCoord(z=3, x=2, y=3)
        bounds = tile_bounds(coord)
        job = service.create_georeferencing_job(
            {
                "images": ["asset://synthetic-sprint16b", "asset://synthetic-sprint16b"],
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
                    "mode": "fast",
                    "accepted_reference_terms": True,
                    "candidate_zoom": coord.z,
                    "max_tiles": 4,
                    "max_candidates": 3,
                    "strict_validation": False,
                    "allow_synthetic_demo": True,
                    "mosaic_radius": 1,
                    "max_match_dimension": 1000,
                },
            }
        )
        process_georeferencing_job_with_repositories(job.job_id, repository, storage)
        completed = repository.get(job.job_id)
        result = completed.result_payload or {}
        per_image = result.get("per_image_results")
        payload = {
            "status": "ok" if completed.status.value == "succeeded" else "error",
            "job_status": completed.status.value,
            "overall_status": result.get("overall_status"),
            "image_count": result.get("image_count"),
            "success_count": result.get("success_count"),
            "failure_count": result.get("failure_count"),
            "per_image_count": len(per_image) if isinstance(per_image, list) else 0,
            "artifacts": [artifact.name for artifact in completed.artifacts],
            "tmp": str(tmp),
        }
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
