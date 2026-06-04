# Patch Sprint 18.4 — Web Mercator operacional, GPKG de busca provável e UI de consenso

Este patch complementa o Sprint 18.4 para deixar claro que o CRS operacional do fluxo tileado é EPSG:3857, não apenas uma exibição visual na UI.

## Mudanças principais

- A AOI desenhada na UI passa a ser enviada no payload principal em `EPSG:3857`, com `geometry_epsg4326` preservada apenas como equivalente geográfico para interoperabilidade.
- Cálculos de interseção, área, prior geométrico e distância de consenso espacial passam a operar em `EPSG:3857`.
- `iter_tiles()` aceita bounds em `EPSG:3857` e transforma internamente para `EPSG:4326` apenas no momento de converter bbox para tiles XYZ/quadkey.
- O cache MBTiles aceita AOI `EPSG:3857` e grava metadado `georref:bounds_epsg3857`.
- A referência final passa a aceitar `MBTiles local existente` como fonte operacional.
- A busca provável multi-imagem exporta `location_search_results.gpkg` com camadas:
  - `candidates_by_image`, polígonos por imagem;
  - `candidate_points`, centroides representativos dos candidatos;
  - `consensus_clusters`, polígonos de consenso espacial;
  - `outliers`, candidatos isolados.
- Os polígonos na UI recebem cores diferentes por imagem.
- Ao passar o mouse sobre os polígonos no mapa, a UI mostra a imagem de origem, o candidato e a contagem de pontos/feições estimada.
- A UI permite importar um GPKG prévio de busca provável para reutilizar ou anexar ao novo relatório de consenso.

## Esclarecimento conceitual

As regiões prováveis não são, nesta etapa, áreas onde pontos homólogos foram geometricamente validados. Elas são patches/regiões da referência local cujo descritor visual ficou mais parecido com a imagem não georreferenciada. O consenso espacial multi-imagem agrupa candidatos próximos de imagens diferentes em EPSG:3857. Isso serve como pré-processamento para orientar o georreferenciamento final para a região correta.

Os pontos exportados no GPKG são centroides/representantes dos candidatos e carregam `point_count`, hoje derivado da contagem de feições/matches estimados pela busca visual. Pontos homólogos validados continuam sendo gerados apenas no georreferenciamento final, quando o matcher e o verificador geométrico aprovam a transformação.

## Validação

```powershell
python -m ruff check .
python -m mypy app
python scripts\smoke_sprint18_4_mercator_gpkg_ui.py
python scripts\smoke_sprint18_4_ui_reference_outputs.py
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=70
```
