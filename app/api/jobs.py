from __future__ import annotations

import tempfile
from typing import Annotated
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.api.schemas.jobs import (
    ArtifactListResponse,
    ArtifactSchema,
    BatchRecoveryCreateRequest,
    GeoreferencingJobCreateRequest,
    JobCreateResponse,
    JobEventSchema,
    JobLogListResponse,
    JobStatusResponse,
    RecoveryGraphResponse,
    RecoveryReportResponse,
)
from app.application.jobs import JobService
from app.core._payload_utils import unlink_temp as _unlink_temp
from app.core.config import Settings, get_settings
from app.core.reference_sources import validate_reference_selection
from app.domain.jobs import JobRecord
from app.infra.artifact_storage import LocalArtifactStorage
from app.infra.job_repository import DuplicateJobError, JobNotFoundError, create_job_repository
from app.workers.celery_app import celery_app

router = APIRouter(tags=["jobs"])
class CeleryJobEnqueuer:
    """Enfileira jobs no Celery."""

    def enqueue_georeferencing_job(self, job_id: str) -> None:
        settings = get_settings()
        if settings.celery_task_always_eager:
            from app.workers.tasks import process_georeferencing_job

            process_georeferencing_job(job_id)
            return
        celery_app.send_task("app.workers.tasks.process_georeferencing_job", args=[job_id])


def get_job_service(settings: Annotated[Settings, Depends(get_settings)]) -> JobService:
    resolved_settings = settings
    repository = create_job_repository(
        backend=resolved_settings.job_repository_backend,
        directory=resolved_settings.job_repository_dir,
        database_url=str(resolved_settings.database_url),
    )
    repository.ensure_schema()
    return JobService(
        repository=repository,
        artifact_storage=LocalArtifactStorage(resolved_settings.artifact_dir),
        enqueuer=CeleryJobEnqueuer(),
        recovery_defaults=resolved_settings.recovery_defaults,
    )

JobServiceDep = Annotated[JobService, Depends(get_job_service)]


@router.post("/api/v1/georeferencing/jobs", response_model=JobCreateResponse, status_code=202)
def create_georeferencing_job(
    payload: GeoreferencingJobCreateRequest,
    service: JobServiceDep,
) -> JobCreateResponse:
    request_payload = payload.model_dump(exclude={"idempotency_key"})
    reference = dict(payload.reference)

    accepted_terms = bool(
        payload.config.get("accepted_reference_terms", False)
        or reference.get("accepted_terms", False)
    )

    valid_reference, reason = validate_reference_selection(
        reference,
        accepted_terms=accepted_terms,
    )
    if not valid_reference:
        raise HTTPException(status_code=422, detail=reason)

    request_payload["reference"] = reference
    try:
        job = service.create_georeferencing_job(
            request_payload,
            idempotency_key=payload.idempotency_key,
        )
    except DuplicateJobError as exc:
        raise HTTPException(
            status_code=409,
            detail="Job com esse idempotency_key já existe.",
        ) from exc
    return JobCreateResponse.from_domain(job)



@router.post(
    "/api/v1/jobs/{job_id}/recover-failures",
    response_model=JobCreateResponse,
    status_code=202,
)
def create_batch_recovery_job(
    job_id: str,
    payload: BatchRecoveryCreateRequest,
    service: JobServiceDep,
) -> JobCreateResponse:
    try:
        job = service.create_batch_recovery_job(job_id, config=payload.config)
    except JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Job original não encontrado.") from exc
    return JobCreateResponse.from_domain(job)


@router.post("/jobs/{job_id}/recover-failures", response_model=JobCreateResponse, status_code=202)
def create_batch_recovery_job_alias(
    job_id: str,
    payload: BatchRecoveryCreateRequest,
    service: JobServiceDep,
) -> JobCreateResponse:
    return create_batch_recovery_job(job_id, payload, service)


@router.get("/api/v1/jobs/{job_id}/recovery-report", response_model=RecoveryReportResponse)
def get_recovery_report(
    job_id: str,
    service: JobServiceDep,
) -> RecoveryReportResponse:
    _get_or_404(service, job_id)
    return RecoveryReportResponse(job_id=job_id, report=service.get_recovery_report(job_id))


