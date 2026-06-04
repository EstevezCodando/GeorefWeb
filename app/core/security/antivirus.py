from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AntivirusScanResult:
    enabled: bool
    clean: bool
    engine: str
    message: str

    def to_json(self) -> dict[str, object]:
        return {
            "enabled": self.enabled,
            "clean": self.clean,
            "engine": self.engine,
            "message": self.message,
        }


class OptionalAntivirusScanner:
    def __init__(self, *, enabled: bool = False, engine: str = "disabled") -> None:
        self.enabled = enabled
        self.engine = engine

    def scan_file(self, path: Path) -> AntivirusScanResult:
        if not self.enabled:
            return AntivirusScanResult(
                enabled=False,
                clean=True,
                engine=self.engine,
                message="Antivírus opcional desabilitado.",
            )
        if not path.exists():
            return AntivirusScanResult(
                enabled=True,
                clean=False,
                engine=self.engine,
                message="Arquivo inexistente para varredura.",
            )
        # Hook seguro para ClamAV ou serviço externo futuro.
        return AntivirusScanResult(
            enabled=True,
            clean=True,
            engine=self.engine,
            message="Varredura opcional simulada sem assinatura maliciosa.",
        )


__all__ = ["AntivirusScanResult", "OptionalAntivirusScanner"]
