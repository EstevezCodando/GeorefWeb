from __future__ import annotations

from dataclasses import dataclass

from app.core.tiling.types import TileSource


@dataclass(frozen=True, slots=True)
class SourceAuditFinding:
    source_id: str
    severity: str
    code: str
    message: str

    def to_json(self) -> dict[str, str]:
        return {
            "source_id": self.source_id,
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
        }


def audit_tile_source(source: TileSource) -> tuple[SourceAuditFinding, ...]:
    findings: list[SourceAuditFinding] = []
    if not source.accepted_terms:
        findings.append(
            SourceAuditFinding(
                source_id=source.id,
                severity="error",
                code="terms_not_accepted",
                message="Fonte externa sem aceite/licença declarados.",
            )
        )
    provider = (source.provider or source.id).lower()
    if "google" in provider or "bing" in provider:
        if not source.api_key:
            findings.append(
                SourceAuditFinding(
                    source_id=source.id,
                    severity="error",
                    code="commercial_satellite_without_user_key",
                    message="Google/Bing exigem chave/licença própria e termos aceitos.",
                )
            )
    if not source.attribution:
        findings.append(
            SourceAuditFinding(
                source_id=source.id,
                severity="warning",
                code="missing_attribution",
                message="A fonte não possui atribuição informada.",
            )
        )
    return tuple(findings)


__all__ = ["SourceAuditFinding", "audit_tile_source"]
