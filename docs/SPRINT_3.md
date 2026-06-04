# Sprint 3 — Renderização de referência independente de QGIS

Este sprint substitui a dependência conceitual de `QgsMapRendererCustomPainterJob` por renderizadores Python puros e testáveis.

## Componentes implementados

- `ReferenceRenderer`: contrato comum para renderização de referência.
- `RenderedReference`: imagem renderizada com bbox, CRS, pixel size, color space e metadados.
- `RasterWindowRenderer`: leitura de janela de GeoTIFF/COG local com Rasterio.
- `MBTilesRenderer`: leitura de MBTiles raster com stitching controlado de tiles em EPSG:4326.
- `WMSGetMapRenderer`: GetMap com timeout, retry, limite de pixels e validação de `Content-Type`.
- `CachedReferenceRenderer`: cache local por hash de fonte, bbox e dimensão.
- Normalização de saída para RGB `uint8`.

## Arquivos principais

```text
app/core/reference/types.py
app/core/reference/normalization.py
app/core/reference/raster.py
app/core/reference/mbtiles.py
app/core/reference/wms.py
app/core/reference/cache.py
```

## Limitações intencionais

- O `RasterWindowRenderer` exige que a bbox esteja no mesmo CRS do raster. Reprojeção automática fica para uma etapa posterior.
- O `MBTilesRenderer` espera bbox em `EPSG:4326` e MBTiles raster no esquema TMS. Suporte WMTS/XYZ avançado virá no sprint de cache/fonte de tiles.
- O `WMSGetMapRenderer` usa `GetMap` simples. Autenticação, rate limiting, políticas por domínio e auditoria legal entram nos sprints de fontes externas.
- Testes de WMS usam mocks, nunca serviços externos reais.

## Testes adicionados

- Renderização de raster local pequeno por bbox.
- Rejeição de CRS incompatível no raster.
- MBTiles mínimo com tile PNG.
- Limite de quantidade de tiles MBTiles.
- WMS válido com mock.
- WMS com `Content-Type` inválido.
- WMS com timeout/erro de rede.
- Cache local reaproveitando renderização.

## Comandos de validação

```bash
python -m ruff check .
python -m mypy app
python -m pytest
```
