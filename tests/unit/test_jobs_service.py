from __future__ import annotations

from pathlib import Path

from app.application.jobs import JobService
from app.domain.jobs import JobStatus
from app.infra.artifact_storage import LocalArtifactStorage
from app.infra.job_repository import JsonJobRepository
from app.workers.tasks import process_georeferencing_job_with_repositories


class SyncEnqueuer:
    def __init__(self, repository: JsonJobRepository, storage: LocalArtifactStorage) -> None:
        self.repository = repository
        self.storage = storage
        self.enqueued: list[str] = []

    def enqueue_georeferencing_job(self, job_id: str) -> None:
        self.enqueued.append(job_id)
        process_georeferencing_job_with_repositories(job_id, self.repository, self.storage)


def test_job_lifecycle_succeeds_and_creates_artifact(tmp_path: Path) -> None:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    enqueuer = SyncEnqueuer(repository, storage)
    service = JobService(repository, storage, enqueuer)

    job = service.create_georeferencing_job(
        {
            "images": ["upload://img-1"],
            "reference": {"type": "raster"},
            "config": {"allow_synthetic_demo": True},
        },
        idempotency_key="smoke-key-0001",
    )
    stored = service.get_job(job.job_id)

    assert enqueuer.enqueued == [job.job_id]
    assert stored.status == JobStatus.SUCCEEDED
    assert stored.result_payload is not None
    assert stored.result_payload["images_received"] == 1
    artifact_names = {artifact.name for artifact in stored.artifacts}
    assert {
        "georeferenced_output.cog.tif",
        "gcps_matches.geojson",
        "gcps_matches.gpkg",
        "cog_validation.json",
        "stac_item.json",
        "artifact_manifest.json",
        "job_report.json",
    }.issubset(artifact_names)
    assert storage.resolve(job.job_id, "job_report.json").exists()
    assert storage.resolve(job.job_id, "artifact_manifest.json").exists()
    assert any(event.phase == "worker_finish" for event in stored.logs)


def test_idempotency_key_returns_existing_job(tmp_path: Path) -> None:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    service = JobService(repository, storage, None)

    first = service.create_georeferencing_job({"images": []}, idempotency_key="same-key-0001")
    second = service.create_georeferencing_job(
        {"images": ["other"]},
        idempotency_key="same-key-0001",
    )

    assert second.job_id == first.job_id
    assert second.request_payload == {"images": []}


def test_cancel_queued_job(tmp_path: Path) -> None:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    service = JobService(repository, storage, None)

    job = service.create_georeferencing_job({"images": []})
    canceled = service.request_cancel(job.job_id)

    assert canceled.status == JobStatus.CANCEL_REQUESTED
    assert canceled.logs[-1].phase == "cancel_request"


def test_worker_respects_cancel_before_start(tmp_path: Path) -> None:
    repository = JsonJobRepository(tmp_path / "jobs")
    storage = LocalArtifactStorage(tmp_path / "artifacts")
    service = JobService(repository, storage, None)

    job = service.create_georeferencing_job({"images": []})
    service.request_cancel(job.job_id)
    result = process_georeferencing_job_with_repositories(job.job_id, repository, storage)
    stored = service.get_job(job.job_id)

    assert result["status"] == JobStatus.CANCELED.value
    assert stored.status == JobStatus.CANCELED
    assert stored.artifacts == ()
