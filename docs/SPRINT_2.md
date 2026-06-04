# Sprint 2 — Núcleo clássico de georreferenciamento

Data: 2026-05-24

## Objetivo

Implementar o primeiro núcleo clássico desacoplado de QGIS/PyQt para estimar homografia entre uma imagem de entrada e uma referência raster já renderizada.

## Entregas implementadas

- `RootSIFTDetector` em `app/core/cv/features.py`.
- `FLANNMatcher` em `app/core/cv/matching.py`.
- `RansacHomographyEstimator` em `app/core/cv/homography.py`.
- `GeometricVerifier` básico em `app/core/cv/verifier.py`.
- `ClassicalGeoreferencingPipeline` em `app/core/cv/pipeline.py`.
- `warp_perspective` e `crop_valid_area` em `app/core/raster/warp.py`.
- `save_geotiff` em `app/core/raster/geotiff.py`.
- Logs JSON por fase via `phase_log`.
- Testes sintéticos com homografia conhecida.

## Métricas produzidas

O estimador de homografia retorna:

- `raw_match_count`;
- `good_match_count`;
- `inlier_count`;
- `inlier_ratio`;
- `rmse_px`;
- `median_error_px`;
- `p95_error_px`;
- `status`;
- mensagem controlada quando falha.

## Escopo deliberadamente limitado

Este sprint ainda não implementa:

- endpoint HTTP de georreferenciamento;
- fila Celery;
- renderização de referência raster/MBTiles/WMS;
- COG final com overviews;
- verificador geométrico forte com quadrantes, convex hull, MAGSAC/USAC e leave-one-out.

Esses itens entram nos sprints posteriores.

## Testes adicionados

- Homografia sintética conhecida.
- Imagem sem textura retornando falha controlada.
- Imagem vazia/corrompida com erro controlado.
- Normalização de dtype/canais RGB/RGBA/grayscale.
- Determinismo mínimo do RootSIFT para a mesma imagem.
- Rejeição por poucos inliers.
- `warp_perspective`.
- `crop_valid_area`.
- `save_geotiff` gerando raster legível com Rasterio.
- Ausência de imports QGIS/PyQt em `app/core`, `app/domain` e `app/application`.

## Comandos de validação

```bash
python -m ruff check .
python -m mypy app
python -m pytest
```

Validação no ambiente de geração: `30 passed`.
