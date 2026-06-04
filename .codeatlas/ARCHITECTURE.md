# georref_webservice — Documentação do Sistema

> Gerado automaticamente pelo **Code Atlas** em 2026-06-04 09:31  
> 7347 nós · 9491 arestas · [Abrir no Visualizador](http://localhost:3002) · [Docs API](http://localhost:3002/api/docs)

## Visão Geral

**Resumo:** **333** arquivos · **254** classes · **47** endpoints REST · **313** métodos · **1605** campos


## Arquitetura em Camadas

    down CALLS
**CandidateLike**, **ImageCandidatesLike**, **ConsensusClusterLike**, **BatchLocationSearchLike**, **_CandidateState**, **BatchRecoveryService** (+1 mais)  (@Service)

    down CALLS
[Services]
**CandidateLike**, **ImageCandidatesLike**, **ConsensusClusterLike**, **BatchLocationSearchLike**, **_CandidateState**, **BatchRecoveryService** (+1 mais)


[Schemas/DTOs]: **BoundsSchema**, **GeoPolygonSchema**, **ImageAssetSchema**, **ReferenceAssetSchema**, **ReferenceContextSchema**, **MatchCandidateSchema** (+12 mais)

```


## Endpoints REST

| Método | Path | Implementação | Chama |

|--------|------|---------------|-------|

| **GET** | `/` | `redirect_to_ui()` | `get` |

| **GET** | `/api/v1/ai-matching/status` | `get_ai_matching_status()` | `get`, `parse_ai_matching_config`, `to_json` |

| **POST** | `/api/v1/ai-matching/status` | `post_ai_matching_status()` | `parse_ai_matching_config`, `to_json`, `check_ai_matchers` |

| **GET** | `/api/v1/docs/content` | `serve_doc_content()` | `get`, `resolve` |

| **POST** | `/api/v1/georeferencing/jobs` | `create_georeferencing_job()` | `validate_reference_selection`, `from_domain`, `create_georeferencing_job` |

| **GET** | `/api/v1/jobs/{job_id}` | `get_job()` | `get`, `from_domain`, `_get_or_404` |

| **GET** | `/api/v1/jobs/{job_id}/artifacts` | `list_artifacts()` | `get`, `_get_or_404`, `to_json` |

| **GET** | `/api/v1/jobs/{job_id}/artifacts.zip` | `download_all_artifacts()` | `get`, `_get_or_404`, `resolve` |

| **GET** | `/api/v1/jobs/{job_id}/artifacts/{artifact_name}` | `download_artifact()` | `get`, `_get_or_404`, `resolve` |

| **POST** | `/api/v1/jobs/{job_id}/cancel` | `cancel_job()` | `from_domain`, `request_cancel` |

| **GET** | `/api/v1/jobs/{job_id}/logs` | `list_logs()` | `get`, `_get_or_404`, `to_json` |

| **POST** | `/api/v1/jobs/{job_id}/recover-failures` | `create_batch_recovery_job()` | `from_domain`, `create_batch_recovery_job` |

| **GET** | `/api/v1/jobs/{job_id}/recovery-graph` | `get_recovery_graph()` | `get`, `_get_or_404`, `get_recovery_graph` |

| **GET** | `/api/v1/jobs/{job_id}/recovery-report` | `get_recovery_report()` | `get`, `_get_or_404`, `get_recovery_report` |

| **POST** | `/api/v1/location-search/batch-jobs` | `create_batch_location_search_job()` | `_batch_response`, `_prior_gpkg_path`, `search_uploaded_batch` |

| **GET** | `/api/v1/location-search/batch-jobs/{job_id}/artifacts.zip` | `download_location_batch_artifacts_zip()` | `get` |

| **GET** | `/api/v1/location-search/batch-jobs/{job_id}/artifacts/{artifact_name}` | `download_location_batch_artifact()` | `get`, `_safe_registry_artifact_path` |

| **POST** | `/api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview` | `preview_batch_auto_aois()` | `load_batch_location_search_result`, `to_json`, `preview_auto_aois_for_batch` |

| **GET** | `/api/v1/location-search/indexes` | `list_location_search_indexes()` | `get`, `list_indexes`, `_index_artifacts` |

| **POST** | `/api/v1/location-search/indexes` | `build_reference_index()` | `build_fixture_index`, `_real_request_from_payload`, `build_real_tile_index` |

| **POST** | `/api/v1/location-search/indexes/from-mbtiles` | `build_reference_index_from_mbtiles()` | `build_mbtiles_index`, `resolve`, `_index_artifacts` |

| **GET** | `/api/v1/location-search/indexes/{index_id}/artifacts/{artifact_name}` | `download_location_index_artifact()` | `get`, `_safe_registry_artifact_path` |

| **POST** | `/api/v1/location-search/jobs` | `create_location_search_job()` | `get_index`, `search_uploaded_query`, `search_fixture_query` |

| **GET** | `/api/v1/location-search/prior-gpkg` | `list_prior_location_gpkg()` | `get`, `_prior_gpkg_dir` |

| **POST** | `/api/v1/location-search/prior-gpkg` | `upload_prior_location_gpkg()` | `_prior_gpkg_dir`, `resolve`, `read` |

| **POST** | `/api/v1/ops/artifacts/expire` | `expire_old_artifacts()` | `expire_artifacts` |

| **POST** | `/api/v1/ops/backups` | `create_backup()` | `backup_directory` |

| **GET** | `/api/v1/ops/dashboard` | `get_dashboard()` | `get`, `snapshot`, `record_phase` |

| **GET** | `/api/v1/ops/metrics` | `get_metrics()` | `get`, `snapshot`, `emit_opentelemetry_metric` |

| **GET** | `/api/v1/reference-grid/mi-100k` | `get_mi_100k_grid()` | `get`, `_grid_path` |

| **GET** | `/api/v1/reference-sources` | `list_reference_sources()` | `get`, `to_json`, `default_reference_sources` |

| **POST** | `/api/v1/reference-sources/validate` | `validate_reference_source()` | `validate_reference_selection` |

| **GET** | `/api/v1/runtime/capabilities` | `get_runtime_capabilities()` | `get`, `to_json`, `runtime_capabilities` |

| **POST** | `/api/v1/runtime/cleanup` | `cleanup_runtime_data()` | `ensure_directories`, `_clear_directory_contents` |

| **POST** | `/api/v1/tile-cache/jobs` | `create_tile_cache_job()` | `_progress_response`, `_request_from_payload`, `create_or_resume` |

| **POST** | `/api/v1/tile-cache/jobs/{job_id}/cancel` | `cancel_tile_cache_job()` | `get`, `_safe_mbtiles_path`, `_progress_response` |

| **GET** | `/api/v1/tile-cache/jobs/{job_id}/progress` | `get_tile_cache_progress()` | `get`, `_safe_mbtiles_path`, `_progress_response` |

| **POST** | `/api/v1/tile-cache/jobs/{job_id}/resume` | `resume_tile_cache_job()` | `_progress_response`, `_request_from_payload`, `create_or_resume` |

| **GET** | `/api/v1/tile-cache/mbtiles` | `list_mbtiles()` | `get`, `_read_mbtiles_metadata` |

| **GET** | `/api/v1/tile-cache/mbtiles/{name}/metadata` | `get_mbtiles_metadata()` | `get`, `_safe_mbtiles_path`, `_read_mbtiles_metadata` |

| **GET** | `/api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}` | `get_mbtiles_tile()` | `get`, `_safe_mbtiles_path`, `xyz_to_tms_y` |

| **POST** | `/api/v1/uploads/images` | `upload_image()` | `_safe_filename`, `scan_file`, `read` |

| **GET** | `/docs-portal` | `redirect_to_docs()` | `get` |

| **GET** | `/health` | `health()` | `get`, `get_settings` |

| **POST** | `/jobs/{job_id}/recover-failures` | `create_batch_recovery_job_alias()` | `create_batch_recovery_job` |

| **GET** | `/jobs/{job_id}/recovery-graph` | `get_recovery_graph_alias()` | `get`, `get_recovery_graph` |

| **GET** | `/jobs/{job_id}/recovery-report` | `get_recovery_report_alias()` | `get`, `get_recovery_report` |



### Detalhes de Cada Endpoint

#### `GET /`

- **Implementação:** `def redirect_to_ui() -> RedirectResponse`

- **Arquivo:** `app/main.py:45`

- **Cadeia de chamadas:**

  - `redirect_to_ui()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)



#### `GET /api/v1/ai-matching/status`

- **Implementação:** `def get_ai_matching_status() -> dict[str, object]`

- **Arquivo:** `app/api/ai_matching.py:21`

- **Cadeia de chamadas:**

  - `get_ai_matching_status()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_ai_matching_status()` → `def parse_ai_matching_config(payload: Mapping[str, object] | None, *, processing_mode: str='balanced') -> AIMatchingConfig` (config.py:105)

  - `get_ai_matching_status()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)

  - `get_ai_matching_status()` → `def check_ai_matchers(config: AIMatchingConfig | None=None) -> AIMatchingInstallReport` (install_check.py:70)



#### `POST /api/v1/ai-matching/status`

- **Implementação:** `def post_ai_matching_status(request: AIMatchingStatusRequest) -> dict[str, object]`

- **Arquivo:** `app/api/ai_matching.py:29`

- **Cadeia de chamadas:**

  - `post_ai_matching_status()` → `def parse_ai_matching_config(payload: Mapping[str, object] | None, *, processing_mode: str='balanced') -> AIMatchingConfig` (config.py:105)

  - `post_ai_matching_status()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)

  - `post_ai_matching_status()` → `def check_ai_matchers(config: AIMatchingConfig | None=None) -> AIMatchingInstallReport` (install_check.py:70)



#### `GET /api/v1/docs/content`

- **Implementação:** `def serve_doc_content(path: str) -> str`

- **Arquivo:** `app/main.py:53`

- **Cadeia de chamadas:**

  - `serve_doc_content()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `serve_doc_content()` → `def resolve(self, job_id: str, name: str) -> Path` (artifact_storage.py:57)



#### `POST /api/v1/georeferencing/jobs`

- **Implementação:** `def create_georeferencing_job(payload: GeoreferencingJobCreateRequest, service: JobServiceDep) -> JobCreateResponse`

- **Arquivo:** `app/api/jobs.py:65`

- **Cadeia de chamadas:**

  - `create_georeferencing_job()` → `def validate_reference_selection(reference: dict[str, object], *, accepted_terms: bool) -> tuple[bool, str]` (reference_sources.py:144)

  - `create_georeferencing_job()` → `def from_domain(cls, job: JobRecord) -> JobStatusResponse` (jobs.py:60)

  - `create_georeferencing_job()` → `def create_georeferencing_job(self, request_payload: dict[str, Any], *, idempotency_key: str | None=None) -> JobRecord` (jobs.py:29)

  - `create_georeferencing_job()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)



#### `GET /api/v1/jobs/{job_id}`

- **Implementação:** `def get_job(job_id: str, service: JobServiceDep) -> JobStatusResponse`

- **Arquivo:** `app/api/jobs.py:159`

- **Cadeia de chamadas:**

  - `get_job()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_job()` → `def from_domain(cls, job: JobRecord) -> JobStatusResponse` (jobs.py:60)

  - `get_job()` → `def _get_or_404(service: JobService, job_id: str) -> JobRecord` (jobs.py:259)



#### `GET /api/v1/jobs/{job_id}/artifacts`

- **Implementação:** `def list_artifacts(job_id: str, service: JobServiceDep) -> ArtifactListResponse`

- **Arquivo:** `app/api/jobs.py:179`

- **Cadeia de chamadas:**

  - `list_artifacts()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `list_artifacts()` → `def _get_or_404(service: JobService, job_id: str) -> JobRecord` (jobs.py:259)

  - `list_artifacts()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)



#### `GET /api/v1/jobs/{job_id}/artifacts.zip`

- **Implementação:** `def download_all_artifacts(job_id: str, service: JobServiceDep) -> FileResponse`

- **Arquivo:** `app/api/jobs.py:208`

