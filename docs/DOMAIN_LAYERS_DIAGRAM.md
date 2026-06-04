# Diagrama de Camadas — Georref Webservice

> Visão detalhada das camadas arquiteturais com fluxo de dados e responsabilidades.

## 1. Diagrama de Camadas Completo

```mermaid
flowchart TB
    subgraph L1["⚡ Camada de Apresentação — app/api/"]
        direction LR
        R1["jobs.py"]
        R3["location_search.py"]
        R4["tile_cache.py"]
        R5["ai_matching.py"]
        R6["observability.py"]
        SCH["schemas/<br/><small>Pydantic DTOs</small>"]
    end

    subgraph L2["⚙️ Camada de Async — app/workers/"]
        W["tasks.py<br/><small>process_georeferencing_job</small>"]
    end

    subgraph L3["🎯 Camada de Aplicação — app/application/"]
        direction LR
        S1["JobService"]
        S2["LocationSearchRegistry"]
        S3["ReferenceContextBuilder"]
        S4["CancellationToken"]
    end

    subgraph L4["🔧 Camada de Núcleo — app/core/"]
        direction LR
        C1["cv/<br/><small>RootSIFT+FLANN+Verifier</small>"]
        C2["ai_matching/<br/><small>Adapters+Registry</small>"]
        C3["georeferencing/<br/><small>candidate_pipeline</small>"]
        C4["tiling/<br/><small>Fetch+Cache</small>"]
        C6["search/<br/><small>Visual Index</small>"]
        C7["auto_aoi/<br/><small>Consensus AOI</small>"]
        C8["raster/<br/><small>COG+GeoTIFF</small>"]
        C9["artifacts/<br/><small>Export Formats</small>"]
        C10["config.py<br/><small>Settings</small>"]
    end

    subgraph L5["📐 Camada de Domínio — app/domain/"]
        direction LR
        D1["jobs.py<br/><small>JobRecord+Status+Event</small>"]
        D2["geometry.py<br/><small>Bounds+GeoPolygon</small>"]
        D3["matching.py<br/><small>MatchSet+Candidate</small>"]
        D4["georeferencing.py<br/><small>GeoreferenceResult</small>"]
        D5["assets.py<br/><small>ImageAsset</small>"]
    end

    subgraph L6["💾 Camada de Infraestrutura — app/infra/"]
        direction LR
        I1["job_repository.py<br/><small>Json/PostgreSQL</small>"]
        I2["artifact_storage.py<br/><small>LocalArtifactStorage</small>"]
    end

    L1 ==> L3
    L1 ==> L6
    L2 ==> L3
    L2 ==> L4
    L2 ==> L6
    L3 ==> L4
    L3 ==> L5
    L3 ==> L6
    L4 ==> L5
    L6 ==> L5

    classDef api fill:#fee2e2,stroke:#ef4444,stroke-width:2px,color:#7f1d1d;
    classDef worker fill:#fef9c3,stroke:#ca8a04,stroke-width:2px,color:#713f12;
    classDef app fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#78350f;
    classDef core fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#14532d;
    classDef domain fill:#fce7f3,stroke:#ec4899,stroke-width:2px,color:#831843;
    classDef infra fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a;

    class R1,R3,R4,R5,R6,SCH api;
    class W worker;
    class S1,S2,S3,S4 app;
    class C1,C2,C3,C4,C6,C7,C8,C9,C10 core;
    class D1,D2,D3,D4,D5 domain;
    class I1,I2 infra;
```

---

## 2. Responsabilidades por Camada

### Camada de Apresentação (API — `app/api/`)

**Responsabilidade única:** Converter HTTP em chamadas de serviço e retornar respostas HTTP.

- Parseia e valida requests usando schemas Pydantic
- Delega toda lógica de negócio para a Camada de Aplicação
- Converte erros de domínio em códigos HTTP apropriados
- Não contém lógica de processamento ou algoritmos
- Serve arquivos estáticos diretamente (sem passar pela Aplicação)

### Camada de Async (Workers — `app/workers/`)

**Responsabilidade única:** Executar jobs de forma assíncrona via Celery.

- Único ponto de entrada: `process_georeferencing_job(job_id)`
- Lê o `JobRecord` do repositório e atualiza seu status
- Delega o processamento para a Camada de Núcleo
- Persiste resultados e artefatos via Infraestrutura

### Camada de Aplicação (`app/application/`)

**Responsabilidade única:** Orquestrar casos de uso compostos por múltiplos componentes.

- `JobService`: lifecycle completo de um job (criar, status, cancel, recovery)
- `LocationSearchRegistry`: construção de índices e busca batch
- `ReferenceContextBuilder`: gerenciamento de cache de contexto de referência
- Conhece Domínio, Núcleo E Infraestrutura — é a camada de "cola"

### Camada de Núcleo (`app/core/`)

**Responsabilidade única:** Algoritmos reutilizáveis sem conhecimento de HTTP ou jobs.

- Visão computacional pura (SIFT, FLANN, RANSAC, homografia)
- Adapters de IA (LightGlue, EfficientLoFTR, MatchAnything) 
- Pipeline de candidatos (georreferenciamento por tentativas)
- Exportação para COG, GeoJSON, GeoPackage, STAC
- Configuração centralizada (`Settings`)

### Camada de Domínio (`app/domain/`)

**Responsabilidade única:** Definir entidades e invariantes de negócio sem nenhuma dependência externa.

- Apenas stdlib + pydantic (para validação)
- Todos os objetos são `frozen=True` — sem mutação in-place
- Contém as regras de negócio mais estáveis do sistema
- Não conhece bancos, arquivos, HTTP ou algoritmos

### Camada de Infraestrutura (`app/infra/`)

**Responsabilidade única:** Implementar persistência concreta de entidades do domínio.

- `JobRepository`: abstração sobre PostgreSQL ou JSON filesystem
- `LocalArtifactStorage`: escrita/leitura de artefatos com sanitização de path
- Implementa os contratos de `Protocol` definidos na Aplicação

---

## 3. Fluxo de Dados: Criação de Job

```
POST /api/v1/georeferencing/jobs
  │
  ▼
[API] GeoreferencingJobCreateRequest (Pydantic)
  │ validate_reference_selection()
  ▼
[API → Application] JobService.create_georeferencing_job(payload, idempotency_key)
  │ find_by_idempotency_key() → None
  ▼
[Application → Domain] JobRecord(job_id=uuid4(), status=QUEUED, ...)
  │
  ▼
[Application → Infra] JobRepository.create(job)
  │ INSERT INTO jobs...
  ▼
[Application → Async] CeleryJobEnqueuer.enqueue_georeferencing_job(job_id)
  │ celery_app.send_task(...)
  ▼
[API → HTTP] 202 Accepted {job_id, status: QUEUED}
```

---

## 4. Princípios SOLID Aplicados

| Princípio | Aplicação |
|---|---|
| **S** (Single Responsibility) | Cada módulo tem uma responsabilidade clara; `tasks.py` só é entry point, pipeline está em `georeferencing/` |
| **O** (Open/Closed) | `AIMatcher` é Protocol — adicionar novo matcher não modifica o runner |
| **L** (Liskov) | `JsonJobRepository` e `PostgresJobRepository` são intercambiáveis via `JobRepository` Protocol |
| **I** (Interface Segregation) | `JobEnqueuer` Protocol expõe apenas `enqueue_georeferencing_job()` — não o Celery inteiro |
| **D** (Dependency Inversion) | `JobService` depende de `JobRepository` Protocol, não de `PostgresJobRepository` diretamente |
