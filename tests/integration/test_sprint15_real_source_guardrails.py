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


def _payload(*, accepted_terms: bool) -> dict[str, object]:
    return {
        "idempotency_key": f"sprint15-real-source-{accepted_terms}",
        "images": ["upload://img-1"],
        "reference": {
            "source_id": "google_satellite_xyz",
            "type": "xyz",
            "kind": "xyz",
            "uri": "xyz://google-satellite",
            "url_template": "https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}",
            "provider": "Google",
            "accepted_terms": accepted_terms,
        },
        "aoi": {
            "crs": "EPSG:4326",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[-48, -16], [-47, -16], [-47, -15], [-48, -15], [-48, -16]]],
            },
        },
        "config": {"mode": "balanced", "accepted_reference_terms": accepted_terms},
    }


def test_external_source_without_terms_is_rejected_before_processing(tmp_path: Path) -> None:
    client = _client(tmp_path)

    response = client.post("/api/v1/georeferencing/jobs", json=_payload(accepted_terms=False))

    assert response.status_code == 422
    assert "Aceite" in response.json()["detail"]


def test_external_source_does_not_emit_synthetic_cog_when_real_pipeline_is_unavailable(
    tmp_path: Path,
) -> None:
    client = _client(tmp_path)

    created = client.post("/api/v1/georeferencing/jobs", json=_payload(accepted_terms=True))

    assert created.status_code == 202
    job_id = created.json()["job_id"]
    job = client.get(f"/api/v1/jobs/{job_id}")
    artifacts = client.get(f"/api/v1/jobs/{job_id}/artifacts")

    assert job.status_code == 200
    assert job.json()["status"] == "failed"
    result = job.json()["result_payload"]
    assert result["artifact_origin"] == "no_synthetic_georeferencing_output"
    assert result["real_matches_count"] == 0
    assert artifacts.status_code == 200
    artifact_names = {artifact["name"] for artifact in artifacts.json()["artifacts"]}
    assert artifact_names == {"job_report.json"}