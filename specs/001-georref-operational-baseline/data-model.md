# Data Model: Georref Operational Baseline

**Feature**: `001-georref-operational-baseline`
**Date**: 2026-06-03

## Overview

O modelo abaixo descreve as entidades de produto e operacao usadas pelo
baseline. Ele nao substitui classes Python especificas; ele define os dados
que os contratos e historias precisam preservar.

## Entities

### ImageAsset

Representa imagem enviada pelo operador ou referenciada por URI serializavel.

**Fields**:

- `upload_id`: identificador interno unico quando originado por upload.
- `asset_uri`: URI usada em jobs, por exemplo `upload://<id>`.
- `filename`: nome sanitizado do arquivo.
- `content_type`: tipo aceito: JPG, PNG, TIFF, GeoTIFF ou octet-stream.
- `size_bytes`: tamanho armazenado.
- `storage_path`: caminho interno, nunca usado como entrada livre pelo cliente.

**Validation rules**:

- Arquivo nao pode ser vazio.
- Tamanho deve respeitar `GEORREF_MAX_UPLOAD_SIZE_MB`.
- Nome deve ser reduzido ao basename e caracteres inseguros devem ser
  substituidos.

### ReferenceSource

Representa a fonte de referencia usada no job final ou na busca provavel.

**Fields**:

- `source_id`: identificador de catalogo ou fonte customizada.
- `kind`: `xyz`, `quadkey`, `wms`, `wmts` ou `mbtiles`.
- `url_template`: template de tile/requisicao quando fonte externa.
- `provider`: provedor ou origem declarada.
- `accepted_terms`: aceite dos termos/licenca.
- `bounds`: cobertura declarada ou operacional.
- `operational_crs`: CRS usado para operacao; MBTiles raster usa EPSG:3857.
- `mbtiles_name` ou `mbtiles_path`: arquivo local quando `kind=mbtiles`.
- `allow_demo`: somente para testes/smoke.

**Validation rules**:

- Fonte externa exige `url_template` e termos aceitos.
- Fonte demo/fixture e bloqueada em operacao normal.
- MBTiles deve resolver para arquivo dentro de `GEORREF_MBTILES_DIR`.

### AOI

Representa area de interesse desenhada, informada ou derivada.

**Fields**:

- `geometry`: geometria GeoJSON, normalmente Polygon.
- `crs`: CRS da geometria original.
- `operational_bbox`: bbox derivado para tiles/matching.
- `operational_bbox_epsg3857`: bbox convertido para Web Mercator quando
  possivel.
- `area_km2`: area operacional aproximada.
- `source`: `manual`, `auto_aoi`, `fallback`, `original` ou equivalente.

**Validation rules**:

- Deve conter coordenadas validas quando exigida por fluxo real.
- Deve ficar coerente com cobertura da referencia.
- AOI automatica deve registrar politica e motivo.

### GeoreferencingJob

Unidade assicrona de georreferenciamento ou recuperacao.

**Fields**:

- `job_id`: UUID.
- `kind`: `georeference` ou `batch_recovery`.
- `status`: estado operacional.
- `images`: lista de `asset_uri`.
- `reference`: `ReferenceSource`.
- `aoi`: `AOI` opcional, conforme fluxo.
- `config`: configuracao operacional efetiva.
- `idempotency_key`: chave opcional para evitar duplicacao.
- `result_payload`: resultado agregado.
- `error_message`: erro terminal quando houver.
- `created_at`, `updated_at`: timestamps.

**State transitions**:

```text
queued -> running -> succeeded
queued -> running -> failed
queued -> running -> error
queued -> cancel_requested -> canceled
running -> cancel_requested -> canceled
terminal states: succeeded, failed, canceled, error
```

**Validation rules**:

- Jobs operacionais exigem referencia real validada.
- Cancelamento deve ser cooperativo e preservar relatorio possivel.
- Status terminal nao deve voltar a estado ativo.

### ImageResult

Resultado por imagem dentro de job simples ou lote.

**Fields**:

- `image_index`: indice 1-based.
- `asset_uri`: imagem processada.
- `status`: `succeeded` ou `failed`.
- `candidate_patch_id`: patch aceito ou melhor tentativa.
- `attempts`: tentativas classicas/IA.
- `accepted_footprint`: footprint aprovado quando houver.
- `failure_reason`: motivo acionavel.
- `timing`: inicio, fim e duracao.
- `auto_aoi`: decisao e tentativas de AOI automatica, se usada.

### Attempt

Tentativa de matching/georreferenciamento.

**Fields**:

- `attempt_id`: identificador local da tentativa.
- `matcher`: classico, LightGlue, EfficientLoFTR, MatchAnything ou outro.
- `patch_id`: patch de referencia avaliado.
- `preprocess_mode`: modo aplicado a imagem.
- `mosaic_radius`: raio de mosaico quando usado.
- `raw_matches`, `inliers`, `inlier_ratio`: metricas de correspondencia.
- `rmse_px`, `p95_error_px`, `score_visual`: metricas de qualidade.
- `verifier_status`: `succeeded`, `needs_review` ou `failed`.
- `reasons`: motivos de rejeicao ou revisao.
- `diagnostic_artifacts`: caminhos relativos quando gerados.

### Artifact

Arquivo produzido por job, indice, busca ou recuperacao.

**Fields**:

- `name`: nome baixavel.
- `uri`: URI/caminho interno resolvido pelo storage.
- `media_type`: tipo MIME.
- `size_bytes`: tamanho real.
- `created_at`: timestamp.
- `category`: data, gcps, validation, metadata, diagnostics ou report.

**Validation rules**:

- Download so pode resolver nomes conhecidos do job.
- ZIP deve ignorar arquivos ausentes e falhar quando nao houver artefatos.
- Nenhum artefato vazio deve representar sucesso operacional.

### ReferenceIndex

Indice visual reutilizavel de referencia.

**Fields**:

- `index_id`: identificador.
- `status`: estado de preparo.
- `source_id`: origem.
- `index_kind`: demo, real tile index ou MBTiles index.
- `real_reference_index`: booleano.
- `patch_count`: quantidade de patches.
- `descriptor_dimension`: dimensao dos descritores.
- `artifacts`: `reference_index.json`, descritores e footprints.

**Validation rules**:

- Indice real exige bounds, fonte real e `max_tiles`/`max_patches`.
- Indice MBTiles exige arquivo local existente.
- Reuso precisa do diretorio completo, nao apenas GPKG.

### SearchCandidate

Candidato de localizacao provavel.

**Fields**:

- `image_id` ou `asset_uri`: imagem consultada.
- `rank`: ordem.
- `patch_id`: patch candidato.
- `score_visual`: score visual.
- `score_total`: score combinado.
- `bounds`: area candidata.
- `centroid`: ponto aproximado.
- `source_index_id`: indice usado.

### ConsensusCluster

Agrupamento espacial de candidatos em busca de lote.

**Fields**:

- `cluster_id`: identificador.
- `supporting_images`: imagens que sustentam o cluster.
- `candidate_count`: quantidade de candidatos.
- `bounds`: area do consenso.
- `score`: score agregado.
- `outlier_count`: candidatos/imagens fora do consenso.

### AutoAoiDecision

Decisao de AOI automatica.

**Fields**:

- `job_id`: job de busca ou georreferenciamento.
- `image_id`: imagem relacionada.
- `mode`: `fast`, `balanced`, `strict` ou politica equivalente.
- `policy`: parametros efetivos.
- `selected_bounds`: bounds escolhido.
- `original_aoi`: AOI original quando houver.
- `decision`: aceitar, rejeitar, fallback, expandir ou manter original.
- `reason`: justificativa.
- `artifacts`: GeoJSON/GPKG opcionais.

### AIMatchingConfig

Configuracao efetiva de IA.

**Fields**:

- `enabled`: booleano.
- `policy`: `off`, `diagnostic_only`, `failed_candidates_only`, `cascade`,
  `force_ai`.
- `matchers`: lista solicitada.
- `device`, `fallback_device`: destino de inferencia.
- `max_pairs_per_image`, `max_seconds_per_pair`, `max_image_side`,
  `max_matches`: limites.
- `lightglue_*`, `efficientloftr_*`, `matchanything_*`: parametros especificos.
- `acceptance_requires_strong_verifier`: sempre verdadeiro no baseline.

### AIMatcherStatus

Resultado de verificacao de disponibilidade IA.

**Fields**:

- `matcher`: nome.
- `available`: booleano.
- `reason`: motivo de indisponibilidade.
- `weights_path`: caminho esperado quando aplicavel.
- `module_status`: import/dependency status.
- `warnings`: avisos.

### TileCacheJob

Criacao ou retomada de MBTiles persistente.

**Fields**:

- `job_id`: identificador.
- `source_id`: fonte tileada.
- `bounds`: area a baixar.
- `min_zoom`, `max_zoom`: faixa.
- `mbtiles_name`: arquivo alvo.
- `requested_tiles`, `downloaded_tiles`, `failed_tiles`, `pending_tiles`,
  `skipped_tiles`.
- `percent_complete`: progresso.
- `warnings`: avisos.
- `running`: booleano.

### RecoveryJob

Job derivado para recuperar falhas de lote.

**Fields**:

- `original_job_id`: job fonte.
- `recovery_job_id`: novo job.
- `seed_patch_ids`: patches aprovados usados como prior.
- `failed_images`: imagens reprocessadas.
- `recovery_parent_checksum`: checksum do relatorio original.
- `recovery_report`: plano e status.
- `recovery_graph`: relacao entre job original e derivado.

## Relationships

- `GeoreferencingJob` possui uma ou mais `ImageAsset`.
- `GeoreferencingJob` usa uma `ReferenceSource` e opcionalmente uma `AOI`.
- `GeoreferencingJob` produz zero ou mais `ImageResult`, `Artifact` e
  `JobEvent`.
- `ImageResult` possui muitas `Attempt`.
- `ReferenceIndex` e usado por `SearchCandidate` e `ConsensusCluster`.
- `AutoAoiDecision` pode derivar de `SearchCandidate` ou `ConsensusCluster` e
  alimentar `GeoreferencingJob`.
- `RecoveryJob` referencia um `GeoreferencingJob` original e cria outro job
  real derivado.
- `AIMatchingConfig` influencia `Attempt`; `AIMatcherStatus` valida
  disponibilidade antes do job.

## Data Retention

- `uploads/` e `artifacts/` podem ser limpos pela API de runtime.
- `mbtiles/`, repositorio de jobs e indices de referencia sao preservados por
  padrao.
- Retencao operacional default de artefatos: 30 dias, salvo configuracao.