- **Cadeia de chamadas:**

  - `download_all_artifacts()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `download_all_artifacts()` → `def _get_or_404(service: JobService, job_id: str) -> JobRecord` (jobs.py:259)

  - `download_all_artifacts()` → `def resolve(self, job_id: str, name: str) -> Path` (artifact_storage.py:57)



#### `GET /api/v1/jobs/{job_id}/artifacts/{artifact_name}`

- **Implementação:** `def download_artifact(job_id: str, artifact_name: str, service: JobServiceDep) -> FileResponse`

- **Arquivo:** `app/api/jobs.py:191`

- **Cadeia de chamadas:**

  - `download_artifact()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `download_artifact()` → `def _get_or_404(service: JobService, job_id: str) -> JobRecord` (jobs.py:259)

  - `download_artifact()` → `def resolve(self, job_id: str, name: str) -> Path` (artifact_storage.py:57)



#### `POST /api/v1/jobs/{job_id}/cancel`

- **Implementação:** `def cancel_job(job_id: str, service: JobServiceDep) -> JobStatusResponse`

- **Arquivo:** `app/api/jobs.py:167`

- **Cadeia de chamadas:**

  - `cancel_job()` → `def from_domain(cls, job: JobRecord) -> JobStatusResponse` (jobs.py:60)

  - `cancel_job()` → `def request_cancel(self, job_id: str) -> JobRecord` (jobs.py:287)



#### `GET /api/v1/jobs/{job_id}/logs`

- **Implementação:** `def list_logs(job_id: str, service: JobServiceDep) -> JobLogListResponse`

- **Arquivo:** `app/api/jobs.py:248`

- **Cadeia de chamadas:**

  - `list_logs()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `list_logs()` → `def _get_or_404(service: JobService, job_id: str) -> JobRecord` (jobs.py:259)

  - `list_logs()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)



#### `POST /api/v1/jobs/{job_id}/recover-failures`

- **Implementação:** `def create_batch_recovery_job(job_id: str, payload: BatchRecoveryCreateRequest, service: JobServiceDep) -> JobCreateResponse`

- **Arquivo:** `app/api/jobs.py:104`

- **Cadeia de chamadas:**

  - `create_batch_recovery_job()` → `def from_domain(cls, job: JobRecord) -> JobStatusResponse` (jobs.py:60)

  - `create_batch_recovery_job()` → `def create_batch_recovery_job(self, original_job_id: str, *, config: dict[str, Any] | None=None) -> JobRecord` (jobs.py:61)



#### `GET /api/v1/jobs/{job_id}/recovery-graph`

- **Implementação:** `def get_recovery_graph(job_id: str, service: JobServiceDep) -> RecoveryGraphResponse`

- **Arquivo:** `app/api/jobs.py:143`

- **Cadeia de chamadas:**

  - `get_recovery_graph()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_recovery_graph()` → `def _get_or_404(service: JobService, job_id: str) -> JobRecord` (jobs.py:259)

  - `get_recovery_graph()` → `def get_recovery_graph(self, job_id: str) -> dict[str, Any]` (jobs.py:278)



#### `GET /api/v1/jobs/{job_id}/recovery-report`

- **Implementação:** `def get_recovery_report(job_id: str, service: JobServiceDep) -> RecoveryReportResponse`

- **Arquivo:** `app/api/jobs.py:126`

- **Cadeia de chamadas:**

  - `get_recovery_report()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_recovery_report()` → `def _get_or_404(service: JobService, job_id: str) -> JobRecord` (jobs.py:259)

  - `get_recovery_report()` → `def get_recovery_report(self, job_id: str) -> dict[str, Any]` (jobs.py:272)



#### `POST /api/v1/location-search/batch-jobs`

- **Implementação:** `def create_batch_location_search_job(payload: BatchLocationSearchJobRequest, registry: RegistryDep, settings: Annotated[Settings, Depends(get_settings)]) -> BatchLocationSearchJobResponse`

- **Arquivo:** `app/api/location_search.py:421`

- **Cadeia de chamadas:**

  - `create_batch_location_search_job()` → `def _batch_response(result: BatchLocationSearchResult) -> BatchLocationSearchJobResponse` (location_search.py:557)

  - `create_batch_location_search_job()` → `def _prior_gpkg_path(settings: Settings, name: str | None) -> Path | None` (location_search.py:572)

  - `create_batch_location_search_job()` → `def search_uploaded_batch(self, *, index_id: str, query_asset_uris: tuple[str, ...], max_candidates_per_image: int=20, cluster_distance_meters: float=5000.0, cluster_distance_degrees: float | None=None, min_images_supporting_cluster: int=2, search_bounds: Bounds | None=None, prior_gpkg_path: Path | None=None, prior_gpkg_mode: str='reuse') -> BatchLocationSearchResult` (location_search.py:405)

  - `create_batch_location_search_job()` → `def to_domain(self) -> Bounds` (tile_cache.py:37)



#### `GET /api/v1/location-search/batch-jobs/{job_id}/artifacts.zip`

- **Implementação:** `def download_location_batch_artifacts_zip(job_id: str, registry: RegistryDep) -> FileResponse`

- **Arquivo:** `app/api/location_search.py:336`

- **Cadeia de chamadas:**

  - `download_location_batch_artifacts_zip()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)



#### `GET /api/v1/location-search/batch-jobs/{job_id}/artifacts/{artifact_name}`

- **Implementação:** `def download_location_batch_artifact(job_id: str, artifact_name: str, registry: RegistryDep) -> FileResponse`

- **Arquivo:** `app/api/location_search.py:326`

- **Cadeia de chamadas:**

  - `download_location_batch_artifact()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `download_location_batch_artifact()` → `def _safe_registry_artifact_path(root: Path, artifact_name: str) -> Path` (location_search.py:540)



#### `POST /api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview`

- **Implementação:** `def preview_batch_auto_aois(job_id: str, payload: AutoAoiPreviewRequest, registry: RegistryDep) -> AutoAoiPreviewResponse`

- **Arquivo:** `app/api/location_search.py:450`

- **Cadeia de chamadas:**

  - `preview_batch_auto_aois()` → `def load_batch_location_search_result(self, job_id: str) -> BatchLocationSearchResult` (location_search.py:241)

  - `preview_batch_auto_aois()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)

  - `preview_batch_auto_aois()` → `def preview_auto_aois_for_batch(self, *, job_id: str, original_aoi: Bounds | None, policy: AutoAoiPolicy, artifact_formats: Sequence[str]=()) -> tuple[AutoAoiResult, tuple[str, ...]]` (location_search.py:274)

  - `preview_batch_auto_aois()` → `def to_policy(self) -> AutoAoiPolicy` (location_search.py:112)

  - `preview_batch_auto_aois()` → `def to_domain(self) -> Bounds` (tile_cache.py:37)



#### `GET /api/v1/location-search/indexes`

- **Implementação:** `def list_location_search_indexes(registry: RegistryDep) -> dict[str, object]`

- **Arquivo:** `app/api/location_search.py:296`

- **Cadeia de chamadas:**

  - `list_location_search_indexes()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `list_location_search_indexes()` → `def list_indexes(self) -> tuple[ReferenceIndex, ...]` (location_search.py:223)

  - `list_location_search_indexes()` → `def _index_artifacts(registry: LocationSearchRegistry, index_id: str) -> list[str]` (location_search.py:533)



#### `POST /api/v1/location-search/indexes`

- **Implementação:** `def build_reference_index(payload: BuildReferenceIndexRequest, registry: RegistryDep, settings: Annotated[Settings, Depends(get_settings)]) -> BuildReferenceIndexResponse`

- **Arquivo:** `app/api/location_search.py:210`

- **Cadeia de chamadas:**

  - `build_reference_index()` → `def build_fixture_index(self, index_id: str | None=None) -> ReferenceIndex` (location_search.py:145)

  - `build_reference_index()` → `def _real_request_from_payload(payload: BuildReferenceIndexRequest) -> RealIndexRequest` (location_search.py:589)

  - `build_reference_index()` → `def build_real_tile_index(self, *, index_id: str | None, request: RealIndexRequest) -> ReferenceIndex` (location_search.py:160)

  - `build_reference_index()` → `def _real_index_cost(patch_count: int, max_tiles: int) -> str` (location_search.py:618)

  - `build_reference_index()` → `def _index_artifacts(registry: LocationSearchRegistry, index_id: str) -> list[str]` (location_search.py:533)



#### `POST /api/v1/location-search/indexes/from-mbtiles`

- **Implementação:** `def build_reference_index_from_mbtiles(payload: BuildMBTilesIndexRequest, registry: RegistryDep, settings: Annotated[Settings, Depends(get_settings)]) -> BuildReferenceIndexResponse`

- **Arquivo:** `app/api/location_search.py:247`

- **Cadeia de chamadas:**

  - `build_reference_index_from_mbtiles()` → `def build_mbtiles_index(self, *, index_id: str | None, request: MBTilesIndexRequest) -> ReferenceIndex` (location_search.py:368)

  - `build_reference_index_from_mbtiles()` → `def resolve(self, job_id: str, name: str) -> Path` (artifact_storage.py:57)

  - `build_reference_index_from_mbtiles()` → `def _index_artifacts(registry: LocationSearchRegistry, index_id: str) -> list[str]` (location_search.py:533)



#### `GET /api/v1/location-search/indexes/{index_id}/artifacts/{artifact_name}`

- **Implementação:** `def download_location_index_artifact(index_id: str, artifact_name: str, registry: RegistryDep) -> FileResponse`

- **Arquivo:** `app/api/location_search.py:316`

- **Cadeia de chamadas:**

  - `download_location_index_artifact()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `download_location_index_artifact()` → `def _safe_registry_artifact_path(root: Path, artifact_name: str) -> Path` (location_search.py:540)



#### `POST /api/v1/location-search/jobs`

- **Implementação:** `def create_location_search_job(payload: LocationSearchJobRequest, registry: RegistryDep, settings: Annotated[Settings, Depends(get_settings)]) -> LocationSearchJobResponse`

- **Arquivo:** `app/api/location_search.py:371`

- **Cadeia de chamadas:**

  - `create_location_search_job()` → `def get_index(self, index_id: str) -> ReferenceIndex` (location_search.py:214)

  - `create_location_search_job()` → `def search_uploaded_query(self, *, index_id: str, query_asset_uri: str, max_candidates: int=5, search_bounds: Bounds | None=None) -> LocationSearchResult` (location_search.py:343)

  - `create_location_search_job()` → `def search_fixture_query(self, *, index_id: str, query_kind: str='brasilia', max_candidates: int=5) -> LocationSearchResult` (location_search.py:320)

  - `create_location_search_job()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)

  - `create_location_search_job()` → `def to_domain(self) -> Bounds` (tile_cache.py:37)



#### `GET /api/v1/location-search/prior-gpkg`

- **Implementação:** `def list_prior_location_gpkg(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, object]`

- **Arquivo:** `app/api/location_search.py:520`

