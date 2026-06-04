# Sprint 21 — modos Diagnóstico e Bootstrap intralote

O Sprint 21 amplia o processamento final com dois modos operacionais novos na UI e no backend:

- **Diagnóstico**: foco em entender por que o georreferenciamento funcionou, falhou ou ficou ambíguo.
- **Bootstrap intralote**: após o fluxo normal, usa imagens do próprio lote já georreferenciadas como referências temporárias para tentar recuperar imagens que falharam.

A seleção na UI agora fica:

```text
Modo de processamento:
[ Rápido ]
[ Balanceado ]
[ Estrito ]
[ Diagnóstico ]
[ Bootstrap intralote ]
```

## Modo Diagnóstico

No modo diagnóstico, o foco é **entender**, não apenas tentar produzir o COG final.

Fluxo conceitual:

```text
entrada
↓
testa vários candidatos, zooms, mosaicos e pré-processamentos
↓
guarda os melhores sucessos e melhores falhas
↓
exporta imagens comparativas, métricas, matches, inliers e rejeitados
↓
explica por que aceitou/rejeitou cada tentativa
```

O modo diagnóstico serve para responder perguntas como:

- a AOI está errada ou só pouco precisa?
- o zoom está alto demais?
- o zoom está baixo demais?
- há matches, mas poucos inliers?
- os inliers estão concentrados em um canto?
- o candidato correto apareceu entre os melhores, mas foi rejeitado por threshold?
- o algoritmo está caindo em uma área visualmente parecida?
- a imagem antiga mudou demais para RootSIFT/SIFT tradicional?
- preciso usar mosaico maior?
- preciso tentar IA/local feature matching mais robusto?

### Artefatos por imagem

O Sprint 21 passa a gerar uma camada adicional de relatórios por imagem:

```text
image_001/
  summary.json
  candidate_rankings.csv
  visual_report.html
  rejected_by_reason/
    <reason>.json
  attempt_diagnostics.zip
```

Além dos artefatos do Sprint 20:

```text
attempt_diagnostics/
  *_matches.json
  *_matches.geojson
  *_inliers.geojson
  *_rejected_inliers.geojson
  *_rejected_inliers.gpkg quando Fiona/GPKG estiver disponível
  *_visual.jpg
```

### Configuração efetiva

Quando `mode=diagnostic`, o backend usa padrões mais amplos:

```json
{
  "mode": "diagnostic",
  "diagnostic_artifacts": true,
  "diagnostic_max_drawn_matches": 120,
  "max_candidates": 12,
  "retry_max_candidates": 40,
  "mosaic_retry_radii": [0, 1, 2, 3],
  "retry_mosaic_retry_radii": [0, 1, 2, 3],
  "preprocess_modes": ["gray", "gray_clahe", "gray_edges", "gray_clahe_edges"],
  "retry_preprocess_modes": ["gray", "gray_clahe", "gray_edges", "gray_clahe_edges"],
  "max_seconds_per_image": 600
}
```

## Modo Bootstrap intralote

O Bootstrap intralote implementa um ciclo iterativo sobre o lote:

```text
10 imagens no lote
↓
3 georreferenciam com sucesso usando referência externa
↓
essas 3 viram novas referências internas do lote
↓
as 7 falhadas são testadas contra essas 3
↓
se mais 2 georreferenciam, agora 5 imagens viram referência
↓
repete até não aumentar mais o número de imagens georreferenciadas
```

Papel do modo:

1. rodar o fluxo normal contra MBTiles/WMS;
2. separar imagens com sucesso e imagens falhadas;
3. transformar imagens bem-sucedidas em referências locais temporárias;
4. tentar georreferenciar as falhadas contra essas referências internas;
5. quando uma falhada tiver sucesso, adicioná-la ao conjunto de referências;
6. repetir até:
   - todas georreferenciem; ou
   - nenhuma imagem nova seja resolvida em uma rodada; ou
   - atingir limite de iterações/tempo.

