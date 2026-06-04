# API Contract: Georref Operational Baseline

**Feature**: `001-georref-operational-baseline`
**Date**: 2026-06-03

## Contract Principles

- Todas as respostas de erro devem ser acionaveis para operador tecnico.
- Entradas de arquivo, artifact name e MBTiles name devem ser sanitizadas.
- Jobs operacionais devem recusar referencia invalida antes de enfileirar.
- Endpoints demo/fixture devem exigir permissao explicita quando disponiveis.
- Status terminal de job deve ser consistente: `succeeded`, `failed`,
  `canceled` ou `error`.

## Uploads

### POST `/api/v1/uploads/images`

Upload de imagem para uso em jobs.

**Request**: multipart form-data com campo `file`.

**Accepted content types**:

- `image/jpeg`
- `image/png`
- `image/tiff`
- `image/geotiff`
- `application/octet-stream`

**Response 201**:

```json
{
  "upload_id": "string",
  "asset_uri": "upload://string",
  "filename": "string",
  "content_type": "image/tiff",
  "size_bytes": 123
}
```

**Errors**:

- `400`: arquivo vazio.
- `413`: limite de upload excedido.
- `415`: tipo nao suportado.
- `422`: antivirus opcional recusou arquivo.

## Reference Sources

### GET `/api/v1/reference-sources`

Lista fontes conhecidas e disclaimer operacional.

**Response 200**:

```json
{
  "sources": [
    {
      "source_id": "google_satellite_xyz",
      "kind": "xyz",
      "provider": "Google",
      "requires_terms": true
    }
  ],
  "disclaimer": "string"
}
```

### POST `/api/v1/reference-sources/validate`

Valida referencia antes do job.

**Request**:

```json
{
  "reference": {
    "source_id": "local_mbtiles",
    "kind": "mbtiles",
    "mbtiles_name": "referencia.mbtiles"
  },
  "accepted_terms": true
}
```

**Response 200**:

```json
{
  "valid": true,
  "reason": "ok",
  "disclaimer": "string"
}
```

## Georeferencing Jobs

### POST `/api/v1/georeferencing/jobs`

Cria job assicrono de georreferenciamento.

**Request**:

```json
{
  "images": ["upload://image-id"],
  "reference": {
    "source_id": "local_mbtiles",
    "kind": "mbtiles",
    "mbtiles_name": "referencia.mbtiles",
    "accepted_terms": true
  },
  "aoi": {
    "type": "Feature",
    "geometry": {
      "type": "Polygon",
      "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
    },
    "crs": "EPSG:4326"
  },
  "config": {
    "mode": "balanced",
    "candidate_zoom": 13,
    "ai_enabled": false,
    "accepted_reference_terms": true
  },
  "idempotency_key": "optional-unique-key"
}
```

**Response 202**:

```json
{
  "job_id": "uuid",
  "status": "queued"
}
```

**Errors**:

- `422`: referencia invalida, fonte demo bloqueada ou termos ausentes.

### GET `/api/v1/jobs/{job_id}`

Consulta status e payloads de job.

**Response 200**:

```json
{
  "job_id": "uuid",
  "kind": "georeference",
  "status": "running",
  "request_payload": {},
  "result_payload": null,
  "error_message": null,
  "artifacts": [],
  "created_at": "2026-06-03T00:00:00+00:00",
  "updated_at": "2026-06-03T00:00:01+00:00"
}
```

### POST `/api/v1/jobs/{job_id}/cancel`

Solicita cancelamento cooperativo.

**Response 200**: mesmo schema de status, com `status` esperado
`cancel_requested` ou terminal.

### GET `/api/v1/jobs/{job_id}/logs`

Lista eventos estruturados do job.

**Response 200**:

```json
{
  "job_id": "uuid",
  "logs": [
    {
      "phase": "worker_start",
      "status": "running",
      "message": "string",
      "metadata": {},
      "created_at": "2026-06-03T00:00:00+00:00"
    }
  ]
}
```

### GET `/api/v1/jobs/{job_id}/artifacts`

Lista artefatos reais conhecidos do job.

### GET `/api/v1/jobs/{job_id}/artifacts/{artifact_name}`

Baixa artefato individual. `artifact_name` deve existir na lista de artefatos
do job.

### GET `/api/v1/jobs/{job_id}/artifacts.zip`

Baixa pacote ZIP dos artefatos existentes. Retorna `404` se nao houver
artefatos.

## Batch Recovery

### POST `/api/v1/jobs/{job_id}/recover-failures`

Cria job real derivado para imagens falhadas quando ha sementes aprovadas.

**Request**:

```json
{
  "config": {
    "preserve_auto_aoi": false
  }
}
```

**Response 202**:

```json
{
  "job_id": "recovery-uuid",
  "status": "queued"
}
```

**Behavior**:

- Deve reprocessar apenas imagens falhas.
- Deve preservar relatorio original.
- Deve gerar `recovery_plan.json` e `recovery_graph.json`.
- Deve falhar explicitamente quando nao houver sementes ou falhas.

