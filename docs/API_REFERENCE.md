# Referência de API — Georref Webservice

> Base URL: `http://localhost:8000`  
> Documentação interativa: `http://localhost:8000/docs` (Swagger UI)  
> **Autenticação**: nenhuma — o serviço depende de isolamento de rede.

---

## 1. Jobs de Georreferenciamento

### `POST /api/v1/georeferencing/jobs`

Cria e enfileira um job de georreferenciamento.

**Request body:**
```json
{
  "images": ["upload://uuid/filename.jpg"],
  "reference": {
    "source_id": "mapbiomas_2020",
    "kind": "xyz",
    "url_template": "https://...",
    "accepted_terms": true
  },
  "bounds": {
    "minx": -47.95, "miny": -16.05,
    "maxx": -47.85, "maxy": -15.95,
    "crs": "EPSG:4326"
  },
  "config": {
    "zoom": 15,
    "max_candidates": 20,
    "auto_aoi": false
  },
  "idempotency_key": "optional-unique-key"
}
```

**Resposta:** `202 Accepted`
```json
{
  "job_id": "uuid",
  "kind": "georeference",
  "status": "QUEUED",
  "created_at": "2026-06-04T10:00:00Z"
}
```

**Erros:** `409` (idempotency_key duplicado), `422` (referência inválida)

---

### `GET /api/v1/jobs/{job_id}`

Consulta o status atual de um job.

**Resposta:** `200 OK`
```json
{
  "job_id": "uuid",
  "status": "SUCCEEDED",
  "kind": "georeference",
  "artifacts": [
    {"name": "result.tif", "media_type": "image/tiff", "size_bytes": 12345},
    {"name": "result.geojson", "media_type": "application/geo+json", "size_bytes": 890}
  ],
  "logs": [
    {"phase": "create_job", "status": "queued", "message": "...", "created_at": "..."}
  ],
  "error_message": null,
  "created_at": "...",
  "updated_at": "..."
}
```

---

### `POST /api/v1/jobs/{job_id}/cancel`

Solicita cancelamento cooperativo do job.

**Resposta:** `200 OK` com o `JobStatusResponse` atualizado.  
O status muda para `CANCEL_REQUESTED` se o job estava ativo, ou retorna o status atual se já terminal.

---

### `GET /api/v1/jobs/{job_id}/artifacts`

Lista todos os artefatos do job.

**Resposta:** `200 OK`
```json
{
  "job_id": "uuid",
  "artifacts": [{"name": "...", "media_type": "...", "size_bytes": 0}]
}
```

---

### `GET /api/v1/jobs/{job_id}/artifacts/{artifact_name}`

Baixa um artefato específico (streaming).

**Resposta:** `200 OK` com o arquivo binário.  
**Erros:** `404` se o artefato não existir.

---

### `GET /api/v1/jobs/{job_id}/artifacts.zip`

Baixa todos os artefatos do job em um único ZIP.

**Resposta:** `200 OK` `application/zip`  
> Arquivo temporário criado e deletado automaticamente após streaming (via `BackgroundTask`).

---

### `GET /api/v1/jobs/{job_id}/logs`

Lista os eventos de log do job em ordem cronológica.

**Resposta:** `200 OK`
```json
{
  "job_id": "uuid",
  "logs": [{"phase": "...", "status": "...", "message": "...", "created_at": "..."}]
}
```

---

## 2. Recovery de Falhas Batch

### `POST /api/v1/jobs/{job_id}/recover-failures`

Cria um job de recovery para reimagens falhadas no job original.

**Request body:**
```json
{
  "config": {
    "max_attempts_per_image": 80,
    "preserve_auto_aoi": false
  }
}
```

**Resposta:** `202 Accepted` com o `JobCreateResponse` do job de recovery.

---

### `GET /api/v1/jobs/{job_id}/recovery-report`

Retorna o relatório de recovery do job (se for BATCH_RECOVERY).

---

### `GET /api/v1/jobs/{job_id}/recovery-graph`

Retorna o grafo de dependência entre job original e job de recovery.

---

## 3. Upload de Imagens

### `POST /api/v1/uploads/images`

Faz upload de uma imagem para o servidor.

**Request:** `multipart/form-data` com campo `file`  
**Validações:** Tamanho máximo configurável via `GEORREF_MAX_UPLOAD_SIZE_MB`. Apenas imagens (`image/*`).

**Resposta:** `201 Created`
```json
{
  "asset_uri": "upload://uuid/filename.jpg",
  "filename": "filename.jpg",
  "size_bytes": 12345,
  "media_type": "image/jpeg"
}
```

O `asset_uri` retornado é o valor a ser passado em `images[]` ao criar um job.

---

## 4. Busca de Localização Provável

### `POST /api/v1/location-search/indexes`

Constrói um índice visual a partir de tiles de referência.