### Travas implementadas

O Sprint 21 aceita as travas abaixo no JSON avançado e aplica defaults quando o modo `bootstrap_intralote` é selecionado:

```json
{
  "enable_batch_bootstrap": true,
  "max_bootstrap_iterations": 5,
  "min_seed_images": 2,
  "min_seed_confidence": 0.75,
  "max_reference_images_per_failed_image": 8,
  "accept_only_if_improves_confidence": true,
  "require_spatial_overlap": true,
  "export_bootstrap_graph": true
}
```

### Artefatos do bootstrap

Quando o modo é ativado, o job passa a poder gerar:

```text
batch_bootstrap_report.json
batch_bootstrap_graph.geojson
```

O `job_report.json` também inclui:

```json
{
  "sprint21": {
    "processing_mode": "bootstrap_intralote",
    "diagnostic_mode": false,
    "bootstrap_intralote": {
      "enabled": true,
      "status": "completed",
      "recovered_total": 2,
      "events": []
    }
  }
}
```

## Arquivos alterados

- `app/web/static/index.html`
- `app/web/static/app.js`
- `app/core/georeferencing/candidate_pipeline.py`
- `app/core/georeferencing/__init__.py`
- `app/workers/tasks.py`
- `scripts/smoke_sprint21_modes.py`
- `README.md`
- `docs/SPRINT_21.md`

## Validação sugerida

```powershell
node --check app/web/static/app.js
python scripts/smoke_sprint20_ui_reference_guard.py
python scripts/smoke_sprint20_attempt_diagnostics.py
python scripts/smoke_sprint21_modes.py
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
```


---

## Patch 21.1 — Serviço puro de derivação de AOI automatizada

O Patch 21.1 adiciona a primeira peça do fluxo de AOI automatizada por imagem. Ele ainda não altera a UI nem o worker, mas cria o serviço puro que será usado pelos patches seguintes para gerar prévia, exibir polígonos e processar cada imagem com uma AOI operacional própria.

### Módulos adicionados

```text
app/core/auto_aoi/__init__.py
app/core/auto_aoi/types.py
app/core/auto_aoi/policy.py
app/core/auto_aoi/geometry.py
app/core/auto_aoi/service.py
```

### Contrato de entrada

O serviço recebe:

```text
BatchLocationSearchResult compatível estruturalmente
AOI original
AutoAoiPolicy
```

O serviço usa os campos já existentes em `images`, `candidates`, `clusters` e `outliers`. Como o cluster atual ainda não serializa explicitamente os `candidate_id` membros, o suporte de consenso no 21.1 é inferido por:

```text
image_id presente em cluster.supporting_images
+
centro/interseção do candidato dentro do bbox do cluster
+
candidato não listado como outlier
```

Essa inferência é suficiente para o serviço puro do 21.1 e poderá ser substituída por associação explícita de membros quando o endpoint de prévia persistente for implementado.

### Contrato de saída

O serviço retorna `AutoAoiResult`, contendo:

```text
policy
original_aoi
summary
decisions
```

Cada `AutoAoiDecision` registra:

```text
image_id
asset_uri
filename
selected
strategy
confidence
bounds
source_candidate_id
source_patch_id
source_rank
score_total
score_visual
score_geom
rank_gap
cluster_id
cluster_supported
was_outlier
reason
metadata
```

### Estratégias de decisão

```text
rank1_strong
consensus_candidate
topk_union
original_aoi_fallback
rejected_empty_geometry
rejected_low_score
rejected_large_union
```

### Guardrails implementados

- uso direto de rank1 somente com score visual, score total e gap suficientes;
- rejeição de rank1 outlier;
- preferência por candidato da própria imagem dentro de consenso quando a política permite;
- união top-k para casos ambíguos;
- buffer percentual com `min_buffer_m` e `max_buffer_m` opcional;
- clamp pela AOI original;
- validação de área vazia;
- rejeição de AOI automatizada grande demais via `max_auto_aoi_area_ratio`;
- fallback explícito para AOI original.