### GET `/api/v1/jobs/{job_id}/recovery-report`

Retorna relatorio de recuperacao.

### GET `/api/v1/jobs/{job_id}/recovery-graph`

Retorna grafo entre job original e job de recuperacao.

## Location Search

### POST `/api/v1/location-search/indexes`

Cria indice visual a partir de fonte tileada real ou fixture demo autorizada.

**Request**:

```json
{
  "index_id": "optional",
  "mode": "real",
  "source_id": "custom_real_source",
  "kind": "xyz",
  "url_template": "https://example/{z}/{x}/{y}.png",
  "provider": "provider",
  "accepted_terms": true,
  "bounds": {
    "minx": -48,
    "miny": -16,
    "maxx": -47,
    "maxy": -15,
    "crs": "EPSG:4326"
  },
  "zoom": 12,
  "max_tiles": 128,
  "allow_demo": false
}
```

**Response 200**:

```json
{
  "index_id": "string",
  "status": "ready",
  "patch_count": 100,
  "descriptor_dimension": 64,
  "cost_estimate": "string",
  "index_kind": "real_tile_index",
  "real_reference_index": true,
  "artifacts": ["visual_index_footprints.gpkg"]
}
```

### POST `/api/v1/location-search/indexes/from-mbtiles`

Cria indice a partir de MBTiles local.

**Request**:

```json
{
  "index_id": "optional",
  "mbtiles_name": "referencia.mbtiles",
  "zoom": 12,
  "source_id": "mbtiles-local",
  "max_patches": 100000
}
```

### GET `/api/v1/location-search/indexes`

Lista indices conhecidos.

### GET `/api/v1/location-search/indexes/{index_id}/artifacts/{artifact_name}`

Baixa artefato do indice.

### POST `/api/v1/location-search/jobs`

Busca provavel para imagem unica.

**Request**:

```json
{
  "index_id": "index",
  "query_asset_uri": "upload://image-id",
  "max_candidates": 5,
  "search_bounds": null,
  "allow_demo": false
}
```

### POST `/api/v1/location-search/batch-jobs`

Busca provavel em lote com clusters/outliers.

**Request**:

```json
{
  "index_id": "index",
  "query_asset_uris": ["upload://one", "upload://two"],
  "max_candidates_per_image": 20,
  "cluster_distance_meters": 5000,
  "min_images_supporting_cluster": 2,
  "search_bounds": null,
  "previous_gpkg_name": null,
  "previous_gpkg_mode": "ignore"
}
```

**Response 200**:

```json
{
  "job_id": "string",
  "index_id": "index",
  "images": [],
  "clusters": [],
  "outliers": [],
  "artifacts": []
}
```

### POST `/api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview`

Gera previa auditavel de AOIs automaticas.

### POST `/api/v1/location-search/prior-gpkg`

Upload de GPKG previo para reuso/atualizacao de resultados.

### GET `/api/v1/location-search/prior-gpkg`

Lista GPKGs previos.

## Tile Cache and MBTiles

### POST `/api/v1/tile-cache/jobs`

Cria MBTiles persistente a partir de fonte tileada.

### POST `/api/v1/tile-cache/jobs/{job_id}/resume`

Retoma cache MBTiles.

### POST `/api/v1/tile-cache/jobs/{job_id}/cancel`

Cancela job de cache quando rodando em background.

### GET `/api/v1/tile-cache/jobs/{job_id}/progress`

Consulta progresso do cache.

### GET `/api/v1/tile-cache/mbtiles`

Lista MBTiles locais.

### GET `/api/v1/tile-cache/mbtiles/{name}/metadata`

Retorna metadata, zooms, bounds legados e bounds operacionais EPSG:3857.

### GET `/api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}`

Serve tile XYZ a partir de MBTiles local.

## AI Matching

### GET `/api/v1/ai-matching/status`

Retorna disponibilidade IA com defaults seguros.

### POST `/api/v1/ai-matching/status`

Retorna disponibilidade IA considerando configuracao atual.

**Request**:

```json
{
  "config": {
    "ai_enabled": true,
    "ai_matchers": ["lightglue", "efficientloftr"],
    "efficientloftr_weights_path": "models/efficientloftr/eloftr_outdoor.ckpt"
  }
}
```

## Reference Grid

### GET `/api/v1/reference-grid/mi-100k`

Retorna grade MI 100k como FeatureCollection quando
`app/data/mi_100k.gpkg` existe.

## Runtime

### GET `/api/v1/runtime/capabilities`

Lista capacidades do runtime local.

### POST `/api/v1/runtime/cleanup`

Remove uploads/artefatos e, opcionalmente, indices. Deve preservar MBTiles,
jobs e GPKGs previos por padrao.

## Health and Observability

Endpoints de saude e observabilidade devem permanecer leves, sem carregar
modelos IA ou executar matching. Eles servem para readiness local, smoke e
monitoramento manual.
