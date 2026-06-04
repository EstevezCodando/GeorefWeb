from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.jobs import get_job_service
from app.application.jobs import JobService
from app.infra.artifact_storage import LocalArtifactStorage
from app.infra.job_repository import JsonJobRepository
from app.main import create_app
from app.workers.tasks import process_georeferencing_job_with_repositories
from fastapi.testclient import TestClient


class SyncEnqueuer:
    def __init__(self, repository: JsonJobRepository, storage: LocalArtifactStorage) -> None:
        self.repository = repository
        self.storage = storage

    def enqueue_georeferencing_job(self, job_id: str) -> None:
        process_georeferencing_job_with_repositories(job_id, self.repository, self.storage)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="georref_sprint18_") as raw_tmp:
        tmp = Path(raw_tmp)
        repository = JsonJobRepository(tmp / "jobs")
        storage = LocalArtifactStorage(tmp / "artifacts")
        service = JobService(repository, storage, SyncEnqueuer(repository, storage))
        app = create_app()
        app.dependency_overrides[get_job_service] = lambda: service
        client = TestClient(app)

        capabilities = client.get("/api/v1/runtime/capabilities").json()["capabilities"]
        blocked = client.post(
            "/api/v1/georeferencing/jobs",
            json={"images": ["upload://img-1"], "reference": {"type": "raster"}},
        )
        blocked_job_id = blocked.json()["job_id"]
        blocked_status = client.get(f"/api/v1/jobs/{blocked_job_id}").json()
        allowed = client.post(
            "/api/v1/georeferencing/jobs",
            json={
                "images": ["upload://img-1"],
                "reference": {"type": "raster"},
                "config": {"allow_synthetic_demo": True},
            },
        )
        allowed_job_id = allowed.json()["job_id"]
        allowed_status = client.get(f"/api/v1/jobs/{allowed_job_id}").json()
        demo_index = client.post(
            "/api/v1/location-search/indexes",
            json={"index_id": "demo-blocked"},
        )
        payload = {
            "status": "ok",
            "production_hardening": capabilities["production_hardening_enabled"],
            "synthetic_demo_default": capabilities["synthetic_demo_enabled"],
            "blocked_job_status": blocked_status["status"],
            "blocked_origin": blocked_status["result_payload"]["artifact_origin"],
            "allowed_job_status": allowed_status["status"],
            "allowed_origin": allowed_status["result_payload"]["artifact_origin"],
            "demo_index_status": demo_index.status_code,
        }
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
