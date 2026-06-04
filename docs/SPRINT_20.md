# Sprint 20 — Consolidação 19.4g/19.5, guarda WMS e diagnóstico visual completo por tentativa

## Objetivo

Consolidar a versão mais recente do webservice após os patches 19.4e/19.4f, incorporando a guarda operacional pedida para o uso de WMS como referência final e adicionando a camada de diagnóstico visual/vetorial de baixo risco para tentativas de matching reprovadas.

## Escopo implementado

### Guarda WMS/MBTiles na UI

- Atualização da UI para identificar se a referência final é `MBTiles local` ou `WMS` no clique de **Criar job**.
- Confirmação explícita via janela nativa do navegador quando a referência final é WMS.
- Interrupção segura do fluxo quando o usuário cancela a confirmação WMS.
- Registro no payload/config do job de:
  - `final_reference_kind_reviewed_by_ui`;
  - `final_reference_wms_confirmed_by_user`.
- Atualização do cabeçalho da UI para Sprint 20.

### Diagnóstico visual/vetorial de matching

- `best_failed_attempts` agora é top 3 por imagem, ordenado por proximidade de aprovação geométrica: mais inliers, melhor razão de inliers, mais matches brutos, menor RMSE e maior score visual.
- Cada tentativa com matches passa a registrar `diagnostic_artifacts` no JSON da tentativa.
- Para cada tentativa diagnosticável, o pipeline grava em `attempt_diagnostics/`:
  - `*_matches.json` com coordenadas de todos os matches, inliers e rejeitados;
  - `*_matches.geojson` com todos os matches;
  - `*_inliers.geojson` com matches aceitos pelo verificador;
  - `*_rejected_inliers.geojson` com matches rejeitados/outliers;
  - `*_rejected_inliers.gpkg` quando Fiona/GPKG estiver disponível;
  - `*_visual.jpg` lado a lado, sem desenhar todos os matches quando houver excesso, com amostragem de linhas verdes/vermelhas, patch, métricas, status e razão de rejeição.
- O JPG diagnóstico usa verde para inliers/aceitos e vermelho para matches rejeitados/outliers.
- O diagnóstico não altera a decisão geométrica nem derruba o job: erro ao gerar artefato diagnóstico é registrado como `diagnostic_error` na tentativa.
- O worker empacota os diagnósticos em ZIP:
  - `attempt_diagnostics.zip` para job de imagem única;
  - `image_###_attempt_diagnostics.zip` para jobs em lote.
- O GeoJSON é o fallback obrigatório; o GPKG é best-effort e só aparece quando a dependência geoespacial está disponível.

## Justificativa operacional

WMS é útil para visualização e pode ser usado como referência externa, mas não tem a mesma reprodutibilidade operacional de um MBTiles local: a resposta depende do servidor, da disponibilidade, da escala solicitada, de políticas do provedor, de camadas publicadas e de eventuais mudanças no serviço. Por isso, o Sprint 20 força uma decisão explícita do usuário antes de criar jobs finais com WMS.

A camada de diagnóstico visual/vetorial acelera a análise de falhas sem mudar o algoritmo decisório: quando uma imagem não passa no verificador forte, o usuário consegue abrir rapidamente os três candidatos mais promissores e inspecionar se a falha veio de poucos matches, concentração espacial ruim, homografia implausível, candidato visual errado ou parâmetros conservadores demais.

## Arquivos alterados

- `app/web/static/app.js`
- `app/web/static/index.html`
- `app/core/georeferencing/candidate_pipeline.py`
- `app/workers/tasks.py`
- `README.md`
- `scripts/smoke_sprint20_ui_reference_guard.py`
- `scripts/smoke_sprint20_attempt_diagnostics.py`
- `docs/SPRINT_20.md`

## Validação

```powershell
node --check app/web/static/app.js
python scripts/smoke_sprint20_ui_reference_guard.py
python scripts/smoke_sprint20_attempt_diagnostics.py
python -m compileall -q app scripts
python -m ruff check .
python -m mypy app
```

## Observações

- A confirmação WMS é uma guarda de UX e auditoria operacional. A validação backend de termos/licença continua em `app.core.reference_sources.validate_reference_selection`.
- A referência MBTiles local continua sendo o caminho recomendado para jobs finais reprodutíveis quando o usuário já gerou ou possui cache local adequado.
- Os artefatos de diagnóstico são auxiliares de inspeção; não devem ser interpretados como evidência de georreferenciamento aprovado quando o status da tentativa ou da imagem for `rejected`, `needs_review` ou `failed`.
