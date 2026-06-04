from __future__ import annotations

import shutil
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.runtime import runtime_capabilities

router = APIRouter(prefix="/api/v1/runtime", tags=["runtime"])


class RuntimeCapabilitiesResponse(BaseModel):
    capabilities: dict[str, object]


class RuntimeCleanupRequest(BaseModel):
    uploads: bool = True
    artifacts: bool = True
    reference_indexes: bool = False


class RuntimeCleanupResponse(BaseModel):
    removed_paths: list[str]
    removed_files: int
    removed_bytes: int
    preserved_paths: list[str]


def _directory_size(path: Path) -> tuple[int, int]:
    files = 0
    size = 0
    if not path.exists():
        return files, size
    for item in path.rglob("*"):
        if item.is_file():
            files += 1
            try:
                size += item.stat().st_size
            except OSError:
                continue
    return files, size


def _clear_directory_contents(path: Path) -> tuple[int, int]:
    files, size = _directory_size(path)
    if path.exists():
        for item in path.iterdir():
            if item.is_dir():
                shutil.rmtree(item, ignore_errors=True)
            else:
                item.unlink(missing_ok=True)
    path.mkdir(parents=True, exist_ok=True)
    return files, size


@router.get("/capabilities", response_model=RuntimeCapabilitiesResponse)
def get_runtime_capabilities() -> RuntimeCapabilitiesResponse:
    return RuntimeCapabilitiesResponse(capabilities=runtime_capabilities().to_json())


@router.post("/cleanup", response_model=RuntimeCleanupResponse)
def cleanup_runtime_data(
    payload: RuntimeCleanupRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> RuntimeCleanupResponse:
    """Remove uploads e artefatos volumosos sem apagar MBTiles, jobs ou índices por padrão."""

    targets: list[Path] = []
    if payload.uploads:
        targets.append(settings.upload_dir)
    if payload.artifacts:
        targets.append(settings.artifact_dir)
    if payload.reference_indexes:
        targets.append(settings.workdir / "reference_indexes")

    removed_paths: list[str] = []
    removed_files = 0
    removed_bytes = 0
    for target in targets:
        files, size = _clear_directory_contents(target)
        removed_paths.append(str(target))
        removed_files += files
        removed_bytes += size

    # Garante que os diretórios essenciais continuem existindo após a limpeza.
    settings.ensure_directories()
    (settings.workdir / "reference_indexes").mkdir(parents=True, exist_ok=True)

    return RuntimeCleanupResponse(
        removed_paths=removed_paths,
        removed_files=removed_files,
        removed_bytes=removed_bytes,
        preserved_paths=[
            str(settings.mbtiles_dir),
            str(settings.job_repository_dir),
            str(settings.workdir / "location_search_prior_gpkg"),
        ],
    )


__all__ = ["router"]
