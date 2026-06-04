# Sprint 10 — Matchers IA isolados

## Objetivo

Adicionar IA como estratégia opcional e isolada, sem transformar modelos neurais em dependência obrigatória do backend.

## Entregas implementadas

- Interface `Matcher`.
- `MatcherRegistry`.
- `LightGlueMatcher` como adaptador opcional.
- `EfficientLoFTRMatcher` como adaptador opcional.
- `MatchAnythingMatcher` experimental.
- Contratos serializáveis de resultado e métricas.
- Falha explícita quando modelo não está configurado.
- Verificação geométrica obrigatória via `verify_ai_matches`.
- Benchmark mínimo RootSIFT/FLANN versus matcher IA mockado.
- Testes unitários com mocks.
- Teste opcional marcado como `gpu`/`slow`.
- Smoke tests do Sprint 10.
- Proibição testada de fallback aleatório/sintético.

## Arquitetura

O core não importa PyTorch, LightGlue, LoFTR, HuggingFace ou dependências pesadas. Cada matcher recebe um `model_loader` opcional. Quando ausente, retorna `MatcherStatus.UNAVAILABLE` com mensagem explícita.

## Segurança metodológica

Nenhum resultado IA é aprovado diretamente. A sequência obrigatória é:

```text
modelo IA → matches candidatos → homografia/RANSAC → GeometricVerifier → decisão
```

## Smoke tests

```bash
python scripts/smoke_sprint10_ai_matchers.py
python scripts/smoke_sprint10_ai_guardrails.py
```

## Limitações

- Modelos reais ainda não são instalados pelo projeto.
- Worker GPU real fica para sprint posterior.
- Benchmark mínimo é sintético.
- O verificador geométrico forte será implementado no Sprint 11.
