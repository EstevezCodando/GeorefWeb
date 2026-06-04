# Patch Sprint 18.4f — MBTiles no mapa, grade MI 100k, z15 padrão, cache cancelável e correção MBTiles/QGIS

Este patch foi aplicado sobre a base Sprint 18.4e.

## Mudanças implementadas

1. **MBTiles local final carregado no mapa**
   - Ao selecionar `local_mbtiles` como referência final, a UI carrega o MBTiles selecionado como camada raster OpenLayers.
   - A AOI pode ser desenhada diretamente sobre a cobertura raster real do MBTiles.
   - Tiles são servidos pelo backend em `/api/v1/tile-cache/mbtiles/{name}/tiles/{z}/{x}/{y}`.

2. **Metadados MBTiles na UI e API**
   - O backend lê zooms efetivamente existentes na tabela `tiles`.
   - O endpoint `/api/v1/tile-cache/mbtiles/{name}/metadata` retorna `zooms`, `format`, `bounds`, `bounds_epsg3857`, `minzoom` e `maxzoom`.
   - A UI exibe zooms, formato e bounds do MBTiles final selecionado.

3. **Correção de compatibilidade MBTiles/QGIS**
   - `metadata.bounds` é gravado em `EPSG:4326`, como esperado pela especificação MBTiles e pelo QGIS.
   - O bbox operacional em metros permanece preservado em `georref:bounds_epsg3857`.

4. **Grade MI 100k visual**
   - `app/data/mi_100k.gpkg` foi incorporado ao pacote.
   - Novo endpoint: `/api/v1/reference-grid/mi-100k`.
   - A UI ganhou checkbox **Grade MI 100k**.
   - A camada é estritamente visual e não participa de payload, AOI, referência, georreferenciamento, busca, matching ou recovery.

5. **Defaults z15/z15**
   - `min_zoom` e `max_zoom` da busca/cache nacional usam 15 como default.
   - A UI também inicializa os campos de zoom com 15.

6. **Cache MBTiles cancelável**
   - Downloads assíncronos recebem um `Event` de cancelamento.
   - Novo endpoint: `POST /api/v1/tile-cache/jobs/{job_id}/cancel?mbtiles_name=<arquivo.mbtiles>`.
   - Cancelar interrompe apenas o download atual e preserva arquivo parcial e tiles baixados.
   - A UI trava os controles da busca nacional durante o download e libera após cancelamento/conclusão.

## Arquivos principais alterados

- `app/api/tile_cache.py`
- `app/core/tiling/persistent_cache.py`
- `app/core/tiling/mbtiles_writer.py`
- `app/api/reference_grid.py`
- `app/main.py`
- `app/web/static/app.js`
- `app/web/static/index.html`
- `app/data/mi_100k.gpkg`
- `README.md`

## Validação sugerida

```powershell
python -m ruff check .
python -m mypy app
python -m compileall app scripts
python scripts\smoke_sprint18_4f_mbtiles_grid.py
```
