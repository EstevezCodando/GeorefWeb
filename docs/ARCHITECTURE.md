# Arquitetura — Georref Webservice

> **Versão**: 1.0 | **Última atualização**: 2026-06-04

## 1. Visão Geral

O **Georref Webservice** é um serviço REST para **georreferenciamento automático de imagens históricas**. Ele recebe imagens digitalizadas, as cruza com dados de referência geoespacial (tiles XYZ, WMS, MBTiles) usando visão computacional clássica e opcionalmente modelos de IA (LightGlue, EfficientLoFTR, MatchAnything), e produz artefatos georreferenciados (COG, GeoJSON, GeoPackage, STAC).

### Fluxo macro

```
Cliente HTTP
    │
    ▼
┌─────────────────────┐
│   FastAPI (API)     │  app/api/
│   10 routers        │  HTTP 8000
└────────┬────────────┘
         │ cria JobRecord + enfileira
         ▼
┌─────────────────────┐
│  Redis (Celery)     │  broker de tarefas
└────────┬────────────┘
         │ consome tarefa
         ▼
┌─────────────────────┐
│  Worker Celery      │  app/workers/
│  (processo separado)│
└────────┬────────────┘
         │ executa pipeline
         ▼
┌─────────────────────┐
│  Pipeline CV + IA   │  app/core/georeferencing/
│  Matching + Verif.  │  app/core/cv/, app/core/ai_matching/
└────────┬────────────┘
         │ persiste resultados
         ▼
┌──────────────┐   ┌──────────────────────┐
│  PostgreSQL  │   │  Sistema de Arquivos  │
│  (JobRecord) │   │  (artefatos COG/GPKG) │
└──────────────┘   └──────────────────────┘
```

---

## 2. Camadas e Regras de Dependência

```
┌────────────────────────────────────────────────────────────┐
│  app/api/          FastAPI Routers (HTTP handlers)         │
│  app/workers/      Celery tasks (async processing)         │
├────────────────────────────────────────────────────────────┤
│  app/application/  Casos de uso / serviços                 │
├────────────────────────────────────────────────────────────┤
│  app/core/         Algoritmos, CV, AI, configuração        │
├────────────────────────────────────────────────────────────┤
│  app/domain/       Entidades imutáveis (framework-free)    │
├────────────────────────────────────────────────────────────┤
│  app/infra/        Repositórios, file storage, DBs         │
└────────────────────────────────────────────────────────────┘
```

### Regras de dependência (enforced por testes de boundary)

| Camada       | Pode importar de                         | NÃO pode importar de          |
|---|---|---|
| `domain`     | stdlib + pydantic                         | qualquer outra camada         |
| `infra`      | `domain`, stdlib, psycopg, rasterio       | `api`, `workers`, `application` |
| `core`       | `domain`, stdlib, cv2, numpy, shapely     | `api`, `workers`, `application`, `infra` |
| `application`| `domain`, `core`, `infra`                 | `api`, `workers`              |
| `api`        | `domain`, `core`, `application`, `infra`  | `workers`                     |
| `workers`    | todas as camadas                           | —                             |

---

## 3. Módulos principais

### `app/api/` — Routers HTTP (10 arquivos)

| Arquivo             | Recurso                           | Tag OpenAPI       |
|---|---|---|
| `jobs.py`           | Jobs de georreferenciamento       | `jobs`            |
| `uploads.py`        | Upload de imagens                 | `uploads`         |
| `location_search.py`| Busca provável de localização     | `location-search` |
| `tile_cache.py`     | Cache de tiles MBTiles            | `tile-cache`      |
| `reference_sources.py` | Catálogo de fontes de ref.    | `reference-sources` |
| `reference_grid.py` | Grade MI 100k                     | `reference-grid`  |
| `ai_matching.py`    | Status dos matchers IA            | `ai-matching`     |
| `observability.py`  | Métricas, dashboard, manutenção   | `observability`   |
| `runtime.py`        | Capacidades e limpeza             | `runtime`         |
| `health.py`         | Healthcheck                       | `health`          |

### `app/application/` — Serviços de caso de uso

| Arquivo                  | Responsabilidade                                      |
|---|---|
| `jobs.py`                | `JobService`: criação, consulta, cancelamento, recovery |
| `location_search.py`     | `LocationSearchRegistry`: índices visuais + busca batch |
| `reference_context.py`   | Renderização e cache de contexto de referência        |
| `cancellation.py`        | `CancellationToken` para interrupção cooperativa       |

### `app/core/` — Algoritmos e utilitários (20+ subpacotes)

