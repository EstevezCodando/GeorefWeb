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
