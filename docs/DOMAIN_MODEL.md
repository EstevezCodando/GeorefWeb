# Modelo de Domínio — Georref Webservice

> **Versão**: 1.0 | Todos os objetos de domínio são `frozen=True` — sem mutação in-place.

## 1. Visão Geral

```mermaid
classDiagram
    class JobRecord {
        +job_id: str
        +kind: JobKind
        +status: JobStatus
        +request_payload: dict
        +idempotency_key: str | None
        +result_payload: dict | None
        +error_message: str | None
        +artifacts: tuple[ArtifactRecord]
        +logs: tuple[JobEvent]
        +created_at: datetime
        +updated_at: datetime
        +with_status(new_status, event) JobRecord
        +with_artifact(artifact) JobRecord
        +to_json() dict
        +from_json(data) JobRecord
    }

    class JobEvent {
        +phase: str
        +status: str
        +message: str | None
        +metadata: dict
        +created_at: datetime
    }

    class ArtifactRecord {
        +name: str
        +uri: str
        +media_type: str
        +size_bytes: int
        +created_at: datetime
    }

    class Bounds {
        +minx: float
        +miny: float
        +maxx: float
        +maxy: float
        +crs: str
        +width: float
        +height: float
        +to_polygon() Polygon
        +to_geojson_geometry() dict
    }

    class MatchCandidate {
        +image_x: float
        +image_y: float
        +reference_x: float
        +reference_y: float
        +distance: float
        +confidence: float
        +accepted: bool
        +rejection_reason: str | None
    }

    class MatchSet {
        +matcher_name: str
        +candidates: tuple[MatchCandidate]
        +raw_match_count: int
        +inlier_count: int
        +inlier_ratio: float
        +rmse_px: float
        +median_error_px: float
        +p95_error_px: float
    }

    JobRecord "1" *-- "0..*" JobEvent : logs
    JobRecord "1" *-- "0..*" ArtifactRecord : artifacts
    MatchSet "1" *-- "1..*" MatchCandidate : candidates
```

---

## 2. Enumerações

### `JobStatus` — Máquina de estados do job

```mermaid
stateDiagram-v2
    [*] --> QUEUED : create_georeferencing_job()
    QUEUED --> RUNNING : worker inicia processamento
    RUNNING --> SUCCEEDED : pipeline concluído com sucesso
    RUNNING --> FAILED : pipeline falhou (sem retry)
    RUNNING --> CANCEL_REQUESTED : request_cancel() chamado
    CANCEL_REQUESTED --> CANCELED : worker detecta cancelamento
    RUNNING --> ERROR : exceção inesperada no worker
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
    ERROR --> [*]
    note right of SUCCEEDED : pode ter NEEDS_REVIEW se qualidade baixa
    RUNNING --> NEEDS_REVIEW
    NEEDS_REVIEW --> [*]
```

| Status           | Descrição                                               |
|---|---|
| `QUEUED`         | Criado, aguardando worker                               |
| `RUNNING`        | Worker está processando                                 |
| `SUCCEEDED`      | Concluído com artefatos georreferenciados               |
| `NEEDS_REVIEW`   | Concluído mas qualidade abaixo do limiar configurado    |
| `FAILED`         | Falhou — motivo em `error_message`                      |
| `CANCEL_REQUESTED`| Cancelamento solicitado, worker ainda não detectou     |
| `CANCELED`       | Cancelado com sucesso                                   |
| `ERROR`          | Exceção inesperada no worker (bug)                      |

### `JobKind`

| Valor            | Descrição                                               |
|---|---|
| `GEOREFERENCE`   | Job de georreferenciamento de imagem(ns)                |
| `BATCH_RECOVERY` | Reprocessamento de falhas de um job batch               |

---

## 3. `JobRecord` — Entidade central

Representa um job persistido. Imutável — toda alteração cria novo objeto via builder methods.

```python
# Criar novo status (imutável)
updated = job.with_status(
    JobStatus.SUCCEEDED,
    event=JobEvent(phase="complete", status="succeeded", message="OK"),
)

# Adicionar artefato
with_artifact = job.with_artifact(
    ArtifactRecord(name="result.geojson", uri="/artifacts/job-id/result.geojson", ...)
)
```

### Invariantes
- `job_id` é UUID v4, gerado no momento da criação
- `idempotency_key` é único por backend de repositório (constraint UNIQUE no PostgreSQL)
- `created_at` e `updated_at` são sempre UTC
- `logs` e `artifacts` são imutáveis — nunca removidos, apenas adicionados

---

## 4. `Bounds` — Value object geométrico

Representa um envelope retangular com CRS explícito.

```python
bounds = Bounds(minx=-47.9, miny=-16.1, maxx=-47.8, maxy=-15.9, crs="EPSG:4326")
polygon = bounds.to_polygon()  # shapely.Polygon
geojson = bounds.to_geojson_geometry()  # {"type": "Polygon", "coordinates": [...]}
```

### Validações automáticas
- Para `EPSG:4326`: longitude em [-180, 180], latitude em [-90, 90]
- Para `EPSG:3857`: coordenadas dentro dos limites do Web Mercator
- `minx < maxx` e `miny < maxy` (exceto wrap-around meridiano)

---

## 5. `MatchSet` — Resultado de matching

Agrega as métricas de qualidade de correspondência de um par imagem/referência.

### Invariantes
- `inlier_count <= raw_match_count`
- `inlier_ratio` em [0.0, 1.0]
- `rmse_px`, `median_error_px`, `p95_error_px` ≥ 0
- `matcher_name` não pode ser vazio

---

## 6. `ArtifactRecord` — Artefato gerado

| Campo       | Tipo   | Descrição                                       |
|---|---|---|
| `name`      | `str`  | Nome do arquivo (sem path)                      |
| `uri`       | `str`  | URI de acesso (caminho absoluto ou `s3://...`)  |
| `media_type`| `str`  | MIME type (`image/tiff`, `application/geo+json`) |
| `size_bytes`| `int`  | Tamanho em bytes no momento da escrita          |

### Tipos de artefatos gerados por job bem-sucedido

| Arquivo                    | MIME                        | Descrição                         |
|---|---|---|
| `result.tif` (COG)         | `image/tiff`                | GeoTIFF Cloud Optimized            |
| `result.geojson`           | `application/geo+json`      | Footprint + metadados              |
| `result.gpkg`              | `application/geopackage+sqlite3` | GeoPackage com geometria      |
| `stac_item.json`           | `application/json`          | STAC Item para catálogo            |
| `match_diagnostics.json`   | `application/json`          | Diagnósticos de matching           |
| `report.html`              | `text/html`                 | Relatório visual (opcional)        |

---

## 7. `ReferenceContext` — Contexto de referência batch

Usado no processamento batch para renderizar a referência apenas uma vez e reutilizá-la para todas as imagens do lote.

| Campo             | Tipo    | Descrição                                         |
|---|---|---|
| `context_id`      | `str`   | Hash determinístico da referência + bounds        |
| `rendered_image_uri` | `str` | URI da imagem de referência renderizada         |
| `bounds`          | `Bounds`| Bounds geográficos da referência                  |
| `pixel_size_x/y`  | `float` | Tamanho do pixel em metros                        |
| `feature_count`   | `int`   | Número de keypoints extraídos                     |
