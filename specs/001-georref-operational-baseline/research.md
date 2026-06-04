# Research: Georref Operational Baseline

**Feature**: `001-georref-operational-baseline`
**Date**: 2026-06-03

## Decision 1 - Usar Spec Kit como estrutura, nao como dependencia obrigatoria

**Decision**: Criar os artefatos SDD em `.specify/memory/constitution.md` e
`specs/001-georref-operational-baseline/`, seguindo os templates de
`constitution`, `spec`, `plan`, `research`, `data-model`, `contracts`,
`quickstart`, `tasks` e `checklists`.

**Rationale**: O zip anexo contem os templates e o fluxo SDD. O repositorio
ainda nao tinha `.specify/` nem `specs/`, entao o caminho mais seguro e
introduzir os Markdown essenciais sem instalar ferramentas novas.

**Alternatives considered**:

- Instalar o Spec Kit CLI: rejeitado porque o pedido era devolver MDs
  preenchidos, nao alterar toolchain.
- Apenas atualizar README/docs: rejeitado porque nao cria a fonte de verdade
  exigida por SDD.

## Decision 2 - Baseline unico em vez de varias specs por sprint historico

**Decision**: Criar uma feature baseline unica: `001-georref-operational-baseline`.

**Rationale**: O projeto ja passou por muitos sprints. Converter cada sprint em
spec separada geraria repeticao e contradiria o objetivo de consolidar o
estado atual.

**Alternatives considered**:

- Uma spec por sprint: rejeitada por alto ruido e baixa utilidade para
  evolucao futura.
- Uma spec so para UI: rejeitada porque o pedido cobre backend, frontend e
  documentacao completa.

## Decision 3 - Operacao real local como escopo primario

**Decision**: O baseline descreve operacao local do web service, com UI,
backend, worker, Redis, MBTiles, artefatos e modelos opcionais.

**Rationale**: O README atual afirma que a operacao prioriza uso local via UI.
Planos SaaS existem como horizonte, mas autenticacao, multi-tenant e billing
nao fazem parte do comportamento operacional atual.

**Alternatives considered**:

- Especificar SaaS completo agora: rejeitado por introduzir requisitos sem
  implementacao consolidada.
- Especificar apenas biblioteca local: rejeitado porque a UI/API/worker ja sao
  parte do produto.

## Decision 4 - Verificador geometrico forte como gate final

**Decision**: Manter o `StrongGeometricVerifier` como criterio final de aceite.

**Rationale**: Fotografias historicas da decada de 1960 tem ruido, mudancas de
paisagem e ambiguidades. O custo de falso positivo e maior que o custo de
falha transparente. O historico de sprints reforca o bloqueio de COG sintetico.

**Alternatives considered**:

- Aceitar por score visual ou IA: rejeitado por risco de falsos positivos.
- Aceite manual sem metrica: rejeitado por falta de auditabilidade.

## Decision 5 - IA opcional e diagnostica por padrao

**Decision**: LightGlue, EfficientLoFTR e MatchAnything permanecem opcionais,
com politicas `diagnostic_only`, `failed_candidates_only`, `cascade` ou
equivalentes, sempre subordinadas ao verificador forte.

**Rationale**: Os docs dos sprints 22-25 e patch 29.3 descrevem IA como apoio
diagnostico/controlado. A UI deve mostrar indisponibilidade e erros reais em
vez de esconder a solicitacao.

**Alternatives considered**:

- IA sempre ligada: rejeitada por custo, pesos opcionais e risco operacional.
- Remover IA do baseline: rejeitado porque ja ha contratos e UI para status e
  configuracao.

## Decision 6 - MBTiles operacional em EPSG:3857

**Decision**: Tratar MBTiles raster como Web Mercator/EPSG:3857 para cobertura
operacional, mesmo quando metadata legado traz bounds lon/lat.

**Rationale**: O README e patches recentes destacam separacao entre metadata
lon/lat e bounds operacionais. Isso evita confusao no mapa, AOI e referencia
final.

**Alternatives considered**:

- Expor apenas bounds lon/lat: rejeitado porque induz erro de interpretacao.
- Converter tudo para EPSG:4326 no job: rejeitado porque tiles raster operam em
  Web Mercator.

## Decision 7 - Busca provavel como fluxo independente e reutilizavel

**Decision**: A busca provavel usa indice visual persistido e pode gerar
candidatos, clusters, outliers e AOIs automaticas antes do job final.

**Rationale**: Muitas imagens chegam sem posicao inicial. O indice visual
reduz area de busca e deixa a estrategia auditavel.

**Alternatives considered**:

- Tentar georreferenciamento direto nacional: rejeitado por custo e excesso de
  tentativas.
- Salvar apenas footprints GPKG: rejeitado porque a busca precisa tambem de
  descritores e `reference_index.json`.

## Decision 8 - Persistencia local simples com opcao Postgres

**Decision**: Manter repositorio JSON local como padrao e Postgres como opcao
configuravel.

**Rationale**: Operacao local precisa setup rapido; o pyproject ja traz
`psycopg` e as configuracoes indicam caminho para evolucao persistente.

**Alternatives considered**:

- So JSON: rejeitado por limitar crescimento futuro.
- So Postgres: rejeitado por aumentar atrito no uso local.

## Decision 9 - Contratos Markdown para baseline

**Decision**: Documentar contratos em Markdown nesta fase.

**Rationale**: Os endpoints ja existem em FastAPI e OpenAPI pode ser gerado em
runtime. Para SDD, os contratos Markdown sao suficientes para rastrear
interfaces e criterios sem congelar schemas de baixo nivel demais.

**Alternatives considered**:

- Gerar OpenAPI completo estatico: adiado; pode ser adicionado depois por
  script, mas nao e necessario para a consolidacao pedida.

## Decision 10 - Quality gates minimos

**Decision**: Registrar a barra minima: `ruff`, `mypy app`, `compileall`,
`pytest`, `node --check` da UI e smokes especificos.

**Rationale**: Esses comandos aparecem no README e CI e cobrem lint, tipos,
importabilidade, testes e sintaxe JS.

**Alternatives considered**:

- Apenas pytest: rejeitado por nao cobrir tipos, lint e UI.
- Full real AI em todo commit: rejeitado porque depende de modelos/pesos
  opcionais e pode ser caro.
