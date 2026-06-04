# Sprint 4 — ReferenceContext e lote eficiente

Data: 2026-05-24

## Objetivo

Eliminar reprocessamento da referência durante georreferenciamento em lote. A referência deve ser renderizada uma vez, descrita uma vez e reutilizada para todas as imagens do lote.

## Componentes implementados

- `CancellationToken` e `OperationCancelledError` em `app/application/cancellation.py`.
- `ReferenceFeatureCache` para persistir keypoints e descritores da referência em `.npy`.
- `ReferenceContextBuilder` para construir `ReferenceContextBundle`.
- `ReferenceContextBundle` com:
  - `ReferenceContext` serializável;
  - `RenderedReference` em memória;
  - `FeatureSet` da referência;
  - indicação de cache hit;
  - logs e tempo de construção.
- `georeference_image_with_context()` para processar uma imagem usando descritores da referência já calculados.
- `batch_georeference_with_context()` para processar lote sem recalcular referência.
- `BatchGeoreferenceReport` com métricas de reuso, tempo e economia estimada.

## Fluxo implementado

```text
ReferenceRenderer.render()
  ↓ uma vez
RootSIFTDetector.detect_and_compute(reference)
  ↓ uma vez ou cache hit
ReferenceContextBundle
  ↓ reutilizado N vezes
source detect → match contra reference_features → RANSAC → verify → warp/crop opcional
```

## Cancelamento cooperativo

O cancelamento é verificado antes de etapas seguras:

- `render_reference`;
- `load_reference_descriptors`;
- `describe_reference`;
- `describe_source`;
- `match_with_reference_context`;
- `estimate_homography`;
- `verify_geometry`;
- `warp`;
- `crop`.

Quando há cancelamento, o resultado retorna `failed` com mensagem controlada. Isso evita exceção genérica e prepara o caminho para jobs canceláveis no Sprint 5.

## Testes adicionados

Arquivo principal: `tests/unit/test_reference_context_batch.py`.

Cobertura dos critérios de aceite:

- renderer chamado uma única vez para lote de 7 imagens;
- descritores da referência calculados uma única vez;
- cache de descritores evita recomputar features no segundo build;
- cancelamento antes do warp retorna falha controlada e não gera imagem warpada;
- falha em uma imagem do lote não interrompe as seguintes;
- imagem sem textura falha sem exceção genérica.

## Scripts de smoke

Scripts manuais versionados:

```bash
python scripts/smoke_sprint4_batch_context.py
python scripts/smoke_sprint4_cancel.py
```

No ambiente sandbox pode ser necessário:

```bash
PYTHONPATH=. python scripts/smoke_sprint4_batch_context.py
PYTHONPATH=. python scripts/smoke_sprint4_cancel.py
```

No ambiente local com `pip install -e ".[dev]"`, `PYTHONPATH` não deve ser necessário.

## Limitações conhecidas

- O lote ainda é chamado por código Python, não por endpoint HTTP.
- Não há fila Celery nem persistência de job neste sprint.
- O cache de features é local em disco; política de expiração e storage distribuído ficam para sprints posteriores.
- O `ReferenceContextBundle` mantém imagem e descritores em memória para uso eficiente no processo atual.
- A serialização pública continua usando `ReferenceContext`, sem arrays pesados no JSON.

## Critério de pronto

Antes do commit:

```bash
ruff check .
mypy app
pytest --cov=app --cov-report=term-missing
python scripts/smoke_sprint4_batch_context.py
python scripts/smoke_sprint4_cancel.py
```
