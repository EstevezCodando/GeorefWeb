from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

JsonValue = None | bool | int | float | str | list["JsonValue"] | dict[str, "JsonValue"]
JsonObject = dict[str, JsonValue]


@dataclass(frozen=True, slots=True)
class PhaseMetric:
    phase: str
    duration_ms: float
    status: str
    job_id: str | None = None
    metadata: JsonObject = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_json(self) -> JsonObject:
        return {
            "phase": self.phase,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "job_id": self.job_id,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class ResourceUsage:
    cpu_percent: float | None
    memory_rss_mb: float | None
    gpu_available: bool
    gpu_name: str | None = None
    gpu_memory_allocated_mb: float | None = None

    def to_json(self) -> JsonObject:
        return {
            "cpu_percent": self.cpu_percent,
            "memory_rss_mb": self.memory_rss_mb,
            "gpu_available": self.gpu_available,
            "gpu_name": self.gpu_name,
            "gpu_memory_allocated_mb": self.gpu_memory_allocated_mb,
        }


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    job_count: int
    status_counts: dict[str, int]
    failure_count: int
    phase_metrics: tuple[PhaseMetric, ...]
    resource_usage: ResourceUsage
    cost_estimate: JsonObject

    def to_json(self) -> JsonObject:
        return {
            "job_count": self.job_count,
            "status_counts": {key: int(value) for key, value in self.status_counts.items()},
            "failure_count": self.failure_count,
            "phase_metrics": [metric.to_json() for metric in self.phase_metrics],
            "resource_usage": self.resource_usage.to_json(),
            "cost_estimate": self.cost_estimate,
        }
