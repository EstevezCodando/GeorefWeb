from __future__ import annotations

import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal, cast
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app.application.location_search import (
    BatchLocationSearchResult,
    LocationSearchRegistry,
    MBTilesIndexRequest,
    RealIndexRequest,
    get_location_search_registry,
)
from app.core._payload_utils import unlink_temp as _unlink_temp
from app.core.auto_aoi import AutoAoiMode, AutoAoiPolicy, default_auto_aoi_policy
from app.core.config import Settings, get_settings
from app.core.reference_sources import get_reference_source
from app.domain.geometry import Bounds

router = APIRouter(tags=["location-search"])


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


def _default_auto_aoi_artifact_formats() -> list[Literal["geojson", "gpkg"]]:
    return ["geojson", "gpkg"]


class BuildReferenceIndexRequest(BaseModel):
    index_id: str | None = Field(default=None, description="Identificador do índice preparado.")
    mode: Literal["demo", "real"] = "real"
    source_id: str | None = None
    kind: str | None = None
    url_template: str | None = None
    provider: str | None = None
    accepted_terms: bool = False
    bounds: BoundsSchema | None = None
    zoom: int = Field(default=12, ge=0, le=22)
    max_tiles: int = Field(default=128, ge=1, le=10_000)
    allow_demo: bool = False


class BuildMBTilesIndexRequest(BaseModel):
    index_id: str | None = None
    mbtiles_name: str
    zoom: int = Field(default=12, ge=0, le=22)
    source_id: str = "mbtiles-local"
    max_patches: int = Field(default=100_000, ge=1)


class BatchLocationSearchJobRequest(BaseModel):
    index_id: str
    query_asset_uris: list[str]
    max_candidates_per_image: int = Field(default=20, ge=1, le=200)
    cluster_distance_meters: float = Field(default=5_000.0, gt=0)
    min_images_supporting_cluster: int = Field(default=2, ge=1)
    search_bounds: BoundsSchema | None = None
    previous_gpkg_name: str | None = None
    previous_gpkg_mode: str = Field(default="ignore", pattern="^(ignore|reuse|update)$")


class BatchLocationSearchJobResponse(BaseModel):
    job_id: str
    index_id: str
    images: list[dict[str, object]]
    clusters: list[dict[str, object]]
    outliers: list[dict[str, object]]
    artifacts: list[str]


class AutoAoiPreviewRequest(BaseModel):
    mode: AutoAoiMode = "balanced"
    original_aoi: BoundsSchema | None = None
    buffer_percent: float | None = Field(default=None, ge=0.0)
    min_buffer_m: float | None = Field(default=None, ge=0.0)
    max_buffer_m: float | None = Field(default=None, ge=0.0)
    min_score_visual: float | None = Field(default=None, ge=0.0, le=1.0)
    min_score_total: float | None = Field(default=None, ge=0.0, le=1.0)
    min_rank_gap: float | None = Field(default=None, ge=0.0)
    top_k_union: int | None = Field(default=None, ge=1, le=20)
    max_auto_aoi_area_ratio: float | None = Field(default=None, gt=0.0, le=1.0)
    clamp_to_original_aoi: bool | None = None
    prefer_consensus_candidate: bool | None = None
    fallback_to_original_aoi: bool | None = None
    export_artifacts: bool = False
    artifact_formats: list[Literal["geojson", "gpkg"]] = Field(
        default_factory=_default_auto_aoi_artifact_formats
    )

    def to_policy(self) -> AutoAoiPolicy:
        base = default_auto_aoi_policy(self.mode)
        return AutoAoiPolicy(
            mode=self.mode,
            buffer_percent=base.buffer_percent
            if self.buffer_percent is None
            else self.buffer_percent,
            min_buffer_m=base.min_buffer_m if self.min_buffer_m is None else self.min_buffer_m,
            max_buffer_m=base.max_buffer_m if self.max_buffer_m is None else self.max_buffer_m,
            min_score_visual=base.min_score_visual
            if self.min_score_visual is None
            else self.min_score_visual,
            min_score_total=base.min_score_total
            if self.min_score_total is None
            else self.min_score_total,
            min_rank_gap=base.min_rank_gap if self.min_rank_gap is None else self.min_rank_gap,
            top_k_union=base.top_k_union if self.top_k_union is None else self.top_k_union,
            max_auto_aoi_area_ratio=base.max_auto_aoi_area_ratio
            if self.max_auto_aoi_area_ratio is None
            else self.max_auto_aoi_area_ratio,
            clamp_to_original_aoi=base.clamp_to_original_aoi
            if self.clamp_to_original_aoi is None
            else self.clamp_to_original_aoi,
            prefer_consensus_candidate=base.prefer_consensus_candidate
            if self.prefer_consensus_candidate is None
            else self.prefer_consensus_candidate,
            fallback_to_original_aoi=base.fallback_to_original_aoi
            if self.fallback_to_original_aoi is None
            else self.fallback_to_original_aoi,
        )