- **Cadeia de chamadas:**

  - `list_prior_location_gpkg()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `list_prior_location_gpkg()` → `def _prior_gpkg_dir(settings: Settings) -> Path` (location_search.py:568)



#### `POST /api/v1/location-search/prior-gpkg`

- **Implementação:** `async def upload_prior_location_gpkg(settings: Annotated[Settings, Depends(get_settings)], file: Annotated[UploadFile, File()]) -> PriorGpkgUploadResponse`

- **Arquivo:** `app/api/location_search.py:492`

- **Cadeia de chamadas:**

  - `upload_prior_location_gpkg()` → `def _prior_gpkg_dir(settings: Settings) -> Path` (location_search.py:568)

  - `upload_prior_location_gpkg()` → `def resolve(self, job_id: str, name: str) -> Path` (artifact_storage.py:57)

  - `upload_prior_location_gpkg()` → `def read(self) -> bytes` (test_reference_renderers.py:141)



#### `POST /api/v1/ops/artifacts/expire`

- **Implementação:** `def expire_old_artifacts(settings: Annotated[Settings, Depends(get_settings)]) -> ExpireArtifactsResponse`

- **Arquivo:** `app/api/observability.py:52`

- **Cadeia de chamadas:**

  - `expire_old_artifacts()` → `def expire_artifacts(root: Path, *, older_than_days: int, now: datetime | None=None) -> ExpirationResult` (artifacts.py:37)



#### `POST /api/v1/ops/backups`

- **Implementação:** `def create_backup(settings: Annotated[Settings, Depends(get_settings)]) -> BackupResponse`

- **Arquivo:** `app/api/observability.py:67`

- **Cadeia de chamadas:**

  - `create_backup()` → `def backup_directory(source: Path, destination: Path) -> BackupResult` (artifacts.py:69)



#### `GET /api/v1/ops/dashboard`

- **Implementação:** `def get_dashboard() -> DashboardResponse`

- **Arquivo:** `app/api/observability.py:33`

- **Cadeia de chamadas:**

  - `get_dashboard()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_dashboard()` → `def snapshot(self, jobs: Sequence[JobRecord]=()) -> DashboardSnapshot` (metrics.py:65)

  - `get_dashboard()` → `def record_phase(self, phase: str, duration_ms: float, *, status: str='succeeded', job_id: str | None=None, metadata: dict[str, Any] | None=None) -> PhaseMetric` (metrics.py:46)

  - `get_dashboard()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)



#### `GET /api/v1/ops/metrics`

- **Implementação:** `def get_metrics() -> dict[str, Any]`

- **Arquivo:** `app/api/observability.py:41`

- **Cadeia de chamadas:**

  - `get_metrics()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_metrics()` → `def snapshot(self, jobs: Sequence[JobRecord]=()) -> DashboardSnapshot` (metrics.py:65)

  - `get_metrics()` → `def emit_opentelemetry_metric(name: str, value: float, attributes: dict[str, Any] | None=None) -> dict[str, Any]` (metrics.py:123)

  - `get_metrics()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)



#### `GET /api/v1/reference-grid/mi-100k`

- **Implementação:** `def get_mi_100k_grid(settings: SettingsDep) -> dict[str, object]`

- **Arquivo:** `app/api/reference_grid.py:21`

- **Cadeia de chamadas:**

  - `get_mi_100k_grid()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_mi_100k_grid()` → `def _grid_path() -> Path` (reference_grid.py:16)



#### `GET /api/v1/reference-sources`

- **Implementação:** `def list_reference_sources() -> ReferenceSourceListResponse`

- **Arquivo:** `app/api/reference_sources.py:34`

- **Cadeia de chamadas:**

  - `list_reference_sources()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `list_reference_sources()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)

  - `list_reference_sources()` → `def default_reference_sources(*, include_demo: bool | None=None) -> tuple[ReferenceSource, ...]` (reference_sources.py:57)



#### `POST /api/v1/reference-sources/validate`

- **Implementação:** `def validate_reference_source(payload: ReferenceSourceValidationRequest) -> ReferenceSourceValidationResponse`

- **Arquivo:** `app/api/reference_sources.py:42`

- **Cadeia de chamadas:**

  - `validate_reference_source()` → `def validate_reference_selection(reference: dict[str, object], *, accepted_terms: bool) -> tuple[bool, str]` (reference_sources.py:144)



#### `GET /api/v1/runtime/capabilities`

- **Implementação:** `def get_runtime_capabilities() -> RuntimeCapabilitiesResponse`

- **Arquivo:** `app/api/runtime.py:61`

- **Cadeia de chamadas:**

  - `get_runtime_capabilities()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_runtime_capabilities()` → `def to_json(self) -> dict[str, Any]` (jobs.py:160)

  - `get_runtime_capabilities()` → `def runtime_capabilities() -> RuntimeCapabilities` (runtime.py:83)



#### `POST /api/v1/runtime/cleanup`

- **Implementação:** `def cleanup_runtime_data(payload: RuntimeCleanupRequest, settings: Annotated[Settings, Depends(get_settings)]) -> RuntimeCleanupResponse`

- **Arquivo:** `app/api/runtime.py:66`

- **Cadeia de chamadas:**

  - `cleanup_runtime_data()` → `def ensure_directories(self) -> None` (config.py:127)

  - `cleanup_runtime_data()` → `def _clear_directory_contents(path: Path) -> tuple[int, int]` (runtime.py:48)



#### `POST /api/v1/tile-cache/jobs`

- **Implementação:** `def create_tile_cache_job(payload: TileCacheJobRequest, settings: SettingsDep) -> TileCacheProgressResponse`

- **Arquivo:** `app/api/tile_cache.py:167`

- **Cadeia de chamadas:**

  - `create_tile_cache_job()` → `def _progress_response(job_id: str, progress: PersistentTileCacheProgress) -> TileCacheProgressResponse` (tile_cache.py:92)

  - `create_tile_cache_job()` → `def _request_from_payload(payload: TileCacheJobRequest, settings: Settings) -> TileCacheRequest` (tile_cache.py:302)

  - `create_tile_cache_job()` → `def create_or_resume(self, request: TileCacheRequest, *, should_cancel: Callable[[], bool] | None=None) -> PersistentTileCacheProgress` (persistent_cache.py:59)

  - `create_tile_cache_job()` → `def _start_tile_cache_background_job(job_id: str, request: TileCacheRequest) -> None` (tile_cache.py:117)

  - `create_tile_cache_job()` → `def _read_or_empty_progress(request: TileCacheRequest, source_id: str) -> PersistentTileCacheProgress` (tile_cache.py:137)



#### `POST /api/v1/tile-cache/jobs/{job_id}/cancel`

- **Implementação:** `def cancel_tile_cache_job(job_id: str, mbtiles_name: str, settings: SettingsDep) -> TileCacheProgressResponse`

- **Arquivo:** `app/api/tile_cache.py:201`

- **Cadeia de chamadas:**

  - `cancel_tile_cache_job()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `cancel_tile_cache_job()` → `def _safe_mbtiles_path(settings: Settings, name: str) -> Path` (tile_cache.py:338)

  - `cancel_tile_cache_job()` → `def _progress_response(job_id: str, progress: PersistentTileCacheProgress) -> TileCacheProgressResponse` (tile_cache.py:92)

  - `cancel_tile_cache_job()` → `def read_progress(path: Path, *, source_id: str | None=None) -> PersistentTileCacheProgress` (persistent_cache.py:125)



#### `GET /api/v1/tile-cache/jobs/{job_id}/progress`

- **Implementação:** `def get_tile_cache_progress(job_id: str, mbtiles_name: str, settings: SettingsDep) -> TileCacheProgressResponse`

- **Arquivo:** `app/api/tile_cache.py:229`

- **Cadeia de chamadas:**

  - `get_tile_cache_progress()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_tile_cache_progress()` → `def _safe_mbtiles_path(settings: Settings, name: str) -> Path` (tile_cache.py:338)

  - `get_tile_cache_progress()` → `def _progress_response(job_id: str, progress: PersistentTileCacheProgress) -> TileCacheProgressResponse` (tile_cache.py:92)

  - `get_tile_cache_progress()` → `def read_progress(path: Path, *, source_id: str | None=None) -> PersistentTileCacheProgress` (persistent_cache.py:125)



#### `POST /api/v1/tile-cache/jobs/{job_id}/resume`

- **Implementação:** `def resume_tile_cache_job(job_id: str, payload: TileCacheJobRequest, settings: SettingsDep) -> TileCacheProgressResponse`

- **Arquivo:** `app/api/tile_cache.py:184`

- **Cadeia de chamadas:**

  - `resume_tile_cache_job()` → `def _progress_response(job_id: str, progress: PersistentTileCacheProgress) -> TileCacheProgressResponse` (tile_cache.py:92)

  - `resume_tile_cache_job()` → `def _request_from_payload(payload: TileCacheJobRequest, settings: Settings) -> TileCacheRequest` (tile_cache.py:302)

  - `resume_tile_cache_job()` → `def create_or_resume(self, request: TileCacheRequest, *, should_cancel: Callable[[], bool] | None=None) -> PersistentTileCacheProgress` (persistent_cache.py:59)

  - `resume_tile_cache_job()` → `def _start_tile_cache_background_job(job_id: str, request: TileCacheRequest) -> None` (tile_cache.py:117)

  - `resume_tile_cache_job()` → `def _read_or_empty_progress(request: TileCacheRequest, source_id: str) -> PersistentTileCacheProgress` (tile_cache.py:137)



#### `GET /api/v1/tile-cache/mbtiles`

- **Implementação:** `def list_mbtiles(settings: SettingsDep) -> MBTilesListResponse`

- **Arquivo:** `app/api/tile_cache.py:256`

- **Cadeia de chamadas:**

  - `list_mbtiles()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `list_mbtiles()` → `def _read_mbtiles_metadata(path: Path) -> dict[str, object]` (tile_cache.py:345)



#### `GET /api/v1/tile-cache/mbtiles/{name}/metadata`

- **Implementação:** `def get_mbtiles_metadata(name: str, settings: SettingsDep) -> dict[str, object]`

- **Arquivo:** `app/api/tile_cache.py:273`

- **Cadeia de chamadas:**

  - `get_mbtiles_metadata()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_mbtiles_metadata()` → `def _safe_mbtiles_path(settings: Settings, name: str) -> Path` (tile_cache.py:338)

  - `get_mbtiles_metadata()` → `def _read_mbtiles_metadata(path: Path) -> dict[str, object]` (tile_cache.py:345)



#### `GET /api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}`

- **Implementação:** `def get_mbtiles_tile(name: str, z: int, x: int, y: int, settings: SettingsDep) -> Response`

- **Arquivo:** `app/api/tile_cache.py:286`

- **Cadeia de chamadas:**

  - `get_mbtiles_tile()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_mbtiles_tile()` → `def _safe_mbtiles_path(settings: Settings, name: str) -> Path` (tile_cache.py:338)

  - `get_mbtiles_tile()` → `def xyz_to_tms_y(y: int, zoom: int) -> int` (math.py:62)

  - `get_mbtiles_tile()` → `def _format_to_content_type(value: str) -> str` (tile_cache.py:411)

  - `get_mbtiles_tile()` → `def _metadata_value(connection: sqlite3.Connection, key: str) -> str | None` (persistent_cache.py:256)



#### `POST /api/v1/uploads/images`

- **Implementação:** `async def upload_image(settings: Annotated[Settings, Depends(get_settings)], file: Annotated[UploadFile, File()]) -> UploadImageResponse`

- **Arquivo:** `app/api/uploads.py:41`

- **Cadeia de chamadas:**

  - `upload_image()` → `def _safe_filename(filename: str) -> str` (uploads.py:35)

  - `upload_image()` → `def scan_file(self, path: Path) -> AntivirusScanResult` (antivirus.py:28)

  - `upload_image()` → `def read(self) -> bytes` (test_reference_renderers.py:141)

  - `upload_image()` → `def enforce_upload_size(size_bytes: int, max_size_bytes: int) -> None` (limits.py:39)



#### `GET /docs-portal`

- **Implementação:** `def redirect_to_docs() -> RedirectResponse`

- **Arquivo:** `app/main.py:49`

- **Cadeia de chamadas:**

  - `redirect_to_docs()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)



#### `GET /health`

- **Implementação:** `def health() -> HealthResponse`

- **Arquivo:** `app/api/health.py:18`

