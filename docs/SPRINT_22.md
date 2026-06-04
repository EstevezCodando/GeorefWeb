
## Sprint 22 — IA para matching: orquestração e contrato diagnóstico

O Sprint 22 cria a infraestrutura interna para matchers de IA sem exigir modelos reais pesados. A IA passa a ser tratada como **geradora de correspondências candidatas**, e não como georreferenciador. O aceite final continua sendo responsabilidade do `StrongGeometricVerifier`.

### Objetivo do sprint

- definir contratos internos de entrada e saída para matchers IA;
- registrar matchers disponíveis sem carregar dependências pesadas;
- executar um runner/orquestrador IA controlado por política;
- parsear configurações `ai_*` com defaults seguros;
- criar um matcher fake determinístico para testes e diagnósticos;
- gerar artefatos diagnósticos IA separados dos artefatos clássicos;
- permitir retry diagnóstico sobre candidatos clássicos rejeitados;
- manter o comportamento anterior quando `ai_enabled=false`.

### Pacote criado

```text
app/core/ai_matching/
  __init__.py
  config.py
  contracts.py
  registry.py
  runner.py
  fake.py
  diagnostics.py
```

O pacote não importa PyTorch, CUDA, LightGlue, EfficientLoFTR, MatchAnything ou bibliotecas equivalentes no caminho padrão do backend.

### Configuração IA

Configuração mínima para diagnóstico com o matcher fake:

```json
{
  "mode": "diagnostic",
  "ai_enabled": true,
  "ai_policy": "diagnostic_only",
  "ai_matchers": ["fake_ai"],
  "ai_min_classical_score_visual": 0.0,
  "ai_save_diagnostics": true
}
```

Configuração segura padrão:

```json
{
  "ai_enabled": false,
  "ai_policy": "off"
}
```

Campos aceitos:

| Campo | Papel |
|---|---|
| `ai_enabled` | liga/desliga a infraestrutura IA; padrão `false`. |
| `ai_policy` | política de execução: `off`, `diagnostic_only`, `failed_candidates_only`, `cascade` ou `force_ai`. |
| `ai_matchers` | lista de matchers solicitados; no Sprint 22 o único matcher real do registro leve é `fake_ai`. |
| `ai_top_failed_attempts` | limite de tentativas clássicas rejeitadas que podem disparar IA. |
| `ai_max_candidates` | maior rank de candidato em que IA pode rodar. |
| `ai_max_pairs_per_image` | limite de pares imagem/patch por imagem. |
| `ai_max_seconds_per_pair` | orçamento por par, já registrado no contrato. |
| `ai_max_image_side` | limite conceitual de dimensão para adaptadores futuros. |
| `ai_max_matches` | limite de correspondências retornadas. |
| `ai_device` | `auto`, `cpu` ou `cuda`; no Sprint 22 o fake não usa GPU. |
| `ai_fallback_device` | device usado quando `ai_device=auto`; padrão `cpu`. |
| `ai_min_classical_score_visual` | score visual mínimo para permitir retry IA. |
| `ai_run_after_reasons` | motivos clássicos que autorizam retry IA. |
| `ai_skip_after_reasons` | motivos que bloqueiam IA. |
| `ai_save_diagnostics` | controla escrita de artefatos IA. |
| `ai_acceptance_requires_strong_verifier` | sempre forçado para `true`. |
| `ai_fake_mode` | modo do fake para smoke: `success`, `failure`, `timeout` ou `unavailable`. |

Valores inválidos são normalizados para defaults seguros e registrados em `warnings`; não devem derrubar o job.

### Políticas

| Política | Comportamento no Sprint 22 |
|---|---|
| `off` | IA desligada. |
| `diagnostic_only` | Roda IA, salva tentativa e artefatos, mas nunca produz COG final por IA. |
| `failed_candidates_only` | Pode enviar matches IA ao verificador forte; o fake continua bloqueado como não-produtivo. |
| `cascade` | Reservada para sprints futuros; aceita pelo parser, mas sem matchers reais pesados neste sprint. |
| `force_ai` | Reservada para testes controlados; não recomendada para produção. |

O modo `fast` desliga IA mesmo que `ai_enabled=true`, registrando warning `ai_disabled_in_fast_mode`.

### Matcher fake determinístico

`fake_ai` existe apenas para smoke tests e diagnóstico de contrato. Ele:

- gera matches previsíveis sobre uma grade sintética;
- simula sucesso, falha, timeout e indisponibilidade;
- não depende de PyTorch;
- sempre marca `production_safe=false`;
- nunca deve ser confundido com matcher real de produção.

