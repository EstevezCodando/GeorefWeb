from __future__ import annotations

from datetime import UTC, datetime


def phase_log(phase: str, status: str, **metrics: object) -> dict[str, object]:
    """Cria log JSON-serializável de fase do pipeline."""
    payload: dict[str, object] = {
        "phase": phase,
        "status": status,
        "timestamp": datetime.now(UTC).isoformat(),
    }
    for key, value in metrics.items():
        if value is None:
            continue
        if isinstance(value, str | int | float | bool):
            payload[key] = value
        else:
            payload[key] = str(value)
    return payload