class AutoAoiPreviewResponse(BaseModel):
    job_id: str
    index_id: str
    mode: AutoAoiMode
    policy: dict[str, object]
    original_aoi: dict[str, object]
    summary: dict[str, object]
    decisions: list[dict[str, object]]
    artifacts: list[str] = Field(default_factory=list)


class BuildReferenceIndexResponse(BaseModel):
    index_id: str
    status: str
    patch_count: int
    descriptor_dimension: int
    cost_estimate: str
    index_kind: str = "real_tile_index"
    real_reference_index: bool = False
    artifacts: list[str] = Field(default_factory=list)


class ReferenceIndexCatalogItem(BaseModel):
    index_id: str
    status: str
    patch_count: int
    descriptor_dimension: int
    index_kind: str
    real_reference_index: bool
    source_id: str
    artifacts: list[str] = Field(default_factory=list)


class LocationSearchJobRequest(BaseModel):
    index_id: str
    query_kind: str = "brasilia"
    query_asset_uri: str | None = None
    max_candidates: int = 5
    search_bounds: BoundsSchema | None = None
    allow_demo: bool = False


class LocationSearchJobResponse(BaseModel):
    index_id: str
    status: str
    candidates: list[dict[str, object]]
    cost_estimate: str
    used_precomputed_index: bool
    rendered_whole_brazil: bool
    cache_hits: int
    cache_misses: int
    index_kind: str = "demo"
    real_reference_index: bool = False


def get_registry(settings: Annotated[Settings, Depends(get_settings)]) -> LocationSearchRegistry:
    return get_location_search_registry(
        settings.workdir / "reference_indexes",
        upload_dir=settings.upload_dir,
    )


RegistryDep = Annotated[LocationSearchRegistry, Depends(get_registry)]


