from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.security.antivirus import OptionalAntivirusScanner
from app.core.security.limits import enforce_upload_size

router = APIRouter(prefix="/api/v1/uploads", tags=["uploads"])

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9_.-]+")
_ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/geotiff",
    "application/octet-stream",
}


class UploadImageResponse(BaseModel):
    upload_id: str = Field(description="Identificador interno do upload")
    asset_uri: str = Field(description="URI serializável para uso em jobs")
    filename: str
    content_type: str
    size_bytes: int


def _safe_filename(filename: str) -> str:
    name = Path(filename).name.strip() or "image"
    return _SAFE_NAME_RE.sub("_", name)


@router.post("/images", response_model=UploadImageResponse, status_code=201)
async def upload_image(
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File()],
) -> UploadImageResponse:
    content_type = file.content_type or "application/octet-stream"
    if content_type not in _ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Formato não suportado. Envie JPG, PNG, TIFF ou GeoTIFF.",
        )

    upload_id = uuid.uuid4().hex
    safe_name = _safe_filename(file.filename or "image")
    upload_dir = settings.upload_dir / "images" / upload_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    destination = upload_dir / safe_name

    size = 0
    max_size_bytes = settings.max_upload_size_mb * 1024 * 1024
    too_large_error: RuntimeError | None = None

    with destination.open("wb") as output:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            try:
                enforce_upload_size(size, max_size_bytes)
            except RuntimeError as exc:
                too_large_error = exc
                break
            output.write(chunk)

    if too_large_error is not None:
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=413, detail=str(too_large_error)) from too_large_error

    if size == 0:
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Arquivo vazio.")

    scan = OptionalAntivirusScanner(enabled=settings.antivirus_enabled).scan_file(destination)
    if not scan.clean:
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=scan.message)

    return UploadImageResponse(
        upload_id=upload_id,
        asset_uri=f"upload://{upload_id}",
        filename=safe_name,
        content_type=content_type,
        size_bytes=size,
    )


__all__ = ["UploadImageResponse", "router"]
