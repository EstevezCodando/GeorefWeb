from __future__ import annotations

import json
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast
from uuid import uuid4

import cv2
import numpy as np
from numpy.typing import NDArray

from app.core._payload_utils import as_float as _as_float
from app.core._payload_utils import as_int as _as_int
from app.core._payload_utils import bounds_polygon_3857 as _bounds_polygon_3857
from app.core._payload_utils import tile_kind as _tile_kind
from app.core.auto_aoi import (
    AutoAoiResult,
    derive_auto_aoi_decisions,
    write_auto_aoi_preview_geojson,
    write_auto_aoi_preview_gpkg,
)
from app.core.auto_aoi.geometry import bounds_union
from app.core.auto_aoi.types import AutoAoiPolicy
from app.core.reference_sources import validate_reference_selection
from app.core.search import (
    CandidateRegion,
    LocationSearchConfig,
    LocationSearchResult,
    LocationSearchService,
    PatchInput,
    ReferenceIndex,
    ReferenceIndexBuilder,
    TileReferenceIndexConfig,
    build_tile_patch_inputs,
)
from app.core.search.mbtiles_index import build_mbtiles_patch_inputs
from app.core.search.types import ReferenceIndexStatus, ReferencePatch
from app.domain.geometry import Bounds, bounds_to_epsg3857


@dataclass(frozen=True, slots=True)
class RealIndexRequest:
    source_id: str
    kind: str
    url_template: str
    bounds: Bounds
    zoom: int
    accepted_terms: bool
    max_tiles: int = 128
    provider: str | None = None
    allow_demo: bool = False


@dataclass(frozen=True, slots=True)
class MBTilesIndexRequest:
    mbtiles_path: Path
    zoom: int
    source_id: str = "mbtiles-local"
    max_patches: int = 100_000


@dataclass(frozen=True, slots=True)
class BatchImageCandidates:
    image_id: str
    candidates: tuple[CandidateRegion, ...]
    geojson_path: Path
    original_filename: str | None = None

    def to_json(self) -> dict[str, object]:
        return {
            "image_id": self.image_id,
            "original_filename": self.original_filename,
            "image_label": self.original_filename or _safe_asset_name(self.image_id),
            "candidates": [
                _candidate_payload(
                    candidate,
                    self.image_id,
                    "",
                    original_filename=self.original_filename,
                )
                for candidate in self.candidates
            ],
            "geojson_path": str(self.geojson_path),
            "artifacts": [str(self.geojson_path)],
        }


@dataclass(frozen=True, slots=True)
class ConsensusCluster:
    cluster_id: str
    supporting_image_count: int
    supporting_images: tuple[str, ...]
    bbox: Bounds
    mean_score: float

    def to_json(self) -> dict[str, object]:
        bbox_3857 = bounds_to_epsg3857(self.bbox)
        return {
            "cluster_id": self.cluster_id,
            "supporting_image_count": self.supporting_image_count,
            "supporting_images": list(self.supporting_images),
            "bbox": [self.bbox.minx, self.bbox.miny, self.bbox.maxx, self.bbox.maxy],
            "bbox_epsg3857": [
                bbox_3857.minx,
                bbox_3857.miny,
                bbox_3857.maxx,
                bbox_3857.maxy,
            ],
            "mean_score": self.mean_score,
            "point_count": self.supporting_image_count,
            "interpretation": "região provável compartilhada",
        }


@dataclass(frozen=True, slots=True)
class BatchLocationSearchResult:
    job_id: str
    index_id: str
    images: tuple[BatchImageCandidates, ...]
    clusters: tuple[ConsensusCluster, ...]
    outliers: tuple[dict[str, object], ...]
    artifacts: tuple[str, ...]

    def to_json(self) -> dict[str, object]:
        return {
            "job_id": self.job_id,
            "index_id": self.index_id,
            "images": [image.to_json() for image in self.images],
            "clusters": [cluster.to_json() for cluster in self.clusters],
            "outliers": list(self.outliers),
            "artifacts": list(self.artifacts),
        }