### Testes unitários adicionados

```text
tests/unit/test_sprint21_1_auto_aoi.py
```

Cobertura mínima:

- rank1 forte gera `rank1_strong`;
- rank1 outlier e rank2 em consenso gera `consensus_candidate`;
- rank1/rank2 ambíguos geram `topk_union`;
- scores baixos caem em fallback;
- buffer respeita `min_buffer_m`;
- AOI final é clampada pela AOI original;
- união top-k grande demais cai em fallback;
- imagem sem candidatos cai em fallback.

### Validação

```powershell
python -m ruff check .
python -m mypy app
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py
```

---

## Patch 21.2 — Endpoint de prévia das AOIs automatizadas

O Patch 21.2 expõe o serviço puro do 21.1 como uma prévia calculável por API, logo após a busca provável em lote e a etapa de consenso espacial.

### Endpoint

```http
POST /api/v1/location-search/batch-jobs/{job_id}/auto-aois/preview
```

Esse endpoint usa o `location_search_report.json` já persistido no diretório do batch job e não cria job final de georreferenciamento.

### Payload

Campos principais:

```json
{
  "mode": "balanced",
  "buffer_percent": 0.15,
  "min_buffer_m": 300,
  "max_buffer_m": 3000,
  "min_score_visual": 0.80,
  "min_score_total": 0.78,
  "min_rank_gap": 0.03,
  "top_k_union": 3,
  "max_auto_aoi_area_ratio": 0.60,
  "clamp_to_original_aoi": true,
  "prefer_consensus_candidate": true,
  "fallback_to_original_aoi": true,
  "export_artifacts": true,
  "artifact_formats": ["geojson", "gpkg"]
}
```

Todos os parâmetros de política são opcionais. Quando omitidos, o backend usa os defaults do modo escolhido em `default_auto_aoi_policy()`.

O campo `original_aoi` também é opcional:

```json
{
  "original_aoi": {
    "minx": -48.2,
    "miny": -16.2,
    "maxx": -47.6,
    "maxy": -15.5,
    "crs": "EPSG:4326"
  }
}
```

Quando `original_aoi` não é informado, o backend deriva a AOI operacional a partir do footprint do índice visual e, se necessário, da união dos candidatos do batch. Essa derivação é um fallback para o 21.2; a UI do 21.3 deverá passar a controlar explicitamente a AOI original utilizada na prévia.

### Resposta

```json
{
  "job_id": "batch-...",
  "index_id": "...",
  "mode": "balanced",
  "policy": {},
  "original_aoi": {},
  "summary": {
    "image_count": 20,
    "auto_aoi_count": 16,
    "consensus_candidate_count": 5,
    "topk_union_count": 3,
    "fallback_original_count": 4,
    "fallback_count": 4,
    "high_confidence_count": 9,
    "medium_confidence_count": 7,
    "low_confidence_count": 0,
    "strategy_counts": {}
  },
  "decisions": [],
  "artifacts": []
}
```

Cada item de `decisions` é a serialização de `AutoAoiDecision` e inclui `image_id`, `asset_uri`, `filename`, `selected`, `strategy`, `confidence`, `bounds`, scores, `rank_gap`, `cluster_id`, `cluster_supported`, `was_outlier`, `reason` e `metadata`.

### Artefatos opcionais

Quando `export_artifacts=true`, o endpoint gera, de forma idempotente, os arquivos abaixo no diretório do batch job:

```text
auto_aoi_preview_report.json
auto_image_aois_preview.geojson
auto_image_aois_preview.gpkg
```

A camada GPKG usa o nome:

```text
auto_image_aois
```

Campos principais:

```text
image_id
filename
strategy
confidence
selected
rank
score
visual
geom
rank_gap
cluster_id
outlier
buffer_pct
min_buf_m
status
reason
```

