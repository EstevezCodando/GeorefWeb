from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.maintenance.artifacts import backup_directory, expire_artifacts
from app.core.observability.metrics import MetricsCollector, emit_opentelemetry_metric

router = APIRouter(prefix="/api/v1/ops", tags=["operations"])
_COLLECTOR = MetricsCollector()


class DashboardResponse(BaseModel):
    dashboard: dict[str, Any]


class ExpireArtifactsResponse(BaseModel):
    expired_count: int
    freed_bytes: int
    expired_paths: list[str]


class BackupResponse(BaseModel):
    copied_count: int
    copied_bytes: int
    destination: str


@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard() -> DashboardResponse:
    if not _COLLECTOR.phase_metrics:
        _COLLECTOR.record_phase("dashboard_snapshot", 1.0, status="succeeded")
    snapshot = _COLLECTOR.snapshot(())
    return DashboardResponse(dashboard=snapshot.to_json())


@router.get("/metrics")
def get_metrics() -> dict[str, Any]:
    snapshot = _COLLECTOR.snapshot(())
    event = emit_opentelemetry_metric(
        "georref.jobs.total",
        float(snapshot.job_count),
        {"source": "ops_metrics", "token": "must-not-leak"},
    )
    return {"snapshot": snapshot.to_json(), "otel_event": event}


@router.post("/artifacts/expire", response_model=ExpireArtifactsResponse)
def expire_old_artifacts(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ExpireArtifactsResponse:
    result = expire_artifacts(
        settings.artifact_dir,
        older_than_days=settings.artifact_retention_days,
    )
    return ExpireArtifactsResponse(
        expired_count=result.expired_count,
        freed_bytes=result.freed_bytes,
        expired_paths=list(result.expired_paths),
    )


@router.post("/backups", response_model=BackupResponse)
def create_backup(settings: Annotated[Settings, Depends(get_settings)]) -> BackupResponse:
    result = backup_directory(settings.artifact_dir, settings.backup_dir / "artifacts")
    return BackupResponse(
        copied_count=result.copied_count,
        copied_bytes=result.copied_bytes,
        destination=result.destination,
    )


__all__ = ["router"]