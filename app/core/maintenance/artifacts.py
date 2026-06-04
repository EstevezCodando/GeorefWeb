from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ExpirationResult:
    expired_count: int
    freed_bytes: int
    expired_paths: tuple[str, ...]

    def to_json(self) -> dict[str, object]:
        return {
            "expired_count": self.expired_count,
            "freed_bytes": self.freed_bytes,
            "expired_paths": list(self.expired_paths),
        }


@dataclass(frozen=True, slots=True)
class BackupResult:
    copied_count: int
    copied_bytes: int
    destination: str

    def to_json(self) -> dict[str, object]:
        return {
            "copied_count": self.copied_count,
            "copied_bytes": self.copied_bytes,
            "destination": self.destination,
        }


def expire_artifacts(
    root: Path,
    *,
    older_than_days: int,
    now: datetime | None = None,
) -> ExpirationResult:
    if not root.exists():
        return ExpirationResult(expired_count=0, freed_bytes=0, expired_paths=())
    reference = now or datetime.now(UTC)
    cutoff = reference - timedelta(days=older_than_days)
    expired: list[str] = []
    freed = 0
    for path in sorted(root.rglob("*"), reverse=True):
        if path.is_dir():
            try:
                path.rmdir()
            except OSError:
                pass
            continue
        mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
        if mtime <= cutoff:
            size = path.stat().st_size
            path.unlink()
            expired.append(str(path))
            freed += size
    return ExpirationResult(
        expired_count=len(expired),
        freed_bytes=freed,
        expired_paths=tuple(expired),
    )


def backup_directory(source: Path, destination: Path) -> BackupResult:
    destination.mkdir(parents=True, exist_ok=True)
    copied = 0
    bytes_copied = 0
    if not source.exists():
        return BackupResult(copied_count=0, copied_bytes=0, destination=str(destination))
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(source)
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        copied += 1
        bytes_copied += target.stat().st_size
    return BackupResult(
        copied_count=copied,
        copied_bytes=bytes_copied,
        destination=str(destination),
    )


__all__ = ["BackupResult", "ExpirationResult", "backup_directory", "expire_artifacts"]