### Arquivos adicionados/alterados

```text
app/api/location_search.py
app/application/location_search.py
app/core/auto_aoi/__init__.py
app/core/auto_aoi/exports.py
app/core/auto_aoi/service.py
app/core/auto_aoi/types.py
tests/unit/test_sprint21_2_auto_aoi_policy_modes.py
tests/integration/test_sprint21_2_auto_aoi_preview_api.py
README.md
docs/SPRINT_21.md
```

### Guardrails do 21.2

- O endpoint só calcula prévia; não cria job final de georreferenciamento.
- O comportamento do worker permanece inalterado.
- Cada imagem do lote recebe exatamente uma decisão, inclusive quando a decisão é fallback para AOI original.
- A resposta inclui resumo agregado com contagens por estratégia e confiança.
- A mesma entrada gera a mesma prévia e sobrescreve os mesmos nomes de artefato.
- O endpoint aceita `original_aoi` explícita, mas tem fallback operacional para o footprint do índice visual.
- Nenhum pacote de IA é adicionado.

### Validação sugerida

```powershell
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py
python -m pytest tests/unit/test_sprint21_2_auto_aoi_policy_modes.py
python -m pytest tests/integration/test_sprint21_2_auto_aoi_preview_api.py
python -m ruff check .
python -m mypy app
python -m pytest
```


## Patch 21.3 — UI: botão pós-consenso e visualização das AOIs

O Patch 21.3 adiciona a camada de interface para o fluxo de AOI automatizada por imagem. Ele usa o serviço puro do 21.1 e o endpoint de prévia do 21.2, mas ainda não altera o worker de georreferenciamento final.

### Fluxo de usuário

```text
1. Usuário cria ou seleciona índice visual.
2. Usuário executa etapa 3, se quiser validar a 1ª imagem.
3. Usuário executa etapa 4 de consenso espacial multi-imagem.
4. UI habilita “5. Usar AOIs automatizadas por imagem”.
5. Usuário abre o painel, ajusta política e clica em “Gerar prévia”.
6. UI renderiza summary, tabela e camada “AOIs automatizadas”.
7. Usuário pode baixar o GPKG de prévia.
8. Usuário clica em “Aplicar AOIs ao job”.
9. O próximo job recebe `config.auto_aoi.enabled=true` com as decisões da prévia.
```

### Controles adicionados

```text
Modo: conservador, balanceado, agressivo
Buffer percentual
Buffer mínimo em metros
Limitar AOIs à AOI original
Usar consenso como reforço
Permitir fallback para AOI original
Gerar prévia
Aplicar AOIs ao job
Baixar GPKG de prévia
Cancelar
```

### Camada OpenLayers

A UI adiciona `state.autoAoiSource` e uma nova camada vetorial controlada pelo checkbox:

```text
AOIs automatizadas
```

A camada é renderizada a partir de `decisions[].bounds` retornados pelo endpoint. O tooltip de cada feição exibe:

```text
Imagem
Estratégia
Confiança
Score visual
Score total
Gap rank1-rank2
Cluster
Buffer
Status
Motivo
```

### Payload aplicado ao job

Quando a prévia é aplicada, o próximo job de georreferenciamento recebe:

```json
{
  "config": {
    "auto_aoi": {
      "enabled": true,
      "mode": "balanced",
      "policy": {},
      "summary": {},
      "decisions": [],
      "preview_job_id": "...",
      "preview_artifacts": [],
      "fallback": {
        "enabled": true,
        "levels": [
          {"name": "auto_aoi_30", "source": "selected", "buffer_percent": 0.30},
          {"name": "top3_union_15", "source": "topk", "top_k": 3, "buffer_percent": 0.15},
          {"name": "top5_union_20", "source": "topk", "top_k": 5, "buffer_percent": 0.20},
          {"name": "original_aoi", "source": "original"}
        ]
      },
      "note": "Sprint 21.4: worker usa AOI operacional por imagem e registra fallbacks."
    }
  }
}
```

