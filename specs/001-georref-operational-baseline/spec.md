# Feature Specification: Georref Operational Baseline

**Feature Branch**: `001-georref-operational-baseline`
**Created**: 2026-06-03
**Status**: Baseline from existing implementation
**Input**: Project README, sprint history in `docs/`, and Spec Kit SDD templates.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Georreferenciar imagens historicas com referencia real (Priority: P1)

Como operador tecnico, quero enviar uma ou mais fotografias aereas historicas,
definir uma AOI e selecionar uma referencia real para obter artefatos
georreferenciados somente quando a geometria for confiavel.

**Why this priority**: Este e o valor central do produto. Sem este fluxo, busca,
IA, recuperacao e UI sao apenas suporte.

**Independent Test**: Enviar uma imagem valida, selecionar uma referencia real,
desenhar AOI, criar job, acompanhar status e confirmar que o resultado final e
`succeeded` com artefatos reais ou `failed` com relatorio claro e sem artefato
sintetico.

**Acceptance Scenarios**:

1. **Given** uma imagem historica valida e uma referencia real aceita,
   **When** o operador cria um job com AOI explicita,
   **Then** o sistema processa candidatos, aplica verificacao geometrica forte
   e libera COG/GeoJSON/GPKG apenas se a verificacao aprovar.
2. **Given** uma imagem sem matches suficientes,
   **When** o job termina,
   **Then** o sistema retorna falha operacional com `job_report.json`,
   diagnosticos por tentativa quando disponiveis e nenhum COG placeholder.
3. **Given** um lote com varias imagens,
   **When** o processamento ocorre,
   **Then** cada imagem possui resultado individual, tempo, tentativa aceita ou
   motivo de falha.

---

### User Story 2 - Encontrar localizacao provavel antes do georreferenciamento (Priority: P1)

Como operador, quero criar ou reutilizar um indice visual a partir de MBTiles
local ou fonte tileada real para encontrar candidatos, clusters de consenso e
outliers de imagens nao georreferenciadas.

**Why this priority**: Aerofotos antigas frequentemente chegam sem localizacao
confiavel. A busca provavel reduz a area de tentativa e torna o
georreferenciamento viavel.

**Independent Test**: Criar indice a partir de MBTiles local, rodar busca para
uma imagem ou lote, baixar artefatos de footprints/candidatos e verificar
candidatos ordenados com bounds e scores.

**Acceptance Scenarios**:

1. **Given** um MBTiles local valido,
   **When** o operador cria um indice visual,
   **Then** o sistema registra `reference_index.json`, descritores e footprint
   GPKG reutilizaveis.
2. **Given** um lote de imagens e um indice existente,
   **When** a busca provavel roda,
   **Then** o sistema retorna candidatos por imagem, clusters de consenso,
   outliers e artefatos baixaveis.
3. **Given** uma busca com consenso suficiente,
   **When** o operador solicita previa de AOIs automaticas,
   **Then** o sistema apresenta decisoes auditaveis e exporta GeoJSON/GPKG
   quando solicitado.

---

### User Story 3 - Acompanhar, cancelar e recuperar jobs de lote (Priority: P2)

Como operador, quero acompanhar jobs assicronos, cancelar execucoes longas e
criar uma recuperacao real para imagens falhadas usando sucessos do proprio
lote.

**Why this priority**: Jobs geoespaciais podem ser caros e demorados; o operador
precisa de controle operacional e continuidade sem falsificar resultados.

**Independent Test**: Criar um job de lote, observar eventos, solicitar
cancelamento, confirmar estado terminal e, em um lote com sucessos e falhas,
criar job de recuperacao com plano e grafo de recuperacao.

**Acceptance Scenarios**:

1. **Given** um job em `queued` ou `running`,
   **When** o operador solicita cancelamento,
   **Then** o sistema muda para `cancel_requested` e depois para estado terminal
   seguro quando o worker alcanca um ponto cooperativo.
2. **Given** um lote com pelo menos uma imagem aprovada e uma falha,
   **When** o operador cria recuperacao,
   **Then** o sistema cria um job real derivado apenas para imagens falhas,
   preserva relatorio original e registra sementes usadas.
3. **Given** um lote sem sementes elegiveis,
   **When** a recuperacao e solicitada,
   **Then** o sistema retorna falha explicita com relatorio, sem simular
   georreferenciamento.

---

### User Story 4 - Usar IA como diagnostico controlado (Priority: P2)

Como operador avancado, quero verificar a disponibilidade de LightGlue,
EfficientLoFTR e MatchAnything e, quando ativados, usa-los como diagnostico ou
fallback controlado sem substituir a verificacao geometrica forte.

**Why this priority**: IA pode recuperar near-misses ou explicar falhas, mas
nao pode aumentar falsos positivos em georreferenciamento historico.

**Independent Test**: Consultar status IA, criar job com politica diagnostica,
confirmar tentativas IA, indisponibilidades ou erros reais no relatorio e
confirmar que aceite final ainda exige verificador forte.

**Acceptance Scenarios**:

1. **Given** IA desativada,
   **When** o operador verifica status,
   **Then** o sistema informa disponibilidade sem carregar modelos pesados.
2. **Given** IA explicitamente ativada,
   **When** um job roda,
   **Then** o relatorio mostra tentativa, indisponibilidade ou erro real por
   matcher solicitado.
3. **Given** MatchAnything ativado,
   **When** o matcher retorna correspondencias,
   **Then** o resultado permanece experimental e sem aceite automatico por
   padrao.

---

### User Story 5 - Operar tudo pela UI local com guardrails de producao (Priority: P3)

Como usuario tecnico, quero uma UI local que organize job final, mapa/AOI,
busca provavel, IA, status e artefatos sem expor controles de desenvolvimento
como caminho operacional comum.

**Why this priority**: A API e o worker podem funcionar, mas a adocao depende
de uma UI clara para operacao repetida e auditoria visual.

**Independent Test**: Abrir `/ui/`, selecionar referencia real ou MBTiles,
desenhar AOI, rodar job, visualizar escala/CRS/status/artefatos e confirmar que
sem referencia real a UI bloqueia ou orienta o usuario.

**Acceptance Scenarios**:

1. **Given** nenhuma referencia real selecionada,
   **When** o usuario tenta criar job,
   **Then** a UI orienta a selecionar uma referencia real.
2. **Given** job em andamento,
   **When** o mapa esta bloqueado,
   **Then** pan/zoom/edicao de AOI ficam controlados ate estado terminal.
3. **Given** MBTiles local selecionado,
   **When** a UI mostra cobertura,
   **Then** o CRS operacional e apresentado como EPSG:3857 e o zoom final da
   referencia fica separado do zoom de busca nacional.

### Edge Cases

- Upload vazio, maior que o limite ou com tipo de arquivo nao suportado.
- Referencia sem termos aceitos, `url_template` ausente ou fonte demo em modo
  producao.
- AOI ausente, invalida, fora da cobertura operacional ou estreita demais.
- MBTiles com metadata lon/lat legado, tiles ausentes ou cobertura sem
  intersecao com a AOI.
- Indice visual incompleto: existe GPKG de footprints, mas faltam descritores
  ou `reference_index.json`.
- Falhas duras como `too_few_matches`, `no_descriptors`,
  `no_candidate_patches` e `low_visual_score`.
- Cancelamento solicitado entre candidatos, preprocessamentos, fallbacks,
  imagens do lote ou download/cache de tiles.
- IA solicitada sem dependencias, sem pesos locais, com timeout ou erro de
  runtime.
- Recuperacao solicitada para job simples, lote sem falhas ou lote sem imagens
  aprovadas.
- Download de pacote ZIP quando nao ha artefatos reais disponiveis.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema DEVE aceitar upload de JPG, PNG, TIFF e GeoTIFF dentro
  do limite configurado.
- **FR-002**: O sistema DEVE produzir um `asset_uri` serializavel para cada
  upload aceito.
- **FR-003**: O sistema DEVE exigir referencia real, MBTiles local ou fonte
  tileada validada para jobs operacionais.
- **FR-004**: O sistema DEVE bloquear fontes demo, mock ou fixture em operacao
  normal, salvo autorizacao explicita de teste.
- **FR-005**: O sistema DEVE aceitar AOI explicita e registrar CRS, geometria,
  bbox operacional e area quando possivel.
- **FR-006**: O sistema DEVE criar jobs assicronos com idempotencia opcional.
- **FR-007**: O sistema DEVE expor status, logs e artefatos por job.
- **FR-008**: O sistema DEVE suportar cancelamento cooperativo de jobs de
  georreferenciamento.
- **FR-009**: O sistema DEVE aplicar matching classico antes de IA por padrao.
- **FR-010**: O sistema DEVE aplicar verificacao geometrica forte antes de
  aceitar qualquer saida georreferenciada.
- **FR-011**: O sistema DEVE gerar COG, GeoJSON, GPKG, manifesto, item
  STAC-like e relatorio quando um resultado real for aprovado.
- **FR-012**: O sistema DEVE gerar relatorio de falha sem artefato sintetico
  quando nao houver aprovacao geometrica.
- **FR-013**: O sistema DEVE processar lotes com resultado por imagem.
- **FR-014**: O sistema DEVE permitir retry limitado e escalonamento por
  evidencia de near-miss.
- **FR-015**: O sistema DEVE criar indice visual real a partir de fonte
  tileada ou MBTiles local.
- **FR-016**: O sistema DEVE persistir artefatos do indice visual necessarios
  para reuso: metadados, descritores e footprints.
- **FR-017**: O sistema DEVE executar busca provavel para imagem unica e lote.
- **FR-018**: O sistema DEVE retornar candidatos ordenados, clusters de
  consenso e outliers quando aplicavel.
- **FR-019**: O sistema DEVE gerar previa de AOIs automaticas auditaveis para
  resultados de busca em lote.
- **FR-020**: O sistema DEVE exportar AOIs automaticas em GeoJSON/GPKG quando
  solicitado.
