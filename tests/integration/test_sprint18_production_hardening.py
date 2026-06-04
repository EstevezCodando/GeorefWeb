from __future__ import annotations

from pathlib import Path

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


def _client(tmp_path: Path) -> TestClient:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    service = JobService(repository, storage, SyncEnqueuer(repository, storage))
    app = create_app()
    app.dependency_overrides[get_job_service] = lambda: service
    return TestClient(app)


def test_runtime_capabilities_expose_production_defaults() -> None:
    client = TestClient(create_app())

    response = client.get("/api/v1/runtime/capabilities")

    assert response.status_code == 200
    capabilities = response.json()["capabilities"]
    assert capabilities["production_hardening_enabled"] is True
    assert capabilities["synthetic_demo_enabled"] is False
    assert capabilities["demo_indexes_enabled"] is False


def test_legacy_synthetic_artifacts_are_blocked_without_explicit_demo(tmp_path: Path) -> None:
    client = _client(tmp_path)

    created = client.post(
        "/api/v1/georeferencing/jobs",
        json={"images": ["upload://img-1"], "reference": {"type": "raster", "uri": "asset://ref"}},
    )

    assert created.status_code == 202
    job_id = created.json()["job_id"]
    status = client.get(f"/api/v1/jobs/{job_id}")
    artifacts = client.get(f"/api/v1/jobs/{job_id}/artifacts")

    assert status.status_code == 200
    assert status.json()["status"] == "failed"
    assert status.json()["result_payload"]["artifact_origin"] == "blocked_synthetic_demo"
    artifact_names = {artifact["name"] for artifact in artifacts.json()["artifacts"]}
    assert artifact_names == {"job_report.json"}


def test_synthetic_demo_can_be_enabled_per_job(tmp_path: Path) -> None:
    client = _client(tmp_path)

    created = client.post(
        "/api/v1/georeferencing/jobs",
        json={
            "images": ["upload://img-1"],
            "reference": {"type": "raster", "uri": "asset://ref"},
            "config": {"allow_synthetic_demo": True},
        },
    )

    assert created.status_code == 202
    job_id = created.json()["job_id"]
    status = client.get(f"/api/v1/jobs/{job_id}")
    artifacts = client.get(f"/api/v1/jobs/{job_id}/artifacts")

    assert status.json()["status"] == "succeeded"
    assert status.json()["result_payload"]["artifact_origin"] == "synthetic_demo_sprint6"
    artifact_names = {artifact["name"] for artifact in artifacts.json()["artifacts"]}
    assert "georeferenced_output.cog.tif" in artifact_names


def test_demo_location_index_is_blocked_by_default() -> None:
    client = TestClient(create_app())

    response = client.post(
        "/api/v1/location-search/indexes",
        json={"index_id": "demo-blocked", "mode": "demo"},
    )

    assert response.status_code == 422
    assert "demo" in response.json()["detail"].lower()
