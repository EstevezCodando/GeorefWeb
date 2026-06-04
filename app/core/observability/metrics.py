from __future__ import annotations

import time
from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from app.core.observability.types import DashboardSnapshot, JsonValue, PhaseMetric, ResourceUsage
from app.core.security.redaction import sanitize_mapping
from app.domain.jobs import JobRecord, JobStatus


@dataclass(slots=True)
class MetricsCollector:
    phase_metrics: list[PhaseMetric] = field(default_factory=list)

    @contextmanager
    def measure_phase(
        self,
        phase: str,
        *,
        job_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Iterator[None]:
        start = time.perf_counter()
        status = "succeeded"
        try:
            yield
        except Exception:
            status = "error"
            raise
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self.phase_metrics.append(
                PhaseMetric(
                    phase=phase,
                    duration_ms=elapsed_ms,
                    status=status,
                    job_id=job_id,
                    metadata=sanitize_mapping(metadata or {}),
                )
            )

    def record_phase(
        self,
        phase: str,
        duration_ms: float,
        *,
        status: str = "succeeded",
        job_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PhaseMetric:
        metric = PhaseMetric(
            phase=phase,
            duration_ms=duration_ms,
            status=status,
            job_id=job_id,
            metadata=sanitize_mapping(metadata or {}),
        )
        self.phase_metrics.append(metric)
        return metric

    def snapshot(self, jobs: Sequence[JobRecord] = ()) -> DashboardSnapshot:
        status_counts = Counter(job.status.value for job in jobs)
        failure_count = sum(
            1
            for job in jobs
            if job.status in {JobStatus.FAILED, JobStatus.ERROR, JobStatus.CANCELED}
        )
        total_duration_ms = sum(metric.duration_ms for metric in self.phase_metrics)
        cost_estimate: dict[str, JsonValue] = {
            "cpu_seconds_estimated": round(total_duration_ms / 1000.0, 6),
            "gpu_seconds_estimated": 0.0,
            "billing_unit": "diagnostic-estimate",
        }
        return DashboardSnapshot(
            job_count=len(jobs),
            status_counts=dict(status_counts),
            failure_count=failure_count,
            phase_metrics=tuple(self.phase_metrics[-100:]),
            resource_usage=sample_resource_usage(),
            cost_estimate=cost_estimate,
        )


def sample_resource_usage() -> ResourceUsage:
    cpu_percent = None
    memory_rss_mb = _sample_memory_rss_mb()

    gpu_available = False
    gpu_name = None
    gpu_memory = None
    try:
        import importlib

        torch = importlib.import_module("torch")
        gpu_available = bool(torch.cuda.is_available())
        if gpu_available:
            gpu_name = str(torch.cuda.get_device_name(0))
            gpu_memory = float(torch.cuda.memory_allocated(0)) / (1024.0 * 1024.0)
    except Exception:
        gpu_available = False
    return ResourceUsage(
        cpu_percent=cpu_percent,
        memory_rss_mb=memory_rss_mb,
        gpu_available=gpu_available,
        gpu_name=gpu_name,
        gpu_memory_allocated_mb=gpu_memory,
    )


def _sample_memory_rss_mb() -> float | None:
    """Amostra RSS do processo.

    Métrica opcional neste sprint. Retorna None em ambiente mínimo/Windows
    para evitar dependência obrigatória de psutil.
    """
    return None


def emit_opentelemetry_metric(
    name: str,
    value: float,
    attributes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    # Shim testável: quando OpenTelemetry real entrar, esta função vira adaptador.
    return {
        "name": name,
        "value": value,
        "attributes": sanitize_mapping(attributes or {}),
        "emitted": True,
    }


__all__ = ["MetricsCollector", "emit_opentelemetry_metric", "sample_resource_usage"]
