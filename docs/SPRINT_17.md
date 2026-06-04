# Sprint 17 — Cache MBTiles persistente e busca provável multi-imagem

## Objetivo

Estabilizar a referência antes do uso pesado de IA e antes do georreferenciamento final, permitindo:

1. gerar MBTiles local persistente de uma AOI/fonte tileada;
2. retomar downloads incompletos até completar a área;
3. reutilizar MBTiles como referência local;
4. indexar visualmente o MBTiles;
5. executar busca provável para uma ou várias imagens;
6. exportar candidatos, clusters de consenso e outliers para análise posterior.

Esta etapa é pré-processamento. Ela não roda matching local, não faz warp e não exporta COG.

## Cache MBTiles persistente

Endpoints:

```http
POST /api/v1/tile-cache/jobs
POST /api/v1/tile-cache/jobs/{job_id}/resume
GET  /api/v1/tile-cache/jobs/{job_id}/progress?mbtiles_name=<arquivo.mbtiles>
GET  /api/v1/tile-cache/mbtiles
```

O diretório permitido é controlado por:

```bash
GEORREF_MBTILES_DIR=./mbtiles
```

O backend não grava em caminhos arbitrários fora desse diretório. O usuário informa o nome do MBTiles e a UI oferece acompanhamento do progresso.

## Estado persistente por tile

Além do schema MBTiles padrão (`metadata`, `tiles`), o arquivo contém:

```sql
CREATE TABLE tile_download_state (
  z INTEGER NOT NULL,
  x INTEGER NOT NULL,
  y INTEGER NOT NULL,
  status TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (z, x, y)
);
```

Status:

- `pending`;
- `downloaded`;
- `failed`;
- `skipped`.

Se uma requisição falha, o tile permanece como `failed` e o job pode ser retomado. O cache parcial não é descartado.

## Fontes suportadas

Google Satellite:

```text
https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}
```

Bing Satellite:

```text
http://ecn.t3.tiles.virtualearth.net/tiles/a{q}.jpeg?g=1
```

Bing usa quadkey `{q}`. Google/Bing/custom exigem aceite explícito de responsabilidade/licença do usuário. CI e testes usam `mock://...`, sem acessar provedores reais.

## Indexação visual a partir de MBTiles

Endpoint:

```http
POST /api/v1/location-search/indexes/from-mbtiles
```

Payload típico:

```json
{
  "index_id": "brasil_google_z14_visual_v1",
  "mbtiles_name": "google_satellite_brasil_z14.mbtiles",
  "zoom": 14,
  "source_id": "mbtiles:google_satellite_brasil_z14.mbtiles",
  "max_patches": 100000
}
```

O índice é marcado como:

```text
index_kind=mbtiles_visual_index
real_reference_index=true
```

## Busca provável multi-imagem

Endpoint:

```http
POST /api/v1/location-search/batch-jobs
```

Payload típico:

```json
{
  "index_id": "brasil_google_z14_visual_v1",
  "query_asset_uris": ["upload://img1", "upload://img2", "upload://img3"],
  "max_candidates_per_image": 20,
  "cluster_distance_degrees": 0.2,
  "min_images_supporting_cluster": 2
}
```

O sistema retorna:

- candidatos por imagem;
- clusters de consenso espacial;
- outliers;
- GeoJSON individual por imagem;
- GeoJSON de clusters;
- GeoJSON de outliers;
- relatório JSON.

Artefatos:

```text
location_candidates_<imagem>.geojson
location_consensus_clusters.geojson
location_outliers.geojson
location_search_report.json
```

## UI Sprint 17

A UI inclui:

- nome do MBTiles;
- zoom mínimo e máximo;
- limite máximo de tiles;
- botão “Gerar/continuar MBTiles”;
- barra de progresso do cache;
- botão “Indexar MBTiles”;
- busca da primeira imagem;
- busca multi-imagem;
- exibição de candidatos, clusters e outliers.

## Critérios de aceite

- O usuário consegue gerar MBTiles de uma AOI com progresso.
- Falhas de tiles persistem e podem ser retomadas.
- MBTiles completo aparece como fonte local reutilizável.
- Busca provável usa MBTiles/index real, não fixture.
- Busca provável aceita múltiplas imagens.
- Para cada imagem, há export GeoJSON com candidatos.
- Para o lote, há export GeoJSON de clusters e outliers.
- Busca provável não roda matcher/warp/COG.
- CI não acessa Google/Bing reais.

## Testes e smokes

```powershell
python scripts\smoke_sprint17_mbtiles_cache_resume.py
python scripts\smoke_sprint17_batch_location_search.py
python scripts\smoke_sprint17_location_exports.py
python -m pytest tests\unit\test_sprint17_tile_cache_resume.py -vv
python -m pytest tests\integration\test_sprint17_batch_location_search.py -vv
```
