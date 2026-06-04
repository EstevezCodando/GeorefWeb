# Sprint 31 — Repaginação frontend UI/UX operacional

## Objetivo

Reformular a interface operacional do Georref para torná-la clara, elegante, moderna e segura para uso real, sem alterar a lógica de georreferenciamento, busca provável, AOI automática, IA ou geração de artefatos.

O foco do sprint é **experiência de operação**, não criação de novas capacidades geoespaciais. A UI deve guiar o usuário por fluxos reais, reduzir confusão, evitar textos atropelados, organizar botões por contexto e melhorar legibilidade, alinhamento, espaçamento, responsividade e estados de carregamento.

A versão atual concentra muita informação em uma única tela, com `index.html`, `styles.css` e `app.js` grandes e acoplados. Isso permite operar, mas prejudica clareza visual, hierarquia, manutenção e confiança do usuário.

---

## Princípios obrigatórios

1. **Operacional antes de técnico**  
   A UI deve falar a linguagem do usuário: referência, AOI, índice visual, candidatos, consenso, job, artefatos. Termos internos como sprint, patch, fixture, smoke, payload e implementação devem ficar fora da interface operacional.

2. **Progressive disclosure**  
   Mostrar o essencial primeiro. Configurações avançadas, JSON, IA, caminhos de pesos, diagnósticos e artefatos detalhados devem ficar em painéis recolhíveis, abas ou drawers.

3. **Uma ação primária por área**  
   Cada card/seção deve ter uma ação principal evidente e poucas ações secundárias. Botões de risco, cancelamento e limpeza devem ter tratamento visual distinto.

4. **Fluxos separados visualmente**  
   Georreferenciamento final, busca provável, MBTiles, índice visual, AOI automática e IA são fluxos relacionados, mas não devem parecer um bloco único de botões.

5. **Estados sempre explícitos**  
   A UI deve mostrar claramente quando algo está inativo, pronto, rodando, cancelando, concluído, falhou, indisponível ou requer ação do usuário.

6. **Sem impacto no backend decisório**  
   A reformulação não deve mudar critérios de aceite, `StrongGeometricVerifier`, política IA, CRS operacional, zoom final ou orçamento de tentativas.

---

## Diagnóstico da UI atual

Na versão inspecionada, os arquivos principais estão grandes e concentrados:

```text
app/web/static/index.html  ~556 linhas
app/web/static/styles.css  ~717 linhas
app/web/static/app.js      ~2751 linhas
```

Problemas observáveis:

- excesso de controles em uma única tela;
- muitos botões com rótulos longos ou pouco hierarquizados;
- área de busca nacional mistura cache MBTiles, criação de índice, busca de candidatos, consenso, AOI automática e GPKG prévio;
- mensagens explicativas longas ocupam espaço de decisão;
- cards e botões competem visualmente entre si;
- detalhes técnicos aparecem perto das ações principais;
- estados de IA, MBTiles, zoom final, CRS e job não têm hierarquia visual consistente;
- painel direito, painel inferior e painel esquerdo usam densidade parecida, sem prioridade clara;
- `app.js` centraliza comportamento demais, dificultando evoluções seguras.

---

## Escopo do Sprint 31

### Incluído

- redesenho da estrutura visual da UI;
- revisão de layout, grid, espaçamento, tipografia e botões;
- criação de sistema visual simples com tokens CSS;
- reorganização dos fluxos em cards, abas ou etapas;
- melhoria de microcopy operacional;
- melhoria de estados de loading, erro, indisponível e sucesso;
- responsividade básica para telas menores;
- limpeza de textos de UI que pareçam documentação técnica;
- preparação para futura componentização do frontend;
- testes estáticos e e2e de contrato visual/operacional.

### Fora de escopo

- migrar para React/Vue/Svelte;
- alterar backend de georreferenciamento;
- alterar verificador geométrico;
- alterar modelos IA;
- alterar lógica de busca provável;
- implementar autenticação;
- criar design system externo complexo;
- reescrever o `app.js` inteiro em módulos, salvo extração pequena e segura.

---

## Resultado esperado

A tela principal deve ficar organizada em três níveis:

```text
Topo
  Status operacional, links essenciais, Tutorial, Dashboard

Área principal
  Coluna esquerda: fluxo guiado do job final
  Centro: mapa/AOI e overlays
  Coluna direita: status do lote, job, progresso e artefatos

Área inferior ou aba separada
  Busca provável / MBTiles / índice visual / consenso / AOI automática
```

A busca provável deve deixar de parecer uma fileira longa de botões. Ela deve virar um fluxo guiado:

```text
Busca provável
  1. Preparar referência local
     - MBTiles existente
     - Baixar/retomar MBTiles da AOI
     - Cancelar download

  2. Criar ou selecionar índice visual
     - Criar índice
     - Selecionar índice existente
     - Ver footprints

  3. Testar imagem principal
     - Buscar candidatos da imagem principal
     - Ver pacote de candidatos

  4. Buscar lote e consensos
     - Buscar candidatos de todas as imagens
     - Ver clusters, outliers e GPKG consolidado

  5. Gerar AOIs por imagem/cluster
     - Configurar modo
     - Gerar prévia
     - Aplicar ao job
```

---

# Proposta de implementação

## 31.1 — Inventário visual e contratos de UI

### Objetivo

Registrar a estrutura atual da UI antes de mexer pesado, evitando regressões funcionais.

### Arquivos prováveis

```text
app/web/static/index.html
app/web/static/styles.css
app/web/static/app.js
scripts/smoke_sprint31_ui_layout_contract.py
tests/e2e/test_sprint31_ui_layout.py
```

### Alterações

Criar um smoke estático que valide a existência de elementos operacionais essenciais por `id`, não por texto longo:

```text
#job-form
#reference-source
#final-reference-zoom
#map
#submit-job
#cancel-job
#search-workflow ou equivalente
#cache-mbtiles
#build-index
#run-location-search
#run-batch-location-search
#open-auto-aoi-panel
#check-ai-status
#tutorial-panel
```

Evitar smokes que dependam de frase completa de UI, pois a microcopy deve poder evoluir.

### Critério de aceite

- smoke estático passa;
- e2e mínimo ainda cria job mockado;
- nenhum texto de Sprint/Patch aparece na UI operacional.

---

## 31.2 — Sistema visual base com tokens CSS

### Objetivo

Criar uma base visual consistente para cores, espaçamento, tipografia, bordas, sombra, botões, cards e estados.

### Arquivo principal

```text
app/web/static/styles.css
```

### Tokens sugeridos

```css
:root {
  --bg: #f6f8fb;
  --surface: #ffffff;
  --surface-muted: #f1f5f9;
  --border: #dbe3ee;
  --border-strong: #b8c4d4;
  --text: #172033;
  --text-muted: #667085;
  --primary: #2357c6;
  --primary-hover: #1d49a6;
  --success: #14804a;
  --warning: #b7791f;
  --danger: #c2410c;
  --info: #0369a1;
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 14px;
  --shadow-card: 0 8px 24px rgba(15, 23, 42, 0.08);
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
}
```

### Componentes CSS mínimos

```text
.app-shell
.topbar
.status-banner
.card
.card-header
.card-body
.section-title
.button-row
.btn
.btn-primary
.btn-secondary
.btn-danger
.btn-ghost
.badge
.badge-success
.badge-warning
.badge-danger
.form-grid
.field
.help-text
.workflow-stepper
.step-card
.drawer
.tabs
.tab-panel
.empty-state
```

### Critério de aceite

- botões têm altura, padding e alinhamento consistentes;
- cards têm espaçamento interno padronizado;
- labels e inputs não ficam colados;
- textos longos não comprimem botões;
- `.small`, `.muted`, `.warning`, `.danger` continuam disponíveis.

---

## 31.3 — Reorganização do layout principal

### Objetivo

Redesenhar a tela para priorizar operação normal: upload, AOI, referência, job, mapa e status.

### Arquivo principal

```text
app/web/static/index.html
```

### Layout sugerido

```text
<body>
  <header class="topbar">...</header>
  <div id="runtime-banner">...</div>

  <main class="app-shell">
    <section class="left-rail">
      Card: Novo georreferenciamento
      Card: Referência final
      Card: Modo e escala final
      Card: IA opcional
      Card: AOI e ação principal
    </section>

    <section class="map-stage">
      Toolbar compacta
      Mapa
      Controles de camada
    </section>

    <aside class="right-rail">
      Card: Lote
      Card: Job atual
      Card: Progresso
      Card: Artefatos
    </aside>
  </main>

  <section class="search-workflow-panel">...</section>
</body>
```

