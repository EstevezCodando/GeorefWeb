# Diagrama de Componentes — Georref Webservice

> Diagramas Mermaid estilizados por camada. Renderiza no GitHub/GitLab e no portal de docs.

## 1. Visão de Componentes por Camada

```mermaid
flowchart TB
    subgraph API["⚡ app/api/ — HTTP Layer (FastAPI)"]
        direction LR
        JOBS_R["jobs.py<br/><small>Georreferenciamento</small>"]
        LSEARCH_R["location_search.py<br/><small>Busca de localização</small>"]
        TCACHE_R["tile_cache.py<br/><small>Cache de tiles</small>"]
        AIM_R["ai_matching.py<br/><small>Status IA</small>"]
        UPLOADS_R["uploads.py"]
        OBS_R["observability.py"]
    end

    subgraph APP["🎯 app/application/ — Use Cases"]
        direction LR
        JOBSVC["JobService<br/><small>jobs.py</small>"]
        LSREG["LocationSearchRegistry<br/><small>location_search.py</small>"]
        REFCTX["ReferenceContextBuilder<br/><small>reference_context.py</small>"]
    end

    subgraph WORKERS["⚙️ app/workers/ — Async"]
        direction LR
        TASKS["tasks.py<br/><small>process_georeferencing_job</small>"]
        CELERY["celery_app.py"]
    end

    subgraph CORE["🔧 app/core/ — Algorithms"]
        direction LR
        CV["cv/<br/><small>RootSIFT, FLANN, RANSAC</small>"]
        AIM["ai_matching/<br/><small>LightGlue, LoFTR, Fake</small>"]
        GEOREF["georeferencing/<br/><small>candidate_pipeline</small>"]
        TILING["tiling/<br/><small>Fetch + MBTiles</small>"]
        SEARCH["search/<br/><small>Visual index</small>"]
        AUTOAOI["auto_aoi/<br/><small>AOI consensus</small>"]
        RASTER["raster/<br/><small>COG, GeoTIFF</small>"]
        ARTIFACTS["artifacts/<br/><small>GeoJSON, GPKG, STAC</small>"]
        CONFIG["config.py<br/><small>Settings</small>"]
    end

    subgraph DOMAIN["📐 app/domain/ — Entities"]
        direction LR
        DJOBS["jobs.py<br/><small>JobRecord, JobStatus</small>"]
        DGEO["geometry.py<br/><small>Bounds, GeoPolygon</small>"]
        DMATCH["matching.py<br/><small>MatchSet, Candidate</small>"]
        DASSETS["assets.py<br/><small>ImageAsset</small>"]
    end

    subgraph INFRA["💾 app/infra/ — Persistence"]
        direction LR
        REPO["job_repository.py<br/><small>Json / PostgreSQL</small>"]
        STORAGE["artifact_storage.py<br/><small>LocalArtifactStorage</small>"]
    end

    subgraph EXT["🌐 Dependências Externas"]
        direction LR
        REDIS[("Redis<br/>Broker")]
        PG[("PostgreSQL<br/>+ PostGIS")]
        FS[("Filesystem<br/>Local")]
        TILES["Tile Server<br/>XYZ/WMS"]
        MODELS["Modelos IA<br/>LightGlue/LoFTR"]
    end

    JOBS_R --> JOBSVC
    LSEARCH_R --> LSREG
    AIM_R --> AIM
    TCACHE_R --> TILING

    JOBSVC --> CONFIG
    JOBSVC --> REPO
    JOBSVC --> STORAGE
    LSREG --> SEARCH
    LSREG --> AUTOAOI
    REFCTX --> CV
    REFCTX --> TILING

    TASKS --> GEOREF
    TASKS --> CV
    TASKS --> AIM
    TASKS --> RASTER
    TASKS --> ARTIFACTS
    TASKS --> REPO
    TASKS --> STORAGE
    TASKS --> CELERY

    GEOREF --> DMATCH
    GEOREF --> DGEO
    CV --> DMATCH
    AIM --> DMATCH
    AUTOAOI --> DGEO
    ARTIFACTS --> DASSETS
    REPO --> DJOBS
    STORAGE --> DJOBS

    CELERY --> REDIS
    REPO --> PG
    STORAGE --> FS
    TILING --> TILES
    AIM --> MODELS

    classDef api fill:#fee2e2,stroke:#ef4444,stroke-width:2px,color:#7f1d1d;
    classDef app fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef worker fill:#fef9c3,stroke:#ca8a04,stroke-width:2px,color:#713f12;
    classDef core fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#14532d;
    classDef domain fill:#fce7f3,stroke:#ec4899,stroke-width:2px,color:#831843;
    classDef infra fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a;
    classDef ext fill:#f1f5f9,stroke:#94a3b8,stroke-width:2px,color:#334155,stroke-dasharray:5 4;

    class JOBS_R,LSEARCH_R,TCACHE_R,AIM_R,UPLOADS_R,OBS_R api;
    class JOBSVC,LSREG,REFCTX app;
    class TASKS,CELERY worker;
    class CV,AIM,GEOREF,TILING,SEARCH,AUTOAOI,RASTER,ARTIFACTS,CONFIG core;
    class DJOBS,DGEO,DMATCH,DASSETS domain;
    class REPO,STORAGE infra;
    class REDIS,PG,FS,TILES,MODELS ext;
```