- **Cadeia de chamadas:**

  - `health()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `health()` → `def get_settings() -> Settings` (config.py:133)



#### `POST /jobs/{job_id}/recover-failures`

- **Implementação:** `def create_batch_recovery_job_alias(job_id: str, payload: BatchRecoveryCreateRequest, service: JobServiceDep) -> JobCreateResponse`

- **Arquivo:** `app/api/jobs.py:117`

- **Cadeia de chamadas:**

  - `create_batch_recovery_job_alias()` → `def create_batch_recovery_job(self, original_job_id: str, *, config: dict[str, Any] | None=None) -> JobRecord` (jobs.py:61)



#### `GET /jobs/{job_id}/recovery-graph`

- **Implementação:** `def get_recovery_graph_alias(job_id: str, service: JobServiceDep) -> RecoveryGraphResponse`

- **Arquivo:** `app/api/jobs.py:152`

- **Cadeia de chamadas:**

  - `get_recovery_graph_alias()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_recovery_graph_alias()` → `def get_recovery_graph(self, job_id: str) -> dict[str, Any]` (jobs.py:278)



#### `GET /jobs/{job_id}/recovery-report`

- **Implementação:** `def get_recovery_report_alias(job_id: str, service: JobServiceDep) -> RecoveryReportResponse`

- **Arquivo:** `app/api/jobs.py:135`

- **Cadeia de chamadas:**

  - `get_recovery_report_alias()` → `def get(self, key: str, default: str) -> str` (test_reference_renderers.py:124)

  - `get_recovery_report_alias()` → `def get_recovery_report(self, job_id: str) -> dict[str, Any]` (jobs.py:272)




## Classes

### AIMatcher

- **Arquivo:** `contracts.py` (linha 86)

- **Tags:** —

- **Métodos:** `name()`, `model_name()`, `is_available()`, `match()`



### AIMatcherInstallStatus

- **Arquivo:** `install_check.py` (linha 24)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `name: ?`, `registered: ?`, `available: ?`, `production_safe: ?`, `required_modules: ?`, `missing_modules: ?`

- **Métodos:** `to_json()`



### AIMatcherRegistry

- **Arquivo:** `registry.py` (linha 14)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `_matchers: ?`

- **Métodos:** `register()`, `get()`, `available_names()`, `names()`



### AIMatchingConfig

- **Arquivo:** `config.py` (linha 35)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `enabled: ?`, `policy: ?`, `matchers: ?`, `top_failed_attempts: ?`, `max_candidates: ?`, `max_pairs_per_image: ?`

- **Métodos:** `to_json()`



### AIMatchingInput

- **Arquivo:** `contracts.py` (linha 19)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `source_image: ?`, `reference_image: ?`, `patch: ?`, `image_index: ?`, `candidate_rank: ?`, `source_asset_uri: ?`

- **Métodos:** `metadata()`



### AIMatchingInstallReport

- **Arquivo:** `install_check.py` (linha 54)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `matchers: ?`, `torch_version: ?`, `cuda_available: ?`, `device_name: ?`

- **Métodos:** `to_json()`



### AIMatchingOutput

- **Arquivo:** `contracts.py` (linha 49)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `matcher_name: ?`, `matcher_family: ?`, `status: ?`, `candidates: ?`, `raw_match_count: ?`, `inference_seconds: ?`

- **Métodos:** `to_json()`



### AIMatchingStatusRequest

- **Arquivo:** `ai_matching.py` (linha 14)

- **Tags:** —

- **Campos:** `model_config: ?`, `config: ?`



### AntivirusScanResult

- **Arquivo:** `antivirus.py` (linha 8)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `enabled: ?`, `clean: ?`, `engine: ?`, `message: ?`

- **Métodos:** `to_json()`



### ArtifactListResponse

- **Arquivo:** `jobs.py` (linha 74)

- **Tags:** —

- **Campos:** `job_id: ?`, `artifacts: ?`



### ArtifactRecord

- **Arquivo:** `jobs.py` (linha 65)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `name: ?`, `uri: ?`, `media_type: ?`, `size_bytes: ?`, `created_at: ?`

- **Métodos:** `to_json()`, `from_json()`



### ArtifactSchema

- **Arquivo:** `jobs.py` (linha 32)

- **Tags:** —

- **Campos:** `name: ?`, `uri: ?`, `media_type: ?`, `size_bytes: ?`, `created_at: ?`



### AssetKind

- **Arquivo:** `assets.py` (linha 12)

- **Tags:** —

- **Campos:** `IMAGE: ?`, `REFERENCE: ?`



### AutoAoiDecision

- **Arquivo:** `types.py` (linha 72)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_id: ?`, `asset_uri: ?`, `filename: ?`, `selected: ?`, `strategy: ?`, `confidence: ?`

- **Métodos:** `to_json()`



### AutoAoiPolicy

- **Arquivo:** `types.py` (linha 22)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `mode: ?`, `buffer_percent: ?`, `min_buffer_m: ?`, `max_buffer_m: ?`, `min_score_visual: ?`, `min_score_total: ?`

- **Métodos:** `__post_init__()`, `to_json()`



### AutoAoiPreviewRequest

- **Arquivo:** `location_search.py` (linha 93)

- **Tags:** —

- **Campos:** `mode: ?`, `original_aoi: ?`, `buffer_percent: ?`, `min_buffer_m: ?`, `max_buffer_m: ?`, `min_score_visual: ?`

- **Métodos:** `to_policy()`



### AutoAoiPreviewResponse

- **Arquivo:** `location_search.py` (linha 144)

- **Tags:** —

- **Campos:** `job_id: ?`, `index_id: ?`, `mode: ?`, `policy: ?`, `original_aoi: ?`, `summary: ?`



### AutoAoiResult

- **Arquivo:** `types.py` (linha 154)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `policy: ?`, `original_aoi: ?`, `decisions: ?`, `summary: ?`

- **Métodos:** `to_json()`



### AutoAoiSummary

- **Arquivo:** `types.py` (linha 118)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_count: ?`, `auto_aoi_count: ?`, `consensus_candidate_count: ?`, `topk_union_count: ?`, `fallback_original_count: ?`, `fallback_count: ?`

- **Métodos:** `to_json()`



### BackupResponse

- **Arquivo:** `observability.py` (linha 26)

- **Tags:** —

- **Campos:** `copied_count: ?`, `copied_bytes: ?`, `destination: ?`



### BackupResult

- **Arquivo:** `artifacts.py` (linha 24)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `copied_count: ?`, `copied_bytes: ?`, `destination: ?`

- **Métodos:** `to_json()`



### BatchGeoreferenceReport

- **Arquivo:** `reference_context.py` (linha 97)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `total_images: ?`, `succeeded: ?`, `failed: ?`, `canceled: ?`, `errors: ?`, `reference_render_count: ?`



### BatchImageCandidates

- **Arquivo:** `location_search.py` (linha 66)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_id: ?`, `candidates: ?`, `geojson_path: ?`, `original_filename: ?`

- **Métodos:** `to_json()`



### BatchImageResult

