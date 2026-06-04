from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from threading import Event, Thread
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core._payload_utils import metadata_value as _metadata_value
from app.core._payload_utils import tile_kind as _tile_kind
from app.core.config import Settings, get_settings
from app.core.reference_sources import get_reference_source
from app.core.tiling.math import xyz_to_tms_y
from app.core.tiling.persistent_cache import (
    PersistentTileCacheProgress,
    PersistentTileCacheService,
    read_progress,
)
from app.core.tiling.types import TileCacheError, TileCacheRequest, TileSource
from app.domain.geometry import Bounds, bounds_to_epsg3857

router = APIRouter(prefix="/api/v1/tile-cache", tags=["tile-cache"])


class BoundsSchema(BaseModel):
    minx: float
    miny: float
    maxx: float
    maxy: float
    crs: str = "EPSG:4326"

    def to_domain(self) -> Bounds:
        return Bounds(
            minx=self.minx,
            miny=self.miny,
            maxx=self.maxx,
            maxy=self.maxy,
            crs=self.crs,
        )


class TileCacheJobRequest(BaseModel):
    source_id: str
    accepted_terms: bool
    bounds: BoundsSchema
    min_zoom: int = Field(default=15, ge=0, le=22)
    max_zoom: int = Field(default=15, ge=0, le=22)
    mbtiles_name: str | None = None
    url_template: str | None = None
    kind: str | None = None
    provider: str | None = None
    max_tiles: int = Field(default=512, ge=1)
    max_mb: float = Field(default=256.0, gt=0)
    retries: int = Field(default=2, ge=0)
    retry_until_complete: bool = True
    rate_limit_per_second: float = Field(default=2.0, ge=0)
    run_async: bool = False
    allow_demo: bool = False


class TileCacheProgressResponse(BaseModel):
    job_id: str
    mbtiles_path: str
    source_id: str
    requested_tiles: int
    downloaded_tiles: int
    failed_tiles: int
    pending_tiles: int
    skipped_tiles: int
    percent_complete: float
    complete: bool
    warnings: list[str]
    size_bytes: int = 0
    running: bool = False


class MBTilesListResponse(BaseModel):
    mbtiles: list[dict[str, object]]


SettingsDep = Annotated[Settings, Depends(get_settings)]

_RUNNING_TILE_CACHE_JOBS: set[str] = set()
_CANCEL_TILE_CACHE_JOBS: dict[str, Event] = {}


def _progress_response(
    job_id: str,
    progress: PersistentTileCacheProgress,
) -> TileCacheProgressResponse:
    return TileCacheProgressResponse(
        job_id=job_id,
        mbtiles_path=progress.mbtiles_path,
        source_id=progress.source_id,
        requested_tiles=progress.requested_tiles,
        downloaded_tiles=progress.downloaded_tiles,
        failed_tiles=progress.failed_tiles,
        pending_tiles=progress.pending_tiles,
        skipped_tiles=progress.skipped_tiles,
        percent_complete=progress.percent_complete,
        complete=progress.complete,
        warnings=list(progress.warnings),
        size_bytes=_mbtiles_size(progress.mbtiles_path),
        running=_is_tile_cache_running(job_id),
    )


def _is_tile_cache_running(job_id: str) -> bool:
    return job_id in _RUNNING_TILE_CACHE_JOBS


def _start_tile_cache_background_job(job_id: str, request: TileCacheRequest) -> None:
    if job_id in _RUNNING_TILE_CACHE_JOBS:
        return
    cancel_event = Event()
    _CANCEL_TILE_CACHE_JOBS[job_id] = cancel_event
    _RUNNING_TILE_CACHE_JOBS.add(job_id)

    def runner() -> None:
        try:
            PersistentTileCacheService().create_or_resume(
                request,
                should_cancel=cancel_event.is_set,
            )
        finally:
            _RUNNING_TILE_CACHE_JOBS.discard(job_id)
            _CANCEL_TILE_CACHE_JOBS.pop(job_id, None)

    Thread(target=runner, daemon=True).start()


def _read_or_empty_progress(
    request: TileCacheRequest,
    source_id: str,
) -> PersistentTileCacheProgress:
    path = Path(request.output_path)
    if path.exists():
        try:
            return read_progress(path, source_id=source_id)
        except (sqlite3.DatabaseError, OSError, ValueError):
            pass
    return PersistentTileCacheProgress(
        mbtiles_path=str(path),
        source_id=source_id,
        requested_tiles=0,
        downloaded_tiles=0,
        failed_tiles=0,
        pending_tiles=0,
        skipped_tiles=0,
        percent_complete=0.0,
        complete=False,
        warnings=("starting",),
    )


