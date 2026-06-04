from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.domain.jobs import JobRecord, JobStatus


class GeoreferencingJobCreateRequest(BaseModel):
    """Contrato provisório de criação de job para o Sprint 5."""

    model_config = ConfigDict(extra="forbid")

    images: tuple[str, ...] = Field(default_factory=tuple)
    reference: dict[str, Any] = Field(default_factory=dict)
    aoi: dict[str, Any] | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)


class JobCreateResponse(BaseModel):
    job_id: str
    status: JobStatus

    @classmethod
    def from_domain(cls, job: JobRecord) -> JobCreateResponse:
        return cls(job_id=job.job_id, status=job.status)


class ArtifactSchema(BaseModel):
    name: str
    uri: str
    media_type: str
    size_bytes: int
    created_at: datetime


class JobEventSchema(BaseModel):
    phase: str
    status: str
    message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class JobStatusResponse(BaseModel):
    job_id: str
    kind: str
    status: JobStatus
    request_payload: dict[str, Any]
    result_payload: dict[str, Any] | None = None
    error_message: str | None = None
    artifacts: tuple[ArtifactSchema, ...]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, job: JobRecord) -> JobStatusResponse:
        return cls(
            job_id=job.job_id,
            kind=job.kind.value,
            status=job.status,
            request_payload=job.request_payload,
            result_payload=job.result_payload,
            error_message=job.error_message,
            artifacts=tuple(ArtifactSchema(**artifact.to_json()) for artifact in job.artifacts),
            created_at=job.created_at,
            updated_at=job.updated_at,
        )


class ArtifactListResponse(BaseModel):
    job_id: str
    artifacts: tuple[ArtifactSchema, ...]


class JobLogListResponse(BaseModel):
    job_id: str
    logs: tuple[JobEventSchema, ...]


class BatchRecoveryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: dict[str, Any] = Field(default_factory=dict)


class RecoveryReportResponse(BaseModel):
    job_id: str
    report: dict[str, Any]


class RecoveryGraphResponse(BaseModel):
    job_id: str
    graph: dict[str, Any]


__all__ = [
    "ArtifactListResponse",
    "ArtifactSchema",
    "BatchRecoveryCreateRequest",
    "GeoreferencingJobCreateRequest",
    "JobCreateResponse",
    "JobEventSchema",
    "JobLogListResponse",
    "JobStatusResponse",
    "RecoveryGraphResponse",
    "RecoveryReportResponse",
]
