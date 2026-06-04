<!--
Sync Impact Report
Version change: N/A -> 1.0.0
Modified principles: none; first ratified constitution for this repository.
Added sections: Core Principles, Operational Constraints, Development Workflow, Governance.
Removed sections: none.
Templates requiring updates:
- .specify/templates/plan-template.md: not present locally; Spec Kit zip template used as reference.
- .specify/templates/spec-template.md: not present locally; Spec Kit zip template used as reference.
- .specify/templates/tasks-template.md: not present locally; Spec Kit zip template used as reference.
Follow-up TODOs: initialize full Spec Kit command/template scaffolding only if the team wants to run the CLI commands locally.
-->

# Georref Webservice Constitution

## Core Principles

### I. Especificacoes Sao a Fonte de Verdade

Toda mudanca de produto DEVE comecar por especificacao versionada antes de
alterar backend, worker, UI, scripts ou documentacao operacional. O codigo
DEVE servir a especificacao: requisitos, criterios de aceite, contratos,
modelo de dados, plano tecnico e tarefas precisam ficar rastreaveis entre si.
O README e os documentos em `docs/` continuam como historico e manual de
operacao, mas a evolucao futura DEVE ser conduzida por `specs/`.

### II. Referencia Real Antes de Demo

Resultados operacionais DEVEM usar referencia real, MBTiles local ou fonte
tileada validada. Artefatos sinteticos, fixtures, `mock://`, `fixture://`,
`reference_smoke` e `fake_ai` DEVEM permanecer restritos a testes, smoke ou
demo explicitamente habilitada. Em producao local, o sistema DEVE falhar de
forma transparente em vez de gerar COG, GeoJSON ou GPKG placeholder.

### III. Verificacao Geometrica Forte e Nao Negociavel

Nenhum georreferenciamento DEVE ser aceito como final sem aprovacao do
`StrongGeometricVerifier` ou criterio equivalente documentado. IA, matching
classico, busca provavel, AOI automatica e recuperacao de lote podem propor
candidatos, mas a decisao final DEVE depender de metricas geometricas
auditaveis: inliers, RMSE, p95, leave-one-out, distribuicao espacial,
condicionamento e plausibilidade da transformacao.

### IV. Contratos e Testes Primeiro

Novas capacidades DEVEM definir contrato de API, contrato de UI ou contrato de
artefato antes da implementacao. Mudancas em contrato DEVEM vir acompanhadas
por testes de unidade, integracao, smoke ou E2E proporcionais ao risco. A
barra minima antes de commit e: `ruff`, `mypy app`, `compileall`, `pytest` e
validacao JavaScript da UI quando `app/web/static/app.js` for tocado.

### V. Observabilidade e Artefatos Auditaveis

Jobs DEVEM produzir eventos estruturados, status terminal claro, relatorios
JSON e artefatos com metadados suficientes para auditoria. Falhas DEVEM expor
motivos acionaveis e tentativas relevantes sem confundir diagnostico com
aceite. Pacotes de download DEVEM conter apenas artefatos reais existentes, com
manifesto, relatorio e rastreabilidade por imagem quando houver lote.

### VI. Seguranca, Limites e Licencas

Uploads, fontes externas, downloads de tiles, modelos IA e limpeza de runtime
DEVEM respeitar limites configuraveis, nomes seguros, termos aceitos e
retencao definida. Fontes Google, Bing, WMS, WMTS, XYZ e MBTiles DEVEM deixar
claro o provedor, termos, CRS operacional e area de uso. Downloads implicitos
de modelos ou tiles em jobs operacionais DEVEM ser explicitamente autorizados.

### VII. Simplicidade Operacional e Evolucao Incremental

A arquitetura DEVE permanecer simples: aplicacao web local, backend API,
worker assicrono, armazenamento local/Postgres opcional e diretorios
operacionais previsiveis. Novas camadas, servicos ou abstracoes so DEVEM ser
adicionadas quando removerem complexidade real, isolarem risco comprovado ou
seguirem padrao ja existente no repositorio.

### VIII. IA Como Diagnostico Controlado

LightGlue, EfficientLoFTR e MatchAnything DEVEM ser opcionais, configuraveis e
subordinados ao verificador forte. IA solicitada pelo usuario DEVE aparecer no
relatorio como executada, indisponivel ou falha real; ela nao DEVE ser
silenciosamente ignorada. MatchAnything permanece experimental e sem aceite
automatico por padrao.

### IX. UI Operacional, Clara e Escaneavel

A UI em `/ui/` DEVE priorizar execucao real: referencia final, AOI, escala,
status, artefatos, busca provavel e IA precisam ser visiveis sem texto interno
de desenvolvimento. Estados bloqueados, jobs em andamento, cancelamento,
indisponibilidade IA e ausencia de referencia real DEVEM ser comunicados de
forma acionavel.

## Operational Constraints

- Linguagem principal: Python 3.11 ou 3.12.
- Interface HTTP: web service local com UI estatica servida pela aplicacao.
- Fila: Celery com Redis para jobs assicronos; modo eager apenas para teste.
- Dados espaciais: GeoTIFF/COG, GeoJSON, GPKG, MBTiles e bounds em CRS
  explicito. MBTiles raster DEVE ser tratado operacionalmente como EPSG:3857.
- Armazenamento: `workdir/`, `uploads/`, `artifacts/`, `mbtiles/`, `models/`
  e `backups/` por padrao; repositorio de jobs JSON local ou Postgres quando
  configurado.
- IA: dependencias e pesos sao opcionais; jobs reais DEVEM ter fallback
  controlado quando modelos nao estiverem disponiveis.
- Operacao local atual nao define autenticacao multiusuario; qualquer evolucao
  SaaS DEVE ter especificacao propria para identidade, permissoes, privacidade
  e retencao.

## Development Workflow

1. Criar ou atualizar `spec.md` com historias independentes, requisitos
   testaveis, entidades e criterios mensuraveis.
2. Criar ou atualizar `plan.md`, `research.md`, `data-model.md`,
   `contracts/`, `quickstart.md` e `tasks.md`.
3. Confirmar o Constitution Check antes de implementar.
4. Implementar por historias de usuario, mantendo cada incremento
   demonstravel e testavel de forma independente.
5. Atualizar README/docs historicos apenas depois que a especificacao e os
   contratos estiverem coerentes.
6. Executar a barra minima de qualidade e smokes especificos da area tocada.

## Governance

Esta constituicao prevalece sobre decisoes informais, prompts antigos e
documentacao historica quando houver conflito. Alteracoes devem registrar:
motivo, impacto em specs existentes, migracao necessaria e bump semantico.

- MAJOR: remove ou redefine principio central.
- MINOR: adiciona principio, secao obrigatoria ou gate de qualidade.
- PATCH: esclarece texto sem mudar comportamento esperado.

Toda PR ou entrega local que altere comportamento operacional DEVE declarar
qual especificacao atende e quais testes validam a mudanca. Excecoes devem ser
documentadas em `plan.md` na tabela de complexidade.

**Version**: 1.0.0 | **Ratified**: 2026-06-03 | **Last Amended**: 2026-06-03
