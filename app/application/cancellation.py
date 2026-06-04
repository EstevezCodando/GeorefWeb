from __future__ import annotations

from dataclasses import dataclass


class OperationCancelledError(RuntimeError):
    """Erro controlado para cancelamento cooperativo de jobs longos."""


@dataclass(slots=True)
class CancellationToken:
    """Token simples para interromper processamento entre etapas seguras."""

    _cancel_requested: bool = False

    @property
    def cancel_requested(self) -> bool:
        return self._cancel_requested

    def cancel(self) -> None:
        self._cancel_requested = True

    def throw_if_cancelled(self, phase: str) -> None:
        if self._cancel_requested:
            msg = f"Operação cancelada antes da fase: {phase}."
            raise OperationCancelledError(msg)


__all__ = ["CancellationToken", "OperationCancelledError"]
