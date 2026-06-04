# Georref Webservice — operação local

O Georref é um webservice Python/FastAPI para georreferenciar imagens antigas ou não georreferenciadas usando referência raster/tileada local ou externa. O fluxo operacional atual prioriza uso local via UI, com MBTiles, busca provável, consenso espacial, AOI explícita e IA opcional sempre subordinada ao verificador geométrico forte.

Este README é o manual curto para subir, operar e validar a aplicação localmente. O histórico técnico completo dos sprints foi movido para [`docs/README_HISTORICO_SPRINTS.md`](docs/README_HISTORICO_SPRINTS.md). A documentação incremental permanece em `docs/SPRINT_*.md` e `docs/PATCH_*.md`.

## 1. O que o Georref faz

O sistema executa três fluxos principais:

1. **Georreferenciamento direto**: o usuário envia uma ou mais imagens, desenha/define uma AOI, escolhe uma referência real e cria um job. O sistema tenta matching clássico, valida geometria e exporta COG/GeoJSON/GPKG somente quando o `StrongGeometricVerifier` aprova.
2. **Busca provável por localização**: o usuário usa MBTiles local ou fonte tileada para criar um índice visual, busca candidatos prováveis para imagens não georreferenciadas, visualiza footprints/candidatos/consenso e pode aplicar AOIs automáticas auditáveis.
3. **Diagnóstico com IA**: LightGlue, EfficientLoFTR e MatchAnything podem gerar tentativas diagnósticas ou controladas. IA não substitui o verificador geométrico forte. MatchAnything continua experimental e sem aceite automático por padrão.

O sistema também oferece UI em `/ui/`, API REST, fila Celery, cache MBTiles persistente, exportação de artefatos e relatório de tentativas.

## 2. Requisitos locais

Requisitos base:

- Python 3.11 ou 3.12;
- ambiente virtual Python;
- Redis acessível em `localhost:6379` para fila Celery;
- Node.js disponível apenas para `node --check app/web/static/app.js`;
- dependências geoespaciais compatíveis com `rasterio`, `fiona`, `pyproj` e `opencv-contrib-python-headless`;
- navegador moderno para a UI.

Diretórios usados por padrão:

```text
workdir/      jobs, índices visuais, relatórios e caches internos
uploads/      imagens enviadas
artifacts/    artefatos exportados
mbtiles/      MBTiles locais selecionáveis pela UI
models/       pesos/modelos IA opcionais
backups/      backups operacionais locais
```

Variáveis úteis:

```powershell
$env:GEORREF_WORKDIR="workdir"
$env:GEORREF_UPLOAD_DIR="uploads"
$env:GEORREF_ARTIFACT_DIR="artifacts"
$env:GEORREF_MBTILES_DIR="mbtiles"
$env:GEORREF_REDIS_URL="redis://localhost:6379/0"
$env:GEORREF_JOB_REPOSITORY_BACKEND="json"
$env:GEORREF_PRODUCTION_HARDENING_ENABLED="true"
```

Em operação normal, mantenha demo/mock desligados:

```powershell
$env:GEORREF_ENABLE_DEMO_INDEXES="false"
$env:GEORREF_ALLOW_SYNTHETIC_DEMO="false"
$env:GEORREF_ALLOW_AOI_FALLBACK="false"
```

`reference_smoke`, `mock://`, `fixture://` e `fake_ai` são recursos de teste/CI. Eles não devem aparecer como caminho operacional comum.

## 3. Instalação rápida Windows/PowerShell

No diretório do repositório:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Crie os diretórios locais, se ainda não existirem:

```powershell
mkdir workdir, uploads, artifacts, mbtiles, models, backups -Force
```

Confirme que o Redis está acessível:

```powershell
Test-NetConnection localhost -Port 6379
```

Quando usar EfficientLoFTR pelo pacote externo clonado em `third_party/EfficientLoFTR`, defina o `PYTHONPATH` no terminal da API e no terminal do Celery:

```powershell
$env:PYTHONPATH="$PWD;$PWD\third_party\EfficientLoFTR"
```

## 4. Instalação opcional de IA

A IA é opcional. Para instalar dependências opcionais:

```powershell
python -m pip install -e ".[dev,ai]"
pip install git+https://github.com/cvg/LightGlue.git
```

Os matchers reais atualmente previstos são:

- **LightGlue**: opcional, com pré-cache explícito recomendado; o extra `[ai]` inclui a dependência do pacote LightGlue;
- **EfficientLoFTR**: exige checkpoint local;
- **MatchAnything**: experimental, via Hugging Face/Transformers, exige pesos locais.

`fake_ai` não é IA real. Ele existe apenas para contrato, smoke e CI.

## 5. Baixar modelos oficiais

### 5.1 LightGlue

Para operação reprodutível, faça pré-cache explícito antes de jobs reais. O sistema deve evitar download implícito durante job operacional quando `lightglue_allow_download=false`.

```powershell
python scripts/precache_lightglue.py --extractor superpoint --device cpu
```

Em máquina com CUDA configurada:

```powershell
python scripts/precache_lightglue.py --extractor superpoint --device cuda
```

### 5.2 EfficientLoFTR

Crie o diretório esperado:

```powershell
mkdir models\efficientloftr -Force
```

Baixe o checkpoint oficial/confiável e salve como:

```text
models/efficientloftr/eloftr_outdoor.ckpt
```

Use o mesmo caminho no JSON de configuração:

```json
{
  "efficientloftr_weights_path": "models/efficientloftr/eloftr_outdoor.ckpt"
}
```

### 5.3 MatchAnything

Com `huggingface-hub` instalado:

```powershell
hf download zju-community/matchanything_eloftr --local-dir models\matchanything_eloftr
```

O arquivo esperado pelo check local é:

```text
models/matchanything_eloftr/model.safetensors
```

### 5.4 Check combinado

O repositório inclui `ai_check_all_real.json` com caminhos padrão para validação local:

```powershell
python scripts/check_ai_matchers.py --config .\ai_check_all_real.json
```

## 6. Subir Redis/API/Celery local

Use três terminais.

Terminal 1 — Redis:

```powershell
Test-NetConnection localhost -Port 6379
```

Se o teste falhar, inicie o Redis pelo serviço/instalação local que você usa no Windows/WSL.

Terminal 2 — API:

```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH="$PWD"
uvicorn app.main:app --reload
```

Terminal 3 — Celery:

```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH="$PWD"
celery -A app.workers.celery_app worker --loglevel=info --pool=solo
```

Para debug sem worker separado, apenas em ambiente local/teste:

```powershell
$env:GEORREF_CELERY_TASK_ALWAYS_EAGER="true"
uvicorn app.main:app --reload
```

## 7. Abrir UI

Com a API em execução, abra:

```text
http://127.0.0.1:8000/ui/
```

Na UI, o fluxo operacional deve usar uma referência real:

- MBTiles local existente em `GEORREF_MBTILES_DIR`;
- fonte XYZ/quadkey/WMS/WMTS configurada;
- índice visual criado a partir de MBTiles/fonte real.

Se nenhuma referência real estiver selecionada, a UI deve orientar: **Selecione uma referência real**.

Use o botão **Tutorial** para abrir o tutorial full-screen. Use **Verificar IA** antes de rodar jobs com IA.

## 8. Fluxos recomendados

### 8.1 Georreferenciamento direto sem IA

1. Abra `/ui/`.
2. Envie uma ou mais imagens.
3. Selecione MBTiles local ou referência real.
4. Desenhe a AOI sobre o mapa.
5. Escolha modo `balanced` ou `strict`.
6. Crie o job.
7. Baixe o pacote ZIP ou artefatos individuais se o verificador forte aprovar.

O COG final só deve ser considerado operacional quando a validação geométrica forte aprovar.

Desde o patch operacional 29.1, o modo `balanced` é deliberadamente mais econômico:

```json
{
  "mode": "balanced",
  "max_candidates": 4,
  "mosaic_retry_radii": [0, 1],
  "preprocess_modes": ["gray"],
  "retry_max_candidates": 8,
  "retry_mosaic_retry_radii": [0, 1],
  "retry_preprocess_modes": ["gray"],
  "max_seconds_per_image": 90,
  "max_seconds_per_retry": 60,
  "max_attempts_per_image": 40,
  "max_classical_attempts_per_image": 32,
  "max_retry_attempts_per_image": 8,
  "enable_failed_image_retry": false,
  "diagnostic_artifacts": false
}
```

O pipeline faz primeiro uma tentativa barata com tile simples e `gray`. Mosaicos,
preprocessamentos adicionais, fallback de AOI e IA só devem escalar quando houver sinal
mínimo, como `raw_matches`, `inliers`, `needs_review` ou score visual alto. Falhas duras
como `too_few_matches`, `low_visual_score`, `no_descriptors` e `no_candidate_patches`
não devem disparar busca ampla automaticamente.

