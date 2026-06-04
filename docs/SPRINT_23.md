# Sprint 23 — LightGlue Real Adapter

## Objetivo

Integrar LightGlue como primeiro matcher IA real no contrato criado no Sprint 22, mantendo o sistema seguro, opcional e auditável.

LightGlue é tratado como gerador de correspondências entre imagem fonte e patch/mosaico de referência. Ele não georreferencia sozinho. O aceite final continua dependendo do `StrongGeometricVerifier`.

## Implementação

Arquivos adicionados:

```text
app/core/ai_matching/lightglue_adapter.py
app/core/ai_matching/install_check.py
scripts/check_ai_matchers.py
scripts/smoke_sprint23_lightglue_adapter.py
```

Arquivos atualizados:

```text
app/core/ai_matching/config.py
app/core/ai_matching/contracts.py
app/core/ai_matching/diagnostics.py
app/core/ai_matching/registry.py
app/core/ai_matching/__init__.py
app/workers/tasks.py
app/web/static/index.html
app/web/static/app.js
README.md
```

## Configuração

```json
{
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["lightglue"],
  "lightglue_extractor": "superpoint",
  "lightglue_max_keypoints": 2048,
  "lightglue_filter_threshold": 0.1,
  "ai_device": "auto",
  "ai_max_image_side": 1600,
  "ai_max_seconds_per_pair": 30,
  "ai_max_pairs_per_image": 3,
  "ai_acceptance_requires_strong_verifier": true
}
```

## Guardrails

1. `torch` e `lightglue` não são importados no caminho padrão do backend.
2. O adapter retorna `ai_unavailable` quando dependências ou pesos locais explícitos não existem.
3. `diagnostic_only` nunca produz COG final por LightGlue.
4. `failed_candidates_only` continua exigindo `StrongGeometricVerifier`.
5. LightGlue não roda em `mode=fast`.
6. Dependências pesadas não entram no `requirements` principal.
7. Artefatos usam prefixo `ai_lightglue`.
8. Pesos não são baixados explicitamente pelo backend durante jobs.

## Artefatos

```text
attempt_XXX_ai_lightglue_matches.json
attempt_XXX_ai_lightglue_matches.geojson
attempt_XXX_ai_lightglue_visual.jpg
attempt_XXX_ai_lightglue_metadata.json
```

## Testes

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
python scripts/check_ai_matchers.py
python scripts/smoke_sprint23_lightglue_adapter.py --expect-unavailable
```

Com LightGlue real instalado:

```powershell
python scripts/smoke_sprint23_lightglue_adapter.py --run-real-lightglue
```