---

## 2. Sub-componentes do Core

```mermaid
flowchart LR
    subgraph CVG["🔬 app/core/cv/"]
        direction TB
        F["features.py<br/><small>RootSIFTDetector</small>"]
        M["matching.py<br/><small>FLANNMatcher</small>"]
        H["homography.py<br/><small>RansacEstimator</small>"]
        SV["strong_verifier.py<br/><small>StrongGeometricVerifier</small>"]
        PP["preprocessing.py<br/><small>Grayscale, HistEq</small>"]
        FC["feature_cache.py<br/><small>In-process cache</small>"]
    end

    subgraph AIMG["🤖 app/core/ai_matching/"]
        direction TB
        FAKE["fake.py<br/><small>FakeAIMatcher</small>"]
        LG["lightglue_adapter.py"]
        ELOFTR["efficientloftr_adapter.py"]
        MA["matchanything_adapter.py"]
        AU["_adapter_utils.py<br/><small>Shared utils ★</small>"]
        REG2["registry.py<br/><small>AIMatcherRegistry</small>"]
        RUN["runner.py<br/><small>Parallel runner</small>"]
        CTR["contracts.py<br/><small>AIMatcher Protocol</small>"]
    end

    F --> M --> H --> SV
    PP -.-> F
    FC -.-> F

    AU --> LG
    AU --> ELOFTR
    AU --> MA
    REG2 --> FAKE
    REG2 --> LG
    REG2 --> ELOFTR
    REG2 --> MA
    RUN --> REG2
    CTR -.-> RUN

    classDef cv fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#1e3a8a;
    classDef ai fill:#ede9fe,stroke:#7c3aed,stroke-width:2px,color:#4c1d95;
    classDef shared fill:#dcfce7,stroke:#16a34a,stroke-width:3px,color:#14532d;

    class F,M,H,SV,PP,FC cv;
    class FAKE,LG,ELOFTR,MA,REG2,RUN,CTR ai;
    class AU shared;
```

> ★ `_adapter_utils.py` consolida funções antes duplicadas nos adapters EfficientLoFTR e MatchAnything.

---

## 3. Fluxo de Dependências entre Camadas

```mermaid
flowchart TD
    A["⚡ API Layer"]
    W["⚙️ Workers Layer"]
    B["🎯 Application Layer"]
    C["🔧 Core Layer"]
    D["💾 Infra Layer"]
    E["📐 Domain Layer"]

    A --> B
    A --> D
    W --> B
    W --> C
    W --> D
    B --> C
    B --> D
    B --> E
    C --> E
    D --> E

    classDef api fill:#fee2e2,stroke:#ef4444,stroke-width:2px,color:#7f1d1d;
    classDef worker fill:#fef9c3,stroke:#ca8a04,stroke-width:2px,color:#713f12;
    classDef app fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef core fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#14532d;
    classDef infra fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a;
    classDef domain fill:#fce7f3,stroke:#ec4899,stroke-width:3px,color:#831843;

    class A api;
    class W worker;
    class B app;
    class C core;
    class D infra;
    class E domain;
```

> **Regra**: as setas apontam na direção das dependências. O **Domain** (rosa) não tem setas saindo — é puro e independente de frameworks.