@dataclass(slots=True)
class LocationSearchRegistry:
    root: Path
    upload_dir: Path = Path("uploads")
    indexes: dict[str, ReferenceIndex] = field(default_factory=dict)
    search_service: LocationSearchService = field(default_factory=LocationSearchService)

    def build_fixture_index(self, index_id: str | None = None) -> ReferenceIndex:
        resolved_id = index_id or f"idx-{uuid4().hex[:8]}"
        patches = _fixture_patches()
        index = ReferenceIndexBuilder().build(
            index_id=resolved_id,
            patches=patches,
            storage_dir=self.root / resolved_id,
            source_id="fixture-brasil-prepared-index",
            terms_metadata={"license": "fixture/mock; sem acesso a provedor externo"},
            index_kind="demo",
            real_reference_index=False,
        )
        self.indexes[index.index_id] = index
        return index

    def build_real_tile_index(
        self,
        *,
        index_id: str | None,
        request: RealIndexRequest,
    ) -> ReferenceIndex:
        resolved_id = index_id or f"real-{uuid4().hex[:8]}"
        reference = {
            "source_id": request.source_id,
            "kind": request.kind,
            "type": request.kind,
            "uri": request.url_template,
            "url_template": request.url_template,
            "provider": request.provider or request.source_id,
            "accepted_terms": request.accepted_terms,
        }
        valid, reason = validate_reference_selection(
            reference,
            accepted_terms=request.accepted_terms,
        )
        if not valid:
            raise ValueError(reason)

        tile_kind = _tile_kind(request.kind)
        patches = build_tile_patch_inputs(
            TileReferenceIndexConfig(
                source_id=request.source_id,
                kind=tile_kind,
                url_template=request.url_template,
                bounds=request.bounds,
                zoom=request.zoom,
                accepted_terms=request.accepted_terms,
                max_tiles=request.max_tiles,
                provider=request.provider,
                allow_demo=request.allow_demo,
            )
        )
        index = ReferenceIndexBuilder().build(
            index_id=resolved_id,
            patches=patches,
            storage_dir=self.root / resolved_id,
            source_id=request.source_id,
            terms_metadata={
                "source_id": request.source_id,
                "provider": request.provider or "",
                "accepted_terms": str(request.accepted_terms).lower(),
                "index_kind": "real_tile_index",
            },
            index_kind="real_tile_index",
            real_reference_index=True,
        )
        self.indexes[index.index_id] = index
        return index

    def get_index(self, index_id: str) -> ReferenceIndex:
        if index_id in self.indexes:
            return self.indexes[index_id]
        loaded = _load_reference_index_from_disk(self.root, index_id)
        if loaded is None:
            raise KeyError(f"Índice não encontrado: {index_id}")
        self.indexes[loaded.index_id] = loaded
        return loaded

    def list_indexes(self) -> tuple[ReferenceIndex, ...]:
        loaded: dict[str, ReferenceIndex] = dict(self.indexes)
        if self.root.exists():
            for metadata_path in sorted(self.root.glob("*/reference_index.json")):
                index = _load_reference_index_from_json(metadata_path)
                if index is not None:
                    loaded[index.index_id] = index
                    self.indexes[index.index_id] = index
        return tuple(
            sorted(
                loaded.values(),
                key=lambda index: index.storage_dir.stat().st_mtime
                if index.storage_dir.exists()
                else 0.0,
                reverse=True,
            )
        )

    def load_batch_location_search_result(self, job_id: str) -> BatchLocationSearchResult:
        report_path = self._batch_job_dir(job_id) / "location_search_report.json"
        try:
            payload = json.loads(report_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Relatório de busca em lote não encontrado: {job_id}") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(f"Relatório de busca em lote inválido: {job_id}") from exc
        return _batch_result_from_payload(payload)

    def derive_auto_aoi_original_aoi(
        self,
        batch_result: BatchLocationSearchResult,
    ) -> Bounds:
        try:
            index = self.get_index(batch_result.index_id)
        except KeyError:
            index = None
        if index is not None and index.patches:
            patch_bounds = bounds_union(tuple(patch.bounds for patch in index.patches))
            if patch_bounds is not None:
                return patch_bounds
        candidate_bounds = bounds_union(
            tuple(
                candidate.bounds
                for image in batch_result.images
                for candidate in image.candidates
            )
        )
        if candidate_bounds is not None:
            return candidate_bounds
        raise ValueError("Não foi possível derivar a AOI original para a prévia automatizada.")

    def preview_auto_aois_for_batch(
        self,
        *,
        job_id: str,
        original_aoi: Bounds | None,
        policy: AutoAoiPolicy,
        artifact_formats: Sequence[str] = (),
    ) -> tuple[AutoAoiResult, tuple[str, ...]]:
        batch_result = self.load_batch_location_search_result(job_id)
        resolved_original_aoi = original_aoi or self.derive_auto_aoi_original_aoi(batch_result)
        preview = derive_auto_aoi_decisions(
            batch_result=batch_result,
            original_aoi=resolved_original_aoi,
            policy=policy,
        )
        artifact_paths: list[str] = []
        if artifact_formats:
            output_dir = self._batch_job_dir(job_id)
            report_path = output_dir / "auto_aoi_preview_report.json"
            report_path.write_text(_json_dumps(preview.to_json()), encoding="utf-8")
            artifact_paths.append(str(report_path))
            requested_formats = {item.lower() for item in artifact_formats}
            if "geojson" in requested_formats:
                geojson_path = output_dir / "auto_image_aois_preview.geojson"
                write_auto_aoi_preview_geojson(geojson_path, preview)
                artifact_paths.append(str(geojson_path))
            if "gpkg" in requested_formats:
                gpkg_path = output_dir / "auto_image_aois_preview.gpkg"
                write_auto_aoi_preview_gpkg(gpkg_path, preview)
                artifact_paths.append(str(gpkg_path))
        return preview, tuple(artifact_paths)

    def _batch_job_dir(self, job_id: str) -> Path:
        safe_job_id = Path(job_id).name
        if safe_job_id != job_id:
            raise ValueError("job_id de busca em lote inválido.")
        root = self.root / "batch_jobs"
        path = root / safe_job_id
        try:
            path.resolve().relative_to(root.resolve())
        except ValueError as exc:
            raise ValueError("job_id de busca em lote fora do diretório permitido.") from exc
        if not path.is_dir():
            raise FileNotFoundError(f"Busca em lote não encontrada: {job_id}")
        return path

    def search_fixture_query(
        self,
        *,
        index_id: str,
        query_kind: str = "brasilia",
        max_candidates: int = 5,
    ) -> LocationSearchResult:
        index = self.get_index(index_id)
        image = _query_image(query_kind)
        return self.search_service.search(
            index=index,
            query_id=f"query-{query_kind}",
            query_image=image,
            search_bounds=Bounds(
                minx=-74.0,
                miny=-34.0,
                maxx=-34.0,
                maxy=6.0,
                crs="EPSG:4326",
            ),
            config=LocationSearchConfig(max_candidates=max_candidates),
        )

    def search_uploaded_query(
        self,
        *,
        index_id: str,
        query_asset_uri: str,
        max_candidates: int = 5,
        search_bounds: Bounds | None = None,
    ) -> LocationSearchResult:
        index = self.get_index(index_id)
        image = self._load_uploaded_image(query_asset_uri)
        bounds = search_bounds or Bounds(
            minx=-74.0,
            miny=-34.0,
            maxx=-34.0,
            maxy=6.0,
            crs="EPSG:4326",
        )
        return self.search_service.search(
            index=index,
            query_id=query_asset_uri,
            query_image=image,
            search_bounds=bounds,
            config=LocationSearchConfig(max_candidates=max_candidates),
        )

    def build_mbtiles_index(
        self,
        *,
        index_id: str | None,
        request: MBTilesIndexRequest,
    ) -> ReferenceIndex:
        resolved_id = index_id or f"mbtiles-{uuid4().hex[:8]}"
        patches = build_mbtiles_patch_inputs(
            request.mbtiles_path,
            zoom=request.zoom,
            source_id=request.source_id,
            max_patches=request.max_patches,
            mosaic_radii=(0, 1, 2),
        )
        index = ReferenceIndexBuilder().build(
            index_id=resolved_id,
            patches=patches,
            storage_dir=self.root / resolved_id,
            source_id=request.source_id,
            terms_metadata={
                "source_id": request.source_id,
                "mbtiles_path": str(request.mbtiles_path),
                "index_kind": "mbtiles_visual_index",
                "visual_scales": "1x1,3x3,5x5",
            },
            index_kind="mbtiles_visual_index",
            real_reference_index=True,
        )
        _write_index_gpkg(
            self.root / resolved_id / "visual_index_footprints.gpkg",
            patches=tuple(patches),
            index_id=resolved_id,
            source_id=request.source_id,
        )
        self.indexes[index.index_id] = index
        return index

    def search_uploaded_batch(
        self,
        *,
        index_id: str,
        query_asset_uris: tuple[str, ...],
        max_candidates_per_image: int = 20,
        cluster_distance_meters: float = 5000.0,
        cluster_distance_degrees: float | None = None,
        min_images_supporting_cluster: int = 2,
        search_bounds: Bounds | None = None,
        prior_gpkg_path: Path | None = None,
        prior_gpkg_mode: str = "reuse",
    ) -> BatchLocationSearchResult:
        if cluster_distance_degrees is not None:
            cluster_distance_meters = cluster_distance_degrees * 111_320.0
        if not query_asset_uris:
            raise ValueError("Informe ao menos uma imagem para busca provável em lote.")

        output_dir = self.root / "batch_jobs" / f"batch-{uuid4().hex[:8]}"
        output_dir.mkdir(parents=True, exist_ok=True)

        image_results: list[BatchImageCandidates] = []
        all_candidates: list[tuple[str, CandidateRegion]] = []

        for asset_uri in query_asset_uris:
            result = self.search_uploaded_query(
                index_id=index_id,
                query_asset_uri=asset_uri,
                max_candidates=max_candidates_per_image,
                search_bounds=search_bounds,
            )
            safe_asset_name = _safe_asset_name(asset_uri)
            original_filename = self._uploaded_original_filename(asset_uri)
            geojson_path = output_dir / f"location_candidates_{safe_asset_name}.geojson"
            _write_candidates_geojson(
                geojson_path,
                asset_uri,
                result.candidates,
                index_id,
                original_filename=original_filename,
            )
            _write_single_image_gpkg(
                output_dir / f"location_candidates_{safe_asset_name}.gpkg",
                image_id=asset_uri,
                candidates=result.candidates,
                index_id=index_id,
                original_filename=original_filename,
            )
            image_results.append(
                BatchImageCandidates(
                    image_id=asset_uri,
                    candidates=result.candidates,
                    geojson_path=geojson_path,
                    original_filename=original_filename,
                )
            )
            all_candidates.extend((asset_uri, candidate) for candidate in result.candidates)

        clusters, clustered_ids = _cluster_candidates(
            all_candidates,
            cluster_distance_meters=cluster_distance_meters,
            min_images_supporting_cluster=min_images_supporting_cluster,
        )
        outliers = tuple(
            {
                "image_id": image_id,
                "candidate_rank": candidate.rank,
                "patch_id": candidate.patch_id,
                "reason": "sem vizinhos suficientes no lote",
            }
            for image_id, candidate in all_candidates
            if (image_id, candidate.candidate_id) not in clustered_ids
        )

        consensus_path = output_dir / "location_consensus_clusters.geojson"
        outliers_path = output_dir / "location_outliers.geojson"
        report_path = output_dir / "location_search_report.json"
        gpkg_path = output_dir / "location_search_results.gpkg"
        prior_gpkg_copy = _copy_prior_gpkg(
            prior_gpkg_path,
            output_dir,
            prior_gpkg_mode=prior_gpkg_mode,
        )

        _write_clusters_geojson(consensus_path, clusters)
        _write_outliers_geojson(outliers_path, outliers, all_candidates)
        _write_batch_gpkg(
            gpkg_path,
            image_results=tuple(image_results),
            clusters=clusters,
            outliers=outliers,
            all_candidates=all_candidates,
            index_id=index_id,
        )

        batch_result = BatchLocationSearchResult(
            job_id=output_dir.name,
            index_id=index_id,
            images=tuple(image_results),
            clusters=clusters,
            outliers=outliers,
            artifacts=tuple(
                str(path)
                for path in sorted((*output_dir.glob("*.geojson"), *output_dir.glob("*.gpkg")))
            ),
        )
        report_path.write_text(
            _json_dumps(batch_result.to_json()),
            encoding="utf-8",
        )

        return BatchLocationSearchResult(
            job_id=batch_result.job_id,
            index_id=batch_result.index_id,
            images=batch_result.images,
            clusters=batch_result.clusters,
            outliers=batch_result.outliers,
            artifacts=_unique_artifacts(
                (*batch_result.artifacts, str(report_path)),
                prior_gpkg_copy,
            ),
        )

    def _load_uploaded_image(self, asset_uri: str) -> NDArray[np.uint8]:
        if not asset_uri.startswith("upload://"):
            raise ValueError("query_asset_uri deve usar o esquema upload://.")
        upload_id = asset_uri.removeprefix("upload://")
        upload_path = self.upload_dir / "images" / upload_id
        if not upload_path.exists():
            raise FileNotFoundError(f"Upload não encontrado: {asset_uri}")
        candidates = tuple(path for path in upload_path.iterdir() if path.is_file())
        if not candidates:
            raise FileNotFoundError(f"Upload sem arquivo de imagem: {asset_uri}")
        image = cv2.imread(str(candidates[0]), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Upload não pôde ser lido como imagem: {asset_uri}")
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return cast(NDArray[np.uint8], rgb)


    def _uploaded_original_filename(self, asset_uri: str) -> str | None:
        if not asset_uri.startswith("upload://"):
            return None
        upload_id = asset_uri.removeprefix("upload://")
        upload_path = self.upload_dir / "images" / upload_id
        if not upload_path.exists():
            return None
        candidates = sorted(path for path in upload_path.iterdir() if path.is_file())
        return candidates[0].name if candidates else None


_DEFAULT_REGISTRY: LocationSearchRegistry | None = None
_REGISTRY_LOCK = threading.Lock()


def get_location_search_registry(
    root: Path,
    upload_dir: Path = Path("uploads"),
) -> LocationSearchRegistry:
    global _DEFAULT_REGISTRY
    with _REGISTRY_LOCK:
        if (
            _DEFAULT_REGISTRY is None
            or _DEFAULT_REGISTRY.root != root
            or _DEFAULT_REGISTRY.upload_dir != upload_dir
        ):
            _DEFAULT_REGISTRY = LocationSearchRegistry(root=root, upload_dir=upload_dir)
        return _DEFAULT_REGISTRY


def _batch_result_from_payload(payload: object) -> BatchLocationSearchResult:
    data = _as_mapping(payload)
    job_id = _required_str(data, "job_id")
    index_id = _required_str(data, "index_id")
    images = tuple(
        _batch_image_from_payload(item) for item in _as_sequence(data.get("images"))
    )
    clusters = tuple(
        _cluster_from_payload(item) for item in _as_sequence(data.get("clusters"))
    )
    outliers = tuple(
        dict(_as_mapping(item)) for item in _as_sequence(data.get("outliers"))
    )
    artifacts = tuple(str(item) for item in _as_sequence(data.get("artifacts")))
    return BatchLocationSearchResult(
        job_id=job_id,
        index_id=index_id,
        images=images,
        clusters=clusters,
        outliers=outliers,
        artifacts=artifacts,
    )


def _batch_image_from_payload(payload: object) -> BatchImageCandidates:
    data = _as_mapping(payload)
    image_id = _required_str(data, "image_id")
    original_filename_value = data.get("original_filename")
    original_filename = None if original_filename_value is None else str(original_filename_value)
    candidates = tuple(
        _candidate_from_payload(item) for item in _as_sequence(data.get("candidates"))
    )
    geojson_value = data.get("geojson_path")
    default_geojson = f"location_candidates_{_safe_asset_name(image_id)}.geojson"
    geojson_path = Path(str(geojson_value or default_geojson))
    return BatchImageCandidates(
        image_id=image_id,
        candidates=candidates,
        geojson_path=geojson_path,
        original_filename=original_filename,
    )


def _candidate_from_payload(payload: object) -> CandidateRegion:
    data = _as_mapping(payload)
    bounds = _bounds_from_candidate_payload(data)
    return CandidateRegion(
        candidate_id=_required_str(data, "candidate_id"),
        patch_id=_required_str(data, "patch_id"),
        rank=_as_int(data.get("rank"), 0),
        bounds=bounds,
        score_total=_as_float(data.get("score_total"), 0.0),
        score_visual=_as_float(data.get("score_visual"), 0.0),
        score_geom=_as_float(data.get("score_geom"), 0.0),
        inliers=_as_int(data.get("inliers"), 0),
        rmse=_as_float(data.get("rmse"), 0.0),
        method=str(data.get("method") or "location_search"),
        zoom=_as_int(data.get("zoom"), 0),
        source_id=str(data.get("source_id") or "unknown"),
        status=str(data.get("status") or "candidate"),
        warning=None if data.get("warning") is None else str(data.get("warning")),
    )


def _cluster_from_payload(payload: object) -> ConsensusCluster:
    data = _as_mapping(payload)
    if data.get("bbox_epsg3857") is not None:
        bbox = _bounds_from_bbox(data.get("bbox_epsg3857"), "EPSG:3857")
    else:
        bbox = _bounds_from_bbox(data.get("bbox"), str(data.get("crs") or "EPSG:4326"))
    supporting_images = tuple(str(item) for item in _as_sequence(data.get("supporting_images")))
    support = _as_int(data.get("supporting_image_count"), len(supporting_images))
    return ConsensusCluster(
        cluster_id=_required_str(data, "cluster_id"),
        supporting_image_count=support,
        supporting_images=supporting_images,
        bbox=bbox,
        mean_score=_as_float(data.get("mean_score"), 0.0),
    )


def _bounds_from_candidate_payload(data: Mapping[str, object]) -> Bounds:
    crs = str(data.get("crs") or "EPSG:4326")
    return _bounds_from_bbox(data.get("bbox"), crs)


def _bounds_from_bbox(value: object, crs: str) -> Bounds:
    if not isinstance(value, Sequence) or isinstance(value, str | bytes) or len(value) < 4:
        raise ValueError("bbox deve conter quatro valores numéricos.")
    return Bounds(
        minx=_as_float(value[0], 0.0),
        miny=_as_float(value[1], 0.0),
        maxx=_as_float(value[2], 0.0),
        maxy=_as_float(value[3], 0.0),
        crs=crs,
    )


def _as_mapping(value: object) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError("Payload JSON deve ser um objeto.")
    return {str(key): item for key, item in value.items()}


def _as_sequence(value: object) -> Sequence[object]:
    if isinstance(value, Sequence) and not isinstance(value, str | bytes):
        return value
    return ()


def _required_str(data: Mapping[str, object], key: str) -> str:
    value = data.get(key)
    if value is None or str(value) == "":
        raise ValueError(f"Campo obrigatório ausente: {key}")
    return str(value)




def _load_reference_index_from_disk(root: Path, index_id: str) -> ReferenceIndex | None:
    safe_id = Path(index_id).name
    if safe_id != index_id:
        return None
    return _load_reference_index_from_json(root / safe_id / "reference_index.json")


def _load_reference_index_from_json(path: Path) -> ReferenceIndex | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        patches_payload = payload.get("patches")
        if not isinstance(patches_payload, list):
            return None
        patches: list[ReferencePatch] = []
        for item in patches_payload:
            if not isinstance(item, dict):
                continue
            bbox = item.get("bbox")
            if not isinstance(bbox, list | tuple) or len(bbox) < 4:
                continue
            bounds = Bounds(
                minx=float(bbox[0]),
                miny=float(bbox[1]),
                maxx=float(bbox[2]),
                maxy=float(bbox[3]),
                crs=str(item.get("crs") or payload.get("crs") or "EPSG:3857"),
            )
            patches.append(
                ReferencePatch(
                    patch_id=str(item.get("patch_id") or ""),
                    bounds=bounds,
                    image_uri=(
                        None
                        if item.get("image_uri") is None
                        else str(item.get("image_uri"))
                    ),
                    descriptor_uri=(
                        None
                        if item.get("descriptor_uri") is None
                        else str(item.get("descriptor_uri"))
                    ),
                    embedding_uri=(
                        None
                        if item.get("embedding_uri") is None
                        else str(item.get("embedding_uri"))
                    ),
                    feature_count=_as_int(item.get("feature_count"), 0),
                    quality_score=_as_float(item.get("quality_score"), 0.0),
                    source_id=str(item.get("source_id") or payload.get("source_id") or "unknown"),
                    zoom=_as_int(item.get("zoom"), 0),
                )
            )
        index_id = str(payload.get("index_id") or path.parent.name)
        return ReferenceIndex(
            index_id=index_id,
            version=str(payload.get("version") or "v1"),
            source_id=str(payload.get("source_id") or "unknown"),
            crs=str(payload.get("crs") or "EPSG:3857"),
            storage_dir=path.parent,
            status=ReferenceIndexStatus(str(payload.get("status") or "ready")),
            patches=tuple(patches),
            descriptor_dimension=_as_int(payload.get("descriptor_dimension"), 0),
            created_by_job_id=(
                None
                if payload.get("created_by_job_id") is None
                else str(payload.get("created_by_job_id"))
            ),
            terms_metadata=_string_dict(payload.get("terms_metadata")),
            cache_hits=_as_int(payload.get("cache_hits"), 0),
            cache_misses=_as_int(payload.get("cache_misses"), 0),
            index_kind=str(payload.get("index_kind") or "demo"),
            real_reference_index=bool(payload.get("real_reference_index", False)),
        )
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return None


def _string_dict(value: object) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {str(key): str(item) for key, item in value.items()}




def _fixture_patches() -> tuple[PatchInput, ...]:
    return (
        PatchInput(
            patch_id="brasilia-001",
            image=_solid_patch(180),
            bounds=Bounds(minx=-48.1, miny=-16.1, maxx=-47.7, maxy=-15.6, crs="EPSG:4326"),
            source_id="fixture-brasil",
            zoom=12,
            quality_score=0.95,
        ),
        PatchInput(
            patch_id="rio-001",
            image=_solid_patch(80),
            bounds=Bounds(minx=-43.8, miny=-23.2, maxx=-43.0, maxy=-22.6, crs="EPSG:4326"),
            source_id="fixture-brasil",
            zoom=12,
            quality_score=0.93,
        ),
        PatchInput(
            patch_id="manaus-001",
            image=_solid_patch(30),
            bounds=Bounds(minx=-60.3, miny=-3.3, maxx=-59.7, maxy=-2.8, crs="EPSG:4326"),
            source_id="fixture-brasil",
            zoom=12,
            quality_score=0.9,
        ),
    )


def _query_image(kind: str) -> np.ndarray:
    values = {"brasilia": 180, "rio": 80, "manaus": 30}
    return _solid_patch(values.get(kind, 180))


def _solid_patch(value: int) -> np.ndarray:
    image = np.full((32, 32, 3), value, dtype=np.uint8)
    image[8:24, 14:18, :] = min(255, value + 40)
    image[14:18, 8:24, :] = max(0, value - 40)
    return image


def _candidate_center_3857(candidate: CandidateRegion) -> tuple[float, float]:
    bounds = bounds_to_epsg3857(candidate.bounds)
    return (
        (bounds.minx + bounds.maxx) / 2.0,
        (bounds.miny + bounds.maxy) / 2.0,
    )


def _cluster_candidates(
    candidates: list[tuple[str, CandidateRegion]],
    *,
    cluster_distance_meters: float,
    min_images_supporting_cluster: int,
) -> tuple[tuple[ConsensusCluster, ...], set[tuple[str, str]]]:
    clusters: list[ConsensusCluster] = []
    clustered: set[tuple[str, str]] = set()
    visited: set[tuple[str, str]] = set()

    for image_id, candidate in candidates:
        key = (image_id, candidate.candidate_id)
        if key in visited:
            continue

        center = _candidate_center_3857(candidate)
        members: list[tuple[str, CandidateRegion]] = []

        for other_image_id, other in candidates:
            other_key = (other_image_id, other.candidate_id)
            other_center = _candidate_center_3857(other)
            distance = (
                (center[0] - other_center[0]) ** 2 + (center[1] - other_center[1]) ** 2
            ) ** 0.5
            if distance <= cluster_distance_meters:
                members.append((other_image_id, other))
                visited.add(other_key)

        supporting_images = tuple(sorted({member_image for member_image, _ in members}))
        if len(supporting_images) < min_images_supporting_cluster:
            continue

        member_bounds_3857 = [bounds_to_epsg3857(member.bounds) for _, member in members]
        minx = min(bounds.minx for bounds in member_bounds_3857)
        miny = min(bounds.miny for bounds in member_bounds_3857)
        maxx = max(bounds.maxx for bounds in member_bounds_3857)
        maxy = max(bounds.maxy for bounds in member_bounds_3857)
        mean_score = round(
            sum(member.score_visual for _, member in members) / max(len(members), 1),
            6,
        )
        cluster = ConsensusCluster(
            cluster_id=f"cluster-{len(clusters) + 1:03d}",
            supporting_image_count=len(supporting_images),
            supporting_images=supporting_images,
            bbox=Bounds(minx=minx, miny=miny, maxx=maxx, maxy=maxy, crs="EPSG:3857"),
            mean_score=mean_score,
        )
        clusters.append(cluster)
        clustered.update((member_image, member.candidate_id) for member_image, member in members)

    return tuple(clusters), clustered


def _write_candidates_geojson(
    path: Path,
    image_id: str,
    candidates: tuple[CandidateRegion, ...],
    index_id: str,
    *,
    original_filename: str | None = None,
) -> None:
    features = []
    color = _image_color(image_id)

    for candidate in candidates:
        features.append(
            {
                "type": "Feature",
                "geometry": candidate.bounds.to_geojson_geometry(),
                "properties": _candidate_payload(
                    candidate,
                    image_id,
                    index_id,
                    original_filename=original_filename,
                )
                | {
                    "style_color": color,
                    "point_count": candidate.inliers,
                },
            }
        )

    path.write_text(
        _json_dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )


def _candidate_payload(
    candidate: CandidateRegion,
    image_id: str,
    index_id: str,
    *,
    original_filename: str | None = None,
) -> dict[str, object]:
    payload = candidate.to_json()
    payload["image_id"] = image_id
    payload["original_filename"] = original_filename
    payload["image_label"] = original_filename or _safe_asset_name(image_id)
    payload["index_id"] = index_id
    payload["point_count"] = candidate.inliers
    payload["style_color"] = _image_color(image_id)

    bounds_3857 = bounds_to_epsg3857(candidate.bounds)
    payload["bbox_epsg3857"] = [
        bounds_3857.minx,
        bounds_3857.miny,
        bounds_3857.maxx,
        bounds_3857.maxy,
    ]
    payload["centroid_epsg3857"] = [
        (bounds_3857.minx + bounds_3857.maxx) / 2.0,
        (bounds_3857.miny + bounds_3857.maxy) / 2.0,
    ]
    return payload


def _write_clusters_geojson(path: Path, clusters: tuple[ConsensusCluster, ...]) -> None:
    features = [
        {
            "type": "Feature",
            "geometry": cluster.bbox.to_geojson_geometry(),
            "properties": cluster.to_json(),
        }
        for cluster in clusters
    ]
    path.write_text(
        _json_dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )


def _write_outliers_geojson(
    path: Path,
    outliers: tuple[dict[str, object], ...],
    candidates: list[tuple[str, CandidateRegion]],
) -> None:
    features = []
    for outlier in outliers:
        image_id = str(outlier.get("image_id") or "")
        rank = _as_int(outlier.get("candidate_rank"), 0)
        match = next(
            (
                candidate
                for item_image_id, candidate in candidates
                if item_image_id == image_id and candidate.rank == rank
            ),
            None,
        )
        if match is None:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": match.bounds.to_geojson_geometry(),
                "properties": dict(outlier),
            }
        )
    path.write_text(
        _json_dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )


