# Quickstart: Georref Operational Baseline

**Feature**: `001-georref-operational-baseline`
**Date**: 2026-06-03

## Purpose

Validar que o baseline operacional descrito na especificacao esta coerente com
o repositorio atual e pode ser executado localmente.

## Prerequisites

- Python 3.11 ou 3.12.
- Ambiente virtual Python.
- Redis acessivel em `localhost:6379` para worker Celery.
- Node.js para validacao de sintaxe da UI.
- Dependencias geoespaciais compativeis com Rasterio, Fiona, PyProj e OpenCV.
- Navegador moderno.
- MBTiles ou fonte real quando a validacao envolver georreferenciamento real.
- Modelos IA opcionais apenas para smokes reais de IA.

## Setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Criar diretorios operacionais:

```powershell
mkdir workdir, uploads, artifacts, mbtiles, models, backups -Force
```

Configurar ambiente local seguro:

```powershell
$env:GEORREF_WORKDIR="workdir"
$env:GEORREF_UPLOAD_DIR="uploads"
$env:GEORREF_ARTIFACT_DIR="artifacts"
$env:GEORREF_MBTILES_DIR="mbtiles"
$env:GEORREF_REDIS_URL="redis://localhost:6379/0"
$env:GEORREF_JOB_REPOSITORY_BACKEND="json"
$env:GEORREF_PRODUCTION_HARDENING_ENABLED="true"
$env:GEORREF_ENABLE_DEMO_INDEXES="false"
$env:GEORREF_ALLOW_SYNTHETIC_DEMO="false"
$env:GEORREF_ALLOW_AOI_FALLBACK="false"
```

Confirmar Redis:

```powershell
Test-NetConnection localhost -Port 6379
```

## Run Local API and Worker

Terminal API:

```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH="$PWD"
uvicorn app.main:app --reload
```

Terminal worker:

```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH="$PWD"
celery -A app.workers.celery_app worker --loglevel=info --pool=solo
```

Abrir UI:

```text
http://127.0.0.1:8000/ui/
```

## Validation Scenario 1 - UI blocks job without real reference

1. Abrir `/ui/`.
2. Enviar ou selecionar imagem.
3. Nao selecionar referencia real.
4. Tentar criar job.

**Expected**:

- UI bloqueia ou orienta a selecionar referencia real.
- Nenhum job operacional e enfileirado sem referencia valida.

## Validation Scenario 2 - Upload contract

Usar UI ou endpoint `POST /api/v1/uploads/images`.

**Expected**:

- Arquivo valido retorna `asset_uri` em formato `upload://...`.
- Arquivo vazio retorna erro.
- Tipo nao suportado retorna `415`.

## Validation Scenario 3 - Reference source validation

Consultar:

```text
GET /api/v1/reference-sources
POST /api/v1/reference-sources/validate
```

**Expected**:

- Fontes conhecidas aparecem com provedor e disclaimer.
- Fonte externa sem termos aceitos e recusada quando aplicavel.
- Fonte real aceita pode ser usada em job.

## Validation Scenario 4 - MBTiles metadata

Colocar um arquivo `.mbtiles` em `mbtiles/` e consultar:

```text
GET /api/v1/tile-cache/mbtiles
GET /api/v1/tile-cache/mbtiles/{name}/metadata
```

**Expected**:

- Metadata inclui zooms, formato, bounds legados quando existirem.
- `operational_crs`, `operational_bounds_crs` e `bounds_epsg3857_crs` indicam
  EPSG:3857.

## Validation Scenario 5 - Probable location index

Com MBTiles real em `mbtiles/`:

```text
POST /api/v1/location-search/indexes/from-mbtiles
GET /api/v1/location-search/indexes
```

**Expected**:

- Indice retorna `index_id`, `patch_count`, `descriptor_dimension` e artefatos.
- Diretorio do indice contem metadados e descritores, nao apenas GPKG.

## Validation Scenario 6 - Georeferencing job

Pela UI ou API:

1. Usar `asset_uri` de upload.
2. Selecionar referencia real ou MBTiles.
3. Definir AOI.
4. Criar job.
5. Consultar status e logs.