### Guardrails

- O botão de AOI automatizada só fica ativo depois de uma etapa 4 válida.
- A UI envia a AOI desenhada como `original_aoi` para o endpoint de prévia.
- A prévia é descartada se o usuário muda uploads, AOI ou parâmetros da política.
- Imagens em fallback para AOI original são destacadas em aviso.
- A tabela mostra estratégia, confiança, score, gap, cluster e status por imagem.
- O GPKG de prévia fica acessível pelo painel da UI.
- No 21.3 o worker ainda não era alterado; o 21.4 ativa o uso efetivo das AOIs por imagem.

### Arquivos alterados

```text
app/web/static/index.html
app/web/static/app.js
app/web/static/styles.css
README.md
docs/SPRINT_21.md
```

### Validação sugerida

```powershell
node --check app/web/static/app.js
python -m ruff check .
python -m mypy app
python -m pytest
```

## Patch 21.4 — Integração no job de georreferenciamento

O Patch 21.4 conecta o payload `config.auto_aoi` ao worker de georreferenciamento em lote. A UI já envia as decisões aplicadas desde o 21.3; agora o worker usa essas decisões para processar cada imagem com uma AOI operacional própria.

### Contrato aceito pelo worker

```json
{
  "config": {
    "auto_aoi": {
      "enabled": true,
      "mode": "balanced",
      "policy": {},
      "summary": {},
      "decisions": [
        {
          "image_id": "upload://img-001",
          "asset_uri": "upload://img-001",
          "selected": true,
          "strategy": "rank1_strong",
          "confidence": "high",
          "bounds": {"minx": -43.8, "miny": -22.8, "maxx": -43.7, "maxy": -22.7, "crs": "EPSG:4326"},
          "source_rank": 1,
          "score_total": 0.91,
          "score_visual": 0.89,
          "rank_gap": 0.06,
          "cluster_id": "cluster-001"
        }
      ],
      "fallback": {
        "enabled": true,
        "levels": [
          {"name": "auto_aoi_30", "source": "selected", "buffer_percent": 0.30},
          {"name": "top3_union_15", "source": "topk", "top_k": 3, "buffer_percent": 0.15},
          {"name": "top5_union_20", "source": "topk", "top_k": 5, "buffer_percent": 0.20},
          {"name": "original_aoi", "source": "original"}
        ]
      }
    }
  }
}
```

### Regras implementadas

- Se `config.auto_aoi.enabled` estiver ausente ou falso, o comportamento antigo é mantido.
- A decisão é resolvida por `asset_uri`, `image_id` ou `image_index`.
- Se a decisão existir, estiver selecionada e contiver bounds válidos, o worker usa esses bounds na referência operacional daquela imagem.
- Se a decisão estiver ausente, não selecionada ou inválida, o worker registra warning e usa a AOI original.
- A AOI menor não relaxa RootSIFT/RANSAC/StrongGeometricVerifier.
- Se a primeira tentativa falhar, o worker percorre os níveis de fallback habilitados.
- Fallbacks `source=topk` só são executados quando o payload trouxer geometria top-k em `metadata.topk_bounds`, `metadata.top3_bounds` ou equivalente; caso contrário, a tentativa é registrada como `skipped`.
- O fallback `source=original` volta para a AOI original do job.

### Auditoria por imagem

Cada item de `per_image_results` pode incluir:

```json
{
  "auto_aoi": {
    "enabled": true,
    "decision_found": true,
    "strategy": "rank1_strong",
    "confidence": "high",
    "selected_bounds": {},
    "effective_initial_bounds": {},
    "successful_fallback_level": "initial",
    "attempt_count": 1,
    "attempts": [
      {
        "attempt_no": 1,
        "attempt_name": "initial",
        "source": "selected",
        "status": "succeeded",
        "quality_passed": true
      }
    ],
    "warnings": []
  }
}
```

