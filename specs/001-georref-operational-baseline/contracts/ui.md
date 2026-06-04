# UI Contract: Georref Operational Baseline

**Feature**: `001-georref-operational-baseline`
**Date**: 2026-06-03

## Entry Point

- URL local: `/ui/`
- Root `/` redireciona para `/ui/`.
- A UI deve funcionar com navegador moderno e API no mesmo host.

## Primary Layout

A tela principal deve organizar a operacao em tres areas:

- Fluxo do job final: uploads, referencia final, configuracao, criar/cancelar.
- Mapa/AOI: cobertura, desenho, escala e CRS operacional.
- Status/artefatos: job atual, logs relevantes, downloads, relatorios.

A busca provavel deve ser agrupada em etapas:

1. Selecionar/criar MBTiles ou fonte real.
2. Criar/reutilizar indice visual.
3. Rodar busca para imagem principal.
4. Rodar busca de lote, consenso e outliers.
5. Gerar e aplicar AOIs por imagem/cluster.

IA deve ficar em painel proprio com verificacao de disponibilidade,
configuracao e mensagens acionaveis.

## Required UI States

### No Real Reference Selected

**Trigger**: usuario tenta criar job sem MBTiles/fonte real validada.

**UI behavior**:

- Botao de criacao fica bloqueado ou a acao retorna mensagem clara.
- Mensagem: selecionar referencia real antes de criar job.
- Controles demo/mock nao aparecem como caminho operacional comum.

### Reference Selected

**Trigger**: usuario seleciona MBTiles local, Google/Bing/XYZ/WMS/WMTS ou fonte
customizada valida.

**UI behavior**:

- Mostrar provedor, tipo, termos, CRS operacional e cobertura.
- Para MBTiles, mostrar cobertura operacional EPSG:3857.
- Separar zoom final de referencia do zoom usado para busca/cache.

### AOI Editing

**Trigger**: job nao esta em estado ativo.

**UI behavior**:

- Usuario pode desenhar/ajustar AOI.
- UI deve manter CRS/bounds consistentes e mostrar area quando disponivel.

### Job Running

**Trigger**: job em `queued`, `running` ou `cancel_requested`.

**UI behavior**:

- Mostrar status e progresso textual.
- Bloquear pan/zoom/edicao de AOI quando necessario para evitar incoerencia
  operacional.
- Mostrar botao de cancelamento quando aplicavel.
- Manter polling ate estado terminal.

### Job Terminal

**Trigger**: `succeeded`, `failed`, `canceled` ou `error`.

**UI behavior**:

- Liberar mapa/AOI.
- Mostrar artefatos baixaveis quando existirem.
- Mostrar erro/motivo de falha quando nao houver sucesso.
- Nao sugerir sucesso quando somente diagnosticos foram gerados.

### AI Availability

**Trigger**: usuario clica em verificar IA ou altera configuracao IA.

**UI behavior**:

- Mostrar status por matcher.
- Mostrar dependencias/pesos faltantes e caminhos esperados.
- Indicar quando LightGlue pode baixar/cachear pesos apenas com autorizacao.
- Indicar que MatchAnything e experimental e sem aceite automatico por padrao.

### Probable Location Search

**Trigger**: usuario cria indice ou roda busca.

**UI behavior**:

- Mostrar indice selecionado, patch count, tipo e artefatos.
- Mostrar candidatos/footprints no mapa.
- Mostrar clusters de consenso e outliers.
- Permitir download de artefatos do indice e da busca.

### Auto AOI Preview

**Trigger**: usuario solicita previa de AOI automatica.

**UI behavior**:

- Mostrar politica usada, bounds selecionados, motivo e warnings.
- Distinguir AOI sugerida de AOI aplicada.
- Permitir exportar GeoJSON/GPKG quando solicitado.

## Required Controls

- Upload de imagens.
- Seletor de referencia final.
- Aceite de termos de fonte externa.
- Campo/controle de AOI.
- Modo operacional: `fast`, `balanced`, `strict` ou equivalente atual.
- Zoom final da referencia.
- Configuracao de busca/cache nacional separada do job final.
- Criar job, cancelar job, baixar artefatos.
- Criar indice visual, listar indices, rodar busca, baixar artefatos.
- Verificar IA, selecionar politica IA, selecionar matchers.
- Limpeza de runtime para uploads/artefatos, sem apagar MBTiles por padrao.

## UX Guardrails

- Nao usar textos internos de desenvolvimento como instrucao principal.
- Nao apresentar `reference_smoke`, `mock://`, `fixture://` ou `fake_ai` como
  opcoes operacionais normais.
- Nao apresentar bounds lon/lat legado de MBTiles como area operacional.
- Nao misturar zoom de busca nacional com zoom final da referencia.
- Nao ocultar IA solicitada; mostrar tentativa, indisponibilidade ou erro real.
- Nao esconder falha sem matches; explicar motivo e proxima acao.

## Accessibility and Responsiveness

- Controles devem ter labels acionaveis e estados de foco.
- Mensagens de erro devem aparecer proximas da acao que falhou.
- Layout deve suportar operacao em desktop e telas menores sem sobreposicao de
  texto, botoes ou mapa.
- Contraste visual deve permitir leitura de status e artefatos.

## UI Validation Scenarios

1. Abrir `/ui/` sem referencia real e confirmar que job nao e criado.
2. Selecionar MBTiles local e confirmar CRS operacional EPSG:3857.
3. Desenhar AOI, criar job e confirmar polling de status.
4. Cancelar job em andamento e confirmar transicao visual.
5. Rodar verificacao IA sem modelos e confirmar mensagens de indisponibilidade.
6. Criar indice MBTiles e confirmar exibir/baixar footprints.
7. Rodar busca de lote e confirmar candidatos, clusters, outliers e downloads.
8. Solicitar previa de AOIs e confirmar decisoes auditaveis.