- **Arquivo:** `types.py` (linha 74)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_id: ?`, `status: ?`, `georeference_origin: ?`, `quality_score: ?`, `rmse_px: ?`, `p95_px: ?`

- **Métodos:** `to_json()`



### BatchLocationSearchJobRequest

- **Arquivo:** `location_search.py` (linha 73)

- **Tags:** —

- **Campos:** `index_id: ?`, `query_asset_uris: ?`, `max_candidates_per_image: ?`, `cluster_distance_meters: ?`, `min_images_supporting_cluster: ?`, `search_bounds: ?`



### BatchLocationSearchJobResponse

- **Arquivo:** `location_search.py` (linha 84)

- **Tags:** —

- **Campos:** `job_id: ?`, `index_id: ?`, `images: ?`, `clusters: ?`, `outliers: ?`, `artifacts: ?`



### BatchLocationSearchLike

- **Arquivo:** `service.py` (linha 48)

- **Tags:** —

- **Campos:** `images: ?`, `clusters: ?`, `outliers: ?`



### BatchLocationSearchResult

- **Arquivo:** `location_search.py` (linha 119)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `job_id: ?`, `index_id: ?`, `images: ?`, `clusters: ?`, `outliers: ?`, `artifacts: ?`

- **Métodos:** `to_json()`



### BatchRecoveryConfig

- **Arquivo:** `types.py` (linha 30)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `enabled_by_default: ?`, `max_iterations: ?`, `max_seed_candidates_per_failed_image: ?`, `max_total_pair_attempts: ?`, `max_gpu_seconds: ?`, `max_wall_time_minutes: ?`

- **Métodos:** `to_json()`



### BatchRecoveryCreateRequest

- **Arquivo:** `jobs.py` (linha 84)

- **Tags:** —

- **Campos:** `model_config: ?`, `config: ?`



### BatchRecoveryReport

- **Arquivo:** `types.py` (linha 254)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `original_job_id: ?`, `recovery_job_id: ?`, `original_report_checksum: ?`, `config: ?`, `seeds: ?`, `failed_candidates: ?`

- **Métodos:** `to_json()`, `to_markdown()`



### BatchRecoveryService

- **Arquivo:** `service.py` (linha 29)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `config: ?`, `evaluator: ?`

- **Métodos:** `recover()`, `_report()`



### BenchmarkItem

- **Arquivo:** `matchers.py` (linha 23)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `name: ?`, `source_image: ?`, `target_image: ?`



### Bounds

- **Arquivo:** `geometry.py` (linha 32)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `minx: ?`, `miny: ?`, `maxx: ?`, `maxy: ?`, `crs: ?`

- **Métodos:** `__post_init__()`, `width()`, `height()`, `to_polygon()`, `to_geojson_geometry()`



### BoundsSchema

- **Arquivo:** `location_search.py` (linha 30)

- **Tags:** —

- **Campos:** `minx: ?`, `miny: ?`, `maxx: ?`, `maxy: ?`, `crs: ?`

- **Métodos:** `to_domain()`



### BoundsSchema

- **Arquivo:** `georeferencing.py` (linha 16)

- **Tags:** —

- **Campos:** `model_config: ?`, `minx: ?`, `miny: ?`, `maxx: ?`, `maxy: ?`, `crs: ?`

- **Métodos:** `validate_bounds()`, `to_domain()`, `from_domain()`



### BoundsSchema

- **Arquivo:** `tile_cache.py` (linha 30)

- **Tags:** —

- **Campos:** `minx: ?`, `miny: ?`, `maxx: ?`, `maxy: ?`, `crs: ?`

- **Métodos:** `to_domain()`



### BuildMBTilesIndexRequest

- **Arquivo:** `location_search.py` (linha 65)

- **Tags:** —

- **Campos:** `index_id: ?`, `mbtiles_name: ?`, `zoom: ?`, `source_id: ?`, `max_patches: ?`



### BuildReferenceIndexRequest

- **Arquivo:** `location_search.py` (linha 51)

- **Tags:** —

- **Campos:** `index_id: ?`, `mode: ?`, `source_id: ?`, `kind: ?`, `url_template: ?`, `provider: ?`



### BuildReferenceIndexResponse

- **Arquivo:** `location_search.py` (linha 155)

- **Tags:** —

- **Campos:** `index_id: ?`, `status: ?`, `patch_count: ?`, `descriptor_dimension: ?`, `cost_estimate: ?`, `index_kind: ?`



### CachedReferenceRenderer

- **Arquivo:** `cache.py` (linha 16)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `renderer: ?`, `cache_dir: ?`

- **Métodos:** `__init__()`, `cache_key()`, `render()`, `_render_hash()`, `_load()`



### CachedTile

- **Arquivo:** `types.py` (linha 109)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `coord: ?`, `content: ?`, `content_type: ?`, `url: ?`



### CancelAfterVerifyVerifier

- **Arquivo:** `smoke_sprint4_cancel.py` (linha 66)

- **Tags:** —

- **Métodos:** `verify()`



### CancelAfterVerifyVerifier

- **Arquivo:** `test_reference_context_batch.py` (linha 160)

- **Tags:** `test`

- **Métodos:** `verify()`



### CancelNow

- **Arquivo:** `smoke_sprint13_location_search_guardrails.py` (linha 18)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `is_canceled: ?`



### CancellationToken

- **Arquivo:** `cancellation.py` (linha 11)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `_cancel_requested: ?`

- **Métodos:** `cancel_requested()`, `cancel()`, `throw_if_cancelled()`



### CancellationTokenLike

- **Arquivo:** `index.py` (linha 24)

- **Tags:** —

- **Métodos:** `is_canceled()`



### CandidateAttemptReport

- **Arquivo:** `candidate_pipeline.py` (linha 86)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `patch_id: ?`, `rank: ?`, `score_visual: ?`, `status: ?`, `reason: ?`, `raw_matches: ?`

- **Métodos:** `to_json()`



### CandidateGeoreferenceConfig

- **Arquivo:** `candidate_pipeline.py` (linha 51)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `max_candidates: ?`, `min_visual_score: ?`, `max_tiles: ?`, `zoom: ?`, `matcher_name: ?`, `strict_validation: ?`



### CandidateGeoreferenceFailure

- **Arquivo:** `candidate_pipeline.py` (linha 184)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `attempts: ?`, `reason: ?`



### CandidateGeoreferenceSuccess

- **Arquivo:** `candidate_pipeline.py` (linha 172)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `patch: ?`, `rank: ?`, `score_visual: ?`, `homography: ?`, `warped_image: ?`, `match_set: ?`



### CandidateLike

- **Arquivo:** `service.py` (linha 26)

- **Tags:** —

- **Campos:** `candidate_id: ?`, `patch_id: ?`, `rank: ?`, `bounds: ?`, `score_total: ?`, `score_visual: ?`



### CandidateRegion

- **Arquivo:** `types.py` (linha 118)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `candidate_id: ?`, `patch_id: ?`, `rank: ?`, `bounds: ?`, `score_total: ?`, `score_visual: ?`

- **Métodos:** `to_json()`



### CandidateSelector

- **Arquivo:** `selector.py` (linha 10)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `config: ?`

- **Métodos:** `select()`, `_score()`



### CeleryJobEnqueuer

- **Arquivo:** `jobs.py` (linha 33)

- **Tags:** —

- **Métodos:** `enqueue_georeferencing_job()`



### ClassicalGeoreferenceResult

- **Arquivo:** `types.py` (linha 77)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `status: ?`, `verification: ?`, `homography: ?`, `phase_logs: ?`



### ClassicalGeoreferencingPipeline

- **Arquivo:** `pipeline.py` (linha 17)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `detector: ?`, `matcher: ?`, `estimator: ?`, `verifier: ?`

- **Métodos:** `run()`



### ClassicalStatus

- **Arquivo:** `types.py` (linha 15)

- **Tags:** —

- **Campos:** `SUCCEEDED: ?`, `FAILED: ?`, `NEEDS_REVIEW: ?`



### CogValidationResult

- **Arquivo:** `cog.py` (linha 19)

- **Tags:** —

- **Campos:** `path: ?`, `readable: ?`, `driver: ?`, `crs: ?`, `width: ?`, `height: ?`



### ConsensusCluster

- **Arquivo:** `location_search.py` (linha 92)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `cluster_id: ?`, `supporting_image_count: ?`, `supporting_images: ?`, `bbox: ?`, `mean_score: ?`

- **Métodos:** `to_json()`



### ConsensusClusterLike

- **Arquivo:** `service.py` (linha 42)

- **Tags:** —

- **Campos:** `cluster_id: ?`, `supporting_images: ?`, `bbox: ?`



### CountingDetector

- **Arquivo:** `test_reference_context_batch.py` (linha 45)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** `test`

- **Campos:** `real: ?`, `calls: ?`

- **Métodos:** `detect_and_compute()`



### CountingRenderer

- **Arquivo:** `smoke_sprint3_raster_cache.py` (linha 17)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `renderer: ?`, `calls: ?`

- **Métodos:** `cache_key()`, `render()`



### CountingRenderer

- **Arquivo:** `test_reference_context_batch.py` (linha 25)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** `test`

- **Campos:** `image: ?`, `calls: ?`

- **Métodos:** `cache_key()`, `render()`



### DashboardResponse

- **Arquivo:** `observability.py` (linha 16)

- **Tags:** —

- **Campos:** `dashboard: ?`



### DashboardSnapshot

- **Arquivo:** `types.py` (linha 49)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `job_count: ?`, `status_counts: ?`, `failure_count: ?`, `phase_metrics: ?`, `resource_usage: ?`, `cost_estimate: ?`

- **Métodos:** `to_json()`



### DescriptorMatch

- **Arquivo:** `types.py` (linha 34)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `query_index: ?`, `train_index: ?`, `distance: ?`, `ratio: ?`



### DescriptorStore

- **Arquivo:** `index.py` (linha 40)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `root: ?`, `_cache: ?`, `cache_hits: ?`, `cache_misses: ?`

- **Métodos:** `save()`, `load()`



### DeterministicRecoveryEvaluator

- **Arquivo:** `evaluator.py` (linha 15)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `matcher_used: ?`

- **Métodos:** `evaluate()`



### DiagnosticMosaicBuilder

- **Arquivo:** `diagnostic.py` (linha 24)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `config: ?`

- **Métodos:** `build()`, `_decide_pair()`



### DistortionMetrics

- **Arquivo:** `types.py` (linha 48)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `scale_min: ?`, `scale_max: ?`, `shear_ratio: ?`, `area_ratio: ?`, `condition_number: ?`, `output_width_px: ?`

- **Métodos:** `to_json()`



### DuplicateJobError

- **Arquivo:** `job_repository.py` (linha 21)

- **Tags:** —



### EfficientLoFTRAIMatcher

- **Arquivo:** `efficientloftr_adapter.py` (linha 46)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `weights_path: ?`, `max_image_side: ?`, `max_matches: ?`, `confidence_threshold: ?`, `spatial_nms_px: ?`, `device: ?`

- **Métodos:** `from_config()`, `name()`, `model_name()`, `is_available()`, `match()`, `_match_real()`, `_resolve_device()`, `_empty()`



### ExpirationResult

- **Arquivo:** `artifacts.py` (linha 10)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `expired_count: ?`, `freed_bytes: ?`, `expired_paths: ?`

- **Métodos:** `to_json()`



### ExpireArtifactsResponse

- **Arquivo:** `observability.py` (linha 20)

- **Tags:** —

- **Campos:** `expired_count: ?`, `freed_bytes: ?`, `expired_paths: ?`



### ExplodingDetector

- **Arquivo:** `test_reference_context_batch.py` (linha 55)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** `test`

- **Campos:** `calls: ?`

- **Métodos:** `detect_and_compute()`



### FLANNMatcher

- **Arquivo:** `matching.py` (linha 11)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `ratio_threshold: ?`, `trees: ?`, `checks: ?`

- **Métodos:** `match()`



### FailedImageCandidate

- **Arquivo:** `types.py` (linha 158)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_id: ?`, `status: ?`, `sequence_index: ?`, `thumbnail_uri: ?`, `global_embedding: ?`, `local_features_uri: ?`

- **Métodos:** `to_json()`



### FakeAIMatcher

- **Arquivo:** `fake.py` (linha 13)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `mode: ?`, `name: ?`, `model_name: ?`, `model_version: ?`

- **Métodos:** `is_available()`, `match()`, `_empty()`



### FeatureCache

- **Arquivo:** `feature_cache.py` (linha 31)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `root: ?`, `hits: ?`, `misses: ?`

- **Métodos:** `get_or_compute()`



### FeatureSet

- **Arquivo:** `types.py` (linha 22)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `keypoints_xy: ?`, `descriptors: ?`

- **Métodos:** `count()`



### FixedWindowRateLimiter

- **Arquivo:** `limits.py` (linha 16)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `max_requests: ?`, `window_seconds: ?`, `_buckets: ?`

- **Métodos:** `allow()`, `check()`



### GeoPolygon

- **Arquivo:** `geometry.py` (linha 80)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `geometry: ?`, `crs: ?`

- **Métodos:** `__post_init__()`, `from_geojson()`, `from_wkt()`, `from_shapely()`, `bounds()`, `area_km2()`, `to_geojson_geometry()`



### GeoPolygonSchema

- **Arquivo:** `georeferencing.py` (linha 44)

- **Tags:** —

- **Campos:** `model_config: ?`, `crs: ?`, `geometry: ?`

- **Métodos:** `validate_geojson_type()`, `validate_polygon()`, `to_domain()`, `from_domain()`



### GeometricVerifier

- **Arquivo:** `verifier.py` (linha 9)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `min_inliers: ?`, `min_inlier_ratio: ?`, `max_rmse_px: ?`

- **Métodos:** `verify()`



### GeometryValidationError

- **Arquivo:** `geometry.py` (linha 15)

- **Tags:** —



### GeoreferenceOrigin

- **Arquivo:** `georeferencing.py` (linha 14)

- **Tags:** —

- **Campos:** `PRIMARY_REFERENCE: ?`, `AI_ASSISTED: ?`, `BATCH_PROPAGATION: ?`



### GeoreferenceResult

- **Arquivo:** `georeferencing.py` (linha 21)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image: ?`, `status: ?`, `origin: ?`, `output_uri: ?`, `output_bounds: ?`, `output_crs: ?`

- **Métodos:** `__post_init__()`



### GeoreferenceResultSchema

- **Arquivo:** `georeferencing.py` (linha 277)

- **Tags:** —

- **Campos:** `model_config: ?`, `image: ?`, `status: ?`, `origin: ?`, `output_uri: ?`, `output_bounds: ?`

- **Métodos:** `to_domain()`



### GeoreferencingJobCreateRequest

- **Arquivo:** `jobs.py` (linha 11)

- **Tags:** —

- **Campos:** `model_config: ?`, `images: ?`, `reference: ?`, `aoi: ?`, `config: ?`, `idempotency_key: ?`



### HealthResponse

- **Arquivo:** `health.py` (linha 11)

- **Tags:** —

- **Campos:** `status: ?`, `service: ?`, `environment: ?`



### HomographyResult

- **Arquivo:** `types.py` (linha 44)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `status: ?`, `homography: ?`, `inlier_mask: ?`, `raw_match_count: ?`, `good_match_count: ?`, `inlier_count: ?`



### ImageAsset

- **Arquivo:** `assets.py` (linha 27)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `asset_id: ?`, `uri: ?`, `filename: ?`, `media_type: ?`, `size_bytes: ?`, `width: ?`

- **Métodos:** `__post_init__()`, `suffix()`



### ImageAssetSchema

- **Arquivo:** `georeferencing.py` (linha 72)

- **Tags:** —

- **Campos:** `model_config: ?`, `asset_id: ?`, `uri: ?`, `filename: ?`, `media_type: ?`, `size_bytes: ?`

- **Métodos:** `to_domain()`, `from_domain()`



### ImageCandidatesLike

- **Arquivo:** `service.py` (linha 36)

- **Tags:** —

- **Campos:** `image_id: ?`, `candidates: ?`, `original_filename: ?`



### ImageGeoreferenceWithContextResult

- **Arquivo:** `reference_context.py` (linha 82)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_id: ?`, `status: ?`, `verification: ?`, `homography: ?`, `warped_image: ?`, `cropped_image: ?`



### ImageValidationError

- **Arquivo:** `image_utils.py` (linha 12)

- **Tags:** —



### JobCreateResponse

- **Arquivo:** `jobs.py` (linha 23)

- **Tags:** —

- **Campos:** `job_id: ?`, `status: ?`

- **Métodos:** `from_domain()`



### JobEnqueuer

- **Arquivo:** `jobs.py` (linha 14)

- **Tags:** —

- **Métodos:** `enqueue_georeferencing_job()`



### JobEvent

- **Arquivo:** `jobs.py` (linha 29)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `phase: ?`, `status: ?`, `message: ?`, `metadata: ?`, `created_at: ?`

- **Métodos:** `to_json()`, `from_json()`



### JobEventSchema

- **Arquivo:** `jobs.py` (linha 40)

- **Tags:** —

- **Campos:** `phase: ?`, `status: ?`, `message: ?`, `metadata: ?`, `created_at: ?`



### JobKind

- **Arquivo:** `jobs.py` (linha 9)

- **Tags:** —

- **Campos:** `GEOREFERENCE: ?`, `BATCH_RECOVERY: ?`



### JobLogListResponse

- **Arquivo:** `jobs.py` (linha 79)

- **Tags:** —

- **Campos:** `job_id: ?`, `logs: ?`



### JobNotFoundError

- **Arquivo:** `job_repository.py` (linha 17)

- **Tags:** —



### JobRecord

- **Arquivo:** `jobs.py` (linha 101)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `job_id: ?`, `kind: ?`, `status: ?`, `request_payload: ?`, `idempotency_key: ?`, `result_payload: ?`

