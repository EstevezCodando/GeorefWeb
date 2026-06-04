# Sprint 25 — MatchAnything Experimental Diagnostic Mode

## Objetivo

Adicionar o MatchAnything como matcher IA experimental para diagnóstico controlado, sem aceite automático por padrão.

O MatchAnything continua sendo tratado como gerador de correspondências candidatas. Ele não georreferencia sozinho e não pode produzir COG final sem passar pelo `StrongGeometricVerifier`.

## Arquivos adicionados/alterados

```text
app/core/ai_matching/matchanything_adapter.py
app/core/ai_matching/config.py
app/core/ai_matching/registry.py
app/core/ai_matching/install_check.py
app/core/ai_matching/diagnostics.py
app/core/georeferencing/candidate_pipeline.py
scripts/smoke_sprint25_matchanything_adapter.py
```

## Configuração

Exemplo mínimo em modo diagnóstico:

```json
{
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["matchanything"],
  "matchanything_weights_path": "models/matchanything/model.ckpt",
  "matchanything_experimental": true,
  "matchanything_allow_auto_accept": false,
  "ai_max_pairs_per_image": 1,
  "ai_max_seconds_per_pair": 60,
  "ai_max_image_side": 1280,
  "ai_save_diagnostics": true
}
```

## Guardrails

- MatchAnything não roda por padrão.
- `matchanything_weights_path` é obrigatório.
- Não há download automático de pesos.
- Imports de PyTorch/MatchAnything são lazy, dentro do adapter.
- `matchanything_allow_auto_accept=false` por padrão.
- Mesmo com `matchanything_allow_auto_accept=true`, o `StrongGeometricVerifier` continua obrigatório.
- Em caso de dúvida, o resultado fica como `rejected` ou `needs_review`, nunca `succeeded` por decisão exclusiva da IA.

## Saídas diagnósticas

Quando uma tentativa MatchAnything roda, os artefatos IA seguem o padrão:

```text
attempt_diagnostics/
  attempt_XXX_ai_matchanything_matches.json
  attempt_XXX_ai_matchanything_matches.geojson
  attempt_XXX_ai_matchanything_visual.jpg
  attempt_XXX_ai_matchanything_metadata.json
```

Além disso, o Sprint 25 grava relatório comparativo:

```text
ai_comparison_report.json
ai_comparison_report.html
attempt_diagnostics/ai_comparison_report.json
attempt_diagnostics/ai_comparison_report.html
```

O relatório compara as tentativas disponíveis no mesmo retry:

| Matcher | Papel |
|---|---|
| RootSIFT | baseline clássico |
| LightGlue | IA keypoint |
| EfficientLoFTR | IA semi-densa |
| MatchAnything | IA experimental para revisão |

## Campos no relatório

O `job_report.json` passa a incluir `sprint25_matchanything` quando o matcher é solicitado ou gera tentativa:

```json
{
  "sprint25_matchanything": {
    "requested": true,
    "registered": true,
    "available": false,
    "weights_path": "models/matchanything/model.ckpt",
    "experimental": true,
    "auto_accept_allowed": false,
    "attempt_count": 1,
    "needs_review_count": 0,
    "unavailable_count": 1,
    "comparison_report_generated": true
  }
}
```

Cada tentativa MatchAnything também registra:

```json
{
  "matcher_family": "ai",
  "matcher_name": "matchanything",
  "ai_experimental": true,
  "ai_auto_accept_allowed": false,
  "ai_recommended_action": "manual_review|reject|candidate_promising"
}
```

## Verificação

Ambiente sem MatchAnything real:

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
python scripts/check_ai_matchers.py
python scripts/smoke_sprint25_matchanything_adapter.py --expect-unavailable
```

Com modelo instalado localmente:

```powershell
python scripts/smoke_sprint25_matchanything_adapter.py --run-real-matchanything --weights-path models/matchanything/model.ckpt
```

## Limitações

O adapter real usa um contrato genérico para tentar localizar uma classe `MatchAnything`, `MatchAnythingMatcher`, `Matcher` ou `Model` no pacote instalado. Caso a API real do projeto usado seja diferente, o adapter deve ser refinado no momento da instalação real, preservando o mesmo contrato interno `AIMatchingOutput`.