### Diretrizes

- O botão **Criar job** deve ficar sempre no fim do fluxo esquerdo, com destaque.
- O botão **Cancelar job** deve aparecer apenas quando houver job cancelável.
- Mapa deve ter área visual dominante.
- Artefatos não devem empurrar a UI inteira; usar scroll interno.
- Painel de resultado deve ter estado vazio claro.

### Critério de aceite

- a primeira dobra da tela mostra mapa, upload/referência/job e status;
- o usuário não precisa procurar o botão principal;
- controles de busca nacional não disputam atenção com georreferenciamento final.

---

## 31.4 — Redesenho do fluxo de busca provável

### Objetivo

Transformar a fileira extensa de botões em um fluxo guiado por etapas, legível e auditável.

### Arquivos prováveis

```text
app/web/static/index.html
app/web/static/styles.css
app/web/static/app.js
```

### Estrutura sugerida

```html
<section id="search-workflow" class="workflow-card">
  <header class="card-header">
    <div>
      <h2>Busca provável</h2>
      <p>Prepare referência local, crie índice visual e gere candidatos/consensos.</p>
    </div>
  </header>

  <div class="workflow-stepper">
    <section class="step-card" data-step="1">...</section>
    <section class="step-card" data-step="2">...</section>
    <section class="step-card" data-step="3">...</section>
    <section class="step-card" data-step="4">...</section>
    <section class="step-card" data-step="5">...</section>
  </div>
</section>
```

### Rótulos recomendados

```text
1. Preparar MBTiles
2. Criar índice visual
3. Testar imagem principal
4. Buscar lote e consensos
5. Gerar AOIs por imagem/cluster
```

### Regras de UX

- Cada etapa tem título, descrição curta, ação principal e status.
- Parâmetros técnicos ficam dentro de “Configurações da etapa”.
- GPKG prévio fica em card separado “Reutilização de resultados”.
- Progress bar do MBTiles fica dentro da etapa 1.
- Artefatos de cada etapa ficam em accordion/drawer abaixo da etapa.

### Critério de aceite

- o usuário entende a sequência sem ler documentação externa;
- botões não aparecem em uma grade gigante;
- cancelamento de MBTiles fica próximo do download;
- índice existente fica próximo da criação/atualização de índice.

---

## 31.5 — Repaginação da IA opcional

### Objetivo

Fazer o bloco de IA ficar claro, testável e sem poluir o fluxo padrão sem IA.

### Arquivos prováveis

```text
app/web/static/index.html
app/web/static/styles.css
app/web/static/app.js
app/api/ai_matching.py ou equivalente
```

### Estrutura sugerida

```text
IA opcional
  Preset IA: Sem IA / Diagnóstico leve CPU / LightGlue / Cascade / MatchAnything experimental
  Botão: Verificar disponibilidade
  Status compacto: Disponível / Parcial / Indisponível
  Detalhes expansíveis:
    LightGlue
    EfficientLoFTR
    MatchAnything
    caminhos de pesos
    módulos faltantes
    device
```

### Melhorias de mensagem

Em vez de:

```text
IA indisponível
```

Mostrar:

```text
LightGlue indisponível
Motivo: módulo Python `lightglue` não importado.
Correção: instale LightGlue no mesmo .venv da API e do Celery.
Comando sugerido: pip install git+https://github.com/cvg/LightGlue.git
```

Ou:

```text
EfficientLoFTR indisponível
Motivo: pesos não encontrados em models/efficientloftr/eloftr_outdoor.ckpt.
Correção: baixe o checkpoint e confirme o caminho no JSON avançado.
```

### Critério de aceite

- estado IA é compreensível sem abrir console;
- `fake_ai` não aparece na UI operacional;
- MatchAnything aparece como experimental;
- o usuário sabe exatamente o que falta para cada matcher.

---

## 31.6 — Microcopy operacional e limpeza de textos

### Objetivo

Reduzir textos longos, eliminar termos internos e padronizar linguagem.

### Regras

Evitar:

```text
Sprint
Patch
smoke
fixture
payload
endpoint
modo interno
```

Usar:

```text
Job
Referência
AOI
Índice visual
Candidatos
Consenso
Artefatos
Prévia
Diagnóstico
```

