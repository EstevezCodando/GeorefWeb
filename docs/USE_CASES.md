# Casos de Uso — Georref Webservice

---

## Atores

| Ator           | Descrição                                                        |
|---|---|
| **Analista**   | Usuário principal — submete imagens e consume artefatos georreferenciados |
| **Integrador** | Sistema externo que usa a API programaticamente                  |
| **Worker**     | Processo Celery — ator interno que executa o pipeline            |
| **Administrador** | Operador responsável por monitoramento e manutenção           |

---

## UC-01: Georreferenciar Imagem Única

**Ator:** Analista / Integrador  
**Pré-condições:**
- Imagem já está disponível (upload ou URI acessível)
- Fonte de referência válida configurada ou fornecida
- AOI (bounds geográficos) fornecida em EPSG:4326

**Fluxo principal:**
1. Analista envia `POST /api/v1/georeferencing/jobs` com imagem, referência e bounds
2. Sistema valida entrada e cria `JobRecord{QUEUED}`
3. Sistema enfileira tarefa no Celery
4. Analista recebe `202` com `job_id`
5. Analista consulta `GET /api/v1/jobs/{job_id}` periodicamente
6. Worker executa pipeline: matching → verificação → exportação
7. Status muda para `SUCCEEDED`
8. Analista baixa `result.tif`, `result.geojson`, `result.gpkg`

**Pós-condições:**
- `JobRecord` com status `SUCCEEDED` e lista de artefatos
- Artefatos armazenados no filesystem (path em `artifact.uri`)

**Fluxos alternativos:**
- A2: `idempotency_key` existente → retorna job existente sem criar novo (409 via PostgreSQL)
- A3: Referência sem `accepted_terms` para fonte comercial → 422
- A4: Nenhum patch atende aos limiares → `FAILED` com `error_message`

---

## UC-02: Georreferenciar Lote de Imagens (Batch)

**Ator:** Analista / Integrador  
**Pré-condições:** Múltiplas imagens do mesmo lote territorial

**Fluxo principal:**
1. Analista submete job com `images: [uri1, uri2, ..., uriN]`
2. Worker renderiza referência **uma única vez** para o lote (ReferenceContext)
3. Worker processa cada imagem reutilizando o contexto
4. Resultados por imagem armazenados em `per_image_results`
5. Footprints aceitos exportados em GPKG coletivo

**Extensão UC-02a: Auto-AOI**
- Config `auto_aoi: true` ativa ajuste automático de bounds por consenso
- Para imagens que falham com AOI original, o worker expande progressivamente

---

## UC-03: Recovery de Falhas Batch

**Ator:** Analista  
**Pré-condições:** Job batch com status `SUCCEEDED` ou `FAILED`, com algumas imagens falhadas e pelo menos uma bem-sucedida

**Fluxo principal:**
1. Analista envia `POST /api/v1/jobs/{job_id}/recover-failures`
2. Sistema verifica elegibilidade: `_recovery_eligibility(original_job)`
3. Sistema extrai `seed_patch_ids` dos sucessos originais
4. Sistema cria job de recovery com apenas as imagens falhadas, usando seeds como referência preferida
5. Worker reprocessa imagens falhadas com budget de tentativas maior e patches priorizados

**Pós-condições:**
- `recovery_report.json` e `recovery_graph.json` como artefatos
- Imagens previamente falhadas podem ter novos artefatos

---

## UC-04: Busca de Localização Provável

**Ator:** Analista  
**Pré-condições:** Índice visual construído para a região de interesse

**Fluxo 4a: Construir índice**
1. Analista envia `POST /api/v1/location-search/indexes` com source + bounds + zoom
2. Sistema baixa tiles, extrai descritores globais e salva índice
3. Retorna `{index_id, patch_count}`

**Fluxo 4b: Busca batch**
1. Analista envia `POST /api/v1/location-search/batch-jobs` com `index_id` e `query_asset_uris`
2. Sistema compara descritores das imagens contra o índice
3. Sistema agrupa candidatos por proximidade geográfica (clustering)
4. Retorna `{clusters, outliers, artifacts}`

**Pós-condições:**
- GeoJSON com clusters de provável localização
- GeoPackage com geometrias por imagem

---

## UC-05: Construir Cache de Tiles (MBTiles)

**Ator:** Administrador / Analista  
**Pré-condições:** URL de tile server acessível e espaço em disco

**Fluxo principal:**
1. Analista envia `POST /api/v1/tile-cache/jobs` com URL, bounds, zoom range
2. Sistema inicia thread de download em background
3. Analista monitora progresso em `GET /api/v1/tile-cache/jobs/{id}/progress`
4. Tiles armazenados em arquivo MBTiles (SQLite)
5. Arquivo pode ser servido via `GET /api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}`

---

## UC-06: Upload de Imagem

**Ator:** Analista  
**Pré-condições:** Imagem em formato suportado (JPEG, PNG, TIFF)

**Fluxo principal:**
1. Analista envia `POST /api/v1/uploads/images` com `multipart/form-data`
2. Sistema valida tamanho (≤ `MAX_UPLOAD_SIZE_MB`) e tipo MIME
3. Salva arquivo em diretório de uploads com subdiretório UUID
4. Retorna `asset_uri: "upload://uuid/filename.ext"`
5. `asset_uri` é usado em jobs subsequentes

---

## UC-07: Monitorar Saúde do Serviço

**Ator:** Administrador  

**Fluxos:**
- `GET /health` → healthcheck simples (usado por Docker/K8s)
- `GET /api/v1/ops/dashboard` → contagens de jobs, tamanho de artefatos
- `GET /api/v1/ops/metrics` → métricas OpenTelemetry
- `POST /api/v1/ops/artifacts/expire` → limpeza de artefatos antigos
- `POST /api/v1/ops/backups` → backup operacional

---

## UC-08: Verificar Instalação de IA

**Ator:** Administrador  
**Fluxo principal:**
1. `GET /api/v1/ai-matching/status`
2. Sistema verifica disponibilidade de cada matcher (LightGlue, EfficientLoFTR, MatchAnything)
3. Para cada matcher: lista módulos requeridos e ausentes, dispositivo, produção-seguro
4. Retorna relatório de instalação

---

## Resumo — Matriz Ator × Caso de Uso

| Caso de Uso                    | Analista | Integrador | Worker | Admin |
|---|---|---|---|---|
| UC-01: Georreferenciamento único | ✓ | ✓ | (executor) | |
| UC-02: Batch                   | ✓ | ✓ | (executor) | |
| UC-03: Recovery                | ✓ | ✓ | (executor) | |
| UC-04: Busca de localização    | ✓ | ✓ | | |
| UC-05: Cache de tiles          | ✓ | | | ✓ |
| UC-06: Upload de imagem        | ✓ | ✓ | | |
| UC-07: Monitorar saúde         | | | | ✓ |
| UC-08: Verificar IA            | | | | ✓ |