def _image_color(image_id: str) -> str:
    palette = (
        "#2563eb",
        "#dc2626",
        "#16a34a",
        "#9333ea",
        "#ea580c",
        "#0891b2",
        "#be123c",
        "#4f46e5",
    )
    return palette[sum(ord(char) for char in image_id) % len(palette)]


def _bounds_centroid_point_3857(bounds: Bounds) -> dict[str, object]:
    b = bounds_to_epsg3857(bounds)
    return {
        "type": "Point",
        "coordinates": [(b.minx + b.maxx) / 2.0, (b.miny + b.maxy) / 2.0],
    }


def _write_index_gpkg(
    path: Path,
    *,
    patches: tuple[PatchInput, ...],
    index_id: str,
    source_id: str,
) -> None:
    import fiona  # type: ignore[import-untyped]
    from fiona.crs import CRS  # type: ignore[import-untyped]

    path.parent.mkdir(parents=True, exist_ok=True)
    schema = {
        "geometry": "Polygon",
        "properties": {
            "index_id": "str:120",
            "source_id": "str:120",
            "patch_id": "str:160",
            "zoom": "int",
            "quality": "float",
            "scale": "str:32",
        },
    }
    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer="visual_index_footprints",
        schema=schema,
        crs=CRS.from_epsg(3857),
    ) as sink:
        for patch in patches:
            sink.write(
                {
                    "type": "Feature",
                    "geometry": _bounds_polygon_3857(patch.bounds),
                    "properties": {
                        "index_id": index_id,
                        "source_id": source_id,
                        "patch_id": patch.patch_id,
                        "zoom": int(patch.zoom),
                        "quality": float(patch.quality_score),
                        "scale": _patch_scale_label(patch.patch_id),
                    },
                }
            )