O `job_report.json` também expõe `result.sprint21.auto_aoi` com resumo agregado.

### Arquivos alterados

```text
app/workers/tasks.py
app/web/static/app.js
tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py
README.md
docs/SPRINT_21.md
```

### Validação sugerida

```powershell
node --check app/web/static/app.js
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py tests/unit/test_sprint21_2_auto_aoi_policy_modes.py tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py -q
python -m ruff check .
python -m mypy app
python -m pytest
```

## Patch 21.5 — Filtro espacial para MBTiles local

O Patch 21.5 garante que as AOIs individualizadas do 21.4 tragam ganho real também quando a referência final é um **MBTiles local**.

Até o 21.4, o worker já conseguia trocar `reference.bounds` por imagem quando `config.auto_aoi.enabled=true`. Porém, no caso de MBTiles, a rotina de leitura ainda carregava tiles por `zoom_level` e `LIMIT`, sem transformar a AOI operacional em uma faixa espacial de tiles. Isso podia fazer a imagem ser georreferenciada contra um conjunto maior que o necessário, mesmo com AOI individualizada.

### Implementação

`app/core/search/mbtiles_index.py` passa a expor:

```text
TileRange
bbox_to_tile_range(bounds, zoom)
mbtiles_query_tiles_in_range(connection, zoom, max_tiles, tile_range, scheme)
filter_patch_inputs_by_bounds(patches, bounds)
```

A rotina `build_mbtiles_patch_inputs` agora aceita:

```python
bounds: Bounds | None = None
fallback_to_full_scan_on_empty: bool = True
```

Quando `bounds` é informado, o backend:

1. converte a AOI operacional para EPSG:4326;
2. calcula a faixa inclusiva `x_min/x_max/y_min/y_max` no esquema XYZ;
3. lê o metadado `scheme` do MBTiles;
4. assume `tms` quando o metadado não existe, preservando o comportamento anterior;
5. converte a faixa de `y` para `tile_row` quando o esquema é TMS;
6. consulta somente tiles no intervalo `tile_column/tile_row` necessário;
7. expande a consulta pelo maior raio de mosaico para permitir 3x3 e 5x5 nas bordas;
8. filtra os patches finais por interseção com a AOI operacional.

### Integração no georreferenciamento

`app/core/georeferencing/candidate_pipeline.py` agora chama:

```python
build_mbtiles_patch_inputs(
    reference.mbtiles_path,
    zoom=zoom,
    source_id=reference.source_id,
    max_patches=config.max_tiles,
    bounds=reference.bounds,
)
```

Como o 21.4 já monta uma referência operacional por imagem, o 21.5 faz o MBTiles respeitar essa AOI individual na consulta SQL.

### Guardrails

- Sem `bounds`, a leitura antiga permanece: `WHERE zoom_level=? ORDER BY tile_column, tile_row LIMIT ?`.
- Se `metadata.scheme` não existir, o leitor assume `tms`.
- Se `metadata.scheme=xyz`, o leitor não inverte `tile_row`.
- A faixa consultada é expandida pelo maior raio de mosaico, mas os patches emitidos ainda precisam intersectar a AOI.
- Se o filtro espacial não encontrar tiles, a rotina faz fallback controlado para leitura sem filtro e emite `RuntimeWarning`.
- O fallback pode ser desabilitado em teste ou uso avançado com `fallback_to_full_scan_on_empty=false`.
- A AOI menor não relaxa RootSIFT, RANSAC ou StrongGeometricVerifier.

### Testes adicionados

```text
tests/unit/test_sprint21_5_mbtiles_spatial_filter.py
```

Cobertura mínima:

- bbox pequeno vira faixa de tile esperada;
- MBTiles sem `bounds` mantém leitura completa por zoom;
- bbox pequeno retorna subconjunto de patches;
- `scheme=tms` converte `y` antes de consultar;
- `scheme=xyz` preserva `y`;
- bbox fora da cobertura retorna vazio controlado na consulta espacial.