Mesmo quando os matches fake passam geometricamente, o pipeline marca a tentativa como `needs_review` ou diagnóstico, impedindo aceite produtivo pelo matcher fake.

### Quando a IA roda

A IA só é avaliada após uma tentativa clássica rejeitada quando todos os critérios abaixo são verdadeiros:

```text
attempt.status == rejected
reason compatível com ai_run_after_reasons
reason não compatível com ai_skip_after_reasons
rank <= ai_max_candidates
score_visual >= ai_min_classical_score_visual
ai_enabled == true
ai_policy != off
modo != fast
limites top-K / pares por imagem ainda não esgotados
```

### Saídas no `job_report.json`

Quando a IA foi solicitada ou gerou tentativas, o relatório inclui:

```json
{
  "sprint22_ai": {
    "enabled": true,
    "policy": "diagnostic_only",
    "matchers_requested": ["fake_ai"],
    "matchers_available": ["fake_ai"],
    "attempt_count": 1,
    "accepted_count": 0,
    "unavailable_count": 0,
    "diagnostic_only_count": 1,
    "warnings": [],
    "acceptance_requires_strong_verifier": true
  }
}
```

Cada tentativa IA também aparece em `attempts` com campos como:

```json
{
  "matcher_family": "ai",
  "matcher_name": "fake_ai",
  "model_name": "fake_ai_matcher",
  "ai_status": "succeeded",
  "ai_production_safe": false,
  "verifier_status": "succeeded",
  "reason": "ai_diagnostic_only"
}
```

### Artefatos diagnósticos IA

Com `ai_save_diagnostics=true`, são gerados arquivos separados em `attempt_diagnostics/`:

```text
attempt_XXX_ai_fake_matches.json
attempt_XXX_ai_fake_matches.geojson
attempt_XXX_ai_fake_visual.jpg
attempt_XXX_ai_fake_metadata.json
```

Como interpretar:

- `*_matches.json`: lista de correspondências em pixel da imagem, pixel da referência e coordenadas do patch;
- `*_matches.geojson`: pontos das correspondências no CRS do patch de referência;
- `*_visual.jpg`: painel visual com linhas entre imagem fonte e patch de referência;
- `*_metadata.json`: contrato executado, shape das imagens, status do matcher, device, modelo, warnings e guardrails.

Os nomes sempre incluem `ai_*` para não serem confundidos com RootSIFT/FLANN.

### Matchers reais futuros

LightGlue, EfficientLoFTR e MatchAnything ainda **não** são executados neste sprint. Eles entram em sprints posteriores como adaptadores opcionais, com imports lazy, pesos locais explícitos e sem download automático durante jobs.

### Dependências opcionais

O backend principal não recebe dependência pesada obrigatória. Dependências IA devem permanecer em extras ou arquivos separados, por exemplo:

```text
requirements-ai-lightglue.txt
requirements-ai-efficientloftr.txt
requirements-ai-matchanything.txt
```

ou extras de instalação:

```powershell
pip install -e .[ai]
```

O Sprint 22 funciona sem instalar esse extra.

### Guardrails do Sprint 22

- IA desligada por padrão.
- Nenhum import de PyTorch no caminho padrão.
- Nenhum peso é baixado implicitamente.
- `diagnostic_only` nunca gera COG final por IA.
- `mode=fast` não executa IA.
- `fake_ai` é sempre marcado como não produtivo.
- Matchers ausentes retornam `ai_unavailable`, sem quebrar o job.
- Aceite produtivo por IA exige `StrongGeometricVerifier` e matcher marcado como seguro para produção.
- Quando `ai_enabled=false`, o pipeline clássico mantém o comportamento anterior.

### Smoke test

```powershell
python scripts/smoke_sprint22_ai_contract.py
```

O smoke valida:

- parser `ai_*` tolerante a valores inválidos;
- bloqueio de IA no modo `fast`;
- execução determinística do `fake_ai`;
- retorno `ai_unavailable` para matcher não registrado;
- tentativa IA em `diagnostic_only` sem COG final;
- geração de JSON, GeoJSON, JPG e metadata diagnósticos.

### Checklist recomendado

```powershell
python -m ruff check .
python -m mypy app
python -m compileall -q app scripts
node --check app/web/static/app.js
python scripts/smoke_sprint20_ui_reference_guard.py
python scripts/smoke_sprint20_attempt_diagnostics.py
python scripts/smoke_sprint21_modes.py
python scripts/smoke_sprint22_ai_contract.py
```
