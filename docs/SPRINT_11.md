# Sprint 11 — Verificador geométrico forte

## Objetivo

Reduzir falsos positivos no georreferenciamento automático usando validações geométricas mais exigentes do que apenas número de inliers e RMSE.

## Entregas

- `StrongGeometricVerifier` em `app/core/cv/strong_verifier.py`.
- USAC/MAGSAC++ quando disponível no OpenCV.
- Fallback controlado para `USAC_DEFAULT` ou `RANSAC`.
- Checagem por quadrantes.
- `convex_hull_area_ratio`.
- `edge_concentration_score`.
- Condicionamento de homografia e determinante.
- RMSE, mediana, p95 e RMSE leave-one-out.
- Rejeição de reflexão/inversão e transformações implausíveis.
- Status `needs_review` para casos com erro baixo, mas cobertura espacial fraca.
- Smoke tests do Sprint 11.

## Critério de decisão

- `succeeded`: aprovado automaticamente.
- `needs_review`: não aprovado automaticamente, mas pode ser útil para inspeção.
- `failed`: rejeitado.

## Testes cobertos

- caso positivo bem distribuído;
- matches clusterizados;
- homografia degenerada/colinear;
- inversão/reflexão;
- outliers severos;
- poucos quadrantes.

## Comandos

```bash
python -m ruff check .
python -m mypy app
python scripts/smoke_sprint11_strong_verifier.py
python scripts/smoke_sprint11_strong_verifier_rejections.py
python -m pytest
```

## Observação

O verificador forte foi implementado no core. A promoção dele como política padrão em todos os jobs HTTP deve ser feita de forma gradual, para evitar quebrar o fluxo de smoke sintético existente antes da calibração com dados reais.