### 8.2 Busca provável + consenso + AOI automática

1. Selecione ou gere um MBTiles de busca.
2. Crie/reutilize um índice visual.
3. Rode busca provável para o lote.
4. Analise candidatos, clusters de consenso e outliers.
5. Gere prévia de AOIs automáticas.
6. Aplique AOIs aprovadas e rode o job final.

Guarde o diretório completo do índice visual, não apenas o GPKG de footprints. A busca precisa de `reference_index.json`, `descriptors/*.npy` e `visual_index_footprints.gpkg`.

### 8.3 IA diagnóstica

Use o preset **Diagnóstico leve CPU** ou **LightGlue apenas**. Nesse modo, a IA gera tentativas e diagnósticos, mas não muda sozinha o status final.

Configuração típica:

```json
{
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["lightglue"],
  "ai_max_pairs_per_image": 1,
  "ai_max_seconds_per_pair": 60,
  "ai_max_image_side": 768,
  "ai_max_matches": 1000,
  "lightglue_allow_download": false
}
```

### 8.4 IA produtiva controlada

Use apenas quando o fluxo clássico falhar e houver necessidade de diagnóstico aprofundado:

```json
{
  "ai_enabled": true,
  "ai_policy": "failed_candidates_only",
  "ai_matchers": ["lightglue", "efficientloftr"],
  "ai_max_pairs_per_image": 1,
  "ai_max_seconds_per_pair": 90,
  "ai_max_image_side": 768,
  "ai_max_matches": 1000,
  "lightglue_allow_download": false,
  "efficientloftr_weights_path": "models/efficientloftr/eloftr_outdoor.ckpt"
}
```

Mesmo nesse fluxo, a decisão final continua subordinada ao `StrongGeometricVerifier`.

## 9. Testes antes de commit