### Validação sugerida

```powershell
python -m pytest tests/unit/test_sprint21_5_mbtiles_spatial_filter.py -q
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py tests/unit/test_sprint21_2_auto_aoi_policy_modes.py tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py tests/unit/test_sprint21_5_mbtiles_spatial_filter.py -q
python -m ruff check .
python -m mypy app
python -m pytest
```

## Patch 21.6 — Exportação final e auditoria em artefatos

O Patch 21.6 transforma os dados de `auto_aoi` registrados por imagem no 21.4 em artefatos finais auditáveis. A mudança não altera a escolha da AOI nem os thresholds geométricos: ela apenas materializa as decisões e tentativas em arquivos de revisão.

### Artefatos finais

Quando `config.auto_aoi.enabled=true`, o worker gera:

```text
auto_aoi_report.json
auto_image_aois.geojson
auto_image_aois.gpkg
auto_image_aoi_attempts.gpkg
```

`auto_aoi_report.json` consolida:

- política e modo usados;
- resumo agregado;
- uma decisão por imagem;
- tentativas de AOI/fallback;
- bounds, scores e motivos;
- warnings operacionais.

O relatório não inclui imagens, descritores, arrays pesados, rasters ou pontos brutos de matching.

### Camadas GIS

`auto_image_aois.gpkg` contém a camada `auto_image_aois`, com um polígono por imagem representando a AOI escolhida inicialmente.

`auto_image_aoi_attempts.gpkg` contém a camada `auto_image_aoi_attempts`, com um polígono por tentativa efetiva de AOI ou fallback.

Os campos principais são:

```text
image_idx, filename, asset_uri, strategy, confidence, selected, rank,
score, visual, geom, gap, cluster_id, outlier, buffer_pct,
min_buf_m, fallback, status, reason
```

Para tentativas:

```text
image_idx, filename, attempt_no, attempt, source, bounds_crs,
status, quality, inliers, ratio, rmse_px, p95_px, reason, buffer_pct
```

### Integração com o job_report

`result.sprint21.auto_aoi` passa a incluir `artifact_names` quando os artefatos finais são gravados.

### Testes adicionados

```text
tests/unit/test_sprint21_6_auto_aoi_final_exports.py
```

Cobertura:

- `auto_aoi_report.json` produz resumo coerente com `per_image_results`;
- JSON não contém nomes de campos associados a arrays pesados;
- GeoJSON final contém uma feição por imagem com AOI;
- GPKG final contém a camada `auto_image_aois`;
- GPKG de tentativas contém a camada `auto_image_aoi_attempts`.

### Validação sugerida

```powershell
python -m pytest tests/unit/test_sprint21_6_auto_aoi_final_exports.py -q
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py tests/unit/test_sprint21_2_auto_aoi_policy_modes.py tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py tests/unit/test_sprint21_5_mbtiles_spatial_filter.py tests/unit/test_sprint21_6_auto_aoi_final_exports.py -q
python -m ruff check .
python -m mypy app
python -m pytest
```

## Patch 21.7 — Documentação, smoke test e fechamento do fluxo AOI automatizada

O Patch 21.7 fecha o bloco **Sprint 21.x — AOI automatizada por imagem** com documentação consolidada, smoke test dedicado e uma revisão de aderência ao plano original de implementação.

### Documentação consolidada

O `README.md` passa a ter uma seção operacional específica chamada **AOI automatizada por imagem**, cobrindo:

- quando usar e quando evitar o recurso;
- a diferença entre candidato visual e validação geométrica real;
- os modos `conservative`, `balanced` e `aggressive`;
- o papel dos fallbacks;
- a interpretação de `auto_image_aois.gpkg`;
- a interpretação de `auto_aoi_report.json`;
- o fluxo recomendado antes do Sprint 22 com matchers de IA.

### Smoke test adicionado

Foi adicionado:

```text
scripts/smoke_sprint21_auto_aoi.py
```