**Request body:**
```json
{
  "index_id": "optional-name",
  "mode": "real",
  "source_id": "mapbiomas_2020",
  "bounds": {"minx": ..., "miny": ..., "maxx": ..., "maxy": ..., "crs": "EPSG:4326"},
  "zoom": 14,
  "max_tiles": 256
}
```

---

### `POST /api/v1/location-search/indexes/from-mbtiles`

Constrói índice a partir de arquivo MBTiles local.

**Request body:**
```json
{
  "mbtiles_name": "meu_arquivo.mbtiles",
  "zoom": 14,
  "max_patches": 50000
}
```

---

### `GET /api/v1/location-search/indexes`

Lista todos os índices disponíveis.

---

### `POST /api/v1/location-search/batch-jobs`

Executa busca de localização batch para N imagens.

**Request body:**
```json
{
  "index_id": "meu-indice",
  "query_asset_uris": ["upload://uuid/img1.jpg", "upload://uuid/img2.jpg"],
  "max_candidates_per_image": 20,
  "cluster_distance_meters": 5000,
  "min_images_supporting_cluster": 2,
  "search_bounds": null,
  "previous_gpkg_name": null,
  "previous_gpkg_mode": "ignore"
}
```

**Resposta:** `200 OK` com `{job_id, clusters, images, outliers, artifacts}`

---

### `POST /api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview`

Gera preview de AOIs automáticas para o resultado batch.

---

### `GET /api/v1/location-search/batch-jobs/{job_id}/artifacts.zip`

Baixa todos os artefatos da busca batch (GeoJSON, GPKG) em ZIP.

---

## 5. Cache de Tiles (MBTiles)

### `POST /api/v1/tile-cache/jobs`

Inicia download de tiles para um arquivo MBTiles local.

```json
{
  "url_template": "https://...",
  "output_path": "/data/mbtiles/meu_cache.mbtiles",
  "bounds": {"minx": ..., "miny": ..., "maxx": ..., "maxy": ..., "crs": "EPSG:4326"},
  "zoom_min": 10,
  "zoom_max": 16,
  "source_id": "my_source"
}
```

---

### `GET /api/v1/tile-cache/jobs/{job_id}/progress?mbtiles_name=X`

Consulta o progresso do download.

```json
{
  "job_id": "...",
  "mbtiles_name": "...",
  "percent_complete": 45.3,
  "downloaded_tiles": 1200,
  "requested_tiles": 2650,
  "failed_tiles": 3,
  "complete": false
}
```

---

### `GET /api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}`

Serve um tile do MBTiles como imagem.

---

## 6. Fontes de Referência

### `GET /api/v1/reference-sources`

Lista todas as fontes de referência configuradas no catálogo.

### `POST /api/v1/reference-sources/validate`

Valida se uma fonte de referência é válida para uso.

---

## 7. Matchers IA

### `GET /api/v1/ai-matching/status`

Retorna status de disponibilidade de todos os matchers IA registrados.

### `POST /api/v1/ai-matching/status`

Verifica status com configuração específica (device, matchers subset).

---

## 8. Observabilidade e Operações

### `GET /api/v1/ops/dashboard`

Retorna dashboard com contagens de jobs por status, tamanho de artefatos, etc.

### `GET /api/v1/ops/metrics`

Retorna métricas coletadas + evento OpenTelemetry formatado.

### `POST /api/v1/ops/artifacts/expire`

Expira e remove artefatos mais antigos que `artifact_retention_days`.

### `POST /api/v1/ops/backups`

Cria backup dos dados operacionais no diretório configurado.

---

## 9. Runtime

### `GET /api/v1/runtime/capabilities`

Lista capacidades do serviço (backends disponíveis, IA habilitada, etc.).

### `POST /api/v1/runtime/cleanup`

Limpa arquivos temporários e caches in-process.

---

## 10. Health e UI

### `GET /health`

Healthcheck simples.
```json
{"status": "ok", "service": "georref", "environment": "local"}
```

### `GET /` → `302 /ui/`

Redireciona para a interface web SPA.

### `GET /ui/*`

Serve os arquivos estáticos da interface web.

---

## Códigos de Erro Comuns

| Código HTTP | Significado                                                    |
|---|---|
| `202`       | Job aceito e enfileirado                                       |
| `400`       | Parâmetro inválido (ex: nome de artefato com path traversal)   |
| `404`       | Job ou artefato não encontrado                                 |
| `409`       | Conflito — idempotency_key já existe                           |
| `415`       | Tipo de arquivo não suportado no upload                        |
| `422`       | Validação Pydantic falhou ou referência inválida               |
| `429`       | Rate limit excedido                                            |
| `500`       | Erro interno (bug — deve ser reportado)                        |
| `507`       | Memória insuficiente para operação (ex: índice muito grande)   |
