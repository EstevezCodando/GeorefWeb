# Patch 29.1 — Cancelamento de job e orçamento adaptativo de tentativas

## Objetivo

Reduzir tempo de processamento em georreferenciamento final sem mudar o critério de aceite: todo COG final continua subordinado ao `StrongGeometricVerifier`.

O patch também corrige o fluxo operacional do botão **Cancelar job**, especialmente em jobs de uma única imagem, que antes podiam rodar sem callback cooperativo de cancelamento.

## Mudanças principais

### 1. Cancelamento cooperativo mais efetivo

- Jobs de imagem única passam a usar `progress_callback` como jobs em lote.
- O worker verifica `cancel_requested` durante tentativas de matching.
- A UI mantém polling após a solicitação de cancelamento até o estado terminal.
- O botão mostra estado temporário `Cancelando...` enquanto a requisição HTTP é enviada.

### 2. Modo balanceado menos exploratório

Defaults operacionais do modo `balanced`:

```json
{
  "max_candidates": 4,
  "mosaic_retry_radii": [0, 1],
  "preprocess_modes": ["gray"],
  "max_seconds_per_image": 90,
  "max_attempts_per_image": 40,
  "max_classical_attempts_per_image": 32
}
```

### 3. Escalonamento por evidência

A primeira tentativa por candidato usa configuração barata:

```text
tile simples + preprocess gray
```

O pipeline só escala para mosaico/preprocessamento adicional quando encontra sinal mínimo:

- `raw_matches >= 16`;
- `inliers >= 4`;
- `inlier_ratio >= 0.05`;
- `verifier_status == needs_review`;
- score visual alto.

### 4. Retry seletivo

Retry amplo de imagem falha deixa de ser automático. Por padrão, só roda se a tentativa inicial tiver sido near-miss.

Configuração opcional:

```json
{
  "enable_failed_image_retry": true,
  "retry_only_if_near_miss": true,
  "retry_max_candidates": 8,
  "max_retry_attempts_per_image": 8
}
```

### 5. Fallback de AOI automática limitado

Quando AOI automática está aplicada ao job final, o fallback padrão fica limitado:

```json
{
  "auto_aoi": {
    "fallback": {
      "enabled": true,
      "max_levels": 1,
      "only_if_near_miss": true
    }
  }
}
```

## Critérios de aceite

- Clicar em **Cancelar job** envia cancelamento e mantém polling até estado terminal.
- Job de imagem única pode ser interrompido entre tentativas de matching.
- Modo `balanced` não executa busca exploratória ampla por padrão.
- Retry de imagem falha só roda com near-miss ou configuração explícita.
- Ao estourar orçamento, o motivo reportado é `attempt_budget_exhausted`.
- O smoke `scripts/smoke_patch29_1_attempt_budget.py` valida corte por orçamento.
