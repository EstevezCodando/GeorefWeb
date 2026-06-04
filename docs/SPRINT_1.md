# Sprint 1 — Domínio e contratos serializáveis

Este sprint substitui tipos QGIS/PyQt por entidades puras e schemas Pydantic serializáveis.

## Entregas implementadas

- `Bounds` com validação de bbox, CRS e domínio EPSG:4326/EPSG:3857.
- `GeoPolygon` com conversão de GeoJSON/WKT para Shapely e cálculo de área em km².
- `ImageAsset`, `ReferenceAsset`, `ReferenceContext`.
- `MatchCandidate`, `MatchSet`.
- `GeoreferenceResult` e `GeoreferenceOrigin`.
- Schemas Pydantic em `app/api/schemas/georeferencing.py`.
- Validação explícita de metadados do `ReferenceContext` para evitar serialização de arrays pesados.
- Teste de fronteira garantindo ausência de `qgis`/`PyQt` em `app/domain`.

## Decisões técnicas

- `app/domain` usa dataclasses puras, `shapely` e `pyproj`.
- Schemas Pydantic ficam na camada `app/api/schemas`, preservando domínio independente da API.
- Arrays pesados, descritores, keypoints e imagens renderizadas devem ser armazenados fora do JSON e referenciados por URI.
- Área em EPSG:4326 é calculada geodeticamente com `pyproj.Geod`.
- Área em CRS projetado é calculada por área planar e convertida para km².

## Testes adicionados

- geometria inválida;
- CRS ausente;
- bbox invertida;
- EPSG:4326 válido;
- EPSG:3857 válido;
- serialização/deserialização de `ReferenceContext`;
- rejeição de arrays pesados em metadata;
- fronteira contra QGIS/PyQt no domínio.

## Comandos de validação

```bash
python -m ruff check .
python -m mypy app
python -m pytest
```

## Limitações deste sprint

- Ainda não há pipeline RootSIFT/FLANN/RANSAC.
- Ainda não há renderização real de raster/MBTiles/WMS.
- Ainda não há persistência de jobs em banco.
- As entidades representam contratos e validações iniciais, não processamento geoespacial completo.