O smoke é um teste de contrato ponta a ponta leve. Ele não exige subir servidor, banco, Redis ou Celery. Em vez disso, valida os pontos de integração que compõem o fluxo completo:

1. serviço de decisão `derive_auto_aoi_decisions`;
2. geração de prévia com uma decisão por imagem;
3. presença de metadata `top3_bounds` para fallback top-k;
4. exportação de prévia `auto_image_aois_preview.geojson` e `auto_image_aois_preview.gpkg`;
5. payload compatível com `config.auto_aoi`;
6. relatório final `auto_aoi_report.json` via builder;
7. exportação final `auto_image_aois.gpkg`;
8. exportação de tentativas `auto_image_aoi_attempts.gpkg`;
9. ausência de payloads pesados no JSON final;
10. presença dos contratos de UI, endpoint, worker, filtro MBTiles e documentação.

Execução:

```powershell
python scripts/smoke_sprint21_auto_aoi.py
```

### Complemento de implementação identificado na revisão do plano

Durante a revisão do `plano_patch_sprint_21_aoi_automatizada.md`, foi identificado que o worker do 21.4 já suportava níveis de fallback `top3_union_15` e `top5_union_20`, mas a decisão da prévia nem sempre carregava bounds top-k suficientes no `metadata`.

O 21.7 completa essa lacuna no serviço de AOI automatizada:

- decisões `rank1_strong` e `consensus_candidate` agora incluem bounds top-k operacionais em `metadata` quando há candidatos suficientes;
- decisões `topk_union` também preservam `topk_bounds`, `top3_bounds` ou `top5_bounds` conforme aplicável;
- o worker passa a ter geometria para níveis `source=topk` quando o payload de prévia contém esses metadados;
- se a união top-k exceder `max_auto_aoi_area_ratio` ou for inválida, o metadata não é emitido, preservando o guardrail existente.

### Checklist de aderência ao plano Sprint 21.x

Implementado:

- 21.1: serviço puro em `app/core/auto_aoi` com política, tipos, geometria e testes;
- 21.2: endpoint de prévia pós-consenso e artefatos opcionais de prévia;
- 21.3: UI com botão pós-consenso, painel de política, camada no mapa e aplicação ao payload do job;
- 21.4: worker usando AOI operacional por imagem, fallback e metadados por imagem;
- 21.5: filtro espacial para MBTiles local por faixa `z/x/y`, incluindo `scheme=tms|xyz`;
- 21.6: artefatos finais `auto_aoi_report.json`, `auto_image_aois.geojson`, `auto_image_aois.gpkg` e `auto_image_aoi_attempts.gpkg`;
- 21.7: README consolidado, smoke test e fechamento da lacuna de metadata top-k.

Ponto deliberadamente mantido para evolução futura:

- associação explícita de `candidate_id` dentro de cada cluster de consenso. No Sprint 21.x, o suporte de consenso continua sendo inferido por imagem, bbox/interseção e outlier, conforme definido no 21.1. Essa representação é suficiente para o fluxo atual, mas uma relação explícita cluster-candidato pode melhorar auditoria e explicabilidade em sprint futuro.

### Validação sugerida

```powershell
python scripts/smoke_sprint21_auto_aoi.py
python -m pytest tests/unit/test_sprint21_1_auto_aoi.py tests/unit/test_sprint21_2_auto_aoi_policy_modes.py tests/unit/test_sprint21_4_auto_aoi_worker_helpers.py tests/unit/test_sprint21_5_mbtiles_spatial_filter.py tests/unit/test_sprint21_6_auto_aoi_final_exports.py -q
python -m ruff check .
python -m mypy app
python -m pytest
```

### Arquivos alterados/adicionados no 21.7

```text
app/core/auto_aoi/service.py
tests/unit/test_sprint21_1_auto_aoi.py
scripts/smoke_sprint21_auto_aoi.py
README.md
docs/SPRINT_21.md
```
