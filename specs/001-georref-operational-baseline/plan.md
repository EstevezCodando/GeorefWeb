# Implementation Plan: Georref Operational Baseline

**Branch**: `001-georref-operational-baseline` | **Date**: 2026-06-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-georref-operational-baseline/spec.md`

## Summary

Consolidar o projeto Georref como baseline SDD: web service local para
georreferenciar fotografias aereas historicas com referencia real, busca
provavel, validacao geometrica forte, IA opcional diagnostica, controle de
jobs e UI operacional. O plano documenta a implementacao existente e define o
contrato que futuras evolucoes devem seguir.

## Technical Context

**Language/Version**: Python 3.11 ou 3.12; JavaScript estatico para UI.

**Primary Dependencies**: FastAPI, Uvicorn, Pydantic v2, pydantic-settings,
Celery, Redis, Shapely, PyProj, NumPy, OpenCV contrib headless, Rasterio,
Fiona, Psycopg opcional, Torch/Transformers/LightGlue/EfficientLoFTR/
MatchAnything opcionais.

**Storage**: Arquivos locais em `workdir/`, `uploads/`, `artifacts/`,
`mbtiles/`, `models/`, `backups/`; jobs em JSON local por padrao ou Postgres
quando configurado; MBTiles SQLite; artefatos GeoTIFF/COG, GeoJSON, GPKG, JSON
e ZIP.

**Testing**: `ruff`, `mypy app`, `compileall`, `pytest`, `pytest-cov`, smokes
em `scripts/`, Playwright para UI E2E e `node --check app/web/static/app.js`.

**Target Platform**: Operacao local Windows/PowerShell e Linux/Docker; API HTTP
em `127.0.0.1:8000` ou host configurado.

**Project Type**: Web service geoespacial com backend API, worker assicrono e
frontend estatico servido em `/ui/`.

**Performance Goals**:

- Modo `balanced` deve iniciar barato e escalar por evidencia.
- Configuracao operacional documentada: ate 90s por imagem, 60s por retry,
  40 tentativas por imagem no budget economico, com limites explicitos para
  candidatos, mosaicos, preprocessamento e IA.
- Status IA deve responder sem carregar modelos pesados.
- Cache MBTiles deve respeitar limites de tiles, MB, taxa e cancelamento.

**Constraints**:

- Nenhum artefato sintetico em operacao normal.
- Aceite final sempre subordinado ao `StrongGeometricVerifier`.
- MBTiles raster tratado como EPSG:3857 na area operacional.
- Fontes externas exigem termos aceitos e provedor explicito.
- IA opcional nao pode aceitar resultado sozinha.
- Operacao local nao inclui autenticacao multiusuario.

**Scale/Scope**:

- Foco em lotes locais de aerofotos historicas e referencias tileadas/MBTiles.
- Escopo atual cobre uma instancia local de operador tecnico.
- Saas multiusuario, orquestracao em nuvem e RBAC ficam para specs futuras.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Especificacoes Sao a Fonte de Verdade**: PASS. Esta pasta `specs/`
  passa a ser o baseline vivo para evolucoes futuras.
- **II. Referencia Real Antes de Demo**: PASS. Spec, contratos e quickstart
  preservam demo apenas para teste/smoke.
- **III. Verificacao Geometrica Forte**: PASS. Aceite final depende do
  verificador forte em requisitos, contratos e tarefas.
- **IV. Contratos e Testes Primeiro**: PASS. `contracts/`, `quickstart.md` e
  `tasks.md` definem verificacoes antes de mudancas de codigo.
- **V. Observabilidade e Artefatos Auditaveis**: PASS. Jobs, eventos,
  relatorios e manifestos sao entidades centrais.
- **VI. Seguranca, Limites e Licencas**: PASS. Uploads, termos, limites,
  limpeza e fontes externas aparecem como requisitos.
- **VII. Simplicidade Operacional**: PASS. Mantida arquitetura existente:
  API, worker, UI estatica, armazenamento local/Postgres opcional.
- **VIII. IA Como Diagnostico Controlado**: PASS. IA permanece opcional,
  auditavel e subordinada ao verificador forte.
- **IX. UI Operacional**: PASS. Contrato UI cobre referencia real, CRS,
  bloqueios, IA e artefatos.

## Project Structure

### Documentation (this feature)

```text
specs/001-georref-operational-baseline/
|-- spec.md
|-- plan.md
|-- research.md
|-- data-model.md
|-- quickstart.md
|-- contracts/
|   |-- api.md
|   |-- artifacts-and-worker.md
|   `-- ui.md
|-- checklists/
|   |-- implementation-readiness.md
|   `-- requirements.md
`-- tasks.md
```

### Source Code (repository root)

```text
app/
|-- api/                 # Rotas FastAPI e schemas HTTP
|-- application/         # Casos de uso e orquestracao
|-- core/                # CV, geoespacial, busca, IA, artefatos, seguranca
|-- domain/              # Entidades independentes de framework
|-- infra/               # Persistencia de jobs, artifacts e workdir
|-- web/static/          # UI operacional local
`-- workers/             # Celery app e processamento assicrono

scripts/                 # Smokes e utilitarios operacionais
tests/
|-- unit/
|-- integration/
|-- e2e/
`-- fixtures/

docs/                    # Historico incremental de sprints e patches
```

**Structure Decision**: Usar a estrutura real do repositorio. O backend e uma
aplicacao Python modular sob `app/`, o frontend e estatico em
`app/web/static/`, e a documentacao SDD vive em `specs/`.

## Phase 0: Research Output

Registrado em [research.md](research.md). A pesquisa resolveu as decisoes de
baseline com base no README, docs de sprint/patch, contratos existentes e
templates do Spec Kit.

## Phase 1: Design & Contracts Output

- Modelo de dados: [data-model.md](data-model.md)
- Contrato API: [contracts/api.md](contracts/api.md)
- Contrato UI: [contracts/ui.md](contracts/ui.md)
- Contrato worker/artefatos: [contracts/artifacts-and-worker.md](contracts/artifacts-and-worker.md)
- Validacao operacional: [quickstart.md](quickstart.md)

## Post-Design Constitution Check

PASS. O design manteve as mesmas restricoes do gate inicial. Nao ha
clarificacoes pendentes nem placeholders do template.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|--------------------------------------|
| Multiple AI matcher adapters | Fotos historicas variam muito; LightGlue, EfficientLoFTR e MatchAnything cobrem diagnosticos diferentes | Um unico matcher perderia rastreabilidade de indisponibilidade, pesos e estrategias ja documentadas |
| JSON local and Postgres job repository | Operacao local precisa simplicidade; evolucao SaaS precisa backend persistente opcional | Forcar Postgres no baseline local aumentaria atrito sem valor imediato |
| Separate probable-location flow | Muitas imagens nao tem localizacao inicial confiavel | Tentar georreferenciamento direto em area nacional seria caro e opaco |