- **Métodos:** `with_status()`, `with_artifact()`, `to_json()`, `from_json()`



### JobRepository

- **Arquivo:** `job_repository.py` (linha 25)

- **Tags:** —

- **Métodos:** `ensure_schema()`, `create()`, `get()`, `save()`, `find_by_idempotency_key()`, `list_jobs()`



### JobService

- **Arquivo:** `jobs.py` (linha 21)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `repository: ?`, `artifact_storage: ?`, `enqueuer: ?`, `recovery_defaults: ?`

- **Métodos:** `create_georeferencing_job()`, `create_batch_recovery_job()`, `_create_unavailable_recovery_job()`, `get_recovery_report()`, `get_recovery_graph()`, `get_job()`, `request_cancel()`, `list_artifacts()`



### JobStatus

- **Arquivo:** `jobs.py` (linha 16)

- **Tags:** —

- **Campos:** `QUEUED: ?`, `RUNNING: ?`, `SUCCEEDED: ?`, `FAILED: ?`, `CANCEL_REQUESTED: ?`, `CANCELED: ?`



### JobStatus

- **Arquivo:** `status.py` (linha 8)

- **Tags:** —

- **Campos:** `QUEUED: ?`, `RUNNING: ?`, `SUCCEEDED: ?`, `NEEDS_REVIEW: ?`, `FAILED: ?`, `CANCELED: ?`



### JobStatusResponse

- **Arquivo:** `jobs.py` (linha 48)

- **Tags:** —

- **Campos:** `job_id: ?`, `kind: ?`, `status: ?`, `request_payload: ?`, `result_payload: ?`, `error_message: ?`

- **Métodos:** `from_domain()`



### JsonJobRepository

- **Arquivo:** `job_repository.py` (linha 41)

- **Tags:** —

- **Métodos:** `__init__()`, `ensure_schema()`, `create()`, `get()`, `save()`, `find_by_idempotency_key()`, `list_jobs()`, `_path()`



### LightGlueAIMatcher

- **Arquivo:** `lightglue_adapter.py` (linha 33)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `extractor: ?`, `max_keypoints: ?`, `filter_threshold: ?`, `device: ?`, `fallback_device: ?`, `max_seconds_per_pair: ?`

- **Métodos:** `from_config()`, `name()`, `model_name()`, `is_available()`, `match()`, `_match_real()`, `_resolve_device()`, `_empty()`



### LocalArtifactStorage

- **Arquivo:** `artifact_storage.py` (linha 10)

- **Tags:** —

- **Métodos:** `__init__()`, `job_dir()`, `write_json()`, `write_text()`, `record_existing()`, `resolve()`, `_sanitize_name()`



### LocationSearchConfig

- **Arquivo:** `types.py` (linha 155)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `max_candidates: ?`, `allow_brazil_without_prepared_index: ?`, `min_visual_score: ?`, `cache_descriptors: ?`



### LocationSearchJobRequest

- **Arquivo:** `location_search.py` (linha 177)

- **Tags:** —

- **Campos:** `index_id: ?`, `query_kind: ?`, `query_asset_uri: ?`, `max_candidates: ?`, `search_bounds: ?`, `allow_demo: ?`



### LocationSearchJobResponse

- **Arquivo:** `location_search.py` (linha 186)

- **Tags:** —

- **Campos:** `index_id: ?`, `status: ?`, `candidates: ?`, `cost_estimate: ?`, `used_precomputed_index: ?`, `rendered_whole_brazil: ?`



### LocationSearchRegistry

- **Arquivo:** `location_search.py` (linha 139)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `root: ?`, `upload_dir: ?`, `indexes: ?`, `search_service: ?`

- **Métodos:** `build_fixture_index()`, `build_real_tile_index()`, `get_index()`, `list_indexes()`, `load_batch_location_search_result()`, `derive_auto_aoi_original_aoi()`, `preview_auto_aois_for_batch()`, `_batch_job_dir()`



### LocationSearchResult

- **Arquivo:** `types.py` (linha 163)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `status: ?`, `index_id: ?`, `query_id: ?`, `candidates: ?`, `cost_estimate: ?`, `used_precomputed_index: ?`

- **Métodos:** `to_json()`



### LocationSearchService

- **Arquivo:** `service.py` (linha 26)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `descriptor_cache: ?`, `cache_hits: ?`, `cache_misses: ?`

- **Métodos:** `search()`, `_load_descriptor()`



### MBTilesIndexRequest

- **Arquivo:** `location_search.py` (linha 58)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `mbtiles_path: ?`, `zoom: ?`, `source_id: ?`, `max_patches: ?`



### MBTilesListResponse

- **Arquivo:** `tile_cache.py` (linha 82)

- **Tags:** —

- **Campos:** `mbtiles: ?`



### MBTilesRenderer

- **Arquivo:** `mbtiles.py` (linha 60)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `mbtiles_path: ?`, `zoom: ?`, `tile_size: ?`, `max_tiles: ?`

- **Métodos:** `__init__()`, `cache_key()`, `render()`



### MBTilesWriter

- **Arquivo:** `mbtiles_writer.py` (linha 15)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `path: ?`

- **Métodos:** `initialize()`, `write_tile()`, `update_summary_metadata()`, `_metadata()`



### ManifestArtifact

- **Arquivo:** `manifest.py` (linha 12)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `name: ?`, `path: ?`, `media_type: ?`, `role: ?`

- **Métodos:** `to_json()`



### MatchAnythingAIMatcher

- **Arquivo:** `matchanything_adapter.py` (linha 57)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `weights_path: ?`, `experimental: ?`, `allow_auto_accept: ?`, `max_image_side: ?`, `max_matches: ?`, `device: ?`

- **Métodos:** `from_config()`, `name()`, `model_name()`, `is_available()`, `match()`, `_match_huggingface()`, `_match_classic()`, `_output_from_raw()`



### MatchCandidate

- **Arquivo:** `matching.py` (linha 7)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_x: ?`, `image_y: ?`, `reference_x: ?`, `reference_y: ?`, `distance: ?`, `confidence: ?`

- **Métodos:** `__post_init__()`



### MatchCandidateSchema

- **Arquivo:** `georeferencing.py` (linha 193)

- **Tags:** —

- **Campos:** `model_config: ?`, `image_x: ?`, `image_y: ?`, `reference_x: ?`, `reference_y: ?`, `distance: ?`

- **Métodos:** `to_domain()`, `from_domain()`



### MatchSet

- **Arquivo:** `matching.py` (linha 29)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `matcher_name: ?`, `candidates: ?`, `raw_match_count: ?`, `inlier_count: ?`, `inlier_ratio: ?`, `rmse_px: ?`

- **Métodos:** `__post_init__()`



### MatchSetSchema

- **Arquivo:** `georeferencing.py` (linha 222)

- **Tags:** —

- **Campos:** `model_config: ?`, `matcher_name: ?`, `candidates: ?`, `raw_match_count: ?`, `inlier_count: ?`, `inlier_ratio: ?`

- **Métodos:** `validate_counts()`, `to_domain()`, `from_domain()`



### MethodBenchmarkResult

- **Arquivo:** `matchers.py` (linha 32)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `method: ?`, `item: ?`, `status: ?`, `match_count: ?`, `elapsed_seconds: ?`, `metrics: ?`

- **Métodos:** `to_json()`



### MetricsCollector

- **Arquivo:** `metrics.py` (linha 16)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `phase_metrics: ?`

- **Métodos:** `measure_phase()`, `record_phase()`, `snapshot()`



### MockWMSHandler

- **Arquivo:** `smoke_sprint3_wms_mock.py` (linha 14)

- **Tags:** —

- **Métodos:** `do_GET()`, `log_message()`



### MosaicConfig

- **Arquivo:** `types.py` (linha 99)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `min_confidence: ?`, `min_inliers: ?`, `max_rmse_px: ?`, `min_overlap_ratio: ?`, `max_repetitive_score: ?`, `min_scale: ?`



### MosaicImage

- **Arquivo:** `types.py` (linha 13)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_id: ?`, `image: ?`

- **Métodos:** `width()`, `height()`



### MosaicLayout

- **Arquivo:** `types.py` (linha 118)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `anchor_id: ?`, `transforms_to_anchor: ?`, `selected_edges: ?`



### MosaicResult

- **Arquivo:** `types.py` (linha 127)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `accepted: ?`, `status: ?`, `reason: ?`, `anchor_id: ?`, `decisions: ?`, `layout: ?`

- **Métodos:** `to_json()`



### OperationCancelledError

- **Arquivo:** `cancellation.py` (linha 6)

- **Tags:** —



### OptionalAntivirusScanner

- **Arquivo:** `antivirus.py` (linha 23)

- **Tags:** —

- **Métodos:** `__init__()`, `scan_file()`



### PairDecision

- **Arquivo:** `types.py` (linha 74)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `pair: ?`, `status: ?`, `reason: ?`, `distortion: ?`

- **Métodos:** `to_json()`



### PairMatch

- **Arquivo:** `types.py` (linha 29)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `source_id: ?`, `target_id: ?`, `homography: ?`, `confidence: ?`, `inliers: ?`, `rmse_px: ?`



### PatchInput

- **Arquivo:** `index.py` (linha 30)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `patch_id: ?`, `image: ?`, `bounds: ?`, `source_id: ?`, `zoom: ?`, `quality_score: ?`



### PersistentTileCacheProgress

- **Arquivo:** `persistent_cache.py` (linha 28)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `mbtiles_path: ?`, `source_id: ?`, `requested_tiles: ?`, `downloaded_tiles: ?`, `failed_tiles: ?`, `pending_tiles: ?`

- **Métodos:** `to_json()`



### PersistentTileCacheService

- **Arquivo:** `persistent_cache.py` (linha 56)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Métodos:** `create_or_resume()`



### PhaseMetric

- **Arquivo:** `types.py` (linha 11)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `phase: ?`, `duration_ms: ?`, `status: ?`, `job_id: ?`, `metadata: ?`, `created_at: ?`

- **Métodos:** `to_json()`



### PostgresJobRepository

- **Arquivo:** `job_repository.py` (linha 105)

- **Tags:** —

- **Métodos:** `__init__()`, `_connect()`, `ensure_schema()`, `create()`, `get()`, `save()`, `find_by_idempotency_key()`, `list_jobs()`



### PriorGpkgUploadResponse

- **Arquivo:** `location_search.py` (linha 481)

- **Tags:** —

- **Campos:** `name: ?`, `path: ?`, `size_bytes: ?`



### RansacHomographyEstimator

- **Arquivo:** `homography.py` (linha 20)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `min_matches: ?`, `reprojection_threshold_px: ?`, `confidence: ?`, `max_iterations: ?`

- **Métodos:** `estimate()`



### RasterWindowRenderer

- **Arquivo:** `raster.py` (linha 24)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `raster_path: ?`, `max_pixels: ?`

- **Métodos:** `__init__()`, `cache_key()`, `render()`



### RateLimitExceededError

- **Arquivo:** `limits.py` (linha 7)

- **Tags:** —



### RateLimiter

- **Arquivo:** `fetcher.py` (linha 15)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `min_interval_seconds: ?`, `_last_request_at: ?`

- **Métodos:** `wait()`



### RealIndexRequest

- **Arquivo:** `location_search.py` (linha 45)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `source_id: ?`, `kind: ?`, `url_template: ?`, `bounds: ?`, `zoom: ?`, `accepted_terms: ?`



### RealReferenceJobInput

- **Arquivo:** `candidate_pipeline.py` (linha 193)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `source_id: ?`, `kind: ?`, `url_template: ?`, `bounds: ?`, `accepted_terms: ?`, `provider: ?`



### RecoveryAttempt

- **Arquivo:** `types.py` (linha 180)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `failed_image_id: ?`, `seed_image_id: ?`, `candidate_rank: ?`, `matcher_used: ?`, `raw_matches: ?`, `inliers: ?`

- **Métodos:** `to_json()`



### RecoveryAttemptEvaluator