Validação mínima:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts tests
node --check app/web/static/app.js
pytest --cov=app --cov-report=xml
```

Smokes operacionais recentes:

```powershell
python scripts/smoke_sprint26_production_demo_hardening.py
python scripts/smoke_sprint27_ai_cache_and_presets.py
python scripts/smoke_sprint28_ui_tutorial_ai_status.py
python scripts/smoke_sprint29_readme_operational.py
python scripts/smoke_patch29_1_attempt_budget.py
python scripts/smoke_patch29_2_scale_ai_ui.py
```

Smokes IA sem modelos reais:

```powershell
python scripts/smoke_sprint23_lightglue_adapter.py --expect-unavailable
python scripts/smoke_sprint24_efficientloftr_adapter.py --expect-unavailable
python scripts/smoke_sprint25_matchanything_adapter.py --expect-unavailable
```

Smokes IA com modelos reais:

```powershell
python scripts/smoke_sprint23_lightglue_adapter.py --run-real-lightglue
python scripts/smoke_sprint24_efficientloftr_adapter.py --run-real-efficientloftr --weights-path models/efficientloftr/eloftr_outdoor.ckpt
python scripts/smoke_sprint25_matchanything_adapter.py --run-real-matchanything
```

### 8.5 Cancelamento de job

O botão **Cancelar job** envia `POST /api/v1/jobs/{job_id}/cancel` e mantém o polling ativo
até o status final virar `canceled`, `failed`, `succeeded` ou `error`. O cancelamento é
cooperativo: o worker interrompe nas verificações seguras de progresso entre candidatos,
preprocessamentos, fallbacks e imagens do lote.


### 8.6 Patch 29.2 — escala final, CRS MBTiles e IA na UI

O georreferenciamento final agora separa explicitamente o zoom da busca nacional do zoom
da referência final. O campo **Zoom final da referência** fica em `z13` por padrão e é
enviado como `candidate_zoom`; os campos `Zoom mín.` e `Zoom máx.` continuam servindo
apenas para download/cache/indexação da busca provável. A escala operacional do mapa
permanece travada em aproximadamente **1:60.000** durante jobs `queued`, `running` e
`cancel_requested`, e a UI bloqueia pan, zoom e edição da AOI até o job terminar, falhar
ou cancelar.

MBTiles raster é tratado operacionalmente como **Web Mercator / EPSG:3857**.
A UI mostra a cobertura operacional em metros (`operational_bounds`/`bounds_epsg3857`)
e não apresenta `bounds` lon/lat como área de trabalho do georreferenciamento.
Quando o arquivo traz apenas metadata lon/lat legado, o backend converte esse valor para
EPSG:3857 antes de expor a cobertura operacional.

A área de IA da UI também foi reorganizada. LightGlue pode ser autorizado explicitamente
para teste pelo checkbox de cache/download; EfficientLoFTR usa por padrão
`models/efficientloftr/eloftr_outdoor.ckpt`; MatchAnything usa por padrão
`models/matchanything_eloftr/model.safetensors`. O painel **Verificar IA** mostra módulos
faltantes, caminhos de pesos e status dos arquivos. Para instalar LightGlue pelo extra
opcional, use `python -m pip install -e ".[dev,ai]"`; em instalações manuais, confirme
com `python -c "import lightglue; print('lightglue ok')"`.

## 10. Troubleshooting

| Erro | Correção |
|---|---|
| `No module named src.loftr` | Defina `$env:PYTHONPATH="$PWD;$PWD\third_party\EfficientLoFTR"` no terminal API e Celery. |
| `No module named einops/joblib/loguru/pytorch_lightning` | Instale `python -m pip install -e ".[ai]"` ou os pacotes opcionais IA. |
| `No module named kornia.utils.grid` | Use `kornia==0.6.11`. |
| `torch.load weights_only` | Use checkpoint oficial confiável; o adapter deve usar `weights_only=False` apenas nesse caso. |
| MatchAnything indisponível | Confira `models/matchanything_eloftr/model.safetensors`, `transformers` e `safetensors`. |
| LightGlue indisponível | Confirme `import lightglue`; marque autorização de cache/download na UI ou rode `scripts/precache_lightglue.py`. |
| MBTiles aparece com CRS errado | Após o Patch 29.2B, a UI deve mostrar CRS operacional EPSG:3857. Se aparecer lon/lat como área operacional, atualize a UI e confira `/api/v1/tile-cache/mbtiles/{nome}/metadata`. |
| Zoom final muda com a busca nacional | Não deve ocorrer após o Patch 29.2: use o campo `Zoom final da referência`; `Zoom máx.` é só da busca/cache. |
| Redis não conecta | Rode `Test-NetConnection localhost -Port 6379` e inicie o Redis local/WSL/serviço. |
| `reference_smoke` não aparece | Esperado em produção. Habilite demo apenas em teste com `GEORREF_ENABLE_DEMO_INDEXES=true`. |
| `mock_tile_source_disabled_in_production` | Use fonte real ou passe `allow_demo=true` apenas em smoke/teste. |
| UI não cria job sem referência | Esperado. Selecione MBTiles/local/XYZ real antes de criar job. |

## 11. Referência resumida de config JSON

### 11.1 Sem IA

```json
{
  "mode": "balanced",
  "ai_enabled": false
}
```

### 11.2 Diagnóstico leve CPU

```json
{
  "mode": "balanced",
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["lightglue"],
  "ai_device": "cpu",
  "ai_max_pairs_per_image": 1,
  "ai_max_seconds_per_pair": 60,
  "ai_max_image_side": 768,
  "ai_max_matches": 1000,
  "lightglue_allow_download": false
}
```

### 11.3 Cascade restrito

```json
{
  "mode": "strict",
  "ai_enabled": true,
  "ai_policy": "cascade",
  "ai_matchers": ["lightglue", "efficientloftr"],
  "ai_device": "auto",
  "ai_fallback_device": "cpu",
  "ai_max_pairs_per_image": 1,
  "ai_max_seconds_per_pair": 90,
  "ai_max_image_side": 768,
  "ai_max_matches": 1000,
  "lightglue_allow_download": false,
  "efficientloftr_weights_path": "models/efficientloftr/eloftr_outdoor.ckpt"
}
```

### 11.4 MatchAnything experimental

```json
{
  "mode": "strict",
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["matchanything"],
  "matchanything_weights_path": "models/matchanything_eloftr/model.safetensors",
  "matchanything_experimental": true,
  "matchanything_allow_auto_accept": false,
  "ai_max_pairs_per_image": 1,
  "ai_max_seconds_per_pair": 120,
  "ai_max_image_side": 768,
  "ai_max_matches": 1000
}
```

## 12. Documentação histórica por sprint

O histórico consolidado anterior ao Sprint 29 está em:

```text
docs/README_HISTORICO_SPRINTS.md
```

Documentação incremental por sprint e patch:

```text
docs/SPRINT_0.md ... docs/SPRINT_28.md
docs/PATCH_SPRINT_*.md
```

O Sprint 29 apenas reorganiza a documentação operacional: não muda contratos de API, matching, busca provável, IA ou critérios de validação geométrica.

## 13. Checklist final de operação local

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
node --check app/web/static/app.js
python scripts/check_ai_matchers.py --config .\ai_check_all_real.json
python scripts/smoke_sprint23_lightglue_adapter.py --run-real-lightglue
python scripts/smoke_sprint24_efficientloftr_adapter.py --run-real-efficientloftr --weights-path models/efficientloftr/eloftr_outdoor.ckpt
python scripts/smoke_sprint25_matchanything_adapter.py --run-real-matchanything
```

