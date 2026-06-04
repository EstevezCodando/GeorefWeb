# Sprint 6 — Exportação COG, GeoJSON, GPKG, manifesto e STAC-like

## Objetivo

Produzir artefatos úteis para pesquisa, auditoria e GIS a partir dos resultados de georreferenciamento.

## Entregas implementadas

- Exportação COG com driver `COG` do GDAL via Rasterio.
- Validação prática de COG com Rasterio e, quando disponível no ambiente, `gdalinfo -json`.
- GeoJSON de GCPs/matches aceitos e rejeitados.
- GeoPackage de GCPs/matches com Fiona.
- Manifesto de artefatos com tamanho e checksum SHA-256.
- Item STAC-like com bbox, geometria, assets, checksums e metadados de saída.
- Integração do worker do Sprint 5 para gerar artefatos GIS de smoke.
- Smoke test manual específico para Sprint 6.
- Testes unitários para COG, GeoJSON, GPKG, manifesto e STAC-like.

## Componentes principais

```text
app/core/raster/cog.py
  export_cog()
  validate_cog()

app/core/artifacts/checksum.py
  sha256_file()

app/core/artifacts/geojson.py
  reference_pixel_to_world()
  matches_to_geojson()
  write_matches_geojson()

app/core/artifacts/gpkg.py
  write_matches_gpkg()
  gpkg_is_readable()

app/core/artifacts/manifest.py
  ManifestArtifact
  write_artifact_manifest()

app/core/artifacts/stac.py
  write_stac_item()
```

## Artefatos gerados pelo worker

O worker agora gera os seguintes artefatos para o job de smoke:

```text
georeferenced_output.cog.tif
cog_validation.json
gcps_matches.geojson
gcps_matches.gpkg
stac_item.json
artifact_manifest.json
job_report.json
```

## Critérios de aceite cobertos

- O COG é lido com Rasterio, preserva CRS, usa tiling interno e possui overviews em raster grande.
- O GeoJSON é `FeatureCollection` válido e expõe propriedades de qualidade.
- O GPKG é lido por Fiona e preserva campos como `confidence`, `distance`, `origin` e `accepted`.
- O manifesto contém `checksum_sha256` e `size_bytes` para cada artefato registrado.
- O STAC-like referencia os assets e inclui checksums.

## Testes automatizados

```bash
python -m pytest tests/unit/test_sprint6_artifacts.py
```

Cobertura:

- validação de CRS do COG;
- tiling e overviews;
- leitura do COG com Rasterio;
- schema básico GeoJSON;
- leitura de GPKG;
- preservação de campos de qualidade;
- checksums e tamanhos em manifesto;
- assets com checksum em STAC-like.

## Smoke test manual

```bash
python scripts/smoke_sprint6_exports.py
```

O smoke cria uma imagem sintética, exporta COG, GeoJSON, GPKG, manifesto e STAC-like, valida leitura dos formatos e remove o diretório temporário ao final.

## Observações

- O Sprint 6 ainda usa dados sintéticos no worker de jobs. A integração com o pipeline geoespacial real continuará em sprints posteriores.
- O GPKG depende de Fiona. Em ambientes mínimos sem Fiona, a exportação GPKG deve ser tratada como capacidade opcional.
- A validação COG usa `gdalinfo` apenas quando o binário está disponível; Rasterio é a validação mínima obrigatória.