- **FR-021**: O sistema DEVE criar job real de recuperacao de lote apenas
  quando houver falhas e sementes aprovadas.
- **FR-022**: O sistema DEVE preservar o relatorio original e registrar plano e
  grafo de recuperacao.
- **FR-023**: O sistema DEVE verificar disponibilidade IA sem carregar modelos
  pesados.
- **FR-024**: O sistema DEVE registrar IA solicitada como executada,
  indisponivel, erro real ou timeout.
- **FR-025**: O sistema DEVE impedir aceite automatico por IA quando o
  verificador forte nao aprovar.
- **FR-026**: O sistema DEVE expor catalogo de fontes de referencia e validacao
  de termos.
- **FR-027**: O sistema DEVE criar, retomar, cancelar e listar cache MBTiles
  persistente.
- **FR-028**: O sistema DEVE tratar MBTiles raster como EPSG:3857 para a area
  operacional.
- **FR-029**: O sistema DEVE expor grade MI 100k quando o arquivo local estiver
  disponivel.
- **FR-030**: O sistema DEVE oferecer limpeza de runtime preservando MBTiles,
  jobs e indices por padrao.
- **FR-031**: A UI DEVE bloquear criacao de job sem referencia real.
- **FR-032**: A UI DEVE separar zoom de busca nacional e zoom final da
  referencia.
- **FR-033**: A UI DEVE mostrar status, artefatos, IA, CRS e mensagens
  acionaveis.
- **FR-034**: A documentacao operacional DEVE incluir comandos de instalacao,
  execucao, smokes e troubleshooting.
- **FR-035**: Toda evolucao futura DEVE atualizar a especificacao antes de
  alterar comportamento.

### Key Entities *(include if feature involves data)*

- **ImageAsset**: Imagem enviada ou referenciada por `asset_uri`, com nome,
  tipo, tamanho e local de armazenamento.
- **ReferenceSource**: Fonte de referencia real, MBTiles ou fonte externa, com
  provedor, tipo, URL/template, termos aceitos, CRS e cobertura.
- **AOI**: Geometria e/ou bbox de area de interesse, com CRS original e bbox
  operacional.
- **GeoreferencingJob**: Unidade assicrona de processamento, com imagens,
  referencia, AOI, configuracao, status, eventos, resultado e artefatos.
- **Artifact**: Arquivo produzido por job ou busca, com nome, URI, tipo,
  tamanho e data.
- **ReferenceIndex**: Indice visual reutilizavel criado a partir de fonte
  real ou MBTiles, com patches, descritores e footprints.
- **SearchCandidate**: Candidato de localizacao provavel com patch, score,
  bounds, rank e metadados.
- **ConsensusCluster**: Agrupamento espacial de candidatos que indica consenso
  entre imagens do lote.
- **AutoAoiDecision**: Decisao auditavel de AOI automatica por imagem/cluster,
  com politica, bounds, score e motivo.
- **AIAttempt**: Tentativa IA associada a matcher, par imagem-referencia,
  status, tempo, erro e correspondencias.
- **RecoveryJob**: Job derivado que reprocessa imagens falhas usando sementes
  aprovadas do lote original.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% dos resultados finais aceitos possuem aprovacao geometrica
  forte registrada no relatorio.
- **SC-002**: 100% dos jobs sem aprovacao geometrica terminam sem COG
  placeholder e com motivo de falha acionavel.
- **SC-003**: Um operador consegue criar um job direto a partir da UI em menos
  de 5 minutos depois de ter imagem, AOI e referencia disponiveis.
- **SC-004**: Jobs de lote registram resultado individual para 100% das imagens
  processadas.
- **SC-005**: Cancelamentos solicitados aparecem no status do job em ate 5
  segundos em operacao local normal.
- **SC-006**: Indices visuais reutilizaveis contem metadados, descritores e
  footprints suficientes para nova busca sem recriacao.
- **SC-007**: Buscas em lote retornam candidatos por imagem e identificam
  clusters/outliers sempre que ha suporte espacial suficiente.
- **SC-008**: Consultas de status IA retornam disponibilidade e caminhos
  esperados sem inicializar inferencia pesada.
- **SC-009**: A UI impede ou orienta 100% das tentativas de job sem referencia
  real em modo operacional.
- **SC-010**: A barra minima de qualidade local passa antes de entrega:
  `ruff`, `mypy app`, `compileall`, `pytest` e `node --check` quando aplicavel.

## Assumptions

- O baseline descreve a operacao local atual, nao um SaaS multiusuario
  completo.
- Autenticacao, faturamento, multi-tenant e privacidade avancada ficam fora
  deste baseline e exigem especificacao propria.
- Redis esta disponivel para worker Celery em operacao normal; modo eager e
  reservado para teste local.
- O operador possui direito de uso das imagens e aceita os termos das fontes
  externas configuradas.
- Modelos IA e checkpoints sao opcionais e podem estar ausentes sem impedir o
  fluxo classico.
- A decada de 1960 implica fotos com distorcao, ruido, baixa nitidez e
  mudancas urbanas; por isso falsos positivos sao piores que falhas
  transparentes.