### Exemplos de troca

```text
Antes: JSON opcional mesclado em config.
Depois: Configuração avançada em JSON. Use apenas quando souber quais parâmetros deseja alterar.
```

```text
Antes: Artefatos — candidatos do lote e consensos
Depois: Resultados do lote
```

```text
Antes: Baixar pacote de candidatos
Depois: Baixar resultados
```

```text
Antes: Candidate by image
Depois: Candidatos por imagem
```

### Critério de aceite

- textos cabem no layout;
- botões têm verbo de ação claro;
- labels ficam alinhados;
- tooltips explicam sem substituir a interface.

---

## 31.7 — Estados visuais e feedback de processo

### Objetivo

Padronizar estados visuais para job, MBTiles, índice, IA e AOI.

### Estados mínimos

```text
idle
ready
running
cancel_requested
cancelled
succeeded
failed
blocked
unavailable
needs_review
```

### Componentes

- `StatusBadge`
- progress card
- empty state
- warning card
- error card
- success card
- skeleton/loading inline

### Critério de aceite

- job em execução bloqueia mapa e mostra motivo;
- cancelamento mostra `Cancelando...` até estado final;
- IA indisponível mostra causa;
- MBTiles incompleto mostra progresso e próximos passos;
- ausência de AOI mostra ação recomendada.

---

## 31.8 — Responsividade e acessibilidade

### Objetivo

Garantir que a UI fique utilizável em notebook e telas menores.

### Breakpoints sugeridos

```css
@media (max-width: 1280px) { ... }
@media (max-width: 960px) { ... }
@media (max-width: 720px) { ... }
```

### Requisitos mínimos

- layout de 3 colunas vira 1 coluna em telas estreitas;
- mapa mantém altura mínima útil;
- botões não quebram texto de forma ilegível;
- inputs têm labels visíveis;
- cores têm contraste suficiente;
- foco por teclado visível;
- modais/drawers têm `aria-modal`, `role="dialog"` e botão de fechar.

### Critério de aceite

- Playwright consegue clicar no fluxo principal;
- tabulação não fica presa;
- tutorial abre e fecha corretamente;
- botão primário sempre é identificável.

---

## 31.9 — Preparação para componentização futura

### Objetivo

Reduzir acoplamento sem reescrever tudo.

### Mudanças seguras

Criar comentários de seção e pequenas funções no JS:

```text
// UI state helpers
// Job flow
// Reference flow
// AI status flow
// Location search flow
// Auto AOI flow
// Map lock helpers
```

Opcionalmente extrair arquivos sem bundler:

```text
app/web/static/ui_state.js
app/web/static/ui_renderers.js
app/web/static/ui_helpers.js
```

Mas só se isso não criar risco nos testes. O sprint pode ser concluído só com organização interna do arquivo atual.

### Critério de aceite

- `node --check app/web/static/app.js` passa;
- nenhuma função pública usada pelo HTML é perdida;
- e2e principal continua funcionando.

---

# Proposta visual de organização

## Topbar

```text
Georref
[Modo produção] [OpenAPI] [Dashboard] [Tutorial]
```

## Coluna esquerda — Job final

```text
Card: Novo georreferenciamento
  Upload de imagens
  Resumo do lote

Card: Referência final
  Fonte cadastrada
  MBTiles final
  CRS operacional: EPSG:3857
  Zoom final: z13
  Escala aprox.: 1:60.000

Card: Modo de processamento
  Rápido | Balanceado | Estrito | Diagnóstico | Bootstrap
  Configuração avançada recolhida

Card: IA opcional
  Preset IA
  Verificar disponibilidade
  Detalhes recolhidos

Card: AOI e execução
  Status da AOI
  Criar job
  Cancelar job
```

## Centro — Mapa

```text
Mapa e AOI
[Desenhar AOI] [Limpar AOI] [Enquadrar Brasil] [Grade MI 100k]
Mapa grande
Camadas: Candidatos | Pontos | Consensos | Outliers | AOIs
```

## Coluna direita — Status

```text
Lote
  lista compacta de imagens

Job atual
  status
  progresso
  botão atualizar

Artefatos
  lista com scroll
  baixar ZIP
```

## Painel inferior — Busca provável