@router.get("/jobs/{job_id}/recovery-report", response_model=RecoveryReportResponse)
def get_recovery_report_alias(
    job_id: str,
    service: JobServiceDep,
) -> RecoveryReportResponse:
    return get_recovery_report(job_id, service)


@router.get("/api/v1/jobs/{job_id}/recovery-graph", response_model=RecoveryGraphResponse)
def get_recovery_graph(
    job_id: str,
    service: JobServiceDep,
) -> RecoveryGraphResponse:
    _get_or_404(service, job_id)
    return RecoveryGraphResponse(job_id=job_id, graph=service.get_recovery_graph(job_id))


@router.get("/jobs/{job_id}/recovery-graph", response_model=RecoveryGraphResponse)
def get_recovery_graph_alias(
    job_id: str,
    service: JobServiceDep,
) -> RecoveryGraphResponse:
    return get_recovery_graph(job_id, service)

@router.get("/api/v1/jobs/{job_id}", response_model=JobStatusResponse)
def get_job(
    job_id: str,
    service: JobServiceDep,
) -> JobStatusResponse:
    return JobStatusResponse.from_domain(_get_or_404(service, job_id))


@router.post("/api/v1/jobs/{job_id}/cancel", response_model=JobStatusResponse)
def cancel_job(
    job_id: str,
    service: JobServiceDep,
) -> JobStatusResponse:
    try:
        job = service.request_cancel(job_id)
    except JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Job não encontrado.") from exc
    return JobStatusResponse.from_domain(job)


@router.get("/api/v1/jobs/{job_id}/artifacts", response_model=ArtifactListResponse)
def list_artifacts(
    job_id: str,
    service: JobServiceDep,
) -> ArtifactListResponse:
    job = _get_or_404(service, job_id)
    return ArtifactListResponse(
        job_id=job_id,
        artifacts=tuple(ArtifactSchema(**artifact.to_json()) for artifact in job.artifacts),
    )


@router.get("/api/v1/jobs/{job_id}/artifacts/{artifact_name}")
def download_artifact(
    job_id: str,
    artifact_name: str,
    service: JobServiceDep,
) -> FileResponse:
    job = _get_or_404(service, job_id)
    known_names = {artifact.name for artifact in job.artifacts}
    if artifact_name not in known_names:
        raise HTTPException(status_code=404, detail="Artefato não encontrado.")
    try:
        path = service.artifact_storage.resolve(job_id, artifact_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Arquivo do artefato não encontrado.") from exc
    return FileResponse(path)


@router.get("/api/v1/jobs/{job_id}/artifacts.zip")
def download_all_artifacts(
    job_id: str,
    service: JobServiceDep,
) -> FileResponse:
    job = _get_or_404(service, job_id)
    if not job.artifacts:
        raise HTTPException(status_code=404, detail="Nenhum artefato disponível para compactar.")

    temp = tempfile.NamedTemporaryFile(
        prefix=f"georref-{job_id}-artifacts-",
        suffix=".zip",
        delete=False,
    )
    temp_path = temp.name
    temp.close()

    try:
        with ZipFile(temp_path, "w", compression=ZIP_DEFLATED) as archive:
            for artifact in job.artifacts:
                try:
                    path = service.artifact_storage.resolve(job_id, artifact.name)
                except FileNotFoundError:
                    continue
                archive.write(path, arcname=artifact.name)
    except OSError as exc:
        _unlink_temp(temp_path)
        raise HTTPException(
            status_code=500,
            detail="Falha ao gerar pacote ZIP de artefatos.",
        ) from exc

    return FileResponse(
        temp_path,
        media_type="application/zip",
        filename=f"{job_id}_artifacts.zip",
        background=BackgroundTask(_unlink_temp, temp_path),
    )


@router.get("/api/v1/jobs/{job_id}/logs", response_model=JobLogListResponse)
def list_logs(
    job_id: str,
    service: JobServiceDep,
) -> JobLogListResponse:
    job = _get_or_404(service, job_id)
    return JobLogListResponse(
        job_id=job_id,
        logs=tuple(JobEventSchema(**event.to_json()) for event in job.logs),
    )


def _get_or_404(service: JobService, job_id: str) -> JobRecord:
    try:
        return service.get_job(job_id)
    except JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Job não encontrado.") from exc


__all__ = ["get_job_service", "router"]
