from __future__ import annotations

from pathlib import Path

from app.api.jobs import get_job_service
from app.application.jobs import JobService
from app.domain.jobs import JobStatus
from app.infra.artifact_storage import LocalArtifactStorage
from app.infra.job_repository import JsonJobRepository
from app.main import create_app
from fastapi.testclient import TestClient


def _client_and_service(tmp_path: Path) -> tuple[TestClient, JobService, JsonJobRepository]:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    service = JobService(repository, storage, None)
    app = create_app()
    app.dependency_overrides[get_job_service] = lambda: service
    return TestClient(app), service, repository


def test_recovery_without_seed_fails_and_writes_non_empty_artifacts(tmp_path: Path) -> None:
    client, service, repository = _client_and_service(tmp_path)
    original = service.create_georeferencing_job(
        {"images": ["upload://single"], "reference": {"source_id": "google_satellite_xyz"}}
    )
    repository.save(
        original.with_status(
            JobStatus.FAILED,
            result_payload={"artifact_origin": "no_synthetic_georeferencing_output"},
        )
    )

    response = client.post(f"/api/v1/jobs/{original.job_id}/recover-failures", json={"config": {}})

    assert response.status_code == 202
    assert response.json()["status"] == "failed"
    recovery_job_id = response.json()["job_id"]
    status = client.get(f"/api/v1/jobs/{recovery_job_id}")
    artifacts = client.get(f"/api/v1/jobs/{recovery_job_id}/artifacts")
    assert status.json()["error_message"] is not None
    assert status.json()["result_payload"]["recovery_report"]["reason"] == "no_eligible_seed_images"
    assert all(item["size_bytes"] > 0 for item in artifacts.json()["artifacts"])


def test_ui_exposes_mbtiles_progress_and_recovery_guard() -> None:
    response = TestClient(create_app()).get("/ui/")

    assert response.status_code == 200
    assert "tile-cache-progress-detail" in response.text
    assert "Cache MBTiles inativo" in response.text
    assert "Recuperação por propagação exige lote" in response.text
    assert 'id="cache-mbtiles"' in response.text


def test_recovery_batch_without_success_seed_fails(tmp_path: Path) -> None:
    client, service, repository = _client_and_service(tmp_path)
    original = service.create_georeferencing_job(
        {
            "images": ["upload://img1", "upload://img2"],
            "reference": {"source_id": "google_satellite_xyz"},
        }
    )
    repository.save(
        original.with_status(
            JobStatus.FAILED,
            result_payload={
                "success_count": 0,
                "failure_count": 2,
                "per_image_results": [
                    {"image_index": 1, "status": "failed"},
                    {"image_index": 2, "status": "failed"},
                ],
            },
        )
    )

    response = client.post(f"/api/v1/jobs/{original.job_id}/recover-failures", json={"config": {}})

    assert response.status_code == 202
    assert response.json()["status"] == "failed"
    recovery_job_id = response.json()["job_id"]
    status = client.get(f"/api/v1/jobs/{recovery_job_id}")
    report = status.json()["result_payload"]["recovery_report"]
    assert report["status"] == "failed"
    assert report["reason"] == "no_eligible_seed_images"
    assert report["eligible_seed_count"] == 0
    assert report["failed_image_count"] == 2
