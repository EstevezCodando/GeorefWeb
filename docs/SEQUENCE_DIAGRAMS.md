# Diagramas de Sequência — Georref Webservice

> Todos os diagramas usam Mermaid e renderizam diretamente no GitHub/GitLab.

---

## 1. Georreferenciamento Simples (imagem única)

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant API as FastAPI API
    participant DB as Repositório
    participant Q as Redis/Celery
    participant W as Worker
    participant PL as Pipeline CV+IA
    participant FS as Artefatos (FS)

    C->>API: POST /api/v1/georeferencing/jobs<br/>{images, reference, bounds, config}
    API->>API: Valida idempotency_key
    API->>DB: find_by_idempotency_key(key)
    DB-->>API: None (novo job)
    API->>DB: create(JobRecord{QUEUED})
    API->>Q: send_task(process_georeferencing_job, job_id)
    API-->>C: 202 {job_id, status: QUEUED}

    Note over C,API: Polling assíncrono
    loop A cada N segundos
        C->>API: GET /api/v1/jobs/{job_id}
        API->>DB: get(job_id)
        DB-->>API: JobRecord
        API-->>C: {status, logs, artifacts}
    end

    Q->>W: process_georeferencing_job(job_id)
    W->>DB: get(job_id)
    W->>DB: save(status=RUNNING)

    W->>PL: georeference_from_reference_tiles(image, reference)
    loop Para cada patch candidato (máx N tentativas)
        PL->>PL: RootSIFT detecta keypoints
        PL->>PL: FLANN matching
        PL->>PL: StrongGeometricVerifier (RANSAC + RMSE)
        opt IA habilitada e clássico falhou
            PL->>PL: LightGlue / EfficientLoFTR
            PL->>PL: Verificação geométrica do resultado IA
        end
        alt Verificação aceita
            PL-->>W: CandidateGeoreferenceSuccess
        else Tentativa rejeitada
            PL->>PL: Próximo patch candidato
        end
    end

    W->>FS: write_cog(result.tif)
    W->>FS: write_geojson(result.geojson)
    W->>FS: write_gpkg(result.gpkg)
    W->>FS: write_stac_item(stac_item.json)
    W->>DB: save(status=SUCCEEDED, artifacts=[...])

    C->>API: GET /api/v1/jobs/{job_id}
    API-->>C: {status: SUCCEEDED, artifacts: [...]}
    C->>API: GET /api/v1/jobs/{job_id}/artifacts/result.tif
    API-->>C: Binary (COG file)
```

---

## 2. Processamento Batch com Auto-AOI

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant API as FastAPI API
    participant W as Worker
    participant CTX as ReferenceContext
    participant AI as Auto-AOI Service

    C->>API: POST /api/v1/georeferencing/jobs<br/>{images: [img1...imgN], config: {auto_aoi: true}}
    API-->>C: 202 {job_id}

    W->>CTX: Renderiza referência UMA vez
    CTX-->>W: ReferenceContextBundle (imagem + keypoints)

    loop Para cada imagem do lote
        W->>W: Tenta georreferenciamento clássico
        alt Sucesso na primeira tentativa
            W->>W: Registra resultado aceito
        else Falha ou baixa qualidade
            W->>AI: _run_auto_aoi_fallbacks(ctx)
            loop Nível de fallback (tight→normal→expanded)
                AI->>AI: Ajusta AOI bounds
                AI->>W: Retry com nova AOI
                alt Retry bem-sucedido
                    W->>W: Registra resultado com AOI ajustada
                end
            end
        end
    end

    W->>W: Agrega resultados do lote
    W->>W: Gera footprints aceitos (GPKG coletivo)
    W->>W: Salva batch_summary.json
```

---

