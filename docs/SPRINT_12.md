# Sprint 12 — Recuperação iterativa de falhas por propagação de referência do lote

## Objetivo

Permitir que imagens georreferenciadas com alta confiança dentro de um lote sejam usadas como referências internas para tentar recuperar imagens que falharam no fluxo principal, sem sobrescrever o relatório inicial e sem permitir loop automático ilimitado.

## Componentes

- `BatchRecoveryJob` como job derivado por API.
- `ReferenceSeedCatalog` para selecionar sementes elegíveis.
- `CandidateSelector` para selecionar top-K referências candidatas por imagem falha.
- `BatchRecoveryService` para controlar iterações, custo e rastreabilidade.
- `RecoveryGraph` para registrar dependências.
- `write_recovery_outputs()` para relatório JSON/Markdown, grafo JSON, GeoJSON e GPKG opcional.

## Critérios de elegibilidade de semente

Uma imagem só vira semente quando possui:

- status `succeeded`;
- origem confiável;
- score geométrico acima do limiar;
- RMSE e p95 abaixo dos limites;
- inliers e inlier ratio suficientes;
- pelo menos três quadrantes cobertos;
- convex hull area ratio mínimo;
- ausência de status `needs_review`.

## Guardrails

- A recuperação é posterior ao relatório inicial.
- O relatório inicial é preservado e identificado por checksum.
- A recuperação cria job derivado.
- Resultados recuperados recebem `georeferenced_batch_propagation`.
- `needs_review` não vira semente por padrão.
- `allow_recovered_as_seed` é `false` por padrão.
- `max_total_pair_attempts` impede explosão combinatória.
- A comparação todos-contra-todos deve existir apenas em debug/benchmark com limite explícito.

## Endpoints

```http
POST /api/v1/jobs/{job_id}/recover-failures
GET  /api/v1/jobs/{job_id}/recovery-report
GET  /api/v1/jobs/{job_id}/recovery-graph
```

Aliases:

```http
POST /jobs/{job_id}/recover-failures
GET  /jobs/{job_id}/recovery-report
GET  /jobs/{job_id}/recovery-graph
```

## Smoke tests

```bash
python scripts/smoke_sprint12_batch_recovery.py
python scripts/smoke_sprint12_batch_recovery_limits.py
```

## Testes CI

- lote sintético de 10 imagens;
- semente errada/sem suporte rejeitada;
- lote grande simulado com limite de tentativas;
- checksum do relatório inicial;
- grafo de dependências;
- cancelamento;
- bloqueio de `needs_review` como semente;
- regra para `allow_recovered_as_seed`.
