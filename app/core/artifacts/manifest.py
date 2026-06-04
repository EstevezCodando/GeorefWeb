from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.core.artifacts.checksum import sha256_file


@dataclass(frozen=True, slots=True)
class ManifestArtifact:
    name: str
    path: Path
    media_type: str
    role: str

    def to_json(self) -> dict[str, str | int]:
        return {
            "name": self.name,
            "uri": str(self.path),
            "media_type": self.media_type,
            "role": self.role,
            "size_bytes": self.path.stat().st_size,
            "checksum_sha256": sha256_file(self.path),
        }


def write_artifact_manifest(
    path: str | Path,
    *,
    job_id: str,
    artifacts: tuple[ManifestArtifact, ...],
    title: str = "Georref artifact manifest",
) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "1.0.0",
        "title": title,
        "job_id": job_id,
        "created_at": datetime.now(UTC).isoformat(),
        "artifacts": [artifact.to_json() for artifact in artifacts],
    }
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return output_path


def load_manifest(path: str | Path) -> dict[str, object]:
    return dict(json.loads(Path(path).read_text(encoding="utf-8")))


__all__ = ["ManifestArtifact", "load_manifest", "write_artifact_manifest"]