- **Arquivo:** `types.py` (linha 320)

- **Tags:** —

- **Métodos:** `evaluate()`



### RecoveryDefaults

- **Arquivo:** `config.py` (linha 8)

- **Tags:** —

- **Campos:** `mode: ?`, `max_attempts_per_image: ?`, `max_classical_attempts_per_image: ?`, `mosaic_retry_radii: ?`, `preprocess_modes: ?`, `diagnostic_artifacts: ?`



### RecoveryGraph

- **Arquivo:** `types.py` (linha 242)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `nodes: ?`, `edges: ?`

- **Métodos:** `to_json()`



### RecoveryGraphEdge

- **Arquivo:** `types.py` (linha 220)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `source_seed_id: ?`, `target_image_id: ?`, `status: ?`, `accepted: ?`, `matcher_used: ?`, `quality_score: ?`

- **Métodos:** `to_json()`



### RecoveryGraphResponse

- **Arquivo:** `jobs.py` (linha 95)

- **Tags:** —

- **Campos:** `job_id: ?`, `graph: ?`



### RecoveryOrigin

- **Arquivo:** `types.py` (linha 21)

- **Tags:** —

- **Campos:** `PRIMARY_REFERENCE: ?`, `AI_ASSISTED: ?`, `BATCH_PROPAGATION: ?`, `NEEDS_REVIEW: ?`, `FAILED: ?`



### RecoveryReportResponse

- **Arquivo:** `jobs.py` (linha 90)

- **Tags:** —

- **Campos:** `job_id: ?`, `report: ?`



### RecoveryStatus

- **Arquivo:** `types.py` (linha 13)

- **Tags:** —

- **Campos:** `SUCCEEDED: ?`, `FAILED: ?`, `NEEDS_REVIEW: ?`, `CANCELED: ?`, `SKIPPED: ?`



### ReferenceAsset

- **Arquivo:** `assets.py` (linha 63)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `asset_id: ?`, `reference_type: ?`, `uri: ?`, `crs: ?`, `bounds: ?`, `metadata: ?`

- **Métodos:** `__post_init__()`



### ReferenceAssetSchema

- **Arquivo:** `georeferencing.py` (linha 104)

- **Tags:** —

- **Campos:** `model_config: ?`, `asset_id: ?`, `reference_type: ?`, `uri: ?`, `crs: ?`, `bounds: ?`

- **Métodos:** `to_domain()`, `from_domain()`



### ReferenceContext

- **Arquivo:** `context.py` (linha 12)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `context_id: ?`, `reference: ?`, `rendered_image_uri: ?`, `bounds: ?`, `crs: ?`, `pixel_size_x: ?`

- **Métodos:** `__post_init__()`



### ReferenceContextBuilder

- **Arquivo:** `reference_context.py` (linha 117)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `renderer: ?`, `detector: ?`, `feature_cache: ?`, `reference_asset: ?`

- **Métodos:** `build()`, `_context_hash()`, `_feature_hash()`



### ReferenceContextBundle

- **Arquivo:** `reference_context.py` (linha 70)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `context: ?`, `rendered_reference: ?`, `reference_features: ?`, `cache_hit: ?`, `build_seconds: ?`, `phase_logs: ?`



### ReferenceContextSchema

- **Arquivo:** `georeferencing.py` (linha 136)

- **Tags:** —

- **Campos:** `model_config: ?`, `context_id: ?`, `reference: ?`, `rendered_image_uri: ?`, `bounds: ?`, `crs: ?`

- **Métodos:** `reject_heavy_arrays()`, `to_domain()`, `from_domain()`



### ReferenceFeatureCache

- **Arquivo:** `reference_context.py` (linha 33)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `cache_dir: ?`

- **Métodos:** `__init__()`, `load()`, `save()`, `keypoints_path()`, `descriptors_path()`



### ReferenceIndex

- **Arquivo:** `types.py` (linha 51)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `index_id: ?`, `version: ?`, `source_id: ?`, `crs: ?`, `storage_dir: ?`, `status: ?`

- **Métodos:** `is_ready()`, `to_json()`



### ReferenceIndexBuilder

- **Arquivo:** `index.py` (linha 106)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `descriptor_bins: ?`

- **Métodos:** `build()`, `summary()`



### ReferenceIndexCatalogItem

- **Arquivo:** `location_search.py` (linha 166)

- **Tags:** —

- **Campos:** `index_id: ?`, `status: ?`, `patch_count: ?`, `descriptor_dimension: ?`, `index_kind: ?`, `real_reference_index: ?`



### ReferenceIndexStatus

- **Arquivo:** `types.py` (linha 11)

- **Tags:** —

- **Campos:** `BUILDING: ?`, `READY: ?`, `CANCELED: ?`



### ReferenceIndexSummary

- **Arquivo:** `types.py` (linha 92)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `index_id: ?`, `status: ?`, `patch_count: ?`, `descriptor_dimension: ?`, `storage_dir: ?`, `cache_hits: ?`

- **Métodos:** `to_json()`



### ReferencePatch

- **Arquivo:** `types.py` (linha 24)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `patch_id: ?`, `bounds: ?`, `image_uri: ?`, `descriptor_uri: ?`, `embedding_uri: ?`, `feature_count: ?`

- **Métodos:** `to_json()`



### ReferenceRenderError

- **Arquivo:** `types.py` (linha 12)

- **Tags:** —



### ReferenceRenderer

- **Arquivo:** `types.py` (linha 38)

- **Tags:** —

- **Métodos:** `render()`, `cache_key()`



### ReferenceSeed

- **Arquivo:** `types.py` (linha 118)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_id: ?`, `output_cog_uri: ?`, `bbox: ?`, `crs: ?`, `quality_score: ?`, `georeference_origin: ?`

- **Métodos:** `to_json()`



### ReferenceSeedCatalog

- **Arquivo:** `catalog.py` (linha 16)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `config: ?`

- **Métodos:** `build()`, `is_eligible()`



### ReferenceSource

- **Arquivo:** `reference_sources.py` (linha 28)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `id: ?`, `name: ?`, `kind: ?`, `uri: ?`, `url_template: ?`, `provider: ?`

- **Métodos:** `to_json()`



### ReferenceSourceKind

- **Arquivo:** `reference_sources.py` (linha 17)

- **Tags:** —

- **Campos:** `CATALOG: ?`, `XYZ: ?`, `QUADKEY: ?`, `WMS: ?`, `WMTS: ?`, `MBTILES: ?`



### ReferenceSourceListResponse

- **Arquivo:** `reference_sources.py` (linha 17)

- **Tags:** —

- **Campos:** `sources: ?`, `disclaimer: ?`



### ReferenceSourceValidationRequest

- **Arquivo:** `reference_sources.py` (linha 22)

- **Tags:** —

- **Campos:** `reference: ?`, `accepted_terms: ?`



### ReferenceSourceValidationResponse

- **Arquivo:** `reference_sources.py` (linha 27)

- **Tags:** —

- **Campos:** `valid: ?`, `reason: ?`, `disclaimer: ?`



### ReferenceType

- **Arquivo:** `assets.py` (linha 17)

- **Tags:** —

- **Campos:** `RASTER: ?`, `COG: ?`, `MBTILES: ?`, `WMS: ?`, `WMTS: ?`, `XYZ: ?`



### RenderedReference

- **Arquivo:** `types.py` (linha 17)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image: ?`, `bounds: ?`, `crs: ?`, `pixel_size_x: ?`, `pixel_size_y: ?`, `color_space: ?`

- **Métodos:** `width()`, `height()`



### ResourceUsage

- **Arquivo:** `types.py` (linha 31)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `cpu_percent: ?`, `memory_rss_mb: ?`, `gpu_available: ?`, `gpu_name: ?`, `gpu_memory_allocated_mb: ?`

- **Métodos:** `to_json()`



### RootSIFTDetector

- **Arquivo:** `features.py` (linha 16)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `nfeatures: ?`, `contrast_threshold: ?`, `edge_threshold: ?`, `sigma: ?`, `eps: ?`

- **Métodos:** `detect_and_compute()`



### RuntimeCapabilities

- **Arquivo:** `runtime.py` (linha 10)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `environment: ?`, `synthetic_demo_enabled: ?`, `demo_indexes_enabled: ?`, `aoi_fallback_enabled: ?`, `production_hardening_enabled: ?`

- **Métodos:** `to_json()`



### RuntimeCapabilitiesResponse

- **Arquivo:** `runtime.py` (linha 16)

- **Tags:** —

- **Campos:** `capabilities: ?`



### RuntimeCleanupRequest

- **Arquivo:** `runtime.py` (linha 20)

- **Tags:** —

- **Campos:** `uploads: ?`, `artifacts: ?`, `reference_indexes: ?`



### RuntimeCleanupResponse

- **Arquivo:** `runtime.py` (linha 26)

- **Tags:** —

- **Campos:** `removed_paths: ?`, `removed_files: ?`, `removed_bytes: ?`, `preserved_paths: ?`



### SampleBatch

- **Arquivo:** `test_sprint21_1_auto_aoi.py` (linha 35)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** `test`

- **Campos:** `images: ?`, `clusters: ?`, `outliers: ?`



### SampleBatch

- **Arquivo:** `test_sprint21_2_auto_aoi_policy_modes.py` (linha 28)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** `test`

- **Campos:** `images: ?`, `clusters: ?`, `outliers: ?`



### SampleCandidate

- **Arquivo:** `test_sprint21_1_auto_aoi.py` (linha 10)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** `test`

- **Campos:** `candidate_id: ?`, `patch_id: ?`, `rank: ?`, `bounds: ?`, `score_total: ?`, `score_visual: ?`



### SampleCandidate

- **Arquivo:** `test_sprint21_2_auto_aoi_policy_modes.py` (linha 10)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** `test`

- **Campos:** `candidate_id: ?`, `patch_id: ?`, `rank: ?`, `bounds: ?`, `score_total: ?`, `score_visual: ?`



### SampleCluster

- **Arquivo:** `test_sprint21_1_auto_aoi.py` (linha 28)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** `test`

- **Campos:** `cluster_id: ?`, `supporting_images: ?`, `bbox: ?`



### SampleImageCandidates

- **Arquivo:** `test_sprint21_1_auto_aoi.py` (linha 21)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** `test`

- **Campos:** `image_id: ?`, `candidates: ?`, `original_filename: ?`



### SampleImageCandidates

- **Arquivo:** `test_sprint21_2_auto_aoi_policy_modes.py` (linha 21)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** `test`

- **Campos:** `image_id: ?`, `candidates: ?`, `original_filename: ?`



### SearchStatus

- **Arquivo:** `types.py` (linha 17)

- **Tags:** —

- **Campos:** `SUCCEEDED: ?`, `FAILED: ?`, `CANCELED: ?`



### ServiceStatus

- **Arquivo:** `status.py` (linha 4)

- **Tags:** —

- **Campos:** `OK: ?`



### Settings

- **Arquivo:** `config.py` (linha 24)

- **Tags:** —

- **Campos:** `model_config: ?`, `env: ?`, `api_host: ?`, `api_port: ?`, `workdir: ?`, `upload_dir: ?`

- **Métodos:** `job_repository_dir()`, `required_directories()`, `ensure_directories()`



### SmokeBatch

- **Arquivo:** `smoke_sprint21_auto_aoi.py` (linha 53)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `images: ?`, `clusters: ?`, `outliers: ?`



### SmokeCandidate

- **Arquivo:** `smoke_sprint21_auto_aoi.py` (linha 28)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `candidate_id: ?`, `patch_id: ?`, `rank: ?`, `bounds: ?`, `score_total: ?`, `score_visual: ?`



### SmokeCluster

- **Arquivo:** `smoke_sprint21_auto_aoi.py` (linha 46)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `cluster_id: ?`, `supporting_images: ?`, `bbox: ?`



### SmokeImage