```text
Busca provável
  Step 1: MBTiles
  Step 2: Índice visual
  Step 3: Imagem principal
  Step 4: Lote e consensos
  Step 5: AOIs por imagem/cluster
```

---

# Critérios de aceite gerais

O sprint só deve ser considerado pronto quando:

1. Não houver referências a sprint/patch na UI operacional.
2. A tela principal tiver hierarquia visual clara.
3. Botões principais e secundários estiverem separados por contexto.
4. Busca provável estiver organizada por etapas.
5. Card de referência final mostrar CRS operacional EPSG:3857 e zoom final separado.
6. IA opcional mostrar disponibilidade com mensagens acionáveis.
7. Job em execução bloquear mapa/AOI até estado final.
8. Tutorial continuar abrindo em tela cheia.
9. E2E mínimo de UI continuar passando.
10. Smokes de UI não dependerem de frases longas mutáveis.

---

# Testes recomendados

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts tests
node --check app/web/static/app.js
pytest tests/e2e/test_sprint7_ui_playwright.py -q
pytest --cov=app --cov-report=xml
python scripts/smoke_sprint20_ui_reference_guard.py
python scripts/smoke_sprint28_ui_tutorial_ai_status.py
python scripts/smoke_patch29_2_scale_ai_ui.py
python scripts/smoke_sprint31_ui_layout_contract.py
```

---

# Smokes novos sugeridos

## `scripts/smoke_sprint31_ui_layout_contract.py`

Validar:

```text
- ids principais existem;
- não há textos “Sprint”/“Patch” na UI operacional;
- existem classes base: card, btn-primary, workflow-stepper, status badge;
- existem áreas principais: left rail, map stage, right rail, search workflow;
- existe card de zoom final e CRS operacional;
- existe botão de verificar IA;
- existe painel de tutorial.
```

## `tests/e2e/test_sprint31_ui_layout.py`

Validar com Playwright:

```text
- abrir UI;
- enviar imagem mock;
- selecionar referência custom XYZ;
- desenhar AOI;
- verificar que botão Criar job está visível;
- criar job mockado;
- verificar bloqueio visual de job em execução;
- abrir Tutorial;
- abrir painel Busca provável;
- verificar se etapas 1–5 aparecem.
```

---

# Plano de execução

## Ordem sugerida

1. Criar smoke de contrato visual antes da refatoração.
2. Criar tokens CSS e classes base.
3. Reorganizar `index.html` preservando todos os `id`s usados pelo JS.
4. Ajustar CSS do layout principal.
5. Ajustar CSS do fluxo de busca provável.
6. Ajustar microcopy.
7. Melhorar IA status e MBTiles cards.
8. Rodar e2e e smokes.
9. Fazer pequenos ajustes finos de alinhamento.
10. Atualizar README.

## Guardrail importante

Durante a repaginação, **não renomear ids existentes sem atualizar o JS e os testes**. Quando possível, manter `id`s e trocar apenas estrutura/estilo.

---

# Riscos e mitigação

| Risco | Mitigação |
|---|---|
| Quebrar eventos JS por mover elementos | Manter `id`s existentes e rodar Playwright cedo |
| CSS novo afetar mapa OpenLayers | Isolar regras do mapa em `.map-stage` e `.real-map` |
| UI ficar bonita mas menos operacional | Validar fluxo real: upload → AOI → referência → job → artefatos |
| Smokes frágeis por texto | Validar ids/classes/semântica, não frases longas |
| Excesso de escopo | Não migrar framework; não mudar backend; focar em HTML/CSS/JS existente |

---

# Entregáveis

```text
app/web/static/index.html
app/web/static/styles.css
app/web/static/app.js
scripts/smoke_sprint31_ui_layout_contract.py
tests/e2e/test_sprint31_ui_layout.py opcional
README.md
docs/SPRINT_31_REPAGINACAO_FRONTEND_UI_UX.md
```

---

# Definição de pronto

O Sprint 31 estará pronto quando a UI permitir ao usuário executar os fluxos principais sem sensação de atropelo visual:

```text
1. georreferenciamento direto sem IA;
2. busca provável com MBTiles e índice visual;
3. consenso do lote;
4. AOI automática por imagem/cluster;
5. verificação de IA;
6. consulta e download de artefatos.
```

A tela deve parecer um produto operacional maduro, não uma coleção de controles de desenvolvimento.
