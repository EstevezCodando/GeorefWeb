from __future__ import annotations

from pathlib import Path

from app.api.jobs import get_job_service
from app.application.jobs import JobService
from app.domain.jobs import JobStatus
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


def test_jobs_api_lifecycle(tmp_path: Path) -> None:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    service = JobService(repository, storage, SyncEnqueuer(repository, storage))
    app = create_app()
    app.dependency_overrides[get_job_service] = lambda: service
    client = TestClient(app)

    create_response = client.post(
        "/api/v1/georeferencing/jobs",
        json={
            "images": ["upload://img-1"],
            "reference": {"type": "raster", "uri": "asset://ref"},
            "config": {"allow_synthetic_demo": True},
            "idempotency_key": "api-key-0001",
        },
    )
    assert create_response.status_code == 202
    job_id = create_response.json()["job_id"]

    status_response = client.get(f"/api/v1/jobs/{job_id}")
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "succeeded"

    artifacts_response = client.get(f"/api/v1/jobs/{job_id}/artifacts")
    assert artifacts_response.status_code == 200
    artifact_names = {item["name"] for item in artifacts_response.json()["artifacts"]}
    assert "job_report.json" in artifact_names
    assert "georeferenced_output.cog.tif" in artifact_names
    assert "gcps_matches.geojson" in artifact_names
    assert "gcps_matches.gpkg" in artifact_names
    assert "artifact_manifest.json" in artifact_names

    logs_response = client.get(f"/api/v1/jobs/{job_id}/logs")
    assert logs_response.status_code == 200
    phases = {item["phase"] for item in logs_response.json()["logs"]}
    assert "create_job" in phases
    assert "worker_finish" in phases

    download_response = client.get(f"/api/v1/jobs/{job_id}/artifacts/job_report.json")
    assert download_response.status_code == 200
    assert download_response.json()["job_id"] == job_id

    zip_response = client.get(f"/api/v1/jobs/{job_id}/artifacts.zip")
    assert zip_response.status_code == 200
    assert zip_response.headers["content-type"] == "application/zip"
    assert len(zip_response.content) > 0


def test_jobs_api_cancel_without_worker(tmp_path: Path) -> None:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    service = JobService(repository, storage, None)
    app = create_app()
    app.dependency_overrides[get_job_service] = lambda: service
    client = TestClient(app)

    create_response = client.post(
        "/api/v1/georeferencing/jobs",
        json={"images": [], "reference": {}},
    )
    job_id = create_response.json()["job_id"]

    cancel_response = client.post(f"/api/v1/jobs/{job_id}/cancel")
    assert cancel_response.status_code == 200
    assert cancel_response.json()["status"] == "cancel_requested"


def test_batch_recovery_api_creates_derived_job_and_report(tmp_path: Path) -> None:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    service = JobService(repository, storage, None)
    app = create_app()
    app.dependency_overrides[get_job_service] = lambda: service
    client = TestClient(app)

    original = service.create_georeferencing_job(
        {"images": ["upload://img-1", "upload://img-2"], "reference": {}}
    )
    repository.save(
        original.with_status(
            JobStatus.FAILED,
            result_payload={
                "success_count": 1,
                "failure_count": 1,
                "per_image_results": [
                    {
                        "image_index": 1,
                        "status": "succeeded",
                        "candidate_patch_id": "mbtiles-z13-x1-y2",
                    },
                    {"image_index": 2, "status": "failed"},
                ],
            },
        )
    )
    original_job_id = original.job_id

    recovery_response = client.post(
        f"/api/v1/jobs/{original_job_id}/recover-failures",
        json={"config": {"max_total_pair_attempts": 10}},
    )
    assert recovery_response.status_code == 202
    recovery_job_id = recovery_response.json()["job_id"]

    status_response = client.get(f"/api/v1/jobs/{recovery_job_id}")
    assert status_response.status_code == 200
    status_payload = status_response.json()
    assert status_payload["kind"] == "batch_recovery"
    assert status_payload["status"] == "queued"
    assert status_payload["request_payload"]["images"] == ["upload://img-2"]
    assert status_payload["result_payload"]["recovery_report"]["status"] == "queued"
    assert status_payload["result_payload"]["recovery_report"]["initial_report_immutable"] is True

    report_response = client.get(f"/api/v1/jobs/{recovery_job_id}/recovery-report")
    assert report_response.status_code == 200
    report = report_response.json()["report"]
    assert report["original_job_id"] == original_job_id
    assert report["recovery_is_real_georeferencing_job"] is True

    graph_response = client.get(f"/api/v1/jobs/{recovery_job_id}/recovery-graph")
    assert graph_response.status_code == 200
    assert recovery_job_id in graph_response.json()["graph"]["nodes"]

    artifacts_response = client.get(f"/api/v1/jobs/{recovery_job_id}/artifacts")
    assert artifacts_response.status_code == 200
    artifact_names = {item["name"] for item in artifacts_response.json()["artifacts"]}
    assert {"recovery_plan.json", "recovery_graph.json"}.issubset(artifact_names)