def _mbtiles_size(path_value: str) -> int:
    path = Path(path_value)
    return path.stat().st_size if path.exists() else 0


@router.post("/jobs", response_model=TileCacheProgressResponse, status_code=202)
def create_tile_cache_job(
    payload: TileCacheJobRequest,
    settings: SettingsDep,
) -> TileCacheProgressResponse:
    job_id = f"tile-cache-{uuid4().hex[:8]}"
    try:
        request = _request_from_payload(payload, settings)
        if payload.run_async:
            _start_tile_cache_background_job(job_id, request)
            return _progress_response(job_id, _read_or_empty_progress(request, payload.source_id))
        progress = PersistentTileCacheService().create_or_resume(request)
    except (TileCacheError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _progress_response(job_id, progress)


@router.post("/jobs/{job_id}/resume", response_model=TileCacheProgressResponse)
def resume_tile_cache_job(
    job_id: str,
    payload: TileCacheJobRequest,
    settings: SettingsDep,
) -> TileCacheProgressResponse:
    try:
        request = _request_from_payload(payload, settings)
        if payload.run_async:
            _start_tile_cache_background_job(job_id, request)
            return _progress_response(job_id, _read_or_empty_progress(request, payload.source_id))
        progress = PersistentTileCacheService().create_or_resume(request)
    except (TileCacheError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _progress_response(job_id, progress)


@router.post("/jobs/{job_id}/cancel", response_model=TileCacheProgressResponse)
def cancel_tile_cache_job(
    job_id: str,
    mbtiles_name: str,
    settings: SettingsDep,
) -> TileCacheProgressResponse:
    event = _CANCEL_TILE_CACHE_JOBS.get(job_id)
    if event is not None:
        event.set()
    path = _safe_mbtiles_path(settings, mbtiles_name)
    try:
        progress = read_progress(path)
    except (sqlite3.DatabaseError, OSError, ValueError):
        progress = PersistentTileCacheProgress(
            mbtiles_path=str(path),
            source_id="unknown",
            requested_tiles=0,
            downloaded_tiles=0,
            failed_tiles=0,
            pending_tiles=0,
            skipped_tiles=0,
            percent_complete=0.0,
            complete=False,
            warnings=("cancel_requested",),
        )
    return _progress_response(job_id, progress)


@router.get("/jobs/{job_id}/progress", response_model=TileCacheProgressResponse)
def get_tile_cache_progress(
    job_id: str,
    mbtiles_name: str,
    settings: SettingsDep,
) -> TileCacheProgressResponse:
    path = _safe_mbtiles_path(settings, mbtiles_name)
    try:
        progress = read_progress(path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (sqlite3.DatabaseError, OSError, ValueError):
        progress = PersistentTileCacheProgress(
            mbtiles_path=str(path),
            source_id="unknown",
            requested_tiles=0,
            downloaded_tiles=0,
            failed_tiles=0,
            pending_tiles=0,
            skipped_tiles=0,
            percent_complete=0.0,
            complete=False,
            warnings=("initializing",),
        )
    return _progress_response(job_id, progress)


@router.get("/mbtiles", response_model=MBTilesListResponse)
def list_mbtiles(settings: SettingsDep) -> MBTilesListResponse:
    settings.mbtiles_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for path in sorted(settings.mbtiles_dir.glob("*.mbtiles")):
        metadata = _read_mbtiles_metadata(path)
        items.append(
            {
                "name": path.name,
                "path": str(path),
                "size_bytes": path.stat().st_size,
                **metadata,
            }
        )
    return MBTilesListResponse(mbtiles=items)


@router.get("/mbtiles/{name}/metadata")
def get_mbtiles_metadata(name: str, settings: SettingsDep) -> dict[str, object]:
    path = _safe_mbtiles_path(settings, name)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"MBTiles não encontrado: {name}")
    return {
        "name": path.name,
        "path": str(path),
        "size_bytes": path.stat().st_size,
        **_read_mbtiles_metadata(path),
    }


@router.get("/mbtiles/{name}/tiles/{z}/{x}/{y}")
def get_mbtiles_tile(name: str, z: int, x: int, y: int, settings: SettingsDep) -> Response:
    path = _safe_mbtiles_path(settings, name)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"MBTiles não encontrado: {name}")
    tile_row = xyz_to_tms_y(y, z)
    with closing(sqlite3.connect(path)) as connection:
        row = connection.execute(
            "SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?",
            (z, x, tile_row),
        ).fetchone()
        content_type = _format_to_content_type(_metadata_value(connection, "format") or "png")
    if row is None:
        raise HTTPException(status_code=404, detail="Tile não encontrado no MBTiles.")
    return Response(content=bytes(row[0]), media_type=content_type)


def _request_from_payload(payload: TileCacheJobRequest, settings: Settings) -> TileCacheRequest:
    path = _safe_mbtiles_path(settings, payload.mbtiles_name or f"{payload.source_id}.mbtiles")
    source = _source_from_payload(payload)
    interval = 0.0 if payload.rate_limit_per_second <= 0 else 1.0 / payload.rate_limit_per_second
    return TileCacheRequest(
        source=source,
        bounds=payload.bounds.to_domain(),
        zoom_min=payload.min_zoom,
        zoom_max=payload.max_zoom,
        output_path=str(path),
        max_tiles=payload.max_tiles,
        max_mb=payload.max_mb,
        retries=payload.retries,
        min_interval_seconds=interval,
        user_agent="georref-saas-mbtiles-cache/0.1",
        allow_demo=payload.allow_demo,
    )


def _source_from_payload(payload: TileCacheJobRequest) -> TileSource:
    catalog = get_reference_source(payload.source_id)
    kind_value = payload.kind or (catalog.kind.value if catalog is not None else "xyz")
    url_template = payload.url_template or (catalog.url_template if catalog is not None else None)
    if not url_template:
        raise ValueError("url_template é obrigatório para fonte de cache.")
    return TileSource(
        id=payload.source_id,
        kind=_tile_kind(kind_value),
        url_template=url_template,
        accepted_terms=payload.accepted_terms,
        name=catalog.name if catalog is not None else payload.source_id,
        provider=payload.provider or (catalog.provider if catalog is not None else None),
        attribution=catalog.attribution if catalog is not None else None,
    )


def _safe_mbtiles_path(settings: Settings, name: str) -> Path:
    safe_name = name.replace("/", "_").replace("\\", "_")
    if not safe_name.endswith(".mbtiles"):
        safe_name = f"{safe_name}.mbtiles"
    return settings.mbtiles_dir / safe_name


def _read_mbtiles_metadata(path: Path) -> dict[str, object]:
    try:
        with closing(sqlite3.connect(path)) as connection:
            rows = connection.execute("SELECT name, value FROM metadata").fetchall()
            zoom_rows = connection.execute(
                "SELECT DISTINCT zoom_level FROM tiles ORDER BY zoom_level"
            ).fetchall()
    except sqlite3.Error:
        return {"metadata": {}, "zooms": [], "format": None, "bounds": None}
    metadata = {str(name): str(value) for name, value in rows}
    zooms = [int(row[0]) for row in zoom_rows]
    metadata_bounds = _parse_csv_floats(metadata.get("bounds"))
    explicit_3857 = _parse_csv_floats(metadata.get("georref:bounds_epsg3857"))
    operational_bounds = explicit_3857 or _metadata_bounds_to_epsg3857(metadata_bounds)
    return {
        "metadata": metadata,
        "zooms": zooms,
        "format": metadata.get("format"),
        "tile_crs": "EPSG:3857",
        "operational_crs": "EPSG:3857",
        "operational_bounds_crs": "EPSG:3857",
        "operational_bounds": operational_bounds,
        "bounds_epsg3857_crs": "EPSG:3857",
        "bounds_epsg3857": operational_bounds,
        "metadata_bounds_crs": "EPSG:4326",
        "metadata_bounds": metadata_bounds,
        "bounds": metadata_bounds,
        "minzoom": min(zooms) if zooms else _safe_int(metadata.get("minzoom")),
        "maxzoom": max(zooms) if zooms else _safe_int(metadata.get("maxzoom")),
    }


def _metadata_bounds_to_epsg3857(value: list[float] | None) -> list[float] | None:
    if value is None or len(value) != 4:
        return None
    try:
        bounds = Bounds(
            minx=value[0],
            miny=value[1],
            maxx=value[2],
            maxy=value[3],
            crs="EPSG:4326",
        )
        converted = bounds_to_epsg3857(bounds)
    except (ValueError, KeyError, RuntimeError):
        return None
    return [converted.minx, converted.miny, converted.maxx, converted.maxy]


def _parse_csv_floats(value: str | None) -> list[float] | None:
    if not value:
        return None
    try:
        parts = [float(part) for part in value.split(",")]
    except ValueError:
        return None
    return parts if len(parts) == 4 else None


def _safe_int(value: str | None) -> int | None:
    try:
        return None if value is None else int(value)
    except ValueError:
        return None


def _format_to_content_type(value: str) -> str:
    normalized = value.lower().strip().replace("image/", "")
    if normalized in {"jpg", "jpeg"}:
        return "image/jpeg"
    if normalized == "webp":
        return "image/webp"
    return "image/png"


__all__ = ["router"]