## Patch 29.3 — recuperação real, near-miss e estratégia operacional

Este patch consolida ajustes de operação observados em lotes reais:

- **Recuperação de falhas usando sucessos do lote**: o botão de recuperação passa a criar um job real derivado, reprocessando apenas imagens falhadas com prioridade para patches aprovados no lote original. A recuperação não cria COG sintético, não registra artefatos vazios e remove AOI automática por padrão, salvo configuração explícita `preserve_auto_aoi=true`.
- **AOI automática por imagem/cluster**: a AOI sugerida continua sendo uma hipótese operacional. Se ela falhar, o sistema tenta por padrão uma AOI expandida e depois a AOI original como rede de segurança, evitando que uma AOI automática estreita piore um lote que funcionava com a AOI inicial.
- **Balanceado com escalonamento near-miss**: o modo balanceado começa barato, com gray e poucos candidatos, mas pode escalar para mosaico 5x5 somente quando houver sinal real: `raw_matches >= 15`, `inliers >= 5`, `inlier_ratio >= 0.35` ou RMSE baixo (`<= 4 px`) com matches mínimos. O modo rápido continua barato e o modo estrito continua amplo.
- **IA explicitamente solicitada**: a IA não é mais desligada silenciosamente no modo rápido. Se o usuário ativar LightGlue, EfficientLoFTR ou MatchAnything, o relatório deve mostrar tentativa real, indisponibilidade real ou erro real de runtime.
- **Cache de saída IA**: o pipeline mantém cache por processo para `image_cache_key + patch_id + matcher + ai_config_hash`, reduzindo repetição de LightGlue/MatchAnything/EfficientLoFTR quando o mesmo par é avaliado em fallback/retry.
- **Relatório mais transparente**: o relatório passa a expor IA solicitada mas não executada, limiar visual efetivo, erros de runtime do EfficientLoFTR e parâmetros de near-miss.

Preset recomendado para aerofoto/folha antiga sem IA:

```json
{
  "candidate_zoom": 13,
  "zoom_window": 1,
  "max_candidates": 8,
  "mosaic_retry_radii": [0, 1, 2],
  "preprocess_modes": ["gray"],
  "max_attempts_per_image": 72,
  "max_classical_attempts_per_image": 64,
  "strict_validation": true,
  "ai_enabled": false
}
```

Preset recomendado para diagnóstico IA em todas as imagens/candidatos promissores:

```json
{
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["lightglue", "efficientloftr", "matchanything"],
  "ai_min_classical_score_visual": 0.0,
  "ai_max_pairs_per_image": 3,
  "ai_max_seconds_per_pair": 90,
  "lightglue_allow_download": true,
  "efficientloftr_weights_path": "models/efficientloftr/eloftr_outdoor.ckpt",
  "matchanything_weights_path": "models/matchanything_eloftr/model.safetensors"
}
```

## Atualização UI/UX operacional

A interface em `/ui/` foi reorganizada para priorizar operação real e reduzir excesso visual:

- tela principal em três áreas: fluxo do job final, mapa/AOI e status/artefatos;
- busca provável organizada em cinco etapas: MBTiles, índice visual, imagem principal, lote/consensos e AOIs por imagem/cluster;
- card de referência final com CRS operacional EPSG:3857 e zoom final separado da busca nacional;
- IA opcional agrupada em painel próprio, com verificação de disponibilidade e mensagens acionáveis;
- botões, campos, cards e estados visuais padronizados por tokens CSS;
- textos internos de desenvolvimento removidos da UI operacional.

Smoke específico:

```powershell
python scripts/smoke_sprint31_ui_layout_contract.py
```