@router.post("/api/v1/location-search/indexes", response_model=BuildReferenceIndexResponse)
def build_reference_index(
    payload: BuildReferenceIndexRequest,
    registry: RegistryDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> BuildReferenceIndexResponse:
    try:
        if payload.mode == "demo":
            if not settings.enable_demo_indexes and not payload.allow_demo:
                raise ValueError(
                    "Índices demo/fixture estão desabilitados. Use mode='real' ou habilite "
                    "GEORREF_ENABLE_DEMO_INDEXES somente em testes."
                )
            index = registry.build_fixture_index(payload.index_id)
            cost = "demo: índice fixture preparado uma vez e reutilizável"
        else:
            real_request = _real_request_from_payload(payload)
            index = registry.build_real_tile_index(index_id=payload.index_id, request=real_request)
            cost = _real_index_cost(len(index.patches), payload.max_tiles)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return BuildReferenceIndexResponse(
        index_id=index.index_id,
        status=index.status.value,
        patch_count=len(index.patches),
        descriptor_dimension=index.descriptor_dimension,
        cost_estimate=cost,
        index_kind=index.index_kind,
        real_reference_index=index.real_reference_index,
        artifacts=_index_artifacts(registry, index.index_id),
    )


@router.post(
    "/api/v1/location-search/indexes/from-mbtiles",
    response_model=BuildReferenceIndexResponse,
)
def build_reference_index_from_mbtiles(
    payload: BuildMBTilesIndexRequest,
    registry: RegistryDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> BuildReferenceIndexResponse:
    safe_name = Path(payload.mbtiles_name).name
    if not safe_name:
        raise HTTPException(status_code=422, detail="mbtiles_name inválido.")
    mbtiles_path = settings.mbtiles_dir / safe_name
    try:
        mbtiles_path.resolve().relative_to(settings.mbtiles_dir.resolve())
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail="mbtiles_name fora do diretório permitido."
        ) from exc
    try:
        index = registry.build_mbtiles_index(
            index_id=payload.index_id,
            request=MBTilesIndexRequest(
                mbtiles_path=mbtiles_path,
                zoom=payload.zoom,
                source_id=payload.source_id,
                max_patches=payload.max_patches,
            ),
        )
    except MemoryError as exc:
        raise HTTPException(
            status_code=507,
            detail=(
                "Memória insuficiente para criar o índice visual. "
                "Reduza a AOI, reduza max_patches ou use somente escalas menores."
            ),
        ) from exc
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return BuildReferenceIndexResponse(
        index_id=index.index_id,
        status=index.status.value,
        patch_count=len(index.patches),
        descriptor_dimension=index.descriptor_dimension,
        cost_estimate=f"índice MBTiles local com {len(index.patches)} patches",
        index_kind=index.index_kind,
        real_reference_index=index.real_reference_index,
        artifacts=_index_artifacts(registry, index.index_id),
    )


@router.get("/api/v1/location-search/indexes")
def list_location_search_indexes(registry: RegistryDep) -> dict[str, object]:
    indexes = registry.list_indexes()
    return {
        "items": [
            ReferenceIndexCatalogItem(
                index_id=index.index_id,
                status=index.status.value,
                patch_count=len(index.patches),
                descriptor_dimension=index.descriptor_dimension,
                index_kind=index.index_kind,
                real_reference_index=index.real_reference_index,
                source_id=index.source_id,
                artifacts=_index_artifacts(registry, index.index_id),
            ).model_dump()
            for index in indexes
        ]
    }


@router.get("/api/v1/location-search/indexes/{index_id}/artifacts/{artifact_name}")
def download_location_index_artifact(
    index_id: str,
    artifact_name: str,
    registry: RegistryDep,
) -> FileResponse:
    path = _safe_registry_artifact_path(registry.root / index_id, artifact_name)
    return FileResponse(path, filename=path.name)


@router.get("/api/v1/location-search/batch-jobs/{job_id}/artifacts/{artifact_name}")
def download_location_batch_artifact(
    job_id: str,
    artifact_name: str,
    registry: RegistryDep,
) -> FileResponse:
    path = _safe_registry_artifact_path(registry.root / "batch_jobs" / job_id, artifact_name)
    return FileResponse(path, filename=path.name)


@router.get("/api/v1/location-search/batch-jobs/{job_id}/artifacts.zip")
def download_location_batch_artifacts_zip(
    job_id: str,
    registry: RegistryDep,
) -> FileResponse:
    root = registry.root / "batch_jobs" / job_id
    if not root.is_dir():
        raise HTTPException(status_code=404, detail="Job de busca provável não encontrado.")
    artifact_paths = sorted(
        path for path in root.iterdir()
        if path.is_file() and path.suffix.lower() in {".geojson", ".gpkg", ".json"}
    )
    if not artifact_paths:
        raise HTTPException(status_code=404, detail="Artefatos não encontrados.")
    temp = NamedTemporaryFile(delete=False, suffix=".zip")
    temp_path = Path(temp.name)
    temp.close()
    try:
        with ZipFile(temp_path, "w", compression=ZIP_DEFLATED) as archive:
            for path in artifact_paths:
                archive.write(path, arcname=path.name)
    except OSError as exc:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
        raise HTTPException(status_code=500, detail="Erro ao gerar arquivo ZIP.") from exc
    return FileResponse(
        temp_path,
        filename=f"{job_id}_location_search_artifacts.zip",
        media_type="application/zip",
        background=BackgroundTask(lambda p=str(temp_path): _unlink_temp(p)),
    )


@router.post("/api/v1/location-search/jobs", response_model=LocationSearchJobResponse)
def create_location_search_job(
    payload: LocationSearchJobRequest,
    registry: RegistryDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> LocationSearchJobResponse:
    try:
        if payload.query_asset_uri:
            result = registry.search_uploaded_query(
                index_id=payload.index_id,
                query_asset_uri=payload.query_asset_uri,
                max_candidates=payload.max_candidates,
                search_bounds=(
                    None if payload.search_bounds is None else payload.search_bounds.to_domain()
                ),
            )
        else:
            if not settings.enable_demo_indexes and not payload.allow_demo:
                raise ValueError(
                    "Busca por query_kind fixture desabilitada em modo produção. Envie "
                    "query_asset_uri ou habilite GEORREF_ENABLE_DEMO_INDEXES em testes."
                )
            result = registry.search_fixture_query(
                index_id=payload.index_id,
                query_kind=payload.query_kind,
                max_candidates=payload.max_candidates,
            )
        index = registry.get_index(payload.index_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Índice de referência não encontrado.") from exc
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return LocationSearchJobResponse(
        index_id=result.index_id,
        status=result.status.value,
        candidates=[candidate.to_json() for candidate in result.candidates],
        cost_estimate=result.cost_estimate,
        used_precomputed_index=result.used_precomputed_index,
        rendered_whole_brazil=result.rendered_whole_brazil,
        cache_hits=result.cache_hits,
        cache_misses=result.cache_misses,
        index_kind=index.index_kind,
        real_reference_index=index.real_reference_index,
    )


@router.post(
    "/api/v1/location-search/batch-jobs",
    response_model=BatchLocationSearchJobResponse,
)
def create_batch_location_search_job(
    payload: BatchLocationSearchJobRequest,
    registry: RegistryDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> BatchLocationSearchJobResponse:
    try:
        prior_gpkg_path = _prior_gpkg_path(settings, payload.previous_gpkg_name)
        result = registry.search_uploaded_batch(
            index_id=payload.index_id,
            query_asset_uris=tuple(payload.query_asset_uris),
            max_candidates_per_image=payload.max_candidates_per_image,
            cluster_distance_meters=payload.cluster_distance_meters,
            min_images_supporting_cluster=payload.min_images_supporting_cluster,
            search_bounds=(
                None if payload.search_bounds is None else payload.search_bounds.to_domain()
            ),
            prior_gpkg_path=prior_gpkg_path,
            prior_gpkg_mode=payload.previous_gpkg_mode,
        )
    except (FileNotFoundError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return _batch_response(result)


@router.post(
    "/api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview",
    response_model=AutoAoiPreviewResponse,
)
def preview_batch_auto_aois(
    job_id: str,
    payload: AutoAoiPreviewRequest,
    registry: RegistryDep,
) -> AutoAoiPreviewResponse:
    try:
        preview, artifacts = registry.preview_auto_aois_for_batch(
            job_id=job_id,
            original_aoi=None if payload.original_aoi is None else payload.original_aoi.to_domain(),
            policy=payload.to_policy(),
            artifact_formats=tuple(payload.artifact_formats) if payload.export_artifacts else (),
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    batch_result = registry.load_batch_location_search_result(job_id)
    preview_payload = preview.to_json()
    return AutoAoiPreviewResponse(
        job_id=job_id,
        index_id=batch_result.index_id,
        mode=preview.policy.mode,
        policy=cast(dict[str, object], preview_payload["policy"]),
        original_aoi=cast(dict[str, object], preview_payload["original_aoi"]),
        summary=cast(dict[str, object], preview_payload["summary"]),
        decisions=cast(list[dict[str, object]], preview_payload["decisions"]),
        artifacts=[Path(artifact).name for artifact in artifacts],
    )


class PriorGpkgUploadResponse(BaseModel):
    name: str
    path: str
    size_bytes: int


@router.post(
    "/api/v1/location-search/prior-gpkg",
    response_model=PriorGpkgUploadResponse,
    status_code=201,
)
async def upload_prior_location_gpkg(
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File()],
) -> PriorGpkgUploadResponse:
    safe_name = Path(file.filename or "location_search_results.gpkg").name
    if not safe_name.lower().endswith(".gpkg"):
        raise HTTPException(status_code=415, detail="Envie um arquivo .gpkg.")

    directory = _prior_gpkg_dir(settings)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / safe_name
    try:
        path.resolve().relative_to(directory.resolve())
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail="Nome de arquivo fora do diretório permitido."
        ) from exc
    size = 0

    with path.open("wb") as output:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            output.write(chunk)

    return PriorGpkgUploadResponse(name=safe_name, path=str(path), size_bytes=size)


@router.get("/api/v1/location-search/prior-gpkg")
def list_prior_location_gpkg(
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, object]:
    directory = _prior_gpkg_dir(settings)
    directory.mkdir(parents=True, exist_ok=True)
    return {
        "items": [
            {"name": path.name, "path": str(path), "size_bytes": path.stat().st_size}
            for path in sorted(directory.glob("*.gpkg"))
        ]
    }


def _index_artifacts(registry: LocationSearchRegistry, index_id: str) -> list[str]:
    directory = registry.root / index_id
    if not directory.exists():
        return []
    return [path.name for path in sorted(directory.glob("*.gpkg"))]


def _safe_registry_artifact_path(root: Path, artifact_name: str) -> Path:
    safe_name = Path(artifact_name).name
    if safe_name != artifact_name:
        raise HTTPException(status_code=400, detail="Nome de artefato inválido.")
    path = root / safe_name
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Artefato fora do diretório permitido.",
        ) from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Artefato não encontrado.")
    return path


def _batch_response(result: BatchLocationSearchResult) -> BatchLocationSearchJobResponse:
    return BatchLocationSearchJobResponse(
        job_id=result.job_id,
        index_id=result.index_id,
        images=[image.to_json() for image in result.images],
        clusters=[cluster.to_json() for cluster in result.clusters],
        outliers=[dict(item) for item in result.outliers],
        artifacts=[Path(artifact).name for artifact in result.artifacts],
    )


def _prior_gpkg_dir(settings: Settings) -> Path:
    return settings.workdir / "location_search_prior_gpkg"


def _prior_gpkg_path(settings: Settings, name: str | None) -> Path | None:
    if not name:
        return None

    safe_name = Path(name).name
    if not safe_name.lower().endswith(".gpkg"):
        raise ValueError("previous_gpkg_name deve apontar para um arquivo .gpkg.")

    path = _prior_gpkg_dir(settings) / safe_name
    try:
        path.resolve().relative_to(_prior_gpkg_dir(settings).resolve())
    except ValueError as exc:
        raise ValueError("previous_gpkg_name fora do diretório permitido.") from exc

    return path


def _real_request_from_payload(payload: BuildReferenceIndexRequest) -> RealIndexRequest:
    if payload.bounds is None:
        raise ValueError("bounds é obrigatório para construir índice real.")

    source_id = payload.source_id or "custom_real_source"
    catalog_source = get_reference_source(source_id)
    kind = payload.kind or (catalog_source.kind.value if catalog_source is not None else "xyz")
    url_template = payload.url_template or (
        catalog_source.url_template if catalog_source is not None else None
    )
    if not url_template:
        raise ValueError("url_template é obrigatório para construir índice real.")

    provider = payload.provider or (
        catalog_source.provider if catalog_source is not None else source_id
    )
    return RealIndexRequest(
        source_id=source_id,
        kind=kind,
        url_template=url_template,
        bounds=payload.bounds.to_domain(),
        zoom=payload.zoom,
        accepted_terms=payload.accepted_terms,
        max_tiles=payload.max_tiles,
        provider=provider,
        allow_demo=payload.allow_demo,
    )


def _real_index_cost(patch_count: int, max_tiles: int) -> str:
    if patch_count <= 64:
        tier = "baixo"
    elif patch_count <= 512:
        tier = "médio"
    else:
        tier = "alto"

    return (
        f"{tier}: índice real tileado com {patch_count} patches; "
        f"limite configurado {max_tiles} tiles"
    )