def _write_single_image_gpkg(
    path: Path,
    *,
    image_id: str,
    candidates: tuple[CandidateRegion, ...],
    index_id: str,
    original_filename: str | None = None,
) -> None:
    _write_batch_gpkg(
        path,
        image_results=(
            BatchImageCandidates(
                image_id=image_id,
                candidates=candidates,
                geojson_path=path.with_suffix(".geojson"),
                original_filename=original_filename,
            ),
        ),
        clusters=(),
        outliers=(),
        all_candidates=[(image_id, candidate) for candidate in candidates],
        index_id=index_id,
    )


def _patch_scale_label(patch_id: str) -> str:
    if "mosaic_5x5" in patch_id:
        return "5x5"
    if "mosaic_3x3" in patch_id:
        return "3x3"
    return "1x1"


def _write_batch_gpkg(
    path: Path,
    *,
    image_results: tuple[BatchImageCandidates, ...],
    clusters: tuple[ConsensusCluster, ...],
    outliers: tuple[dict[str, object], ...],
    all_candidates: list[tuple[str, CandidateRegion]],
    index_id: str,
) -> None:
    import fiona
    from fiona.crs import CRS

    path.parent.mkdir(parents=True, exist_ok=True)
    crs = CRS.from_epsg(3857)
    candidate_schema = _candidate_gpkg_schema("Polygon")

    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer="candidates_by_image",
        schema=candidate_schema,
        crs=crs,
    ) as sink:
        for image_result in image_results:
            for candidate in image_result.candidates:
                sink.write(
                    {
                        "type": "Feature",
                        "geometry": _bounds_polygon_3857(candidate.bounds),
                        "properties": _candidate_gpkg_properties(
                            candidate,
                            image_result.image_id,
                            index_id,
                            image_result.original_filename,
                        ),
                    }
                )

    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer="candidate_points",
        schema=_candidate_gpkg_schema("Point"),
        crs=crs,
    ) as sink:
        for image_result in image_results:
            for candidate in image_result.candidates:
                sink.write(
                    {
                        "type": "Feature",
                        "geometry": _bounds_centroid_point_3857(candidate.bounds),
                        "properties": _candidate_gpkg_properties(
                            candidate,
                            image_result.image_id,
                            index_id,
                            image_result.original_filename,
                        ),
                    }
                )

    cluster_schema = {
        "geometry": "Polygon",
        "properties": {
            "cluster_id": "str:80",
            "support": "int",
            "images": "str:254",
            "mean_score": "float",
            "point_cnt": "int",
            "status": "str:80",
        },
    }
    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer="consensus_clusters",
        schema=cluster_schema,
        crs=crs,
    ) as sink:
        for cluster in clusters:
            sink.write(
                {
                    "type": "Feature",
                    "geometry": _bounds_polygon_3857(cluster.bbox),
                    "properties": {
                        "cluster_id": cluster.cluster_id,
                        "support": cluster.supporting_image_count,
                        "images": ",".join(cluster.supporting_images)[:254],
                        "mean_score": cluster.mean_score,
                        "point_cnt": cluster.supporting_image_count,
                        "status": "consensus",
                    },
                }
            )

    with fiona.open(
        path,
        "w",
        driver="GPKG",
        layer="outliers",
        schema=candidate_schema,
        crs=crs,
    ) as sink:
        for outlier in outliers:
            image_id = str(outlier.get("image_id") or "")
            rank = _as_int(outlier.get("candidate_rank"), 0)
            match = next(
                (
                    candidate
                    for item_image_id, candidate in all_candidates
                    if item_image_id == image_id and candidate.rank == rank
                ),
                None,
            )
            if match is None:
                continue
            sink.write(
                {
                    "type": "Feature",
                    "geometry": _bounds_polygon_3857(match.bounds),
                    "properties": _candidate_gpkg_properties(match, image_id, index_id),
                }
            )


