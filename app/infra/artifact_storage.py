from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.domain.jobs import ArtifactRecord


class LocalArtifactStorage:
    """Storage local de artefatos por job."""

    def __init__(self, root_dir: str | Path) -> None:
        self.root_dir = Path(root_dir)

    def job_dir(self, job_id: str) -> Path:
        return self.root_dir / job_id

    def write_json(self, job_id: str, name: str, payload: dict[str, Any]) -> ArtifactRecord:
        safe_name = self._sanitize_name(name)
        directory = self.job_dir(job_id)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / safe_name
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return ArtifactRecord(
            name=safe_name,
            uri=str(path),
            media_type="application/json",
            size_bytes=path.stat().st_size,
        )

    def write_text(self, job_id: str, name: str, content: str, media_type: str) -> ArtifactRecord:
        safe_name = self._sanitize_name(name)
        directory = self.job_dir(job_id)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / safe_name
        path.write_text(content, encoding="utf-8")
        return ArtifactRecord(
            name=safe_name,
            uri=str(path),
            media_type=media_type,
            size_bytes=path.stat().st_size,
        )

    def record_existing(self, job_id: str, name: str, media_type: str) -> ArtifactRecord:
        path = self.resolve(job_id, name)
        return ArtifactRecord(
            name=path.name,
            uri=str(path),
            media_type=media_type,
            size_bytes=path.stat().st_size,
        )

    def resolve(self, job_id: str, name: str) -> Path:
        safe_name = self._sanitize_name(name)
        path = self.job_dir(job_id) / safe_name
        try:
            path.resolve().relative_to(self.job_dir(job_id).resolve())
        except ValueError as exc:
            raise FileNotFoundError(f"Artefato fora do diretório permitido: {name}.") from exc
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"Artefato não encontrado: {safe_name}.")
        return path

    def _sanitize_name(self, name: str) -> str:
        safe = Path(name).name
        if not safe:
            raise ValueError(f"Nome de artefato inválido: {name!r}")
        return safe


__all__ = ["LocalArtifactStorage"]
