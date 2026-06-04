# Patch Sprint 18.4 — AOI Web Mercator, referência MBTiles local e nomes de saída

## Objetivo

Reduzir ambiguidades do fluxo operacional e alinhar melhor a UI com fontes Web Mercator/tiles.

## Alterações

- A UI passa a exibir a AOI desenhada com bbox em `EPSG:3857` em metros, mantendo o equivalente `EPSG:4326` para cálculo XYZ/quadkey.
- O payload do job passa a registrar `config.aoi_web_mercator`, além do polígono original em `EPSG:4326`.
- O `job_report.json` registra `operational_bbox`, `operational_bbox_crs` e `operational_bbox_epsg3857`.
- O cache MBTiles passa a gravar metadado `georref:bounds_epsg3857`.
- A UI inclui botão `Limpar lista` para limpar apenas a lista de jobs exibida no frontend, sem apagar jobs/artefatos do backend.
- Cards de job exibem data/hora de criação local na UI.
- A seleção de referência final passa a incluir `MBTiles local existente`, listado a partir de `GEORREF_MBTILES_DIR`.
- O backend aceita referência `mbtiles://...` / `kind=mbtiles` para georreferenciamento final usando patches extraídos do MBTiles local.
- Artefatos de saída de georreferenciamento bem-sucedido passam a usar o nome original da imagem não georreferenciada com sufixo `_georref`, por exemplo:
  - `imagem_georref.cog.tif`
  - `imagem_georref_gcps_matches.geojson`
  - `imagem_georref_gcps_matches.gpkg`
  - `imagem_georref_cog_validation.json`

## Observação sobre CRS

O sistema continua mantendo `EPSG:4326` para cálculo de tiles XYZ/quadkey e metadados MBTiles compatíveis, mas registra e apresenta `EPSG:3857` para o usuário e para auditoria Web Mercator. O COG usa o CRS do patch aprovado; fluxos tileados atuais ainda derivam bounds dos tiles em `EPSG:4326`.

## Smoke

```powershell
python scripts\smoke_sprint18_4_ui_reference_outputs.py
```