def _candidate_gpkg_schema(geometry: str) -> dict[str, object]:
    return {
        "geometry": geometry,
        "properties": {
            "image_id": "str:160",
            "image_name": "str:160",
            "image_lbl": "str:160",
            "candidate": "str:120",
            "patch_id": "str:160",
            "rank": "int",
            "score": "float",
            "visual": "float",
            "geom": "float",
            "point_cnt": "int",
            "style": "str:16",
            "index_id": "str:120",
            "status": "str:80",
        },
    }


def _candidate_gpkg_properties(
    candidate: CandidateRegion,
    image_id: str,
    index_id: str,
    original_filename: str | None = None,
) -> dict[str, object]:
    return {
        "image_id": image_id,
        "image_name": original_filename or "",
        "image_lbl": original_filename or _safe_asset_name(image_id),
        "candidate": candidate.candidate_id,
        "patch_id": candidate.patch_id,
        "rank": candidate.rank,
        "score": candidate.score_total,
        "visual": candidate.score_visual,
        "geom": candidate.score_geom,
        "point_cnt": candidate.inliers,
        "style": _image_color(image_id),
        "index_id": index_id,
        "status": candidate.status,
    }


def _copy_prior_gpkg(
    prior_gpkg_path: Path | None,
    output_dir: Path,
    *,
    prior_gpkg_mode: str,
) -> Path | None:
    if prior_gpkg_path is None or prior_gpkg_mode == "ignore":
        return None
    if not prior_gpkg_path.exists():
        raise FileNotFoundError(f"GPKG prévio não encontrado: {prior_gpkg_path}")

    destination = output_dir / f"previous_{prior_gpkg_path.name}"
    destination.write_bytes(prior_gpkg_path.read_bytes())
    return destination


def _safe_asset_name(asset_uri: str) -> str:
    return asset_uri.replace("://", "_").replace("/", "_").replace("\\", "_")


def _unique_artifacts(
    artifacts: tuple[str, ...],
    extra_artifact: Path | None = None,
) -> tuple[str, ...]:
    seen: set[str] = set()
    resolved: list[str] = []
    for artifact in artifacts:
        if artifact not in seen:
            seen.add(artifact)
            resolved.append(artifact)
    if extra_artifact is not None:
        extra = str(extra_artifact)
        if extra not in seen:
            resolved.append(extra)
    return tuple(resolved)





def _json_dumps(payload: dict[str, object]) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)


__all__ = [
    "BatchLocationSearchResult",
    "LocationSearchRegistry",
    "MBTilesIndexRequest",
    "RealIndexRequest",
    "get_location_search_registry",
]