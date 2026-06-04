from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class JobKind(StrEnum):
    """Tipos de job conhecidos pelo backend."""

    GEOREFERENCE = "georeference"
    BATCH_RECOVERY = "batch_recovery"


class JobStatus(StrEnum):
    """Estados operacionais de um job assíncrono."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCEL_REQUESTED = "cancel_requested"
    CANCELED = "canceled"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class JobEvent:
    """Evento estruturado de log associado a um job."""

    phase: str
    status: str
    message: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_json(self) -> dict[str, Any]:
        return {
            "phase": self.phase,
            "status": self.status,
            "message": self.message,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> JobEvent:
        created_at_raw = payload.get("created_at")
        created_at = (
            datetime.fromisoformat(created_at_raw)
            if isinstance(created_at_raw, str)
            else datetime.now(UTC)
        )
        return cls(
            phase=str(payload["phase"]),
            status=str(payload["status"]),
            message=(str(payload["message"]) if payload.get("message") is not None else None),
            metadata=dict(payload.get("metadata") or {}),
            created_at=created_at,
        )


@dataclass(frozen=True, slots=True)
class ArtifactRecord:
    """Metadados de artefato gerado por job."""

    name: str
    uri: str
    media_type: str
    size_bytes: int
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_json(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "uri": self.uri,
            "media_type": self.media_type,
            "size_bytes": self.size_bytes,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> ArtifactRecord:
        created_at_raw = payload.get("created_at")
        created_at = (
            datetime.fromisoformat(created_at_raw)
            if isinstance(created_at_raw, str)
            else datetime.now(UTC)
        )
        return cls(
            name=str(payload["name"]),
            uri=str(payload["uri"]),
            media_type=str(payload["media_type"]),
            size_bytes=int(payload["size_bytes"]),
            created_at=created_at,
        )


@dataclass(frozen=True, slots=True)
class JobRecord:
    """Registro persistente de job, independente de framework HTTP ou fila."""

    job_id: str
    kind: JobKind
    status: JobStatus
    request_payload: dict[str, Any]
    idempotency_key: str | None = None
    result_payload: dict[str, Any] | None = None
    error_message: str | None = None
    artifacts: tuple[ArtifactRecord, ...] = field(default_factory=tuple)
    logs: tuple[JobEvent, ...] = field(default_factory=tuple)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def with_status(
        self,
        status: JobStatus,
        *,
        event: JobEvent | None = None,
        error_message: str | None = None,
        result_payload: dict[str, Any] | None = None,
    ) -> JobRecord:
        logs = self.logs + ((event,) if event is not None else ())
        return JobRecord(
            job_id=self.job_id,
            kind=self.kind,
            status=status,
            request_payload=self.request_payload,
            idempotency_key=self.idempotency_key,
            result_payload=result_payload if result_payload is not None else self.result_payload,
            error_message=error_message if error_message is not None else self.error_message,
            artifacts=self.artifacts,
            logs=logs,
            created_at=self.created_at,
            updated_at=datetime.now(UTC),
        )

    def with_artifact(
        self,
        artifact: ArtifactRecord,
        *,
        event: JobEvent | None = None,
    ) -> JobRecord:
        logs = self.logs + ((event,) if event is not None else ())
        return JobRecord(
            job_id=self.job_id,
            kind=self.kind,
            status=self.status,
            request_payload=self.request_payload,
            idempotency_key=self.idempotency_key,
            result_payload=self.result_payload,
            error_message=self.error_message,
            artifacts=(*self.artifacts, artifact),
            logs=logs,
            created_at=self.created_at,
            updated_at=datetime.now(UTC),
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "kind": self.kind.value,
            "status": self.status.value,
            "request_payload": self.request_payload,
            "idempotency_key": self.idempotency_key,
            "result_payload": self.result_payload,
            "error_message": self.error_message,
            "artifacts": [artifact.to_json() for artifact in self.artifacts],
            "logs": [event.to_json() for event in self.logs],
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> JobRecord:
        return cls(
            job_id=str(payload["job_id"]),
            kind=JobKind(str(payload["kind"])),
            status=JobStatus(str(payload["status"])),
            request_payload=dict(payload.get("request_payload") or {}),
            idempotency_key=(
                str(payload["idempotency_key"])
                if payload.get("idempotency_key") is not None
                else None
            ),
            result_payload=(
                dict(payload["result_payload"])
                if payload.get("result_payload") is not None
                else None
            ),
            error_message=(
                str(payload["error_message"])
                if payload.get("error_message") is not None
                else None
            ),
            artifacts=tuple(
                ArtifactRecord.from_json(dict(item))
                for item in payload.get("artifacts", [])
            ),
            logs=tuple(JobEvent.from_json(dict(item)) for item in payload.get("logs", [])),
            created_at=datetime.fromisoformat(str(payload["created_at"])),
            updated_at=datetime.fromisoformat(str(payload["updated_at"])),
        )


__all__ = [
    "ArtifactRecord",
    "JobEvent",
    "JobKind",
    "JobRecord",
    "JobStatus",
]