```text
POST /api/v1/georeferencing/jobs
GET /api/v1/jobs/{job_id}
GET /api/v1/jobs/{job_id}/logs
GET /api/v1/jobs/{job_id}/artifacts
```

**Expected**:

- Status inicia como `queued`.
- Worker registra `running`.
- Resultado terminal e `succeeded`, `failed`, `canceled` ou `error`.
- Sucesso inclui artefatos reais e relatorio.
- Falha inclui motivo e nao cria COG placeholder.

## Validation Scenario 7 - Cancel job

1. Criar job que fique ativo tempo suficiente.
2. Enviar:

```text
POST /api/v1/jobs/{job_id}/cancel
```

**Expected**:

- Status vira `cancel_requested`.
- Worker termina em `canceled` quando atingir ponto seguro.
- Logs registram solicitacao de cancelamento.

## Validation Scenario 8 - Batch recovery

Com job de lote que tenha pelo menos um sucesso e uma falha:

```text
POST /api/v1/jobs/{job_id}/recover-failures
GET /api/v1/jobs/{recovery_job_id}/recovery-report
GET /api/v1/jobs/{recovery_job_id}/recovery-graph
```

**Expected**:

- Job derivado reprocessa somente imagens falhas.
- Relatorio original e preservado por checksum.
- Plano e grafo de recuperacao sao baixaveis.
- Sem sementes elegiveis, a recuperacao falha explicitamente.

## Validation Scenario 9 - AI availability

Sem instalar modelos reais:

```text
GET /api/v1/ai-matching/status
POST /api/v1/ai-matching/status
```

**Expected**:

- Resposta informa disponibilidade/indisponibilidade sem carregar inferencia.
- Caminhos de pesos e dependencias faltantes aparecem como informacao
  acionavel.

## Quality Gates

Executar antes de commit ou entrega:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts tests
node --check app/web/static/app.js
pytest --cov=app --cov-report=xml
```

Smokes operacionais de referencia:

```powershell
python scripts/smoke_sprint26_production_demo_hardening.py
python scripts/smoke_sprint27_ai_cache_and_presets.py
python scripts/smoke_sprint28_ui_tutorial_ai_status.py
python scripts/smoke_sprint29_readme_operational.py
python scripts/smoke_patch29_1_attempt_budget.py
python scripts/smoke_patch29_2_scale_ai_ui.py
python scripts/smoke_patch29_3_strategy_recovery.py
python scripts/smoke_sprint31_ui_layout_contract.py
```

Smokes IA sem modelos reais:

```powershell
python scripts/smoke_sprint23_lightglue_adapter.py --expect-unavailable
python scripts/smoke_sprint24_efficientloftr_adapter.py --expect-unavailable
python scripts/smoke_sprint25_matchanything_adapter.py --expect-unavailable
```

Smokes IA com modelos reais, somente quando pesos/dependencias estiverem
instalados:

```powershell
python scripts/smoke_sprint23_lightglue_adapter.py --run-real-lightglue
python scripts/smoke_sprint24_efficientloftr_adapter.py --run-real-efficientloftr --weights-path models/efficientloftr/eloftr_outdoor.ckpt
python scripts/smoke_sprint25_matchanything_adapter.py --run-real-matchanything
```

## Expected Artifact Locations

- Jobs: `workdir/jobs/`
- Uploads: `uploads/images/`
- Artefatos de jobs: `artifacts/{job_id}/`
- Indices visuais: `workdir/reference_indexes/`
- Busca provavel em lote: `workdir/reference_indexes/batch_jobs/`
- MBTiles: `mbtiles/`
- Modelos IA: `models/`

## Troubleshooting Pointers

- Redis indisponivel: iniciar servico local/WSL e repetir
  `Test-NetConnection`.
- LightGlue indisponivel: instalar extra `[ai]` e pre-cachear quando permitido.
- EfficientLoFTR indisponivel: conferir checkpoint local.
- MatchAnything indisponivel: conferir `model.safetensors` e dependencias.
- MBTiles com CRS confuso: usar metadata de bounds operacionais EPSG:3857.
- Job sem referencia real: selecionar MBTiles/fonte real e aceitar termos.
- Falha sem COG: comportamento esperado quando verificador forte rejeita.