## 3. Recovery de Falhas Batch

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant API as FastAPI API
    participant SVC as JobService
    participant W as Worker

    Note over C,W: Job original (job_A) falhou em algumas imagens

    C->>API: POST /api/v1/jobs/{job_A_id}/recover-failures<br/>{config: {max_attempts: 80}}
    API->>SVC: create_batch_recovery_job(job_A_id, config)
    SVC->>SVC: _recovery_eligibility(job_A)\n- Verifica status SUCCEEDED/FAILED\n- Conta imagens falhadas\n- Coleta seed_patch_ids dos sucessos
    alt Recovery disponível
        SVC->>SVC: Cria payload com imagens falhadas<br/>e patches preferidos dos sucessos
        SVC->>API: JobRecord{BATCH_RECOVERY, QUEUED}
        API-->>C: 202 {recovery_job_id}
        W->>W: Reprocessa apenas imagens falhadas<br/>usando patches preferidos dos sucessos
    else Recovery indisponível
        SVC-->>API: JobRecord{BATCH_RECOVERY, FAILED}\nCom motivo no recovery_report
        API-->>C: 202 {job_id, status: FAILED, reason: "..."}
    end
```

---

## 4. Busca de Localização Provável

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant API as FastAPI API
    participant REG as LocationSearchRegistry
    participant IDX as ReferenceIndex
    participant CLU as Cluster Engine

    Note over C,API: Passo 1: Construir índice visual

    C->>API: POST /api/v1/location-search/indexes<br/>{source_id, bounds, zoom}
    API->>REG: build_real_tile_index(request)
    REG->>REG: Baixa tiles da AOI
    REG->>REG: Extrai descritores globais por tile
    REG-->>API: {index_id, patch_count}
    API-->>C: 200 {index_id}

    Note over C,API: Passo 2: Busca batch

    C->>API: POST /api/v1/location-search/batch-jobs<br/>{index_id, query_asset_uris: [...]}
    API->>REG: search_uploaded_batch(BatchSearchRequest)
    loop Para cada imagem query
        REG->>IDX: Compara descritores globais
        IDX-->>REG: Top-K candidatos (bounds + score)
    end
    REG->>CLU: _cluster_candidates(all_candidates, distance_meters)
    CLU-->>REG: Clusters + outliers
    REG-->>API: BatchLocationSearchResult
    API-->>C: 200 {job_id, clusters, images, artifacts}

    Note over C,API: Passo 3 (opcional): Auto-AOI preview

    C->>API: POST /api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview
    API-->>C: 200 {decisions: [{image, aoi, confidence}...]}
```

---

## 5. Cancelamento de Job

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant API as FastAPI API
    participant DB as Repositório
    participant W as Worker

    C->>API: POST /api/v1/jobs/{job_id}/cancel
    API->>DB: get(job_id)
    alt Status terminal (SUCCEEDED/FAILED/CANCELED)
        API-->>C: 200 {status: atual} (sem mudança)
    else Status ativo
        API->>DB: save(status=CANCEL_REQUESTED)
        API-->>C: 200 {status: CANCEL_REQUESTED}
    end

    Note over W: Worker verifica token a cada iteração
    W->>W: cancellation_token.throw_if_cancelled()
    alt Token cancelado
        W->>DB: save(status=CANCELED)
        Note over W: Worker para processamento cooperativamente
    end
```

---

## 6. Download de Tile Cache (MBTiles)

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant API as FastAPI API
    participant TC as TileCache Thread
    participant FS as Sistema de Arquivos

    C->>API: POST /api/v1/tile-cache/jobs<br/>{url_template, bounds, zoom_min, zoom_max}
    API->>TC: Inicia thread background (TileCacheDownloader)
    API-->>C: 202 {job_id, mbtiles_name}

    loop Polling de progresso
        C->>API: GET /api/v1/tile-cache/jobs/{job_id}/progress?mbtiles_name=X
        API->>FS: read_progress(mbtiles_path)
        API-->>C: {percent_complete, downloaded_tiles, failed_tiles}
    end

    TC->>FS: Baixa tiles e escreve no MBTiles (SQLite)
    TC->>FS: Atualiza progress na tabela _metadata

    C->>API: GET /api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}
    API->>FS: Lê tile do SQLite
    API-->>C: Binary (PNG/JPEG tile)
```