- **Arquivo:** `smoke_sprint21_auto_aoi.py` (linha 39)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_id: ?`, `candidates: ?`, `original_filename: ?`



### SmokeRenderer

- **Arquivo:** `smoke_sprint4_batch_context.py` (linha 20)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `image: ?`, `calls: ?`

- **Métodos:** `cache_key()`, `render()`



### SmokeRenderer

- **Arquivo:** `smoke_sprint4_cancel.py` (linha 19)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** —

- **Campos:** `image: ?`

- **Métodos:** `cache_key()`, `render()`



### SourceAuditFinding

- **Arquivo:** `audit.py` (linha 9)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `source_id: ?`, `severity: ?`, `code: ?`, `message: ?`

- **Métodos:** `to_json()`



### StrongGeometricVerifier

- **Arquivo:** `strong_verifier.py` (linha 102)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `config: ?`

- **Métodos:** `verify_points()`



### StrongVerificationConfig

- **Arquivo:** `strong_verifier.py` (linha 16)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `min_matches: ?`, `min_inliers: ?`, `min_inlier_ratio: ?`, `max_rmse_px: ?`, `max_p95_px: ?`, `max_leave_one_out_rmse_px: ?`



### StrongVerificationMetrics

- **Arquivo:** `strong_verifier.py` (linha 42)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `method: ?`, `raw_match_count: ?`, `inlier_count: ?`, `inlier_ratio: ?`, `rmse_px: ?`, `median_error_px: ?`

- **Métodos:** `to_json()`



### StrongVerificationResult

- **Arquivo:** `strong_verifier.py` (linha 84)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `status: ?`, `accepted: ?`, `reasons: ?`, `metrics: ?`, `homography: ?`, `inlier_mask: ?`

- **Métodos:** `to_json()`



### SyncEnqueuer

- **Arquivo:** `smoke_sprint18_production_hardening.py` (linha 19)

- **Tags:** —

- **Métodos:** `__init__()`, `enqueue_georeferencing_job()`



### SyncEnqueuer

- **Arquivo:** `test_jobs_api.py` (linha 15)

- **Tags:** `test`

- **Métodos:** `__init__()`, `enqueue_georeferencing_job()`



### SyncEnqueuer

- **Arquivo:** `test_sprint15_real_source_guardrails.py` (linha 14)

- **Tags:** `test`

- **Métodos:** `__init__()`, `enqueue_georeferencing_job()`



### SyncEnqueuer

- **Arquivo:** `test_sprint18_production_hardening.py` (linha 14)

- **Tags:** `test`

- **Métodos:** `__init__()`, `enqueue_georeferencing_job()`



### SyncEnqueuer

- **Arquivo:** `test_jobs_service.py` (linha 12)

- **Tags:** `test`

- **Métodos:** `__init__()`, `enqueue_georeferencing_job()`



### TileCacheError

- **Arquivo:** `types.py` (linha 18)

- **Tags:** —



### TileCacheJobRequest

- **Arquivo:** `tile_cache.py` (linha 47)

- **Tags:** —

- **Campos:** `source_id: ?`, `accepted_terms: ?`, `bounds: ?`, `min_zoom: ?`, `max_zoom: ?`, `mbtiles_name: ?`



### TileCacheProgressResponse

- **Arquivo:** `tile_cache.py` (linha 66)

- **Tags:** —

- **Campos:** `job_id: ?`, `mbtiles_path: ?`, `source_id: ?`, `requested_tiles: ?`, `downloaded_tiles: ?`, `failed_tiles: ?`



### TileCacheRequest

- **Arquivo:** `types.py` (linha 71)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `source: ?`, `bounds: ?`, `zoom_min: ?`, `zoom_max: ?`, `output_path: ?`, `max_tiles: ?`

- **Métodos:** `validate()`



### TileCacheService

- **Arquivo:** `cache.py` (linha 11)

- **Tags:** —

- **Métodos:** `create_mbtiles()`



### TileCacheSummary

- **Arquivo:** `types.py` (linha 117)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `mbtiles_path: ?`, `source_id: ?`, `zoom_min: ?`, `zoom_max: ?`, `requested_tiles: ?`, `written_tiles: ?`



### TileCoord

- **Arquivo:** `types.py` (linha 102)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `z: ?`, `x: ?`, `y: ?`



### TileFetcher

- **Arquivo:** `fetcher.py` (linha 32)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `source: ?`, `timeout_seconds: ?`, `retries: ?`, `backoff_seconds: ?`, `user_agent: ?`, `rate_limiter: ?`

- **Métodos:** `build_url()`, `fetch()`



### TileLike

- **Arquivo:** `mock_tiles.py` (linha 11)

- **Tags:** —

- **Métodos:** `z()`, `x()`, `y()`



### TileRange

- **Arquivo:** `mbtiles_index.py` (linha 27)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `zoom: ?`, `x_min: ?`, `x_max: ?`, `y_min: ?`, `y_max: ?`

- **Métodos:** `expand()`, `contains()`



### TileReferenceIndexConfig

- **Arquivo:** `tile_index.py` (linha 23)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `source_id: ?`, `kind: ?`, `url_template: ?`, `bounds: ?`, `zoom: ?`, `accepted_terms: ?`



### TileSource

- **Arquivo:** `types.py` (linha 23)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `id: ?`, `kind: ?`, `url_template: ?`, `accepted_terms: ?`, `name: ?`, `attribution: ?`

- **Métodos:** `validate_for_cache()`



### TileSourceKind

- **Arquivo:** `types.py` (linha 9)

- **Tags:** —

- **Campos:** `XYZ: ?`, `WMTS: ?`, `WMS: ?`, `QUADKEY: ?`



### UploadImageResponse

- **Arquivo:** `uploads.py` (linha 27)

- **Tags:** —

- **Campos:** `upload_id: ?`, `asset_uri: ?`, `filename: ?`, `content_type: ?`, `size_bytes: ?`



### UploadTooLargeError

- **Arquivo:** `limits.py` (linha 11)

- **Tags:** —



### VerificationResult

- **Arquivo:** `types.py` (linha 61)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `status: ?`, `accepted: ?`, `reasons: ?`, `raw_match_count: ?`, `good_match_count: ?`, `inlier_count: ?`



### WMSGetMapRenderer

- **Arquivo:** `wms.py` (linha 19)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `base_url: ?`, `layers: ?`, `styles: ?`, `image_format: ?`, `version: ?`, `timeout_seconds: ?`

- **Métodos:** `cache_key()`, `render()`, `_build_url()`, `_fetch_with_retry()`



### _AIAttemptResult

- **Arquivo:** `candidate_pipeline.py` (linha 906)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `accepted: ?`, `report: ?`, `homography: ?`, `match_set: ?`



### _AutoAoiFallbackLevel

- **Arquivo:** `tasks.py` (linha 300)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `name: ?`, `source: ?`, `buffer_percent: ?`, `top_k: ?`



### _AutoAoiRuntimeState

- **Arquivo:** `tasks.py` (linha 290)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `enabled: ?`, `decision: ?`, `reference: ?`, `selected_bounds: ?`, `reason: ?`, `warnings: ?`



### _BootstrapSeed

- **Arquivo:** `tasks.py` (linha 283)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image_index: ?`, `patch: ?`, `confidence: ?`



### _CanceledToken

- **Arquivo:** `test_sprint13_location_search.py` (linha 142)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** `test`

- **Campos:** `is_canceled: ?`



### _CandidateState

- **Arquivo:** `service.py` (linha 635)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `candidate: ?`, `cluster_id: ?`, `was_outlier: ?`



### _CeleryStub

- **Arquivo:** `smoke_sprint26_production_demo_hardening.py` (linha 21)

- **Tags:** —

- **Métodos:** `__init__()`, `task()`



### _CeleryStub

- **Arquivo:** `test_sprint21_4_auto_aoi_worker_helpers.py` (linha 19)

- **Tags:** `test`

- **Métodos:** `__init__()`, `task()`



### _CountingRenderer

- **Arquivo:** `test_reference_renderers.py` (linha 214)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** `test`

- **Campos:** `calls: ?`

- **Métodos:** `cache_key()`, `render()`



### _FakeHeaders

- **Arquivo:** `test_reference_renderers.py` (linha 121)

- **Anotações:** `@dataclass(slots=True)`

- **Tags:** `test`

- **Campos:** `content_type: ?`

- **Métodos:** `get()`



### _FakeResponse

- **Arquivo:** `test_reference_renderers.py` (linha 130)

- **Tags:** `test`

- **Métodos:** `__init__()`, `__enter__()`, `__exit__()`, `read()`



### _Feature

- **Arquivo:** `geojson.py` (linha 15)

- **Tags:** —

- **Campos:** `type: ?`, `geometry: ?`, `properties: ?`



### _FeatureCollection

- **Arquivo:** `geojson.py` (linha 21)

- **Tags:** —

- **Campos:** `type: ?`, `name: ?`, `features: ?`



### _GeneratedArtifacts

- **Arquivo:** `tasks.py` (linha 172)

- **Tags:** —

- **Métodos:** `__init__()`



### _JobCanceled

- **Arquivo:** `tasks.py` (linha 278)

- **Tags:** —



### _MatchVerificationResult

- **Arquivo:** `candidate_pipeline.py` (linha 898)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `accepted: ?`, `report: ?`, `homography: ?`, `match_set: ?`



### _PreparedImage

- **Arquivo:** `candidate_pipeline.py` (linha 891)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image: ?`, `scale_x: ?`, `scale_y: ?`



### _SmokeTileHandler

- **Arquivo:** `smoke_sprint9_tile_cache.py` (linha 29)

- **Tags:** —

- **Campos:** `requests: ?`, `user_agents: ?`

- **Métodos:** `do_GET()`, `log_message()`



### _TileHandler

- **Arquivo:** `test_sprint9_tile_cache.py` (linha 33)

- **Tags:** `test`

- **Campos:** `body: ?`, `content_type: ?`, `status_code: ?`, `requests: ?`, `user_agents: ?`

- **Métodos:** `do_GET()`, `log_message()`



### _WarpedOutput

- **Arquivo:** `candidate_pipeline.py` (linha 914)

- **Anotações:** `@dataclass(frozen=True, slots=True)`

- **Tags:** —

- **Campos:** `image: ?`, `bounds: ?`, `metadata: ?`




## Guia para Agentes de IA

Este documento é gerado automaticamente pelo **Code Atlas**. Use-o junto com a ferramenta `atlas_get_context` para navegar no grafo.

### API de Contexto (para Agentes)


O servidor Code Atlas expõe endpoints de contexto estruturado:


| Endpoint | Descrição |

|----------|-----------|

| `GET /api/context/{node_id}` | ContextPackage completo de um nó (callers, callees, deps, endpoints) |

| `GET /api/node/{node_id}` | Dados do nó + arestas conectadas |

| `GET /api/search?q=nome` | Busca por label, tipo, tag ou arquivo |

| `GET /api/graph` | Grafo completo em formato Cytoscape JSON |

| `GET /api/docs/raw` | Este documento como JSON `{"markdown": ...}` |


> **Dica para IAs:** Para diagnosticar um bug em qualquer endpoint, consulte primeiro
> `GET /api/context/{method_node_id}` do método do Controller. O campo
> `structural_context.callees` mostra quais métodos do Service são chamados.
> Depois consulte o context do método do Service para ver seus `depends_on`
> (que apontam para Models/DTOs com possíveis erros de mapping).


### Como Rastrear uma Requisição

Para entender o fluxo completo de qualquer endpoint:
1. Encontre o endpoint na tabela acima
2. Localize o método Java correspondente no Controller
3. Siga as arestas `CALLS` para o(s) Service(s)
4. Verifique os DTOs de entrada/saída
5. O Model/Entity é o objeto central de domínio


### Onde Procurar por Tipo de Problema


| Problema | Onde Verificar |

|----------|----------------|

| Bug no retorno de dados | Service + método `toResponseDTO()` |

| Erro de validação (400) | Service + RequestDTO |

| Endpoint não encontrado (404) | Controller + `@RequestMapping` |

| Erro na estrutura do endpoint | Controller + `@GetMapping`/`@PostMapping` |

| Dados incorretos na resposta | Service + ResponseDTO |

| Problema de persistência | Repository + Model/Entity |