| Subpacote              | Responsabilidade                                      |
|---|---|
| `cv/`                  | RootSIFT, FLANN, RANSAC, homografia, verificação geométrica |
| `ai_matching/`         | Adapters LightGlue/EfficientLoFTR/MatchAnything, registry |
| `georeferencing/`      | Pipeline de tentativas (patch selection → matching → COG) |
| `tiling/`              | Fetch de tiles, cache MBTiles, tile math              |
| `reference/`           | Clientes WMS/WMTS/XYZ, normalização de CRS            |
| `search/`              | Índice visual para busca de localização provável       |
| `auto_aoi/`            | Geração automática de AOI por consenso de candidatos  |
| `raster/`              | COG, GeoTIFF, reprojeção raster                       |
| `artifacts/`           | Exportadores GeoJSON, GeoPackage, STAC, manifesto     |
| `security/`            | Rate limiting, sanitização, antivírus opcional        |
| `observability/`       | Coleta de métricas, eventos OpenTelemetry             |
| `config.py`            | `Settings` (pydantic-settings, env prefix `GEORREF_`) |

### `app/domain/` — Entidades imutáveis

Ver `docs/DOMAIN_MODEL.md` para detalhes completos.

### `app/infra/` — Persistência

| Arquivo              | Implementação                                    |
|---|---|
| `job_repository.py`  | `JsonJobRepository` (dev) + `PostgresJobRepository` (prod) |
| `artifact_storage.py`| `LocalArtifactStorage` — writes + resolve com sanitização |

### `app/workers/` — Processamento assíncrono

| Arquivo            | Responsabilidade                                    |
|---|---|
| `celery_app.py`    | Instância Celery + configuração Redis broker/backend |
| `tasks.py`         | Entry point `process_georeferencing_job(job_id)`    |

---

## 4. Fluxo de Request: Georreferenciamento

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as API (FastAPI)
    participant R as Redis (Celery)
    participant W as Worker
    participant P as Pipeline CV+IA
    participant S as Artefatos (FS)
    participant D as DB (PostgreSQL/JSON)

    C->>A: POST /api/v1/georeferencing/jobs
    A->>A: Valida request + idempotency key
    A->>D: JobRepository.create(JobRecord{QUEUED})
    A->>R: celery_app.send_task(job_id)
    A-->>C: 202 Accepted {job_id}

    R->>W: process_georeferencing_job(job_id)
    W->>D: JobRepository.get(job_id)
    W->>D: save(status=RUNNING)
    W->>P: georeference_from_reference_tiles(...)
    loop Para cada patch candidato
        P->>P: RootSIFT + FLANN matching
        P->>P: StrongGeometricVerifier (RANSAC)
        opt IA habilitada
            P->>P: LightGlue/EfficientLoFTR
        end
    end
    P-->>W: CandidateGeoreferenceSuccess | Failure
    W->>S: write COG, GeoJSON, GeoPackage, STAC
    W->>D: save(status=SUCCEEDED, artifacts=[...])

    C->>A: GET /api/v1/jobs/{job_id}
    A->>D: JobRepository.get(job_id)
    A-->>C: 200 {status: SUCCEEDED, artifacts: [...]}
```

---

## 5. Invariantes de Design

1. **Imutabilidade do domínio**: todos os objetos de `app/domain/` são `@dataclass(frozen=True)`. Mutações são expressas como `record.with_status(new_status)` que cria um novo objeto.
2. **Sem IA obrigatória**: o pipeline funciona 100% com RootSIFT clássico. A IA é camada de otimização opcional, guardada por `ai_enabled=False` no padrão.
3. **Idempotência**: `create_georeferencing_job(idempotency_key=X)` retorna o job existente se a chave já existir.
4. **Sem fallbacks aleatórios**: nenhum matcher (clássico ou IA) deve gerar correspondências sintéticas. `FakeAIMatcher` é explicitamente marcado `production_safe=False`.
5. **Path safety**: todos os caminhos de arquivo derivados de input do usuário passam por `Path(name).name` + `resolve().relative_to()` antes de qualquer operação.

---

## 6. Configuração

Todas as configurações são gerenciadas por `app/core/config.py` via variáveis de ambiente com prefixo `GEORREF_`.

Ver `docs/DEPLOYMENT.md` para lista completa de variáveis.

```python
# Acesso
from app.core.config import get_settings
settings = get_settings()  # LRU-cached singleton
```

---

## 7. Tecnologias principais

| Tecnologia     | Versão mínima | Uso                                 |
|---|---|---|
| Python         | 3.11          | Linguagem principal                 |
| FastAPI        | 0.115         | Framework HTTP                      |
| Pydantic v2    | 2.8           | Validação + serialização            |
| Celery         | 5.4           | Task queue assíncrona               |
| Redis          | 7.x           | Broker + backend Celery             |
| PostgreSQL     | 16 + PostGIS  | Persistência de jobs                |
| OpenCV         | 4.10          | Visão computacional (SIFT, FLANN)   |
| Rasterio       | 1.3           | I/O raster + COG                    |
| Shapely        | 2.0           | Geometria vetorial                  |
| PyProj         | 3.6           | Transformação de CRS                |
| PyTorch        | (opcional)    | Modelos IA (LightGlue, LoFTR)       |
